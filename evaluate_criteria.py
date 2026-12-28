"""
Lab 4.1 - Criterion-by-criterion evaluation with cited evidence.

For each policy criterion, call the LLM to produce a structured verdict:
  - status: met | unmet | uncertain
  - evidence_quote: verbatim sentence (or fragment) from the clinical note
  - citation: policy ID + version + effective date - set server-side, not by the model
  - confidence: 0.0-1.0
  - reasoning: short explanation

Pydantic validates every verdict. If validation fails, we re-prompt with the
error appended - never accept a malformed verdict.

A preview of Lab 4.2 (deterministic aggregation) is at the bottom. The route is
decided by Python rules, not the LLM: the system NEVER auto-denies.
"""

from __future__ import annotations

import json
import os
import sys
from enum import Enum
from pathlib import Path

from dotenv import load_dotenv
from groq import Groq
from pydantic import BaseModel, Field, ValidationError, model_validator

load_dotenv()
client = Groq(api_key=os.getenv("GROQ_API_KEY"))

MODEL = "openai/gpt-oss-120b"
POLICY_PATH = Path("data/policies/policy_73721.md")

# Same synthetic note as Lab 2.1 - intentional, so the pipeline is comparable.
CLINICAL_NOTE = """
Patient is a 45-year-old male presenting with right knee pain for the past 2 months.
Patient has completed 8 weeks of physical therapy with no significant improvement.
Physical exam shows joint effusion. X-rays show mild joint space narrowing.
Requesting MRI right knee. Diagnosis: M17.11.
"""

# Extracted from data/policies/policy_73721.md (v2.1, effective 2026-01-01).
CRITERIA = [
    {
        "id": "C1",
        "text": (
            "Diagnosis: documented diagnosis of osteoarthritis (ICD-10 M17.11) "
            "or knee sprain (ICD-10 S83.241A)."
        ),
    },
    {
        "id": "C2",
        "text": (
            "Conservative Therapy: failed at least 6 weeks of conservative "
            "therapy (e.g., physical therapy, NSAIDs, rest)."
        ),
    },
    {
        "id": "C3",
        "text": (
            "Physical Exam: documented physical exam showing joint effusion "
            "or limited range of motion."
        ),
    },
]


def load_policy_metadata(path: Path) -> dict:
    """Extract policy ID, version, effective date from the markdown headers."""
    text = path.read_text(encoding="utf-8")
    meta = {"policy_id": "?", "version": "?", "effective_date": "?"}
    for line in text.splitlines():
        if line.startswith("**Policy ID:**"):
            meta["policy_id"] = line.split(":", 1)[1].strip()
        elif line.startswith("**Version:**"):
            meta["version"] = line.split(":", 1)[1].strip()
        elif line.startswith("**Effective Date:**"):
            meta["effective_date"] = line.split(":", 1)[1].strip()
    return meta


class Status(str, Enum):
    MET = "met"
    UNMET = "unmet"
    UNCERTAIN = "uncertain"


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


SCHEMA_DESCRIPTION = """{
  "criterion_id": "string (e.g. C1)",
  "criterion_text": "string - the criterion text you were given",
  "status": "met | unmet | uncertain",
  "evidence_quote": "verbatim quote from the clinical note that supports the verdict; empty string only if status is unmet",
  "confidence": "float between 0.0 and 1.0",
  "reasoning": "one sentence explaining the verdict"
}"""


