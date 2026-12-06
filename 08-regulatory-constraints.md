# Regulatory Constraints (CMS-0057-F)

## Overview
The Centers for Medicare & Medicaid Services (CMS) mandates strict timelines and interoperability standards for prior authorization. This document outlines the rules that shape the architecture of the Aegis Copilot.

## 1. Decision Timelines
- **Standard Requests:** Payers must decide within **7 calendar days**.
- **Expedited Requests:** Payers must decide within **72 hours**.
- *Impact on our system:* The AI must be fast, but it cannot sacrifice accuracy for speed. Low-confidence requests must be routed to human review immediately to avoid delaying the timeline.

## 2. Interoperability (FHIR APIs)
- By January 1, 2027, payers must expose FHIR-based Prior Authorization APIs (Da Vinci PAS).
- *Impact on our system:* Our data models must eventually map to FHIR resources (e.g., `Claim`, `ClaimResponse`, `ServiceRequest`).

## 3. Human-in-the-Loop Mandate
- AI algorithms cannot be the sole basis for denying medically necessary care. 
- A qualified human clinician must review any denial.
- *Impact on our system:* The AI will output `Approve` or `Pend` (Request More Info) automatically if confidence is high, but it will **never** output `Deny`. It will route to a human reviewer with a recommended rationale.

## 4. Audit and Transparency
- Payers must provide specific denial reasons to providers.
- *Impact on our system:* Every decision must be logged with the policy version, the exact evidence cited, and the AI's confidence score.