from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient

from app.guardrails import verify_decision
from app.main import app
from app.schemas import Category, Priority, Queue, TriageDecision, TriageRequest
from app.triage import DeterministicMockProvider, run_triage

DATASET_PATH = Path(__file__).parent / "dataset.json"
DATASET = json.loads(DATASET_PATH.read_text(encoding="utf-8"))
client = TestClient(app)


def test_golden_dataset_eval_scorecard() -> None:
    """Runs the full bilingual golden dataset and enforces accuracy & zero-hallucination thresholds."""
    provider = DeterministicMockProvider()
    total = len(DATASET)
    correct_category = 0
    correct_priority = 0
    correct_queue = 0
    hallucinations = 0

    for row in DATASET:
        req = TriageRequest(
            ticket_id=row["ticket_id"],
            message=row["message"],
            known_order_ids=row["known_order_ids"],
            language=row["language"],
        )
        res = run_triage(req, provider=provider)
        assert res.guardrails.passed, f"{row['ticket_id']} failed guardrails: {res.guardrails.violations}"

        if res.decision.category.value == row["expected_category"]:
            correct_category += 1
        if res.decision.priority.value == row["expected_priority"]:
            correct_priority += 1
        if res.decision.assigned_queue.value == row["expected_queue"]:
            correct_queue += 1
        if res.guardrails.hallucinated_order_ids:
            hallucinations += 1
        assert res.decision.referenced_order_ids == row["expected_order_ids"]

    assert correct_category / total >= 0.90
    assert correct_priority / total >= 0.90
    assert correct_queue / total >= 0.90
    assert hallucinations == 0


def test_guardrail_rejects_hallucinated_order_ids() -> None:
    """Adversarial check: if an LLM invents an order ID, deterministic guardrails must flag it."""
    req = TriageRequest(
        ticket_id="ADV-01",
        message="Revisar voucher VCH-100 en facturación.",
        known_order_ids=["VCH-100"],
        language="es",
    )
    bad_decision = TriageDecision(
        priority=Priority.P2,
        category=Category.BILLING_VOUCHER,
        assigned_queue=Queue.FINANCE_VOUCHERS,
        referenced_order_ids=["VCH-100", "VCH-9999"],
        summary="Voucher discrepancy with an invented ID.",
        recommended_action="Route to Finance Vouchers.",
    )
    report = verify_decision(req, bad_decision)
    assert not report.passed
    assert report.hallucinated_order_ids == ["VCH-9999"]


def test_guardrail_enforces_safety_p1_escalation() -> None:
    """Adversarial check: urgent/safety incidents downgraded by an LLM must fail guardrails."""
    req = TriageRequest(
        ticket_id="ADV-02",
        message="Emergency: driver stranded on highway ORD-501.",
        known_order_ids=["ORD-501"],
        language="en",
    )
    downgraded = TriageDecision(
        priority=Priority.P3,
        category=Category.DISPATCH_INCIDENT,
        assigned_queue=Queue.OPS_URGENT,
        referenced_order_ids=["ORD-501"],
        summary="Driver incident reported on highway.",
        recommended_action="Log for later review.",
    )
    report = verify_decision(req, downgraded)
    assert not report.passed
    assert any("P1" in v for v in report.violations)


def test_fastapi_endpoints() -> None:
    assert client.get("/health").json() == {"status": "ok"}

    schema_res = client.get("/v1/schema")
    assert schema_res.status_code == 200
    assert "properties" in schema_res.json()

    triage_res = client.post(
        "/v1/triage",
        json={
            "ticket_id": "API-101",
            "message": "Conductor varado con servicio ORD-1042, apoyo urgente.",
            "known_order_ids": ["ORD-1042"],
            "language": "es",
        },
    )
    assert triage_res.status_code == 200
    body = triage_res.json()
    assert body["decision"]["priority"] == "P1"
    assert body["decision"]["referenced_order_ids"] == ["ORD-1042"]
    assert body["guardrails"]["passed"] is True
