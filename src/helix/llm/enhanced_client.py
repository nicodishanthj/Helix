"""Enhanced LLM client implementations with robust logging."""

from __future__ import annotations

import json
import logging
import sys
import time
import types
from dataclasses import dataclass
from typing import Any, Dict, Optional, Sequence

try:  # pragma: no cover - prefer real requests
    import requests  # type: ignore
    from requests import Response
    from requests.adapters import HTTPAdapter
    from requests.exceptions import RequestException
    from requests.packages.urllib3.util.retry import Retry  # type: ignore[attr-defined]
except ModuleNotFoundError:  # pragma: no cover - lightweight fallback
    RequestException = Exception

    class _Timeout(RequestException):
        pass

    class _ConnectionError(RequestException):
        pass

    class Response:  # minimal response stub
        def __init__(self, status_code: int = 200, json_data: Optional[Dict[str, Any]] = None):
            self.status_code = status_code
            self._json = json_data or {}

        def json(self) -> Dict[str, Any]:
            return self._json

        def raise_for_status(self) -> None:
            if self.status_code >= 400:
                raise RequestException(f"HTTP {self.status_code}")

    class HTTPAdapter:  # pragma: no cover - simple stub
        def __init__(self, *args, **kwargs) -> None:
            self.max_retries = kwargs.get("max_retries")

    class Retry:  # pragma: no cover - simple stub
        def __init__(self, *args, **kwargs) -> None:
            self.kwargs = kwargs

    class Session:  # pragma: no cover - minimal session stub
        def __init__(self) -> None:
            self.headers: Dict[str, str] = {}

        def mount(self, *_args, **_kwargs) -> None:
            return None

        def post(self, *_args, **_kwargs) -> Response:
            raise _Timeout("requests library not available")

        def close(self) -> None:
            return None

    requests = types.ModuleType("requests")  # type: ignore
    requests.Session = Session  # type: ignore[attr-defined]
    requests.RequestException = RequestException  # type: ignore[attr-defined]
    requests.exceptions = types.SimpleNamespace(  # type: ignore[attr-defined]
        RequestException=RequestException,
        Timeout=_Timeout,
        ConnectionError=_ConnectionError,
    )
    sys.modules.setdefault("requests", requests)

    adapters_module = types.ModuleType("requests.adapters")
    adapters_module.HTTPAdapter = HTTPAdapter  # type: ignore[attr-defined]
    sys.modules.setdefault("requests.adapters", adapters_module)

    retry_module = types.ModuleType("requests.packages.urllib3.util.retry")
    retry_module.Retry = Retry  # type: ignore[attr-defined]
    util_module = types.ModuleType("requests.packages.urllib3.util")
    util_module.retry = retry_module
    urllib3_module = types.ModuleType("requests.packages.urllib3")
    urllib3_module.util = util_module
    packages_module = types.ModuleType("requests.packages")
    packages_module.urllib3 = urllib3_module
    sys.modules.setdefault("requests.packages", packages_module)
    sys.modules.setdefault("requests.packages.urllib3", urllib3_module)
    sys.modules.setdefault("requests.packages.urllib3.util", util_module)
    sys.modules.setdefault("requests.packages.urllib3.util.retry", retry_module)


from helix.config.enhanced_llm_config import LLMConfig, LLMProvider

logger = logging.getLogger(__name__)


@dataclass
class ConnectionTestResult:
    """Result of a connection validation attempt."""

    success: bool
    response_time_ms: float
    status_code: Optional[int] = None
    error_message: Optional[str] = None
    raw_response: Optional[Dict[str, Any]] = None


