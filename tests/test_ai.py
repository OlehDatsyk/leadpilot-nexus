"""
LeadPilot Nexus - AI provider routing & failover tests.

No real API keys are required: the provider classes are monkeypatched so
tests exercise the router's failover logic deterministically and quickly.
"""
from ai.base import AIProvider, AIProviderError, AIResponse
from ai.router import AIRouter


class FakeProvider(AIProvider):
    """A test double that can be configured to succeed or fail on demand."""

    def __init__(self, name, display_name, should_fail=False, configured=True, response_data=None):
        super().__init__(api_key="fake-key" if configured else "", model="fake-model")
        self.name = name
        self.display_name = display_name
        self._should_fail = should_fail
        self._response_data = response_data or {"summary": "ok"}

    def _call_model(self, system_prompt: str, user_prompt: str) -> str:
        if self._should_fail:
            raise AIProviderError(f"{self.display_name} simulated failure")
        import json

        return json.dumps(self._response_data)


def _router_with(providers: dict) -> AIRouter:
    router = AIRouter.__new__(AIRouter)  # bypass __init__'s env-based construction
    router._providers = providers
    router.priority = list(providers.keys())
    return router


def test_ai_providers_endpoint_returns_status(client):
    response = client.get("/api/ai/providers")
    assert response.status_code == 200
    body = response.json()
    names = {p["name"] for p in body["providers"]}
    assert {"openai", "anthropic", "gemini", "groq"}.issubset(names)
    assert "priority_order" in body


def test_router_succeeds_with_first_configured_provider():
    router = _router_with({
        "openai": FakeProvider("openai", "OpenAI", should_fail=False),
        "anthropic": FakeProvider("anthropic", "Anthropic Claude", should_fail=False),
    })
    result = router.run("system", "user", preferred="auto")
    assert result.success is True
    assert result.provider_used == "openai"


def test_router_fails_over_to_next_provider():
    router = _router_with({
        "openai": FakeProvider("openai", "OpenAI", should_fail=True),
        "anthropic": FakeProvider("anthropic", "Anthropic Claude", should_fail=False),
        "gemini": FakeProvider("gemini", "Google Gemini", should_fail=False),
    })
    result = router.run("system", "user", preferred="auto")
    assert result.success is True
    assert result.provider_used == "anthropic"
    assert result.attempts[0]["provider"] == "openai"
    assert result.attempts[0]["status"] == "failed"


def test_router_skips_unconfigured_providers():
    router = _router_with({
        "openai": FakeProvider("openai", "OpenAI", configured=False),
        "gemini": FakeProvider("gemini", "Google Gemini", should_fail=False),
    })
    result = router.run("system", "user", preferred="auto")
    assert result.success is True
    assert result.provider_used == "gemini"
    assert result.attempts[0]["status"] == "skipped"


def test_router_returns_friendly_error_when_all_fail():
    router = _router_with({
        "openai": FakeProvider("openai", "OpenAI", should_fail=True),
        "anthropic": FakeProvider("anthropic", "Anthropic Claude", should_fail=True),
    })
    result = router.run("system", "user", preferred="auto")
    assert result.success is False
    assert "unavailable" in result.error.lower()


def test_router_returns_friendly_error_when_nothing_configured():
    router = _router_with({
        "openai": FakeProvider("openai", "OpenAI", configured=False),
    })
    result = router.run("system", "user", preferred="auto")
    assert result.success is False
    assert "not configured" in result.error.lower()


def test_ai_action_without_keys_returns_clean_error(client):
    lead = client.post("/api/leads", json={"first_name": "NoKey", "company": "Test Co"}).json()
    response = client.post(f"/api/leads/{lead['id']}/analyse", json={"provider": "auto"})
    assert response.status_code == 200
    body = response.json()
    assert body["success"] is False
    assert body["error"]
