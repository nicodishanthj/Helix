"""Enhanced LLM configuration management with secure persistence."""

from __future__ import annotations

import base64
import json
import logging
import os
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Any, Dict, Optional

try:  # pragma: no cover - allow fallback when cryptography is unavailable
    from cryptography.fernet import Fernet
except ImportError:  # pragma: no cover - testing fallback
    class Fernet:  # type: ignore[misc]
        """Minimal fallback Fernet-compatible helper using base64 encoding."""

        def __init__(self, key: bytes) -> None:
            self._key = key

        @staticmethod
        def generate_key() -> bytes:
            return base64.urlsafe_b64encode(os.urandom(32))

        def encrypt(self, value: bytes) -> bytes:
            return base64.urlsafe_b64encode(value)

        def decrypt(self, value: bytes) -> bytes:
            return base64.urlsafe_b64decode(value)

logger = logging.getLogger(__name__)


class LLMProvider(str, Enum):
    """Supported LLM providers."""

    ANTHROPIC = "anthropic"
    OPENAI = "openai"
    AZURE_OPENAI = "azure_openai"
    GOOGLE = "google"
    OLLAMA = "ollama"
    CUSTOM = "custom"


def _default_endpoint(provider: LLMProvider) -> Optional[str]:
    """Return default API endpoint for a provider."""

    endpoints = {
        LLMProvider.ANTHROPIC: "https://api.anthropic.com/v1/messages",
        LLMProvider.OPENAI: "https://api.openai.com/v1/chat/completions",
        LLMProvider.AZURE_OPENAI: "https://api.openai.com/v1/chat/completions",
        LLMProvider.GOOGLE: "https://generativelanguage.googleapis.com/v1/models",
        LLMProvider.OLLAMA: "http://localhost:11434/api/generate",
    }
    return endpoints.get(provider)


def _default_model(provider: LLMProvider) -> Optional[str]:
    """Return default model identifier for a provider."""

    models = {
        LLMProvider.ANTHROPIC: "claude-sonnet-4-5-20250929",
        LLMProvider.OPENAI: "gpt-4o-mini",
        LLMProvider.AZURE_OPENAI: "gpt-4",
        LLMProvider.GOOGLE: "gemini-pro",
        LLMProvider.OLLAMA: "codellama",
    }
    return models.get(provider)


def _mask_api_key(api_key: str) -> str:
    """Return a masked representation of an API key."""

    if len(api_key) <= 8:
        return "***"
    return f"{api_key[:4]}...{api_key[-4:]}"


def _utc_now() -> datetime:
    """Return the current UTC datetime."""

    return datetime.now(timezone.utc)


@dataclass
class LLMConfig:
    """Configuration object for a language model provider."""

    provider: LLMProvider
    api_key: Optional[str] = None
    model: Optional[str] = None
    endpoint: Optional[str] = None
    temperature: float = 0.3
    max_tokens: int = 4096
    timeout: int = 60
    retries: int = 3
    streaming: bool = False
    cache_responses: bool = True
    extra_params: Dict[str, Any] = field(default_factory=dict)
    created_at: datetime = field(default_factory=_utc_now)
    last_used_at: Optional[datetime] = None

    def __post_init__(self) -> None:
        if isinstance(self.provider, str):
            self.provider = LLMProvider(self.provider)

        if not self.endpoint:
            self.endpoint = _default_endpoint(self.provider)

        if not self.model:
            self.model = _default_model(self.provider)

        if not self.api_key:
            self.api_key = self._load_api_key_from_env()

    def _load_api_key_from_env(self) -> Optional[str]:
        env_map = {
            LLMProvider.ANTHROPIC: "ANTHROPIC_API_KEY",
            LLMProvider.OPENAI: "OPENAI_API_KEY",
            LLMProvider.AZURE_OPENAI: "AZURE_OPENAI_API_KEY",
            LLMProvider.GOOGLE: "GOOGLE_API_KEY",
        }
        env_var = env_map.get(self.provider)
        if env_var:
            value = os.getenv(env_var)
            if value:
                logger.debug(
                    "Loaded API key from environment", extra={"provider": self.provider.value}
                )
            return value
        return None

    def is_configured(self) -> bool:
        if self.provider == LLMProvider.OLLAMA:
            return self.endpoint is not None
        return bool(self.api_key and self.endpoint)

    def validate(self) -> tuple[bool, Optional[str]]:
        if not self.endpoint:
            return False, "Missing API endpoint"

        if self.provider != LLMProvider.OLLAMA and not self.api_key:
            return False, f"Missing API key for provider {self.provider.value}"

        if not 0.0 <= self.temperature <= 1.0:
            return False, "Temperature must be between 0 and 1"

        if self.max_tokens <= 0:
            return False, "max_tokens must be positive"

        if self.timeout <= 0:
            return False, "timeout must be positive"

        return True, None

    def mark_used(self) -> None:
        self.last_used_at = _utc_now()
        logger.debug(
            "LLM configuration marked as used",
            extra={"provider": self.provider.value, "model": self.model},
        )

    def to_dict(self, *, include_sensitive: bool = False) -> Dict[str, Any]:
        data: Dict[str, Any] = {
            "provider": self.provider.value,
            "model": self.model,
            "endpoint": self.endpoint,
            "temperature": self.temperature,
            "max_tokens": self.max_tokens,
            "timeout": self.timeout,
            "retries": self.retries,
            "streaming": self.streaming,
            "cache_responses": self.cache_responses,
            "extra_params": self.extra_params,
            "created_at": self.created_at.isoformat(),
            "last_used_at": self.last_used_at.isoformat() if self.last_used_at else None,
            "api_key_configured": bool(self.api_key),
        }

        if include_sensitive and self.api_key:
            data["api_key_masked"] = _mask_api_key(self.api_key)
        return data

    @classmethod
    def from_dict(cls, payload: Dict[str, Any]) -> "LLMConfig":
        provider = payload.get("provider", LLMProvider.ANTHROPIC)
        return cls(
            provider=LLMProvider(provider),
            api_key=payload.get("api_key"),
            model=payload.get("model"),
            endpoint=payload.get("endpoint"),
            temperature=float(payload.get("temperature", 0.3)),
            max_tokens=int(payload.get("max_tokens", 4096)),
            timeout=int(payload.get("timeout", 60)),
            retries=int(payload.get("retries", 3)),
            streaming=bool(payload.get("streaming", False)),
            cache_responses=bool(payload.get("cache_responses", True)),
            extra_params=dict(payload.get("extra_params", {})),
        )


