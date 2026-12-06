import os
import json
from dotenv import load_dotenv
from groq import Groq

# 1. Load the API key
load_dotenv()
api_key = os.getenv("GROQ_API_KEY")
client = Groq(api_key=api_key)

# 2. The messy clinical note (input)
clinical_note = """
Patient is a 45-year-old male presenting with right knee pain for the past 2 months.
Patient has completed 8 weeks of physical therapy with no significant improvement.
Physical exam shows joint effusion. X-rays show mild joint space narrowing.
Requesting MRI right knee. Diagnosis: M17.11.
"""

# 3. The prompt telling the AI what to do
prompt = f"""
You are an expert medical data extractor. 
Read the following clinical note and extract the requested information.
Return ONLY a valid JSON object with the following keys:
- "patient_age": integer
- "diagnosis_code": string
- "conservative_therapy_weeks": integer (if not mentioned, use 0)
- "physical_exam_findings": string
- "procedure_requested": string

Clinical Note:
{clinical_note}
"""

# 4. Call the LLM
print("Sending note to AI for extraction...")
response = client.chat.completions.create(
    model="openai/gpt-oss-120b",
    messages=[
        {"role": "user", "content": prompt}
    ],
    response_format={"type": "json_object"} # This forces the AI to return JSON
)

# 5. Parse and print the result
raw_output = response.choices[0].message.content
print("\n--- Raw JSON from AI ---")
print(raw_output)

# 6. Convert the JSON string into a Python dictionary
extracted_data = json.loads(raw_output)

print("\n--- Parsed Python Data ---")
print(f"Patient Age: {extracted_data['patient_age']}")
print(f"Diagnosis: {extracted_data['diagnosis_code']}")
print(f"Therapy Weeks: {extracted_data['conservative_therapy_weeks']}")

# 7. Quick logic check based on our policy
if extracted_data['conservative_therapy_weeks'] >= 6:
    print("\n? Criterion 2 (Conservative Therapy): MET")
else:
    print("\n? Criterion 2 (Conservative Therapy): UNMET")
