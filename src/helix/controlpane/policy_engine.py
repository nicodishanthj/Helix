"""Policy definition and evaluation for Helix."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Dict, Iterable, List, Optional


logger = logging.getLogger(__name__)


@dataclass
class UpgradePolicy:
    """Represents the upgrade policy for Python and dependencies."""

    target_versions: List[str]
    auto_upgrade_window_days: int
    require_manual_approval_for_major: bool = True
    require_manual_approval_for_minor: bool = False
    require_manual_approval_for_patch: bool = False


@dataclass
class RiskManagementPolicy:
    """Constraints that influence scheduling decisions."""

    max_simultaneous_upgrades: int
    rollback_error_threshold: float
    manual_approval_risk_level: str


@dataclass
class PolicyDecision:
    """Outcome of evaluating a codebase against current policies."""

    approved: bool
    reasons: List[str] = field(default_factory=list)
    requires_manual_review: bool = False


class PolicyEngine:
    """Evaluates upgrade opportunities against policy definitions."""

    def __init__(
        self,
        upgrade_policy: UpgradePolicy,
        risk_policy: RiskManagementPolicy,
    ) -> None:
        self.upgrade_policy = upgrade_policy
        self.risk_policy = risk_policy

    def evaluate_candidate(
        self,
        candidate_version: str,
        release_date: datetime,
        risk_score: float,
        pending_upgrades: int,
    ) -> PolicyDecision:
        """Return a decision for the requested candidate upgrade."""

        reasons: List[str] = []

        if pending_upgrades >= self.risk_policy.max_simultaneous_upgrades:
            reasons.append("too many concurrent upgrades")

        if risk_score >= self.risk_policy.rollback_error_threshold:
            reasons.append("risk score exceeds threshold")

        if candidate_version not in self.upgrade_policy.target_versions:
            reasons.append("candidate version not allowed by policy")

        decision = PolicyDecision(approved=not reasons, reasons=reasons)
        decision.requires_manual_review = self._requires_manual_review(
            candidate_version, risk_score
        )

        if not decision.approved and decision.requires_manual_review:
            decision.reasons.append("manual review required for high risk candidate")

        if not decision.approved and not decision.reasons:
            decision.reasons.append("candidate rejected by policy")

        if decision.approved:
            within_window = self._within_upgrade_window(release_date)
            if not within_window:
                decision.approved = False
                decision.reasons.append("outside auto-upgrade window")

        logger.info(
            "Policy evaluation completed",
            extra={
                "candidate_version": candidate_version,
                "approved": decision.approved,
                "requires_manual_review": decision.requires_manual_review,
                "reasons": decision.reasons,
            },
        )

        return decision

    def _within_upgrade_window(self, release_date: datetime) -> bool:
        if release_date.tzinfo is None:
            release_date = release_date.replace(tzinfo=timezone.utc)

        delta = datetime.now(timezone.utc) - release_date
        return delta.days <= self.upgrade_policy.auto_upgrade_window_days

    def _requires_manual_review(self, candidate_version: str, risk_score: float) -> bool:
        if risk_score >= self.risk_policy.rollback_error_threshold:
            return True

        version_parts = candidate_version.split(".")
        major, minor = version_parts[0], version_parts[1] if len(version_parts) > 1 else "0"

        if major != "3":
            return True

        if minor and int(minor) >= 10 and self.upgrade_policy.require_manual_approval_for_minor:
            return True

        return False


class PolicyRepository:
    """A simple in-memory store for policy objects."""

    def __init__(self) -> None:
        self._policies: Dict[str, UpgradePolicy] = {}

    def register(self, application: str, policy: UpgradePolicy) -> None:
        self._policies[application] = policy

    def get(self, application: str) -> Optional[UpgradePolicy]:
        return self._policies.get(application)

    def list_applications(self) -> Iterable[str]:
        return self._policies.keys()