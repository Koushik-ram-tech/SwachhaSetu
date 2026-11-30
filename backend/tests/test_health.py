from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_is_public() -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "swachhasetu-api"}


def test_me_requires_a_token() -> None:
    response = client.get("/me")
    assert response.status_code == 401
