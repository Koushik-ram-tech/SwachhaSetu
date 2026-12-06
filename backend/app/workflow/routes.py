"""The simple SwachhaSetu workflow.

Citizen reports -> supervisor accepts and assigns -> worker cleans and uploads an
"after" photo (driver collects if a vehicle is needed) -> supervisor approves ->
citizen sees the spot as cleaned.
"""

from __future__ import annotations

import json
import math
import time
import uuid
from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo
from typing import Any, Literal
from uuid import UUID

import httpx
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import Response
from psycopg import errors as pg_errors
from pydantic import BaseModel, Field

from app.db import DatabaseUnavailable, connection_as, connection_privileged
from app.deps import AuthenticatedUser, current_user, require_admin, require_manager
from app.settings import Settings, get_settings
from app.stage4.images import ImageRejected, prepare_complaint_image
from app.stage4.routes import _read_capped_upload
from app.stage4.storage import StorageUnavailable, download_photograph, upload_photograph

router = APIRouter()
ZONE = ZoneInfo("Asia/Kolkata")


def _today() -> date:
    return datetime.now(ZONE).date()

STAFF_ROLES = ("citizen", "worker", "driver", "supervisor", "administrator")
OPEN_JOB_STATUSES = ("assigned", "in_progress", "awaiting_review", "needs_reassignment")
REVIEWABLE = ("submitted", "under_review", "needs_clarification", "verified")
VEHICLE_TYPES = ("auto_tipper", "compactor", "tractor", "pushcart", "other")
VEHICLE_LABELS = {
    "auto_tipper": "Auto tipper",
    "compactor": "Compactor",
    "tractor": "Tractor",
    "pushcart": "Pushcart",
    "other": "Other",
}
JOB_LABELS = {
    "assigned": "To do",
    "in_progress": "In progress",
    "awaiting_review": "Waiting for approval",
    "needs_reassignment": "Needs a new assignee",
    "completed": "Done",
    "cancelled": "Cancelled",
}


# --------------------------------------------------------------------------- helpers


def _as(user: AuthenticatedUser):
    try:
        return connection_as(user.id)
    except DatabaseUnavailable as exc:
        raise HTTPException(status_code=503, detail="The service is unavailable. Try again shortly.") from exc


def _privileged():
    try:
        return connection_privileged()
    except DatabaseUnavailable as exc:
        raise HTTPException(status_code=503, detail="The service is unavailable. Try again shortly.") from exc


def _iso(value: Any) -> str | None:
    return value.isoformat() if value else None


def _people(connection, ids: set[str]) -> dict[str, dict[str, Any]]:
    ids = {item for item in ids if item}
    if not ids:
        return {}
    rows = connection.execute(
        "select id::text, display_name, phone from public.profiles where id = any(%s::uuid[])",
        (list(ids),),
    ).fetchall()
    return {row["id"]: {"id": row["id"], "name": row["display_name"], "phone": row["phone"]} for row in rows}


def _vehicles(connection, ids: set[str]) -> dict[str, dict[str, Any]]:
    ids = {item for item in ids if item}
    if not ids:
        return {}
    rows = connection.execute(
        "select id::text, registration, vehicle_type, status from public.fleet_vehicles where id = any(%s::uuid[])",
        (list(ids),),
    ).fetchall()
    return {
        row["id"]: {
            "id": row["id"],
            "registration": row["registration"],
            "type": row["vehicle_type"],
            "type_label": VEHICLE_LABELS[row["vehicle_type"]],
            "status": row["status"],
        }
        for row in rows
    }


def _jobs_out(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    if not rows:
        return []
    with _privileged() as connection:
        people = _people(
            connection,
            {str(row["worker_id"]) for row in rows if row["worker_id"]}
            | {str(row["driver_id"]) for row in rows if row["driver_id"]},
        )
        vehicles = _vehicles(connection, {str(row["vehicle_id"]) for row in rows if row["vehicle_id"]})
        unloaded_ids = {
            str(item["job_id"])
            for item in connection.execute(
                "select job_id from public.unloadings where job_id = any(%s::uuid[])",
                ([str(row["id"]) for row in rows],),
            ).fetchall()
        }
    result = []
    for row in rows:
        result.append(
            {
                "id": str(row["id"]),
                "complaint_id": str(row["complaint_id"]),
                "reference": row["reference"],
                "latitude": row["latitude"],
                "longitude": row["longitude"],
                "description": row["description"],
                "instructions": row["instructions"],
                "scheduled_for": row["scheduled_for"].isoformat(),
                "status": row["status"],
                "status_label": JOB_LABELS[row["status"]],
                "pickup_status": row["pickup_status"],
                "waste_stream": row.get("waste_stream"),
                "unloaded": str(row["id"]) in unloaded_ids,
                "worker": people.get(str(row["worker_id"])) if row["worker_id"] else None,
                "driver": people.get(str(row["driver_id"])) if row["driver_id"] else None,
                "vehicle": vehicles.get(str(row["vehicle_id"])) if row["vehicle_id"] else None,
                "worker_note": row["worker_note"],
                "review_note": row["review_note"],
                "has_after_photo": bool(row["after_photo_path"]),
                "created_at": _iso(row["created_at"]),
                "started_at": _iso(row["started_at"]),
                "submitted_at": _iso(row["submitted_at"]),
                "collected_at": _iso(row["collected_at"]),
                "completed_at": _iso(row["completed_at"]),
            }
        )
    return result


def _job_visible(user: AuthenticatedUser, job_id: UUID, lock: bool = False, connection=None) -> dict[str, Any]:
    sql = "select * from public.cleanup_jobs where id = %s" + (" for update" if lock else "")
    row = connection.execute(sql, (str(job_id),)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="That job is not available.")
    return row


def _check_staff(connection, person_id: UUID | None, role: str, label: str) -> None:
    if person_id is None:
        return
    row = connection.execute(
        """
        select profile.active from public.profiles as profile
        join public.user_roles as link on link.user_id = profile.id
        join public.roles as role on role.id = link.role_id
        where profile.id = %s and role.name = %s
        """,
        (str(person_id), role),
    ).fetchone()
    if not row:
        raise HTTPException(status_code=422, detail=f"Choose a valid {label}.")
    if not row["active"]:
        raise HTTPException(status_code=422, detail=f"That {label} account is deactivated.")


def _check_vehicle(connection, vehicle_id: UUID | None) -> None:
    if vehicle_id is None:
        return
    row = connection.execute("select status from public.fleet_vehicles where id = %s", (str(vehicle_id),)).fetchone()
    if not row:
        raise HTTPException(status_code=422, detail="Choose a valid vehicle.")
    if row["status"] != "available":
        raise HTTPException(status_code=422, detail="That vehicle is not available right now.")


def _distance_m(a: tuple[float, float], b: tuple[float, float]) -> float:
    lat1, lng1 = map(math.radians, a)
    lat2, lng2 = map(math.radians, b)
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lng2 - lng1) / 2) ** 2
    return 2 * 6371000 * math.asin(math.sqrt(h))


