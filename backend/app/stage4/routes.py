from __future__ import annotations

import uuid
from datetime import date, datetime, time
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.responses import Response
from psycopg.errors import IntegrityError, UniqueViolation
from pydantic import BaseModel, Field

from app.settings import Settings, get_settings
from app.stage4.images import MAX_BYTES
from app.stage2.db import DatabaseUnavailable, connection_as
from app.stage2.extract import WARD_ID
from app.stage3.graph import EXTENT
from app.stage4.images import ImageRejected, prepare_complaint_image
from app.stage4.storage import StorageUnavailable, delete_photograph, download_photograph, upload_photograph

router = APIRouter()
ZONE = ZoneInfo("Asia/Kolkata")
HAZARDOUS = {"special_care", "uncertain", "construction_demolition"}
CITIZEN_STATUSES = {
    "submitted": "Received. A supervisor has not reviewed it yet.",
    "under_review": "A supervisor is reviewing this report.",
    "needs_clarification": "More information was requested.",
    "verified": "A supervisor confirmed this report. Cleanup has not been scheduled yet.",
    "rejected": "This report was not accepted for a cleanup task.",
    "cleanup_task_created": "A verified cleanup task was recorded for a later planning stage.",
}


class ClarifyBody(BaseModel):
    message: str = Field(min_length=1, max_length=500)


class RejectBody(BaseModel):
    reason: str = Field(min_length=3, max_length=500)


class VerifyBody(BaseModel):
    assigned_ward_id: UUID
    waste_stream: str
    quantity_category: str
    estimated_quantity_note: str | None = Field(default=None, max_length=400)
    urgency: str
    severity: str
    accessibility: str | None = Field(default=None, max_length=400)
    duration_minutes: int = Field(ge=5, le=480)
    team_size: int = Field(ge=1, le=8)
    required_qualification: str | None = None
    vehicle_category: str | None = None
    requires_synchronized_arrival: bool = False
    safety_concerns: str | None = Field(default=None, max_length=500)
    hazard_review_confirmed: bool = False
    service_date: date | None = None
    supervisor_notes: str | None = Field(default=None, max_length=1000)
    citizen_visible_note: str | None = Field(default=None, max_length=400)


class CleanupBody(BaseModel):
    scenario_id: UUID
    estimated_quantity_kg: int | None = Field(default=None, ge=1, le=5000)


def _db(user_id: str):
    try:
        return connection_as(user_id)
    except DatabaseUnavailable as exc:
        raise HTTPException(status_code=503, detail="Operational records are unavailable.") from exc


def _extent_hit(lat: float, lng: float) -> bool:
    return EXTENT["south"] <= lat <= EXTENT["north"] and EXTENT["west"] <= lng <= EXTENT["east"]


def _staff(user: Any) -> bool:
    return "supervisor" in user.roles or "administrator" in user.roles


def _public(row: dict[str, Any], staff: bool) -> dict[str, Any]:
    payload = {
        "id": str(row["id"]),
        "reference": row["reference"],
        "status": row["status"],
        "status_label": CITIZEN_STATUSES[row["status"]],
        "description": row["description"],
        "latitude": row["latitude"],
        "longitude": row["longitude"],
        "location_source": row["location_source"],
        "in_research_extent": row["in_research_extent"],
        "location_verification": row["location_verification"],
        "location_note": (
            "This point sits inside the approximate research rectangle. That rectangle is not an official ward boundary."
            if row["in_research_extent"]
            else "This point is outside the approximate research rectangle used in this prototype."
        ),
        "context_ward_id": str(row["context_ward_id"]) if row["context_ward_id"] else None,
        "assigned_ward_id": str(row["assigned_ward_id"]) if row["assigned_ward_id"] else None,
        "submitted_at": row["submitted_at"].isoformat() if row["submitted_at"] else None,
        "updated_at": row["updated_at"].isoformat() if row["updated_at"] else None,
        "citizen_visible_note": row["citizen_visible_note"],
        "clarification_request": row["clarification_request"],
        "citizen_clarification": row["citizen_clarification"],
        "rejection_reason": row["rejection_reason"] if row["status"] == "rejected" else None,
        "cleanup_task_id": str(row["cleanup_task_id"]) if row["cleanup_task_id"] else None,
        "has_photograph": True,
    }
    if staff:
        payload.update(
            {
                "reporter_id": str(row["reporter_id"]),
                "supervisor_notes": row["supervisor_notes"],
                "waste_stream": row["waste_stream"],
                "quantity_category": row["quantity_category"],
                "estimated_quantity_note": row["estimated_quantity_note"],
                "urgency": row["urgency"],
                "severity": row["severity"],
                "accessibility": row["accessibility"],
                "duration_minutes": row["duration_minutes"],
                "team_size": row["team_size"],
                "required_qualification": row["required_qualification"],
                "vehicle_category": row["vehicle_category"],
                "requires_synchronized_arrival": row["requires_synchronized_arrival"],
                "safety_concerns": row["safety_concerns"],
                "hazard_review_confirmed": row["hazard_review_confirmed"],
                "service_earliest": row["service_earliest"].isoformat() if row["service_earliest"] else None,
                "service_latest": row["service_latest"].isoformat() if row["service_latest"] else None,
            }
        )
    return payload


