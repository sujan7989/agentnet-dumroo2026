"""Automated unit & integration tests for AgentNet."""

from __future__ import annotations

import unittest

from agentnet.agents import bootstrap_core_network, run_teamwork_pipeline
from agentnet.models import AgentStatus
from attacks.bad_work import run_bad_work_attack
from attacks.fake_reviews import run_fake_reviews_attack
from attacks.impersonation import run_impersonation_attack


class TestAgentNet(unittest.TestCase):
    def test_teamwork_pipeline_and_escrow_reward(self) -> None:
        net, creds = bootstrap_core_network()
        before_rep = net.registry.get("analystpro").reputation
        res = run_teamwork_pipeline(net, creds, topic="ev_adoption")

        self.assertTrue(res["ok"])
        self.assertEqual(res["pipeline"]["discovered_analyst"]["agent_id"], "analystpro")
        self.assertEqual(res["pipeline"]["discovered_verifier"]["agent_id"], "factguard")
        self.assertTrue(res["verification"]["passed"])
        self.assertGreaterEqual(res["verification"]["quality_score"], 0.99)
        self.assertGreater(net.registry.get("analystpro").reputation, before_rep)
        self.assertEqual(net.registry.get("analystpro").staked_reputation, 0.0)

        chain_ok, _ = net.audit.verify_integrity()
        self.assertTrue(chain_ok)

    def test_attack_impersonation_blocked(self) -> None:
        res = run_impersonation_attack()
        self.assertTrue(res["blocked"])
        for v in res["vectors"]:
            self.assertTrue(v["blocked"], f"Vector failed to block: {v['name']}")

    def test_attack_fake_reviews_blocked(self) -> None:
        res = run_fake_reviews_attack()
        self.assertTrue(res["blocked"])
        self.assertEqual(res["reputation_impact"]["net_gain"], 0.0)

    def test_attack_bad_work_slashed_and_quarantined(self) -> None:
        res = run_bad_work_attack()
        self.assertTrue(res["blocked"])
        self.assertLess(res["reputation_impact"]["after"], res["reputation_impact"]["before"])
        self.assertEqual(res["reputation_impact"]["status_after"], AgentStatus.QUARANTINED.value)
        self.assertTrue(res["excluded_from_future_discovery"])

    def test_human_kill_switch_and_resume(self) -> None:
        net, creds = bootstrap_core_network()
        net.emergency_stop_all("Safety freeze")
        ok, msg, matches = net.discover_partner(
            creds["datascout"].sign_envelope("discover", {"capability": "brief_drafting"}),
            required_capability="brief_drafting",
        )
        self.assertFalse(ok)
        self.assertEqual(matches, [])
        self.assertIn("kill switch", msg.lower())

        net.resume_all("All clear")
        ok2, _, matches2 = net.discover_partner(
            creds["datascout"].sign_envelope("discover", {"capability": "brief_drafting"}),
            required_capability="brief_drafting",
        )
        self.assertTrue(ok2)
        self.assertGreaterEqual(len(matches2), 1)

    def test_audit_tamper_detection(self) -> None:
        net, creds = bootstrap_core_network()
        run_teamwork_pipeline(net, creds, topic="ai_energy")
        ok, _ = net.audit.verify_integrity()
        self.assertTrue(ok)

        # Mutate an event in place to verify tamper detection catches it
        net.audit._events[0].reason = "TAMPERED"
        ok_after, msg = net.audit.verify_integrity()
        self.assertFalse(ok_after)
        self.assertIn("tampered", msg.lower())

    def test_permission_enforcement(self) -> None:
        net, creds = bootstrap_core_network()
        # AnalystPro lacks 'audit:write' permission, so it cannot verify tasks
        ok, msg, _ = net.finalize_task_verification(
            creds["analystpro"].sign_envelope("verify_task", {"task_id": "t1"}),
            task_id="t1",
            verification={"passed": True, "quality_score": 1.0},
        )
        self.assertFalse(ok)
        self.assertIn("permission denied", msg.lower())


if __name__ == "__main__":
    unittest.main()