def order_stops(stops: list[dict[str, Any]], start: tuple[float, float] | None) -> list[dict[str, Any]]:
    """Nearest-neighbour ordering, then a 2-opt pass. Good enough for a day's stops."""
    if len(stops) <= 1:
        return stops
    remaining = stops[:]
    current = start or (remaining[0]["latitude"], remaining[0]["longitude"])
    ordered: list[dict[str, Any]] = []
    while remaining:
        nearest = min(remaining, key=lambda stop: _distance_m(current, (stop["latitude"], stop["longitude"])))
        ordered.append(nearest)
        remaining.remove(nearest)
        current = (nearest["latitude"], nearest["longitude"])

    def point(i: int) -> tuple[float, float]:
        if i < 0:
            return start or (ordered[0]["latitude"], ordered[0]["longitude"])
        return (ordered[i]["latitude"], ordered[i]["longitude"])

    improved = True
    while improved:
        improved = False
        for i in range(0, len(ordered) - 1):
            for j in range(i + 1, len(ordered)):
                before = _distance_m(point(i - 1), point(i))
                after_end = _distance_m(point(j), point(j + 1)) if j + 1 < len(ordered) else 0.0
                swapped = _distance_m(point(i - 1), point(j))
                swapped_end = _distance_m(point(i), point(j + 1)) if j + 1 < len(ordered) else 0.0
                if swapped + swapped_end + 1e-6 < before + after_end:
                    ordered[i : j + 1] = reversed(ordered[i : j + 1])
                    improved = True
    return ordered


# --------------------------------------------------------------------------- overview


@router.get("/overview")
def overview(user: AuthenticatedUser = Depends(require_manager)) -> dict[str, Any]:
    admin = "administrator" in user.roles
    scope = "true" if admin else """(
      complaint.gba_ward_id in (select ward_id from public.supervisor_wards where user_id = %(uid)s)
      or (
        complaint.location_match in ('unmatched', 'ambiguous')
        and exists (select 1 from public.profiles where id = %(uid)s and reviews_unassigned)
      )
    )"""
    with _privileged() as connection:
        counts = connection.execute(
            f"""
            select
              (select count(*) from public.complaints as complaint
                 where complaint.status in ('submitted', 'under_review') and {scope}) as new_reports,
              (select count(*) from public.complaints as complaint
                 where complaint.status = 'needs_clarification' and {scope}) as waiting_on_citizen,
              (select count(*) from public.cleanup_jobs as job
                 join public.complaints as complaint on complaint.id = job.complaint_id
                 where job.status in ('assigned', 'in_progress') and {scope}) as jobs_open,
              (select count(*) from public.cleanup_jobs as job
                 join public.complaints as complaint on complaint.id = job.complaint_id
                 where job.status = 'awaiting_review' and {scope}) as jobs_to_approve,
              (select count(*) from public.cleanup_jobs as job
                 join public.complaints as complaint on complaint.id = job.complaint_id
                 where job.status = 'needs_reassignment' and {scope}) as jobs_to_reassign,
              (select count(*) from public.cleanup_jobs as job
                 join public.complaints as complaint on complaint.id = job.complaint_id
                 where job.status = 'completed' and {scope}
                   and job.completed_at >= date_trunc('day', now() at time zone 'Asia/Kolkata') at time zone 'Asia/Kolkata') as done_today,
              (select count(*) from public.vehicle_issues where status = 'open') as vehicle_problems,
              (select count(*) from public.cleanup_jobs as job
                 join public.complaints as complaint on complaint.id = job.complaint_id
                 join public.fleet_vehicles as vehicle on vehicle.id = job.vehicle_id
                 where job.status in ('assigned', 'in_progress') and vehicle.status <> 'available' and {scope}) as jobs_on_broken_vehicles,
              (select count(*) from public.cleanup_jobs as job
                 join public.complaints as complaint on complaint.id = job.complaint_id
                 join public.profiles as profile on profile.id = job.worker_id
                 where job.status in ('assigned', 'in_progress') and {scope}
                   and (not profile.on_duty or not profile.active)) as jobs_with_absent_worker,
              (select count(*) from public.profiles as profile
                 join public.user_roles as link on link.user_id = profile.id
                 join public.roles as role on role.id = link.role_id
                 where role.name = 'worker' and profile.active and profile.on_duty) as workers_on_duty,
              (select count(*) from public.fleet_vehicles where status = 'available') as vehicles_available
            """,
            {"uid": user.id},
        ).fetchone()
    return {key: int(value) for key, value in counts.items()}


_PULSE_CACHE: dict[str, Any] = {"at": 0.0, "value": None}


@router.get("/public/pulse")
def public_pulse() -> dict[str, int]:
    """City-wide totals for the public homepage. Counts only, no personal data."""

    if _PULSE_CACHE["value"] is not None and time.monotonic() - _PULSE_CACHE["at"] < 30:
        return _PULSE_CACHE["value"]
    with _privileged() as connection:
        counts = connection.execute(
            """
            select
              (select count(*) from public.complaints where record_class = 'operational') as reports,
              (select count(*) from public.complaints where status = 'resolved' and record_class = 'operational') as cleaned,
              (select count(*) from public.cleanup_jobs
                 where status = 'completed' and record_class = 'operational' and completed_at >= now() - interval '7 days') as cleaned_this_week,
              (select count(*) from public.cleanup_jobs
                 where status in ('assigned', 'in_progress', 'awaiting_review') and record_class = 'operational') as cleanups_underway,
              (select count(*) from public.profiles as profile
                 where profile.active and profile.on_duty and exists (
                   select 1 from public.user_roles as link
                   join public.roles as role on role.id = link.role_id
                   where link.user_id = profile.id and role.name in ('worker', 'driver'))) as crew_on_duty,
              (select count(*) from public.fleet_vehicles where status = 'available') as vehicles_ready
            """
        ).fetchone()
    value = {key: int(number) for key, number in counts.items()}
    _PULSE_CACHE.update(at=time.monotonic(), value=value)
    return value


# --------------------------------------------------------------------------- staff and duty


class DutyBody(BaseModel):
    on_duty: bool


@router.get("/staff")
def list_staff(
    role: Literal["worker", "driver"] | None = None,
    user: AuthenticatedUser = Depends(require_manager),
) -> list[dict[str, Any]]:
    with _privileged() as connection:
        rows = connection.execute(
            """
            select profile.id::text, profile.display_name, profile.phone, profile.on_duty, role.name as role,
              (select count(*) from public.cleanup_jobs as job
                where (job.worker_id = profile.id or job.driver_id = profile.id)
                  and job.status in ('assigned', 'in_progress', 'awaiting_review')) as open_jobs,
              (select vehicle.registration from public.fleet_vehicles as vehicle
                where vehicle.driver_id = profile.id and vehicle.status <> 'retired' limit 1) as vehicle
            from public.profiles as profile
            join public.user_roles as link on link.user_id = profile.id
            join public.roles as role on role.id = link.role_id
            where profile.active and role.name in ('worker', 'driver')
              and (%s::text is null or role.name = %s::text)
            order by role.name, profile.display_name
            """,
            (role, role),
        ).fetchall()
    return [{**row, "open_jobs": int(row["open_jobs"])} for row in rows]


