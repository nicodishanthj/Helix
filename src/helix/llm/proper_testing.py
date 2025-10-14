"""Accurate, real-world LLM connectivity testing utilities."""

from __future__ import annotations

import json
import os
import time
from dataclasses import asdict, dataclass
from typing import Any, Dict, Optional

import requests

ANTHROPIC_API_URL = "https://api.anthropic.com/v1/messages"
ANTHROPIC_VERSION = "2023-06-01"
_DEFAULT_PROMPT = "Respond with a single sentence confirming connectivity."


@dataclass(slots=True)
class LLMTestResult:
    """Result payload describing the outcome of a connectivity test."""

    provider: str
    success: bool
    status_code: Optional[int]
    response_time_ms: float
    response_preview: Optional[str]
    error_message: Optional[str]
    error_type: Optional[str]
    raw_response: Optional[Dict[str, Any]]
    request_id: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        """Return a JSON serialisable representation of the result."""

        return asdict(self)


def _extract_preview(response_data: Dict[str, Any]) -> Optional[str]:
    try:
        content = response_data["content"]
    except KeyError:
        return None

    if isinstance(content, list) and content:
        item = content[0]
        if isinstance(item, dict):
            text = item.get("text")
            if isinstance(text, str):
                return text[:200]
    if isinstance(content, str):
        return content[:200]
    return None


def _failure(
    provider: str,
    response_time_ms: float,
    status_code: Optional[int],
    error_message: str,
    error_type: Optional[str] = None,
    raw_response: Optional[Dict[str, Any]] = None,
    request_id: Optional[str] = None,
) -> LLMTestResult:
    return LLMTestResult(
        provider=provider,
        success=False,
        status_code=status_code,
        response_time_ms=response_time_ms,
        response_preview=None,
        error_message=error_message,
        error_type=error_type,
        raw_response=raw_response,
        request_id=request_id,
    )


def test_anthropic_connection(
    api_key: Optional[str] = None,
    *,
    model: str = "claude-3-sonnet-20240229",
    timeout: int = 30,
    prompt: str = _DEFAULT_PROMPT,
    max_output_tokens: int = 64,
) -> LLMTestResult:
    """Perform a live request against Anthropic's Messages API."""

    provider = "anthropic"
    provided_key = api_key or os.getenv("ANTHROPIC_API_KEY")
    if not provided_key:
        return _failure(
            provider=provider,
            response_time_ms=0.0,
            status_code=None,
            error_message="No API key supplied. Set ANTHROPIC_API_KEY or pass api_key.",
            error_type="configuration",
        )

    payload = {
        "model": model,
        "max_output_tokens": max_output_tokens,
        "messages": [
            {
                "role": "user",
                "content": prompt,
            }
        ],
    }

    headers = {
        "Content-Type": "application/json",
        "x-api-key": provided_key,
        "anthropic-version": ANTHROPIC_VERSION,
        "user-agent": "helix-llm-tester/1.0",
    }

    start = time.perf_counter()
    try:
        response = requests.post(
            ANTHROPIC_API_URL,
            headers=headers,
            json=payload,
            timeout=timeout,
        )
        elapsed_ms = (time.perf_counter() - start) * 1000
    except requests.Timeout as exc:
        return _failure(
            provider=provider,
            response_time_ms=timeout * 1000,
            status_code=None,
            error_message=f"Request timed out after {timeout} seconds.",
            error_type="timeout",
        )
    except requests.RequestException as exc:  # pragma: no cover - network failures
        return _failure(
            provider=provider,
            response_time_ms=(time.perf_counter() - start) * 1000,
            status_code=None,
            error_message=str(exc),
            error_type=exc.__class__.__name__,
        )

    request_id = response.headers.get("x-request-id")

    try:
        response_data = response.json()
    except ValueError:
        response_data = None

    if not response.ok:
        error_payload = None
        message = response.text
        error_type = None
        if isinstance(response_data, dict):
            error_payload = response_data
            error_type = error_payload.get("type")
            message = json.dumps(error_payload)
        return _failure(
            provider=provider,
            response_time_ms=elapsed_ms,
            status_code=response.status_code,
            error_message=message,
            error_type=error_type or "http_error",
            raw_response=error_payload,
            request_id=request_id,
        )

    if not isinstance(response_data, dict):
        return _failure(
            provider=provider,
            response_time_ms=elapsed_ms,
            status_code=response.status_code,
            error_message="Unexpected response type from Anthropic API.",
            error_type="invalid_response",
            raw_response=None,
            request_id=request_id,
        )

    content = response_data.get("content")
    if not content:
        return _failure(
            provider=provider,
            response_time_ms=elapsed_ms,
            status_code=response.status_code,
            error_message="Anthropic response missing 'content' payload.",
            error_type="invalid_response",
            raw_response=response_data,
            request_id=request_id,
        )

    preview = _extract_preview(response_data)

    return LLMTestResult(
        provider=provider,
        success=True,
        status_code=response.status_code,
        response_time_ms=elapsed_ms,
        response_preview=preview,
        error_message=None,
        error_type=None,
        raw_response=response_data,
        request_id=request_id,
    )


def main() -> None:
    """CLI entry point used by ``python -m helix.llm.proper_testing``."""

    result = test_anthropic_connection()
    print(json.dumps(result.to_dict(), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
