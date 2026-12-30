# Aegis: Payer Prior Authorization Criteria Matching Copilot

> A synthetic-data-only GenAI system that extracts clinical facts from prior authorization requests, retrieves the correct versioned medical policy, evaluates each criterion with cited evidence, and routes the case while leaving every consequential decision deterministic and human-governed. **It never auto-denies.**

[![Python](https://img.shields.io/badge/Python-3.14-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Groq](https://img.shields.io/badge/LLM-Groq-F55036)](https://groq.com/)
[![Pydantic](https://img.shields.io/badge/Validation-Pydantic%20v2-E92063)](https://docs.pydantic.dev/)
[![Tests](https://img.shields.io/badge/tests-20%20passed-success)]()
[![Status](https://img.shields.io/badge/Labs%20complete-0.1%20to%204.2-success)]()
[![Data](https://img.shields.io/badge/Data-100%25%20Synthetic-blueviolet)]()

**Status:** Labs 0.1 to 4.2 complete. **Next:** Lab 4.3, LangGraph routing.

> ⚠️ **Synthetic data only.** No real PHI, member data, or payer policies. Portfolio and learning project. Not a production system.

---

## Why I built this

I have read too many prior authorization denials that do not say which criterion failed. They say "does not meet medical necessity" and leave it at that. So the question I set out to answer was narrower than "can an LLM do prior authorization":

> Can an LLM extract clinical facts, retrieve the right versioned policy, evaluate each criterion with a **verbatim evidence quote**, and route the case, while the **final decision** is a Python rule I can test?

I do not want a model to be the last thing standing between a patient and a delay. So the LLM does the reading and the mapping, and the routing decision is a deterministic Python function with 20 tests and zero LLM imports. That boundary is the whole project.

The other thing I wanted: a system that **cannot auto-deny by construction**. Not "should not". Cannot. That means the `Route` enum has no `deny` member, and a test fails if anyone adds one.

## Three things I committed to before writing any code

Before the first Groq call, I wrote down what the system would and would not do:

1. **It will never auto-deny.** The system can emit `auto_approve_candidate`, `human_review`, or `request_for_information`. It cannot emit `deny`. That is enforced by `Route` in `aggregate.py`, a `StrEnum` with exactly three members, plus `test_route_enum_has_no_deny_member` in `test_aggregate.py`, which asserts `{r.value for r in Route} == {"auto_approve_candidate", "human_review", "request_for_information"}`. If anyone adds `DENY = "deny"`, the test fails.

2. **The final route is a Python rule, not an LLM call.** The LLM produces per-criterion verdicts. `aggregate_deterministic` produces the route. It is pure Python: no `groq` import, no `openai` import, no network calls. 20 pytest cases cover every branch. A model-in-the-loop route would be non-reproducible, non-testable, and could not guarantee the first commitment.

3. **Every `met` verdict carries a verbatim evidence quote.** The Pydantic model validator `CriterionVerdict.met_requires_quote()` in `aggregate.py` raises `ValidationError` if `status=met` and `len(evidence_quote.strip()) < 5`. The verdict is rejected, the prompt is retried with the error appended, and if it fails again the whole call fails. No silent bad data.

Everything else in the architecture follows from those three.

## The three decisions I would point to first in a code review

If you only read one file, read **`aggregate.py`**. The three decisions below are the ones I would highlight:

### 1. `Route` has no `deny` member (`aggregate.py`)

```python
class Route(StrEnum):
    AUTO_APPROVE_CANDIDATE = "auto_approve_candidate"
    HUMAN_REVIEW = "human_review"
    REQUEST_FOR_INFORMATION = "request_for_information"
```

There is no `DENY`. Not by convention, by type. `aggregate_deterministic` returns one of these three, and there is no code path that can return anything else. `test_route_enum_has_no_deny_member` fails if anyone adds a fourth member that says "deny".

The safety property is enforced by the type system, not by a comment or a prompt instruction. A prompt injection cannot add a `deny` branch because there is no `deny` branch to add.

### 2. Citation is set server-side, not by the LLM (`evaluate_criteria.py`)

In `evaluate_criterion()`:

```python
data = json.loads(raw)
data["criterion_id"] = criterion["id"]
data["criterion_text"] = criterion["text"]
data["citation"] = citation
return CriterionVerdict(**data)
```

The model produces `status`, `evidence_quote`, `confidence`, and `reasoning`. The server produces `criterion_text` and `citation`. **The model is never trusted to invent the policy version or effective date.** `citation` is built from `load_policy_metadata()` reading the actual policy file. The model cannot hallucinate "v2.1" when the policy is v3.0.

### 3. `met` requires a non-trivial evidence quote (`aggregate.py`)

```python
@model_validator(mode="after")
def met_requires_quote(self):
    if self.status == Status.MET and len(self.evidence_quote.strip()) < 5:
        raise ValueError(
            "status=met requires a non-trivial evidence_quote "
            "(a verbatim sentence or fragment from the clinical note)"
        )
    return self
```

A `met` verdict with an empty quote cannot survive Pydantic validation. When that happens in `evaluate_criterion()`, the error string is appended to the message history and the call retries once with the error visible to the model. If it fails again, the exception propagates.

This is the mechanism that turns the rationale into an audit-grade record. A denial that goes to appeal needs to say *this sentence* satisfied *this criterion* in *this policy version*. The validator makes it impossible for the record to be silent on the quote.

## What I actually built, lab by lab, with the real output

### Lab 0.1: Nailing down the problem before writing any code

`docs/01-business-problem.md`. Root cause: **the evidence to criterion mapping is done implicitly, in a human's head, against an unpinned policy version, with no structured record of the linkage.** Every design decision in this project is a countermeasure to that.

### Lab 1.1: Mapping the PA lifecycle

`docs/07-pa-lifecycle.md`, the eight manual steps a reviewer performs, mapped to where the AI assists and where the human must stay in the loop. The line that mattered: **step 7 (issue a determination)** is the boundary. AI recommends; denial routes to a clinician.

### Lab 1.2: The deterministic outer shell

`code_lookup.py`, pure Python, no LLM. Given a CPT code and a diagnosis, return "PA required plus policy ID" or "auto-approve" or "route to human review".

```
Scenario 1: Valid MRI
PA required for CPT 73721. Policy: POL-MRI-001. Diagnosis M17.11 is covered.

Scenario 2: MRI with wrong diagnosis
PA required for CPT 73721. Diagnosis R51 is NOT in the covered list. Route to human review (potential denial).

Scenario 3: Standard Office Visit
CPT 99213 does not require prior authorization. Auto-approve.
```

I built this before touching an LLM so that the deterministic shell existed first. No API call, no nondeterminism, no excuse for a bug.

### Lab 1.3: The synthetic medical policy that the whole system is tested against

`data/policies/policy_73721.md`. 3 numbered criteria, **one mandatory** (C2, failed at least 6 weeks of conservative therapy), policy ID `POL-MRI-001`, version 2.1, effective `2026-01-01`. Structured the way a real payer policy is: IDs, versions, effective dates, numbered criteria.

I made C2 mandatory on purpose. It is the case the aggregator has to handle with 100% reliability: "never auto-approve on an unmet mandatory criterion". That single rule is `test_unmet_beats_uncertain_and_low_confidence` in `test_aggregate.py`.

### Lab 1.4: The regulatory constraints that actually drive the design

`docs/08-regulatory-constraints.md`, four CMS-0057-F rules that map to four design decisions:

| CMS-0057-F clause | Design decision |
|---|---|
| 7-day and 72-hour decision timeline | Low-confidence routes to human immediately, not retried |
| FHIR APIs by Jan 2027 | Data models eventually map to `Claim`, `ClaimResponse`, `ServiceRequest` |
| Human clinician reviews any denial | `Route` enum has no `deny` member |
| Specific denial reasons | Every decision logs policy version plus evidence plus confidence |

Every design principle in this project traces to a specific clause. That traceability is what makes it defensible to a payer compliance reviewer.

### Lab 2.1: First Groq call, structured extraction

`extract_clinical.py`, first LLM call. `response_format={"type": "json_object"}` into a fixed schema: `patient_age`, `diagnosis_code`, `conservative_therapy_weeks`, `physical_exam_findings`, `procedure_requested`.

```
Sending note to AI for extraction...
{"patient_age":45,"diagnosis_code":"M17.11","conservative_therapy_weeks":8,
 "physical_exam_findings":"joint effusion","procedure_requested":"MRI right knee"}
```

The trickiest thing: making it not hallucinate. Using structured output instead of parsing free text meant the failure mode became "JSON that does not match the schema", which Pydantic catches, instead of "a paragraph with numbers somewhere in it". A much better failure mode.

### Lab 3.1: The naive RAG pass, and why Labs 4.1 and 4.2 exist

`rag_policy.py`, read the policy, call the LLM, ask for three booleans plus a reasoning string. Output: `{"criterion_1_met":true,"criterion_2_met":true,"criterion_3_met":true,"reasoning":"..."}`.

I kept this file because it is the shape of the problem. **Its limitations are exactly why Labs 4.1 and 4.2 exist:**

- No per-criterion evidence quote, so the rationale is not audit-grade
- No `uncertain` status, so the model has to pick between true and false even when the note is ambiguous
- No confidence score, so no gating for auto-approval
- No citation to policy version, so the rationale is not defensible on appeal
- Aggregation decision lives inside the LLM prompt, so it is not deterministic, not testable

Every one of those became a design decision in the next two labs.

### Lab 4.1: Per-criterion evaluation with cited evidence

`evaluate_criteria.py`, for each criterion, **one LLM call** producing:

```python
CriterionVerdict(
    criterion_id="C1",
    criterion_text="Diagnosis: documented diagnosis of osteoarthritis (ICD-10 M17.11) or knee sprain (ICD-10 S83.241A).",
    status="met",                  # met | unmet | uncertain
    evidence_quote="Diagnosis: M17.11.",
    citation="POL-MRI-001 v2.1 (effective 2026-01-01) - Criterion C1",
    confidence=0.98,
    reasoning="..."
)
```

Three decisions made this lab work:

- **One LLM call per criterion, not one call for all criteria.** Allows per-criterion retry. Each verdict is independent, so a validation failure on C2 does not force re-evaluation of C1 and C3.
- **Server-controlled citation.** The model produces `status`, `evidence_quote`, `confidence`, `reasoning`, never the policy version. `citation` comes from `load_policy_metadata()` reading the policy file.
- **Pydantic `model_validator`** with `status=met` requiring `len(evidence_quote.strip()) >= 5`. If validation fails, the error is appended to the message history and the call retries once with the error visible to the model.

Real output on the MRI 73721 case:

```
Policy: POL-MRI-001 v2.1 (effective 2026-01-01)

-> Evaluating C1: Diagnosis: documented diagnosis of osteoarthritis (ICD-10 M1...
   MET       conf=0.98
   quote: 'Diagnosis: M17.11.'
   cite : POL-MRI-001 v2.1 (effective 2026-01-01) - Criterion C1

-> Evaluating C2: Conservative Therapy: failed at least 6 weeks of conservativ...
   MET       conf=0.98
   quote: 'Patient has completed 8 weeks of physical therapy with no significant improvement.'
   cite : POL-MRI-001 v2.1 (effective 2026-01-01) - Criterion C2

-> Evaluating C3: Physical Exam: documented physical exam showing joint effusi...
   MET       conf=0.98
   quote: 'Physical exam shows joint effusion.'
   cite : POL-MRI-001 v2.1 (effective 2026-01-01) - Criterion C3

============================================================
DETERMINISTIC ROUTE (Lab 4.2, pure Python, no LLM)
============================================================
  route  : auto_approve_candidate
  reason : all_criteria_met
  (system never auto-denies; denials always route to a clinician)
```

### Lab 4.2: Deterministic aggregation plus 20 pytest cases

`aggregate.py`, `Status`, `Route`, `CriterionVerdict` (Pydantic), and `aggregate_deterministic`:

```python
def aggregate_deterministic(
    verdicts: list[CriterionVerdict],
) -> tuple[Route, str]:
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
```

`test_aggregate.py`: 20 cases, all passing, 0.33s. The two that matter most:

- **`test_unmet_beats_uncertain_and_low_confidence`**: a single `unmet` verdict forces `human_review` even when the other criteria are `met` with high confidence. This is the regression guard for the never-auto-deny invariant. If someone reorders the `if` branches, this test fails.
- **`test_route_enum_has_no_deny_member`**: asserts `{r.value for r in Route} == {"auto_approve_candidate", "human_review", "request_for_information"}`. If someone adds `DENY = "deny"`, this test fails.

The `Route` enum has no deny member, so no code path, including a prompt injection, can produce one.

## What I would do differently next time

Two things, both about sequencing rather than code:

- **I built the golden set last. It should have been second-to-last.** Labs 4.1 and 4.2 are tested against the running MRI 73721 case, not against a set of cases with known-correct verdicts. The golden set is Lab 4.6. If I had built it before Lab 4.1, every verdict in 4.1 could have been checked against a known-correct answer from the start. As it is, "works on MRI 73721" is a much weaker claim than "works on 20 cases with known answers".
- **I set up pytest in Lab 4.2, not Lab 1.2.** `code_lookup.py` has zero tests despite being pure Python and deterministic. I should have added `test_code_lookup.py` the day I wrote `code_lookup.py`. The tests I added in 4.2 are good, but they cover one file. Testing every deterministic module would have been better.

One more honest gap:

- **The evidence-quote validator checks length, not truth.** `CriterionVerdict.met_requires_quote()` enforces `len(evidence_quote.strip()) >= 5`, so a `met` verdict must carry a quote of some size. It does **not** yet verify that the quote is a substring of the clinical note. A hallucinated sentence would pass. That check is a Lab 4.6 addition.

If I built this again: golden set first, then the LLM calls, then the deterministic layer that has to work against the golden set.

## What is not built yet, and why

| Lab | Title | Why it is not done |
|---|---|---|
| **4.3** | **LangGraph routing** | **Next.** Wraps `extract`, `retrieve`, `evaluate`, `aggregate`, `route` in a `StateGraph`. `aggregate_deterministic` becomes the conditional edge router. |
| 4.4 | Audit log | Needs 4.3's state shape. Every decision record: policy version, evidence quotes, confidence. |
| 4.5 | Reviewer dashboard | Needs 4.4's audit records. |
| 4.6 | Golden set and evaluation report | See "What I would do differently". |
| 5.x | Hybrid retrieval (vector plus keyword), PII gateway, version pinning hardening | After 4.x. |

## How to run

```powershell
git clone https://github.com/adeoyeportfolio1/aegis-payer-copilot
cd aegis-payer-copilot
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# Add your Groq key (synthetic data only, no PHI)
"GROQ_API_KEY=your_key_here" | Set-Content .env

# Verify each stage
python first_ai_call_groq.py       # Groq responds
python code_lookup.py              # CPT/ICD-10 to policy lookup
python extract_clinical.py         # structured facts from synthetic request
python rag_policy.py               # policy criteria evaluation (naive)
python evaluate_criteria.py        # per-criterion verdicts with citations
pytest test_aggregate.py -v        # 20/20 should pass
```

Tested on Windows PowerShell with Python 3.14.

## Repository layout

```
aegis-payer-copilot/
├── README.md
├── requirements.txt
├── .env                          gitignored, GROQ_API_KEY
├── first_ai_call_groq.py         Lab 0.1, prove Groq integration
├── code_lookup.py                Lab 1.2, CPT/ICD-10 lookup and PA logic
├── extract_clinical.py           Lab 2.1, structured extraction
├── rag_policy.py                 Lab 3.1, policy criteria evaluation (naive)
├── evaluate_criteria.py          Lab 4.1, per-criterion verdicts with citations
├── aggregate.py                  Lab 4.2, deterministic aggregation
├── test_aggregate.py             Lab 4.2, 20 pytest cases
├── data/
│   ├── codes.json
│   └── policies/
│       └── policy_73721.md       synthetic MRI policy, 3 criteria, v2.1
└── docs/
    ├── 01-business-problem.md
    ├── 02-architecture.md
    ├── 03-lab-journal.md
    ├── 04-prompt-journal.md
    ├── 05-evaluation-plan.md
    ├── 06-decisions-and-tradeoffs.md
    ├── 07-pa-lifecycle.md
    └── 08-regulatory-constraints.md
```

## Copyright and usage

Copyright (C) Adeleke Adeoye. All rights reserved.
Synthetic data only. No real PHI, member data, or payer policies.