@router.patch("/staff/{person_id}/duty")
def set_duty(person_id: UUID, body: DutyBody, user: AuthenticatedUser = Depends(require_manager)) -> dict[str, Any]:
    with _privileged() as connection:
        updated = connection.execute(
            "update public.profiles set on_duty = %s where id = %s returning id",
            (body.on_duty, str(person_id)),
        ).fetchone()
        if not updated:
            raise HTTPException(status_code=404, detail="That person was not found.")
        moved = 0
        if not body.on_duty:
            connection.execute(
                "update public.vehicle_locations set sharing = false where driver_id = %s",
                (str(person_id),),
            )
            # Open work for someone who is away goes back to the supervisor.
            moved = connection.execute(
                """
                update public.cleanup_jobs
                set status = 'needs_reassignment',
                    review_note = 'The assigned worker is off duty.'
                where worker_id = %s and status in ('assigned', 'in_progress')
                """,
                (str(person_id),),
            ).rowcount
    return {"on_duty": body.on_duty, "jobs_needing_reassignment": moved}


# --------------------------------------------------------------------------- complaints: accept, merge, similar


class AcceptBody(BaseModel):
    worker_id: UUID
    driver_id: UUID | None = None
    vehicle_id: UUID | None = None
    instructions: str | None = Field(default=None, max_length=500)
    scheduled_for: date | None = None
    note_to_citizen: str | None = Field(default=None, max_length=300)


class MergeBody(BaseModel):
    into_id: UUID


