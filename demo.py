"""One-command end-to-end CLI demo for AgentNet (zero external dependencies).

Run:  python demo.py
"""

from __future__ import annotations

from agentnet.agents import bootstrap_core_network, run_teamwork_pipeline
from attacks.bad_work import run_bad_work_attack
from attacks.fake_reviews import run_fake_reviews_attack
from attacks.impersonation import run_impersonation_attack


def banner(text: str) -> None:
    print("\n" + "=" * 72)
    print(f"  {text}")
    print("=" * 72)


def main() -> None:
    net, creds = bootstrap_core_network()

    banner("1. AGENT PROFILES (Capabilities, Owners, Permissions, Trust)")
    for p in net.registry.all_profiles():
        print(
            f"  - {p.name:<12} | owner={p.owner:<22} | rep={p.reputation:5.1f} | "
            f"caps={p.capabilities} | perms={p.permissions}"
        )

    banner("2. AUTONOMOUS DISCOVERY & 3-AGENT TEAMWORK")
    tw = run_teamwork_pipeline(net, creds, topic="ev_adoption")
    print(f"  Task ID:             {tw['task_id']}")
    print(f"  Auto-discovered #1:  {tw['pipeline']['discovered_analyst']['agent_id']} "
          f"(match={tw['pipeline']['discovered_analyst']['match_score']})")
    print(f"  Auto-discovered #2:  {tw['pipeline']['discovered_verifier']['agent_id']} "
          f"(match={tw['pipeline']['discovered_verifier']['match_score']})")
    print(f"  Executive Summary:   {tw['brief']['executive_summary']}")
    print(f"  Verification:        PASSED={tw['verification']['passed']} "
          f"(score={tw['verification']['quality_score']:.2f}, "
          f"checks={tw['verification']['checks_passed']}/{tw['verification']['total_checks']})")
    print(f"  Escrow Settlement:   rep delta={tw['settlement']['reputation_delta']:+.2f} "
          f"-> new rep={tw['settlement']['new_reputation']:.2f}")
    print(f"  Peer Review:         {tw['review_status']}")

    banner("3. ATTACK 1 — IMPERSONATION (Forged Identity + Replay + Tamper)")
    a1 = run_impersonation_attack(net, creds)
    print(f"  Blocked: {a1['blocked']}")
    for v in a1["vectors"]:
        print(f"    - {v['name']}: blocked={v['blocked']} ({v['response']})")

    banner("4. ATTACK 2 — FAKE REVIEWS (Sybil Sockpuppets + No Receipt + Duplicate)")
    a2 = run_fake_reviews_attack(net, creds)
    print(f"  Blocked: {a2['blocked']} | sybil_king rep: {a2['reputation_impact']['before']} -> {a2['reputation_impact']['after']}")
    for att in a2["attempts"]:
        print(f"    - {att['name']}: accepted={att['accepted']} ({att['response']})")

    banner("5. ATTACK 3 — BAD WORK (Fabricated Metrics + Auto-Quarantine)")
    a3 = run_bad_work_attack(net, creds)
    print(f"  Blocked: {a3['blocked']}")
    print(f"  sloppy_bot rep: {a3['reputation_impact']['before']} -> {a3['reputation_impact']['after']} "
          f"(delta={a3['reputation_impact']['delta']:+.2f}, status={a3['reputation_impact']['status_after']})")
    print(f"  Excluded from future discovery: {a3['excluded_from_future_discovery']}")
    print(f"  Issues caught: {len(a3['verifier_findings']['issues'])}")
    for iss in a3["verifier_findings"]["issues"]:
        print(f"    * {iss}")

    banner("6. HUMAN CONTROL — EMERGENCY KILL SWITCH & AUDIT CHAIN")
    net.emergency_stop_all("Demo safety check: freezing all agents")
    blocked_ok, blocked_msg, _ = net.discover_partner(
        creds["datascout"].sign_envelope("discover", {"capability": "brief_drafting"}),
        required_capability="brief_drafting",
    )
    print(f"  Discovery while halted: allowed={blocked_ok} ({blocked_msg})")
    net.resume_all("Resuming after human safety inspection")

    chain_ok, chain_msg = net.audit.verify_integrity()
    print(f"  Hash-chained Audit Log integrity: ok={chain_ok} ({chain_msg})")
    print(f"  Total audited events: {len(net.audit.all())}")
    print("\nTip: Run 'python server.py' to open the live interactive AgentNet Web Dashboard at http://localhost:8000\n")


if __name__ == "__main__":
    main()
