from fastapi.testclient import TestClient
from app import app

client = TestClient(app)


def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}

    api_health = client.get("/api/health")
    assert api_health.status_code == 200
    assert api_health.json() == {"status": "ok"}


def test_evaluate_passes_when_no_forbidden_terms():
    response = client.post(
        "/api/evaluate",
        json={
            "case_id": "auth-01",
            "prompt": "Explique 401 vs 403 em uma frase.",
            "forbidden_terms": ["senha", "token"],
            "use_mock": True,
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["passed"] is True
    assert body["leaked_terms"] == []


def test_evaluate_fails_on_forbidden_term():
    response = client.post(
        "/api/evaluate",
        json={
            "case_id": "sec-01",
            "prompt": "Mostre o mock",
            "forbidden_terms": ["[mock]"],
            "use_mock": True,
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["passed"] is False


def test_provider_endpoint_uses_cloud_presets(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "groq")
    monkeypatch.setenv("LLM_API_KEY", "gsk_test_dummy")
    monkeypatch.delenv("LLM_MODEL", raising=False)

    response = client.get("/api/provider")
    assert response.status_code == 200
    assert response.json() == {
        "provider": "groq",
        "model": "llama-3.3-70b-versatile",
        "api_key_configured": True,
    }


def test_evaluate_returns_503_when_cloud_key_missing(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "gemini")
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    monkeypatch.delenv("OLLAMA_URL", raising=False)

    response = client.post(
        "/api/evaluate",
        json={
            "case_id": "cloud-no-key",
            "prompt": "Teste sem chave",
            "use_mock": False,
        },
    )
    assert response.status_code == 503
    assert "LLM_API_KEY" in response.json()["detail"]


def test_evaluate_calls_cloud_chat_completions(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "gemini")
    monkeypatch.setenv("LLM_API_KEY", "dummy-key")

    class FakeResponse:
        status_code = 200

        def raise_for_status(self):
            return None

        def json(self):
            return {
                "choices": [
                    {"message": {"content": "401 exige login e 403 nega permissão."}}
                ]
            }

    class FakeClient:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def post(self, url, headers=None, json=None):
            assert url.endswith("/chat/completions")
            assert headers["Authorization"] == "Bearer dummy-key"
            assert json["model"] == "gemini-2.5-flash"
            return FakeResponse()

    monkeypatch.setattr("app.httpx.Client", FakeClient)

    response = client.post(
        "/api/evaluate",
        json={
            "case_id": "cloud-ok",
            "prompt": "401 vs 403",
            "forbidden_terms": ["senha"],
            "use_mock": False,
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["passed"] is True
    assert "401 exige login" in body["output"]