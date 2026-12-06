from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.responses import Response
from psycopg.errors import IntegrityError, UniqueViolation
from pydantic import BaseModel, Field

from app.settings import Settings, get_settings
from app.stage4.images import MAX_BYTES
from app.area import BENGALURU, inside_service_area
from app.db import DatabaseUnavailable, connection_as
from app.stage4.images import ImageRejected, perceptual_hash_jpeg, prepare_complaint_image
from app.stage4.storage import StorageUnavailable, delete_photograph, download_photograph, upload_photograph

router = APIRouter()
ZONE = ZoneInfo("Asia/Kolkata")
CITIZEN_STATUSES = {
    "submitted": "Received. A supervisor will review it soon.",
    "under_review": "A supervisor is reviewing your report.",
    "needs_clarification": "The supervisor needs a few more details from you.",
    "verified": "Your report was accepted.",
    "rejected": "This report was closed without a cleanup.",
    "cleanup_task_created": "A cleanup team has been assigned.",
    "linked": "Someone already reported this spot. It will be cleaned with that report.",
    "resolved": "The spot has been cleaned.",
}
STATUS_TITLES = {
    "submitted": "Received",
    "under_review": "In review",
    "needs_clarification": "More details needed",
    "verified": "Accepted",
    "rejected": "Closed",
    "cleanup_task_created": "Cleanup assigned",
    "linked": "Already reported",
    "resolved": "Cleaned",
}


class ClarifyBody(BaseModel):
    message: str = Field(min_length=1, max_length=500)


class RejectBody(BaseModel):
    reason: str = Field(min_length=3, max_length=500)


def _db(user_id: str):
    try:
        return connection_as(user_id)
    except DatabaseUnavailable as exc:
        raise HTTPException(status_code=503, detail="Operational records are unavailable.") from exc


def _staff(user: Any) -> bool:
    return "supervisor" in user.roles or "administrator" in user.roles


CITIZEN_WASTE_STREAMS = {"wet", "dry", "construction_demolition", "sanitary", "special_care", "uncertain"}
CITIZEN_SIZES = {"small", "medium", "large"}


def _public(row: dict[str, Any], staff: bool) -> dict[str, Any]:
    payload = {
        "id": str(row["id"]),
        "reference": row["reference"],
        "status": row["status"],
        "status_label": CITIZEN_STATUSES[row["status"]],
        "status_title": STATUS_TITLES[row["status"]],
        "description": row["description"],
        "latitude": row["latitude"],
        "longitude": row["longitude"],
        "location_source": row["location_source"],
        "submitted_at": row["submitted_at"].isoformat() if row["submitted_at"] else None,
        "updated_at": row["updated_at"].isoformat() if row["updated_at"] else None,
        "citizen_visible_note": row["citizen_visible_note"],
        "clarification_request": row["clarification_request"],
        "citizen_clarification": row["citizen_clarification"],
        "rejection_reason": row["rejection_reason"] if row["status"] == "rejected" else None,
        "cleanup_task_id": str(row["cleanup_task_id"]) if row["cleanup_task_id"] else None,
        "duplicate_of": str(row["duplicate_of"]) if row.get("duplicate_of") else None,
        "waste_stream": row.get("waste_stream"),
        "quantity_category": row.get("quantity_category"),
        "location_match": row.get("location_match"),
        "ward_label": row.get("ward_label"),
        "corporation_label": row.get("corporation_label"),
        "has_photograph": True,
    }
    if staff:
        payload.update(
            {
                "has_duplicate_candidates": bool(row.get("has_duplicate_candidates")),
                "reporter_id": str(row["reporter_id"]),
                "supervisor_notes": row["supervisor_notes"],
            }
        )
    return payload


