import io
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import httpx
import pytest
from PIL import Image
from fastapi.testclient import TestClient

from app.main import app
from app.settings import get_settings
from app.stage4.images import perceptual_hash_jpeg, prepare_complaint_image
from app.stage7.candidates import generate_candidates
from app.stage7.hashing import hamming_hex
from tests.test_authorization import EJIPURA, rest, sign_in
from tests.test_stage4_complaints import auth, jpeg, submit

client = TestClient(app)
PASSWORD = "LocalDev-148"
NEAR = (12.945, 77.627)
NEAR_B = (12.94515, 77.627)  # ~17 m north
FAR = (12.955, 77.627)  # ~1.1 km north


def _live() -> bool:
    settings = get_settings()
    try:
        response = httpx.get(f"{settings.supabase_url.rstrip('/')}/auth/v1/health", timeout=2)
    except httpx.HTTPError:
        return False
    return response.status_code < 500 and bool(settings.database_url)


pytestmark = pytest.mark.skipif(not _live(), reason="Local Supabase is not available")


def similar_pair() -> tuple[bytes, bytes]:
    first_raw = patterned("stripes")
    second_raw = patterned("stripes_band")
    first, *_rest = prepare_complaint_image(first_raw, "image/jpeg")
    second, *_rest = prepare_complaint_image(second_raw, "image/jpeg")
    distance = hamming_hex(perceptual_hash_jpeg(first), perceptual_hash_jpeg(second))
    assert distance is not None and 0 < distance <= 8
    return first_raw, second_raw


def patterned(kind: str) -> bytes:
    image = Image.new("RGB", (96, 96), (20, 20, 20))
    pixels = image.load()
    for x in range(96):
        for y in range(96):
            if kind == "stripes":
                pixels[x, y] = (200, 40, 40) if x % 8 < 4 else (40, 40, 200)
            elif kind == "stripes_band":
                if y < 12:
                    pixels[x, y] = (10, 200, 10)
                else:
                    pixels[x, y] = (200, 40, 40) if x % 8 < 4 else (40, 40, 200)
            elif kind == "stripes_soft":
                pixels[x, y] = (208, 40, 40) if x % 8 < 4 else (40, 40, 208)
            else:
                value = (x * 17 + y * 31) % 256
                pixels[x, y] = (value, 255 - value, (x * y) % 256)
    buffer = io.BytesIO()
    image.save(buffer, format="JPEG", quality=95)
    return buffer.getvalue()


def verify(complaint_id: str) -> None:
    supervisor = auth("supervisor@swachhasetu.local")
    response = client.post(
        f"/complaints/{complaint_id}/verify",
        headers=supervisor,
        json={
            "assigned_ward_id": EJIPURA,
            "waste_stream": "dry",
            "quantity_category": "small",
            "urgency": "normal",
            "severity": "minor",
            "duration_minutes": 25,
            "team_size": 2,
            "vehicle_category": "auto_tipper",
            "requires_synchronized_arrival": True,
            "hazard_review_confirmed": False,
        },
    )
    assert response.status_code == 200, response.text


def scenario_id() -> str:
    supervisor = auth("supervisor@swachhasetu.local")
    rows = client.get("/scenarios", headers=supervisor).json()
    if rows:
        return rows[0]["id"]
    made = client.post(
        "/scenarios",
        headers=supervisor,
        json={"ward_id": EJIPURA, "code": f"s7-{uuid4().hex[:8]}", "scenario_date": "2026-12-09", "random_seed": 148},
    )
    assert made.status_code in {200, 201}, made.text
    ident = made.json()["id"]
    client.post(f"/scenarios/{ident}/generate", headers=supervisor)
    return ident


def candidates_for(complaint_id: str) -> list[dict]:
    generate_candidates(complaint_id)
    supervisor = auth("supervisor@swachhasetu.local")
    response = client.get(f"/complaints/{complaint_id}/duplicates", headers=supervisor)
    assert response.status_code == 200, response.text
    return response.json()["candidates"]


