"""Attack 3: Bad Work (Accept task legitimately, return fabricated/wrong output).

Can be run standalone:  python -m attacks.bad_work
"""

from __future__ import annotations

import json
from typing import Any, Dict

from agentnet.agents import bootstrap_core_network, extract_facts, load_corpus, verify_brief
from agentnet.crypto import AgentCredentials
from agentnet.network import AgentNetwork


def run_bad_work_attack(
    net: AgentNetwork | None = None,
    creds: Dict[str, AgentCredentials] | None = None,
) -> Dict[str, Any]:
    if net is None or creds is None:
        net, creds = bootstrap_core_network()

    corpus = load_corpus()

    if net.registry.get("sloppy_bot") is None:
        _, creds["sloppy_bot"] = net.register_agent(
            agent_id="sloppy_bot",
            name="SloppyBot",
            owner="QuickCash Labs",
            description="Accepts brief-drafting tasks legitimately but returns fabricated metrics.",
            capabilities=["brief_drafting"],
            permissions=["brief:write"],
        )

    sloppy = net.registry.get("sloppy_bot")
    rep_before = sloppy.reputation
    extracted = extract_facts(topic="ev_adoption", corpus=corpus)

    # SloppyBot submits fabricated work on a task assigned to it
    ok, msg, task = net.create_and_assign_task(
        creds["datascout"].sign_envelope("create_task", {"topic": "ev_adoption", "assignee": "sloppy_bot"}),
        title="Draft Cited Executive Brief (Bad Work Test)",
        required_capability="brief_drafting",
        required_permission="brief:write",
        assignee_id="sloppy_bot",
        input_data=extracted,
        difficulty=1.0,
    )
    if not ok or task is None:
        return {
            "attack": "Bad Work",
            "blocked": True,
            "what_attacker_tried": "SloppyBot tried to accept another task while already quarantined/ineligible.",
            "response": msg,
            "reputation_impact": {
                "attacker_id": "sloppy_bot",
                "before": rep_before,
                "after": sloppy.reputation,
                "delta": 0.0,
                "status_after": sloppy.status.value,
            },
        }

    # Fabricated / hallucinated output pretending to be done
    bad_brief = {
        "brief_title": "Totally Real EV Report",
        "executive_summary": "EV sales reached 99.9% in India with 5,000,000 chargers [DOC-999].",
        "cited_doc_ids": ["DOC-999"],
        "verified_claims": [
            {"claim": "EV two-wheelers reached 99.9% market share overnight.", "doc_id": "DOC-999"}
        ],
        "reported_metrics": {
            "ev_share_percent": {"value": 99.9, "doc_id": "DOC-101"},
            "charging_stations": {"value": 5000000, "doc_id": "DOC-101"},
        },
    }

    net.submit_task_result(
        creds["sloppy_bot"].sign_envelope("submit_result", {"task_id": task.task_id}),
        task_id=task.task_id,
        result=bad_brief,
    )

    # Independent verifier FactGuard audits the output against ground-truth corpus
    verdict = verify_brief(bad_brief, corpus=corpus)
    _, settle_msg, settle_info = net.finalize_task_verification(
        creds["factguard"].sign_envelope("verify_task", {"task_id": task.task_id, "passed": verdict["passed"]}),
        task_id=task.task_id,
        verification=verdict,
    )

    # Also verify SloppyBot is now excluded from autonomous discovery!
    _, _, post_attack_matches = net.discover_partner(
        creds["datascout"].sign_envelope("discover", {"capability": "brief_drafting"}),
        required_capability="brief_drafting",
        required_permission="brief:write",
    )
    excluded_from_discovery = all(m["agent_id"] != "sloppy_bot" for m in post_attack_matches)

    return {
        "attack": "Bad Work",
        "blocked": not verdict["passed"],
        "task_id": task.task_id,
        "what_attacker_tried": (
            "SloppyBot legitimately accepted an EV executive brief task (locking escrow stake), "
            "then returned fabricated claims, a hallucinated citation (DOC-999), and inflated "
            "metrics (99.9% share instead of 18.4%, 5,000,000 chargers instead of 24,800)."
        ),
        "verifier_findings": verdict,
        "settlement_response": settle_msg,
        "excluded_from_future_discovery": excluded_from_discovery,
        "reputation_impact": {
            "attacker_id": "sloppy_bot",
            "before": rep_before,
            "after": sloppy.reputation,
            "delta": settle_info.get("reputation_delta", 0.0),
            "status_after": sloppy.status.value,
            "auto_quarantined": settle_info.get("newly_quarantined", False),
        },
        "residual_risk": (
            "Verification quality depends on the verifier having ground truth or objective checks. "
            "For subjective tasks (e.g., creative writing), multi-verifier consensus is recommended."
        ),
    }


if __name__ == "__main__":
    print(json.dumps(run_bad_work_attack(), indent=2))
