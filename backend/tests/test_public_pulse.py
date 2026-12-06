"""The homepage's live numbers: public, counts only, no personal data."""

from fastapi.testclient import TestClient

from app.main import app

EXPECTED = {"reports", "cleaned", "cleaned_this_week", "cleanups_underway", "crew_on_duty", "vehicles_ready"}


def test_public_pulse_needs_no_sign_in_and_returns_only_counts():
    response = TestClient(app).get("/public/pulse")
    assert response.status_code == 200
    body = response.json()
    assert set(body) == EXPECTED
    assert all(isinstance(value, int) and value >= 0 for value in body.values())
    assert body["cleaned"] <= body["reports"]
