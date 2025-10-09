"""Demo showing how to configure LLM through UI."""

from __future__ import annotations

import os
from pathlib import Path

from helix.controlpane.llm_ui_state import LLMEnabledUIState
from helix.data.change_history import ChangeHistoryDatabase
from helix.utils.logging import configure_logging


def demo_llm_configuration():
    """Demonstrate LLM configuration through UI."""

    logger = configure_logging()

    logger.info("=" * 60)
    logger.info("HELIX LLM CONFIGURATION DEMO")
    logger.info("=" * 60)

    # Initialize UI state with LLM capabilities
    history_db = ChangeHistoryDatabase()
    ui_state = LLMEnabledUIState(history_db=history_db)

    # ===================================================================
    # Method 1: Configure with API key directly
    # ===================================================================
    logger.info("\n" + "=" * 60)
    logger.info("Method 1: Direct API Key Configuration")
    logger.info("=" * 60)

    # Example: Configure Anthropic Claude
    api_key = os.getenv("ANTHROPIC_API_KEY", "sk-ant-api03-YOUR_KEY_HERE")

    config = ui_state.configure_llm_provider(
        provider="anthropic",
        api_key=api_key,
        model="claude-sonnet-4-5-20250929",
        config_name="my_claude",
        temperature=0.3,
        max_tokens=4096,
    )

    logger.info(f"Configured: {config.provider} / {config.model}")
    logger.info(f"API Key set: {config.api_key is not None}")

    # ===================================================================
    # Method 2: Configure OpenAI
    # ===================================================================
    logger.info("\n" + "=" * 60)
    logger.info("Method 2: OpenAI Configuration")
    logger.info("=" * 60)

    openai_key = os.getenv("OPENAI_API_KEY", "sk-YOUR_KEY_HERE")

    ui_state.configure_llm_provider(
        provider="openai",
        api_key=openai_key,
        model="gpt-4-turbo-preview",
        config_name="my_gpt4",
        temperature=0.2,
    )

    logger.info("OpenAI GPT-4 configured")

    # ===================================================================
    # Method 3: Use preset configurations
    # ===================================================================
    logger.info("\n" + "=" * 60)
    logger.info("Method 3: Load Preset Configuration")
    logger.info("=" * 60)

    # Load a preset (no API key yet)
    preset_config = ui_state.load_preset_config("anthropic_claude")
    logger.info(f"Loaded preset: {preset_config.model}")

    # Add it to configurations
    ui_state.llm_config_manager.add_config("preset_claude", preset_config)

    # Update with actual API key
    if api_key != "sk-ant-api03-YOUR_KEY_HERE":
        ui_state.update_llm_api_key("preset_claude", api_key)
        logger.info("API key updated for preset configuration")

    # ===================================================================
    # Method 4: Local LLM (No API key needed!)
    # ===================================================================
    logger.info("\n" + "=" * 60)
    logger.info("Method 4: Local Ollama Configuration")
    logger.info("=" * 60)

    ui_state.configure_llm_provider(
        provider="ollama",
        api_key=None,  # Not needed for local
        model="codellama",
        endpoint="http://localhost:11434/api/generate",
        config_name="local_llm",
    )

    logger.info("Local Ollama configured (no API key needed)")

    # ===================================================================
    # Method 5: Custom endpoint
    # ===================================================================
    logger.info("\n" + "=" * 60)
    logger.info("Method 5: Custom Endpoint Configuration")
    logger.info("=" * 60)

    ui_state.configure_llm_provider(
        provider="custom",
        api_key="your-custom-key",
        model="custom-model",
        endpoint="https://your-llm-api.com/v1/generate",
        config_name="custom_llm",
        temperature=0.3,
    )

    logger.info("Custom endpoint configured")

    # ===================================================================
    # List all configurations
    # ===================================================================
    logger.info("\n" + "=" * 60)
    logger.info("Available LLM Configurations")
    logger.info("=" * 60)

    configs = ui_state.list_llm_configs()
    for name, config_info in configs.items():
        logger.info(f"\n{name}:")
        logger.info(f"  Provider: {config_info['provider']}")
        logger.info(f"  Model: {config_info['model']}")
        logger.info(f"  Endpoint: {config_info['endpoint']}")
        logger.info(f"  API Key: {'✓' if config_info['api_key_configured'] else '✗'}")
        logger.info(f"  Temperature: {config_info['temperature']}")
        logger.info(f"  Max Tokens: {config_info['max_tokens']}")

    # ===================================================================
    # Switch active configuration
    # ===================================================================
    logger.info("\n" + "=" * 60)
    logger.info("Switch Active Configuration")
    logger.info("=" * 60)

    ui_state.set_active_llm_config("my_claude")
    active = ui_state.get_active_llm_config()
    logger.info(f"Active LLM: {active.provider} / {active.model}")

    # ===================================================================
    # Test LLM connection
    # ===================================================================
    logger.info("\n" + "=" * 60)
    logger.info("Test LLM Connection")
    logger.info("=" * 60)

    # Only test if API key is real
    if api_key != "sk-ant-api03-YOUR_KEY_HERE":
        try:
            test_result = ui_state.test_llm_connection("my_claude")

            if test_result.success:
                logger.info(f"✓ Connection successful!")
                logger.info(f"  Response time: {test_result.response_time:.2f}s")
                logger.info(f"  Model info: {test_result.model_info}")
            else:
                logger.error(f"✗ Connection failed:")
                logger.error(f"  Error: {test_result.error_message}")
        except Exception as e:
            logger.warning(f"Could not test connection: {e}")
    else:
        logger.info("Skipping connection test (placeholder API key)")

    # ===================================================================
    # Get usage statistics
    # ===================================================================
    logger.info("\n" + "=" * 60)
    logger.info("LLM Usage Statistics")
    logger.info("=" * 60)

    stats = ui_state.get_llm_usage_stats()
    for key, value in stats.items():
        logger.info(f"  {key}: {value}")

    # ===================================================================
    # View logs
    # ===================================================================
    logger.info("\n" + "=" * 60)
    logger.info("Recent Configuration Logs")
    logger.info("=" * 60)

    for log_entry in list(ui_state.logs())[-10:]:
        logger.info(
            f"[{log_entry.level.upper()}] {log_entry.message}"
        )

    logger.info("\n" + "=" * 60)
    logger.info("DEMO COMPLETE")
    logger.info("=" * 60)


