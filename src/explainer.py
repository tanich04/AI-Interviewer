from __future__ import annotations

from src.llm import helper as llm_helper
from src.models import Explanation, SessionDecision


class ExplanationGenerator:
    def generate(self, decision: SessionDecision) -> Explanation:
        if decision.top_candidate is None:
            return Explanation(
                summary="No candidate can be identified yet because the meeting has not produced enough evidence.",
                bullets=["Waiting for join, speech, or video events."],
                why_not_others=[],
            )

        top = decision.top_candidate
        bullets = [
            f"Selected `{top.display_name}` with confidence {top.confidence:.2f}.",
            *[
                f"{item.label}: {item.rationale} (score {item.score:.2f})."
                for item in sorted(top.evidence, key=lambda value: value.contribution, reverse=True)[:4]
            ]
        ]
        if decision.active_weights:
            strongest_weight = max(decision.active_weights, key=decision.active_weights.get)
            bullets.append(
                f"Current calibration emphasizes `{strongest_weight}` based on confirmed past sessions."
            )

        why_not_others = []
        for participant in decision.participants[1:3]:
            why_not_others.append(
                f"`{participant.display_name}` trails at {participant.confidence:.2f}, mainly due to weaker name/email fit or interviewer-like behavior."
            )

        llm_summary = llm_helper.explain_decision(
            {
                "status": decision.status,
                "top_candidate": top.model_dump(),
                "runner_up": decision.runner_up.model_dump() if decision.runner_up else None,
                "reasons": decision.reasons,
            }
        )

        return Explanation(
            summary=llm_summary or (
                f"Current decision is `{decision.status}`. "
                f"`{top.display_name}` is the strongest candidate based on combined metadata, conversation, and video signals."
            ),
            bullets=bullets,
            why_not_others=why_not_others,
        )
