# Business Problem — Aegis Payer Prior Authorization Criteria Matching Copilot

## The company (fictional)

**Aegis Health Plan** — a commercial health insurer with 800,000 members.
Every medical necessity determination that touches prior authorization flows
through the Utilization Management / Clinical Review department.

## The workflow as it exists today

A provider submits a prior authorization request for a procedure or medication.
A clinical reviewer (usually a nurse or physician) performs eight steps:

1. Read the clinical documentation submitted by the provider.
2. Identify the requested procedure, the diagnosis, and the member's plan.
3. Retrieve the correct medical policy for that procedure and plan.
4. Read the policy's coverage criteria — often several paragraphs of prose.
5. Evaluate the patient's clinical evidence against each criterion.
6. Mark each criterion as **met**, **unmet**, or **uncertain**.
7. Issue a determination: **approve**, **deny**, or **request more information**.
8. Write a rationale that will survive appeal and regulatory review.

## The pain, quantified

| Pain point | Cost |
|---|---|
| Average review time | 45–90 minutes per request |
| Requests with insufficient documentation | ~20% (rework loop) |
| Policies change quarterly | Reviewers sometimes apply an outdated version |
| CMS-0057-F decision timelines | 7 days standard, 72 hours expedited |
| Appeal exposure from thin rationales | Every "unmet" must be justified in writing |

## What CMS-0057-F changes

The Centers for Medicare & Medicaid Services now require:

- **Hard decision timelines** — 7 calendar days for standard requests, 72 hours for expedited.
- **FHIR-based PA APIs** (Da Vinci PAS) by January 1, 2027.
- **Human clinician review of any denial** — AI cannot be the sole basis for a denial.
- **Specific written denial reasons** — every denial must cite the policy version and the exact evidence.

These constraints do not just add process — they add **urgency**. The manual
workflow was already slow; now it is slow and legally exposed.

## The narrower question this project asks

> Can an LLM-assisted system extract clinical facts, retrieve the correct
> policy version, evaluate each criterion with cited evidence, and route the
> case — while keeping every consequential decision deterministic and
> human-governed?

The goal is **not** to replace the clinical reviewer. The goal is to:

- Reduce reading and searching time from 45–90 minutes to under 10.
- Improve consistency of criterion matching across reviewers.
- Produce an audit-grade record of every decision.

## The root cause

All the surface symptoms — slow reviews, inconsistent matching, wrong
policy versions, thin rationales — trace back to one root:

> **The mapping between clinical evidence and policy criteria is done
> implicitly, in a human's head, against an unpinned policy version, with
> no structured record of the linkage.**

Everything the system is designed to do is a countermeasure to that root:

| Root cause element | Countermeasure |
|---|---|
| Evidence↔criterion mapping is implicit | Structured per-criterion verdicts with verbatim evidence quotes |
| Policy version is unpinned | Retrieval filtered by `(cpt_code, plan, effective_date)` |
| No structured record of the linkage | Pydantic-validated records with citation and confidence |
| Decision is in one person's head | Deterministic aggregation in Python, testable against regression |
| "Never auto-denies" is a policy, not a rule | `Route` enum has no `deny` member |

## Success metrics

| Metric | Baseline | Target |
|---|---|---|
| Review time per request | 45–90 min | <10 min with AI assistance |
| Criteria matching accuracy | Manual | 90%+ on synthetic golden set |
| Rationale groundedness | Manual | 95%+ valid citations |
| False approval on mandatory-unmet criteria | Unknown | 0% |
| Audit completeness | Partial | 100% (version + evidence + rationale) |

## What is out of scope

- Real PHI or real member data (synthetic data only — enforced).
- Real payments or claims adjudication.
- Production deployment to a real payer system.
- Autonomous denial of care (never built; never will be).

## Why this is a defensible portfolio project

The system makes specific, testable claims about what it will and will not do:

- It **will** extract structured clinical facts from free-text requests.
- It **will** retrieve the correct policy version for a given code, plan, and effective date.
- It **will** produce per-criterion verdicts with verbatim evidence quotes.
- It **will** apply deterministic routing rules after the LLM's per-criterion verdicts.
- It **will not** auto-deny — denials always route to a clinician.

Each of those claims maps to a lab in this repository and a test in the test
suite. That is what makes it a portfolio project rather than a demo.