"""LeadPilot Nexus - OpenAI provider implementation."""
from __future__ import annotations

from ai.base import AIProvider, AIProviderError


class OpenAIProvider(AIProvider):
    name = "openai"
    display_name = "OpenAI"

    def _call_model(self, system_prompt: str, user_prompt: str) -> str:
        try:
            from openai import OpenAI
        except ImportError as exc:  # pragma: no cover
            raise AIProviderError("openai package is not installed.") from exc

        client = OpenAI(api_key=self.api_key, timeout=self.timeout)
        response = client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.4,
            response_format={"type": "json_object"},
            max_tokens=1200,
        )
        choice = response.choices[0]
        return choice.message.content or ""
