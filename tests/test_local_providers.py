from __future__ import annotations

from voice_agent.cli import ping_provider
from voice_agent.config import load_config


def test_ollama_ping_uses_configured_local_endpoint(base_env, monkeypatch):
    cfg = load_config(
        {
            **base_env,
            "LLM_PROVIDER": "ollama",
            "LLM_BASE_URL": "http://localhost:11434/v1",
        }
    )

    class Response:
        status_code = 200

    def fake_get(url, timeout):
        assert url == "http://localhost:11434/v1/models"
        assert timeout == 5
        return Response()

    monkeypatch.setattr("httpx.get", fake_get)

    assert ping_provider(cfg, "ollama") == (True, "Ollama local API sẵn sàng")
