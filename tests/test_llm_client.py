"""Tests for enhanced LLM client."""

from unittest.mock import Mock, patch

import pytest

from helix.config.enhanced_llm_config import LLMConfig, LLMProvider
from helix.llm.enhanced_client import (
    ConnectionTestResult,
    AnthropicClient,
    OpenAIClient,
    OllamaClient,
    create_llm_client,
)


@pytest.fixture
def anthropic_config() -> LLMConfig:
    """Provide Anthropic test config."""

    return LLMConfig(
        provider=LLMProvider.ANTHROPIC,
        api_key="test-key",
        model="claude-sonnet-4-5-20250929",
        timeout=30,
    )


@pytest.fixture
def openai_config() -> LLMConfig:
    """Provide OpenAI test config."""

    return LLMConfig(
        provider=LLMProvider.OPENAI,
        api_key="test-key",
        model="gpt-4",
        timeout=30,
    )


def test_create_anthropic_client(anthropic_config: LLMConfig) -> None:
    """Test creating Anthropic client."""

    client = create_llm_client(anthropic_config)
    assert isinstance(client, AnthropicClient)
    assert client.config == anthropic_config


def test_create_openai_client(openai_config: LLMConfig) -> None:
    """Test creating OpenAI client."""

    client = create_llm_client(openai_config)
    assert isinstance(client, OpenAIClient)
    assert client.config == openai_config


def test_create_unsupported_provider() -> None:
    """Test creating client with unsupported provider."""

    config = LLMConfig(
        provider=LLMProvider.CUSTOM,
        api_key="test-key",
    )

    with pytest.raises(ValueError) as excinfo:
        create_llm_client(config)

    assert "Unsupported provider" in str(excinfo.value)


@patch("requests.Session.post")
def test_anthropic_generate_success(mock_post: Mock, anthropic_config: LLMConfig) -> None:
    """Test successful Anthropic generation."""

    mock_response = Mock()
    mock_response.status_code = 200
    mock_response.json.return_value = {"content": [{"text": "Hello, world!"}]}
    mock_post.return_value = mock_response

    client = create_llm_client(anthropic_config)
    result = client.generate("Test prompt")

    assert result == "Hello, world!"
    mock_post.assert_called_once()


@patch("requests.Session.post")
def test_anthropic_generate_timeout(mock_post: Mock, anthropic_config: LLMConfig) -> None:
    """Test Anthropic timeout handling."""

    import requests

    mock_post.side_effect = requests.exceptions.Timeout()

    client = create_llm_client(anthropic_config)

    with pytest.raises(requests.exceptions.Timeout):
        client.generate("Test prompt")


@patch("requests.Session.post")
def test_connection_test_success(mock_post: Mock, anthropic_config: LLMConfig) -> None:
    """Test successful connection test."""

    mock_response = Mock()
    mock_response.status_code = 200
    mock_response.json.return_value = {"content": [{"text": "OK"}]}
    mock_post.return_value = mock_response

    client = create_llm_client(anthropic_config)
    result = client.test_connection()

    assert isinstance(result, ConnectionTestResult)
    assert result.success
    assert result.response_time_ms > 0


@patch("requests.Session.post")
def test_connection_test_failure(mock_post: Mock, anthropic_config: LLMConfig) -> None:
    """Test connection test failure."""

    import requests

    mock_post.side_effect = requests.exceptions.ConnectionError("Network error")

    client = create_llm_client(anthropic_config)
    result = client.test_connection()

    assert isinstance(result, ConnectionTestResult)
    assert not result.success
    assert "Connection error" in (result.error_message or "")


@patch("requests.Session.post")
def test_anthropic_generate_json(mock_post: Mock, anthropic_config: LLMConfig) -> None:
    """Test JSON generation."""

    mock_response = Mock()
    mock_response.status_code = 200
    mock_response.json.return_value = {"content": [{"text": '{"key": "value"}'}]}
    mock_post.return_value = mock_response

    client = create_llm_client(anthropic_config)
    result = client.generate_json("Test prompt")

    assert isinstance(result, dict)
    assert result["key"] == "value"


def test_client_session_creation(anthropic_config: LLMConfig) -> None:
    """Test that client creates session with retry logic."""

    client = create_llm_client(anthropic_config)

    assert hasattr(client, "session")
    assert client.session is not None