def demo_ui_workflow():
    """Simulate a complete UI workflow for LLM configuration."""

    logger = configure_logging()

    logger.info("\n\n" + "=" * 60)
    logger.info("SIMULATED UI WORKFLOW")
    logger.info("=" * 60)

    # User opens settings page
    ui_state = LLMEnabledUIState()

    # Step 1: User selects provider from dropdown
    selected_provider = "anthropic"  # From UI dropdown
    logger.info(f"User selected provider: {selected_provider}")

    # Step 2: User enters API key in text field
    user_api_key = os.getenv("ANTHROPIC_API_KEY", "")
    logger.info("User entered API key: " + ("✓" if user_api_key else "✗"))

    # Step 3: User selects model from dropdown
    selected_model = "claude-sonnet-4-5-20250929"
    logger.info(f"User selected model: {selected_model}")

    # Step 4: User clicks "Save Configuration"
    if user_api_key:
        try:
            config = ui_state.configure_llm_provider(
                provider=selected_provider,
                api_key=user_api_key,
                model=selected_model,
                config_name="user_config",
            )
            logger.info("✓ Configuration saved successfully")

            # Step 5: User clicks "Test Connection"
            test_result = ui_state.test_llm_connection("user_config")

            if test_result.success:
                logger.info(f"✓ Connection test passed ({test_result.response_time:.2f}s)")
            else:
                logger.error(f"✗ Connection test failed: {test_result.error_message}")

        except Exception as e:
            logger.error(f"✗ Configuration failed: {e}")
    else:
        logger.info("Skipping - no API key provided")

    logger.info("\n" + "=" * 60)
    logger.info("UI WORKFLOW COMPLETE")
    logger.info("=" * 60)


if __name__ == "__main__":
    import sys

    print("\n" + "=" * 60)
    print("HELIX LLM CONFIGURATION EXAMPLES")
    print("=" * 60)
    print("\nThis demo shows how users can configure LLM providers through the UI.")
    print("\nTo use with real API keys, set environment variables:")
    print("  export ANTHROPIC_API_KEY='sk-ant-api03-...'")
    print("  export OPENAI_API_KEY='sk-...'")
    print("\nOr configure local LLM (no API key needed):")
    print("  1. Install Ollama: https://ollama.ai")
    print("  2. Run: ollama pull codellama")
    print("  3. Use provider='ollama' in configuration")
    print("\n" + "=" * 60 + "\n")

    # Run demos
    demo_llm_configuration()
    demo_ui_workflow()