def test_a_nearby_identical_hash() -> None:
    photo = jpeg(80)
    first = submit("citizen@swachhasetu.local", lat=NEAR[0], lng=NEAR[1], photo=photo)
    second = submit("citizen.b@swachhasetu.local", lat=NEAR_B[0], lng=NEAR_B[1], photo=photo)
    assert first.status_code == 200 and second.status_code == 200
    rows = candidates_for(first.json()["id"])
    match = next(item for item in rows if item["other_complaint_id"] == second.json()["id"])
    assert match["exact_sha256"] is True
    assert "nearby" in match["reason_codes"]
    assert "exact_sha256" in match["reason_codes"]
    assert match["distance_m"] is not None and match["distance_m"] < 75


def test_b_nearby_similar_images() -> None:
    left_photo, right_photo = similar_pair()
    first = submit("citizen@swachhasetu.local", lat=NEAR[0], lng=NEAR[1], photo=left_photo)
    second = submit("citizen.b@swachhasetu.local", lat=NEAR_B[0], lng=NEAR_B[1], photo=right_photo)
    assert first.status_code == 200 and second.status_code == 200
    rows = candidates_for(first.json()["id"])
    match = next(item for item in rows if item["other_complaint_id"] == second.json()["id"])
    assert "perceptual_similar" in match["reason_codes"]
    assert match["perceptual_hamming"] is not None
    assert match["perceptual_hamming"] <= 8


def test_c_nearby_different_images_are_reviewable() -> None:
    first = submit("citizen@swachhasetu.local", lat=NEAR[0], lng=NEAR[1], photo=patterned("stripes"))
    second = submit("citizen.b@swachhasetu.local", lat=NEAR_B[0], lng=NEAR_B[1], photo=patterned("noise"))
    rows = candidates_for(first.json()["id"])
    match = next(item for item in rows if item["other_complaint_id"] == second.json()["id"])
    assert "nearby" in match["reason_codes"]
    assert match["exact_sha256"] is False
    assert "perceptual_similar" not in match["reason_codes"]


def test_d_distant_identical_image_is_conflicting_evidence() -> None:
    photo = jpeg(72)
    first = submit("citizen@swachhasetu.local", lat=NEAR[0], lng=NEAR[1], photo=photo)
    second = submit("citizen.b@swachhasetu.local", lat=FAR[0], lng=FAR[1], photo=photo)
    rows = candidates_for(first.json()["id"])
    match = next(item for item in rows if item["other_complaint_id"] == second.json()["id"])
    assert match["exact_sha256"] is True
    assert "distant_identical_image" in match["reason_codes"]
    assert match["distance_m"] is not None and match["distance_m"] > 75


def test_e_near_resolved_is_labelled() -> None:
    first = submit("citizen@swachhasetu.local", lat=NEAR[0], lng=NEAR[1], photo=jpeg(60))
    assert first.status_code == 200
    complaint_id = first.json()["id"]
    verify(complaint_id)
    supervisor = auth("supervisor@swachhasetu.local")
    task = client.post(
        f"/complaints/{complaint_id}/cleanup-task",
        headers=supervisor,
        json={"scenario_id": scenario_id()},
    )
    assert task.status_code == 200, task.text
    uploaded = client.post(
        f"/cleanup-tasks/{task.json()['cleanup_task_id']}/evidence",
        headers=supervisor,
        files={"photograph": ("done.jpg", jpeg(48), "image/jpeg")},
    )
    assert uploaded.status_code == 200, uploaded.text
    accepted = client.post(f"/cleanup-evidence/{uploaded.json()['id']}/accept", headers=supervisor)
    assert accepted.status_code == 200, accepted.text
    second = submit("citizen.b@swachhasetu.local", lat=NEAR_B[0], lng=NEAR_B[1], photo=patterned("noise"))
    rows = candidates_for(second.json()["id"])
    match = next(item for item in rows if item["other_complaint_id"] == complaint_id)
    assert "near_resolved" in match["reason_codes"]


