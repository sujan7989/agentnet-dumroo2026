"""Tamper-evident append-only Audit Log using SHA-256 hash chaining."""

from __future__ import annotations

import time
from typing import Any, Dict, List, Tuple

from .crypto import canonical_json, sha256_hex
from .models import AuditEvent


GENESIS_HASH = "0" * 64


class AuditLog:
    """Append-only event log allowing humans to inspect what agents did and why."""

    def __init__(self) -> None:
        self._events: List[AuditEvent] = []

    def record(
        self,
        event_type: str,
        actor_id: str,
        target_id: str,
        action: str,
        outcome: str,
        reason: str,
        details: Dict[str, Any] | None = None,
    ) -> AuditEvent:
        seq = len(self._events) + 1
        ts = round(time.time(), 3)
        prev_hash = self._events[-1].entry_hash if self._events else GENESIS_HASH
        clean_details = details or {}
        hash_payload = {
            "seq": seq,
            "timestamp": ts,
            "event_type": event_type,
            "actor_id": actor_id,
            "target_id": target_id,
            "action": action,
            "outcome": outcome,
            "reason": reason,
            "details": clean_details,
            "prev_hash": prev_hash,
        }
        entry_hash = sha256_hex(canonical_json(hash_payload))
        event = AuditEvent(
            seq=seq,
            timestamp=ts,
            event_type=event_type,
            actor_id=actor_id,
            target_id=target_id,
            action=action,
            outcome=outcome,
            reason=reason,
            details=clean_details,
            prev_hash=prev_hash,
            entry_hash=entry_hash,
        )
        self._events.append(event)
        return event

    def all(self, limit: int | None = None) -> List[AuditEvent]:
        if limit is None:
            return list(self._events)
        return self._events[-limit:]

    def verify_integrity(self) -> Tuple[bool, str]:
        """Recompute every link in the hash chain to detect tampering."""
        expected_prev = GENESIS_HASH
        for event in self._events:
            if event.prev_hash != expected_prev:
                return False, f"Chain broken at seq={event.seq}: prev_hash mismatch"
            hash_payload = {
                "seq": event.seq,
                "timestamp": event.timestamp,
                "event_type": event.event_type,
                "actor_id": event.actor_id,
                "target_id": event.target_id,
                "action": event.action,
                "outcome": event.outcome,
                "reason": event.reason,
                "details": event.details,
                "prev_hash": event.prev_hash,
            }
            recomputed = sha256_hex(canonical_json(hash_payload))
            if recomputed != event.entry_hash:
                return False, f"Content tampered at seq={event.seq}: entry_hash mismatch"
            expected_prev = event.entry_hash
        return True, f"Verified {len(self._events)} hash-chained audit events"
