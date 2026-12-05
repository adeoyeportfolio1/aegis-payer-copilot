import os
from dotenv import load_dotenv
from groq import Groq

load_dotenv()
api_key = os.getenv("GROQ_API_KEY")
print("DEBUG: api_key loaded =", api_key is not None)

client = Groq(api_key=api_key)

prompt = "In one sentence, explain what generative AI is to a 10-year-old."

response = client.chat.completions.create(
    model="openai/gpt-oss-120b",
    messages=[
        {"role": "user", "content": prompt}
    ],
)

print("Prompt:")
print(prompt)
print()
print("AI response:")
print(response.choices[0].message.content)