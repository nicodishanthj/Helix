"""UI State extension for LLM configuration."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Dict, List, Optional

from helix.controlpane.enhanced_ui_state import EnhancedControlPaneUIState

try:  # pragma: no cover - enhanced configuration path
    from helix.config.enhanced_llm_config import (
        LLMConfig,
        LLMProvider,
        SecureConfigStore,
    )
    ENHANCED_CONFIG = True
except ImportError:  # pragma: no cover - fallback to basic configuration
    from helix.config.llm_config import (
        LLMConfig,
        LLMConfigManager,
        LLMProvider,
        get_llm_config_manager,
    )
    SecureConfigStore = None  # type: ignore
    ENHANCED_CONFIG = False

try:  # pragma: no cover - optional enhanced client
    from helix.llm.enhanced_client import create_llm_client as _create_llm_client
except ImportError:  # pragma: no cover - fallback
    from helix.llm.client import create_llm_client as _create_llm_client


logger = logging.getLogger(__name__)


if ENHANCED_CONFIG:

    class _PersistentLLMConfigManager:
        """Manager that persists LLM configs via SecureConfigStore."""

        def __init__(self, store: Optional[SecureConfigStore] = None) -> None:
            self.store = store or SecureConfigStore()
            self._configs: Dict[str, LLMConfig] = {}
            self._active_config: Optional[str] = None
            self._load_existing()

        def _load_existing(self) -> None:
            for name in self.store.list_configs():
                config = self.store.load_config(name)
                if config is None:
                    continue
                self._configs[name] = config
                if self._active_config is None:
                    self._active_config = name

        def add_config(self, name: str, config: LLMConfig) -> None:
            is_valid, error = config.validate()
            if not is_valid:
                raise ValueError(f"Invalid LLM config: {error}")
            self._configs[name] = config
            if self._active_config is None:
                self._active_config = name
            self.store.save_config(name, config)

        def update_api_key(self, config_name: str, api_key: str) -> None:
            if config_name not in self._configs:
                raise ValueError(f"Configuration '{config_name}' not found")
            config = self._configs[config_name]
            config.api_key = api_key
            self.store.save_config(config_name, config)

        def set_active(self, name: str) -> None:
            if name not in self._configs:
                raise ValueError(f"Configuration '{name}' not found")
            self._active_config = name

        def get_config(self, name: Optional[str] = None) -> LLMConfig:
            config_name = name or self._active_config
            if not config_name or config_name not in self._configs:
                raise ValueError("Active LLM configuration not set")
            return self._configs[config_name]

        def list_configs(self) -> Dict[str, Dict]:
            return {name: config.to_dict() for name, config in self._configs.items()}

        def remove_config(self, name: str) -> bool:
            removed = self._configs.pop(name, None)
            if removed is None:
                return False
            self.store.delete_config(name)
            if self._active_config == name:
                self._active_config = next(iter(self._configs), None)
            return True


    def _get_config_manager(store: Optional[SecureConfigStore] = None):
        return _PersistentLLMConfigManager(store)


else:

    def _get_config_manager(_: Optional[None] = None):  # type: ignore[override]
        return get_llm_config_manager()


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

    def __init__(self, *args, config_store=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.llm_config_manager = _get_config_manager(config_store)
        self._config_store = config_store
        self._llm_test_results: Dict[str, LLMTestResult] = {}
        logger.debug("LLMEnabledUIState initialised", extra={"enhanced": ENHANCED_CONFIG})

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

        logger.info(
            "Configuring LLM provider",
            extra={"provider": provider, "config_name": config_name},
        )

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
            logger.error(
                "LLM configuration invalid",
                extra={"provider": provider, "error": error},
            )
            self.append_log(
                'error',
                f"Invalid LLM configuration: {error}",
                context=f"provider={provider}",
            )
            raise ValueError(f"Invalid configuration: {error}")

        # Add to manager
        self.llm_config_manager.add_config(config_name, config)

        # Log success
        logger.info(
            "LLM provider configured",
            extra={"provider": provider, "config_name": config_name},
        )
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
        logger.debug(
            "LLM API key updated",
            extra={"config_name": config_name},
        )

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

        logger.info(
            "Active LLM configuration changed",
            extra={"config_name": config_name, "provider": config.provider.value},
        )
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

        removed = False
        manager = self.llm_config_manager
        if hasattr(manager, "remove_config"):
            removed = manager.remove_config(config_name)  # type: ignore[attr-defined]
        else:
            configs = getattr(manager, "_configs", {})
            if config_name in configs:
                del configs[config_name]
                removed = True

        if removed:
            logger.info(
                "LLM configuration removed",
                extra={"config_name": config_name},
            )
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

        logger.info(
            "Testing LLM connection",
            extra={"provider": config.provider.value, "model": config.model},
        )
        self.append_log(
            'info',
            f"Testing LLM connection: {config.provider}",
            context=f"model={config.model}",
        )

        start_time = datetime.now(timezone.utc)

        try:
            client = _create_llm_client(config)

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

            if hasattr(client, 'close'):
                client.close()  # type: ignore[call-arg]

            logger.info(
                "LLM connection test succeeded",
                extra={"provider": config.provider.value, "response_time_s": response_time},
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

            logger.exception(
                "LLM connection test failed",
                extra={"provider": config.provider.value, "error": str(exc)},
            )
            self.append_log(
                'error',
                f"LLM connection test failed: {str(exc)}",
                context=f"provider={config.provider}",
            )

        # Store result
        test_id = f"{config_name or 'active'}_{datetime.now(timezone.utc).isoformat()}"
        self._llm_test_results[test_id] = result
        logger.debug(
            "LLM test result stored",
            extra={"test_id": test_id, "success": result.success},
        )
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
    # Dashboard aggregation helpers
    # ===================================================================

    def get_application_overview(self) -> List[Dict]:
        """Summarise upgrade posture for every tracked application."""

        grouped: Dict[str, List] = {}
        for entry in self.history_db._entries.values():
            grouped.setdefault(entry.application, []).append(entry)

        overview: List[Dict] = []

        for application, entries in grouped.items():
            entries.sort(key=lambda item: item.proposed_at, reverse=True)
            latest = entries[0]

            pending = sum(1 for e in entries if e.approval_status == 'pending')
            approved = sum(1 for e in entries if e.approval_status == 'approved')
            rejected = sum(1 for e in entries if e.approval_status == 'rejected')

            total_tests = sum(e.total_tests_run for e in entries)
            passed_tests = sum(e.tests_passed for e in entries)
            failed_tests = sum(e.tests_failed for e in entries)

            pass_rate = 0.0
            if total_tests:
                pass_rate = (passed_tests / total_tests) * 100.0

            risk_level = self._classify_risk(pass_rate)
            status = self._determine_application_status(latest)

            overview.append({
                'application': application,
                'latest_change_id': latest.change_id,
                'latest_component': latest.component,
                'status': status,
                'pending_changes': pending,
                'approved_changes': approved,
                'rejected_changes': rejected,
                'total_changes': len(entries),
                'total_tests': total_tests,
                'tests_passed': passed_tests,
                'tests_failed': failed_tests,
                'pass_rate': round(pass_rate, 1),
                'risk_level': risk_level,
                'last_updated': latest.proposed_at.isoformat(),
                'is_safe_to_deploy': latest.is_safe_to_deploy,
            })

        return sorted(overview, key=lambda item: item['application'])

    def get_testing_overview(self, *, limit: int = 10) -> Dict:
        """Return aggregated test metrics and recent executions."""

        all_entries = list(self.history_db._entries.values())
        total_tests = sum(e.total_tests_run for e in all_entries)
        passed_tests = sum(e.tests_passed for e in all_entries)
        failed_tests = sum(e.tests_failed for e in all_entries)

        success_rate = 0.0
        if total_tests:
            success_rate = (passed_tests / total_tests) * 100.0

        tests = []
        for entry in all_entries:
            for snapshot in entry.test_results:
                tests.append({
                    'change_id': entry.change_id,
                    'application': entry.application,
                    'component': entry.component,
                    'test_id': snapshot.test_id,
                    'timestamp': snapshot.timestamp.isoformat(),
                    'passed': snapshot.passed,
                    'exit_code': snapshot.exit_code,
                })

        tests.sort(key=lambda item: item['timestamp'], reverse=True)

        active = [
            entry.change_id
            for entry in all_entries
            if entry.approval_status == 'pending'
        ]

        return {
            'metrics': {
                'total_tests': total_tests,
                'tests_passed': passed_tests,
                'tests_failed': failed_tests,
                'success_rate': round(success_rate, 1),
            },
            'recent_tests': tests[:limit],
            'active_changes': active,
        }

    def get_change_timeline(self, *, limit: int = 20) -> List[Dict]:
        """Generate a chronological timeline for dashboard history."""

        events: List[Dict] = []

        for entry in self.history_db._entries.values():
            events.append({
                'kind': 'proposed',
                'change_id': entry.change_id,
                'application': entry.application,
                'timestamp': entry.proposed_at.isoformat(),
                'description': entry.reason,
                'status': entry.approval_status,
            })

            for snapshot in entry.test_results:
                events.append({
                    'kind': 'test',
                    'change_id': entry.change_id,
                    'application': entry.application,
                    'timestamp': snapshot.timestamp.isoformat(),
                    'description': f"Test {snapshot.test_id} {'passed' if snapshot.passed else 'failed'}",
                    'status': 'passed' if snapshot.passed else 'failed',
                })

            if entry.approved_at:
                events.append({
                    'kind': 'approved',
                    'change_id': entry.change_id,
                    'application': entry.application,
                    'timestamp': entry.approved_at.isoformat(),
                    'description': f"Approved by {entry.approved_by or 'system'}",
                    'status': 'approved',
                })

            if entry.deployed_at:
                events.append({
                    'kind': 'deployed',
                    'change_id': entry.change_id,
                    'application': entry.application,
                    'timestamp': entry.deployed_at.isoformat(),
                    'description': 'Change deployed to production',
                    'status': 'deployed',
                })

            if entry.rolled_back_at:
                events.append({
                    'kind': 'rolled_back',
                    'change_id': entry.change_id,
                    'application': entry.application,
                    'timestamp': entry.rolled_back_at.isoformat(),
                    'description': entry.rollback_reason or 'Rolled back',
                    'status': 'rolled_back',
                })

            if entry.approval_status == 'rejected':
                events.append({
                    'kind': 'rejected',
                    'change_id': entry.change_id,
                    'application': entry.application,
                    'timestamp': entry.proposed_at.isoformat(),
                    'description': entry.reason,
                    'status': 'rejected',
                })

        events.sort(key=lambda item: item['timestamp'], reverse=True)
        return events[:limit]

    def get_analytics_overview(self) -> Dict:
        """Provide aggregate analytics for dashboard visualisations."""

        stats = self.get_statistics()
        all_entries = list(self.history_db._entries.values())

        total_changes = stats.get('total_changes', 0)
        approved = stats.get('approved', 0)
        deployed = stats.get('deployed', 0)

        approval_rate = (approved / total_changes * 100.0) if total_changes else 0.0
        deployment_rate = (deployed / approved * 100.0) if approved else 0.0
        avg_tests_per_change = (
            stats.get('total_tests_run', 0) / total_changes
            if total_changes
            else 0.0
        )

        approval_durations = [
            (entry.approved_at - entry.proposed_at).total_seconds()
            for entry in all_entries
            if entry.approved_at and entry.proposed_at
        ]

        avg_time_to_approval = 0.0
        if approval_durations:
            avg_time_to_approval = (
                sum(approval_durations) / len(approval_durations) / 3600.0
            )

        applications_tracked = len({entry.application for entry in all_entries})

        risk_distribution = {
            'low': 0,
            'medium': 0,
            'high': 0,
        }

        for summary in self.get_application_overview():
            risk_distribution[summary['risk_level']] += 1

        return {
            'totals': stats,
            'applications_tracked': applications_tracked,
            'approval_rate': round(approval_rate, 1),
            'deployment_rate': round(deployment_rate, 1),
            'avg_tests_per_change': round(avg_tests_per_change, 2),
            'avg_time_to_approval_hours': round(avg_time_to_approval, 2),
            'risk_distribution': risk_distribution,
        }

    def get_llm_test_history(self) -> List[Dict]:
        """Return recorded LLM connectivity tests for the UI."""

        history: List[Dict] = []

        for identifier, result in self._llm_test_results.items():
            history.append({
                'identifier': identifier,
                'timestamp': result.timestamp.isoformat(),
                'success': result.success,
                'response_time': result.response_time,
                'error_message': result.error_message,
            })

        history.sort(key=lambda item: item['timestamp'], reverse=True)
        return history

    def _classify_risk(self, pass_rate: float) -> str:
        """Translate pass-rate percentage into a semantic risk band."""

        if pass_rate >= 90.0:
            return 'low'
        if pass_rate >= 60.0:
            return 'medium'
        return 'high'

    def _determine_application_status(self, entry) -> str:
        """Determine the high-level status for an application."""

        if entry.deployed:
            return 'deployed'
        if entry.is_safe_to_deploy:
            return 'ready'
        if entry.approval_status == 'approved':
            return 'approved'
        if entry.approval_status == 'rejected':
            return 'rejected'
        if entry.total_tests_run > 0:
            return 'testing'
        return 'pending'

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