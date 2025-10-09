"""UI State extension for LLM configuration."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Dict, List, Optional

from helix.config.llm_config import (
    LLMConfig,
    LLMConfigManager,
    LLMProvider,
    get_llm_config_manager,
)
from helix.controlpane.enhanced_ui_state import EnhancedControlPaneUIState


@dataclass
class LLMTestResult:
    """Result of testing an LLM configuration."""

    success: bool
    response_time: float
    error_message: Optional[str] = None
    model_info: Optional[Dict] = None
    timestamp: datetime = None

    def __post_init__(self):
        if self.timestamp is None:
            self.timestamp = datetime.now(timezone.utc)


class LLMEnabledUIState(EnhancedControlPaneUIState):
    """UI State with LLM configuration management.

    Extends EnhancedControlPaneUIState to add LLM configuration
    capabilities through the UI.
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.llm_config_manager = get_llm_config_manager()
        self._llm_test_results: Dict[str, LLMTestResult] = {}

    # ===================================================================
    # LLM Configuration Management
    # ===================================================================

    def configure_llm_provider(
            self,
            provider: str,
            api_key: str,
            model: Optional[str] = None,
            endpoint: Optional[str] = None,
            config_name: str = "user_config",
            **kwargs
    ) -> LLMConfig:
        """Configure LLM provider through UI.

        Args:
            provider: LLM provider name (anthropic, openai, etc.)
            api_key: API key for the provider
            model: Model name (optional, uses default if not provided)
            endpoint: Custom endpoint URL (optional)
            config_name: Name for this configuration
            **kwargs: Additional configuration parameters

        Returns:
            LLMConfig object

        Example:
            >>> ui_state.configure_llm_provider(
            ...     provider="anthropic",
            ...     api_key="sk-ant-api03-...",
            ...     model="claude-sonnet-4-5-20250929",
            ...     config_name="my_claude"
            ... )
        """

        # Create configuration
        config = LLMConfig(
            provider=LLMProvider(provider),
            api_key=api_key,
            model=model or "",
            endpoint=endpoint,
            **kwargs
        )

        # Validate
        is_valid, error = config.validate()
        if not is_valid:
            self.append_log(
                'error',
                f"Invalid LLM configuration: {error}",
                context=f"provider={provider}",
            )
            raise ValueError(f"Invalid configuration: {error}")

        # Add to manager
        self.llm_config_manager.add_config(config_name, config)

        # Log success
        self.append_log(
            'info',
            f"LLM provider configured: {provider}",
            context=f"config_name={config_name}, model={config.model}",
        )

        return config

    def update_llm_api_key(
            self,
            config_name: str,
            api_key: str
    ) -> None:
        """Update API key for an existing configuration.

        Args:
            config_name: Name of the configuration to update
            api_key: New API key
        """

        self.llm_config_manager.update_api_key(config_name, api_key)

        self.append_log(
            'info',
            f"API key updated for configuration: {config_name}",
        )

    def set_active_llm_config(self, config_name: str) -> None:
        """Set the active LLM configuration.

        Args:
            config_name: Name of the configuration to activate
        """

        self.llm_config_manager.set_active(config_name)

        config = self.llm_config_manager.get_config(config_name)

        self.append_log(
            'info',
            f"Active LLM configuration changed: {config_name}",
            context=f"provider={config.provider}, model={config.model}",
        )

    def get_active_llm_config(self) -> LLMConfig:
        """Get the currently active LLM configuration.

        Returns:
            Active LLMConfig object
        """
        return self.llm_config_manager.get_config()

    def list_llm_configs(self) -> Dict[str, Dict]:
        """List all available LLM configurations.

        Returns:
            Dictionary of configuration names to their details
        """
        return self.llm_config_manager.list_configs()

    def remove_llm_config(self, config_name: str) -> None:
        """Remove an LLM configuration.

        Args:
            config_name: Name of the configuration to remove
        """

        configs = self.llm_config_manager._configs
        if config_name in configs:
            del configs[config_name]

            self.append_log(
                'info',
                f"LLM configuration removed: {config_name}",
            )

    # ===================================================================
    # LLM Testing and Validation
    # ===================================================================

    def test_llm_connection(
            self,
            config_name: Optional[str] = None
    ) -> LLMTestResult:
        """Test LLM connection and configuration.

        Args:
            config_name: Configuration to test (uses active if None)

        Returns:
            LLMTestResult with test outcome
        """

        config = self.llm_config_manager.get_config(config_name)

        self.append_log(
            'info',
            f"Testing LLM connection: {config.provider}",
            context=f"model={config.model}",
        )

        start_time = datetime.now(timezone.utc)

        try:
            # Import the appropriate client
            from helix.llm.client import create_llm_client

            client = create_llm_client(config)

            # Test with a simple prompt
            response = client.generate(
                "Return only the word 'OK' if you can read this message."
            )

            end_time = datetime.now(timezone.utc)
            response_time = (end_time - start_time).total_seconds()

            result = LLMTestResult(
                success=True,
                response_time=response_time,
                model_info={
                    'provider': config.provider.value,
                    'model': config.model,
                    'response_length': len(response),
                }
            )

            self.append_log(
                'info',
                f"LLM connection test succeeded",
                context=f"response_time={response_time:.2f}s",
            )

        except Exception as exc:
            end_time = datetime.now(timezone.utc)
            response_time = (end_time - start_time).total_seconds()

            result = LLMTestResult(
                success=False,
                response_time=response_time,
                error_message=str(exc),
            )

            self.append_log(
                'error',
                f"LLM connection test failed: {str(exc)}",
                context=f"provider={config.provider}",
            )

        # Store result
        test_id = f"{config_name or 'active'}_{datetime.now(timezone.utc).isoformat()}"
        self._llm_test_results[test_id] = result

        return result

    def get_llm_test_results(self) -> List[LLMTestResult]:
        """Get all LLM test results.

        Returns:
            List of test results
        """
        return list(self._llm_test_results.values())

    # ===================================================================
    # LLM Usage Statistics
    # ===================================================================

    def get_llm_usage_stats(self) -> Dict:
        """Get LLM usage statistics.

        Returns:
            Dictionary with usage statistics
        """

        # Count changes by approval status
        all_changes = list(self.history_db._entries.values())

        stats = {
            'total_analyses': len(all_changes),
            'llm_provider': self.get_active_llm_config().provider.value,
            'llm_model': self.get_active_llm_config().model,
            'successful_tests': sum(
                1 for r in self._llm_test_results.values() if r.success
            ),
            'failed_tests': sum(
                1 for r in self._llm_test_results.values() if not r.success
            ),
            'average_response_time': self._calculate_avg_response_time(),
        }

        return stats

    def _calculate_avg_response_time(self) -> float:
        """Calculate average LLM response time."""
        results = list(self._llm_test_results.values())
        if not results:
            return 0.0
        return sum(r.response_time for r in results) / len(results)

    # ===================================================================
    # Preset Configurations
    # ===================================================================

    def load_preset_config(self, preset_name: str) -> LLMConfig:
        """Load a preset LLM configuration.

        Available presets:
        - 'anthropic_claude': Claude Sonnet (balanced)
        - 'openai_gpt4': GPT-4 Turbo (high quality)
        - 'openai_gpt35': GPT-3.5 Turbo (fast and cheap)
        - 'google_gemini': Google Gemini Pro
        - 'local_ollama': Local Ollama (no API key needed)

        Args:
            preset_name: Name of the preset to load

        Returns:
            LLMConfig object
        """

        presets = {
            'anthropic_claude': LLMConfig(
                provider=LLMProvider.ANTHROPIC,
                model="claude-sonnet-4-5-20250929",
                temperature=0.3,
                max_tokens=4096,
            ),
            'openai_gpt4': LLMConfig(
                provider=LLMProvider.OPENAI,
                model="gpt-4-turbo-preview",
                temperature=0.3,
                max_tokens=4096,
            ),
            'openai_gpt35': LLMConfig(
                provider=LLMProvider.OPENAI,
                model="gpt-3.5-turbo",
                temperature=0.3,
                max_tokens=2048,
            ),
            'google_gemini': LLMConfig(
                provider=LLMProvider.GOOGLE,
                model="gemini-pro",
                temperature=0.3,
                max_tokens=4096,
            ),
            'local_ollama': LLMConfig(
                provider=LLMProvider.OLLAMA,
                model="codellama",
                endpoint="http://localhost:11434/api/generate",
                temperature=0.3,
                max_tokens=4096,
            ),
        }

        if preset_name not in presets:
            raise ValueError(f"Unknown preset: {preset_name}")

        config = presets[preset_name]

        self.append_log(
            'info',
            f"Loaded preset configuration: {preset_name}",
            context=f"provider={config.provider}, model={config.model}",
        )

        return config


__all__ = ["LLMEnabledUIState", "LLMTestResult"]