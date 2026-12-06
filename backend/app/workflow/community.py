"""Citizen feedback, nearby reports, the public cleanup map, and assignment suggestions (D40)."""

from __future__ import annotations

import time
from datetime import datetime, timedelta, timezone
from typing import Any, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from app.deps import AuthenticatedUser, current_user, require_manager
from app.workflow.routes import _as, _distance_m, _iso, _privileged

router = APIRouter()

REOPEN_WINDOW = timedelta(days=14)
MAX_REOPENS = 2

# Bengaluru, matching the service area used for reports.
LAT_RANGE = (12.80, 13.20)
LNG_RANGE = (77.40, 77.85)

# Vehicle preference by waste type. Construction debris is not given to an
# ordinary auto-tipper (docs/REGULATORY_FRAMEWORK.md); a tractor or other
# heavy vehicle is preferred.
VEHICLE_PREFERENCE: dict[str, list[str]] = {
    "construction_demolition": ["tractor", "other", "compactor"],
    "wet": ["auto_tipper", "compactor", "pushcart"],
    "dry": ["auto_tipper", "compactor", "pushcart"],
    "uncertain": ["auto_tipper", "compactor", "tractor"],
    "sanitary": ["auto_tipper", "compactor"],
    "special_care": ["auto_tipper", "other"],
}
VEHICLE_LABELS = {
    "auto_tipper": "auto tipper",
    "compactor": "compactor",
    "tractor": "tractor",
    "pushcart": "pushcart",
    "other": "vehicle",
}


# --------------------------------------------------------------------------- citizen feedback


class FeedbackBody(BaseModel):
    verdict: Literal["clean", "still_dirty"]
    comment: str | None = Field(default=None, max_length=500)


def _feedback_state(connection, complaint: dict[str, Any], user_id: str) -> dict[str, Any]:
    job = None
    if complaint["cleanup_task_id"]:
        job = connection.execute(
            "select id, status, completed_at from public.cleanup_jobs where id = %s",
            (str(complaint["cleanup_task_id"]),),
        ).fetchone()
    rows = connection.execute(
        """
        select verdict, comment, created_at, job_id from public.report_feedback
        where complaint_id = %s and reporter_id = %s order by created_at desc
        """,
        (str(complaint["id"]), user_id),
    ).fetchall()
    reopens = sum(1 for row in rows if row["verdict"] == "still_dirty")
    completed_at = job["completed_at"] if job else None
    answered = next(
        (row for row in rows if job and row["job_id"] == job["id"] and completed_at and row["created_at"] >= completed_at),
        None,
    )
    within_window = bool(completed_at and datetime.now(timezone.utc) - completed_at <= REOPEN_WINDOW)
    can_answer = complaint["status"] == "resolved" and job is not None and job["status"] == "completed" and answered is None
    return {
        "can_answer": can_answer,
        "can_reopen": can_answer and within_window and reopens < MAX_REOPENS,
        "answer": answered["verdict"] if answered else None,
        "reopened": reopens,
        "reopen_in_progress": bool(rows and rows[0]["verdict"] == "still_dirty" and complaint["status"] != "resolved"),
    }


@router.get("/complaints/{complaint_id}/feedback")
def read_feedback(complaint_id: UUID, user: AuthenticatedUser = Depends(current_user)) -> dict[str, Any]:
    with _privileged() as connection:
        complaint = connection.execute(
            "select id, reporter_id, status, cleanup_task_id from public.complaints where id = %s",
            (str(complaint_id),),
        ).fetchone()
        if not complaint or str(complaint["reporter_id"]) != user.id:
            raise HTTPException(status_code=404, detail="That report is not available.")
        return _feedback_state(connection, complaint, user.id)


@router.post("/complaints/{complaint_id}/feedback")
def give_feedback(complaint_id: UUID, body: FeedbackBody, user: AuthenticatedUser = Depends(current_user)) -> dict[str, Any]:
    comment = (body.comment or "").strip() or None
    with _privileged() as connection:
        complaint = connection.execute(
            "select id, reporter_id, status, cleanup_task_id from public.complaints where id = %s for update",
            (str(complaint_id),),
        ).fetchone()
        if not complaint or str(complaint["reporter_id"]) != user.id:
            raise HTTPException(status_code=404, detail="That report is not available.")
        state = _feedback_state(connection, complaint, user.id)
        if not state["can_answer"]:
            raise HTTPException(status_code=409, detail="This report is not waiting for your answer.")
        if body.verdict == "still_dirty" and not state["can_reopen"]:
            raise HTTPException(
                status_code=409,
                detail="This report can no longer be reopened here. Please send a new report with a fresh photo.",
            )
        job_id = str(complaint["cleanup_task_id"])
        connection.execute(
            """
            insert into public.report_feedback (complaint_id, job_id, reporter_id, verdict, comment)
            values (%s, %s, %s, %s, %s)
            """,
            (str(complaint_id), job_id, user.id, body.verdict, comment),
        )
        if body.verdict == "still_dirty":
            note = "The citizen says the spot is still not clean."
            if comment:
                note += f" “{comment[:300]}”"
            connection.execute(
                """
                update public.cleanup_jobs
                set status = 'needs_reassignment', review_note = %s, worker_note = null, completed_at = null, completed_by = null,
                    pickup_status = case when vehicle_id is null then 'not_needed' else 'pending' end,
                    collected_at = null
                where id = %s and status = 'completed'
                """,
                (note[:500], job_id),
            )
            connection.execute(
                """
                update public.complaints
                set status = 'cleanup_task_created',
                    citizen_visible_note = 'Thanks for telling us. The cleanup has been reopened and a crew will be sent back.'
                where cleanup_task_id = %s and status = 'resolved'
                """,
                (job_id,),
            )
        refreshed = connection.execute(
            "select id, reporter_id, status, cleanup_task_id from public.complaints where id = %s",
            (str(complaint_id),),
        ).fetchone()
        _PUBLIC_CACHE.clear()
        return _feedback_state(connection, refreshed, user.id)