def register(current_user: Any) -> None:
    @router.get("/complaints/study-area")
    def study_area(user=Depends(current_user)) -> dict[str, Any]:
        return {
            "south": EXTENT["south"],
            "west": EXTENT["west"],
            "north": EXTENT["north"],
            "east": EXTENT["east"],
            "label": EXTENT["label"],
            "source": EXTENT["source"],
            "note": "This box is an approximate research extent, not an official Ward 148 polygon.",
            "attribution": "Map tiles © OpenStreetMap contributors.",
            "pilot_ward_id": WARD_ID,
        }

    @router.get("/complaints")
    def list_complaints(
        user=Depends(current_user),
        status: str | None = Query(default=None),
        query: str | None = Query(default=None),
    ) -> list[dict[str, Any]]:
        with _db(user.id) as connection:
            sql = "select * from public.complaints"
            params: list[Any] = []
            if "citizen" in user.roles and not _staff(user):
                sql += " where reporter_id = %s"
                params.append(user.id)
            else:
                if not _staff(user):
                    raise HTTPException(status_code=403, detail="This role cannot list complaints.")
                sql += " where true"
            if status:
                sql += " and status = %s"
                params.append(status)
            if query:
                sql += " and (reference ilike %s or coalesce(description, '') ilike %s)"
                params.extend([f"%{query}%", f"%{query}%"])
            sql += " order by submitted_at desc"
            rows = connection.execute(sql, params).fetchall()
        return [_public(row, _staff(user)) for row in rows]

    @router.post("/complaints")
    async def create_complaint(
        request: Request,
        user=Depends(current_user),
        active_settings: Settings = Depends(get_settings),
        photograph: UploadFile = File(...),
        latitude: float = Form(...),
        longitude: float = Form(...),
        location_source: str = Form(...),
        idempotency_key: UUID = Form(...),
        description: str | None = Form(default=None),
    ) -> dict[str, Any]:
        if "citizen" not in user.roles:
            raise HTTPException(status_code=403, detail="Only a citizen account can submit a report.")
        if location_source not in {"device", "map"}:
            raise HTTPException(status_code=422, detail="Choose device or map location.")
        if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
            raise HTTPException(status_code=422, detail="The coordinates are not valid.")
        declared = request.headers.get("content-length")
        if declared and declared.isdigit() and int(declared) > MAX_BYTES + 262144:
            raise HTTPException(status_code=413, detail="The photograph is larger than 5 MB.")
        text = (description or "").strip() or None
        with _db(user.id) as connection:
            existing = connection.execute(
                """
                select * from public.complaints
                where reporter_id = %s and idempotency_key = %s
                """,
                (user.id, str(idempotency_key)),
            ).fetchone()
            if existing:
                return {**_public(existing, False), "duplicate_prevented": True}
            recent = connection.execute(
                """
                select count(*) as n from public.complaints
                where reporter_id = %s and submitted_at > now() - interval '24 hours'
                """,
                (user.id,),
            ).fetchone()["n"]
            if int(recent) >= active_settings.complaint_daily_limit:
                raise HTTPException(
                    status_code=429,
                    detail="You have reached the report limit for this prototype. Try again tomorrow.",
                )
        payload = await _read_capped_upload(photograph)
        try:
            body, content_type, width, height, digest = prepare_complaint_image(payload, photograph.content_type)
        except ImageRejected as exc:
            raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
        in_extent = _extent_hit(latitude, longitude)
        complaint_id = uuid.uuid4()
        image_id = uuid.uuid4()
        storage_path = f"{user.id}/{complaint_id}/{image_id}.jpg"
        day = datetime.now(ZONE).strftime("%Y%m%d")
        try:
            upload_photograph(active_settings, storage_path, body, content_type)
        except StorageUnavailable as exc:
            raise HTTPException(status_code=503, detail="Photograph storage is not configured.") from exc
        try:
            with _db(user.id) as connection:
                existing = connection.execute(
                    """
                    select * from public.complaints
                    where reporter_id = %s and idempotency_key = %s
                    """,
                    (user.id, str(idempotency_key)),
                ).fetchone()
                if existing:
                    delete_photograph(active_settings, storage_path)
                    return {**_public(existing, False), "duplicate_prevented": True}
                context = user.ward_ids[0] if user.ward_ids else None
                count = connection.execute(
                    "select count(*) as n from public.complaints where submitted_at::date = current_date"
                ).fetchone()["n"]
                reference = f"SS-{day}-{int(count) + 1:04d}-{str(complaint_id)[:4].upper()}"
                connection.execute(
                    """
                    insert into public.complaints (
                      id, reference, reporter_id, idempotency_key, description,
                      latitude, longitude, location_source, in_research_extent,
                      location_verification, context_ward_id, status
                    ) values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 'submitted')
                    """,
                    (
                        str(complaint_id),
                        reference,
                        user.id,
                        str(idempotency_key),
                        text,
                        latitude,
                        longitude,
                        location_source,
                        in_extent,
                        "citizen_selected" if in_extent else "outside_study_area",
                        context,
                    ),
                )
                connection.execute(
                    """
                    insert into public.complaint_images (
                      id, complaint_id, storage_path, content_type, byte_size, width_px, height_px, sha256, exif_stripped
                    ) values (%s, %s, %s, %s, %s, %s, %s, %s, true)
                    """,
                    (str(image_id), str(complaint_id), storage_path, content_type, len(body), width, height, digest),
                )
                row = connection.execute("select * from public.complaints where id = %s", (str(complaint_id),)).fetchone()
        except Exception:
            delete_photograph(active_settings, storage_path)
            raise
        return _public(row, False)

    @router.get("/complaints/{complaint_id}")
    def read_complaint(complaint_id: UUID, user=Depends(current_user)) -> dict[str, Any]:
        with _db(user.id) as connection:
            row = connection.execute("select * from public.complaints where id = %s", (str(complaint_id),)).fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="That complaint is not available.")
            history = connection.execute(
                """
                select from_status, to_status, reason, citizen_visible_note, created_at
                from public.complaint_status_history
                where complaint_id = %s
                order by created_at
                """,
                (str(complaint_id),),
            ).fetchall()
        payload = _public(row, _staff(user))
        payload["history"] = [
            {
                "from_status": item["from_status"],
                "to_status": item["to_status"],
                "reason": item["reason"] if _staff(user) else None,
                "citizen_visible_note": item["citizen_visible_note"],
                "created_at": item["created_at"].isoformat() if item["created_at"] else None,
                "label": CITIZEN_STATUSES.get(item["to_status"], item["to_status"]),
            }
            for item in history
        ]
        return payload

    @router.get("/complaints/{complaint_id}/photograph")
    def read_photograph(
        complaint_id: UUID,
        user=Depends(current_user),
        active_settings: Settings = Depends(get_settings),
    ) -> Response:
        with _db(user.id) as connection:
            image = connection.execute(
                """
                select image.storage_path, image.content_type
                from public.complaint_images as image
                join public.complaints as complaint on complaint.id = image.complaint_id
                where complaint.id = %s
                order by image.created_at
                limit 1
                """,
                (str(complaint_id),),
            ).fetchone()
        if not image:
            raise HTTPException(status_code=404, detail="That complaint is not available.")
        try:
            body = download_photograph(active_settings, image["storage_path"])
        except StorageUnavailable as exc:
            raise HTTPException(status_code=503, detail="Photograph storage is not configured.") from exc
        return Response(content=body, media_type=image["content_type"], headers={"Cache-Control": "private, max-age=60"})

    @router.post("/complaints/{complaint_id}/review")
    def mark_review(complaint_id: UUID, user=Depends(current_user)) -> dict[str, Any]:
        _require_staff(user)
        return _transition(user, complaint_id, "under_review", "Review started.", "A supervisor opened this report.")

    @router.post("/complaints/{complaint_id}/request-clarification")
    def request_clarification(complaint_id: UUID, body: ClarifyBody, user=Depends(current_user)) -> dict[str, Any]:
        _require_staff(user)
        return _transition(
            user,
            complaint_id,
            "needs_clarification",
            body.message,
            body.message,
            extra="clarification_request = %s",
            extra_value=body.message,
        )

    @router.post("/complaints/{complaint_id}/clarify")
    def clarify(complaint_id: UUID, body: ClarifyBody, user=Depends(current_user)) -> dict[str, Any]:
        if "citizen" not in user.roles:
            raise HTTPException(status_code=403, detail="Only the reporting citizen can add a clarification.")
        with _db(user.id) as connection:
            row = connection.execute("select * from public.complaints where id = %s", (str(complaint_id),)).fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="That complaint is not available.")
            if str(row["reporter_id"]) != user.id:
                raise HTTPException(status_code=403, detail="That complaint is not available.")
            if row["status"] != "needs_clarification":
                raise HTTPException(status_code=409, detail="A clarification is only accepted while the report needs more information.")
            connection.execute(
                "update public.complaints set citizen_clarification = %s where id = %s",
                (body.message, str(complaint_id)),
            )
            row = connection.execute("select * from public.complaints where id = %s", (str(complaint_id),)).fetchone()
        return _public(row, False)

    @router.post("/complaints/{complaint_id}/reject")
    def reject(complaint_id: UUID, body: RejectBody, user=Depends(current_user)) -> dict[str, Any]:
        _require_staff(user)
        return _transition(
            user,
            complaint_id,
            "rejected",
            body.reason,
            body.reason,
            extra="rejection_reason = %s",
            extra_value=body.reason,
        )

    @router.post("/complaints/{complaint_id}/verify")
    def verify(complaint_id: UUID, body: VerifyBody, user=Depends(current_user)) -> dict[str, Any]:
        _require_staff(user)
        if body.waste_stream in HAZARDOUS and not body.hazard_review_confirmed:
            raise HTTPException(
                status_code=422,
                detail="Uncertain or special-care waste needs an explicit supervisor hazard review.",
            )
        if body.requires_synchronized_arrival and not body.vehicle_category:
            raise HTTPException(status_code=422, detail="Synchronized cleanup needs a vehicle category.")
        if body.assigned_ward_id not in {UUID(item) for item in user.ward_ids} and "administrator" not in user.roles:
            raise HTTPException(status_code=403, detail="That ward is outside your assignment.")
        service_date = body.service_date or date.today()
        earliest = datetime.combine(service_date, time(6, 0), tzinfo=ZONE)
        latest = datetime.combine(service_date, time(14, 0), tzinfo=ZONE)
        with _db(user.id) as connection:
            row = _load(connection, complaint_id, lock=True)
            if not _complaint_transition_allowed(row["status"], "verified"):
                raise HTTPException(status_code=409, detail="That complaint cannot be verified from its current status.")
            connection.execute(
                """
                update public.complaints set
                  status = 'verified',
                  assigned_ward_id = %s,
                  location_verification = 'supervisor_assigned',
                  waste_stream = %s,
                  quantity_category = %s,
                  estimated_quantity_note = %s,
                  urgency = %s,
                  severity = %s,
                  accessibility = %s,
                  duration_minutes = %s,
                  team_size = %s,
                  required_qualification = %s,
                  vehicle_category = %s,
                  requires_synchronized_arrival = %s,
                  safety_concerns = %s,
                  hazard_review_confirmed = %s,
                  service_earliest = %s,
                  service_latest = %s,
                  supervisor_notes = %s,
                  citizen_visible_note = %s,
                  verified_by = %s,
                  verified_at = now()
                where id = %s
                """,
                (
                    str(body.assigned_ward_id),
                    body.waste_stream,
                    body.quantity_category,
                    body.estimated_quantity_note,
                    body.urgency,
                    body.severity,
                    body.accessibility,
                    body.duration_minutes,
                    body.team_size,
                    body.required_qualification or "manual_collection",
                    body.vehicle_category,
                    body.requires_synchronized_arrival,
                    body.safety_concerns,
                    body.hazard_review_confirmed,
                    earliest,
                    latest,
                    body.supervisor_notes,
                    body.citizen_visible_note or "A supervisor confirmed this report.",
                    user.id,
                    str(complaint_id),
                ),
            )
            row = _load(connection, complaint_id)
        return _public(row, True)

    @router.post("/complaints/{complaint_id}/cleanup-task")
    def create_task(complaint_id: UUID, body: CleanupBody, user=Depends(current_user)) -> dict[str, Any]:
        _require_staff(user)
        with _db(user.id) as connection:
            row = _load(connection, complaint_id, lock=True)
            if row["status"] == "cleanup_task_created" and row["cleanup_task_id"]:
                return {**_public(row, True), "duplicate_task_prevented": True}
            if row["status"] != "verified":
                raise HTTPException(status_code=409, detail="Verify the complaint before creating a cleanup task.")
            scenario = connection.execute(
                "select * from public.scenarios where id = %s",
                (str(body.scenario_id),),
            ).fetchone()
            if not scenario:
                raise HTTPException(status_code=404, detail="That scenario is not available.")
            if str(scenario["ward_id"]) != str(row["assigned_ward_id"]):
                raise HTTPException(status_code=422, detail="The scenario ward does not match the assigned complaint ward.")
            task_id = uuid.uuid4()
            task_key = f"complaint-{row['reference']}"
            fingerprint = f"complaint:{complaint_id}"
            try:
                connection.execute(
                    """
                    insert into public.collection_tasks (
                      id, scenario_id, task_key, ward_id, category, mandatory, earliest_at, latest_at,
                      duration_minutes, estimated_quantity, waste_stream, provenance, generation_fingerprint,
                      source_complaint_id, priority
                    ) values (%s, %s, %s, %s, 'roadside_cleanup', true, %s, %s, %s, null, %s, 'citizen_verified_complaint', %s, %s, 1)
                    """,
                    (
                        str(task_id),
                        str(body.scenario_id),
                        task_key,
                        str(row["assigned_ward_id"]),
                        row["service_earliest"],
                        row["service_latest"],
                        row["duration_minutes"],
                        row["waste_stream"],
                        fingerprint,
                        str(complaint_id),
                    ),
                )
            except (UniqueViolation, IntegrityError):
                connection.rollback()
                existing_row = _load(connection, complaint_id)
                return {**_public(existing_row, True), "duplicate_task_prevented": True}
            connection.execute(
                """
                insert into public.task_requirements (id, task_id, requirement_type, requirement_value, quantity)
                values (gen_random_uuid(), %s, 'role', %s, %s)
                """,
                (str(task_id), "pourakarmika", row["team_size"]),
            )
            if row["vehicle_category"]:
                connection.execute(
                    """
                    insert into public.task_requirements (id, task_id, requirement_type, requirement_value, quantity)
                    values (gen_random_uuid(), %s, 'vehicle', %s, 1)
                    """,
                    (str(task_id), row["vehicle_category"]),
                )
            if row["requires_synchronized_arrival"]:
                connection.execute(
                    """
                    insert into public.task_requirements (id, task_id, requirement_type, requirement_value, quantity)
                    values (gen_random_uuid(), %s, 'equipment', 'synchronized_arrival', 1)
                    """,
                    (str(task_id),),
                )
            node_id = f"complaint:{complaint_id}"
            connection.execute(
                """
                insert into public.operational_locations (
                  scenario_id, node_id, latitude, longitude, location_role, network_checksum, note, provenance, task_key
                ) values (%s, %s, %s, %s, 'cleanup', 'complaint-gps', %s, 'supervisor_verified', %s)
                """,
                (
                    str(body.scenario_id),
                    node_id,
                    row["latitude"],
                    row["longitude"],
                    "Supervisor-confirmed citizen location. Not a live GPS track and not snapped for routing in Stage 4.",
                    task_key,
                ),
            )
            if body.estimated_quantity_kg and row["vehicle_category"]:
                connection.execute(
                    """
                    insert into public.optimization_demands (
                      scenario_id, task_key, quantity_kg, waste_stream, basis, assumption_version, provenance
                    ) values (%s, %s, %s, %s, 'supervisor_confirmed_estimate', 'stage4-complaint', 'supervisor_confirmed')
                    """,
                    (str(body.scenario_id), task_key, body.estimated_quantity_kg, row["waste_stream"]),
                )
            connection.execute(
                """
                update public.complaints
                set status = 'cleanup_task_created', cleanup_task_id = %s,
                    citizen_visible_note = 'A verified cleanup task was recorded. It is not a live dispatch.'
                where id = %s and status = 'verified' and cleanup_task_id is null
                """,
                (str(task_id), str(complaint_id)),
            )
            row = _load(connection, complaint_id)
        return _public(row, True)


