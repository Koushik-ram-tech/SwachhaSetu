import json
from uuid import uuid4

import httpx
import psycopg
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.settings import get_settings

client = TestClient(app)

EJIPURA = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa1"
FIXTURE = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa2"
CITIZEN = "11111111-1111-4111-8111-111111111111"
CITIZEN_B = "11111111-1111-4111-8111-111111111112"
SUPERVISOR = "22222222-2222-4222-8222-222222222222"
SUPERVISOR_B = "22222222-2222-4222-8222-222222222223"
PASSWORD = "LocalDev-148"


def _live() -> bool:
    settings = get_settings()
    try:
        response = httpx.get(f"{settings.supabase_url.rstrip('/')}/auth/v1/health", timeout=2)
    except httpx.HTTPError:
        return False
    return response.status_code < 500


pytestmark = pytest.mark.skipif(not _live(), reason="Local Supabase is not running")


def sign_in(email: str) -> str:
    settings = get_settings()
    response = httpx.post(
        f"{settings.supabase_url.rstrip('/')}/auth/v1/token?grant_type=password",
        headers={"apikey": settings.supabase_anon_key, "Content-Type": "application/json"},
        json={"email": email, "password": PASSWORD},
        timeout=10,
    )
    assert response.status_code == 200, response.text
    token = response.json().get("access_token")
    assert isinstance(token, str) and token
    return token


def rest(token: str, path: str, method: str = "GET", body: dict[str, object] | None = None) -> httpx.Response:
    settings = get_settings()
    return httpx.request(
        method,
        f"{settings.supabase_url.rstrip('/')}/rest/v1/{path}",
        headers={
            "Authorization": f"Bearer {token}",
            "apikey": settings.supabase_anon_key,
            "Content-Type": "application/json",
            "Prefer": "return=representation",
        },
        json=body,
        timeout=10,
    )


def test_seeded_roles_and_ward_boundaries() -> None:
    citizen = sign_in("citizen@swachhasetu.local")
    supervisor = sign_in("supervisor@swachhasetu.local")
    other = sign_in("supervisor.b@swachhasetu.local")
    worker = sign_in("worker@swachhasetu.local")
    driver = sign_in("driver@swachhasetu.local")
    admin = sign_in("administrator@swachhasetu.local")

    me = client.get("/me", headers={"Authorization": f"Bearer {citizen}"})
    assert me.status_code == 200
    payload = me.json()
    assert payload["roles"] == ["citizen"]
    assert "token" not in payload
    assert payload["ward_ids"] == [EJIPURA]

    denied = client.get(
        "/authorization/supervisor-probe",
        headers={"Authorization": f"Bearer {citizen}"},
    )
    assert denied.status_code == 403

    allowed = client.get(
        "/authorization/supervisor-probe",
        headers={"Authorization": f"Bearer {supervisor}"},
    )
    assert allowed.status_code == 200

    own_ward = client.get(f"/wards/{EJIPURA}", headers={"Authorization": f"Bearer {supervisor}"})
    assert own_ward.status_code == 200
    assert own_ward.json()["name"] == "Ejipura"
    assert own_ward.json()["geometry_type"] == "none"

    foreign_ward = client.get(f"/wards/{FIXTURE}", headers={"Authorization": f"Bearer {supervisor}"})
    assert foreign_ward.status_code == 403

    fixture_ward = client.get(f"/wards/{FIXTURE}", headers={"Authorization": f"Bearer {other}"})
    assert fixture_ward.status_code == 200

    for token in (worker, driver):
        assert client.get(f"/wards/{EJIPURA}", headers={"Authorization": f"Bearer {token}"}).status_code == 200
        assert client.get(f"/wards/{FIXTURE}", headers={"Authorization": f"Bearer {token}"}).status_code == 403

    assert client.get(f"/wards/{FIXTURE}", headers={"Authorization": f"Bearer {admin}"}).status_code == 200
    admin_me = client.get("/me", headers={"Authorization": f"Bearer {admin}"}).json()
    assert admin_me["roles"] == ["administrator"]


