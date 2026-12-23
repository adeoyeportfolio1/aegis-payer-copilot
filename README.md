# Aegis Payer Prior Authorization Criteria Matching Copilot

> A synthetic-data-only GenAI system that extracts clinical facts from prior authorization requests, retrieves the correct medical policy version, evaluates each criterion with cited evidence, and routes cases to auto-approval, human clinical review, or request-for-information with an audit-grade record of every decision. **The system never auto-denies.**

 HEAD
**Status:** Phase 1 complete , domain foundations and code mapping established. Building in public, one lab at a time.
=======
**Status:** Lab 0.1 complete ,first Groq API call working.
>>>>>>> c41c8ffd6ebfb8eb53f85058a977f2b368af099e

**Important:** This project uses **synthetic data only**. It contains no real PHI, no real member data, and no real payer policies. It is a learning and portfolio project, not a production system.

 HEAD
---

## 1. Why this project exists

Payer prior authorization is one of the highest-friction workflows in healthcare. A clinical reviewer must read provider documentation, identify codes, find the correct medical policy **and the correct policy version**, evaluate each policy criterion against the clinical evidence, and write a rationale that can survive appeal and regulatory review.

This work is slow, inconsistent, and under increasing regulatory pressure. The project asks a narrower, defensible question:

> Can an LLM-assisted system extract clinical facts, retrieve the correct policy version, evaluate each criterion with cited evidence, and route the case while keeping every consequential decision deterministic and human governed?

The goal is **not** to replace the clinical reviewer. The goal is to reduce reading and searching time, improve consistency, and produce an audit-grade record.

---

## 2. The business problem

### Company
**Aegis Health Plan** : A fictional commercial health insurer with 800,000 members.

### Department
Utilization Management / Clinical Review.

### Current manual process
1. A provider submits a prior authorization request.
2. A clinical reviewer reads the clinical documentation.
3. The reviewer identifies the requested procedure, diagnosis, and member plan.
4. The reviewer retrieves the correct medical policy for that procedure and plan.
5. The reviewer evaluates the patient's clinical evidence against each policy criterion.
6. The reviewer marks each criterion as **met**, **unmet**, or **uncertain**.
7. The reviewer issues a determination: **approve**, **deny**, or **request more information**.
8. The reviewer documents the rationale for audit and regulatory compliance.

### Pain points
- Average review time is **45–90 minutes per request**.
- About **20% of requests lack sufficient documentation**.
- Policies change frequently, and reviewers sometimes use outdated versions.
- Regulatory timelines are tightening (CMS-0057-F).

### Success metrics
| Metric | Baseline | Target |
|---|---|---|
| Review time per request | 45–90 minutes | Under 10 minutes with AI assistance |
| Criteria matching accuracy | Manual | 90%+ on synthetic golden set |
| Groundedness of rationale | Manual | 95%+ with valid citations |
| False approval rate | Unknown | 0% on mandatory unmet criteria |
| Audit completeness | Partial | 100% of decisions have policy version, evidence, and rationale |

---

## 3. Scope

### In scope
- Synthetic prior authorization requests and synthetic medical policies.
- Structured clinical extraction with confidence scores.
- Policy retrieval with version pinning and metadata filtering.
- Criterion-by-criterion evaluation with citations.
- Deterministic aggregation and confidence scoring.
- Routing to auto-approval candidate, human clinical review, or request for information.
- Audit log and reviewer dashboard.
- Evaluation report.

### Out of scope
- Real PHI or real member data.
- Real payments or claims adjudication.
- Production deployment to a real payer system.
- Autonomous denial of care.

---

## 4. Architecture

```text
PA Request (synthetic FHIR / JSON)
      ↓
PII sanitization gateway (synthetic data only)
      ↓
Structured clinical extraction (LLM + Pydantic)
      ↓
Policy retrieval (hybrid: vector + keyword, metadata-filtered by code and plan)
      ↓
Criterion-by-criterion evaluation (LLM, with evidence citations)
      ↓
Deterministic aggregation + confidence scoring
      ↓
LangGraph routing:
   auto-approval candidate / human clinical review / request for information
      ↓
Reviewer dashboard + audit log + evaluation metrics
=======
## How to run
1. Install Python 3.12+.
2. `pip install groq python-dotenv`
3. Create `.env` with `GROQ_API_KEY=...`
4. `python first_ai_call_groq.py`
>>>>>>> c41c8ffd6ebfb8eb53f85058a977f2b368af099e

## Copyright and usage

Copyright (c) 2026 ADEOYE. All rights reserved.

No part of this project may be copied, reproduced, redistributed, sublicensed, sold, modified, or used to create derivative works without prior written permission from the copyright holder.