from __future__ import annotations

import uuid
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import Response
from psycopg import Error as PgError
from pydantic import BaseModel, Field

from app.settings import Settings, get_settings
from app.stage2.db import DatabaseUnavailable, connection_as, connection_privileged
from app.stage4.images import ImageRejected, perceptual_hash_jpeg, prepare_complaint_image
from app.stage4.routes import _public, _read_capped_upload, _require_staff, _staff
from app.stage4.storage import StorageUnavailable, delete_photograph, download_photograph, upload_photograph
from app.stage7.candidates import generate_candidates, parse_sql_error, serialize_candidate

router = APIRouter()


class ConfirmBody(BaseModel):
    primary_complaint_id: UUID


class RejectBody(BaseModel):
    note: str | None = Field(default=None, max_length=500)


def _pg_message(exc: BaseException) -> str:
    diag = getattr(exc, "diag", None)
    primary = getattr(diag, "message_primary", None) if diag else None
    return str(primary or exc)


def _db(user_id: str):
    try:
        return connection_as(user_id)
    except DatabaseUnavailable as exc:
        raise HTTPException(status_code=503, detail="Operational records are unavailable.") from exc


def _plan_notice(connection, task_id: str | None) -> dict[str, Any]:
    if not task_id:
        return {"affected_plans": [], "approved_plan_notice": None}
    rows = connection.execute(
        """
        select plan.id, plan.status, plan.scenario_id
        from public.operational_plans as plan
        join public.collection_tasks as task on task.scenario_id = plan.scenario_id
        where task.id = %s
        order by plan.id desc
        """,
        (task_id,),
    ).fetchall()
    plans = [{"id": str(row["id"]), "status": row["status"], "scenario_id": str(row["scenario_id"])} for row in rows]
    approved = next((item for item in plans if item["status"] == "approved"), None)
    notice = None
    if approved:
        notice = (
            "An approved plan already exists for this scenario. Duplicate confirmation did not change those assignments. "
            "Use Stage 6 disruption recovery if completed or remaining work must change."
        )
    proposed = [item for item in plans if item["status"] == "proposed"]
    return {"affected_plans": plans, "approved_plan_notice": notice, "proposed_plans": proposed}


