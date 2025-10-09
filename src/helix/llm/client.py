"""Unified LLM client for multiple providers."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Dict, List, Optional
import json
import requests

from helix.config.llm_config import LLMConfig, LLMProvider


class LLMClient(ABC):
    """Abstract base class for LLM clients."""

    def __init__(self, config: LLMConfig):
        self.config = config

    @abstractmethod
    def generate(
            self,
            prompt: str,
            system_prompt: Optional[str] = None,
            **kwargs
    ) -> str:
        """Generate text from prompt.

        Args:
            prompt: User prompt
            system_prompt: Optional system prompt
            **kwargs: Additional generation parameters

        Returns:
            Generated text
        """
        pass

    @abstractmethod
    def generate_json(
            self,
            prompt: str,
            system_prompt: Optional[str] = None,
            **kwargs
    ) -> Dict:
        """Generate JSON response from prompt.

        Args:
            prompt: User prompt
            system_prompt: Optional system prompt
            **kwargs: Additional generation parameters

        Returns:
            Parsed JSON response
        """
        pass


class AnthropicClient(LLMClient):
    """Client for Anthropic Claude API."""

    def generate(
            self,
            prompt: str,
            system_prompt: Optional[str] = None,
            **kwargs
    ) -> str:
        """Generate text using Claude."""

        headers = {
            "x-api-key": self.config.api_key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        }

        messages = [{"role": "user", "content": prompt}]

        payload = {
            "model": self.config.model,
            "messages": messages,
            "max_tokens": self.config.max_tokens,
            "temperature": self.config.temperature,
        }

        if system_prompt:
            payload["system"] = system_prompt

        response = requests.post(
            self.config.endpoint,
            headers=headers,
            json=payload,
            timeout=self.config.timeout,
        )

        response.raise_for_status()
        data = response.json()

        return data["content"][0]["text"]

    def generate_json(
            self,
            prompt: str,
            system_prompt: Optional[str] = None,
            **kwargs
    ) -> Dict:
        """Generate JSON response using Claude."""

        json_prompt = f"{prompt}\n\nRespond ONLY with valid JSON. No other text."
        response_text = self.generate(json_prompt, system_prompt, **kwargs)

        # Extract JSON from response
        try:
            return json.loads(response_text)
        except json.JSONDecodeError:
            # Try to extract JSON from markdown code blocks
            if "```json" in response_text:
                json_str = response_text.split("```json")[1].split("```")[0].strip()
                return json.loads(json_str)
            elif "```" in response_text:
                json_str = response_text.split("```")[1].split("```")[0].strip()
                return json.loads(json_str)
            raise


class OpenAIClient(LLMClient):
    """Client for OpenAI API."""

    def generate(
            self,
            prompt: str,
            system_prompt: Optional[str] = None,
            **kwargs
    ) -> str:
        """Generate text using OpenAI."""

        headers = {
            "Authorization": f"Bearer {self.config.api_key}",
            "Content-Type": "application/json",
        }

        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        payload = {
            "model": self.config.model,
            "messages": messages,
            "max_tokens": self.config.max_tokens,
            "temperature": self.config.temperature,
        }

        response = requests.post(
            self.config.endpoint,
            headers=headers,
            json=payload,
            timeout=self.config.timeout,
        )

        response.raise_for_status()
        data = response.json()

        return data["choices"][0]["message"]["content"]

    def generate_json(
            self,
            prompt: str,
            system_prompt: Optional[str] = None,
            **kwargs
    ) -> Dict:
        """Generate JSON response using OpenAI."""

        # OpenAI supports response_format for JSON
        headers = {
            "Authorization": f"Bearer {self.config.api_key}",
            "Content-Type": "application/json",
        }

        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        payload = {
            "model": self.config.model,
            "messages": messages,
            "max_tokens": self.config.max_tokens,
            "temperature": self.config.temperature,
            "response_format": {"type": "json_object"},
        }

        response = requests.post(
            self.config.endpoint,
            headers=headers,
            json=payload,
            timeout=self.config.timeout,
        )

        response.raise_for_status()
        data = response.json()

        content = data["choices"][0]["message"]["content"]
        return json.loads(content)


class OllamaClient(LLMClient):
    """Client for local Ollama."""

    def generate(
            self,
            prompt: str,
            system_prompt: Optional[str] = None,
            **kwargs
    ) -> str:
        """Generate text using Ollama."""

        full_prompt = prompt
        if system_prompt:
            full_prompt = f"{system_prompt}\n\n{prompt}"

        payload = {
            "model": self.config.model,
            "prompt": full_prompt,
            "stream": False,
            "options": {
                "temperature": self.config.temperature,
                "num_predict": self.config.max_tokens,
            }
        }

        response = requests.post(
            self.config.endpoint,
            json=payload,
            timeout=self.config.timeout,
        )

        response.raise_for_status()
        data = response.json()

        return data["response"]

    def generate_json(
            self,
            prompt: str,
            system_prompt: Optional[str] = None,
            **kwargs
    ) -> Dict:
        """Generate JSON response using Ollama."""

        json_prompt = f"{prompt}\n\nRespond ONLY with valid JSON."
        response_text = self.generate(json_prompt, system_prompt, **kwargs)

        try:
            return json.loads(response_text)
        except json.JSONDecodeError:
            # Try to extract JSON from markdown
            if "```json" in response_text:
                json_str = response_text.split("```json")[1].split("```")[0].strip()
                return json.loads(json_str)
            raise


class CustomClient(LLMClient):
    """Client for custom LLM endpoints."""

    def generate(
            self,
            prompt: str,
            system_prompt: Optional[str] = None,
            **kwargs
    ) -> str:
        """Generate text using custom endpoint."""

        # Generic implementation - can be customized
        headers = {}
        if self.config.api_key:
            headers["Authorization"] = f"Bearer {self.config.api_key}"

        payload = {
            "prompt": prompt,
            "system": system_prompt,
            "max_tokens": self.config.max_tokens,
            "temperature": self.config.temperature,
            **self.config.extra_params,
        }

        response = requests.post(
            self.config.endpoint,
            headers=headers,
            json=payload,
            timeout=self.config.timeout,
        )

        response.raise_for_status()
        data = response.json()

        # Try common response formats
        if "response" in data:
            return data["response"]
        elif "text" in data:
            return data["text"]
        elif "content" in data:
            return data["content"]
        else:
            raise ValueError(f"Unknown response format: {data.keys()}")

    def generate_json(
            self,
            prompt: str,
            system_prompt: Optional[str] = None,
            **kwargs
    ) -> Dict:
        """Generate JSON response using custom endpoint."""

        json_prompt = f"{prompt}\n\nRespond with valid JSON only."
        response_text = self.generate(json_prompt, system_prompt, **kwargs)
        return json.loads(response_text)


def create_llm_client(config: LLMConfig) -> LLMClient:
    """Factory function to create appropriate LLM client.

    Args:
        config: LLM configuration

    Returns:
        Appropriate LLM client instance

    Example:
        >>> config = LLMConfig(provider=LLMProvider.ANTHROPIC, api_key="...")
        >>> client = create_llm_client(config)
        >>> response = client.generate("What is Python?")
    """

    clients = {
        LLMProvider.ANTHROPIC: AnthropicClient,
        LLMProvider.OPENAI: OpenAIClient,
        LLMProvider.AZURE_OPENAI: OpenAIClient,  # Uses same API
        LLMProvider.OLLAMA: OllamaClient,
        LLMProvider.CUSTOM: CustomClient,
    }

    client_class = clients.get(config.provider)
    if not client_class:
        raise ValueError(f"Unsupported provider: {config.provider}")

    return client_class(config)


__all__ = [
    "LLMClient",
    "AnthropicClient",
    "OpenAIClient",
    "OllamaClient",
    "CustomClient",
    "create_llm_client",
]