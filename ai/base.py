"""
LeadPilot Nexus - AI provider abstraction layer.

Every concrete provider (OpenAI, Anthropic, Gemini, Groq, ...) implements
this interface so the rest of the application never talks to a specific
vendor SDK directly. The router (ai/router.py) is the only place that
knows how to pick a provider and fail over between them.
"""
from __future__ import annotations

import json
import re
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Optional


class AIProviderError(Exception):
    """Raised when a provider fails to produce a usable result."""


@dataclass
class AIResponse:
    provider: str
    raw_text: str
    data: dict[str, Any] = field(default_factory=dict)


class AIProvider(ABC):
    """Abstract base class for all AI providers."""

    #: short machine name, e.g. "openai"
    name: str = "base"
    #: human friendly name shown in the UI, e.g. "OpenAI"
    display_name: str = "Base Provider"

    def __init__(self, api_key: str, model: str, timeout: float = 30.0):
        self.api_key = api_key
        self.model = model
        self.timeout = timeout

    def is_configured(self) -> bool:
        return bool(self.api_key)

    @abstractmethod
    def _call_model(self, system_prompt: str, user_prompt: str) -> str:
        """Perform the actual vendor API call and return raw text output."""
        raise NotImplementedError

    def generate(self, system_prompt: str, user_prompt: str, expect_json: bool = True) -> AIResponse:
        if not self.is_configured():
            raise AIProviderError(f"{self.display_name} is not configured (missing API key).")

        try:
            raw_text = self._call_model(system_prompt, user_prompt)
        except AIProviderError:
            raise
        except Exception as exc:  # noqa: BLE001 - normalize all vendor errors
            raise AIProviderError(f"{self.display_name} request failed: {exc}") from exc

        if not raw_text or not raw_text.strip():
            raise AIProviderError(f"{self.display_name} returned an empty response.")

        data: dict[str, Any] = {}
        if expect_json:
            data = self._parse_json(raw_text)
            if data is None:
                raise AIProviderError(
                    f"{self.display_name} returned a response that could not be parsed as JSON."
                )

        return AIResponse(provider=self.name, raw_text=raw_text, data=data or {})

    @staticmethod
    def _parse_json(text: str) -> Optional[dict[str, Any]]:
        """Best-effort JSON extraction/cleanup from an LLM response."""
        text = text.strip()

        # Strip markdown code fences if present.
        fence_match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
        if fence_match:
            text = fence_match.group(1)

        try:
            return json.loads(text)
        except json.JSONDecodeError:
            pass

        # Fall back to grabbing the first {...} block in the text.
        brace_match = re.search(r"\{.*\}", text, re.DOTALL)
        if brace_match:
            try:
                return json.loads(brace_match.group(0))
            except json.JSONDecodeError:
                return None
        return None