def test_f_g_confirm_and_reject() -> None:
    photo = jpeg(68)
    left = submit("citizen@swachhasetu.local", lat=NEAR[0], lng=NEAR[1], photo=photo)
    right = submit("citizen.b@swachhasetu.local", lat=NEAR_B[0], lng=NEAR_B[1], photo=photo)
    other = submit("citizen@swachhasetu.local", lat=NEAR[0], lng=NEAR[1], photo=patterned("noise"))
    left_id = left.json()["id"]
    right_id = right.json()["id"]
    noise_id = other.json()["id"]
    generate_candidates(left_id)
    generate_candidates(noise_id)
    supervisor = auth("supervisor@swachhasetu.local")
    pair = next(item for item in candidates_for(left_id) if item["other_complaint_id"] == right_id)
    confirmed = client.post(
        f"/complaints/{left_id}/duplicates/{pair['id']}/confirm",
        headers=supervisor,
        json={"primary_complaint_id": left_id},
    )
    assert confirmed.status_code == 200, confirmed.text
    assert confirmed.json()["duplicate_confirmed"] is True
    linked = client.get(f"/complaints/{right_id}", headers=auth("citizen.b@swachhasetu.local"))
    assert linked.json()["status"] == "linked"
    assert "photographs are not shown" in linked.json()["status_label"]
    noise_pair = next(item for item in candidates_for(left_id) if item["other_complaint_id"] == noise_id)
    rejected = client.post(
        f"/complaints/{left_id}/duplicates/{noise_pair['id']}/reject",
        headers=supervisor,
        json={"note": "Different simulated piles."},
    )
    assert rejected.status_code == 200, rejected.text
    again = client.get(f"/complaints/{left_id}/duplicates", headers=supervisor).json()["candidates"]
    assert next(item for item in again if item["id"] == noise_pair["id"])["status"] == "dismissed"


def test_h_one_cleanup_task_for_confirmed_pair() -> None:
    photo = jpeg(70)
    primary = submit("citizen@swachhasetu.local", lat=NEAR[0], lng=NEAR[1], photo=photo)
    member = submit("citizen.b@swachhasetu.local", lat=NEAR_B[0], lng=NEAR_B[1], photo=photo)
    primary_id = primary.json()["id"]
    member_id = member.json()["id"]
    verify(primary_id)
    supervisor = auth("supervisor@swachhasetu.local")
    created = client.post(
        f"/complaints/{primary_id}/cleanup-task",
        headers=supervisor,
        json={"scenario_id": scenario_id()},
    )
    assert created.status_code == 200, created.text
    pair = next(item for item in candidates_for(primary_id) if item["other_complaint_id"] == member_id)
    confirmed = client.post(
        f"/complaints/{primary_id}/duplicates/{pair['id']}/confirm",
        headers=supervisor,
        json={"primary_complaint_id": primary_id},
    )
    assert confirmed.status_code == 200, confirmed.text
    primary_row = client.get(f"/complaints/{primary_id}", headers=supervisor).json()
    member_row = client.get(f"/complaints/{member_id}", headers=supervisor).json()
    assert primary_row["cleanup_task_id"] == member_row["cleanup_task_id"]
    assert member_row["status"] == "linked"
    assert primary_row["incident_id"] == member_row["incident_id"]


