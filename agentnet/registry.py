"""Agent Registry and autonomous capability/permission/trust-based Discovery."""

from __future__ import annotations

from typing import Dict, List, Set

from .models import AgentProfile, AgentStatus


class AgentRegistry:
    """Stores public agent profiles and discovers the best partner autonomously."""

    def __init__(self) -> None:
        self._agents: Dict[str, AgentProfile] = {}

    def register(self, profile: AgentProfile) -> None:
        if profile.agent_id in self._agents:
            raise ValueError(f"Agent '{profile.agent_id}' already registered")
        self._agents[profile.agent_id] = profile

    def get(self, agent_id: str) -> AgentProfile | None:
        return self._agents.get(agent_id)

    def all_profiles(self) -> List[AgentProfile]:
        return sorted(self._agents.values(), key=lambda p: (-p.reputation, p.agent_id))

    def discover(
        self,
        required_capability: str,
        required_permission: str | None = None,
        exclude_ids: Set[str] | None = None,
        exclude_owner: str | None = None,
        min_reputation: float = 0.0,
        limit: int = 5,
    ) -> List[Dict[str, object]]:
        """Automatically match and rank eligible agents without human selection.

        Ranking score blends:
          - 65% normalized reputation (0..1)
          - 20% historical success rate
          - 15% available (unstaked) reputation headroom
        """
        excluded = exclude_ids or set()
        candidates = []

        for profile in self._agents.values():
            if profile.status != AgentStatus.ACTIVE:
                continue
            if profile.agent_id in excluded:
                continue
            if exclude_owner and profile.owner.strip().lower() == exclude_owner.strip().lower():
                continue
            if required_capability not in profile.capabilities:
                continue
            if required_permission and required_permission not in profile.permissions:
                continue
            if profile.reputation < min_reputation:
                continue

            total = profile.tasks_completed + profile.tasks_failed
            success_rate = (profile.tasks_completed / total) if total > 0 else 0.75
            rep_norm = profile.reputation / 100.0
            avail_norm = profile.available_reputation / 100.0
            match_score = round((0.65 * rep_norm + 0.20 * success_rate + 0.15 * avail_norm) * 100.0, 2)

            candidates.append(
                {
                    "agent_id": profile.agent_id,
                    "name": profile.name,
                    "owner": profile.owner,
                    "reputation": round(profile.reputation, 2),
                    "available_reputation": profile.available_reputation,
                    "success_rate": round(success_rate, 3),
                    "match_score": match_score,
                    "capabilities": list(profile.capabilities),
                    "permissions": list(profile.permissions),
                    "why_selected": (
                        f"ACTIVE, has capability '{required_capability}'"
                        + (f" & permission '{required_permission}'" if required_permission else "")
                        + f", rep={profile.reputation:.1f}, success_rate={success_rate*100:.0f}%"
                    ),
                }
            )

        candidates.sort(key=lambda c: (-float(c["match_score"]), -float(c["reputation"]), str(c["agent_id"])))
        return candidates[:limit]