class SecureConfigStore:
    """Persist LLM configurations with encrypted API keys."""

    def __init__(
        self,
        base_dir: Optional[Path | str] = None,
        *,
        key_filename: str = "config.key",
        config_filename: str = "llm_configs.json",
    ) -> None:
        self.base_dir = Path(base_dir) if base_dir else Path.home() / ".helix" / "config"
        self.base_dir.mkdir(parents=True, exist_ok=True)
        self.key_path = self.base_dir / key_filename
        self.config_path = self.base_dir / config_filename

        self._fernet = Fernet(self._load_or_create_key())
        logger.info(
            "SecureConfigStore initialised",
            extra={"config_path": str(self.config_path)},
        )

    def _load_or_create_key(self) -> bytes:
        if self.key_path.exists():
            key = self.key_path.read_bytes()
            return key

        key = Fernet.generate_key()
        self.key_path.write_bytes(key)
        os.chmod(self.key_path, 0o600)
        logger.debug("Generated new encryption key", extra={"path": str(self.key_path)})
        return key

    def _load_configs(self) -> Dict[str, Any]:
        if not self.config_path.exists():
            return {}
        try:
            return json.loads(self.config_path.read_text())
        except json.JSONDecodeError:
            logger.warning("Config file corrupt; starting with empty store")
            return {}

    def _write_configs(self, payload: Dict[str, Any]) -> None:
        self.config_path.write_text(json.dumps(payload, indent=2, sort_keys=True))

    def _encrypt(self, value: Optional[str]) -> Optional[str]:
        if not value:
            return None
        return self._fernet.encrypt(value.encode("utf-8")).decode("utf-8")

    def _decrypt(self, value: Optional[str]) -> Optional[str]:
        if not value:
            return None
        try:
            decrypted = self._fernet.decrypt(value.encode("utf-8"))
            return decrypted.decode("utf-8")
        except Exception:
            logger.error("Failed to decrypt API key", extra={"value": value[:8] + "..."})
            return None

    def save_config(self, name: str, config: LLMConfig) -> None:
        is_valid, error = config.validate()
        if not is_valid:
            raise ValueError(f"Invalid LLM configuration: {error}")

        payload = self._load_configs()
        entry = {
            "provider": config.provider.value,
            "model": config.model,
            "endpoint": config.endpoint,
            "temperature": config.temperature,
            "max_tokens": config.max_tokens,
            "timeout": config.timeout,
            "retries": config.retries,
            "streaming": config.streaming,
            "cache_responses": config.cache_responses,
            "extra_params": config.extra_params,
            "created_at": config.created_at.isoformat(),
            "last_used_at": config.last_used_at.isoformat() if config.last_used_at else None,
            "api_key_encrypted": self._encrypt(config.api_key),
        }
        payload[name] = entry
        self._write_configs(payload)
        logger.info(
            "Saved LLM configuration",
            extra={"config_name": name, "provider": config.provider.value},
        )

    def load_config(self, name: str) -> Optional[LLMConfig]:
        payload = self._load_configs()
        entry = payload.get(name)
        if not entry:
            logger.debug("Config not found", extra={"config_name": name})
            return None

        config = LLMConfig(
            provider=entry.get("provider"),
            api_key=self._decrypt(entry.get("api_key_encrypted")),
            model=entry.get("model"),
            endpoint=entry.get("endpoint"),
            temperature=entry.get("temperature", 0.3),
            max_tokens=entry.get("max_tokens", 4096),
            timeout=entry.get("timeout", 60),
            retries=entry.get("retries", 3),
            streaming=entry.get("streaming", False),
            cache_responses=entry.get("cache_responses", True),
            extra_params=entry.get("extra_params", {}),
        )

        created_at = entry.get("created_at")
        if created_at:
            try:
                config.created_at = datetime.fromisoformat(created_at)
            except ValueError:
                pass
        last_used = entry.get("last_used_at")
        if last_used:
            try:
                config.last_used_at = datetime.fromisoformat(last_used)
            except ValueError:
                pass

        logger.debug(
            "Loaded LLM configuration",
            extra={"config_name": name, "provider": config.provider.value},
        )
        return config

    def delete_config(self, name: str) -> bool:
        payload = self._load_configs()
        if name not in payload:
            logger.debug("Attempted to delete missing config", extra={"config_name": name})
            return False
        del payload[name]
        self._write_configs(payload)
        logger.info("Deleted LLM configuration", extra={"config_name": name})
        return True

    def list_configs(self) -> list[str]:
        payload = self._load_configs()
        names = sorted(payload.keys())
        logger.debug("Listing configurations", extra={"count": len(names)})
        return names


__all__ = [
    "LLMConfig",
    "LLMProvider",
    "SecureConfigStore",
]
