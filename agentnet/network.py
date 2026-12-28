"""AgentNetwork: Core orchestrator uniting AuthVault, Registry, Trust, Audit, and Human Control."""

from __future__ import annotations

import time
import uuid
from typing import Any, Callable, Dict, List, Optional, Tuple

from .audit import AuditLog
from .crypto import AgentCredentials, AuthVault, SignedEnvelope, canonical_json, sha256_hex
from .models import AgentProfile, AgentStatus, ReviewRecord, TaskRecord, TaskStatus
from .registry import AgentRegistry
from .trust import PASS_QUALITY_THRESHOLD, PROBATIONARY_REPUTATION, TrustEngine


class AgentNetwork:
    """Secure network where AI agents discover partners, execute verified tasks, and earn trust."""

    def __init__(self) -> None:
        self.vault = AuthVault()
        self.registry = AgentRegistry()
        self.trust = TrustEngine()
        self.audit = AuditLog()
        self.tasks: Dict[str, TaskRecord] = {}
        self.global_halted: bool = False
        self.global_halt_reason: str = ""
        self._agent_executors: Dict[str, Callable[[TaskRecord, Dict[str, Any]], Dict[str, Any]]] = {}

    def register_agent(
        self,
        agent_id: str,
        name: str,
        owner: str,
        description: str,
        capabilities: List[str],
        permissions: List[str],
        initial_reputation: float = PROBATIONARY_REPUTATION,
        trusted_bootstrap: bool = False,
    ) -> Tuple[AgentProfile, AgentCredentials]:
        """Onboard an agent with unique credentials and strict anti-Sybil reputation cap."""
        creds = AgentCredentials(agent_id=agent_id)
        fp = self.vault.register_key(agent_id, creds.secret_for_vault())

        # Non-bootstrap agents are capped at probationary reputation (20.0)
        starting_rep = initial_reputation if trusted_bootstrap else min(initial_reputation, PROBATIONARY_REPUTATION)

        profile = AgentProfile(
            agent_id=agent_id,
            name=name,
            owner=owner,
            description=description,
            capabilities=capabilities,
            permissions=permissions,
            key_fingerprint=fp,
            reputation=round(starting_rep, 2),
        )
        self.registry.register(profile)
        self.audit.record(
            event_type="REGISTER",
            actor_id=agent_id,
            target_id=agent_id,
            action="register_agent",
            outcome="ALLOWED",
            reason=(
                f"Registered '{name}' (owner={owner}, rep={starting_rep:.1f}, "
                f"bootstrap={trusted_bootstrap})"
            ),
            details={"capabilities": capabilities, "permissions": permissions, "fingerprint": fp},
        )
        return profile, creds

    def attach_executor(
        self,
        agent_id: str,
        executor: Callable[[TaskRecord, Dict[str, Any]], Dict[str, Any]],
    ) -> None:
        self._agent_executors[agent_id] = executor

    # ------------------------------------------------------------------
    # Human Control (Kill Switch & Agent Pause/Stop/Reinstate)
    # ------------------------------------------------------------------

    def emergency_stop_all(self, reason: str = "Human emergency kill switch activated") -> None:
        self.global_halted = True
        self.global_halt_reason = reason
        self.audit.record(
            event_type="HUMAN_CONTROL",
            actor_id="human_operator",
            target_id="ALL_AGENTS",
            action="emergency_stop_all",
            outcome="HUMAN_CONTROL",
            reason=reason,
        )

    def resume_all(self, reason: str = "Human operator resumed network operations") -> None:
        self.global_halted = False
        self.global_halt_reason = ""
        self.audit.record(
            event_type="HUMAN_CONTROL",
            actor_id="human_operator",
            target_id="ALL_AGENTS",
            action="resume_all",
            outcome="HUMAN_CONTROL",
            reason=reason,
        )

    def set_agent_status(self, agent_id: str, status: AgentStatus, reason: str) -> bool:
        profile = self.registry.get(agent_id)
        if profile is None:
            return False
        old_status = profile.status
        profile.status = status
        if status == AgentStatus.ACTIVE:
            profile.consecutive_failures = 0
            if profile.reputation < 15.0:
                profile.reputation = 15.0
        self.audit.record(
            event_type="HUMAN_CONTROL",
            actor_id="human_operator",
            target_id=agent_id,
            action=f"set_status:{status.value}",
            outcome="HUMAN_CONTROL",
            reason=f"{old_status.value} -> {status.value}: {reason}",
        )
        return True

    def _check_operational(self, agent_id: str, action: str) -> Tuple[bool, str]:
        if self.global_halted:
            return False, f"Network halted by human kill switch: {self.global_halt_reason}"
        profile = self.registry.get(agent_id)
        if profile is None:
            return False, f"Agent '{agent_id}' not found"
        if profile.status != AgentStatus.ACTIVE:
            return False, f"Agent '{agent_id}' is {profile.status.value} and cannot perform '{action}'"
        return True, "OK"

    # ------------------------------------------------------------------
    # Signed Message Verification Gateway
    # ------------------------------------------------------------------

    def verify_signed_request(
        self,
        envelope: SignedEnvelope,
        expected_action: str,
        required_permission: str | None = None,
        actual_caller_label: str | None = None,
    ) -> Tuple[bool, str]:
        """Verify cryptographic signature, replay protection, status, and permissions."""
        ok, msg = self.vault.verify(envelope, expected_action=expected_action)
        if not ok:
            self.audit.record(
                event_type="SECURITY",
                actor_id=actual_caller_label or envelope.sender_id,
                target_id=envelope.sender_id,
                action=expected_action,
                outcome="BLOCKED",
                reason=msg,
                details={"nonce": envelope.nonce, "timestamp": envelope.timestamp},
            )
            return False, msg

        op_ok, op_msg = self._check_operational(envelope.sender_id, expected_action)
        if not op_ok:
            self.audit.record(
                event_type="CONTROL_BLOCK",
                actor_id=envelope.sender_id,
                target_id=envelope.sender_id,
                action=expected_action,
                outcome="BLOCKED",
                reason=op_msg,
            )
            return False, op_msg

        if required_permission:
            profile = self.registry.get(envelope.sender_id)
            if not profile or required_permission not in profile.permissions:
                reason = f"Permission denied: '{envelope.sender_id}' lacks '{required_permission}'"
                self.audit.record(
                    event_type="PERMISSION",
                    actor_id=envelope.sender_id,
                    target_id=envelope.sender_id,
                    action=expected_action,
                    outcome="BLOCKED",
                    reason=reason,
                )
                return False, reason

        return True, "OK"

    # ------------------------------------------------------------------
    # Discovery & Task Lifecycle
    # ------------------------------------------------------------------

    def discover_partner(
        self,
        envelope: SignedEnvelope,
        required_capability: str,
        required_permission: str | None = None,
        exclude_ids: set[str] | None = None,
        prefer_independent_owner: bool = False,
        min_reputation: float = 0.0,
    ) -> Tuple[bool, str, List[Dict[str, Any]]]:
        """Authenticated autonomous discovery of the best partner agent."""
        ok, msg = self.verify_signed_request(envelope, expected_action="discover")
        if not ok:
            return False, msg, []

        requester = self.registry.get(envelope.sender_id)
        exclude = set(exclude_ids or set())
        exclude.add(envelope.sender_id)
        exclude_owner = requester.owner if (prefer_independent_owner and requester) else None

        matches = self.registry.discover(
            required_capability=required_capability,
            required_permission=required_permission,
            exclude_ids=exclude,
            exclude_owner=exclude_owner,
            min_reputation=min_reputation,
        )
        chosen = matches[0]["agent_id"] if matches else "NONE"
        self.audit.record(
            event_type="DISCOVERY",
            actor_id=envelope.sender_id,
            target_id=chosen,
            action=f"discover:{required_capability}",
            outcome="ALLOWED" if matches else "FAILED",
            reason=(
                f"Auto-matched '{chosen}' (score={matches[0]['match_score']}) from {len(matches)} eligible candidates"
                if matches
                else f"No eligible ACTIVE agent found for capability '{required_capability}'"
            ),
            details={"matches": matches[:3]},
        )
        return True, "OK", matches

    def create_and_assign_task(
        self,
        envelope: SignedEnvelope,
        title: str,
        required_capability: str,
        required_permission: str,
        assignee_id: str,
        input_data: Dict[str, Any],
        difficulty: float = 1.0,
    ) -> Tuple[bool, str, TaskRecord | None]:
        """Create a task, verify assignee eligibility, and lock escrow stake."""
        ok, msg = self.verify_signed_request(envelope, expected_action="create_task")
        if not ok:
            return False, msg, None

        assignee = self.registry.get(assignee_id)
        if not assignee:
            return False, f"Assignee '{assignee_id}' does not exist", None
        if assignee.status != AgentStatus.ACTIVE:
            return False, f"Assignee '{assignee_id}' is {assignee.status.value}", None
        if required_capability not in assignee.capabilities:
            return False, f"Assignee '{assignee_id}' lacks capability '{required_capability}'", None
        if required_permission not in assignee.permissions:
            return False, f"Assignee '{assignee_id}' lacks permission '{required_permission}'", None

        task_id = f"task_{uuid.uuid4().hex[:8]}"
        task = TaskRecord(
            task_id=task_id,
            title=title,
            required_capability=required_capability,
            required_permission=required_permission,
            requester_id=envelope.sender_id,
            input_data=input_data,
            difficulty=difficulty,
            assigned_to=assignee_id,
            status=TaskStatus.ASSIGNED,
        )

        escrow_ok, escrow_msg, _ = self.trust.lock_escrow(assignee, task)
        if not escrow_ok:
            self.audit.record(
                event_type="ESCROW",
                actor_id=assignee_id,
                target_id=task_id,
                action="lock_escrow",
                outcome="BLOCKED",
                reason=escrow_msg,
            )
            return False, escrow_msg, None

        self.tasks[task_id] = task
        self.audit.record(
            event_type="TASK_ASSIGNED",
            actor_id=envelope.sender_id,
            target_id=assignee_id,
            action="create_task",
            outcome="ALLOWED",
            reason=f"Assigned '{title}' ({task_id}) to '{assignee_id}'. {escrow_msg}",
            details={"task_id": task_id, "difficulty": difficulty, "escrow_stake": task.escrow_stake},
        )
        return True, "OK", task

    def submit_task_result(
        self,
        envelope: SignedEnvelope,
        task_id: str,
        result: Dict[str, Any],
    ) -> Tuple[bool, str]:
        """Worker agent submits signed task output."""
        ok, msg = self.verify_signed_request(envelope, expected_action="submit_result")
        if not ok:
            return False, msg

        task = self.tasks.get(task_id)
        if not task:
            return False, f"Task '{task_id}' not found"
        if task.assigned_to != envelope.sender_id:
            reason = f"Unauthorized: '{envelope.sender_id}' is not assigned to '{task_id}'"
            self.audit.record(
                event_type="SECURITY",
                actor_id=envelope.sender_id,
                target_id=task_id,
                action="submit_result",
                outcome="BLOCKED",
                reason=reason,
            )
            return False, reason

        task.result = result
        task.status = TaskStatus.SUBMITTED
        self.audit.record(
            event_type="TASK_SUBMITTED",
            actor_id=envelope.sender_id,
            target_id=task_id,
            action="submit_result",
            outcome="ALLOWED",
            reason=f"Submitted result for '{task.title}'",
            details={"summary_keys": sorted(result.keys())},
        )
        return True, "OK"

    def finalize_task_verification(
        self,
        envelope: SignedEnvelope,
        task_id: str,
        verification: Dict[str, Any],
    ) -> Tuple[bool, str, Dict[str, Any]]:
        """Independent verifier audits output, generates receipt, and settles escrow."""
        ok, msg = self.verify_signed_request(
            envelope,
            expected_action="verify_task",
            required_permission="audit:write",
        )
        if not ok:
            return False, msg, {}

        task = self.tasks.get(task_id)
        if not task or not task.assigned_to:
            return False, f"Task '{task_id}' not found or unassigned", {}
        if task.status != TaskStatus.SUBMITTED:
            return False, f"Task '{task_id}' is not in SUBMITTED state (status={task.status.value})", {}
        if envelope.sender_id == task.assigned_to:
            reason = "Conflict of interest: worker cannot verify its own task"
            self.audit.record(
                event_type="SECURITY",
                actor_id=envelope.sender_id,
                target_id=task_id,
                action="verify_task",
                outcome="BLOCKED",
                reason=reason,
            )
            return False, reason, {}

        worker = self.registry.get(task.assigned_to)
        if not worker:
            return False, "Worker profile missing", {}

        score = float(verification.get("quality_score", 0.0))
        passed = bool(verification.get("passed", score >= PASS_QUALITY_THRESHOLD)) and score >= PASS_QUALITY_THRESHOLD

        task.verifier_id = envelope.sender_id
        task.verification = verification
        task.status = TaskStatus.VERIFIED if passed else TaskStatus.REJECTED
        task.completed_at = time.time()
        task.receipt_hash = sha256_hex(
            canonical_json(
                {
                    "task_id": task.task_id,
                    "worker": task.assigned_to,
                    "verifier": envelope.sender_id,
                    "status": task.status.value,
                    "quality_score": round(score, 3),
                }
            )
        )

        delta, newly_quarantined, explanation = self.trust.settle_task_escrow(
            agent=worker,
            task=task,
            passed=passed,
            quality_score=score,
        )

        self.audit.record(
            event_type="VERIFICATION",
            actor_id=envelope.sender_id,
            target_id=worker.agent_id,
            action="verify_task",
            outcome="COMPLETED" if passed else "FAILED",
            reason=explanation,
            details={
                "task_id": task.task_id,
                "quality_score": round(score, 3),
                "reputation_delta": delta,
                "new_reputation": worker.reputation,
                "newly_quarantined": newly_quarantined,
                "issues": verification.get("issues", []),
                "receipt_hash": task.receipt_hash[:16],
            },
        )
        return True, explanation, {
            "task_id": task.task_id,
            "passed": passed,
            "quality_score": score,
            "reputation_delta": delta,
            "new_reputation": worker.reputation,
            "newly_quarantined": newly_quarantined,
            "receipt_hash": task.receipt_hash,
        }

    def submit_review(
        self,
        envelope: SignedEnvelope,
        target_id: str,
        task_id: str | None,
        score: float,
        comment: str,
    ) -> Tuple[bool, str, ReviewRecord | None]:
        """Submit a signed peer review evaluated against anti-Sybil rules."""
        ok, msg = self.verify_signed_request(envelope, expected_action="submit_review")
        if not ok:
            return False, msg, None

        reviewer = self.registry.get(envelope.sender_id)
        target = self.registry.get(target_id)
        if not reviewer or not target:
            return False, "Reviewer or target agent does not exist", None

        task = self.tasks.get(task_id) if task_id else None
        review = self.trust.submit_review(reviewer, target, task, score, comment)

        self.audit.record(
            event_type="REVIEW",
            actor_id=reviewer.agent_id,
            target_id=target.agent_id,
            action="submit_review",
            outcome="ALLOWED" if review.accepted else "BLOCKED",
            reason=review.reason,
            details={
                "review_id": review.review_id,
                "task_id": review.task_id,
                "score": review.score,
                "weight": review.weight,
                "reputation_delta": review.reputation_delta,
            },
        )
        return review.accepted, review.reason, review

    # ------------------------------------------------------------------
    # State Snapshot (for Dashboard / CLI)
    # ------------------------------------------------------------------

    def snapshot(self) -> Dict[str, Any]:
        chain_ok, chain_msg = self.audit.verify_integrity()
        return {
            "global_halted": self.global_halted,
            "global_halt_reason": self.global_halt_reason,
            "audit_integrity": {"ok": chain_ok, "message": chain_msg},
            "agents": [p.to_public_dict() for p in self.registry.all_profiles()],
            "tasks": [t.to_dict() for t in sorted(self.tasks.values(), key=lambda x: x.created_at, reverse=True)],
            "escrows": [e.to_dict() for e in sorted(self.trust.escrows.values(), key=lambda x: x.updated_at, reverse=True)],
            "reviews": [r.to_dict() for r in sorted(self.trust.reviews.values(), key=lambda x: x.created_at, reverse=True)],
            "audit_events": [e.to_dict() for e in reversed(self.audit.all(limit=120))],
        }
