"""LeadPilot Nexus - Anthropic Claude provider implementation."""
from __future__ import annotations

from ai.base import AIProvider, AIProviderError


class AnthropicProvider(AIProvider):
    name = "anthropic"
    display_name = "Anthropic Claude"

    def _call_model(self, system_prompt: str, user_prompt: str) -> str:
        try:
            import anthropic
        except ImportError as exc:  # pragma: no cover
            raise AIProviderError("anthropic package is not installed.") from exc

        client = anthropic.Anthropic(api_key=self.api_key, timeout=self.timeout)
        response = client.messages.create(
            model=self.model,
            max_tokens=1200,
            temperature=0.4,
            system=system_prompt
            + "\nAlways respond with a single valid JSON object and nothing else.",
            messages=[{"role": "user", "content": user_prompt}],
        )
        parts = []
        for block in response.content:
            text = getattr(block, "text", None)
            if text:
                parts.append(text)
        return "\n".join(parts)
