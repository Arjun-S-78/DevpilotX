"""Read-only Git and local repository ingestion orchestrator."""

from pathlib import Path
import re

from git import InvalidGitRepositoryError, NoSuchPathError, Repo

from analysis_engine.parser.classifier import discover_and_classify_files
from analysis_engine.parser.models import IngestionSummary, ParsedSourceFile
from analysis_engine.parser.python_ast_parser import parse_python_source

_CREDENTIAL_RE = re.compile(r"(https?://)([^/@\s:]+:[^/@\s]+@)")


def _redact_url(text: str) -> str:
    return _CREDENTIAL_RE.sub(r"\1***:***@", text)


def _read_git_head_sha(repo_path: Path) -> str | None:
    try:
        repo = Repo(repo_path, search_parent_directories=False)
        if repo.head.is_valid():
            return repo.head.commit.hexsha
    except (InvalidGitRepositoryError, NoSuchPathError, ValueError):
        return None
    return None


def _sync_remote_readonly(repo_url: str, target_dir: Path, branch: str) -> str | None:
    """Shallow-clone or fetch a remote repository in read-only fashion."""
    target_dir.parent.mkdir(parents=True, exist_ok=True)
    try:
        if (target_dir / ".git").exists():
            repo = Repo(target_dir)
            origin = repo.remotes.origin
            origin.fetch(depth=1)
            repo.git.checkout(branch)
            repo.git.reset("--hard", f"origin/{branch}")
        else:
            repo = Repo.clone_from(
                repo_url,
                target_dir,
                branch=branch,
                depth=1,
            )
        return repo.head.commit.hexsha if repo.head.is_valid() else None
    except Exception as exc:
        raise RuntimeError(f"Git ingestion failed: {_redact_url(str(exc))}") from exc


def ingest_repository_snapshot(
    *,
    provider: str,
    repo_url: str | None = None,
    local_path: str | None = None,
    default_branch: str = "main",
    checkout_dir: Path | None = None,
) -> IngestionSummary:
    """Ingest a repository read-only and extract file classifications, symbols, and endpoints."""
    if provider == "local":
        if not local_path:
            raise ValueError("local_path is required for local repository ingestion.")
        root_path = Path(local_path).resolve()
        if not root_path.exists() or not root_path.is_dir():
            raise FileNotFoundError(f"Local repository directory not found: {local_path}")
        commit_sha = _read_git_head_sha(root_path)
    else:
        if not repo_url:
            raise ValueError("repo_url is required for remote Git ingestion.")
        if checkout_dir is None:
            raise ValueError("checkout_dir is required for remote Git ingestion.")
        root_path = checkout_dir.resolve()
        commit_sha = _sync_remote_readonly(repo_url, root_path, default_branch)

    classified_files = discover_and_classify_files(root_path)
    parsed_files: list[ParsedSourceFile] = []
    total_symbols = 0
    total_endpoints = 0

    for item in classified_files:
        symbols = []
        endpoints = []
        parse_errors: list[str] = []

        if item.language == "python" and item.content_text is not None:
            symbols, endpoints, parse_errors = parse_python_source(item.content_text, item.relative_path)

        total_symbols += len(symbols)
        total_endpoints += len(endpoints)

        parsed_files.append(
            ParsedSourceFile(
                file_path=item.relative_path,
                language=item.language,
                file_type=item.file_type,
                line_count=item.line_count,
                size_bytes=item.size_bytes,
                content_hash=item.content_hash,
                content_text=item.content_text,
                symbols=symbols,
                endpoints=endpoints,
                parse_errors=parse_errors,
            )
        )

    return IngestionSummary(
        root_path=str(root_path),
        commit_sha=commit_sha,
        files_scanned=len(classified_files),
        files_parsed=sum(1 for f in parsed_files if f.language == "python" and not f.parse_errors),
        total_symbols=total_symbols,
        total_endpoints=total_endpoints,
        files=parsed_files,
    )
