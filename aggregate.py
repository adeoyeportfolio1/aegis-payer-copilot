"""
Lab 4.2 - Deterministic aggregation of per-criterion verdicts.

Pure Python. No LLM. No Groq. The final route is decided here, by rules,
not by a model.

The system NEVER auto-denies - Route has no 'deny' member.
"""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, Field, model_validator

CONFIDENCE_THRESHOLD = 0.8


class Status(StrEnum):
    MET = "met"
    UNMET = "unmet"
    UNCERTAIN = "uncertain"


class Route(StrEnum):
    AUTO_APPROVE_CANDIDATE = "auto_approve_candidate"
    HUMAN_REVIEW = "human_review"
    REQUEST_FOR_INFORMATION = "request_for_information"


class CriterionVerdict(BaseModel):
    criterion_id: str
    criterion_text: str
    status: Status
    evidence_quote: str
    citation: str
    confidence: float = Field(ge=0.0, le=1.0)
    reasoning: str

    @model_validator(mode="after")
    def met_requires_quote(self):
        if self.status == Status.MET and len(self.evidence_quote.strip()) < 5:
            raise ValueError(
                "status=met requires a non-trivial evidence_quote "
                "(a verbatim sentence or fragment from the clinical note)"
            )
        return self


def aggregate_deterministic(
    verdicts: list[CriterionVerdict],
) -> tuple[Route, str]:
    """Return (route, reason). Priority order - first match wins:

    1. any unmet     -> human_review, mandatory_criterion_unmet
    2. any uncertain -> human_review, uncertain_criterion
    3. all met, conf >= threshold -> auto_approve_candidate, all_criteria_met
    4. all met, conf <  threshold -> request_for_information, low_confidence

    There is no auto-deny branch. Denials always route to a clinician.
    """
    if not verdicts:
        return (Route.REQUEST_FOR_INFORMATION, "no_criteria_evaluated")
    if any(v.status == Status.UNMET for v in verdicts):
        return (Route.HUMAN_REVIEW, "mandatory_criterion_unmet")
    if any(v.status == Status.UNCERTAIN for v in verdicts):
        return (Route.HUMAN_REVIEW, "uncertain_criterion")
    if all(
        v.status == Status.MET and v.confidence >= CONFIDENCE_THRESHOLD
        for v in verdicts
    ):
        return (Route.AUTO_APPROVE_CANDIDATE, "all_criteria_met")
    return (Route.REQUEST_FOR_INFORMATION, "low_confidence")