def _require_staff(user: Any) -> None:
    if "supervisor" not in user.roles and "administrator" not in user.roles:
        raise HTTPException(status_code=403, detail="This role cannot review complaints.")


def _load(connection, complaint_id: UUID, lock: bool = False) -> dict[str, Any]:
    sql = "select * from public.complaints where id = %s"
    if lock:
        sql += " for update"
    row = connection.execute(sql, (str(complaint_id),)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="That complaint is not available.")
    return row


def _complaint_transition_allowed(current: str, target: str) -> bool:
    allowed = {
        ("submitted", "under_review"),
        ("submitted", "needs_clarification"),
        ("submitted", "verified"),
        ("submitted", "rejected"),
        ("under_review", "needs_clarification"),
        ("under_review", "verified"),
        ("under_review", "rejected"),
        ("needs_clarification", "under_review"),
        ("needs_clarification", "verified"),
        ("needs_clarification", "rejected"),
        ("verified", "cleanup_task_created"),
        ("verified", "rejected"),
    }
    return (current, target) in allowed


async def _read_capped_upload(photograph: UploadFile) -> bytes:
    chunks: list[bytes] = []
    total = 0
    while True:
        piece = await photograph.read(65536)
        if not piece:
            break
        total += len(piece)
        if total > MAX_BYTES:
            raise HTTPException(status_code=413, detail="The photograph is larger than 5 MB.")
        chunks.append(piece)
    return b"".join(chunks)


def _transition(
    user: Any,
    complaint_id: UUID,
    target: str,
    reason: str | None,
    note: str,
    extra: str | None = None,
    extra_value: str | None = None,
) -> dict[str, Any]:
    with _db(user.id) as connection:
        row = _load(connection, complaint_id, lock=True)
        if not _complaint_transition_allowed(row["status"], target):
            raise HTTPException(status_code=409, detail="That complaint status change is not allowed.")
        sql = "update public.complaints set status = %s, citizen_visible_note = %s"
        params: list[Any] = [target, note]
        if extra:
            sql += f", {extra}"
            params.append(extra_value)
        sql += " where id = %s and status = %s"
        params.extend([str(complaint_id), row["status"]])
        updated = connection.execute(sql, params)
        if updated.rowcount == 0:
            raise HTTPException(status_code=409, detail="That complaint status change is not allowed.")
        row = _load(connection, complaint_id)
    return _public(row, True)
