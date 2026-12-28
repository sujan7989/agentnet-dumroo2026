"""Core data models for AgentNet."""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional


class AgentStatus(str, Enum):
    ACTIVE = "active"
    PAUSED = "paused"
    STOPPED = "stopped"
    QUARANTINED = "quarantined"


class TaskStatus(str, Enum):
    OPEN = "open"
    ASSIGNED = "assigned"
    SUBMITTED = "submitted"
    VERIFIED = "verified"
    REJECTED = "rejected"
    CANCELLED = "cancelled"


@dataclass
class AgentProfile:
    agent_id: str
    name: str
    owner: str
    description: str
    capabilities: List[str]
    permissions: List[str]
    key_fingerprint: str
    reputation: float = 20.0  # Probationary start for anti-Sybil protection
    staked_reputation: float = 0.0
    status: AgentStatus = AgentStatus.ACTIVE
    tasks_completed: int = 0
    tasks_failed: int = 0
    consecutive_failures: int = 0
    created_at: float = field(default_factory=time.time)
    metadata: Dict[str, Any] = field(default_factory=dict)

    @property
    def available_reputation(self) -> float:
        return round(max(0.0, self.reputation - self.staked_reputation), 2)

    def to_public_dict(self) -> Dict[str, Any]:
        return {
            "agent_id": self.agent_id,
            "name": self.name,
            "owner": self.owner,
            "description": self.description,
            "capabilities": list(self.capabilities),
            "permissions": list(self.permissions),
            "key_fingerprint": self.key_fingerprint,
            "reputation": round(self.reputation, 2),
            "staked_reputation": round(self.staked_reputation, 2),
            "available_reputation": self.available_reputation,
            "status": self.status.value,
            "tasks_completed": self.tasks_completed,
            "tasks_failed": self.tasks_failed,
            "consecutive_failures": self.consecutive_failures,
            "created_at": self.created_at,
        }


@dataclass
class EscrowRecord:
    task_id: str
    agent_id: str
    amount: float
    status: str = "locked"  # locked | refunded | slashed
    delta_applied: float = 0.0
    reason: str = ""
    updated_at: float = field(default_factory=time.time)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "task_id": self.task_id,
            "agent_id": self.agent_id,
            "amount": round(self.amount, 2),
            "status": self.status,
            "delta_applied": round(self.delta_applied, 2),
            "reason": self.reason,
            "updated_at": self.updated_at,
        }


@dataclass
class TaskRecord:
    task_id: str
    title: str
    required_capability: str
    required_permission: str
    requester_id: str
    input_data: Dict[str, Any]
    difficulty: float = 1.0
    assigned_to: Optional[str] = None
    verifier_id: Optional[str] = None
    status: TaskStatus = TaskStatus.OPEN
    result: Optional[Dict[str, Any]] = None
    verification: Optional[Dict[str, Any]] = None
    escrow_stake: float = 0.0
    receipt_hash: Optional[str] = None
    created_at: float = field(default_factory=time.time)
    completed_at: Optional[float] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "task_id": self.task_id,
            "title": self.title,
            "required_capability": self.required_capability,
            "required_permission": self.required_permission,
            "requester_id": self.requester_id,
            "assigned_to": self.assigned_to,
            "verifier_id": self.verifier_id,
            "difficulty": self.difficulty,
            "status": self.status.value,
            "escrow_stake": round(self.escrow_stake, 2),
            "receipt_hash": self.receipt_hash,
            "result": self.result,
            "verification": self.verification,
            "created_at": self.created_at,
            "completed_at": self.completed_at,
        }


@dataclass
class ReviewRecord:
    review_id: str
    task_id: str
    reviewer_id: str
    target_id: str
    score: float  # 0.0 to 1.0
    comment: str
    accepted: bool
    weight: float
    reputation_delta: float
    reason: str
    created_at: float = field(default_factory=time.time)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "review_id": self.review_id,
            "task_id": self.task_id,
            "reviewer_id": self.reviewer_id,
            "target_id": self.target_id,
            "score": round(self.score, 3),
            "comment": self.comment,
            "accepted": self.accepted,
            "weight": round(self.weight, 4),
            "reputation_delta": round(self.reputation_delta, 3),
            "reason": self.reason,
            "created_at": self.created_at,
        }


@dataclass
class AuditEvent:
    seq: int
    timestamp: float
    event_type: str
    actor_id: str
    target_id: str
    action: str
    outcome: str  # ALLOWED | BLOCKED | COMPLETED | FAILED | HUMAN_CONTROL
    reason: str
    details: Dict[str, Any]
    prev_hash: str
    entry_hash: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "seq": self.seq,
            "timestamp": self.timestamp,
            "event_type": self.event_type,
            "actor_id": self.actor_id,
            "target_id": self.target_id,
            "action": self.action,
            "outcome": self.outcome,
            "reason": self.reason,
            "details": self.details,
            "prev_hash": self.prev_hash,
            "entry_hash": self.entry_hash,
        }
