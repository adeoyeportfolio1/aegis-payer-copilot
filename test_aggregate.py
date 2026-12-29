"""
Lab 4.2 - unit tests for the deterministic aggregator.

Run:  pytest test_aggregate.py -v
"""

from __future__ import annotations

import pytest

from aggregate import (
    CONFIDENCE_THRESHOLD,
    CriterionVerdict,
    Route,
    Status,
    aggregate_deterministic,
)


def make_verdict(
    *,
    cid: str = "C1",
    status: Status = Status.MET,
    confidence: float = 0.95,
    evidence_quote: str = "Patient has completed 8 weeks of physical therapy.",
) -> CriterionVerdict:
    return CriterionVerdict(
        criterion_id=cid,
        criterion_text="a criterion",
        status=status,
        evidence_quote=evidence_quote,
        citation="POL-MRI-001 v2.1 (effective 2026-01-01) - Criterion " + cid,
        confidence=confidence,
        reasoning="placeholder",
    )


# ---- Route selection -------------------------------------------------


def test_all_met_high_confidence_is_auto_approve():
    verdicts = [make_verdict(cid=f"C{i}") for i in range(1, 4)]
    route, reason = aggregate_deterministic(verdicts)
    assert route == Route.AUTO_APPROVE_CANDIDATE
    assert reason == "all_criteria_met"


def test_any_unmet_routes_to_human_review():
    verdicts = [
        make_verdict(cid="C1"),
        make_verdict(cid="C2", status=Status.UNMET, evidence_quote=""),
        make_verdict(cid="C3"),
    ]
    route, reason = aggregate_deterministic(verdicts)
    assert route == Route.HUMAN_REVIEW
    assert reason == "mandatory_criterion_unmet"


def test_any_uncertain_routes_to_human_review():
    verdicts = [
        make_verdict(cid="C1"),
        make_verdict(cid="C2", status=Status.UNCERTAIN, confidence=0.55),
        make_verdict(cid="C3"),
    ]
    route, reason = aggregate_deterministic(verdicts)
    assert route == Route.HUMAN_REVIEW
    assert reason == "uncertain_criterion"


def test_low_confidence_all_met_routes_to_rfi():
    verdicts = [
        make_verdict(cid="C1", confidence=0.5),
        make_verdict(cid="C2", confidence=0.6),
        make_verdict(cid="C3", confidence=0.7),
    ]
    route, reason = aggregate_deterministic(verdicts)
    assert route == Route.REQUEST_FOR_INFORMATION
    assert reason == "low_confidence"


def test_confidence_at_threshold_is_auto_approve():
    verdicts = [make_verdict(cid="C1", confidence=CONFIDENCE_THRESHOLD)]
    route, _ = aggregate_deterministic(verdicts)
    assert route == Route.AUTO_APPROVE_CANDIDATE


def test_confidence_below_threshold_is_rfi():
    verdicts = [make_verdict(cid="C1", confidence=CONFIDENCE_THRESHOLD - 0.01)]
    route, _ = aggregate_deterministic(verdicts)
    assert route == Route.REQUEST_FOR_INFORMATION


def test_empty_verdicts_is_rfi():
    route, reason = aggregate_deterministic([])
    assert route == Route.REQUEST_FOR_INFORMATION
    assert reason == "no_criteria_evaluated"


# ---- Rule priority ---------------------------------------------------


def test_unmet_beats_uncertain_and_low_confidence():
    verdicts = [
        make_verdict(cid="C1", status=Status.UNMET, evidence_quote="", confidence=0.9),
        make_verdict(cid="C2", status=Status.UNCERTAIN, confidence=0.3),
        make_verdict(cid="C3", confidence=0.4),
    ]
    route, reason = aggregate_deterministic(verdicts)
    assert route == Route.HUMAN_REVIEW
    assert reason == "mandatory_criterion_unmet"


def test_uncertain_beats_low_confidence():
    verdicts = [
        make_verdict(cid="C1", status=Status.UNCERTAIN, confidence=0.5),
        make_verdict(cid="C2", confidence=0.4),
    ]
    route, reason = aggregate_deterministic(verdicts)
    assert route == Route.HUMAN_REVIEW
    assert reason == "uncertain_criterion"


# ---- The "never auto-denies" invariant -------------------------------


@pytest.mark.parametrize(
    "statuses",
    [
        [Status.UNMET, Status.UNMET, Status.UNMET],
        [Status.MET, Status.UNMET, Status.MET],
        [Status.UNCERTAIN, Status.UNMET, Status.MET],
        [Status.MET, Status.MET, Status.MET],
        [Status.UNCERTAIN, Status.UNCERTAIN, Status.UNCERTAIN],
    ],
)
def test_no_route_is_deny(statuses):
    verdicts = [
        make_verdict(
            cid=f"C{i+1}",
            status=s,
            evidence_quote="" if s == Status.UNMET else "quote here",
            confidence=0.95 if s == Status.MET else 0.5,
        )
        for i, s in enumerate(statuses)
    ]
    route, _ = aggregate_deterministic(verdicts)
    assert route != "deny"
    assert route in {
        Route.AUTO_APPROVE_CANDIDATE,
        Route.HUMAN_REVIEW,
        Route.REQUEST_FOR_INFORMATION,
    }


def test_route_enum_has_no_deny_member():
    values = {r.value for r in Route}
    assert "deny" not in values
    assert values == {
        "auto_approve_candidate",
        "human_review",
        "request_for_information",
    }


# ---- CriterionVerdict validation -------------------------------------


def test_met_without_quote_is_rejected():
    with pytest.raises(ValueError, match="evidence_quote"):
        make_verdict(cid="C1", status=Status.MET, evidence_quote="")


def test_met_with_short_quote_is_rejected():
    with pytest.raises(ValueError, match="evidence_quote"):
        make_verdict(cid="C1", status=Status.MET, evidence_quote="ab")


def test_unmet_without_quote_is_allowed():
    v = make_verdict(cid="C1", status=Status.UNMET, evidence_quote="")
    assert v.status == Status.UNMET


def test_confidence_below_zero_is_rejected():
    with pytest.raises(ValueError):
        make_verdict(cid="C1", confidence=-0.1)


def test_confidence_above_one_is_rejected():
    with pytest.raises(ValueError):
        make_verdict(cid="C1", confidence=1.1)