# --------------------------------------------------------------------------- nearby reports


@router.get("/public/nearby")
def nearby_open_reports(
    lat: float = Query(..., ge=-90, le=90),
    lng: float = Query(..., ge=-180, le=180),
    user: AuthenticatedUser = Depends(current_user),
) -> dict[str, Any]:
    """How many open reports already exist within 100 m. A count only, so a citizen can see the spot is known."""

    with _privileged() as connection:
        row = connection.execute(
            """
            select
              count(*) filter (where status in ('submitted', 'under_review', 'needs_clarification', 'verified')) as waiting,
              count(*) filter (where status in ('cleanup_task_created', 'linked')) as being_cleaned
            from public.complaints
            where geom is not null
              and status not in ('rejected', 'resolved')
              and submitted_at > now() - interval '30 days'
              and ST_DWithin(geom, ST_SetSRID(ST_MakePoint(%s, %s), 4326)::geography, 100)
            """,
            (lng, lat),
        ).fetchone()
    waiting, being_cleaned = int(row["waiting"]), int(row["being_cleaned"])
    return {"open": waiting + being_cleaned, "waiting": waiting, "being_cleaned": being_cleaned, "radius_m": 100}


# --------------------------------------------------------------------------- public map

_PUBLIC_CACHE: dict[str, tuple[float, Any]] = {}
CELL = 0.005  # about 550 m. Points are snapped to a grid so no report can be located exactly.


@router.get("/public/map")
def public_map(days: int = Query(default=90, ge=7, le=365)) -> dict[str, Any]:
    """Report activity across Bengaluru in grid cells of roughly 550 m. Counts only."""

    key = f"map:{days}"
    cached = _PUBLIC_CACHE.get(key)
    if cached and time.monotonic() - cached[0] < 60:
        return cached[1]
    with _privileged() as connection:
        rows = connection.execute(
            """
            select
              floor(latitude / %(cell)s) as gy,
              floor(longitude / %(cell)s) as gx,
              count(*) filter (where status = 'resolved') as cleaned,
              count(*) filter (where status in ('cleanup_task_created', 'linked')) as in_progress,
              count(*) filter (where status in ('submitted', 'under_review', 'needs_clarification', 'verified')) as waiting
            from public.complaints
            where submitted_at > now() - make_interval(days => %(days)s)
              and status <> 'rejected'
              and latitude between %(lat0)s and %(lat1)s
              and longitude between %(lng0)s and %(lng1)s
            group by 1, 2
            """,
            {"cell": CELL, "days": days, "lat0": LAT_RANGE[0], "lat1": LAT_RANGE[1], "lng0": LNG_RANGE[0], "lng1": LNG_RANGE[1]},
        ).fetchall()
        confirmed = connection.execute(
            "select count(*) as n from public.report_feedback where verdict = 'clean' and created_at > now() - make_interval(days => %s)",
            (days,),
        ).fetchone()["n"]
    cells = [
        {
            "lat": round((float(row["gy"]) + 0.5) * CELL, 4),
            "lng": round((float(row["gx"]) + 0.5) * CELL, 4),
            "cleaned": int(row["cleaned"]),
            "in_progress": int(row["in_progress"]),
            "waiting": int(row["waiting"]),
        }
        for row in rows
    ]
    totals = {
        "cleaned": sum(cell["cleaned"] for cell in cells),
        "in_progress": sum(cell["in_progress"] for cell in cells),
        "waiting": sum(cell["waiting"] for cell in cells),
        "confirmed_clean": int(confirmed),
    }
    value = {"days": days, "cell_m": 550, "cells": cells, "totals": totals}
    _PUBLIC_CACHE[key] = (time.monotonic(), value)
    return value


# --------------------------------------------------------------------------- assignment suggestion


def _needs_vehicle(stream: str | None, size: str | None) -> tuple[bool, str]:
    if stream == "construction_demolition":
        return True, "Construction debris is heavy, so it needs a vehicle."
    if size == "large":
        return True, "The citizen marked this as a large pile."
    if size == "small":
        return False, "A small pile can be cleared by the worker alone."
    if size == "medium":
        return True, "A medium pile usually needs to be taken away."
    return False, "No size was given, so no vehicle is suggested. Add one if the photo shows a big pile."


