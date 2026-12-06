# Aegis — Payer Prior Authorization Copilot

A synthetic-data-only GenAI project for payer prior authorization criteria matching.

**Status:** Lab 0.1 complete ,first Groq API call working.

## Safety
- Synthetic data only. No real PHI.
- Never auto-deny. Every denial goes to human clinical review.

## How to run
1. Install Python 3.12+.
2. `pip install groq python-dotenv`
3. Create `.env` with `GROQ_API_KEY=...`
4. `python first_ai_call_groq.py`