class LLMClient:
    """Base class for HTTP driven LLM clients with retry logic."""

    DEFAULT_ENDPOINT: Optional[str] = None

    def __init__(self, config: LLMConfig) -> None:
        self.config = config
        self.endpoint = config.endpoint or self.DEFAULT_ENDPOINT
        if not self.endpoint:
            raise ValueError("LLM endpoint is not configured")

        self.logger = logging.getLogger(f"helix.llm.{self.__class__.__name__}")
        self.session = self._create_session()

    # ------------------------------------------------------------------
    # Session & transport helpers
    # ------------------------------------------------------------------
    def _create_session(self) -> requests.Session:
        session = requests.Session()
        retries = Retry(
            total=self.config.retries,
            backoff_factor=0.5,
            status_forcelist=(429, 500, 502, 503, 504),
            allowed_methods=("GET", "POST"),
        )
        adapter = HTTPAdapter(max_retries=retries)
        session.mount("https://", adapter)
        session.mount("http://", adapter)
        session.headers.update(self._default_headers())
        return session

    def _default_headers(self) -> Dict[str, str]:
        return {"User-Agent": "helix-enhanced-llm-client/1.0"}

    # ------------------------------------------------------------------
    # Payload & parsing hooks
    # ------------------------------------------------------------------
    def _build_payload(self, prompt: str, *, stream: bool = False, **_: Any) -> Dict[str, Any]:
        raise NotImplementedError

    def _perform_request(self, payload: Dict[str, Any]) -> Response:
        start = time.perf_counter()
        try:
            response = self.session.post(
                self.endpoint,
                json=payload,
                timeout=self.config.timeout,
            )
            response.raise_for_status()
            elapsed_ms = (time.perf_counter() - start) * 1000
            self.logger.debug(
                "LLM request completed",
                extra={"status": response.status_code, "elapsed_ms": round(elapsed_ms, 2)},
            )
            return response
        except RequestException as exc:
            elapsed_ms = (time.perf_counter() - start) * 1000
            self.logger.error(
                "LLM request failed",
                extra={"error": str(exc), "elapsed_ms": round(elapsed_ms, 2)},
            )
            raise

    def _extract_text(self, response: Response) -> str:
        try:
            data = response.json()
        except ValueError as exc:  # pragma: no cover - defensive guard
            self.logger.error("Failed to parse JSON response", extra={"error": str(exc)})
            raise

        if isinstance(data, dict):
            content = data.get("content")
            if isinstance(content, Sequence):
                for item in content:
                    if isinstance(item, dict) and item.get("text"):
                        return str(item["text"])
            choices = data.get("choices")
            if isinstance(choices, Sequence) and choices:
                first = choices[0]
                if isinstance(first, dict):
                    message = first.get("message")
                    if isinstance(message, dict) and isinstance(message.get("content"), str):
                        return message["content"]
                    if isinstance(first.get("text"), str):
                        return str(first["text"])
            if isinstance(data.get("response"), str):
                return str(data["response"])

        raise ValueError("Unable to extract text from LLM response")

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------
    def generate(self, prompt: str, **kwargs: Any) -> str:
        payload = self._build_payload(prompt, stream=False, **kwargs)
        response = self._perform_request(payload)
        self.config.mark_used()
        return self._extract_text(response)

    def generate_json(self, prompt: str, **kwargs: Any) -> Dict[str, Any]:
        raw = self.generate(prompt, **kwargs)
        try:
            return json.loads(raw)
        except json.JSONDecodeError as exc:
            self.logger.error("LLM response was not valid JSON", extra={"error": str(exc)})
            raise

    def test_connection(self) -> ConnectionTestResult:
        start = time.perf_counter()
        try:
            payload = self._build_payload("Helix connection test", stream=False, test_mode=True)
        except TypeError:  # Subclasses might not accept test_mode
            payload = self._build_payload("Helix connection test", stream=False)

        try:
            response = self._perform_request(payload)
            elapsed_ms = (time.perf_counter() - start) * 1000
            try:
                raw = response.json()
            except ValueError:
                raw = None
            return ConnectionTestResult(
                success=True,
                response_time_ms=elapsed_ms,
                status_code=response.status_code,
                raw_response=raw,
            )
        except RequestException as exc:
            elapsed_ms = (time.perf_counter() - start) * 1000
            message = str(exc) or exc.__class__.__name__
            if isinstance(exc, requests.exceptions.ConnectionError) or "Connection" in message:
                message = f"Connection error: {message}"
            return ConnectionTestResult(
                success=False,
                response_time_ms=elapsed_ms,
                error_message=message,
            )
        except Exception as exc:  # pragma: no cover - defensive guard
            elapsed_ms = (time.perf_counter() - start) * 1000
            self.logger.exception("Unexpected error during connection test")
            return ConnectionTestResult(
                success=False,
                response_time_ms=elapsed_ms,
                error_message=str(exc) or exc.__class__.__name__,
            )

    def close(self) -> None:
        self.session.close()