def evaluate_criterion(criterion: dict, policy_meta: dict) -> CriterionVerdict:
    """Call the LLM for one criterion, validate with Pydantic, re-prompt on failure."""
    citation = (
        f"{policy_meta['policy_id']} v{policy_meta['version']} "
        f"(effective {policy_meta['effective_date']}) - Criterion {criterion['id']}"
    )

    base_prompt = f"""You are a prior-authorization clinical reviewer.

Evaluate ONE criterion against the clinical note. Return ONLY a JSON object
matching this schema:

{SCHEMA_DESCRIPTION}

Rules:
- "evidence_quote" must be a verbatim sentence (or fragment) from the clinical note.
- If the note does not provide evidence for the criterion, use status="unmet" or "uncertain".
- If evidence is ambiguous, use status="uncertain" with confidence < 0.6.
- Never invent evidence. If you cannot quote it, do not mark it "met".
- Set "criterion_id" to "{criterion['id']}" and "criterion_text" to the text below.

CRITERION:
{criterion['text']}

CLINICAL NOTE:
{CLINICAL_NOTE}
"""

    messages = [{"role": "user", "content": base_prompt}]
    for attempt in range(2):
        response = client.chat.completions.create(
            model=MODEL,
            messages=messages,
            response_format={"type": "json_object"},
            temperature=0,
        )
        raw = response.choices[0].message.content
        try:
            data = json.loads(raw)
            # Server-controlled fields - never trust the model for these
            data["criterion_id"] = criterion["id"]
            data["criterion_text"] = criterion["text"]
            data["citation"] = citation
            return CriterionVerdict(**data)
        except (json.JSONDecodeError, ValidationError) as e:
            if attempt == 1:
                raise
            messages.append({"role": "assistant", "content": raw})
            messages.append({
                "role": "user",
                "content": (
                    f"That response failed validation: {e}\n\n"
                    f"Re-emit ONLY the JSON object. Remember: status=met requires "
                    f"a verbatim evidence_quote from the clinical note.\n"
                    f"Schema:\n{SCHEMA_DESCRIPTION}"
                ),
            })

    raise RuntimeError("unreachable")


# === LAB 4.2 PREVIEW - deterministic aggregation (pure Python, no LLM) ===

def aggregate_deterministic(verdicts: list[CriterionVerdict]) -> tuple[str, str]:
    """Return (route, reason). Routes are:
         auto_approve_candidate | human_review | request_for_information
       Never 'deny'. The system can route to a clinician who may deny - but
       the system itself has no deny branch to be prompt-injected into."""
    if any(v.status == Status.UNMET for v in verdicts):
        return ("human_review", "mandatory_criterion_unmet")
    if any(v.status == Status.UNCERTAIN for v in verdicts):
        return ("human_review", "uncertain_criterion")
    if all(v.status == Status.MET and v.confidence >= 0.8 for v in verdicts):
        return ("auto_approve_candidate", "all_criteria_met")
    return ("request_for_information", "low_confidence")


def main() -> int:
    if not POLICY_PATH.exists():
        print(f"Policy file not found: {POLICY_PATH}", file=sys.stderr)
        return 1

    policy_meta = load_policy_metadata(POLICY_PATH)
    print(f"Policy: {policy_meta['policy_id']} v{policy_meta['version']} "
          f"(effective {policy_meta['effective_date']})")

    verdicts: list[CriterionVerdict] = []
    for criterion in CRITERIA:
        print(f"\n-> Evaluating {criterion['id']}: {criterion['text'][:60]}...")
        verdict = evaluate_criterion(criterion, policy_meta)
        verdicts.append(verdict)
        print(f"   {verdict.status.value.upper():9s} conf={verdict.confidence:.2f}")
        print(f"   quote: {verdict.evidence_quote!r}")
        print(f"   cite : {verdict.citation}")

    print("\n" + "=" * 60)
    print("VERDICTS")
    print("=" * 60)
    for v in verdicts:
        print(f"  {v.criterion_id}: {v.status.value:9s}  "
              f"conf={v.confidence:.2f}  cite={v.citation}")

    route, reason = aggregate_deterministic(verdicts)
    print("\n" + "=" * 60)
    print("DETERMINISTIC ROUTE (Lab 4.2 preview -- pure Python, no LLM)")
    print("=" * 60)
    print(f"  route  : {route}")
    print(f"  reason : {reason}")
    print("  (system never auto-denies; denials always route to a clinician)")
    return 0


if __name__ == "__main__":
    sys.exit(main())