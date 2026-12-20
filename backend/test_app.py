from fastapi.testclient import TestClient
from app import app

client = TestClient(app)


def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    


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