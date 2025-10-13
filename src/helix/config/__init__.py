"""Configuration management for Helix."""

from helix.config.policy import (
    DEFAULT_RISK_POLICY,
    DEFAULT_UPGRADE_POLICY,
    auto_upgrade_window,
)

try:  # pragma: no cover - optional enhanced configuration
    from helix.config.enhanced_llm_config import (
        LLMConfig,
        LLMProvider,
        SecureConfigStore,
    )
    ENHANCED_CONFIG_AVAILABLE = True
except ImportError:  # pragma: no cover - fallback to basic configuration
    from helix.config.llm_config import (
        LLMConfig,
        LLMProvider,
        LLMConfigManager,
        get_llm_config_manager,
        configure_llm,
    )
    ENHANCED_CONFIG_AVAILABLE = False


__all__ = [
    "DEFAULT_UPGRADE_POLICY",
    "DEFAULT_RISK_POLICY",
    "auto_upgrade_window",
    "LLMConfig",
    "LLMProvider",
]

if ENHANCED_CONFIG_AVAILABLE:
    __all__.extend(["SecureConfigStore"])
else:
    __all__.extend([
        "LLMConfigManager",
        "get_llm_config_manager",
        "configure_llm",
    ])