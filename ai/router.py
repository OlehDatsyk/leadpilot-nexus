"""
LeadPilot Nexus - AI provider router / failover engine.

This is the single point in the application that decides which concrete
AIProvider implementation actually handles a request. Every AI feature in
services/ai_service.py goes through `AIRouter.run()`.

Failover behaviour:
    - If the caller asks for a specific provider ("openai", "anthropic",
      "gemini", "groq"), only that provider is tried.
    - If the caller asks for "auto" (the default), providers are tried in
      the configured priority order (AI_PROVIDER_PRIORITY) until one
      succeeds or the maximum attempt count is reached.
    - Any failure (missing key, invalid key, quota exceeded, timeout,
      malformed response) moves on to the next provider instead of
      crashing the request.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Optional

from ai.anthropic_provider import AnthropicProvider
from ai.base import AIProvider, AIProviderError
from ai.gemini_provider import GeminiProvider
from ai.groq_provider import GroqProvider
from ai.openai_provider import OpenAIProvider
from config import settings
from logging_config import get_logger

logger = get_logger("ai.router")


@dataclass
class AIRunResult:
    success: bool
    provider_used: Optional[str] = None
    raw_text: str = ""
    data: dict[str, Any] = field(default_factory=dict)
    attempts: list[dict[str, Any]] = field(default_factory=list)
    error: Optional[str] = None


class AIRouter:
    def __init__(self) -> None:
        self._providers: dict[str, AIProvider] = {
            "openai": OpenAIProvider(
                api_key=settings.openai_api_key,
                model=settings.openai_model,
                timeout=settings.ai_request_timeout_seconds,
            ),
            "anthropic": AnthropicProvider(
                api_key=settings.anthropic_api_key,
                model=settings.anthropic_model,
                timeout=settings.ai_request_timeout_seconds,
            ),
            "gemini": GeminiProvider(
                api_key=settings.gemini_api_key,
                model=settings.gemini_model,
                timeout=settings.ai_request_timeout_seconds,
            ),
            "groq": GroqProvider(
                api_key=settings.groq_api_key,
                model=settings.groq_model,
                timeout=settings.ai_request_timeout_seconds,
            ),
        }
        self.priority: list[str] = [
            p for p in settings.provider_priority if p in self._providers
        ] or list(self._providers.keys())

    def get_provider(self, name: str) -> Optional[AIProvider]:
        return self._providers.get(name)

    def status(self) -> list[dict[str, Any]]:
        return [
            {
                "name": provider.name,
                "display_name": provider.display_name,
                "configured": provider.is_configured(),
                "model": provider.model,
            }
            for provider in self._providers.values()
        ]

    def configured_providers(self) -> list[str]:
        return [name for name, p in self._providers.items() if p.is_configured()]

    def run(
        self,
        system_prompt: str,
        user_prompt: str,
        preferred: str = "auto",
        expect_json: bool = True,
    ) -> AIRunResult:
        if len(user_prompt) > settings.max_prompt_chars:
            user_prompt = user_prompt[: settings.max_prompt_chars]

        if preferred and preferred != "auto":
            order = [preferred] if preferred in self._providers else []
            if not order:
                return AIRunResult(
                    success=False,
                    error=f"Unknown AI provider '{preferred}'.",
                )
        else:
            order = list(self.priority)

        order = order[: settings.max_provider_attempts]
        attempts: list[dict[str, Any]] = []

        for provider_name in order:
            provider = self._providers[provider_name]
            if not provider.is_configured():
                attempts.append(
                    {
                        "provider": provider_name,
                        "status": "skipped",
                        "reason": "not configured",
                    }
                )
                logger.info("AI provider %s skipped: not configured", provider_name)
                continue

            try:
                logger.info("Attempting AI request with provider=%s", provider_name)
                response = provider.generate(system_prompt, user_prompt, expect_json=expect_json)
                attempts.append({"provider": provider_name, "status": "success"})
                logger.info("AI provider %s succeeded", provider_name)
                return AIRunResult(
                    success=True,
                    provider_used=provider_name,
                    raw_text=response.raw_text,
                    data=response.data,
                    attempts=attempts,
                )
            except AIProviderError as exc:
                logger.warning("AI provider %s failed: %s", provider_name, exc)
                attempts.append(
                    {"provider": provider_name, "status": "failed", "reason": str(exc)}
                )
                continue

        if not any(a["status"] != "skipped" for a in attempts) and not self.configured_providers():
            error = "AI provider is not configured. Add at least one AI API key in .env."
        else:
            error = "All configured AI providers are currently unavailable."

        return AIRunResult(success=False, attempts=attempts, error=error)


# A single shared router instance for the whole app.
ai_router = AIRouter()
