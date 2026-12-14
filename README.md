# ops-triage-evals

Production-oriented **FastAPI + Structured LLM Triage** service with **deterministic anti-hallucination guardrails** and an automated **pytest evaluation suite** running in GitHub Actions.

Designed as a Forward-Deployed Engineering reference for turning unstructured client operations tickets (dispatch incidents, digital vouchers, driver training exports) into validated JSON actions without trusting raw LLM outputs blindly.

## Architecture

```text
Client Ticket (ES/EN) + known_order_ids
        │
        ▼
  POST /v1/triage  (FastAPI + Pydantic v2)
        │
        ▼
  TriageProvider   (DeterministicMockProvider for zero-key CI  |  OpenAI-compatible LLM via LLM_API_KEY)
        │
        ▼
  verify_decision  (Deterministic Guardrails: 0% hallucinated IDs, P1 safety escalation, routing policy)
        │
        ▼
  Validated TriageResponse + GuardrailReport + Latency
```

## Eval Scorecard (`evals/test_evals.py`)

| Check | Target | Verified in CI |
| :--- | :--- | :--- |
| Golden bilingual dataset (10 ES/EN cases) | ≥ 90% category, priority & queue accuracy | 100% |
| Anti-hallucination order-ID guardrail | 0% invented IDs allowed | Enforced |
| Safety P1 escalation policy | Rejects downgraded urgent incidents | Enforced |
| FastAPI integration (`/health`, `/v1/schema`, `/v1/triage`) | 200 OK & strict Pydantic contract | Enforced |

## Quickstart

```bash
# Run the test & eval suite (no API key required)
uv run --with fastapi --with pydantic --with httpx --with pytest pytest -v

# Start the API + interactive workbench at http://127.0.0.1:8000
uv run --with fastapi --with pydantic --with httpx --with uvicorn uvicorn app.main:app --reload
```

To use a live OpenAI-compatible LLM endpoint:

```bash
export LLM_API_KEY="your-key"
export LLM_BASE_URL="https://api.openai.com/v1"
export LLM_MODEL="gpt-4o-mini"
```
