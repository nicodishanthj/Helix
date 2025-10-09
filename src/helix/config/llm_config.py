"""LLM Configuration management for Helix."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, Optional
import os


class LLMProvider(str, Enum):
    """Supported LLM providers."""

    ANTHROPIC = "anthropic"
    OPENAI = "openai"
    AZURE_OPENAI = "azure_openai"
    GOOGLE = "google"
    OLLAMA = "ollama"  # Local LLM
    CUSTOM = "custom"


@dataclass
class LLMConfig:
    """Configuration for LLM integration."""

    provider: LLMProvider
    api_key: Optional[str] = None
    model: str = "claude-sonnet-4-5-20250929"
    endpoint: Optional[str] = None
    temperature: float = 0.3
    max_tokens: int = 4096
    timeout: int = 60

    # Advanced settings
    streaming: bool = False
    retries: int = 3
    cache_responses: bool = True

    # Provider-specific settings
    extra_params: Dict[str, str] = field(default_factory=dict)

    def __post_init__(self):
        """Validate configuration and set defaults."""

        # Try to load API key from environment if not provided
        if not self.api_key:
            self.api_key = self._load_api_key_from_env()

        # Set default endpoint based on provider
        if not self.endpoint:
            self.endpoint = self._get_default_endpoint()

        # Set default model based on provider
        if not self.model or self.model == "claude-sonnet-4-5-20250929":
            self.model = self._get_default_model()

    def _load_api_key_from_env(self) -> Optional[str]:
        """Load API key from environment variables."""
        env_map = {
            LLMProvider.ANTHROPIC: "ANTHROPIC_API_KEY",
            LLMProvider.OPENAI: "OPENAI_API_KEY",
            LLMProvider.AZURE_OPENAI: "AZURE_OPENAI_API_KEY",
            LLMProvider.GOOGLE: "GOOGLE_API_KEY",
        }

        env_var = env_map.get(self.provider)
        if env_var:
            return os.getenv(env_var)
        return None

    def _get_default_endpoint(self) -> str:
        """Get default API endpoint for provider."""
        endpoints = {
            LLMProvider.ANTHROPIC: "https://api.anthropic.com/v1/messages",
            LLMProvider.OPENAI: "https://api.openai.com/v1/chat/completions",
            LLMProvider.GOOGLE: "https://generativelanguage.googleapis.com/v1/models",
            LLMProvider.OLLAMA: "http://localhost:11434/api/generate",
        }
        return endpoints.get(self.provider, "")

    def _get_default_model(self) -> str:
        """Get default model for provider."""
        models = {
            LLMProvider.ANTHROPIC: "claude-sonnet-4-5-20250929",
            LLMProvider.OPENAI: "gpt-4-turbo-preview",
            LLMProvider.AZURE_OPENAI: "gpt-4",
            LLMProvider.GOOGLE: "gemini-pro",
            LLMProvider.OLLAMA: "codellama",
        }
        return models.get(self.provider, "")

    def is_configured(self) -> bool:
        """Check if LLM is properly configured."""
        if self.provider == LLMProvider.OLLAMA:
            # Local Ollama doesn't need API key
            return self.endpoint is not None
        return self.api_key is not None and self.endpoint is not None

    def validate(self) -> tuple[bool, Optional[str]]:
        """Validate configuration.

        Returns:
            Tuple of (is_valid, error_message)
        """
        if not self.is_configured():
            return False, f"Missing API key or endpoint for {self.provider}"

        if self.temperature < 0 or self.temperature > 1:
            return False, "Temperature must be between 0 and 1"

        if self.max_tokens < 1:
            return False, "max_tokens must be positive"

        if self.timeout < 1:
            return False, "timeout must be positive"

        return True, None

    def to_dict(self) -> Dict:
        """Convert to dictionary (excluding sensitive data)."""
        return {
            "provider": self.provider.value,
            "model": self.model,
            "endpoint": self.endpoint,
            "temperature": self.temperature,
            "max_tokens": self.max_tokens,
            "timeout": self.timeout,
            "streaming": self.streaming,
            "api_key_configured": self.api_key is not None,
        }

    @classmethod
    def from_dict(cls, data: Dict) -> LLMConfig:
        """Create from dictionary."""
        return cls(
            provider=LLMProvider(data.get("provider", "anthropic")),
            api_key=data.get("api_key"),
            model=data.get("model", "claude-sonnet-4-5-20250929"),
            endpoint=data.get("endpoint"),
            temperature=data.get("temperature", 0.3),
            max_tokens=data.get("max_tokens", 4096),
            timeout=data.get("timeout", 60),
            streaming=data.get("streaming", False),
            retries=data.get("retries", 3),
            cache_responses=data.get("cache_responses", True),
            extra_params=data.get("extra_params", {}),
        )


class LLMConfigManager:
    """Manages LLM configurations for different use cases."""

    def __init__(self):
        self._configs: Dict[str, LLMConfig] = {}
        self._active_config: Optional[str] = None
        self._load_default_configs()

    def _load_default_configs(self):
        """Load default configurations."""

        # Analysis configuration (high accuracy)
        self._configs["analysis"] = LLMConfig(
            provider=LLMProvider.ANTHROPIC,
            model="claude-sonnet-4-5-20250929",
            temperature=0.2,  # Low temperature for accuracy
            max_tokens=4096,
        )

        # Code generation configuration (balanced)
        self._configs["generation"] = LLMConfig(
            provider=LLMProvider.ANTHROPIC,
            model="claude-sonnet-4-5-20250929",
            temperature=0.3,
            max_tokens=8192,  # More tokens for code generation
        )

        # Fast analysis (cheaper, faster)
        self._configs["fast"] = LLMConfig(
            provider=LLMProvider.OPENAI,
            model="gpt-3.5-turbo",
            temperature=0.2,
            max_tokens=2048,
        )

        self._active_config = "analysis"

    def add_config(self, name: str, config: LLMConfig) -> None:
        """Add a new configuration."""
        is_valid, error = config.validate()
        if not is_valid:
            raise ValueError(f"Invalid LLM config: {error}")
        self._configs[name] = config

    def get_config(self, name: Optional[str] = None) -> LLMConfig:
        """Get configuration by name or active config."""
        config_name = name or self._active_config
        if config_name not in self._configs:
            raise ValueError(f"Configuration '{config_name}' not found")
        return self._configs[config_name]

    def set_active(self, name: str) -> None:
        """Set active configuration."""
        if name not in self._configs:
            raise ValueError(f"Configuration '{name}' not found")
        self._active_config = name

    def list_configs(self) -> Dict[str, Dict]:
        """List all configurations (without sensitive data)."""
        return {
            name: config.to_dict()
            for name, config in self._configs.items()
        }

    def update_api_key(self, config_name: str, api_key: str) -> None:
        """Update API key for a configuration."""
        if config_name not in self._configs:
            raise ValueError(f"Configuration '{config_name}' not found")
        self._configs[config_name].api_key = api_key


# Global configuration manager
_config_manager: Optional[LLMConfigManager] = None


def get_llm_config_manager() -> LLMConfigManager:
    """Get global LLM configuration manager."""
    global _config_manager
    if _config_manager is None:
        _config_manager = LLMConfigManager()
    return _config_manager


def configure_llm(
        provider: str = "anthropic",
        api_key: Optional[str] = None,
        model: Optional[str] = None,
        **kwargs
) -> LLMConfig:
    """Quick configuration helper.

    Example:
        >>> config = configure_llm(
        ...     provider="anthropic",
        ...     api_key="sk-ant-...",
        ...     model="claude-sonnet-4-5-20250929"
        ... )
    """
    return LLMConfig(
        provider=LLMProvider(provider),
        api_key=api_key,
        model=model or "",
        **kwargs
    )


__all__ = [
    "LLMConfig",
    "LLMProvider",
    "LLMConfigManager",
    "get_llm_config_manager",
    "configure_llm",
]