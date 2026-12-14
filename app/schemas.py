from __future__ import annotations

from enum import Enum
from pydantic import BaseModel, Field


class Priority(str, Enum):
    P1 = "P1"
    P2 = "P2"
    P3 = "P3"


class Category(str, Enum):
    DISPATCH_INCIDENT = "dispatch_incident"
    BILLING_VOUCHER = "billing_voucher"
    DRIVER_TRAINING = "driver_training"
    GENERAL_SUPPORT = "general_support"


class Queue(str, Enum):
    OPS_URGENT = "ops_urgent"
    FINANCE_VOUCHERS = "finance_vouchers"
    TRAINING_OPS = "training_ops"
    SUPPORT_L1 = "support_l1"


class TriageRequest(BaseModel):
    ticket_id: str = Field(..., min_length=2, max_length=64)
    message: str = Field(..., min_length=5, max_length=4000)
    known_order_ids: list[str] = Field(default_factory=list)
    language: str = Field(default="es", pattern="^(es|en)$")


class TriageDecision(BaseModel):
    priority: Priority
    category: Category
    assigned_queue: Queue
    referenced_order_ids: list[str] = Field(default_factory=list)
    summary: str = Field(..., min_length=8, max_length=280)
    recommended_action: str = Field(..., min_length=8, max_length=280)


class GuardrailReport(BaseModel):
    passed: bool
    violations: list[str] = Field(default_factory=list)
    hallucinated_order_ids: list[str] = Field(default_factory=list)


class TriageResponse(BaseModel):
    ticket_id: str
    provider: str
    latency_ms: float
    decision: TriageDecision
    guardrails: GuardrailReport