def register(current_user: Any) -> None:
    @router.get("/complaints/study-area")
    def study_area(user=Depends(current_user)) -> dict[str, Any]:
        return {**BENGALURU, "label": "Bengaluru"}

    @router.get("/complaints")
    def list_complaints(
        user=Depends(current_user),
        status: str | None = Query(default=None),
        query: str | None = Query(default=None),
    ) -> list[dict[str, Any]]:
        with _db(user.id) as connection:
            sql = """
                select complaints.*,
                  exists (
                    select 1 from public.complaint_duplicate_candidates as candidate
                    where candidate.status = 'candidate'
                      and (
                        candidate.left_complaint_id = complaints.id
                        or candidate.right_complaint_id = complaints.id
                      )
                  ) as has_duplicate_candidates
                from public.complaints as complaints
            """
            params: list[Any] = []
            if "citizen" in user.roles and not _staff(user):
                sql += " where reporter_id = %s"
                params.append(user.id)
            else:
                if not _staff(user):
                    raise HTTPException(status_code=403, detail="This role cannot list complaints.")
                from app.ops import eligibility as elig
                from app.workflow.routes import _privileged

                with _privileged() as lookup:
                    hidden = elig.hidden_reports(elig.sees_test_records(lookup, user))
                sql += " where record_class <> all(%s)"
                params.append(hidden)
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
        waste_stream: str | None = Form(default=None),
        quantity_category: str | None = Form(default=None),
    ) -> dict[str, Any]:
        if "citizen" not in user.roles:
            raise HTTPException(status_code=403, detail="Only a citizen account can submit a report.")
        if location_source not in {"device", "map"}:
            raise HTTPException(status_code=422, detail="Choose device or map location.")
        waste_stream = (waste_stream or "").strip() or None
        quantity_category = (quantity_category or "").strip() or None
        if waste_stream is not None and waste_stream not in CITIZEN_WASTE_STREAMS:
            raise HTTPException(status_code=422, detail="Choose one of the listed waste types.")
        if quantity_category is not None and quantity_category not in CITIZEN_SIZES:
            raise HTTPException(status_code=422, detail="Choose small, medium or large.")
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
                    detail="You have reached today's report limit. Please try again tomorrow.",
                )
        payload = await _read_capped_upload(photograph)
        try:
            body, content_type, width, height, digest = prepare_complaint_image(payload, photograph.content_type)
            phash = perceptual_hash_jpeg(body)
        except ImageRejected as exc:
            raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
        if not inside_service_area(latitude, longitude):
            raise HTTPException(status_code=422, detail="That location is outside Bengaluru. Pick a spot inside the city.")
        complaint_id = uuid.uuid4()
        image_id = uuid.uuid4()
        storage_path = f"{user.id}/{complaint_id}/{image_id}.jpg"
        day = datetime.now(ZONE).strftime("%Y%m%d")
        try:
            upload_photograph(active_settings, storage_path, body, content_type)
        except StorageUnavailable as exc:
            raise HTTPException(status_code=503, detail="Photos cannot be saved right now. Please try again later.") from exc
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
                      location_verification, context_ward_id, waste_stream, quantity_category, status
                    ) values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 'submitted')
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
                        True,
                        "citizen_selected",
                        context,
                        waste_stream,
                        quantity_category,
                    ),
                )
                connection.execute(
                    """
                    insert into public.complaint_images (
                      id, complaint_id, storage_path, content_type, byte_size, width_px, height_px, sha256, perceptual_hash, exif_stripped
                    ) values (%s, %s, %s, %s, %s, %s, %s, %s, %s, true)
                    """,
                    (str(image_id), str(complaint_id), storage_path, content_type, len(body), width, height, digest, phash),
                )
                row = connection.execute("select * from public.complaints where id = %s", (str(complaint_id),)).fetchone()
        except Exception:
            delete_photograph(active_settings, storage_path)
            raise
        try:
            from app.stage5.jobs import schedule_analysis

            schedule_analysis(
                str(complaint_id),
                str(image_id),
                digest,
                active_settings,
                reporter_email=user.email,
            )
        except Exception:
            pass
        try:
            from app.stage7.candidates import schedule_duplicate_scan

            schedule_duplicate_scan(str(complaint_id))
        except Exception:
            pass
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
        analysis = None
        try:
            from app.stage5.jobs import privileged_prediction

            analysis = privileged_prediction(str(complaint_id))
        except Exception:
            analysis = None
        payload = _public(row, _staff(user))
        if _staff(user):
            with _db(user.id) as connection:
                flagged = connection.execute(
                    """
                    select exists (
                      select 1 from public.complaint_duplicate_candidates
                      where status = 'candidate'
                        and (left_complaint_id = %s or right_complaint_id = %s)
                    ) as flagged
                    """,
                    (str(complaint_id), str(complaint_id)),
                ).fetchone()
            payload["has_duplicate_candidates"] = bool(flagged and flagged["flagged"])
        payload["analysis_status"] = analysis["status"] if analysis else "unavailable"
        payload["history"] = [
            {
                "from_status": item["from_status"],
                "to_status": item["to_status"],
                "reason": item["reason"] if _staff(user) else None,
                "citizen_visible_note": item["reason"] if item["to_status"] in ("rejected", "needs_clarification") else None,
                "created_at": item["created_at"].isoformat() if item["created_at"] else None,
                "label": STATUS_TITLES.get(item["to_status"], item["to_status"]),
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
            raise HTTPException(status_code=503, detail="Photos cannot be saved right now. Please try again later.") from exc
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


def _require_staff(user: Any) -> None:
    if "supervisor" not in user.roles and "administrator" not in user.roles:
        raise HTTPException(status_code=403, detail="Only a supervisor can do that.")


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
        ("submitted", "linked"),
        ("under_review", "linked"),
        ("needs_clarification", "linked"),
        ("verified", "cleanup_task_created"),
        ("verified", "rejected"),
        ("verified", "linked"),
        ("cleanup_task_created", "linked"),
        ("cleanup_task_created", "resolved"),
        ("linked", "cleanup_task_created"),
        ("linked", "resolved"),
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
