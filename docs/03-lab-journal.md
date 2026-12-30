# Lab Journal — Aegis Payer Prior Authorization Criteria Matching Copilot

The order in which the system was built, one lab at a time. Each entry notes
what was built, why, which files it lives in, and what was learned.

## Phase 1 — Domain foundations

### Lab 0.1 — Business problem, architecture, README

**Built:** README with the problem statement, architecture diagram, and
success metrics. `docs/01-business-problem.md`, `docs/02-architecture.md`.

**Why:** Before writing code, establish what question the system answers and
what "success" would look like. Without those, the rest of the labs have no
selection criteria.

**Key decision:** The README commits to specific, testable claims — "never
auto-denies", "deterministic aggregation", "version-pinned retrieval" —
before any code exists. That makes the labs accountable to the claims.

**Files:** `README.md`, `docs/01-business-problem.md`, `docs/02-architecture.md`

### Lab 1.1 — The PA lifecycle

**Built:** `docs/07-pa-lifecycle.md` — the eight steps a reviewer performs,
mapped to where the AI assists and where the human must stay in the loop.

**Why:** Understand the workflow before automating any part of it. The
mapping tells you which steps are safe to assist and which are not.

**Key decision:** Step 7 ("issue a determination") is the boundary — the AI
can recommend approve / pend, but denial routes to a clinician. That boundary
was decided here, not in code.

**Files:** `docs/07-pa-lifecycle.md`

### Lab 1.2 — CPT / ICD-10 code lookup and PA logic

**Built:** `code_lookup.py` — deterministic lookup of CPT codes and their
associated PA rules. Given a CPT code and an ICD-10 diagnosis, return
"PA required + policy ID" or "auto-approve" or "route to human review".

**Why:** Demonstrate the deterministic outer shell. The LLM comes later;
first, a pure-Python lookup that is trivially testable.

**Key decision:** No LLM call in this lab. The code lookup is pure Python,
so it can be validated without any nondeterminism. This is the "deterministic
outer shell" the LLM will plug into later.

**Files:** `code_lookup.py`, `data/codes.json`

**Sample output:**


### Lab 1.3 — Synthetic medical policy (MRI, CPT 73721)

**Built:** `data/policies/policy_73721.md` — a fully synthetic medical policy
modeled on real payer policy structure: policy ID, version, effective date,
numbered criteria, exclusions, documentation requirements.

**Why:** The policy is the ground truth for what "met" means. Before the LLM
can evaluate criteria, the criteria have to exist in a structure the system
can reason about.

**Key decision:** The policy has **three numbered criteria**, one of them
mandatory (Criterion 2: at least 6 weeks of conservative therapy). The
mandatory flag is what the deterministic aggregator will later use to
guarantee "never auto-approves on an unmet mandatory criterion".

**Files:** `data/policies/policy_73721.md`

### Lab 1.4 — CMS-0057-F regulatory constraints

**Built:** `docs/08-regulatory-constraints.md` — the four CMS-0057-F rules
that shape the architecture.

**Why:** The regulatory constraints are not background reading — they
directly drive design decisions (the never-deny rule, the audit log
requirement, the 72-hour routing).

**Key decision:** Every design principle in the README can be traced to a
specific CMS-0057-F clause. That traceability is what makes the design
defensible to a payer compliance reviewer.

**Files:** `docs/08-regulatory-constraints.md`

## Phase 2 — Structured extraction

### Lab 2.1 — Structured clinical extraction

**Built:** `extract_clinical.py` — Groq LLM call that extracts structured
clinical facts from a free-text request. Output is validated JSON with
specific keys: `patient_age`, `diagnosis_code`, `conservative_therapy_weeks`,
`physical_exam_findings`, `procedure_requested`.

**Why:** Before the system can evaluate criteria, it needs the facts. The
free-text note is what a provider submits; the structured dict is what
the evaluation layer consumes.

**Key decision:** Use `response_format={"type": "json_object"}` to force
strict JSON output. The alternative — parse free text — is fragile and
would fail repeatedly. With structured output, the only failure mode is
a schema violation, which a retry can fix.

**Files:** `extract_clinical.py`

**Sample output:**


## Phase 3 — Policy retrieval

### Lab 3.1 — RAG pipeline for policy criteria evaluation

**Built:** `rag_policy.py` — reads the policy file, calls the LLM to evaluate
the clinical note against the criteria, and prints a recommendation.

**Why:** First end-to-end pass at "given a note and a policy, decide if the
criteria are met". The output is booleans (`criterion_1_met` etc.) plus a
free-text reasoning string.

**Key decision (prototype, not final):** This lab is deliberately naive —
one prompt, three booleans, no evidence quotes, no per-criterion structure.
The next labs replace it. The lab's value is showing the shape of the
problem, not solving it.

