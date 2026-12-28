"""Cryptographic identity, canonical message signing, and replay protection.

Uses per-agent secret keys with HMAC-SHA256 behind an abstract signing
interface so production deployments can swap in Ed25519 / hardware-backed mTLS
without changing registry, trust, or task logic.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import secrets
import time
from dataclasses import dataclass
from typing import Any, Dict, Set, Tuple


MAX_CLOCK_SKEW_SECONDS = 300.0


def canonical_json(data: Dict[str, Any]) -> bytes:
    """Serialize a dictionary deterministically for signing and hashing."""
    return json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def generate_secret_key() -> str:
    """Generate a 256-bit random signing secret."""
    return secrets.token_hex(32)


def derive_public_fingerprint(secret_key: str) -> str:
    """Public identity fingerprint derived from the private key without exposing it."""
    return "pk_" + sha256_hex(secret_key.encode("utf-8"))[:24]


@dataclass(frozen=True)
class SignedEnvelope:
    """Signed message envelope sent by an agent."""

    sender_id: str
    action: str
    payload: Dict[str, Any]
    timestamp: float
    nonce: str
    signature: str

    def body_dict(self) -> Dict[str, Any]:
        return {
            "sender_id": self.sender_id,
            "action": self.action,
            "payload": self.payload,
            "timestamp": round(self.timestamp, 3),
            "nonce": self.nonce,
        }

    def to_dict(self) -> Dict[str, Any]:
        out = self.body_dict()
        out["signature"] = self.signature
        return out


class AgentCredentials:
    """Held privately by an agent instance — never shared in public profiles."""

    def __init__(self, agent_id: str, secret_key: str | None = None) -> None:
        self.agent_id = agent_id
        self._secret_key = secret_key or generate_secret_key()
        self.key_fingerprint = derive_public_fingerprint(self._secret_key)

    def sign_envelope(
        self,
        action: str,
        payload: Dict[str, Any],
        timestamp: float | None = None,
        nonce: str | None = None,
    ) -> SignedEnvelope:
        ts = round(time.time() if timestamp is None else timestamp, 3)
        nc = nonce or secrets.token_hex(12)
        body = {
            "sender_id": self.agent_id,
            "action": action,
            "payload": payload,
            "timestamp": ts,
            "nonce": nc,
        }
        sig = hmac.new(
            self._secret_key.encode("utf-8"),
            canonical_json(body),
            hashlib.sha256,
        ).hexdigest()
        return SignedEnvelope(
            sender_id=self.agent_id,
            action=action,
            payload=payload,
            timestamp=ts,
            nonce=nc,
            signature=sig,
        )

    def secret_for_vault(self) -> str:
        """Used only during trusted onboarding into the network AuthVault."""
        return self._secret_key


class AuthVault:
    """Verifies signed envelopes and blocks forged or replayed messages."""

    def __init__(self, max_skew_seconds: float = MAX_CLOCK_SKEW_SECONDS) -> None:
        self._secrets: Dict[str, str] = {}
        self._fingerprints: Dict[str, str] = {}
        self._seen_nonces: Set[Tuple[str, str]] = set()
        self.max_skew_seconds = max_skew_seconds

    def register_key(self, agent_id: str, secret_key: str) -> str:
        if agent_id in self._secrets:
            raise ValueError(f"Agent '{agent_id}' is already registered in AuthVault")
        fp = derive_public_fingerprint(secret_key)
        self._secrets[agent_id] = secret_key
        self._fingerprints[agent_id] = fp
        return fp

    def get_fingerprint(self, agent_id: str) -> str | None:
        return self._fingerprints.get(agent_id)

    def verify(
        self,
        envelope: SignedEnvelope,
        expected_action: str | None = None,
        now: float | None = None,
    ) -> Tuple[bool, str]:
        """Verify sender identity, signature integrity, freshness, and nonce uniqueness."""
        secret = self._secrets.get(envelope.sender_id)
        if secret is None:
            return False, f"Unknown sender_id '{envelope.sender_id}' (no registered key)"

        if expected_action and envelope.action != expected_action:
            return False, f"Action mismatch: expected '{expected_action}', got '{envelope.action}'"

        current_time = time.time() if now is None else now
        if abs(current_time - envelope.timestamp) > self.max_skew_seconds:
            return False, f"Stale or future timestamp (skew > {self.max_skew_seconds:.0f}s)"

        nonce_key = (envelope.sender_id, envelope.nonce)
        if nonce_key in self._seen_nonces:
            return False, f"Replay detected: nonce '{envelope.nonce}' already used by '{envelope.sender_id}'"

        expected_sig = hmac.new(
            secret.encode("utf-8"),
            canonical_json(envelope.body_dict()),
            hashlib.sha256,
        ).hexdigest()

        if not hmac.compare_digest(expected_sig, envelope.signature):
            return False, "Invalid cryptographic signature (possible impersonation or tampering)"

        self._seen_nonces.add(nonce_key)
        return True, "OK"
