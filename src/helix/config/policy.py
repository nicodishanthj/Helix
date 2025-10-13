"""Configuration helpers for policies."""

from __future__ import annotations

import logging
from datetime import timedelta

from helix.controlpane.policy_engine import RiskManagementPolicy, UpgradePolicy

logger = logging.getLogger(__name__)

DEFAULT_UPGRADE_POLICY = UpgradePolicy(
    target_versions=["3.11", "3.12"],
    auto_upgrade_window_days=30,
    require_manual_approval_for_major=True,
    require_manual_approval_for_minor=False,
    require_manual_approval_for_patch=False,
)

DEFAULT_RISK_POLICY = RiskManagementPolicy(
    max_simultaneous_upgrades=5,
    rollback_error_threshold=0.05,
    manual_approval_risk_level="high",
)

logger.debug(
    "Default policies initialised",
    extra={
        "upgrade_targets": DEFAULT_UPGRADE_POLICY.target_versions,
        "risk_threshold": DEFAULT_RISK_POLICY.rollback_error_threshold,
    },
)


def auto_upgrade_window() -> timedelta:
    """Return the window as a timedelta for convenience."""

    window = timedelta(days=DEFAULT_UPGRADE_POLICY.auto_upgrade_window_days)
    logger.debug("Auto upgrade window requested", extra={"days": window.days})
    return window