def test_profile_visibility_and_role_escalation() -> None:
    citizen = sign_in("citizen@swachhasetu.local")
    other_profile = rest(citizen, f"profiles?id=eq.{CITIZEN_B}&select=id")
    assert other_profile.status_code == 200
    assert other_profile.json() == []

    renamed = rest(
        citizen,
        f"profiles?id=eq.{CITIZEN}",
        "PATCH",
        {"display_name": "Dev Citizen"},
    )
    assert renamed.status_code == 200
    assert renamed.json()[0]["display_name"] == "Dev Citizen"

    blocked = rest(
        citizen,
        f"profiles?id=eq.{CITIZEN_B}",
        "PATCH",
        {"display_name": "Taken"},
    )
    assert blocked.status_code == 200
    assert blocked.json() == []

    role_insert = rest(
        citizen,
        "user_roles",
        "POST",
        {"user_id": CITIZEN, "role_id": 5},
    )
    assert role_insert.status_code in {401, 403, 404}

    settings = get_settings()
    email = f"stage1-{uuid4().hex[:8]}@swachhasetu.local"
    signup = httpx.post(
        f"{settings.supabase_url.rstrip('/')}/auth/v1/signup",
        headers={"apikey": settings.supabase_anon_key, "Content-Type": "application/json"},
        json={
            "email": email,
            "password": PASSWORD,
            "data": {"display_name": "Escalation Attempt", "role": "administrator"},
        },
        timeout=10,
    )
    assert signup.status_code == 200, signup.text
    token = signup.json()["access_token"]
    roles = rest(token, "user_roles?select=roles(name)")
    assert roles.status_code == 200
    names = [row["roles"]["name"] for row in roles.json()]
    assert names == ["citizen"]


def _as_user(connection: psycopg.Connection, user_id: str) -> None:
    claims = json.dumps({"sub": user_id, "role": "authenticated"})
    connection.execute("set role authenticated")
    connection.execute("select set_config('request.jwt.claim.sub', %s, false)", (user_id,))
    connection.execute("select set_config('request.jwt.claim.role', 'authenticated', false)")
    connection.execute("select set_config('request.jwt.claims', %s, false)", (claims,))


def test_row_level_security_as_authenticated_role() -> None:
    database_url = get_settings().database_url
    if not database_url:
        pytest.skip("DATABASE_URL is not configured")

    with psycopg.connect(database_url, autocommit=True) as connection:
        version = connection.execute("select postgis_full_version()").fetchone()
        assert version is not None
        assert "POSTGIS" in version[0]

        geometry = connection.execute(
            "select geometry_type, geom is null from public.wards where id = %s",
            (EJIPURA,),
        ).fetchone()
        assert geometry == ("none", True)

        _as_user(connection, CITIZEN)
        hidden = connection.execute(
            "select id::text from public.profiles where id = %s",
            (SUPERVISOR,),
        ).fetchall()
        assert hidden == []

        own = connection.execute(
            "select display_name from public.profiles where id = %s",
            (CITIZEN,),
        ).fetchone()
        assert own is not None

        with pytest.raises(psycopg.Error):
            connection.execute(
                "insert into public.user_roles (user_id, role_id) values (%s, 5)",
                (CITIZEN,),
            )

        connection.execute("reset role")
        _as_user(connection, SUPERVISOR)
        visible = connection.execute("select name from public.wards order by name").fetchall()
        assert visible == [("Ejipura",)]

        connection.execute("reset role")
        _as_user(connection, SUPERVISOR_B)
        other = connection.execute("select name from public.wards").fetchall()
        assert other == [("Stage 1 cross-ward fixture",)]

        connection.execute("reset role")
        _as_user(connection, "55555555-5555-4555-8555-555555555555")
        both = connection.execute("select count(*) from public.wards").fetchone()
        assert both == (2,)
        logs = connection.execute("select count(*) from public.audit_logs").fetchone()
        assert logs is not None and logs[0] >= 1

        connection.execute("reset role")
        _as_user(connection, CITIZEN)
        citizen_logs = connection.execute("select count(*) from public.audit_logs").fetchone()
        assert citizen_logs == (0,)