@router.post("/complaints/{complaint_id}/accept")
def accept_and_assign(
    complaint_id: UUID,
    body: AcceptBody,
    user: AuthenticatedUser = Depends(require_manager),
) -> dict[str, Any]:
    if (body.driver_id is None) != (body.vehicle_id is None):
        raise HTTPException(status_code=422, detail="Pick both a driver and a vehicle, or neither.")
    with _privileged() as connection:
        _check_staff(connection, body.worker_id, "worker", "worker")
        _check_staff(connection, body.driver_id, "driver", "driver")
        _check_vehicle(connection, body.vehicle_id)
    note = (body.note_to_citizen or "").strip() or "Your report was accepted and a cleanup team has been assigned."
    with _as(user) as connection:
        row = connection.execute(
            "select * from public.complaints where id = %s for update", (str(complaint_id),)
        ).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="That report is not available.")
        if row["status"] == "cleanup_task_created" and row["cleanup_task_id"]:
            raise HTTPException(status_code=409, detail="A cleanup is already assigned for this report.")
        if row["status"] not in REVIEWABLE:
            raise HTTPException(status_code=409, detail="This report can no longer be accepted.")
        if row["status"] != "verified":
            connection.execute(
                """
                update public.complaints
                set status = 'verified', verified_by = %s, verified_at = now(), citizen_visible_note = %s
                where id = %s
                """,
                (user.id, "Your report was accepted.", str(complaint_id)),
            )
        job_id = uuid.uuid4()
        connection.execute(
            """
            insert into public.cleanup_jobs (
              id, complaint_id, reference, latitude, longitude, description, instructions,
              scheduled_for, worker_id, driver_id, vehicle_id, pickup_status, created_by,
              waste_stream, record_class
            ) values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (
                str(job_id),
                str(complaint_id),
                row["reference"],
                row["latitude"],
                row["longitude"],
                row["description"],
                (body.instructions or "").strip() or None,
                body.scheduled_for or _today(),
                str(body.worker_id),
                str(body.driver_id) if body.driver_id else None,
                str(body.vehicle_id) if body.vehicle_id else None,
                "pending" if body.vehicle_id else "not_needed",
                user.id,
                row.get("waste_stream"),
                row.get("record_class") or "operational",
            ),
        )
        connection.execute(
            """
            update public.complaints
            set status = 'cleanup_task_created', cleanup_task_id = %s, citizen_visible_note = %s
            where id = %s
            """,
            (str(job_id), note, str(complaint_id)),
        )
        connection.execute(
            """
            update public.complaints set cleanup_task_id = %s
            where duplicate_of = %s and cleanup_task_id is null
            """,
            (str(job_id), str(complaint_id)),
        )
        job = connection.execute("select * from public.cleanup_jobs where id = %s", (str(job_id),)).fetchone()
    return _jobs_out([job])[0]


@router.post("/complaints/{complaint_id}/merge")
def merge_into(complaint_id: UUID, body: MergeBody, user: AuthenticatedUser = Depends(require_manager)) -> dict[str, Any]:
    if body.into_id == complaint_id:
        raise HTTPException(status_code=422, detail="Pick a different report.")
    # The duplicate scan for a new report can hold key-share locks on these rows
    # (foreign keys from complaint_duplicate_candidates). Lock in id order, and
    # retry once if Postgres still picks this transaction as a deadlock victim.
    for attempt in range(3):
        try:
            return _merge_once(complaint_id, body, user)
        except pg_errors.DeadlockDetected:
            if attempt == 2:
                raise
            time.sleep(0.2 * (attempt + 1))
    raise AssertionError("unreachable")


def _merge_once(complaint_id: UUID, body: MergeBody, user: AuthenticatedUser) -> dict[str, Any]:
    with _as(user) as connection:
        rows = connection.execute(
            "select * from public.complaints where id = any(%s::uuid[]) order by id for update",
            ([str(complaint_id), str(body.into_id)],),
        ).fetchall()
        found = {str(row["id"]): row for row in rows}
        this = found.get(str(complaint_id))
        main = found.get(str(body.into_id))
        if not this or not main:
            raise HTTPException(status_code=404, detail="That report is not available.")
        if this["status"] not in REVIEWABLE:
            raise HTTPException(status_code=409, detail="This report has already been handled.")
        if main["status"] in ("rejected", "linked"):
            raise HTTPException(status_code=409, detail="Pick an open report that is not itself a duplicate.")
        connection.execute(
            """
            update public.complaints
            set status = 'linked', duplicate_of = %s, cleanup_task_id = %s,
                citizen_visible_note = 'Someone already reported this spot. It will be cleaned with that report.'
            where id = %s
            """,
            (str(body.into_id), main["cleanup_task_id"], str(complaint_id)),
        )
        if main["status"] == "resolved":
            connection.execute(
                "update public.complaints set status = 'resolved', citizen_visible_note = 'The spot has been cleaned.' where id = %s",
                (str(complaint_id),),
            )
    with _privileged() as connection:
        connection.execute(
            """
            update public.complaint_duplicate_candidates
            set status = 'confirmed', reviewed_by = %s, reviewed_at = now()
            where least(left_complaint_id, right_complaint_id) = least(%s::uuid, %s::uuid)
              and greatest(left_complaint_id, right_complaint_id) = greatest(%s::uuid, %s::uuid)
            """,
            (user.id, str(complaint_id), str(body.into_id), str(complaint_id), str(body.into_id)),
        )
    return {"merged": True}


@router.get("/complaints/{complaint_id}/similar")
def similar_reports(complaint_id: UUID, user: AuthenticatedUser = Depends(require_manager)) -> list[dict[str, Any]]:
    """Open reports within 150 m submitted in the 7 days around this one."""
    with _as(user) as connection:
        this = connection.execute("select * from public.complaints where id = %s", (str(complaint_id),)).fetchone()
        if not this:
            raise HTTPException(status_code=404, detail="That report is not available.")
        rows = connection.execute(
            """
            select other.id::text, other.reference, other.status, other.description, other.submitted_at,
              round(ST_Distance(other.geom, this.geom))::int as distance_m
            from public.complaints as other, public.complaints as this
            where this.id = %s and other.id <> this.id
              and other.status not in ('rejected', 'linked')
              and other.geom is not null and this.geom is not null
              and ST_DWithin(other.geom, this.geom, 150)
              and other.submitted_at between this.submitted_at - interval '7 days' and this.submitted_at + interval '7 days'
            order by distance_m
            limit 5
            """,
            (str(complaint_id),),
        ).fetchall()
    from app.stage4.routes import STATUS_TITLES

    return [
        {
            "id": row["id"],
            "reference": row["reference"],
            "status_title": STATUS_TITLES[row["status"]],
            "description": row["description"],
            "submitted_at": _iso(row["submitted_at"]),
            "distance_m": row["distance_m"],
        }
        for row in rows
    ]


@router.get("/complaints/{complaint_id}/job")
def complaint_job(complaint_id: UUID, user: AuthenticatedUser = Depends(require_manager)) -> dict[str, Any] | None:
    with _as(user) as connection:
        row = connection.execute(
            """
            select job.* from public.cleanup_jobs as job
            join public.complaints as complaint on complaint.cleanup_task_id = job.id
            where complaint.id = %s
            """,
            (str(complaint_id),),
        ).fetchone()
    return _jobs_out([row])[0] if row else None


@router.get("/complaints/{complaint_id}/after-photo")
def complaint_after_photo(
    complaint_id: UUID,
    user: AuthenticatedUser = Depends(current_user),
    active_settings: Settings = Depends(get_settings),
) -> Response:
    with _as(user) as connection:
        row = connection.execute(
            "select status, cleanup_task_id from public.complaints where id = %s", (str(complaint_id),)
        ).fetchone()
    if not row or row["status"] != "resolved" or not row["cleanup_task_id"]:
        raise HTTPException(status_code=404, detail="No after photo yet.")
    with _privileged() as connection:
        job = connection.execute(
            "select after_photo_path from public.cleanup_jobs where id = %s and status = 'completed'",
            (str(row["cleanup_task_id"]),),
        ).fetchone()
    if not job or not job["after_photo_path"]:
        raise HTTPException(status_code=404, detail="No after photo yet.")
    return _photo(active_settings, job["after_photo_path"])


def _photo(active_settings: Settings, path: str) -> Response:
    try:
        body = download_photograph(active_settings, path)
    except StorageUnavailable as exc:
        raise HTTPException(status_code=503, detail="Photos are unavailable right now.") from exc
    return Response(content=body, media_type="image/jpeg", headers={"Cache-Control": "private, max-age=300"})


# --------------------------------------------------------------------------- jobs


class JobUpdate(BaseModel):
    worker_id: UUID | None = None
    driver_id: UUID | None = None
    vehicle_id: UUID | None = None
    clear_vehicle: bool = False
    instructions: str | None = Field(default=None, max_length=500)
    scheduled_for: date | None = None


class NoteBody(BaseModel):
    note: str = Field(min_length=3, max_length=500)


@router.get("/jobs")
def list_jobs(
    status: Literal["open", "awaiting_review", "needs_reassignment", "completed", "all"] = "open",
    user: AuthenticatedUser = Depends(current_user),
) -> list[dict[str, Any]]:
    if not user.has("supervisor", "administrator", "worker", "driver"):
        raise HTTPException(status_code=403, detail="This account has no jobs.")
    clauses = {
        "open": "status in ('assigned', 'in_progress', 'awaiting_review', 'needs_reassignment')",
        "awaiting_review": "status = 'awaiting_review'",
        "needs_reassignment": "status = 'needs_reassignment'",
        "completed": "status = 'completed'",
        "all": "true",
    }
    sql = f"select * from public.cleanup_jobs where {clauses[status]}"
    params: list[Any] = []
    if not user.is_manager:
        sql += " and (worker_id = %s or driver_id = %s)"
        params += [user.id, user.id]
    sql += " order by case status when 'needs_reassignment' then 0 when 'awaiting_review' then 1 when 'in_progress' then 2 when 'assigned' then 3 else 4 end, scheduled_for, created_at desc limit 200"
    with _as(user) as connection:
        rows = connection.execute(sql, params).fetchall()
    return _jobs_out(rows)


@router.get("/jobs/{job_id}")
def read_job(job_id: UUID, user: AuthenticatedUser = Depends(current_user)) -> dict[str, Any]:
    with _as(user) as connection:
        row = _job_visible(user, job_id, connection=connection)
    return _jobs_out([row])[0]


@router.patch("/jobs/{job_id}")
def update_job(job_id: UUID, body: JobUpdate, user: AuthenticatedUser = Depends(require_manager)) -> dict[str, Any]:
    with _privileged() as connection:
        _check_staff(connection, body.worker_id, "worker", "worker")
        _check_staff(connection, body.driver_id, "driver", "driver")
        _check_vehicle(connection, body.vehicle_id)
    with _as(user) as connection:
        row = _job_visible(user, job_id, lock=True, connection=connection)
        if row["status"] in ("completed", "cancelled"):
            raise HTTPException(status_code=409, detail="This job is already closed.")
        worker = str(body.worker_id) if body.worker_id else row["worker_id"]
        driver = row["driver_id"]
        vehicle = row["vehicle_id"]
        if body.clear_vehicle:
            driver, vehicle = None, None
        if body.driver_id:
            driver = str(body.driver_id)
        if body.vehicle_id:
            vehicle = str(body.vehicle_id)
        if (driver is None) != (vehicle is None):
            raise HTTPException(status_code=422, detail="Pick both a driver and a vehicle, or neither.")
        pickup = row["pickup_status"]
        if vehicle is None:
            pickup = "not_needed"
        elif pickup == "not_needed":
            pickup = "pending"
        status = "assigned" if row["status"] == "needs_reassignment" else row["status"]
        connection.execute(
            """
            update public.cleanup_jobs
            set worker_id = %s, driver_id = %s, vehicle_id = %s, pickup_status = %s, status = %s,
                instructions = coalesce(%s, instructions), scheduled_for = coalesce(%s, scheduled_for),
                review_note = case when %s = 'assigned' and status = 'needs_reassignment' then null else review_note end
            where id = %s
            """,
            (
                str(worker) if worker else None,
                str(driver) if driver else None,
                str(vehicle) if vehicle else None,
                pickup,
                status,
                body.instructions.strip() if body.instructions is not None else None,
                body.scheduled_for,
                status,
                str(job_id),
            ),
        )
        row = _job_visible(user, job_id, connection=connection)
    return _jobs_out([row])[0]


@router.post("/jobs/{job_id}/start")
def start_job(job_id: UUID, user: AuthenticatedUser = Depends(current_user)) -> dict[str, Any]:
    with _as(user) as connection:
        row = _job_visible(user, job_id, lock=True, connection=connection)
        if str(row["worker_id"]) != user.id:
            raise HTTPException(status_code=403, detail="This job is assigned to someone else.")
        if row["status"] == "assigned":
            connection.execute(
                "update public.cleanup_jobs set status = 'in_progress', started_at = now() where id = %s",
                (str(job_id),),
            )
        row = _job_visible(user, job_id, connection=connection)
    return _jobs_out([row])[0]


@router.post("/jobs/{job_id}/complete")
async def complete_job(
    job_id: UUID,
    photograph: UploadFile = File(...),
    note: str | None = Form(default=None),
    user: AuthenticatedUser = Depends(current_user),
    active_settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    with _as(user) as connection:
        row = _job_visible(user, job_id, connection=connection)
    if str(row["worker_id"]) != user.id:
        raise HTTPException(status_code=403, detail="This job is assigned to someone else.")
    if row["status"] not in ("assigned", "in_progress"):
        raise HTTPException(status_code=409, detail="This job is not open.")
    payload = await _read_capped_upload(photograph)
    try:
        body, content_type, _w, _h, _digest = prepare_complaint_image(payload, photograph.content_type)
    except ImageRejected as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
    path = f"jobs/{job_id}/{uuid.uuid4()}.jpg"
    try:
        upload_photograph(active_settings, path, body, content_type)
    except StorageUnavailable as exc:
        raise HTTPException(status_code=503, detail="Photos cannot be saved right now.") from exc
    text = (note or "").strip()[:500] or None
    with _as(user) as connection:
        updated = connection.execute(
            """
            update public.cleanup_jobs
            set status = 'awaiting_review', after_photo_path = %s, worker_note = %s, submitted_at = now(),
                started_at = coalesce(started_at, now())
            where id = %s and status in ('assigned', 'in_progress')
            """,
            (path, text, str(job_id)),
        ).rowcount
        if not updated:
            raise HTTPException(status_code=409, detail="This job is not open.")
        row = _job_visible(user, job_id, connection=connection)
    return _jobs_out([row])[0]


@router.post("/jobs/{job_id}/cannot-complete")
def cannot_complete(job_id: UUID, body: NoteBody, user: AuthenticatedUser = Depends(current_user)) -> dict[str, Any]:
    with _as(user) as connection:
        row = _job_visible(user, job_id, lock=True, connection=connection)
        if str(row["worker_id"]) != user.id:
            raise HTTPException(status_code=403, detail="This job is assigned to someone else.")
        if row["status"] not in ("assigned", "in_progress"):
            raise HTTPException(status_code=409, detail="This job is not open.")
        connection.execute(
            "update public.cleanup_jobs set status = 'needs_reassignment', worker_note = %s where id = %s",
            (body.note.strip(), str(job_id)),
        )
        row = _job_visible(user, job_id, connection=connection)
    return _jobs_out([row])[0]


@router.post("/jobs/{job_id}/collected")
def mark_collected(job_id: UUID, user: AuthenticatedUser = Depends(current_user)) -> dict[str, Any]:
    with _as(user) as connection:
        row = _job_visible(user, job_id, lock=True, connection=connection)
        if str(row["driver_id"]) != user.id:
            raise HTTPException(status_code=403, detail="This stop is assigned to another driver.")
        if row["pickup_status"] == "pending":
            connection.execute(
                "update public.cleanup_jobs set pickup_status = 'collected', collected_at = now() where id = %s",
                (str(job_id),),
            )
        row = _job_visible(user, job_id, connection=connection)
    return _jobs_out([row])[0]


@router.post("/jobs/{job_id}/approve")
def approve_job(job_id: UUID, user: AuthenticatedUser = Depends(require_manager)) -> dict[str, Any]:
    with _as(user) as connection:
        row = _job_visible(user, job_id, lock=True, connection=connection)
        if row["status"] != "awaiting_review":
            raise HTTPException(status_code=409, detail="This job is not waiting for approval.")
        if row["pickup_status"] == "pending":
            raise HTTPException(
                status_code=409,
                detail="The driver has not collected the waste yet. Approve once the pickup is marked collected.",
            )
        if row["vehicle_id"]:
            with _privileged() as lookup:
                unloaded = lookup.execute(
                    "select 1 from public.unloadings where job_id = %s", (str(job_id),)
                ).fetchone()
            if not unloaded:
                raise HTTPException(
                    status_code=409,
                    detail="Record where the waste was unloaded before approving this cleanup.",
                )
        connection.execute(
            """
            update public.cleanup_jobs
            set status = 'completed', completed_at = now(), completed_by = %s, review_note = null
            where id = %s and pickup_status <> 'pending'
            """,
            (user.id, str(job_id)),
        )
        connection.execute(
            """
            update public.complaints
            set status = 'resolved', citizen_visible_note = 'The spot has been cleaned. Thank you for reporting it.'
            where cleanup_task_id = %s and status in ('cleanup_task_created', 'linked')
            """,
            (str(job_id),),
        )
        row = _job_visible(user, job_id, connection=connection)
    return _jobs_out([row])[0]


@router.post("/jobs/{job_id}/send-back")
def send_back(job_id: UUID, body: NoteBody, user: AuthenticatedUser = Depends(require_manager)) -> dict[str, Any]:
    with _as(user) as connection:
        row = _job_visible(user, job_id, lock=True, connection=connection)
        if row["status"] != "awaiting_review":
            raise HTTPException(status_code=409, detail="This job is not waiting for approval.")
        connection.execute(
            "update public.cleanup_jobs set status = 'in_progress', review_note = %s where id = %s",
            (body.note.strip(), str(job_id)),
        )
        row = _job_visible(user, job_id, connection=connection)
    return _jobs_out([row])[0]


@router.get("/jobs/{job_id}/before-photo")
def job_before_photo(
    job_id: UUID,
    user: AuthenticatedUser = Depends(current_user),
    active_settings: Settings = Depends(get_settings),
) -> Response:
    with _as(user) as connection:
        row = _job_visible(user, job_id, connection=connection)
    with _privileged() as connection:
        image = connection.execute(
            "select storage_path from public.complaint_images where complaint_id = %s order by created_at limit 1",
            (str(row["complaint_id"]),),
        ).fetchone()
    if not image:
        raise HTTPException(status_code=404, detail="No photo.")
    return _photo(active_settings, image["storage_path"])


@router.get("/jobs/{job_id}/after-photo")
def job_after_photo(
    job_id: UUID,
    user: AuthenticatedUser = Depends(current_user),
    active_settings: Settings = Depends(get_settings),
) -> Response:
    with _as(user) as connection:
        row = _job_visible(user, job_id, connection=connection)
    if not row["after_photo_path"]:
        raise HTTPException(status_code=404, detail="No after photo yet.")
    return _photo(active_settings, row["after_photo_path"])


# --------------------------------------------------------------------------- driver


class IssueBody(BaseModel):
    description: str = Field(min_length=3, max_length=500)


def _driver_vehicle(connection, user: AuthenticatedUser) -> dict[str, Any] | None:
    return connection.execute(
        "select * from public.fleet_vehicles where driver_id = %s and status <> 'retired' limit 1",
        (user.id,),
    ).fetchone()


@router.get("/driver/route")
def driver_route(
    lat: float | None = Query(default=None, ge=-90, le=90),
    lng: float | None = Query(default=None, ge=-180, le=180),
    user: AuthenticatedUser = Depends(current_user),
) -> dict[str, Any]:
    if "driver" not in user.roles:
        raise HTTPException(status_code=403, detail="Only a driver has a route.")
    with _as(user) as connection:
        vehicle = _driver_vehicle(connection, user)
        rows = connection.execute(
            """
            select * from public.cleanup_jobs
            where driver_id = %s and status not in ('completed', 'cancelled')
              and scheduled_for <= %s
            """,
            (user.id, _today()),
        ).fetchall()
    stops = _jobs_out(rows)
    waiting_pickup = [stop for stop in stops if stop["pickup_status"] == "pending"]
    waiting_unload = [
        stop for stop in stops if stop["pickup_status"] == "collected" and not stop["unloaded"]
    ]
    done = [stop for stop in stops if stop["pickup_status"] == "collected" and stop["unloaded"]]
    start = (lat, lng) if lat is not None and lng is not None else None
    ordered = order_stops(waiting_pickup, start) + waiting_unload
    with _privileged() as connection:
        routine = connection.execute(
            """
            select duty.title, duty.street_notes, duty.kind, run.status
            from public.duty_runs as run
            join public.routine_duties as duty on duty.id = run.duty_id
            where run.assignee_id = %s and run.service_date = %s
            order by duty.title
            """,
            (user.id, _today()),
        ).fetchall()
    return {
        "vehicle": (
            {
                "id": str(vehicle["id"]),
                "registration": vehicle["registration"],
                "type_label": VEHICLE_LABELS[vehicle["vehicle_type"]],
                "status": vehicle["status"],
            }
            if vehicle
            else None
        ),
        "stops": ordered,
        "collected": done,
        "routine": [dict(item) for item in routine],
        "order_note": "Extra pickups are listed nearby-first. That order is not a road distance. Use Directions for the drive.",
    }


@router.get("/driver/vehicle")
def driver_vehicle(user: AuthenticatedUser = Depends(current_user)) -> dict[str, Any] | None:
    if "driver" not in user.roles:
        raise HTTPException(status_code=403, detail="Only a driver has a vehicle.")
    with _as(user) as connection:
        vehicle = _driver_vehicle(connection, user)
        if not vehicle:
            return None
        issues = connection.execute(
            """
            select id::text, description, status, created_at from public.vehicle_issues
            where vehicle_id = %s order by created_at desc limit 5
            """,
            (str(vehicle["id"]),),
        ).fetchall()
    return {
        "id": str(vehicle["id"]),
        "registration": vehicle["registration"],
        "type_label": VEHICLE_LABELS[vehicle["vehicle_type"]],
        "status": vehicle["status"],
        "notes": vehicle["notes"],
        "issues": [{**issue, "created_at": _iso(issue["created_at"])} for issue in issues],
    }


@router.post("/driver/vehicle/issue", status_code=201)
def report_vehicle_issue(body: IssueBody, user: AuthenticatedUser = Depends(current_user)) -> dict[str, Any]:
    if "driver" not in user.roles:
        raise HTTPException(status_code=403, detail="Only a driver can report a vehicle problem.")
    with _as(user) as connection:
        vehicle = _driver_vehicle(connection, user)
        if not vehicle:
            raise HTTPException(status_code=409, detail="No vehicle is assigned to you.")
        connection.execute(
            "insert into public.vehicle_issues (vehicle_id, reported_by, description) values (%s, %s, %s)",
            (str(vehicle["id"]), user.id, body.description.strip()),
        )
    with _privileged() as connection:
        connection.execute(
            "update public.fleet_vehicles set status = 'under_repair' where id = %s", (str(vehicle["id"]),)
        )
        connection.execute(
            "update public.vehicle_locations set sharing = false where vehicle_id = %s", (str(vehicle["id"]),)
        )
        affected = connection.execute(
            """
            update public.cleanup_jobs
            set status = 'needs_reassignment', review_note = 'The vehicle for this job broke down.'
            where vehicle_id = %s and status in ('assigned', 'in_progress') and pickup_status = 'pending'
            """,
            (str(vehicle["id"]),),
        ).rowcount
    return {"reported": True, "jobs_needing_reassignment": affected}


# --------------------------------------------------------------------------- vehicles


class VehicleCreate(BaseModel):
    registration: str = Field(min_length=2, max_length=20)
    vehicle_type: Literal["auto_tipper", "compactor", "tractor", "pushcart", "other"]
    driver_id: UUID | None = None
    notes: str | None = Field(default=None, max_length=300)


class VehicleUpdate(BaseModel):
    registration: str | None = Field(default=None, min_length=2, max_length=20)
    vehicle_type: Literal["auto_tipper", "compactor", "tractor", "pushcart", "other"] | None = None
    driver_id: UUID | None = None
    clear_driver: bool = False
    status: Literal["available", "under_repair", "retired"] | None = None
    notes: str | None = Field(default=None, max_length=300)
    capacity_note: str | None = Field(default=None, max_length=200)
    waste_streams: list[str] | None = None
    helper_id: UUID | None = None
    clear_helper: bool = False
    home_ward_id: UUID | None = None
    service_provider_id: UUID | None = None


def _vehicle_rows(connection, vehicle_id: str | None = None) -> list[dict[str, Any]]:
    rows = connection.execute(
        """
        select vehicle.*, profile.display_name as driver_name, helper.display_name as helper_name,
          ward.name as home_ward_name, provider.name as provider_name, corp.name as corporation,
          loc.sharing, loc.latitude as loc_lat, loc.recorded_at as loc_at,
          (select count(*) from public.vehicle_issues as issue
            where issue.vehicle_id = vehicle.id and issue.status = 'open') as open_issues
        from public.fleet_vehicles as vehicle
        left join public.profiles as profile on profile.id = vehicle.driver_id
        left join public.profiles as helper on helper.id = vehicle.helper_id
        left join public.gba_wards as ward on ward.id = vehicle.home_ward_id
        left join public.service_providers as provider on provider.id = vehicle.service_provider_id
        left join public.corporations as corp on corp.id = ward.corporation_id
        left join public.vehicle_locations as loc on loc.vehicle_id = vehicle.id
        where (%s::uuid is null or vehicle.id = %s::uuid)
        order by vehicle.status = 'retired', vehicle.registration
        """,
        (vehicle_id, vehicle_id),
    ).fetchall()
    return [
        {
            "id": str(row["id"]),
            "registration": row["registration"],
            "vehicle_type": row["vehicle_type"],
            "type_label": VEHICLE_LABELS[row["vehicle_type"]],
            "status": row["status"],
            "driver_id": str(row["driver_id"]) if row["driver_id"] else None,
            "driver_name": row["driver_name"],
            "notes": row["notes"],
            "open_issues": int(row["open_issues"]),
            "waste_streams": list(row["waste_streams"] or []),
            "capacity_note": row["capacity_note"],
            "helper_id": str(row["helper_id"]) if row["helper_id"] else None,
            "helper_name": row["helper_name"],
            "home_ward_id": str(row["home_ward_id"]) if row["home_ward_id"] else None,
            "home_ward_name": row["home_ward_name"],
            "service_provider_id": str(row["service_provider_id"]) if row["service_provider_id"] else None,
            "provider_name": row["provider_name"],
            "corporation": row["corporation"],
            "record_class": row["record_class"],
            "tracking": _tracking_state(row),
        }
        for row in rows
    ]


def _tracking_state(row: dict[str, Any]) -> str:
    """Same thresholds as the live map (ops.routes): live <= 45 s, stale <= 180 s."""
    if not row.get("sharing"):
        return "not_sharing"
    if row.get("loc_lat") is None or row.get("loc_at") is None:
        return "waiting"
    age = (datetime.now(timezone.utc) - row["loc_at"]).total_seconds()
    return "live" if age <= 45 else "stale" if age <= 180 else "offline"


@router.get("/vehicles")
def list_vehicles(user: AuthenticatedUser = Depends(require_manager)) -> list[dict[str, Any]]:
    with _privileged() as connection:
        return _vehicle_rows(connection)


@router.post("/vehicles", status_code=201)
def create_vehicle(body: VehicleCreate, user: AuthenticatedUser = Depends(require_admin)) -> dict[str, Any]:
    with _privileged() as connection:
        _check_staff(connection, body.driver_id, "driver", "driver")
    try:
        with _as(user) as connection:
            row = connection.execute(
                """
                insert into public.fleet_vehicles (registration, vehicle_type, driver_id, notes)
                values (%s, %s, %s, %s) returning id
                """,
                (
                    body.registration.strip().upper(),
                    body.vehicle_type,
                    str(body.driver_id) if body.driver_id else None,
                    (body.notes or "").strip() or None,
                ),
            ).fetchone()
            return _vehicle_rows(connection, str(row["id"]))[0]
    except pg_errors.UniqueViolation as exc:
        raise HTTPException(
            status_code=409, detail="That registration already exists, or that driver already has a vehicle."
        ) from exc


@router.patch("/vehicles/{vehicle_id}")
def update_vehicle(
    vehicle_id: UUID, body: VehicleUpdate, user: AuthenticatedUser = Depends(require_manager)
) -> dict[str, Any]:
    admin = "administrator" in user.roles
    if not admin and (
        body.registration or body.vehicle_type or body.driver_id or body.clear_driver or body.notes is not None
        or body.capacity_note is not None or body.waste_streams is not None or body.helper_id or body.clear_helper or body.home_ward_id
        or body.service_provider_id
    ):
        raise HTTPException(status_code=403, detail="Only an administrator can edit vehicle details.")
    with _privileged() as connection:
        _check_staff(connection, body.driver_id, "driver", "driver")
        _check_staff(connection, body.helper_id, "worker", "helper")
    sets: list[str] = []
    params: list[Any] = []
    if body.registration:
        sets.append("registration = %s")
        params.append(body.registration.strip().upper())
    if body.vehicle_type:
        sets.append("vehicle_type = %s")
        params.append(body.vehicle_type)
    if body.clear_driver:
        sets.append("driver_id = null")
    elif body.driver_id:
        sets.append("driver_id = %s")
        params.append(str(body.driver_id))
    if body.status:
        sets.append("status = %s")
        params.append(body.status)
    if body.notes is not None:
        sets.append("notes = %s")
        params.append(body.notes.strip() or None)
    if body.capacity_note is not None:
        sets.append("capacity_note = %s")
        params.append(body.capacity_note.strip() or None)
    if body.waste_streams is not None:
        sets.append("waste_streams = %s")
        params.append(body.waste_streams)
    if body.clear_helper:
        sets.append("helper_id = null")
    elif body.helper_id:
        sets.append("helper_id = %s")
        params.append(str(body.helper_id))
    if body.home_ward_id:
        sets.append("home_ward_id = %s")
        params.append(str(body.home_ward_id))
    if body.service_provider_id:
        sets.append("service_provider_id = %s")
        params.append(str(body.service_provider_id))
    if body.waste_streams is not None and not set(body.waste_streams) <= {"wet", "dry", "sanitary", "special_care", "construction_demolition"}:
        raise HTTPException(status_code=422, detail="Choose waste types from the list.")
    if not sets:
        raise HTTPException(status_code=422, detail="Nothing to change.")
    try:
        with _as(user) as connection:
            updated = connection.execute(
                f"update public.fleet_vehicles set {', '.join(sets)} where id = %s",
                [*params, str(vehicle_id)],
            ).rowcount
            if not updated:
                raise HTTPException(status_code=404, detail="That vehicle was not found.")
            if body.status == "available":
                connection.execute(
                    """
                    update public.vehicle_issues set status = 'resolved', resolved_at = now(), resolved_by = %s
                    where vehicle_id = %s and status = 'open'
                    """,
                    (user.id, str(vehicle_id)),
                )
            if body.clear_driver or body.driver_id or body.status in ("under_repair", "retired"):
                with _privileged() as lookup:
                    lookup.execute(
                        "update public.vehicle_locations set sharing = false where vehicle_id = %s",
                        (str(vehicle_id),),
                    )
            if body.status in ("under_repair", "retired"):
                connection.execute(
                    """
                    update public.cleanup_jobs
                    set status = 'needs_reassignment', review_note = 'The vehicle for this job is out of service.'
                    where vehicle_id = %s and status in ('assigned', 'in_progress') and pickup_status = 'pending'
                    """,
                    (str(vehicle_id),),
                )
        with _privileged() as connection:
            return _vehicle_rows(connection, str(vehicle_id))[0]
    except pg_errors.UniqueViolation as exc:
        raise HTTPException(
            status_code=409, detail="That registration already exists, or that driver already has a vehicle."
        ) from exc


@router.get("/vehicle-issues")
def list_vehicle_issues(user: AuthenticatedUser = Depends(require_manager)) -> list[dict[str, Any]]:
    with _privileged() as connection:
        rows = connection.execute(
            """
            select issue.id::text, issue.description, issue.created_at, vehicle.id::text as vehicle_id,
              vehicle.registration, profile.display_name as reported_by
            from public.vehicle_issues as issue
            join public.fleet_vehicles as vehicle on vehicle.id = issue.vehicle_id
            join public.profiles as profile on profile.id = issue.reported_by
            where issue.status = 'open'
            order by issue.created_at desc
            """
        ).fetchall()
    return [{**row, "created_at": _iso(row["created_at"])} for row in rows]


# --------------------------------------------------------------------------- administrator: people


class PersonCreate(BaseModel):
    display_name: str = Field(min_length=2, max_length=80)
    email: str = Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$", max_length=254)
    password: str = Field(min_length=8, max_length=72)
    role: Literal["worker", "driver", "supervisor", "administrator"]
    phone: str | None = Field(default=None, max_length=20)


class PersonUpdate(BaseModel):
    display_name: str | None = Field(default=None, min_length=2, max_length=80)
    role: Literal["citizen", "worker", "driver", "supervisor", "administrator"] | None = None
    phone: str | None = Field(default=None, max_length=20)
    active: bool | None = None


def _people_rows(connection, person_id: str | None = None) -> list[dict[str, Any]]:
    rows = connection.execute(
        """
        select profile.id::text, profile.display_name, profile.phone, profile.active, profile.on_duty,
          profile.created_at, users.email, detail.designation, detail.employment_type, profile.reviews_unassigned,
          profile.record_class, ward.name as home_ward_name, ward.ward_no as home_ward_no, corp.name as corporation,
          provider.name as provider_name,
          (select string_agg(vehicle.registration, ', ' order by vehicle.registration) from public.fleet_vehicles as vehicle
            where (vehicle.driver_id = profile.id or vehicle.helper_id = profile.id) and vehicle.status <> 'retired') as vehicles,
          (select string_agg(coalesce('Ward ' || sw.ward_no || ' ', '') || sw.name, ', ' order by sw.name)
            from (select w.ward_no, w.name from public.supervisor_wards as link join public.gba_wards as w on w.id = link.ward_id
                  where link.user_id = profile.id order by w.name limit 3) as sw) as supervised_sample,
          (select count(*) from public.supervisor_wards as link where link.user_id = profile.id) as supervised_count,
          coalesce(array(
            select role.name from public.user_roles as link
            join public.roles as role on role.id = link.role_id
            where link.user_id = profile.id
          ), '{}') as roles
        from public.profiles as profile
        left join auth.users as users on users.id = profile.id
        left join public.staff_details as detail on detail.user_id = profile.id
        left join public.gba_wards as ward on ward.id = detail.home_ward_id
        left join public.corporations as corp on corp.id = ward.corporation_id
        left join public.service_providers as provider on provider.id = detail.service_provider_id
        where (%s::uuid is null or profile.id = %s::uuid)
        order by profile.created_at desc
        """,
        (person_id, person_id),
    ).fetchall()
    order = ["administrator", "supervisor", "driver", "worker", "citizen"]
    result = []
    for row in rows:
        roles = list(row["roles"] or [])
        main = next((name for name in order if name in roles), "citizen")
        result.append(
            {
                "id": row["id"],
                "display_name": row["display_name"],
                "email": row["email"],
                "phone": row["phone"],
                "active": row["active"],
                "on_duty": row["on_duty"],
                "role": main,
                "designation": row["designation"],
                "employment_type": row["employment_type"],
                "reviews_unassigned": bool(row["reviews_unassigned"]),
                "record_class": row["record_class"],
                "home_ward": (f"Ward {row['home_ward_no']} · " if row["home_ward_no"] else "") + row["home_ward_name"] if row["home_ward_name"] else None,
                "corporation": row["corporation"],
                "provider_name": row["provider_name"],
                "vehicles": row["vehicles"],
                "supervised_wards": int(row["supervised_count"]),
                "supervised_sample": row["supervised_sample"],
                "created_at": _iso(row["created_at"]),
            }
        )
    return result


def _set_role(connection, person_id: str, role: str) -> None:
    role_row = connection.execute("select id from public.roles where name = %s", (role,)).fetchone()
    if not role_row:
        raise HTTPException(status_code=422, detail="Unknown role.")
    connection.execute("delete from public.user_roles where user_id = %s", (person_id,))
    connection.execute(
        "insert into public.user_roles (user_id, role_id) values (%s, %s)", (person_id, role_row["id"])
    )


@router.get("/people")
def list_people(
    role: Literal["citizen", "worker", "driver", "supervisor", "administrator"] | None = None,
    user: AuthenticatedUser = Depends(require_admin),
) -> list[dict[str, Any]]:
    with _privileged() as connection:
        rows = _people_rows(connection)
    return [row for row in rows if role is None or row["role"] == role]


@router.post("/people", status_code=201)
def create_person(
    body: PersonCreate,
    user: AuthenticatedUser = Depends(require_admin),
    active_settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    key = active_settings.supabase_service_role_key
    if not key:
        raise HTTPException(status_code=503, detail="Account creation is not configured on the server.")
    headers = {"apikey": key, "Content-Type": "application/json"}
    if key.startswith("eyJ"):
        headers["Authorization"] = f"Bearer {key}"
    try:
        response = httpx.post(
            f"{active_settings.supabase_url.rstrip('/')}/auth/v1/admin/users",
            headers=headers,
            json={
                "email": str(body.email).strip().lower(),
                "password": body.password,
                "email_confirm": True,
                "user_metadata": {"display_name": body.display_name.strip()},
            },
            timeout=15,
        )
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail="The account service did not answer.") from exc
    if response.status_code == 422 or "already" in response.text.lower():
        raise HTTPException(status_code=409, detail="That email is already registered.")
    if response.status_code >= 400:
        raise HTTPException(status_code=502, detail="The account could not be created.")
    person_id = str(response.json()["id"])
    with _privileged() as connection:
        connection.execute(
            "update public.profiles set display_name = %s, phone = %s where id = %s",
            (body.display_name.strip(), (body.phone or "").strip() or None, person_id),
        )
        _set_role(connection, person_id, body.role)
        connection.execute(
            "insert into public.audit_logs (actor_id, action, entity, snapshot) values (%s, 'person.created', 'profiles', jsonb_build_object('id', %s::text, 'role', %s::text))",
            (user.id, person_id, body.role),
        )
        return _people_rows(connection, person_id)[0]


@router.patch("/people/{person_id}")
def update_person(person_id: UUID, body: PersonUpdate, user: AuthenticatedUser = Depends(require_admin)) -> dict[str, Any]:
    if str(person_id) == user.id and (body.active is False or (body.role and body.role != "administrator")):
        raise HTTPException(status_code=422, detail="You cannot remove your own administrator access.")
    with _privileged() as connection:
        exists = connection.execute("select id from public.profiles where id = %s", (str(person_id),)).fetchone()
        if not exists:
            raise HTTPException(status_code=404, detail="That person was not found.")
        if body.display_name is not None:
            connection.execute(
                "update public.profiles set display_name = %s where id = %s", (body.display_name.strip(), str(person_id))
            )
        if body.phone is not None:
            connection.execute(
                "update public.profiles set phone = %s where id = %s", (body.phone.strip() or None, str(person_id))
            )
        if body.active is not None:
            connection.execute("update public.profiles set active = %s where id = %s", (body.active, str(person_id)))
            if not body.active:
                connection.execute(
                    """
                    update public.cleanup_jobs set status = 'needs_reassignment',
                      review_note = 'The assigned person is no longer active.'
                    where (worker_id = %s or driver_id = %s) and status in ('assigned', 'in_progress')
                    """,
                    (str(person_id), str(person_id)),
                )
                connection.execute(
                    "update public.fleet_vehicles set driver_id = null where driver_id = %s", (str(person_id),)
                )
                connection.execute(
                    "update public.vehicle_locations set sharing = false where driver_id = %s", (str(person_id),)
                )
        if body.role is not None:
            _set_role(connection, str(person_id), body.role)
        connection.execute(
            "insert into public.audit_logs (actor_id, action, entity, snapshot) values (%s, 'person.updated', 'profiles', %s::jsonb)",
            (user.id, json.dumps({"id": str(person_id), **body.model_dump(exclude_none=True)})),
        )
        return _people_rows(connection, str(person_id))[0]
