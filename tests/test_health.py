from fastapi.testclient import TestClient
from openai import OpenAIError

from backend.main import app, llm, LLM_MODEL

client = TestClient(app)


def test_health(monkeypatch):
    assert client.get("/api/health").json() == {"status": "ok"}
    monkeypatch.setattr(llm, "model_available", lambda: True)
    assert client.get("/api/health/llm").json() == {"status": "ok", "model": LLM_MODEL}
    monkeypatch.setattr(llm, "model_available", lambda: False)
    assert client.get("/api/health/llm").status_code == 503


def test_offline(monkeypatch):
    def offline():
        raise OpenAIError("offline")

    monkeypatch.setattr(llm, "model_available", offline)
    assert client.get("/api/health/llm").status_code == 503