@router.get("/complaints/{complaint_id}/suggestion")
def suggest_assignment(complaint_id: UUID, user: AuthenticatedUser = Depends(require_manager)) -> dict[str, Any]:
    """Suggest a worker, and a driver with a suitable vehicle when one is needed.

    Workers are ranked by today's open jobs and how close their other open jobs are.
    Vehicles are ranked by how well their type suits the waste, then by the driver's pending pickups.
    A supervisor always makes the final choice.
    """

    with _as(user) as connection:
        report = connection.execute(
            "select id, latitude, longitude, waste_stream, quantity_category from public.complaints where id = %s",
            (str(complaint_id),),
        ).fetchone()
    if not report:
        raise HTTPException(status_code=404, detail="That report is not available.")
    here = (report["latitude"], report["longitude"])
    stream, size = report["waste_stream"], report["quantity_category"]
    with _privileged() as connection:
        workers = connection.execute(
            """
            select profile.id::text, profile.display_name
            from public.profiles as profile
            join public.user_roles as link on link.user_id = profile.id
            join public.roles as role on role.id = link.role_id
            where role.name = 'worker' and profile.active and profile.on_duty
            """
        ).fetchall()
        open_jobs = connection.execute(
            """
            select worker_id::text, driver_id::text, latitude, longitude, pickup_status
            from public.cleanup_jobs where status in ('assigned', 'in_progress', 'awaiting_review')
            """
        ).fetchall()
        vehicles = connection.execute(
            """
            select vehicle.id::text, vehicle.registration, vehicle.vehicle_type, vehicle.driver_id::text, profile.display_name
            from public.fleet_vehicles as vehicle
            join public.profiles as profile on profile.id = vehicle.driver_id
            where vehicle.status = 'available' and profile.active and profile.on_duty
            """
        ).fetchall()

    notes: list[str] = []
    if stream == "special_care":
        notes.append("The citizen marked this as possibly hazardous. Check the photo and send a worker with safety gear.")
    if stream == "sanitary":
        notes.append("Sanitary waste. Make sure the worker has gloves and a mask.")

    worker_choice = None
    best_score = None
    for person in workers:
        mine = [job for job in open_jobs if job["worker_id"] == person["id"]]
        nearest = min((_distance_m(here, (job["latitude"], job["longitude"])) for job in mine), default=None)
        # One open job weighs about the same as 2 km of travel to reach this spot.
        score = len(mine) * 2000 + (nearest if nearest is not None else 1500)
        if best_score is None or score < best_score:
            best_score = score
            parts = [f"{len(mine)} open job{'s' if len(mine) != 1 else ''}"]
            if nearest is not None and nearest < 3000:
                parts.append(f"already working {nearest / 1000:.1f} km away")
            worker_choice = {"id": person["id"], "name": person["display_name"], "reason": ", ".join(parts).capitalize() + "."}
    if worker_choice is None:
        notes.append("No worker is on duty right now.")

    needs_vehicle, vehicle_reason = _needs_vehicle(stream, size)
    vehicle_choice = None
    if needs_vehicle:
        preference = VEHICLE_PREFERENCE.get(stream or "uncertain", VEHICLE_PREFERENCE["uncertain"])
        ranked = sorted(
            vehicles,
            key=lambda vehicle: (
                preference.index(vehicle["vehicle_type"]) if vehicle["vehicle_type"] in preference else len(preference),
                sum(1 for job in open_jobs if job["driver_id"] == vehicle["driver_id"] and job["pickup_status"] == "pending"),
            ),
        )
        if ranked:
            pick = ranked[0]
            pending = sum(1 for job in open_jobs if job["driver_id"] == pick["driver_id"] and job["pickup_status"] == "pending")
            suits = pick["vehicle_type"] in preference[:2]
            label = VEHICLE_LABELS.get(pick["vehicle_type"], "vehicle")
            reason = f"{label.capitalize()} {'suits this waste' if suits else 'is the closest match available'}; driver has {pending} pickup{'s' if pending != 1 else ''} waiting."
            vehicle_choice = {
                "vehicle_id": pick["id"],
                "registration": pick["registration"],
                "vehicle_type": pick["vehicle_type"],
                "driver_id": pick["driver_id"],
                "driver_name": pick["display_name"],
                "reason": reason,
            }
            if stream == "construction_demolition" and pick["vehicle_type"] == "auto_tipper":
                notes.append("Only an auto tipper is free. Debris is better moved by a tractor or a heavier vehicle.")
        else:
            notes.append("No vehicle with an on-duty driver is free right now.")

    return {
        "worker": worker_choice,
        "needs_vehicle": needs_vehicle,
        "vehicle_reason": vehicle_reason,
        "vehicle": vehicle_choice,
        "notes": notes,
        "generated_at": _iso(datetime.now(timezone.utc)),
    }
