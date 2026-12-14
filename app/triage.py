from __future__ import annotations

import json
import os
import re
import time
from typing import Protocol

import httpx

from app.guardrails import URGENT_KEYWORDS, verify_decision
from app.schemas import Category, Priority, Queue, TriageDecision, TriageRequest, TriageResponse

ORDER_ID_PATTERN = re.compile(r"\b(?:ORD|VCH|SRV)-\d{3,6}\b", re.IGNORECASE)


class TriageProvider(Protocol):
    name: str

    def classify(self, request: TriageRequest) -> TriageDecision:
        ...


class DeterministicMockProvider:
    """Zero-credential deterministic classifier used for local dev, demos, and CI evals."""

    name = "deterministic-mock"

    def classify(self, request: TriageRequest) -> TriageDecision:
        text = request.message.lower()
        found_ids = [m.upper() for m in ORDER_ID_PATTERN.findall(request.message)]
        known_set = {oid.upper() for oid in request.known_order_ids}
        safe_ids = [oid for oid in dict.fromkeys(found_ids) if oid in known_set]

        if any(k in text for k in URGENT_KEYWORDS):
            return TriageDecision(
                priority=Priority.P1,
                category=Category.DISPATCH_INCIDENT,
                assigned_queue=Queue.OPS_URGENT,
                referenced_order_ids=safe_ids,
                summary="Urgent field/dispatch incident requiring immediate coordinator intervention.",
                recommended_action="Escalate immediately to on-call dispatch coordinator and verify driver safety.",
            )

        if any(k in text for k in ("voucher", "factura", "cobro", "billing", "invoice", "firma")):
            return TriageDecision(
                priority=Priority.P2,
                category=Category.BILLING_VOUCHER,
                assigned_queue=Queue.FINANCE_VOUCHERS,
                referenced_order_ids=safe_ids,
                summary="Operational voucher or billing discrepancy reported on service record.",
                recommended_action="Route to Finance Vouchers queue to reconcile signed digital voucher.",
            )

        if any(k in text for k in ("curso", "capacitacion", "capacitación", "ranking", "training", "excel")):
            return TriageDecision(
                priority=Priority.P3,
                category=Category.DRIVER_TRAINING,
                assigned_queue=Queue.TRAINING_OPS,
                referenced_order_ids=safe_ids,
                summary="Driver training platform inquiry or progress export request.",
                recommended_action="Assign to Training Ops and verify course progress export.",
            )

        return TriageDecision(
            priority=Priority.P3,
            category=Category.GENERAL_SUPPORT,
            assigned_queue=Queue.SUPPORT_L1,
            referenced_order_ids=safe_ids,
            summary="General operational support request logged for standard review.",
            recommended_action="Acknowledge ticket in Support L1 and request additional details if needed.",
        )


class OpenAICompatibleProvider:
    """Optional live LLM provider using structured JSON outputs when LLM_API_KEY is set."""

    name = "openai-compatible-llm"

    def __init__(self, api_key: str, base_url: str, model: str) -> None:
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.model = model

    def classify(self, request: TriageRequest) -> TriageDecision:
        schema = TriageDecision.model_json_schema()
        system_prompt = (
            "You are an operations triage engine. Return ONLY valid JSON matching the schema. "
            "Only include order IDs that appear in known_order_ids. Never invent IDs."
        )
        user_payload = json.dumps(
            {
                "ticket_id": request.ticket_id,
                "message": request.message,
                "known_order_ids": request.known_order_ids,
                "schema": schema,
            }
        )
        resp = httpx.post(
            f"{self.base_url}/chat/completions",
            headers={"Authorization": f"Bearer {self.api_key}"},
            json={
                "model": self.model,
                "temperature": 0,
                "response_format": {"type": "json_object"},
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_payload},
                ],
            },
            timeout=20.0,
        )
        resp.raise_for_status()
        content = resp.json()["choices"][0]["message"]["content"]
        return TriageDecision.model_validate_json(content)


def get_provider() -> TriageProvider:
    api_key = os.getenv("LLM_API_KEY")
    if api_key:
        return OpenAICompatibleProvider(
            api_key=api_key,
            base_url=os.getenv("LLM_BASE_URL", "https://api.openai.com/v1"),
            model=os.getenv("LLM_MODEL", "gpt-4o-mini"),
        )
    return DeterministicMockProvider()


def run_triage(request: TriageRequest, provider: TriageProvider | None = None) -> TriageResponse:
    active_provider = provider or get_provider()
    started = time.perf_counter()
    decision = active_provider.classify(request)
    guardrails = verify_decision(request, decision)
    latency_ms = round((time.perf_counter() - started) * 1000, 2)
    return TriageResponse(
        ticket_id=request.ticket_id,
        provider=active_provider.name,
        latency_ms=latency_ms,
        decision=decision,
        guardrails=guardrails,
    )
