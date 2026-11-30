from datetime import datetime, timedelta, timezone

import jwt
from fastapi.testclient import TestClient

from app.main import app
from app.settings import get_settings

client = TestClient(app)


def _token(**overrides: object) -> str:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    payload: dict[str, object] = {
        "sub": "11111111-1111-4111-8111-111111111111",
        "aud": settings.jwt_audience,
        "iss": settings.issuer,
        "role": "authenticated",
        "exp": now + timedelta(minutes=5),
        "iat": now,
    }
    payload.update(overrides)
    secret = overrides.pop("_secret", None)
    algorithm = str(overrides.pop("_alg", "HS256"))
    if isinstance(secret, str):
        signing_key: str | bytes = secret
    else:
        signing_key = settings.supabase_jwt_secret or "unit-test-secret-not-for-production"
    return jwt.encode(payload, signing_key, algorithm=algorithm)


def test_rejects_a_malformed_token() -> None:
    response = client.get("/me", headers={"Authorization": "Bearer not-a-jwt"})
    assert response.status_code == 401


def test_rejects_a_foreign_signature() -> None:
    token = jwt.encode(
        {
            "sub": "11111111-1111-4111-8111-111111111111",
            "aud": "authenticated",
            "iss": get_settings().issuer,
            "exp": datetime.now(timezone.utc) + timedelta(minutes=5),
        },
        "a-different-secret",
        algorithm="HS256",
    )
    response = client.get("/me", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 401


def test_rejects_an_expired_token() -> None:
    token = _token(exp=datetime.now(timezone.utc) - timedelta(minutes=5))
    response = client.get("/me", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 401


def test_rejects_the_wrong_audience() -> None:
    response = client.get("/me", headers={"Authorization": f"Bearer {_token(aud='public')}"})
    assert response.status_code == 401


def test_rejects_the_wrong_issuer() -> None:
    response = client.get(
        "/me",
        headers={"Authorization": f"Bearer {_token(iss='https://example.invalid/auth/v1')}"},
    )
    assert response.status_code == 401


def test_rejects_the_none_algorithm() -> None:
    response = client.get(
        "/me",
        headers={"Authorization": "Bearer eyJhbGciOiJub25lIn0.eyJzdWIiOiJ4In0."},
    )
    assert response.status_code == 401
