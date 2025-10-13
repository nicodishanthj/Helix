"""LLM client implementations for Helix."""

from __future__ import annotations

from typing import Any

try:  # pragma: no cover - optional basic clients
    from helix.llm.client import (
        LLMClient,
        AnthropicClient,
        OpenAIClient,
        OllamaClient,
        CustomClient,
        create_llm_client,
    )
    BASIC_CLIENT_AVAILABLE = True
except ModuleNotFoundError:  # pragma: no cover - fallback when requests is unavailable
    BASIC_CLIENT_AVAILABLE = False

    class LLMClient:  # type: ignore[too-few-public-methods]
        """Placeholder base client when requests dependency is missing."""

        def __init__(self, *_args: Any, **_kwargs: Any) -> None:  # pragma: no cover - placeholder
            raise RuntimeError("requests dependency is required for basic LLM clients")

    AnthropicClient = OpenAIClient = OllamaClient = CustomClient = LLMClient  # type: ignore

    def create_llm_client(*_args: Any, **_kwargs: Any) -> LLMClient:  # pragma: no cover - placeholder
        raise RuntimeError("requests dependency is required for basic LLM clients")

try:  # pragma: no cover - optional dependency for enhanced client
    from helix.llm.enhanced_client import (
        ConnectionTestResult,
        create_llm_client as create_enhanced_llm_client,
    )
    ENHANCED_CLIENT_AVAILABLE = True
except ImportError:  # pragma: no cover - gracefully handle missing enhanced client
    ENHANCED_CLIENT_AVAILABLE = False

__all__ = [
    "LLMClient",
    "AnthropicClient",
    "OpenAIClient",
    "OllamaClient",
    "CustomClient",
    "create_llm_client",
]

if ENHANCED_CLIENT_AVAILABLE:
    __all__.extend(
        [
            "ConnectionTestResult",
            "create_enhanced_llm_client",
        ]
    )