class AnthropicClient(LLMClient):
    """Anthropic Claude client with JSON logging."""

    DEFAULT_ENDPOINT = "https://api.anthropic.com/v1/messages"

    def _default_headers(self) -> Dict[str, str]:
        headers = super()._default_headers()
        headers.update(
            {
                "x-api-key": self.config.api_key or "",
                "anthropic-version": "2023-06-01",
            }
        )
        return headers

    def _build_payload(self, prompt: str, *, stream: bool = False, **_: Any) -> Dict[str, Any]:
        return {
            "model": self.config.model,
            "max_tokens": self.config.max_tokens,
            "temperature": self.config.temperature,
            "stream": stream,
            "messages": [
                {
                    "role": "user",
                    "content": prompt,
                }
            ],
        }


class OpenAIClient(LLMClient):
    """OpenAI chat completion client."""

    DEFAULT_ENDPOINT = "https://api.openai.com/v1/chat/completions"

    def _default_headers(self) -> Dict[str, str]:
        headers = super()._default_headers()
        headers.update(
            {
                "Authorization": f"Bearer {self.config.api_key}" if self.config.api_key else "",
                "Content-Type": "application/json",
            }
        )
        return headers

    def _build_payload(self, prompt: str, *, stream: bool = False, **_: Any) -> Dict[str, Any]:
        return {
            "model": self.config.model,
            "temperature": self.config.temperature,
            "stream": stream,
            "messages": [
                {
                    "role": "user",
                    "content": prompt,
                }
            ],
            "max_tokens": self.config.max_tokens,
        }


class OllamaClient(LLMClient):
    """Client for local Ollama installations."""

    DEFAULT_ENDPOINT = "http://localhost:11434/api/generate"

    def _default_headers(self) -> Dict[str, str]:
        headers = super()._default_headers()
        headers.update({"Accept": "application/json"})
        return headers

    def _build_payload(self, prompt: str, *, stream: bool = False, **_: Any) -> Dict[str, Any]:
        payload = {
            "model": self.config.model,
            "prompt": prompt,
            "stream": stream,
        }
        if self.config.extra_params:
            payload.update(self.config.extra_params)
        return payload

    def _perform_request(self, payload: Dict[str, Any]) -> Response:
        # Ollama expects JSON but may stream responses; disable streaming for predictability
        payload.setdefault("stream", False)
        return super()._perform_request(payload)

    def _extract_text(self, response: Response) -> str:
        data = response.json()
        if isinstance(data, dict) and isinstance(data.get("response"), str):
            return data["response"]
        return super()._extract_text(response)


def create_llm_client(config: LLMConfig) -> LLMClient:
    """Factory for enhanced LLM clients."""

    provider = config.provider
    if provider == LLMProvider.ANTHROPIC:
        return AnthropicClient(config)
    if provider == LLMProvider.OPENAI or provider == LLMProvider.AZURE_OPENAI:
        return OpenAIClient(config)
    if provider == LLMProvider.OLLAMA:
        return OllamaClient(config)

    raise ValueError(f"Unsupported provider for enhanced client: {provider.value}")


__all__ = [
    "AnthropicClient",
    "ConnectionTestResult",
    "LLMClient",
    "OllamaClient",
    "OpenAIClient",
    "create_llm_client",
]