**Known limitations (fixed in 4.1):**
- No evidence quote per criterion → rationale not audit-grade
- No per-criterion status enum → no `uncertain` option
- No confidence score → no gating for auto-approval
- No citation to policy version → rationale not defensible on appeal
- Aggregation decision is inside the same LLM prompt → not deterministic

**Files:** `rag_policy.py`

## Phase 4 — Criterion evaluation, aggregation, routing

### Lab 4.1 — Criterion-by-criterion evaluation with cited evidence

**Built:** `evaluate_criteria.py` — for each policy criterion, call the LLM
to produce a structured verdict with:
- `status`: `met` | `unmet` | `uncertain`
- `evidence_quote`: verbatim sentence from the note (required for `met`)
- `citation`: policy ID + version + effective date (server-controlled, not LLM-generated)
- `confidence`: 0.0-1.0
- `reasoning`: one-sentence explanation

**Why:** This is the lab that makes the README's claims true. Every design
principle was previously a claim in prose; now it is enforced by code.

**Key decisions:**
- **Pydantic `model_validator`** enforces `status=met` requires a non-trivial
  `evidence_quote`. A verdict cannot be marked met without a quote.
- **Server-controlled citation**: the model is never trusted to invent the
  citation. The server sets it from the parsed policy metadata.
- **Re-prompt on validation failure**: if the LLM returns JSON that fails
  validation, append the error to the message history and retry once.
- **One LLM call per criterion** (not one call for all criteria): allows
  per-criterion retry on failure, and makes each verdict independent.

**Files:** `evaluate_criteria.py`

**Sample output:**


### Lab 4.2 — Deterministic aggregation + pytest suite

**Built:**
- `aggregate.py` — `Status`, `Route`, `CriterionVerdict` (Pydantic), and
  `aggregate_deterministic`. The aggregation function takes a list of
  verdicts and returns `(Route, reason)` via pure Python rules:
  - Any `unmet` → `human_review` (`mandatory_criterion_unmet`)
  - Any `uncertain` → `human_review` (`uncertain_criterion`)
  - All `met` and confidence >= 0.8 → `auto_approve_candidate` (`all_criteria_met`)
  - Otherwise → `request_for_information` (`low_confidence`)
- `test_aggregate.py` — 20 pytest cases covering every route branch, rule
  priority, the never-deny invariant, and Pydantic validation.
- `evaluate_criteria.py` refactored to import from `aggregate.py`.

**Why:** Separate the deterministic decision layer from the LLM layer. The
LLM's job is per-criterion verdicts. The routing decision is a Python rule
so it is reproducible, testable, and cannot silently invert "never auto-denies".

**Key decisions:**
- **`Route` enum has no `deny` member.** The "never auto-denies" invariant
  is enforced by a type, not by a comment. `test_route_enum_has_no_deny_member`
  fails if anyone adds one.
- **Rule priority is explicit and tested.** `unmet` beats `uncertain` beats
  `low-confidence`. `test_unmet_beats_uncertain_and_low_confidence` pins
  this so a refactor cannot silently reorder the branches.
- **Confidence threshold is a named constant.** `CONFIDENCE_THRESHOLD = 0.8`
  in `aggregate.py`. `test_confidence_at_threshold_is_auto_approve` and
  `test_confidence_below_threshold_is_rfi` cover both sides of the boundary.

**Files:** `aggregate.py`, `test_aggregate.py`, `evaluate_criteria.py`

**Test results:**


## Roadmap — what comes next

### Lab 4.3 — LangGraph routing across the three outcomes
Not yet built. Plan: wrap `extract -> retrieve -> evaluate -> aggregate -> route`
into a `StateGraph`, with `aggregate_deterministic` becoming the conditional
edge router.

### Lab 4.4 — Audit log
Not yet built. Plan: every decision record carries policy version, cited
evidence, and confidence score — generated as a byproduct of the route, not
hand-typed.

### Lab 4.5 — Reviewer dashboard
Not yet built. Plan: a simple UI that shows per-criterion verdicts, evidence
quotes, citations, and the deterministic route, with a "clinician override"
button that logs the override reason.

### Lab 4.6 — Evaluation report + synthetic golden set
Not yet built. Plan: a set of ~20 synthetic cases with known-correct verdicts
and routes. Assert the system's output matches on the golden set.

### Lab 5.x — Hybrid retrieval, PII gateway, version-pinning hardening
Not yet built.

## What is deliberately not built

- **Auto-denial.** Technically easy, legally disqualifying under CMS-0057-F.
  The system emits `approve` or `pend`; denial always routes to a clinician.
- **LLM-controlled final route.** Verdicts come from the LLM; routing is
  Python. A routing decision made by a model is neither reproducible nor
  testable.
- **Trust a verdict with no quote.** The Pydantic validator rejects any
  `met`/`unmet` whose `evidence_quote` isn't a verbatim sentence from the
  request, and re-prompts with the validation error.