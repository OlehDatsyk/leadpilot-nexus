"""LeadPilot Nexus - Google Gemini provider implementation."""
from __future__ import annotations

from ai.base import AIProvider, AIProviderError


class GeminiProvider(AIProvider):
    name = "gemini"
    display_name = "Google Gemini"

    def _call_model(self, system_prompt: str, user_prompt: str) -> str:
        try:
            from google import genai
            from google.genai import types
        except ImportError as exc:  # pragma: no cover
            raise AIProviderError("google-genai package is not installed.") from exc

        client = genai.Client(api_key=self.api_key)
        response = client.models.generate_content(
            model=self.model,
            contents=user_prompt,
            config=types.GenerateContentConfig(
                system_instruction=system_prompt,
                temperature=0.4,
                max_output_tokens=1200,
                response_mime_type="application/json",
            ),
        )
        return response.text or ""
