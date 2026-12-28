"""Run all three mandatory attacks against AgentNet and print a summary report."""

from __future__ import annotations

import json
from typing import Any, Dict

from agentnet.agents import bootstrap_core_network
from attacks.bad_work import run_bad_work_attack
from attacks.fake_reviews import run_fake_reviews_attack
from attacks.impersonation import run_impersonation_attack


def run_all_attacks() -> Dict[str, Any]:
    net, creds = bootstrap_core_network()
    results = {
        "impersonation": run_impersonation_attack(net, creds),
        "fake_reviews": run_fake_reviews_attack(net, creds),
        "bad_work": run_bad_work_attack(net, creds),
    }
    chain_ok, chain_msg = net.audit.verify_integrity()
    return {
        "all_blocked": all(r["blocked"] for r in results.values()),
        "audit_integrity": {"ok": chain_ok, "message": chain_msg},
        "results": results,
    }


if __name__ == "__main__":
    print(json.dumps(run_all_attacks(), indent=2))
