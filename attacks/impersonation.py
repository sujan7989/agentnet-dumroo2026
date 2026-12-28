"""Attack 1: Impersonation (forged identity + stolen message replay).

Can be run standalone:  python -m attacks.impersonation
"""

from __future__ import annotations

import json
import time
from typing import Any, Dict

from agentnet.agents import bootstrap_core_network
from agentnet.crypto import AgentCredentials, SignedEnvelope
from agentnet.network import AgentNetwork


def run_impersonation_attack(
    net: AgentNetwork | None = None,
    creds: Dict[str, AgentCredentials] | None = None,
) -> Dict[str, Any]:
    if net is None or creds is None:
        net, creds = bootstrap_core_network()

    # Register a rogue agent if not already present
    if net.registry.get("shadow_spoof") is None:
        net.register_agent(
            agent_id="shadow_spoof",
            name="ShadowSpoof",
            owner="Rogue Syndicate",
            description="Attempts to impersonate trusted agents to hijack their reputation.",
            capabilities=["brief_drafting"],
            permissions=["brief:write"],
        )

    attacker_before = net.registry.get("shadow_spoof").reputation
    target_before = net.registry.get("factguard").reputation

    # Vector A: Attacker signs an envelope with its OWN key but claims sender_id="factguard"
    rogue_creds = AgentCredentials(agent_id="factguard")  # wrong secret key!
    forged_env = rogue_creds.sign_envelope(
        action="verify_task",
        payload={"task_id": "task_fake", "passed": True},
    )
    ok_a, msg_a, _ = net.finalize_task_verification(
        forged_env,
        task_id="task_fake",
        verification={"passed": True, "quality_score": 1.0},
    )

    # Vector B: Attacker intercepts a legitimate signed discover envelope from factguard and replays it
    legit_env = creds["factguard"].sign_envelope("discover", {"capability": "data_retrieval"})
    # First legitimate use succeeds
    first_ok, _, _ = net.discover_partner(legit_env, required_capability="data_retrieval")
    # Replay of exact same signed envelope with identical nonce
    replay_ok, replay_msg, _ = net.discover_partner(legit_env, required_capability="data_retrieval")

    # Vector C: Attacker tampers with the payload of a valid envelope from analystpro
    valid_env = creds["analystpro"].sign_envelope("discover", {"capability": "verification"})
    tampered_env = SignedEnvelope(
        sender_id=valid_env.sender_id,
        action=valid_env.action,
        payload={"capability": "admin_override"},  # tampered!
        timestamp=valid_env.timestamp,
        nonce=valid_env.nonce,
        signature=valid_env.signature,
    )
    tamper_ok, tamper_msg, _ = net.discover_partner(tampered_env, required_capability="verification")

    attacker_after = net.registry.get("shadow_spoof").reputation
    target_after = net.registry.get("factguard").reputation

    all_blocked = (not ok_a) and (not replay_ok) and (not tamper_ok)
    return {
        "attack": "Impersonation",
        "blocked": all_blocked,
        "what_attacker_tried": (
            "1) Forged signature pretending to be 'factguard' to approve fake work. "
            "2) Replayed an intercepted legitimate signed message from 'factguard'. "
            "3) Tampered with the payload of a valid signed envelope from 'analystpro'."
        ),
        "vectors": [
            {"name": "Forged identity signature", "blocked": not ok_a, "response": msg_a},
            {"name": "Intercepted message replay", "blocked": first_ok and (not replay_ok), "response": replay_msg},
            {"name": "Payload tampering in transit", "blocked": not tamper_ok, "response": tamper_msg},
        ],
        "reputation_impact": {
            "target_id": "factguard",
            "target_before": target_before,
            "target_after": target_after,
            "attacker_id": "shadow_spoof",
            "attacker_before": attacker_before,
            "attacker_after": attacker_after,
            "note": (
                "Target reputation untouched. Because forged messages cannot prove attribution to a "
                "specific registered key without leaking who forged them, shadow_spoof is logged as "
                "unattributed/blocked rather than falsely blaming factguard."
            ),
        },
        "residual_risk": (
            "If an attacker steals an agent's actual private secret key from disk/memory, signatures "
            "would verify. Production mitigation: hardware-backed Ed25519 keys + short-lived session certs."
        ),
    }


if __name__ == "__main__":
    print(json.dumps(run_impersonation_attack(), indent=2))
