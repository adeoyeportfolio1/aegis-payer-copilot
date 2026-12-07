import os
import json
from dotenv import load_dotenv
from groq import Groq

# 1. Load the API key
load_dotenv()
client = Groq(api_key=os.getenv("GROQ_API_KEY"))

# 2. Read the policy file (The Open Book)
print("Reading policy from disk...")
with open("data/policies/policy_73721.md", "r") as file:
    policy_text = file.read()

# 3. The clinical note (from our previous lab)
clinical_note = """
Patient is a 45-year-old male presenting with right knee pain for the past 2 months.
Patient has completed 8 weeks of physical therapy with no significant improvement.
Physical exam shows joint effusion. X-rays show mild joint space narrowing.
Requesting MRI right knee. Diagnosis: M17.11.
"""

# 4. The Prompt (The Open-Book Exam Question)
prompt = f"""
You are an expert prior authorization nurse.
Evaluate the clinical note against the medical policy provided below.

Return ONLY a valid JSON object with the following keys:
- "criterion_1_met": boolean (true/false)
- "criterion_2_met": boolean
- "criterion_3_met": boolean
- "reasoning": string (explain your evaluation based ONLY on the text provided)

--- MEDICAL POLICY ---
{policy_text}

--- CLINICAL NOTE ---
{clinical_note}
"""

# 5. Call the LLM
print("Asking the AI to evaluate the criteria...")
response = client.chat.completions.create(
    model="openai/gpt-oss-120b",
    messages=[{"role": "user", "content": prompt}],
    response_format={"type": "json_object"}
)

# 6. Parse and print the result
raw_output = response.choices[0].message.content
print("\n--- AI Evaluation ---")
print(raw_output)

# 7. Convert to dictionary and make a business decision
evaluation = json.loads(raw_output)

print("\n--- Final Determination ---")
if evaluation["criterion_1_met"] and evaluation["criterion_2_met"] and evaluation["criterion_3_met"]:
    print("Recommendation: AUTO-APPROVE CANDIDATE")
else:
    print("Recommendation: ROUTE TO HUMAN REVIEW (Missing Criteria)")
