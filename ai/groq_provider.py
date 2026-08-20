"""
LeadPilot Nexus - Groq provider implementation (optional fourth provider).

Groq exposes an OpenAI-compatible REST API, so we can reuse the official
`openai` SDK by pointing it at Groq's base URL instead of pulling in a
separate dependency.
"""
from __future__ import annotations

from ai.base import AIProvider, AIProviderError

GROQ_BASE_URL = "https://api.groq.com/openai/v1"


class GroqProvider(AIProvider):
    name = "groq"
    display_name = "Groq"

    def _call_model(self, system_prompt: str, user_prompt: str) -> str:
        try:
            from openai import OpenAI
        except ImportError as exc:  # pragma: no cover
            raise AIProviderError("openai package is not installed.") from exc

        client = OpenAI(api_key=self.api_key, base_url=GROQ_BASE_URL, timeout=self.timeout)
        response = client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": system_prompt},
                {
                    "role": "user",
                    "content": user_prompt
                    + "\n\nRespond with a single valid JSON object and nothing else.",
                },
            ],
            temperature=0.4,
            max_tokens=1200,
        )
        choice = response.choices[0]
        return choice.message.content or ""
