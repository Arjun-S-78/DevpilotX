"""Optional AI provider abstraction for explanations and AI-assisted journey suggestions."""

from dataclasses import dataclass
import json
from typing import Any

import httpx

from backend.app.core.config import get_settings


@dataclass(slots=True)
class SuggestedJourneyDraft:
    """Draft business journey proposed by AI/structural synthesis (always unverified)."""

    name: str
    description: str
    criticality: str
    steps: list[dict[str, str | None]]
    provider_used: str


class AIProvider:
    """Provider-agnostic optional AI helper. Never replaces deterministic analysis."""

    def suggest_journey_from_architecture(
        self,
        *,
        project_name: str,
        endpoints: list[dict[str, Any]],
        service_edges: list[dict[str, Any]],
        focus_hint: str | None = None,
    ) -> SuggestedJourneyDraft | None:
        """Propose a candidate business journey from discovered endpoints and edges."""
        if not endpoints:
            return None

        settings = get_settings()
        if settings.ai_provider == "openai" and settings.ai_api_key:
            llm_draft = self._try_openai_suggestion(
                api_key=settings.ai_api_key,
                model=settings.ai_model or "gpt-4o-mini",
                project_name=project_name,
                endpoints=endpoints,
                service_edges=service_edges,
                focus_hint=focus_hint,
            )
            if llm_draft is not None:
                return llm_draft

        return self._build_structural_suggestion(
            project_name=project_name,
            endpoints=endpoints,
            service_edges=service_edges,
            focus_hint=focus_hint,
        )

    def _try_openai_suggestion(
        self,
        *,
        api_key: str,
        model: str,
        project_name: str,
        endpoints: list[dict[str, Any]],
        service_edges: list[dict[str, Any]],
        focus_hint: str | None,
    ) -> SuggestedJourneyDraft | None:
        prompt = {
            "project": project_name,
            "focus": focus_hint or "Primary end-to-end business workflow",
            "endpoints": endpoints[:25],
            "service_edges": service_edges[:25],
            "instruction": (
                "Return JSON with keys: name, description, criticality (low|medium|high|critical), "
                "steps (list of {name, endpoint, http_method, service}). Use only endpoints from the input."
            ),
        }
        try:
            with httpx.Client(timeout=10.0) as client:
                response = client.post(
                    "https://api.openai.com/v1/chat/completions",
                    headers={"Authorization": f"Bearer {api_key}"},
                    json={
                        "model": model,
                        "response_format": {"type": "json_object"},
                        "messages": [
                            {
                                "role": "system",
                                "content": "You suggest candidate software business journeys strictly from provided endpoints.",
                            },
                            {"role": "user", "content": json.dumps(prompt)},
                        ],
                    },
                )
            response.raise_for_status()
            content = response.json()["choices"][0]["message"]["content"]
            parsed = json.loads(content)
            raw_steps = parsed.get("steps") or []
            if not raw_steps:
                return None
            return SuggestedJourneyDraft(
                name=str(parsed.get("name") or f"{project_name} Suggested Journey"),
                description=str(parsed.get("description") or "AI-suggested workflow awaiting human approval."),
                criticality=str(parsed.get("criticality") or "high").lower(),
                steps=[
                    {
                        "name": str(s.get("name") or f"Step {idx}"),
                        "endpoint": str(s.get("endpoint") or "/"),
                        "http_method": str(s.get("http_method")).upper() if s.get("http_method") else None,
                        "service": str(s.get("service")) if s.get("service") else None,
                    }
                    for idx, s in enumerate(raw_steps, start=1)
                ],
                provider_used=f"openai:{model}",
            )
        except Exception:
            return None

    def _build_structural_suggestion(
        self,
        *,
        project_name: str,
        endpoints: list[dict[str, Any]],
        service_edges: list[dict[str, Any]],
        focus_hint: str | None,
    ) -> SuggestedJourneyDraft:
        """Synthesize a candidate journey from ordered endpoints when no LLM API key is configured."""
        ordered = sorted(
            endpoints,
            key=lambda ep: (
                0 if "auth" in ep["path"] else 1 if "product" in ep["path"] or "inventory" in ep["path"] else 2 if "payment" in ep["path"] else 3,
                ep["path"],
            ),
        )
        selected = ordered[:6]
        steps = []
        for ep in selected:
            clean_name = ep["handler_name"].replace("_", " ").strip().title()
            steps.append(
                {
                    "name": clean_name or ep["path"],
                    "endpoint": ep["path"],
                    "http_method": ep["http_method"],
                    "service": ep.get("service_key"),
                }
            )

        edge_note = (
            f" Informed by {len(service_edges)} discovered inter-service dependency edge(s)."
            if service_edges
            else ""
        )
        hint_note = f" Focus: {focus_hint}." if focus_hint else ""
        return SuggestedJourneyDraft(
            name=f"{project_name} — Candidate Journey",
            description=(
                f"AI-suggested candidate business journey synthesized from {len(selected)} discovered endpoints."
                f"{edge_note}{hint_note} Requires human review and approval."
            ),
            criticality="high",
            steps=steps,
            provider_used="deterministic-structural-suggester",
        )

    def explain_change_impact(
        self,
        *,
        risk_score: float,
        risk_category: str,
        modified_files: list[str],
        affected_services: list[str],
        affected_journeys: list[dict[str, Any]],
        missing_tests: list[dict[str, Any]],
    ) -> str:
        """Generate an optional, clearly labeled evidence-based explanation of deterministic impact results."""
        journey_names = [str(j.get("name")) for j in affected_journeys]
        return (
            f"[AI_SUGGESTED SUMMARY — derived strictly from deterministic findings] "
            f"Risk scored {risk_score}/100 ({risk_category.upper()}) across {len(modified_files)} modified file(s). "
            f"Affected services: {', '.join(affected_services) if affected_services else 'none detected'}. "
            f"Impacted journeys: {', '.join(journey_names) if journey_names else 'none detected'}. "
            f"Test coverage gaps flagged: {len(missing_tests)}."
        )
