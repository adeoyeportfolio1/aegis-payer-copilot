# The Prior Authorization Lifecycle

## The Core Roles
- **Member (Patient):** The person receiving care.
- **Provider (Doctor/Hospital):** The entity requesting the procedure.
- **Payer (Insurance):** The entity reviewing and paying for the care.
- **Clinical Reviewer:** The human (usually a nurse or doctor) at the payer who evaluates the request.

## The Manual Workflow
1. **Initiation:** Provider orders a service (e.g., MRI).
2. **Submission:** Provider sends clinical notes and procedure codes (CPT) to the Payer.
3. **Intake:** Payer verifies member eligibility and checks if the service requires prior auth.
4. **Policy Retrieval:** Reviewer finds the correct Medical Policy for the procedure and the member's plan.
5. **Criteria Matching:** Reviewer compares the clinical notes against each criterion in the policy.
   - Statuses per criterion: `Met`, `Unmet`, `Uncertain`.
6. **Determination:**
   - **Approve:** All criteria met.
   - **Request More Info (Pend):** Missing documentation.
   - **Deny:** Mandatory criteria unmet.
7. **Audit:** Reviewer documents the policy version, evidence, and rationale for the decision.

## Where GenAI Fits (Our Project)
We are building a Copilot for Step 4 and 5.
- **Automated:** Extracting facts from clinical text, retrieving the exact policy version, and flagging where evidence is present or missing.
- **Human-in-the-loop:** The final Approve/Deny decision. **We never auto-deny.**

## Regulatory Context
- CMS-0057-F mandates faster decision timelines (72 hours expedited, 7 days standard) and FHIR-based APIs.
- AI cannot be the sole basis for denial. A human must review.