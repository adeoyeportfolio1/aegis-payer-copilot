import json

# 1. Load the JSON data into a Python dictionary
with open("data/codes.json", "r") as file:
    code_map = json.load(file)

# 2. A function to check if a request needs PA
def check_prior_auth(cpt_code, icd10_code):
    # Check if the CPT code exists in our map
    if cpt_code not in code_map:
        return "Unknown CPT code - route to human review."
    
    # Get the rules for this CPT code
    rules = code_map[cpt_code]
    
    # If it doesn't require PA, auto-approve
    if not rules["requires_prior_auth"]:
        return f"CPT {cpt_code} does not require prior authorization. Auto-approve."
    
    # If it does require PA, check if the diagnosis is covered
    if icd10_code in rules["covered_diagnoses"]:
        return f"PA required for CPT {cpt_code}. Policy: {rules['policy_id']}. Diagnosis {icd10_code} is covered. Route to criteria matching."
    else:
        return f"PA required for CPT {cpt_code}. Diagnosis {icd10_code} is NOT in the covered list. Route to human review (potential denial)."

# 3. Test scenarios
print("Scenario 1: Valid MRI")
print(check_prior_auth("73721", "M17.11"))
print("\nScenario 2: MRI with wrong diagnosis")
print(check_prior_auth("73721", "R51"))
print("\nScenario 3: Standard Office Visit")
print(check_prior_auth("99213", "J06.9"))