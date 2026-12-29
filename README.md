# Aegis Payer Prior Authorization Criteria Matching Copilot

> A synthetic-data-only GenAI system that extracts clinical facts from prior authorization requests, retrieves the correct versioned medical policy, evaluates each criterion with cited evidence, and routes cases to auto-approval, human clinical review, or request-for-information â€” with an audit-grade record of every decision. **The system never auto-denies.**

[![Python](https://img.shields.io/badge/Python-3.14-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Groq](https://img.shields.io/badge/LLM-Groq-F55036)](https://groq.com/)
[![Pydantic](https://img.shields.io/badge/Validation-Pydantic%20v2-E92063)](https://docs.pydantic.dev/)
[![Status](https://img.shields.io/badge/Labs%20complete-0.1%20%E2%86%92%203.1-success)]()
[![Data](https://img.shields.io/badge/Data-100%25%20Synthetic-blueviolet)]()

**Status:** Labs 0.1â€“3.1 complete â€” domain foundations, code mapping, structured clinical extraction, and version-pinned policy retrieval. **Next:** Lab 4.1, criterion-by-criterion evaluation with cited evidence.

> âš ï¸ **Synthetic data only.** No real PHI, no real member data, no real payer policies. Portfolio and learning project. Not a production system.

---

## The problem, in three sentences

A prior authorization reviewer reads provider documentation, finds the right medical policy **and the right version of it**, checks each policy criterion against the clinical evidence, and writes a rationale that must survive appeal. Average review time is **45â€“90 minutes**, roughly **20% of requests lack the documentation needed to decide**, and policies change often enough that reviewers sometimes apply an outdated version. CMS-0057-F now mandates hard decision timelines (7 days standard, 72 hours expedited), FHIR-based PA APIs by January 2027, human clinician review of any denial, and specific written denial reasons â€” all of which the manual workflow struggles to guarantee.

This project asks a narrow, defensible question: **can an LLM-assisted system make the evidenceâ†”criterion mapping explicit, version-pinned, and auditable â€” while keeping every consequential decision deterministic and human-governed?**

---

## Design principles

| Design choice | Why it is the right call |
|---|---|
| **Never auto-denies.** The system emits `approve` or `pend`; denials always route to a clinician with a recommended rationale. | CMS-0057-F Â§3 requires a qualified clinician to review any denial. A demo that auto-denies is legally un-deployable in a real payer. |
| **The final route is a Python rule, not an LLM call.** Per-criterion verdicts come from the model; the routing decision comes from deterministic code. | A routing decision made by a model is neither reproducible nor testable, and cannot guarantee "never auto-denies." A rule is all three. |
| **Every verdict carries a verbatim evidence quote.** A `met`/`unmet` without a quote is rejected by the Pydantic validator and re-prompted with the error. | This is what turns a rationale into an audit-grade record â€” the exact thing CMS asks for when a denial is appealed. |
| **Policy retrieval is version-pinned and metadata-filtered** by `(cpt_code, plan, effective_date)`, not similarity-only. | Similarity search will happily return the right policy's wrong version. Wrong-version drift is the single biggest appeal risk in PA review. |
| **Synthetic data is a hard constraint.** Every policy, code, and request in the repo is generated. | No PHI ever touches the pipeline. Every example is reproducible and inspectable in full. |

---

## The three hard parts

### 1. The deterministic route

After per-criterion verdicts are produced, the route is decided by pure Python:

```python
if any(v.status == "unmet" and v.mandatory for v in verdicts):
    return Route("human_review", reason="mandatory_criterion_unmet")
elif all(v.status == "met" and v.confidence > 0.8 for v in verdicts):
    return Route("auto_approve_candidate")
elif any(v.status == "uncertain" for v in verdicts):
    return Route("human_review", reason="uncertain_criterion")
else:
    return Route("request_for_information")
```

The LLM is allowed to be uncertain. The **route** is not â€” it is a rule, so it is testable, reproducible, and cannot silently invert "never auto-denies." A model-in-the-loop route would be none of those.

### 2. The validated quote

The model returns strict JSON. If `evidence_quote` is missing, or `status` is not one of `{met, unmet, uncertain}`, the validator rejects the response and the prompt is retried with the validation error appended. The consequence: **a criterion cannot be marked `met` without a verbatim sentence from the request that supports it.** That is what makes the rationale survive appeal.

### 3. The pinned version

Retrieval is filtered by `effective_date <= request_date < next_effective_date` *before* any text matching. A reviewer on 2024-03-15 must retrieve `v2024.1`, not `v2023.4`. That single filter is the difference between "policy search" and "policy retrieval a payer can defend on appeal."

---

## Architecture

```text
                    PA Request (synthetic FHIR / JSON)
                                 â”‚
                                 â–¼
                    PII sanitization gateway  (synthetic-only guard)
                                 â”‚
                                 â–¼
            â”Œâ”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”
            â”‚  extract_clinical.py   (Lab 2.1 âœ…)     â”‚  Groq + Pydantic
            â”‚  Structured clinical facts + confidence â”‚
            â””â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”¬â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”˜
                             â”‚
                             â–¼
            â”Œâ”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”
            â”‚  rag_policy.py         (Lab 3.1 âœ…)     â”‚  metadata-filtered
            â”‚  Version-pinned policy criteria         â”‚  retrieval by
            â”‚  by (CPT, plan, effective_date)         â”‚  code and plan
            â””â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”¬â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”˜
                             â”‚
                             â–¼
            â”Œâ”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”
            â”‚  evaluate_criteria.py  (Lab 4.1 â€” next) â”‚  per-criterion
            â”‚  Verdicts with verbatim evidence +      â”‚  verdicts,
            â”‚  citation; Pydantic-validated, re-promptâ”‚  strict JSON
            â””â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”¬â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”˜
                             â”‚
                             â–¼
            â”Œâ”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”
            â”‚  aggregate.py          (Lab 4.2)        â”‚  PURE PYTHON
            â”‚  Deterministic routing rules            â”‚  no LLM in the
            â”‚                                         â”‚  decision path
            â””â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”¬â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”˜
                             â”‚
        â”Œâ”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”¼â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”
        â–¼                    â–¼                    â–¼
   auto-approve        human clinical        request for
   candidate           review (never         information
   (high confidence,   auto-denies â€”         (missing
    all criteria met)  recommended           evidence)
                       rationale)
        â”‚                    â”‚                    â”‚
        â””â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”¼â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”˜
                             â”‚
                             â–¼
            â”Œâ”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”
            â”‚  Audit log + reviewer dashboard         â”‚  Labs 4.4â€“4.5
            â”‚  Every decision: policy version,        â”‚
            â”‚  evidence quotes, confidence score      â”‚
            â””â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”˜
```

---

## What is built, lab by lab

### Lab 0.1 â€” Business problem, architecture, README
`README.md`, `docs/01-business-problem.md`, `docs/02-architecture.md`

### Lab 1.1 â€” PA lifecycle
`docs/07-pa-lifecycle.md` â€” the eight manual steps a reviewer performs, mapped to where the AI assists and where the human must stay in the loop.

### Lab 1.2 â€” CPT / ICD-10 code lookup and PA logic
`code_lookup.py`, `data/codes.json`

```text
Scenario 1: Valid MRI
PA required for CPT 73721. Policy: POL-MRI-001. Diagnosis M17.11 is covered. Route to criteria matching.

Scenario 2: MRI with wrong diagnosis
PA required for CPT 73721. Diagnosis R51 is NOT in the covered list. Route to human review (potential denial).

Scenario 3: Standard Office Visit
CPT 99213 does not require prior authorization. Auto-approve.
```

### Lab 1.3 â€” Synthetic medical policy (MRI, CPT 73721)
`data/policies/policy_73721.md` â€” **4 criteria, 1 mandatory, version `v2024.1`**, structured the way a real payer policy is structured. Fully synthetic.

### Lab 1.4 â€” CMS-0057-F regulatory constraints
`docs/08-regulatory-constraints.md` â€” the four rules that shape the architecture:

| Rule | Constraint | What it forced in the design |
|---|---|---|
| Decision timeline | Standard 7 days, expedited 72 hours | Low-confidence cases route to a human immediately rather than piling up |
| FHIR APIs (Da Vinci PAS) | Required by Jan 1, 2027 | Data models must map to `Claim`, `ClaimResponse`, `ServiceRequest` |
| Human-in-the-loop | AI **cannot** be the sole basis for a denial | System emits `approve` or `pend`; denial always routes to a clinician |
| Audit + transparency | Specific denial reasons required | Every decision logs policy version, exact evidence cited, and confidence |

### Lab 2.1 â€” Structured clinical extraction
`extract_clinical.py` â€” Groq + Pydantic. Pulls structured clinical facts (with per-field confidence) out of a free-text synthetic request.

```text
Sending note to AI for extraction...

--- Raw JSON from AI ---
{"patient_age":45,"diagnosis_code":"M17.11","conservative_therapy_weeks":8,"physical_exam_findings":"joint effusion","procedure_requested":"MRI right knee"}

--- Parsed Python Data ---
Patient Age: 45
Diagnosis: M17.11
Therapy Weeks: 8

? Criterion 2 (Conservative Therapy): MET
```

### Lab 3.1 â€” Version-pinned policy retrieval
`rag_policy.py` â€” retrieves the applicable policy criteria for `(cpt_code, plan, effective_date)`. Keyword and metadata-filtered; hybrid vector retrieval is scoped to Lab 5.x.

```text
Reading policy from disk...
Asking the AI to evaluate the criteria...

--- AI Evaluation ---
{"criterion_1_met":true,"criterion_2_met":true,"criterion_3_met":true,"reasoning":"The note documents a diagnosis of osteoarthritis (M17.11), confirms 8 weeks of physical therapy with no improvement (exceeding the required 6 weeks of failed conservative therapy), and records a physical exam finding of joint effusion, satisfying all three policy criteria."}

--- Final Determination ---
Recommendation: AUTO-APPROVE CANDIDATE
```

---

## Failure modes designed against

| Failure mode | How it is prevented |
|---|---|
| **Wrong policy version applied** | Retrieval is filtered by `effective_date` before text matching â€” not similarity search on an unpinned corpus |
| **Approval on an unmet mandatory criterion** | Deterministic rule: any mandatory `unmet` â†’ route to human, regardless of confidence |
| **Hallucinated rationale** | Evidence quote is required and Pydantic-validated; missing quote triggers a re-prompt, never an accepted verdict |
| **Prompt injection flips a denial** | Route function has no `deny` branch to flip. Prompt text cannot add one |
| **Reviewer skips the audit trail** | Every decision record carries policy version, cited evidence, and confidence score â€” generated as a byproduct of the route, not hand-typed |
| **Expedited request stalls behind a low-confidence case** | Low-confidence cases route to a human immediately instead of retrying the LLM |

---

## Success metrics

| Metric | Baseline | Target | Status |
|---|---|---|---|
| Review time per request | 45â€“90 min | <10 min with AI assistance | Lab 4.x |
| Criteria matching accuracy | Manual | 90%+ on synthetic golden set | Lab 4.6 |
| Rationale groundedness | Manual | 95%+ valid citations | Lab 4.1 next |
| **False approval on mandatory-unmet criteria** | Unknown | **0%** | Enforced by the deterministic rule |
| Audit completeness | Partial | 100% (version + evidence + rationale) | Lab 4.4 |

---

## Repository layout

```text
aegis-payer-copilot/
â”œâ”€â”€ README.md
â”œâ”€â”€ requirements.txt              groq, python-dotenv, pydantic
â”œâ”€â”€ .env                          gitignored â€” GROQ_API_KEY
â”œâ”€â”€ first_ai_call_groq.py         Lab 0.1 â€” prove Groq integration works
â”œâ”€â”€ code_lookup.py                Lab 1.2 â€” CPT/ICD-10 lookup + PA logic
â”œâ”€â”€ extract_clinical.py           Lab 2.1 â€” structured extraction (Groq + Pydantic)
â”œâ”€â”€ rag_policy.py                 Lab 3.1 â€” version-pinned policy retrieval
â”œâ”€â”€ data/
â”‚   â”œâ”€â”€ codes.json
â”‚   â””â”€â”€ policies/
â”‚       â””â”€â”€ policy_73721.md       synthetic MRI policy â€” 4 criteria, v2024.1
â””â”€â”€ docs/
    â”œâ”€â”€ 01-business-problem.md
    â”œâ”€â”€ 02-architecture.md
    â”œâ”€â”€ 03-lab-journal.md
    â”œâ”€â”€ 04-prompt-journal.md
    â”œâ”€â”€ 05-evaluation-plan.md
    â”œâ”€â”€ 06-decisions-and-tradeoffs.md
    â”œâ”€â”€ 07-pa-lifecycle.md
    â””â”€â”€ 08-regulatory-constraints.md
```

---

## How to run

```powershell
git clone https://github.com/myportfolio19/aegis-payer-copilot
cd aegis-payer-copilot
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# Add your Groq key (synthetic data only â€” no PHI)
"GROQ_API_KEY=your_key_here" | Set-Content .env

# Verify each stage
python first_ai_call_groq.py       # Groq responds
python code_lookup.py              # CPT/ICD-10 â†’ policy lookup
python extract_clinical.py         # structured facts from synthetic request
python rag_policy.py               # version-pinned policy criteria
```

Tested on Windows / PowerShell with Python 3.14.

---

## Roadmap

| Lab | Title | Status |
|---|---|---|
| 0.1 | Business problem + architecture | âœ… |
| 1.1 | PA lifecycle | âœ… |
| 1.2 | Code lookup + PA logic | âœ… |
| 1.3 | Synthetic medical policy | âœ… |
| 1.4 | CMS-0057-F constraints | âœ… |
| 2.1 | Structured clinical extraction | âœ… |
| 3.1 | Version-pinned policy retrieval | âœ… |
| **4.1** | **Criterion evaluation with cited evidence** | **next** |
| 4.2 | Deterministic aggregation + confidence scoring | â¬œ |
| 4.3 | LangGraph routing across the three outcomes | â¬œ |
| 4.4 | Audit log with policy version, evidence, confidence | â¬œ |
| 4.5 | Reviewer dashboard | â¬œ |
| 4.6 | Evaluation report + synthetic golden set | â¬œ |
| 5.x | Hybrid vector + keyword retrieval, PII gateway, version-pinning hardening | â¬œ |

---

## Copyright and usage

Copyright (C) Adeleke Adeoye. All rights reserved.
Synthetic data only. No real PHI, member data, or payer policies.s