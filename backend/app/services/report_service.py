"""Reporting service assembling all 10 required engineering intelligence sections."""

from datetime import datetime, timezone
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from backend.app.models.change_analysis import ChangeAnalysis
from backend.app.models.code_symbol import CodeSymbol
from backend.app.models.contract_test import ContractTest
from backend.app.models.dependency import Dependency
from backend.app.models.endpoint import Endpoint
from backend.app.models.journey import Journey
from backend.app.models.project import Project
from backend.app.models.repository import Repository
from backend.app.models.service import Service
from backend.app.models.source_file import SourceFile
from backend.app.models.user import User
from backend.app.schemas.report import AnalysisReportResponse, ReportListItem
from backend.app.services.graph_service import _compute_graph_for_project


def list_reports(db: Session, user: User) -> list[ReportListItem]:
    """List all change-analysis reports and project-level baseline reports in the org."""
    org_id = user.organization_id
    analyses = db.execute(
        select(ChangeAnalysis, Project.name)
        .join(Project, Project.id == ChangeAnalysis.project_id)
        .where(Project.organization_id == org_id)
        .order_by(ChangeAnalysis.created_at.desc())
    ).all()

    items: list[ReportListItem] = [
        ReportListItem(
            report_id=ca.id,
            report_type="change_analysis",
            title=ca.title,
            project_id=ca.project_id,
            project_name=project_name,
            risk_score=ca.risk_score,
            risk_category=ca.risk_category,
            created_at=ca.created_at,
        )
        for ca, project_name in analyses
    ]

    projects = db.scalars(
        select(Project)
        .where(Project.organization_id == org_id)
        .order_by(Project.created_at.desc())
    ).all()
    for proj in projects:
        items.append(
            ReportListItem(
                report_id=proj.id,
                report_type="project",
                title=f"{proj.name} — Architecture & ImpactTwin Baseline",
                project_id=proj.id,
                project_name=proj.name,
                risk_score=None,
                risk_category=proj.criticality,
                created_at=proj.created_at,
            )
        )
    return items


def generate_report(db: Session, user: User, report_id: UUID) -> AnalysisReportResponse:
    """Build a complete 10-section report for either a ChangeAnalysis ID or a Project ID."""
    org_id = user.organization_id

    analysis = db.scalar(
        select(ChangeAnalysis)
        .options(selectinload(ChangeAnalysis.findings))
        .join(Project, Project.id == ChangeAnalysis.project_id)
        .where(ChangeAnalysis.id == report_id, Project.organization_id == org_id)
    )

    if analysis is not None:
        project = db.get(Project, analysis.project_id)
        report_type = "change_analysis"
    else:
        project = db.scalar(
            select(Project).where(Project.id == report_id, Project.organization_id == org_id)
        )
        if project is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found.")
        report_type = "project"
        analysis = db.scalar(
            select(ChangeAnalysis)
            .options(selectinload(ChangeAnalysis.findings))
            .where(ChangeAnalysis.project_id == project.id)
            .order_by(ChangeAnalysis.created_at.desc())
            .limit(1)
        )

    assert project is not None
    repos_count = db.scalar(select(func.count(Repository.id)).where(Repository.project_id == project.id)) or 0
    files_count = db.scalar(select(func.count(SourceFile.id)).where(SourceFile.project_id == project.id)) or 0
    symbols_count = db.scalar(select(func.count(CodeSymbol.id)).where(CodeSymbol.project_id == project.id)) or 0
    endpoints_count = db.scalar(select(func.count(Endpoint.id)).where(Endpoint.project_id == project.id)) or 0
    services_rows = db.scalars(select(Service).where(Service.project_id == project.id)).all()
    deps_count = db.scalar(select(func.count(Dependency.id)).where(Dependency.project_id == project.id)) or 0
    journeys = db.scalars(
        select(Journey).options(selectinload(Journey.steps)).where(Journey.project_id == project.id)
    ).all()
    contracts = db.scalars(select(ContractTest).where(ContractTest.project_id == project.id)).all()

    graph_result = _compute_graph_for_project(db, project.id)

    changed_components = {
        "modified_files": analysis.modified_files if analysis else [],
        "changed_symbols": analysis.changed_symbols if analysis else [],
    }
    affected_services = analysis.affected_services if analysis else [s.service_key for s in services_rows]
    affected_apis = analysis.affected_apis if analysis else []
    affected_journeys = (
        analysis.affected_journeys
        if analysis
        else [
            {
                "journey_id": str(j.id),
                "name": j.name,
                "criticality": j.criticality,
                "status": j.status,
                "steps_count": len(j.steps),
            }
            for j in journeys
        ]
    )
    risk_assessment = (
        {
            "risk_score": analysis.risk_score,
            "risk_category": analysis.risk_category,
            "confidence": analysis.confidence,
            "risk_factors": analysis.risk_factors or [],
        }
        if analysis
        else {
            "risk_score": None,
            "risk_category": "not_analyzed",
            "confidence": None,
            "risk_factors": [],
            "note": "No change impact analysis has been executed for this project yet.",
        }
    )

    evidence: list[dict] = []
    if analysis:
        for f in analysis.findings:
            evidence.append(
                {
                    "title": f.title,
                    "description": f.description,
                    "severity": f.severity,
                    "evidence_source": f.evidence_source,
                    "file_path": f.file_path,
                    "line_number": f.line_number,
                    "confidence": f.confidence,
                    "analysis_method": f.analysis_method,
                    "verification_status": f.verification_status,
                }
            )
    for c in contracts:
        if c.is_breaking:
            evidence.append(
                {
                    "title": f"Breaking API contract: {c.name}",
                    "description": f"{len(c.breaking_changes or [])} breaking change(s) detected.",
                    "severity": "high",
                    "evidence_source": "openapi_contract_comparison",
                    "file_path": None,
                    "line_number": None,
                    "confidence": 0.95,
                    "analysis_method": c.evidence_method,
                    "verification_status": c.status,
                }
            )

    recommended_tests = list(analysis.recommended_tests or []) if analysis else []
    for c in contracts:
        for rec in (c.recommended_tests or [])[:5]:
            recommended_tests.append(
                {
                    "action": rec.get("name"),
                    "priority": rec.get("priority", "medium"),
                    "reason": rec.get("reason", "OpenAPI contract check"),
                }
            )

    unresolved_deps = (
        list(analysis.unresolved_dependencies or [])
        if analysis
        else list(graph_result.stats.get("unresolved_http_targets", []))
    )

    return AnalysisReportResponse(
        report_id=report_id,
        report_type=report_type,
        generated_at=datetime.now(timezone.utc),
        project_overview={
            "project_id": str(project.id),
            "name": project.name,
            "slug": project.slug,
            "criticality": project.criticality,
            "default_branch": project.default_branch,
            "repositories_count": int(repos_count),
            "files_indexed": int(files_count),
        },
        architecture_summary={
            "services_discovered": [s.name for s in services_rows],
            "total_services": len(services_rows),
            "total_symbols": int(symbols_count),
            "total_endpoints": int(endpoints_count),
            "total_dependencies": int(deps_count),
            "total_journeys": len(journeys),
        },
        changed_components=changed_components,
        affected_services=affected_services or [],
        affected_apis=affected_apis or [],
        affected_business_journeys=affected_journeys or [],
        risk_assessment=risk_assessment,
        evidence=evidence,
        recommended_tests=recommended_tests,
        unresolved_dependencies=unresolved_deps,
    )


