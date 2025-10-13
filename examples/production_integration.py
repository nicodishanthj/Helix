"""Production-style integration example for Helix."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Optional

from helix import (
    EnhancedLLMConfig,
    SecureConfigStore,
    build_demo_orchestrator,
    setup_helix_logging,
)
from helix.controlpane.llm_ui_state import LLMEnabledUIState
from helix.data.change_history import ChangeHistoryDatabase
from helix.llm.enhanced_client import ConnectionTestResult, create_llm_client

logger = logging.getLogger(__name__)


class HelixManager:
    """Facade that wires enhanced LLM features with the control pane."""

    def __init__(
        self,
        *,
        config_name: str = "production",
        config_dir: Optional[Path] = None,
    ) -> None:
        setup_helix_logging()
        self.store = SecureConfigStore(config_dir)
        self.config_name = config_name
        self.history_db = ChangeHistoryDatabase()
        self.ui_state = LLMEnabledUIState(history_db=self.history_db, test_agent=None)

        orchestrator = build_demo_orchestrator()
        self.orchestrator = orchestrator

    # ------------------------------------------------------------------
    # Configuration lifecycle helpers
    # ------------------------------------------------------------------
    def configure_llm(
        self,
        *,
        provider: str,
        api_key: str,
        model: Optional[str] = None,
        endpoint: Optional[str] = None,
    ) -> EnhancedLLMConfig:
        config = EnhancedLLMConfig(
            provider=provider,
            api_key=api_key,
            model=model,
            endpoint=endpoint,
        )
        self.store.save_config(self.config_name, config)
        logger.info("LLM configuration saved", extra={"provider": provider, "name": self.config_name})
        return config

    def load_llm_config(self) -> Optional[EnhancedLLMConfig]:
        config = self.store.load_config(self.config_name)
        if config:
            logger.info("Loaded LLM configuration", extra={"provider": config.provider.value})
        return config

    def test_llm_connection(self) -> ConnectionTestResult:
        config = self.load_llm_config()
        if not config:
            raise RuntimeError("No LLM configuration available")

        client = create_llm_client(config)
        result = client.test_connection()
        client.close()
        return result

    # ------------------------------------------------------------------
    # Demo workflow
    # ------------------------------------------------------------------
    def run(self) -> None:
        logger.info("Starting Helix production integration demo")
        config = self.load_llm_config()
        if not config:
            raise RuntimeError("Configure the LLM before running the manager")

        connection = self.test_llm_connection()
        if not connection.success:
            raise RuntimeError(f"Unable to connect to LLM: {connection.error_message}")

        logger.info(
            "LLM connection established",
            extra={"response_time_ms": round(connection.response_time_ms, 2)},
        )

        # Bootstrap UI state with orchestrator suggestions
        ui_state = self.ui_state
        suggestion = ui_state.register_suggestion(
            "bootstrap",
            application="payments",
            modified_code="print('hello from production integration')",
        )
        ui_state.approve_suggestion(suggestion.identifier)
        logger.info("Bootstrap suggestion approved", extra={"suggestion": suggestion.identifier})


if __name__ == "__main__":  # pragma: no cover - manual execution helper
    manager = HelixManager()
    print("Configured configs:", manager.store.list_configs())