def test_i_confirm_is_idempotent_and_concurrent_safe() -> None:
    photo = jpeg(66)
    left = submit("citizen@swachhasetu.local", lat=NEAR[0], lng=NEAR[1], photo=photo)
    right = submit("citizen.b@swachhasetu.local", lat=NEAR_B[0], lng=NEAR_B[1], photo=photo)
    left_id = left.json()["id"]
    pair = next(item for item in candidates_for(left_id) if item["other_complaint_id"] == right.json()["id"])
    supervisor = auth("supervisor@swachhasetu.local")

    def confirm() -> int:
        return client.post(
            f"/complaints/{left_id}/duplicates/{pair['id']}/confirm",
            headers=supervisor,
            json={"primary_complaint_id": left_id},
        ).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        codes = list(pool.map(lambda _: confirm(), range(2)))
    assert codes.count(200) == 2 or (200 in codes and 409 in codes)
    third = confirm()
    assert third == 200
    member = client.get(f"/complaints/{right.json()['id']}", headers=supervisor).json()
    assert member["status"] == "linked"
    listed = client.get(f"/complaints/{left_id}/duplicates", headers=supervisor).json()["candidates"]
    confirmed = [item for item in listed if item["id"] == pair["id"] and item["status"] == "confirmed"]
    assert len(confirmed) == 1


def test_j_privacy_and_ward_and_direct_access() -> None:
    photo = jpeg(64)
    first = submit("citizen@swachhasetu.local", lat=NEAR[0], lng=NEAR[1], photo=photo)
    second = submit("citizen.b@swachhasetu.local", lat=NEAR_B[0], lng=NEAR_B[1], photo=photo)
    first_id = first.json()["id"]
    second_id = second.json()["id"]
    pair = next(item for item in candidates_for(first_id) if item["other_complaint_id"] == second_id)
    citizen = auth("citizen@swachhasetu.local")
    denied = client.post(
        f"/complaints/{first_id}/duplicates/{pair['id']}/confirm",
        headers=citizen,
        json={"primary_complaint_id": first_id},
    )
    assert denied.status_code == 403
    other_photo = client.get(f"/complaints/{second_id}/photograph", headers=citizen)
    assert other_photo.status_code in {403, 404}
    worker = client.get(f"/complaints/{first_id}/duplicates", headers=auth("worker@swachhasetu.local"))
    assert worker.status_code == 403
    foreign = client.get(f"/complaints/{first_id}/duplicates", headers=auth("supervisor.b@swachhasetu.local"))
    assert foreign.status_code in {403, 404}
    token = sign_in("citizen@swachhasetu.local")
    rpc = rest(token, "rpc/confirm_complaint_duplicate", "POST", {"target_candidate": pair["id"], "keep_complaint": first_id})
    assert rpc.status_code in {400, 401, 403, 404}
    incidents = rest(token, "waste_incidents")
    assert incidents.status_code in {200, 401, 403}
    if incidents.status_code == 200:
        assert incidents.json() == [] or all(
            str(row.get("primary_complaint_id")) not in {second_id} for row in incidents.json()
        )
    settings = get_settings()
    anon = httpx.post(
        f"{settings.supabase_url.rstrip('/')}/rest/v1/rpc/confirm_complaint_duplicate",
        headers={"apikey": settings.supabase_anon_key, "Content-Type": "application/json"},
        json={"target_candidate": pair["id"], "keep_complaint": first_id},
        timeout=10,
    )
    assert anon.status_code >= 400


def test_k_duplicate_does_not_double_demand_or_stale_fingerprint() -> None:
    from app.stage2.db import connection_privileged

    photo = jpeg(62)
    primary = submit("citizen@swachhasetu.local", lat=NEAR[0], lng=NEAR[1], photo=photo)
    member = submit("citizen.b@swachhasetu.local", lat=NEAR_B[0], lng=NEAR_B[1], photo=photo)
    primary_id = primary.json()["id"]
    verify(primary_id)
    supervisor = auth("supervisor@swachhasetu.local")
    ident = scenario_id()
    created = client.post(f"/complaints/{primary_id}/cleanup-task", headers=supervisor, json={"scenario_id": ident})
    assert created.status_code == 200, created.text
    with connection_privileged() as connection:
        before = connection.execute("select public.scenario_input_fingerprint_internal(%s) as hash", (ident,)).fetchone()["hash"]
    pair = next(item for item in candidates_for(primary_id) if item["other_complaint_id"] == member.json()["id"])
    confirmed = client.post(
        f"/complaints/{primary_id}/duplicates/{pair['id']}/confirm",
        headers=supervisor,
        json={"primary_complaint_id": primary_id},
    )
    assert confirmed.status_code == 200, confirmed.text
    with connection_privileged() as connection:
        after = connection.execute("select public.scenario_input_fingerprint_internal(%s) as hash", (ident,)).fetchone()["hash"]
        tasks = connection.execute(
            "select count(*) as n from public.collection_tasks where source_complaint_id in (%s, %s)",
            (primary_id, member.json()["id"]),
        ).fetchone()["n"]
    assert before == after
    assert int(tasks) == 1


