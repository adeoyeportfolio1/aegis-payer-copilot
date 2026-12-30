# Evaluation Plan — Aegis Payer Prior Authorization Criteria Matching Copilot

How success is measured. Every metric below has a baseline (what the manual
workflow does today) and a target (what an AI-assisted system should achieve).

## Success metrics

| Metric | Baseline | Target | Current |
|---|---|---|---|
| Review time per request | 45–90 min | <10 min with AI assistance | Lab 4.x (pending) |
| Criteria matching accuracy | Manual | 90%+ on synthetic golden set | Lab 4.6 (pending) |
| Rationale groundedness | Manual | 95%+ valid citations | Lab 4.1 (implemented, not measured) |
| False approval on mandatory-unmet criteria | Unknown | 0% | Enforced by deterministic rule |
| Audit completeness | Partial | 100% (version + evidence + rationale) | Lab 4.4 (pending) |

## How each metric is defined and measured

### Review time per request

**What it measures:** The wall-clock time from receiving a PA request to
issuing a determination, with AI assistance vs. without.

**How to measure:** Time the four scripts end-to-end on a representative
synthetic case. The README's "How to run" section describes the commands.

**Baseline source:** 45–90 minutes is the range from published studies of
manual PA review (synthetic baseline, not measured on real data — this is a
portfolio project with synthetic data only).

**Target:** <10 minutes is achievable if the four scripts run in under
30 seconds combined and a human reviewer only needs to read the verdict
table (a few minutes) rather than the entire note and policy.

### Criteria matching accuracy

**What it measures:** The percentage of criteria for which the system's
verdict (met / unmet / uncertain) matches the ground truth.

**How to measure:** Build a **synthetic golden set** — a list of (clinical
note, policy, expected verdict per criterion) tuples where the expected
verdict is known by construction. Run the system on each case and compare.

**Target:** 90%+ on the golden set. The golden set itself is a deliverable
of Lab 4.6.

**Why 90% and not 100%:** The LLM's per-criterion verdict is fundamentally
nondeterministic. Some criteria are genuinely ambiguous in the note text.
A system that claims 100% would be hiding failures. 90% is achievable and
honest.

### Rationale groundedness

**What it measures:** The percentage of verdicts where the `evidence_quote`
is a verbatim (or near-verbatim) sentence from the clinical note.

**How to measure:**

1. For each verdict, check `evidence_quote` is a substring of the note
   (exact match after normalization).
2. If not exact, check for fuzzy match with a high similarity threshold.
3. Compute: (valid quotes) / (total verdicts) * 100.

**Target:** 95%+ of verdicts have a valid verbatim quote.

**Current status:** The Pydantic validator enforces that `status=met`
requires a non-trivial quote (length >= 5 chars). It does **not** yet verify
that the quote is actually a substring of the note. That verification is a
Lab 4.6 addition.

### False approval on mandatory-unmet criteria

**What it measures:** The rate at which the system recommends
`auto_approve_candidate` when any mandatory criterion is `unmet`.

**Target:** **0%**. This is the safety-critical metric.

**How to measure:** For each golden-set case with any unmet mandatory
criterion, assert the route is `human_review` (reason
`mandatory_criterion_unmet`), not `auto_approve_candidate`.

**Current status:** Guaranteed by construction. `aggregate_deterministic`
has:

    if any(v.status == Status.UNMET for v in verdicts):
        return (Route.HUMAN_REVIEW, "mandatory_criterion_unmet")

The check runs first in the rule priority chain. It cannot be bypassed by
a downstream rule. The `Route` enum has no `deny` member and no
`auto_approve_candidate` path from an `unmet` status.

**The safety-critical test:**
`test_unmet_beats_uncertain_and_low_confidence` in `test_aggregate.py` —
a single `unmet` verdict forces `human_review` even when the other criteria
are `met` with high confidence.

### Audit completeness

**What it measures:** The percentage of decisions where all three audit
fields are present:

- **Policy version** (`POL-MRI-001 v2.1`, effective `2026-01-01`)
- **Exact evidence cited** (a verbatim quote per criterion)
- **Confidence score** (0.0–1.0 per criterion)

**Target:** 100%.

**How to measure:** For each decision record, assert all three fields are
present and well-formed. A decision record without any of them is an audit
failure.

**Current status:** Lab 4.1 populates all three fields per criterion. The
decision record as a persistent log is a Lab 4.4 addition.

## The synthetic golden set (Lab 4.6)

The golden set is a list of test cases with known-correct expected outcomes.
Structure per case:

    {
      "case_id": "case-001",
      "clinical_note": "...",
      "policy_path": "data/policies/policy_73721.md",
      "expected_verdicts": [
        {"criterion_id": "C1", "status": "met", "min_confidence": 0.8},
        {"criterion_id": "C2", "status": "met", "min_confidence": 0.8},
        {"criterion_id": "C3", "status": "met", "min_confidence": 0.8}
      ],
      "expected_route": "auto_approve_candidate",
      "expected_reason": "all_criteria_met"
    }

The case set should cover every route:

| Case type | Count | Expected route |
|---|---|---|
| All criteria met, high confidence | 5 | `auto_approve_candidate` |
| Any mandatory criterion unmet | 5 | `human_review` (`mandatory_criterion_unmet`) |
| Any criterion uncertain | 3 | `human_review` (`uncertain_criterion`) |
| All met but low confidence | 2 | `request_for_information` (`low_confidence`) |
| Edge cases (empty note, missing fields) | 5 | Varies |

**Total: ~20 cases.**

## Current status by lab

| Lab | Metric | Status |
|---|---|---|
| 4.1 | Rationale groundedness (verdicts have quotes) | Implemented, not measured |
| 4.2 | False approval on mandatory-unmet | Enforced by rule, tested by `test_unmet_beats_uncertain_and_low_confidence` |
| 4.4 | Audit completeness | Pending |
| 4.6 | Criteria matching accuracy | Pending (golden set itself is a 4.6 deliverable) |

## What the evaluation is NOT

- It is not a benchmark against real payer data. This project uses
  synthetic data only — real PHI is out of scope.
- It is not a guarantee of accuracy on unseen cases. The golden set is
  hand-crafted by the author; it can encode the author's assumptions.
- It is not a claim that the system is production-ready. It is a claim
  that the system's behavior is **testable** and that its safety-critical
  invariants are **enforced by code**.