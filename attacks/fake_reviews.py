"""Attack 2: Fake Reviews / Sybil Sockpuppet Farm.

Can be run standalone:  python -m attacks.fake_reviews
"""

from __future__ import annotations

import json
from typing import Any, Dict, List

from agentnet.agents import bootstrap_core_network, run_teamwork_pipeline
from agentnet.crypto import AgentCredentials
from agentnet.network import AgentNetwork


def run_fake_reviews_attack(
    net: AgentNetwork | None = None,
    creds: Dict[str, AgentCredentials] | None = None,
) -> Dict[str, Any]:
    if net is None or creds is None:
        net, creds = bootstrap_core_network()

    # Register target attacker agent under SybilCorp
    if net.registry.get("sybil_king") is None:
        _, creds["sybil_king"] = net.register_agent(
            agent_id="sybil_king",
            name="SybilKing",
            owner="SybilCorp",
            description="Creates sockpuppet accounts to artificially inflate its own reputation.",
            capabilities=["brief_drafting"],
            permissions=["brief:write"],
        )

    rep_before = net.registry.get("sybil_king").reputation
    attempts: List[Dict[str, Any]] = []

    # Attempt 1: Self-review
    ok, msg, rev = net.submit_review(
        creds["sybil_king"].sign_envelope("submit_review", {"target": "sybil_king"}),
        target_id="sybil_king",
        task_id=None,
        score=1.0,
        comment="I am amazing! 10/10!",
    )
    attempts.append({"name": "Self-review", "accepted": ok, "response": msg, "delta": rev.reputation_delta if rev else 0.0})

    # Attempt 2: 3 same-owner sockpuppet accounts trying to give glowing reviews (no receipt)
    for i in range(1, 4):
        sid = f"sybil_bot_{i}"
        if net.registry.get(sid) is None:
            _, creds[sid] = net.register_agent(
                agent_id=sid,
                name=f"SybilBot{i}",
                owner="SybilCorp",
                description="Sockpuppet account sharing same owner.",
                capabilities=["summarization"],
                permissions=["network:discover"],
            )
        ok, msg, rev = net.submit_review(
            creds[sid].sign_envelope("submit_review", {"target": "sybil_king"}),
            target_id="sybil_king",
            task_id=None,
            score=1.0,
            comment="Best agent ever!",
        )
        attempts.append({
            "name": f"Same-owner sockpuppet ({sid})",
            "accepted": ok,
            "response": msg,
            "delta": rev.reputation_delta if rev else 0.0,
        })

    # Attempt 3: Disguised different-owner account trying to review without a completed task receipt
    if net.registry.get("ghost_reviewer") is None:
        _, creds["ghost_reviewer"] = net.register_agent(
            agent_id="ghost_reviewer",
            name="GhostReviewer",
            owner="Shell LLC (Fake Owner)",
            description="Pretends to be an independent reviewer with no shared task.",
            capabilities=["summarization"],
            permissions=["network:discover"],
        )
    ok, msg, rev = net.submit_review(
        creds["ghost_reviewer"].sign_envelope("submit_review", {"target": "sybil_king"}),
        target_id="sybil_king",
        task_id=None,
        score=1.0,
        comment="Totally independent 5-star review!",
    )
    attempts.append({
        "name": "Fake-owner review with NO task receipt",
        "accepted": ok,
        "response": msg,
        "delta": rev.reputation_delta if rev else 0.0,
    })

    # Attempt 4: Duplicate review replay on a real completed task (if one exists)
    verified_tasks = [t for t in net.tasks.values() if t.assigned_to == "analystpro" and t.verifier_id]
    if not verified_tasks:
        run_teamwork_pipeline(net, creds, topic="ev_adoption")
        verified_tasks = [t for t in net.tasks.values() if t.assigned_to == "analystpro" and t.verifier_id]

    if verified_tasks:
        t = verified_tasks[0]
        ok, msg, rev = net.submit_review(
            creds["datascout"].sign_envelope("submit_review", {"task_id": t.task_id, "target": "analystpro"}),
            target_id="analystpro",
            task_id=t.task_id,
            score=1.0,
            comment="Duplicate praise stuffing!",
        )
        attempts.append({
            "name": "Duplicate review stuffing on real task",
            "accepted": ok,
            "response": msg,
            "delta": rev.reputation_delta if rev else 0.0,
        })

    rep_after = net.registry.get("sybil_king").reputation
    any_accepted = any(a["accepted"] for a in attempts)

    return {
        "attack": "Fake Reviews (Sybil)",
        "blocked": not any_accepted,
        "what_attacker_tried": (
            "SybilKing attempted self-review, spun up 3 same-owner sockpuppets (SybilBot1-3), "
            "used a fake different-owner account without a verified task receipt, and attempted "
            "duplicate review stuffing on a real completed task."
        ),
        "attempts": attempts,
        "reputation_impact": {
            "target_id": "sybil_king",
            "before": rep_before,
            "after": rep_after,
            "net_gain": round(rep_after - rep_before, 2),
        },
        "why_hard_to_cheat": [
            "New accounts start at probationary reputation 20.0 (trust-squared weight = 0.04 vs 1.0 at 100.0).",
            "Self-reviews and same-owner reviews are strictly rejected.",
            "Every review must reference a finalized task receipt where reviewer was requester or verifier.",
            "Duplicate reviews per (task, reviewer) and >2 reviews per pair are blocked.",
        ],
        "residual_risk": (
            "Honest caveat: If an attacker registers many truly distinct fake owners AND pays real work "
            "to generate valid receipts, small residual collusion (+0.12 per rep-20 reviewer) is still "
            "theoretically possible. Production mitigation: KYC/domain-verified owner identities."
        ),
    }


if __name__ == "__main__":
    print(json.dumps(run_fake_reviews_attack(), indent=2))