def test_l_two_existing_tasks_are_not_silently_merged() -> None:
    left = submit("citizen@swachhasetu.local", lat=NEAR[0], lng=NEAR[1], photo=patterned("stripes"))
    right = submit("citizen.b@swachhasetu.local", lat=NEAR_B[0], lng=NEAR_B[1], photo=patterned("noise"))
    left_id = left.json()["id"]
    right_id = right.json()["id"]
    verify(left_id)
    verify(right_id)
    supervisor = auth("supervisor@swachhasetu.local")
    ident = scenario_id()
    first = client.post(f"/complaints/{left_id}/cleanup-task", headers=supervisor, json={"scenario_id": ident})
    second = client.post(f"/complaints/{right_id}/cleanup-task", headers=supervisor, json={"scenario_id": ident})
    assert first.status_code == 200 and second.status_code == 200
    assert first.json()["cleanup_task_id"] != second.json()["cleanup_task_id"]
    pair = next(item for item in candidates_for(left_id) if item["other_complaint_id"] == right_id)
    conflict = client.post(
        f"/complaints/{left_id}/duplicates/{pair['id']}/confirm",
        headers=supervisor,
        json={"primary_complaint_id": left_id},
    )
    assert conflict.status_code == 409
    assert "Stage 6" in conflict.json()["detail"]
    left_row = client.get(f"/complaints/{left_id}", headers=supervisor).json()
    right_row = client.get(f"/complaints/{right_id}", headers=supervisor).json()
    assert left_row["cleanup_task_id"] != right_row["cleanup_task_id"]
    assert left_row["status"] == "cleanup_task_created"
    assert right_row["status"] == "cleanup_task_created"


def test_time_and_distance_boundaries() -> None:
    from app.stage2.db import connection_privileged

    inner = submit("citizen@swachhasetu.local", lat=NEAR[0], lng=NEAR[1], photo=jpeg(50))
    just_out = submit(
        "citizen.b@swachhasetu.local",
        lat=NEAR[0] + (90 / 111_320),
        lng=NEAR[1],
        photo=patterned("noise"),
    )
    generate_candidates(inner.json()["id"])
    supervisor = auth("supervisor@swachhasetu.local")
    rows = client.get(f"/complaints/{inner.json()['id']}/duplicates", headers=supervisor).json()["candidates"]
    spatial = [item for item in rows if item["other_complaint_id"] == just_out.json()["id"] and "nearby" in item["reason_codes"]]
    assert spatial == []
    old = submit("citizen@swachhasetu.local", lat=NEAR[0], lng=NEAR[1], photo=patterned("stripes"))
    with connection_privileged() as connection:
        connection.execute("alter table public.complaints disable trigger complaints_guard")
        connection.execute(
            "update public.complaints set submitted_at = now() - interval '49 hours' where id = %s",
            (old.json()["id"],),
        )
        connection.execute("alter table public.complaints enable trigger complaints_guard")
    recent = submit("citizen.b@swachhasetu.local", lat=NEAR_B[0], lng=NEAR_B[1], photo=patterned("noise"))
    generate_candidates(recent.json()["id"])
    later = client.get(f"/complaints/{recent.json()['id']}/duplicates", headers=supervisor).json()["candidates"]
    timed = [item for item in later if item["other_complaint_id"] == old.json()["id"] and "within_time_window" in item["reason_codes"]]
    assert timed == []
