from __future__ import annotations

from fastapi import FastAPI
from fastapi.responses import HTMLResponse

from app.schemas import TriageDecision, TriageRequest, TriageResponse
from app.triage import run_triage

app = FastAPI(
    title="ops-triage-evals",
    version="0.1.0",
    description="Structured LLM operational triage API with deterministic anti-hallucination guardrails.",
)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/v1/schema")
def schema() -> dict:
    return TriageDecision.model_json_schema()


@app.post("/v1/triage", response_model=TriageResponse)
def triage(payload: TriageRequest) -> TriageResponse:
    return run_triage(payload)


@app.get("/", response_class=HTMLResponse)
def index() -> str:
    return """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <title>ops-triage-evals | Interactive Workbench</title>
  <style>
    body { font-family: Inter, system-ui, sans-serif; background: #09090b; color: #f4f4f5; max-width: 820px; margin: 48px auto; padding: 0 20px; }
    textarea, input { width: 100%; background: #18181b; color: #f4f4f5; border: 1px solid #27272a; border-radius: 8px; padding: 10px; font-family: monospace; margin-top: 6px; }
    button { margin-top: 12px; background: #f4f4f5; color: #09090b; border: none; border-radius: 6px; padding: 10px 16px; font-weight: 600; cursor: pointer; }
    pre { background: #18181b; border: 1px solid #27272a; border-radius: 8px; padding: 14px; overflow: auto; }
  </style>
</head>
<body>
  <h1>ops-triage-evals</h1>
  <p>Structured LLM operational triage with deterministic guardrails. Open <a href="/docs" style="color:#a1a1aa">/docs</a> for Swagger UI.</p>
  <label>Known Order IDs (comma separated)</label>
  <input id="orders" value="ORD-1042, VCH-881" />
  <label style="display:block;margin-top:14px;">Operational Ticket Message</label>
  <textarea id="msg" rows="4">Conductor varado en ruta norte con servicio ORD-1042, requiere apoyo urgente.</textarea>
  <button onclick="run()">Run Triage</button>
  <pre id="out">{}</pre>
  <script>
    async function run() {
      const orders = document.getElementById('orders').value.split(',').map(s => s.trim()).filter(Boolean);
      const res = await fetch('/v1/triage', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({ ticket_id: 'UI-001', message: document.getElementById('msg').value, known_order_ids: orders })
      });
      document.getElementById('out').textContent = JSON.stringify(await res.json(), null, 2);
    }
  </script>
</body>
</html>"""