def register(current_user: Any) -> None:
    @router.get("/complaints/{complaint_id}/duplicates")
    def list_duplicates(complaint_id: UUID, user=Depends(current_user)) -> dict[str, Any]:
        _require_staff(user)
        with _db(user.id) as connection:
            complaint = connection.execute(
                "select * from public.complaints where id = %s",
                (str(complaint_id),),
            ).fetchone()
            if not complaint:
                raise HTTPException(status_code=404, detail="That complaint is not available.")
            rows = connection.execute(
                """
                select * from public.complaint_duplicate_candidates
                where left_complaint_id = %s or right_complaint_id = %s
                order by created_at desc
                """,
                (str(complaint_id), str(complaint_id)),
            ).fetchall()
            others = []
            for row in rows:
                payload = serialize_candidate(row, str(complaint_id))
                other = connection.execute(
                    """
                    select id, reference, status, latitude, longitude, submitted_at, cleanup_task_id, incident_id
                    from public.complaints where id = %s
                    """,
                    (payload["other_complaint_id"],),
                ).fetchone()
                if other:
                    payload["other"] = {
                        "id": str(other["id"]),
                        "reference": other["reference"],
                        "status": other["status"],
                        "latitude": other["latitude"],
                        "longitude": other["longitude"],
                        "submitted_at": other["submitted_at"].isoformat() if other["submitted_at"] else None,
                        "cleanup_task_id": str(other["cleanup_task_id"]) if other["cleanup_task_id"] else None,
                        "incident_id": str(other["incident_id"]) if other["incident_id"] else None,
                    }
                others.append(payload)
        return {
            "complaint_id": str(complaint_id),
            "candidates": others,
            "thresholds": {
                "distance_m": get_settings().duplicate_distance_m,
                "time_hours": get_settings().duplicate_time_hours,
                "hamming_max": get_settings().duplicate_hamming_max,
                "unvalidated": True,
            },
        }

    @router.post("/complaints/{complaint_id}/duplicate-scan")
    def scan_duplicates(complaint_id: UUID, user=Depends(current_user)) -> dict[str, Any]:
        _require_staff(user)
        with _db(user.id) as connection:
            row = connection.execute("select id from public.complaints where id = %s", (str(complaint_id),)).fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="That complaint is not available.")
        count = generate_candidates(str(complaint_id))
        return {"generated": count}

    @router.post("/complaints/{complaint_id}/duplicates/{candidate_id}/confirm")
    def confirm_duplicate(
        complaint_id: UUID,
        candidate_id: UUID,
        body: ConfirmBody,
        user=Depends(current_user),
    ) -> dict[str, Any]:
        _require_staff(user)
        if body.primary_complaint_id != complaint_id:
            # Allow confirming from either complaint page as long as primary is in the pair.
            pass
        try:
            with _db(user.id) as connection:
                incident = connection.execute(
                    "select public.confirm_complaint_duplicate(%s, %s) as id",
                    (str(candidate_id), str(body.primary_complaint_id)),
                ).fetchone()
                keep = connection.execute(
                    "select * from public.complaints where id = %s",
                    (str(body.primary_complaint_id),),
                ).fetchone()
                notice = _plan_notice(connection, str(keep["cleanup_task_id"]) if keep and keep["cleanup_task_id"] else None)
        except PgError as exc:
            status, detail = parse_sql_error(_pg_message(exc))
            raise HTTPException(status_code=status, detail=detail) from exc
        if not keep:
            raise HTTPException(status_code=404, detail="That complaint is not available.")
        payload = _public(keep, True)
        payload.update(
            {
                "incident_id": str(incident["id"]) if incident and incident["id"] else None,
                "duplicate_confirmed": True,
                **notice,
            }
        )
        return payload

    @router.post("/complaints/{complaint_id}/duplicates/{candidate_id}/reject")
    def reject_duplicate(
        complaint_id: UUID,
        candidate_id: UUID,
        body: RejectBody,
        user=Depends(current_user),
    ) -> dict[str, Any]:
        _require_staff(user)
        try:
            with _db(user.id) as connection:
                connection.execute(
                    "select public.reject_complaint_duplicate(%s::uuid, %s::text)",
                    (str(candidate_id), body.note or ""),
                )
                row = connection.execute("select * from public.complaints where id = %s", (str(complaint_id),)).fetchone()
        except PgError as exc:
            status, detail = parse_sql_error(_pg_message(exc))
            raise HTTPException(status_code=status, detail=detail) from exc
        if not row:
            raise HTTPException(status_code=404, detail="That complaint is not available.")
        return {**_public(row, True), "duplicate_rejected": True}

    @router.post("/cleanup-tasks/{task_id}/evidence")
    async def upload_evidence(
        task_id: UUID,
        user=Depends(current_user),
        active_settings: Settings = Depends(get_settings),
        photograph: UploadFile = File(...),
        complaint_id: UUID | None = Form(default=None),
        note: str | None = Form(default=None),
    ) -> dict[str, Any]:
        if not (
            "supervisor" in user.roles
            or "administrator" in user.roles
            or "worker" in user.roles
            or "driver" in user.roles
        ):
            raise HTTPException(status_code=403, detail="This role cannot upload cleanup evidence.")
        payload = await _read_capped_upload(photograph)
        try:
            body, content_type, _width, _height, digest = prepare_complaint_image(payload, photograph.content_type)
            phash = perceptual_hash_jpeg(body)
        except ImageRejected as exc:
            raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
        evidence_id = uuid.uuid4()
        storage_path = f"cleanup/{task_id}/{evidence_id}.jpg"
        try:
            upload_photograph(active_settings, storage_path, body, content_type)
        except StorageUnavailable as exc:
            raise HTTPException(status_code=503, detail="Photograph storage is not configured.") from exc
        try:
            with connection_privileged() as connection:
                task = connection.execute(
                    "select id, ward_id from public.collection_tasks where id = %s",
                    (str(task_id),),
                ).fetchone()
                if not task:
                    raise HTTPException(status_code=404, detail="That cleanup task is not available.")
                ward = str(task["ward_id"]) if task["ward_id"] else ""
                if "administrator" not in user.roles and ward not in user.ward_ids:
                    raise HTTPException(status_code=403, detail="That cleanup task is outside your assignment.")
                connection.execute(
                    """
                    insert into public.cleanup_evidence (
                      id, task_id, complaint_id, storage_path, sha256, perceptual_hash, status, uploaded_by, note
                    ) values (%s, %s, %s, %s, %s, %s, 'uploaded', %s, %s)
                    """,
                    (
                        str(evidence_id),
                        str(task_id),
                        str(complaint_id) if complaint_id else None,
                        storage_path,
                        digest,
                        phash,
                        user.id,
                        note,
                    ),
                )
        except HTTPException:
            delete_photograph(active_settings, storage_path)
            raise
        except Exception:
            delete_photograph(active_settings, storage_path)
            raise
        return {"id": str(evidence_id), "status": "uploaded", "sha256": digest}

    @router.post("/cleanup-evidence/{evidence_id}/accept")
    def accept_evidence(evidence_id: UUID, user=Depends(current_user)) -> dict[str, str]:
        _require_staff(user)
        try:
            with _db(user.id) as connection:
                connection.execute("select public.accept_cleanup_evidence(%s)", (str(evidence_id),))
        except PgError as exc:
            status, detail = parse_sql_error(_pg_message(exc))
            raise HTTPException(status_code=status, detail=detail) from exc
        return {"id": str(evidence_id), "status": "accepted"}

    @router.get("/cleanup-evidence/{evidence_id}/photograph")
    def read_evidence_photo(
        evidence_id: UUID,
        user=Depends(current_user),
        active_settings: Settings = Depends(get_settings),
    ) -> Response:
        _require_staff(user)
        with _db(user.id) as connection:
            row = connection.execute(
                "select storage_path from public.cleanup_evidence where id = %s",
                (str(evidence_id),),
            ).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="That evidence photograph is not available.")
        try:
            body = download_photograph(active_settings, row["storage_path"])
        except StorageUnavailable as exc:
            raise HTTPException(status_code=503, detail="Photograph storage is not configured.") from exc
        return Response(content=body, media_type="image/jpeg", headers={"Cache-Control": "private, max-age=60"})
