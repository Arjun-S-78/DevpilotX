"""Repository ingestion service connecting FastAPI backend with analysis-engine."""

from datetime import datetime, timezone
from pathlib import Path
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from analysis_engine.parser.git_ingestor import ingest_repository_snapshot
from backend.app.core.config import ROOT_DIR
from backend.app.core.security import redact_secrets
from backend.app.models.analysis_run import AnalysisRun
from backend.app.models.code_symbol import CodeSymbol
from backend.app.models.endpoint import Endpoint
from backend.app.models.project import Project
from backend.app.models.repository import Repository
from backend.app.models.source_file import SourceFile
from backend.app.models.user import User
from backend.app.schemas.code import RepositoryIngestResponse
from backend.app.services.audit_service import record_audit_log

REPOS_WORKSPACE_DIR = ROOT_DIR / ".devpilot_repos"


def get_repository_for_user(db: Session, user: User, repository_id: UUID) -> Repository:
    """Fetch a repository and enforce organization ownership."""
    repo = db.scalar(
        select(Repository)
        .join(Project, Project.id == Repository.project_id)
        .where(
            Repository.id == repository_id,
            Project.organization_id == user.organization_id,
        )
    )
    if repo is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Repository not found.",
        )
    return repo


def ingest_repository(db: Session, user: User, repository_id: UUID) -> RepositoryIngestResponse:
    """Execute deterministic static ingestion on a connected repository."""
    repo = get_repository_for_user(db, user, repository_id)

    run = AnalysisRun(
        project_id=repo.project_id,
        repository_id=repo.id,
        triggered_by_id=user.id,
        run_type="repository_ingest",
        status="running",
        started_at=datetime.now(timezone.utc),
    )
    db.add(run)
    db.commit()
    db.refresh(run)

    try:
        checkout_dir = REPOS_WORKSPACE_DIR / str(repo.id)
        summary = ingest_repository_snapshot(
            provider=repo.provider,
            repo_url=repo.repo_url,
            local_path=repo.local_path,
            default_branch=repo.default_branch,
            checkout_dir=checkout_dir,
        )

        # Replace previously indexed snapshot rows for this repository atomically
        db.execute(delete(Endpoint).where(Endpoint.repository_id == repo.id))
        db.execute(delete(CodeSymbol).where(CodeSymbol.repository_id == repo.id))
        db.execute(delete(SourceFile).where(SourceFile.repository_id == repo.id))
        db.flush()

        for parsed_file in summary.files:
            source_file = SourceFile(
                project_id=repo.project_id,
                repository_id=repo.id,
                file_path=parsed_file.file_path,
                language=parsed_file.language,
                file_type=parsed_file.file_type,
                line_count=parsed_file.line_count,
                size_bytes=parsed_file.size_bytes,
                content_hash=parsed_file.content_hash,
                content_text=parsed_file.content_text,
                parse_errors=parsed_file.parse_errors or None,
            )
            db.add(source_file)
            db.flush()

            handler_symbol_map: dict[tuple[str, int], UUID] = {}
            for sym in parsed_file.symbols:
                symbol_row = CodeSymbol(
                    project_id=repo.project_id,
                    repository_id=repo.id,
                    source_file_id=source_file.id,
                    name=sym.name[:255],
                    qualified_name=sym.qualified_name[:500],
                    symbol_type=sym.symbol_type,
                    file_path=sym.file_path,
                    line_number=sym.line_number,
                    end_line_number=sym.end_line_number,
                    signature=sym.signature,
                    docstring=sym.docstring,
                    metadata_json=sym.metadata,
                    analysis_method=sym.analysis_method,
                    confidence=sym.confidence,
                    verification_status="inferred",
                )
                db.add(symbol_row)
                db.flush()
                if sym.symbol_type in {"function", "async_function", "method"}:
                    handler_symbol_map[(sym.name, sym.line_number)] = symbol_row.id

            for ep in parsed_file.endpoints:
                endpoint_row = Endpoint(
                    project_id=repo.project_id,
                    repository_id=repo.id,
                    source_file_id=source_file.id,
                    symbol_id=handler_symbol_map.get((ep.handler_name, ep.line_number)),
                    http_method=ep.http_method,
                    path=ep.path,
                    handler_name=ep.handler_name,
                    router_prefix=ep.router_prefix,
                    file_path=ep.file_path,
                    line_number=ep.line_number,
                    end_line_number=ep.end_line_number,
                    analysis_method=ep.analysis_method,
                    confidence=ep.confidence,
                )
                db.add(endpoint_row)

        now = datetime.now(timezone.utc)
        repo.connection_status = "connected"
        repo.last_commit_sha = summary.commit_sha
        repo.last_synced_at = now
        repo.status_message = (
            f"Ingested {summary.files_scanned} files, {summary.total_symbols} symbols, "
            f"{summary.total_endpoints} endpoints."
        )

        db.flush()

        from backend.app.services.graph_service import rebuild_project_graph

        graph_result = rebuild_project_graph(db, repo.project_id, user=None, commit=False)

        run.status = "completed"
        run.commit_sha = summary.commit_sha
        run.completed_at = now
        run.summary_json = {
            "files_scanned": summary.files_scanned,
            "files_parsed": summary.files_parsed,
            "total_symbols": summary.total_symbols,
            "total_endpoints": summary.total_endpoints,
            "total_services": len(graph_result.services),
            "total_dependencies": len(graph_result.edges),
        }

        record_audit_log(
            db,
            action="repository.ingest",
            resource_type="repository",
            resource_id=repo.id,
            user_id=user.id,
            organization_id=user.organization_id,
            project_id=repo.project_id,
            details={
                "analysis_run_id": str(run.id),
                "files_scanned": summary.files_scanned,
                "total_symbols": summary.total_symbols,
                "total_endpoints": summary.total_endpoints,
            },
        )
        db.commit()

        return RepositoryIngestResponse(
            analysis_run_id=run.id,
            repository_id=repo.id,
            status=run.status,
            commit_sha=summary.commit_sha,
            files_scanned=summary.files_scanned,
            files_parsed=summary.files_parsed,
            total_symbols=summary.total_symbols,
            total_endpoints=summary.total_endpoints,
        )
    except Exception as exc:
        safe_message = redact_secrets(str(exc))
        run.status = "failed"
        run.completed_at = datetime.now(timezone.utc)
        run.error_message = safe_message
        repo.connection_status = "error"
        repo.status_message = safe_message
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Repository ingestion failed: {safe_message}",
        ) from exc
