"""Trust, anti-Sybil review scoring, Escrow staking, and Quarantine circuit breaker.

Bonus feature included:
  Trust-Weighted Escrow & Stake Slashing (inspired by Proof-of-Stake clearinghouses):
  Agents must lock reputation in escrow before executing a task. Verified work
  refunds the stake and pays a reward; bad work slashes the stake plus an
  asymmetric penalty. Falling below the quarantine threshold or failing
  repeatedly triggers an automatic circuit breaker until human review.
"""

from __future__ import annotations

import time
import uuid
from typing import Dict, Set, Tuple

from .models import AgentProfile, AgentStatus, EscrowRecord, ReviewRecord, TaskRecord, TaskStatus


MIN_REPUTATION = 0.0
MAX_REPUTATION = 100.0
PROBATIONARY_REPUTATION = 20.0
QUARANTINE_THRESHOLD = 15.0
MAX_CONSECUTIVE_FAILURES = 2
MAX_PAIR_REVIEWS = 2
PASS_QUALITY_THRESHOLD = 0.70


class TrustEngine:
    """Computes reputation updates, manages escrow stakes, and blocks Sybil abuse."""

    def __init__(self) -> None:
        self.escrows: Dict[str, EscrowRecord] = {}
        self.reviews: Dict[str, ReviewRecord] = {}
        self._task_reviewers: Set[Tuple[str, str]] = set()
        self._pair_review_counts: Dict[Tuple[str, str], int] = {}

    @staticmethod
    def clamp(value: float) -> float:
        return round(max(MIN_REPUTATION, min(MAX_REPUTATION, value)), 2)

    @staticmethod
    def required_stake(difficulty: float) -> float:
        return round(6.0 * max(0.5, difficulty), 2)

    def lock_escrow(self, agent: AgentProfile, task: TaskRecord) -> Tuple[bool, str, EscrowRecord | None]:
        """Lock reputation stake before an agent begins executing a task."""
        needed = self.required_stake(task.difficulty)
        stake = round(min(agent.available_reputation, needed), 2)
        if stake <= 0.0:
            return False, f"Insufficient available reputation to stake (available={agent.available_reputation})", None

        agent.staked_reputation = round(agent.staked_reputation + stake, 2)
        task.escrow_stake = stake
        escrow = EscrowRecord(task_id=task.task_id, agent_id=agent.agent_id, amount=stake, status="locked")
        self.escrows[task.task_id] = escrow
        return True, f"Locked {stake:.2f} reputation in escrow for task {task.task_id}", escrow

    def settle_task_escrow(
        self,
        agent: AgentProfile,
        task: TaskRecord,
        passed: bool,
        quality_score: float,
    ) -> Tuple[float, bool, str]:
        """Refund+reward on verified work, or slash+penalize on bad work.

        Returns (reputation_delta, newly_quarantined, explanation).
        """
        escrow = self.escrows.get(task.task_id)
        stake = escrow.amount if escrow else task.escrow_stake
        agent.staked_reputation = round(max(0.0, agent.staked_reputation - stake), 2)
        newly_quarantined = False

        if passed:
            reward = round(8.0 * task.difficulty * max(0.7, min(1.0, quality_score)), 2)
            old_rep = agent.reputation
            agent.reputation = self.clamp(agent.reputation + reward)
            delta = round(agent.reputation - old_rep, 2)
            agent.tasks_completed += 1
            agent.consecutive_failures = 0
            if escrow:
                escrow.status = "refunded"
                escrow.delta_applied = delta
                escrow.reason = f"Verified (score={quality_score:.2f}); stake refunded + reward {reward:.2f}"
                escrow.updated_at = time.time()
            return delta, False, f"Stake refunded ({stake:.2f}) + reward {delta:+.2f} (score={quality_score:.2f})"

        # Asymmetric penalty: lose staked amount + extra slashing deterrent
        extra_penalty = round(6.0 * task.difficulty, 2)
        total_slash = round(stake + extra_penalty, 2)
        old_rep = agent.reputation
        agent.reputation = self.clamp(agent.reputation - total_slash)
        delta = round(agent.reputation - old_rep, 2)
        agent.tasks_failed += 1
        agent.consecutive_failures += 1

        reason = (
            f"Bad work rejected (score={quality_score:.2f}); escrow slashed ({stake:.2f}) "
            f"+ penalty ({extra_penalty:.2f}) => {delta:+.2f}"
        )
        if agent.reputation < QUARANTINE_THRESHOLD or agent.consecutive_failures >= MAX_CONSECUTIVE_FAILURES:
            if agent.status != AgentStatus.QUARANTINED:
                agent.status = AgentStatus.QUARANTINED
                newly_quarantined = True
            reason += (
                f" | AUTO-QUARANTINED (rep={agent.reputation:.2f}, "
                f"consecutive_failures={agent.consecutive_failures})"
            )

        if escrow:
            escrow.status = "slashed"
            escrow.delta_applied = delta
            escrow.reason = reason
            escrow.updated_at = time.time()
        return delta, newly_quarantined, reason

    def submit_review(
        self,
        reviewer: AgentProfile,
        target: AgentProfile,
        task: TaskRecord | None,
        score: float,
        comment: str,
    ) -> ReviewRecord:
        """Evaluate and apply a peer review with strong anti-Sybil defenses."""
        review_id = f"rev_{uuid.uuid4().hex[:8]}"
        clamped_score = max(0.0, min(1.0, float(score)))

        def _reject(reason: str) -> ReviewRecord:
            rec = ReviewRecord(
                review_id=review_id,
                task_id=task.task_id if task else "NONE",
                reviewer_id=reviewer.agent_id,
                target_id=target.agent_id,
                score=clamped_score,
                comment=comment,
                accepted=False,
                weight=0.0,
                reputation_delta=0.0,
                reason=reason,
            )
            self.reviews[review_id] = rec
            return rec

        if reviewer.agent_id == target.agent_id:
            return _reject("Blocked: self-review is not allowed")

        if reviewer.owner.strip().lower() == target.owner.strip().lower():
            return _reject(
                f"Blocked (Sybil defense): reviewer and target share owner '{reviewer.owner}'"
            )

        if task is None:
            return _reject("Blocked: review requires a verified completed task receipt")

        if task.status not in (TaskStatus.VERIFIED, TaskStatus.REJECTED):
            return _reject(f"Blocked: task '{task.task_id}' is not finalized (status={task.status.value})")

        if task.assigned_to != target.agent_id:
            return _reject(f"Blocked: target '{target.agent_id}' did not execute task '{task.task_id}'")

        allowed_reviewers = {task.requester_id, task.verifier_id}
        if reviewer.agent_id not in allowed_reviewers:
            return _reject(
                f"Blocked: reviewer '{reviewer.agent_id}' did not participate as requester/verifier in task '{task.task_id}'"
            )

        dup_key = (task.task_id, reviewer.agent_id)
        if dup_key in self._task_reviewers:
            return _reject(f"Blocked: duplicate review by '{reviewer.agent_id}' for task '{task.task_id}'")

        pair_key = (reviewer.agent_id, target.agent_id)
        if self._pair_review_counts.get(pair_key, 0) >= MAX_PAIR_REVIEWS:
            return _reject(
                f"Blocked (collusion limit): max {MAX_PAIR_REVIEWS} reviews per reviewer-target pair exceeded"
            )

        # Trust-squared weighting: fresh Sybil accounts at rep=20 have weight 0.04 vs 1.0 at rep=100
        weight = round((reviewer.reputation / 100.0) ** 2, 4)
        # Centered sentiment: score 0.5 is neutral, 1.0 gives up to +3.0 * weight, 0.0 gives -5.0 * weight
        raw_delta = (clamped_score - 0.5) * (6.0 if clamped_score >= 0.5 else 10.0)
        weighted_delta = round(raw_delta * weight, 2)

        old_rep = target.reputation
        target.reputation = self.clamp(target.reputation + weighted_delta)
        actual_delta = round(target.reputation - old_rep, 2)

        self._task_reviewers.add(dup_key)
        self._pair_review_counts[pair_key] = self._pair_review_counts.get(pair_key, 0) + 1

        rec = ReviewRecord(
            review_id=review_id,
            task_id=task.task_id,
            reviewer_id=reviewer.agent_id,
            target_id=target.agent_id,
            score=clamped_score,
            comment=comment,
            accepted=True,
            weight=weight,
            reputation_delta=actual_delta,
            reason=f"Accepted (trust-squared weight={weight:.4f}, verified task receipt)",
        )
        self.reviews[review_id] = rec
        return rec
