from __future__ import annotations

from app.schemas import Category, GuardrailReport, Priority, Queue, TriageDecision, TriageRequest

URGENT_KEYWORDS = (
    "accidente",
    "varado",
    "emergencia",
    "bloqueado",
    "stranded",
    "accident",
    "emergency",
    "safety",
    "urgent",
    "urgente",
)


def verify_decision(request: TriageRequest, decision: TriageDecision) -> GuardrailReport:
    """Deterministic post-LLM guardrails that prevent hallucinations and policy violations."""
    violations: list[str] = []
    known = set(request.known_order_ids)
    hallucinated = [oid for oid in decision.referenced_order_ids if oid not in known]

    if hallucinated:
        violations.append(
            f"Hallucinated order IDs not in known_order_ids: {', '.join(hallucinated)}"
        )

    lower_msg = request.message.lower()
    if any(k in lower_msg for k in URGENT_KEYWORDS) and decision.priority != Priority.P1:
        violations.append(
            f"Safety/urgent incident must be escalated to P1 (got {decision.priority.value})"
        )

    if decision.category == Category.BILLING_VOUCHER and decision.assigned_queue != Queue.FINANCE_VOUCHERS:
        violations.append(
            f"Billing/voucher tickets must route to finance_vouchers (got {decision.assigned_queue.value})"
        )

    return GuardrailReport(
        passed=len(violations) == 0,
        violations=violations,
        hallucinated_order_ids=hallucinated,
    )
