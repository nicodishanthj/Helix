"""Tests for enhanced LLM configuration."""

from pathlib import Path

import pytest

from helix.config.enhanced_llm_config import (
    LLMConfig,
    LLMProvider,
    SecureConfigStore,
)


@pytest.fixture
def temp_config_dir(tmp_path: Path) -> Path:
    """Provide temporary directory for configs."""

    return tmp_path / "helix_test"


def test_llm_config_creation() -> None:
    """Test basic LLM config creation."""

    config = LLMConfig(
        provider=LLMProvider.ANTHROPIC,
        api_key="test-key",
        model="claude-sonnet-4-5-20250929",
    )

    assert config.provider == LLMProvider.ANTHROPIC
    assert config.api_key == "test-key"
    assert config.model == "claude-sonnet-4-5-20250929"
    assert config.is_configured()


def test_llm_config_validation() -> None:
    """Test configuration validation."""

    config = LLMConfig(
        provider=LLMProvider.ANTHROPIC,
        api_key="test-key",
        model="claude-sonnet-4-5-20250929",
        temperature=0.5,
    )

    is_valid, error = config.validate()
    assert is_valid
    assert error is None


def test_llm_config_invalid_temperature() -> None:
    """Test validation with invalid temperature."""

    config = LLMConfig(
        provider=LLMProvider.ANTHROPIC,
        api_key="test-key",
        temperature=1.5,  # Invalid
    )

    is_valid, error = config.validate()
    assert not is_valid
    assert error is not None
    assert "temperature" in error.lower()


def test_secure_store_save_and_load(temp_config_dir: Path) -> None:
    """Test saving and loading configurations."""

    store = SecureConfigStore(temp_config_dir)

    config = LLMConfig(
        provider=LLMProvider.ANTHROPIC,
        api_key="test-api-key-12345",
        model="claude-sonnet-4-5-20250929",
    )

    store.save_config("test_config", config)

    loaded = store.load_config("test_config")

    assert loaded is not None
    assert loaded.provider == config.provider
    assert loaded.api_key == config.api_key
    assert loaded.model == config.model


def test_secure_store_encryption(temp_config_dir: Path) -> None:
    """Test that API keys are encrypted on disk."""

    store = SecureConfigStore(temp_config_dir)

    config = LLMConfig(
        provider=LLMProvider.ANTHROPIC,
        api_key="secret-key-should-not-appear-plaintext",
        model="claude-sonnet-4-5-20250929",
    )

    store.save_config("encrypted_test", config)

    config_file = temp_config_dir / "llm_configs.json"
    raw_content = config_file.read_text()

    assert "secret-key-should-not-appear-plaintext" not in raw_content
    assert "api_key_encrypted" in raw_content


def test_secure_store_list_configs(temp_config_dir: Path) -> None:
    """Test listing configurations."""

    store = SecureConfigStore(temp_config_dir)

    for index in range(3):
        config = LLMConfig(
            provider=LLMProvider.ANTHROPIC,
            api_key=f"key-{index}",
            model="claude-sonnet-4-5-20250929",
        )
        store.save_config(f"config_{index}", config)

    configs = store.list_configs()

    assert len(configs) == 3
    assert "config_0" in configs
    assert "config_1" in configs
    assert "config_2" in configs


def test_secure_store_delete_config(temp_config_dir: Path) -> None:
    """Test deleting a configuration."""

    store = SecureConfigStore(temp_config_dir)

    config = LLMConfig(
        provider=LLMProvider.ANTHROPIC,
        api_key="test-key",
        model="claude-sonnet-4-5-20250929",
    )

    store.save_config("to_delete", config)
    assert store.load_config("to_delete") is not None

    deleted = store.delete_config("to_delete")
    assert deleted

    assert store.load_config("to_delete") is None


def test_llm_config_mark_used() -> None:
    """Test marking configuration as used."""

    config = LLMConfig(
        provider=LLMProvider.ANTHROPIC,
        api_key="test-key",
    )

    assert config.last_used_at is None

    config.mark_used()

    assert config.last_used_at is not None


def test_llm_config_to_dict() -> None:
    """Test converting config to dictionary."""

    config = LLMConfig(
        provider=LLMProvider.ANTHROPIC,
        api_key="test-key-12345",
        model="claude-sonnet-4-5-20250929",
        temperature=0.3,
    )

    data = config.to_dict(include_sensitive=False)
    assert "api_key" not in data
    assert data["api_key_configured"] is True
    assert data["provider"] == "anthropic"

    data_sensitive = config.to_dict(include_sensitive=True)
    assert "api_key_masked" in data_sensitive
    assert data_sensitive["api_key_masked"] == "test...2345"