def render_report_markdown(report: AnalysisReportResponse) -> str:
    """Format an AnalysisReportResponse into a clean downloadable Markdown document."""
    lines = [
        f"# DevPilot X Intelligence Report — {report.project_overview['name']}",
        "",
        f"- **Report ID:** `{report.report_id}`",
        f"- **Report Type:** `{report.report_type}`",
        f"- **Generated At:** {report.generated_at.isoformat()}",
        f"- **Criticality:** {report.project_overview['criticality']}",
        "",
        "## 1. Project Overview",
        f"- Repositories connected: {report.project_overview['repositories_count']}",
        f"- Source files indexed: {report.project_overview['files_indexed']}",
        "",
        "## 2. Architecture Summary",
        f"- Services discovered ({report.architecture_summary['total_services']}): "
        + (", ".join(report.architecture_summary["services_discovered"]) or "None"),
        f"- Total symbols: {report.architecture_summary['total_symbols']}",
        f"- Total endpoints: {report.architecture_summary['total_endpoints']}",
        f"- Total dependency edges: {report.architecture_summary['total_dependencies']}",
        "",
        "## 3. Changed Components",
        f"- Modified files: {', '.join(report.changed_components.get('modified_files') or []) or 'None'}",
        f"- Changed symbols: {len(report.changed_components.get('changed_symbols') or [])}",
        "",
        "## 4. Affected Services",
        *([f"- `{svc}`" for svc in report.affected_services] or ["- None detected"]),
        "",
        "## 5. Affected APIs",
        *(
            [f"- `{api.get('http_method')} {api.get('path')}` ({api.get('impact_type')})" for api in report.affected_apis]
            or ["- None detected"]
        ),
        "",
        "## 6. Affected Business Journeys (ImpactTwin)",
        *(
            [f"- **{j.get('name')}** (criticality: `{j.get('criticality')}`)" for j in report.affected_business_journeys]
            or ["- None detected"]
        ),
        "",
        "## 7. Risk Assessment",
        f"- **Risk Score:** {report.risk_assessment.get('risk_score')}",
        f"- **Risk Category:** {report.risk_assessment.get('risk_category')}",
        f"- **Confidence:** {report.risk_assessment.get('confidence')}",
        "",
        "## 8. Supporting Evidence",
        *(
            [
                f"- [{ev['analysis_method']}] **{ev['title']}** — {ev['description']} "
                f"(`{ev.get('file_path') or 'n/a'}:{ev.get('line_number') or '-'}`)"
                for ev in report.evidence
            ]
            or ["- No evidence items recorded"]
        ),
        "",
        "## 9. Recommended Tests",
        *(
            [f"- [{rec.get('priority', 'medium').upper()}] {rec.get('action')} — {rec.get('reason')}" for rec in report.recommended_tests]
            or ["- None"]
        ),
        "",
        "## 10. Unresolved Dependencies",
        *(
            [f"- `{dep.get('target')}` ({dep.get('file_path')}:{dep.get('line_number')})" for dep in report.unresolved_dependencies]
            or ["- None"]
        ),
        "",
    ]
    return "\n".join(lines)
