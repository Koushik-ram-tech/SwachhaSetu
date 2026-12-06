"""Citizen feedback, nearby reports, the public cleanup map, and assignment suggestions (D40)."""

from __future__ import annotations

import time
from datetime import datetime, timedelta, timezone
from typing import Any, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from app.deps import AuthenticatedUser, current_user, require_manager
from app.workflow.routes import _as, _distance_m, _iso, _privileged, _today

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
              and record_class <> 'legacy'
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
              and record_class = 'operational'
              and latitude between %(lat0)s and %(lat1)s
              and longitude between %(lng0)s and %(lng1)s
            group by 1, 2
            """,
            {"cell": CELL, "days": days, "lat0": LAT_RANGE[0], "lat1": LAT_RANGE[1], "lng0": LNG_RANGE[0], "lng1": LNG_RANGE[1]},
        ).fetchall()
        confirmed = connection.execute(
            """
            select count(*) as n from public.report_feedback as feedback
            join public.complaints as complaint on complaint.id = feedback.complaint_id
            where feedback.verdict = 'clean' and complaint.record_class = 'operational'
              and feedback.created_at > now() - make_interval(days => %s)
            """,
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
    from app.ops.eligibility import needs_transport

    return needs_transport(stream, size)


@router.get("/complaints/{complaint_id}/suggestion")
def suggest_assignment(complaint_id: UUID, user: AuthenticatedUser = Depends(require_manager)) -> dict[str, Any]:
    """Suggest a whole crew that passes the shared checks: worker, and when transport is needed a driver,
    vehicle, helper and a common service window. Infeasible people and vehicles are never suggested.
    A supervisor always makes the final choice, and it is checked again when they confirm.
    """
    from app.ops import eligibility as elig
    from app.ops.routes import ensure_runs

    with _as(user) as connection:
        report = connection.execute(
            "select id, latitude, longitude, waste_stream, quantity_category, record_class, gba_ward_id::text as ward_id from public.complaints where id = %s",
            (str(complaint_id),),
        ).fetchone()
    if not report:
        raise HTTPException(status_code=404, detail="That report is not available.")
    here = (report["latitude"], report["longitude"])
    stream, size, ward = report["waste_stream"], report["quantity_category"], report["ward_id"]
    needs_vehicle, vehicle_reason = _needs_vehicle(stream, size)
    today = _today()
    notes: list[str] = []
    with _privileged() as connection:
        ensure_runs(connection, today)
        hidden = elig.other_world(report["record_class"])
        workers = connection.execute(
            """
            select profile.id::text, profile.display_name, detail.designation, detail.home_ward_id::text as home_ward_id,
              (select count(*) from public.duty_runs as run
                where (run.assignee_id = profile.id or run.helper_id = profile.id) and run.service_date = %s
                  and run.status in ('scheduled', 'in_progress')) as routine_left
            from public.profiles as profile
            join public.user_roles as link on link.user_id = profile.id
            join public.roles as role on role.id = link.role_id
            left join public.staff_details as detail on detail.user_id = profile.id
            where role.name = 'worker' and profile.active and profile.on_duty and profile.record_class <> all(%s)
            """,
            (today, hidden),
        ).fetchall()
        open_jobs = connection.execute(
            """
            select worker_id::text, driver_id::text, latitude, longitude, pickup_status
            from public.cleanup_jobs where status in ('assigned', 'in_progress', 'awaiting_review')
            """
        ).fetchall()
        vehicles = connection.execute(
            """
            select vehicle.id::text, vehicle.registration, vehicle.vehicle_type, vehicle.driver_id::text, profile.display_name,
              vehicle.waste_streams, vehicle.home_ward_id::text as home_ward_id,
              loc.latitude as live_lat, loc.longitude as live_lng, loc.recorded_at as live_at, loc.sharing
            from public.fleet_vehicles as vehicle
            join public.profiles as profile on profile.id = vehicle.driver_id
            left join public.vehicle_locations as loc on loc.vehicle_id = vehicle.id
            where vehicle.status = 'available' and profile.active and profile.on_duty and vehicle.record_class <> all(%s)
            """,
            (hidden,),
        ).fetchall()

        if stream == "special_care":
            notes.append("The citizen marked this as possibly hazardous. Check the photo and send a worker with safety gear.")
        if stream == "sanitary":
            notes.append("Sanitary waste. Make sure the worker has gloves and a mask.")
        if stream in (None, "uncertain"):
            notes.append("The waste type is not confirmed, so it is treated as mixed wet and dry waste.")

        # Workers who pass the shared checks, ranked by ward, designation, workload and nearby work.
        # Distance only ranks; it is never shown as a road distance.
        def worker_score(person: dict[str, Any], check: elig.Check) -> tuple[float, list[str]]:
            mine = [job for job in open_jobs if job["worker_id"] == person["id"]]
            nearest = min((_distance_m(here, (job["latitude"], job["longitude"])) for job in mine), default=None)
            wanted = ("collection_helper", "pourakarmika") if needs_vehicle else ("pourakarmika", "collection_helper")
            designation = person["designation"]
            checked_in = check.info.get("attendance") == "on_duty"
            score = 0.0 if checked_in else 5000
            score += 0 if (ward and person["home_ward_id"] == ward) else 800
            score += 0 if designation in (None, wanted[0]) else 300
            score += len(mine) * 2000 + int(person["routine_left"]) * 700
            score += 0 if (nearest is not None and nearest < 2000) else 400
            parts = ["checked in today" if checked_in else elig.ATTENDANCE_TEXT.get(check.info.get("attendance"), "not checked in yet")]
            if ward and person["home_ward_id"] == ward:
                parts.append("works in this ward")
            if designation:
                parts.append(designation.replace("_", " "))
            parts.append(f"{len(mine)} open cleanup{'s' if len(mine) != 1 else ''}")
            if int(person["routine_left"]):
                parts.append(f"{person['routine_left']} routine dut{'ies' if int(person['routine_left']) != 1 else 'y'} left today")
            if nearest is not None and nearest < 2000:
                parts.append("has other work nearby")
            return score, parts

        eligible_workers = []
        for person in workers:
            check = elig.check_person(connection, person["id"], "worker", today)
            if check.ok:
                eligible_workers.append((worker_score(person, check), person))
        eligible_workers.sort(key=lambda item: item[0][0])
        worker_choice = None
        if eligible_workers:
            (_, parts), person = eligible_workers[0]
            worker_choice = {"id": person["id"], "name": person["display_name"], "reason": "; ".join(parts).capitalize() + "."}
        else:
            notes.append("No worker passes the checks right now (active, on duty, not absent).")

        vehicle_choice = None
        window = None
        if needs_vehicle:
            preference = VEHICLE_PREFERENCE.get(stream or "uncertain", VEHICLE_PREFERENCE["uncertain"])
            now = datetime.now(timezone.utc)

            def fresh(vehicle: dict[str, Any]) -> bool:
                return bool(vehicle["sharing"] and vehicle["live_at"] and (now - vehicle["live_at"]).total_seconds() < 120)

            def pending(vehicle: dict[str, Any]) -> int:
                return sum(1 for job in open_jobs if job["driver_id"] == vehicle["driver_id"] and job["pickup_status"] == "pending")

            def vehicle_key(vehicle: dict[str, Any]) -> tuple:
                distance = _distance_m(here, (vehicle["live_lat"], vehicle["live_lng"])) if fresh(vehicle) else 50_000
                return (
                    preference.index(vehicle["vehicle_type"]) if vehicle["vehicle_type"] in preference else len(preference),
                    0 if (ward and vehicle["home_ward_id"] == ward) else 1,
                    pending(vehicle),
                    distance,
                )

            first_problem = None
            for pick in sorted(vehicles, key=vehicle_key):
                driver_check = elig.check_person(connection, pick["driver_id"], "driver", today)
                vehicle_check = elig.check_vehicle(connection, pick["id"], pick["driver_id"], stream, size, today)
                if not vehicle_check.ok and pick["vehicle_type"] in elig.HELPER_TYPES and any("helper" in item for item in vehicle_check.problems):
                    exclude = {worker_choice["id"]} if worker_choice else set()
                    spare = elig.find_helper(connection, today, None, exclude=exclude | {pick["driver_id"]}, prefer=[], avoid=hidden)
                    if spare:
                        vehicle_check = elig.check_vehicle(connection, pick["id"], pick["driver_id"], stream, size, today, helper_id=spare[0])
                if not (driver_check.ok and vehicle_check.ok):
                    first_problem = first_problem or (pick["registration"], (driver_check.problems + vehicle_check.problems)[0])
                    continue
                crew = [worker_choice["id"] if worker_choice else None, pick["driver_id"], vehicle_check.info.get("helper_id")]
                window = elig.plan_window(connection, crew, today)
                label = VEHICLE_LABELS.get(pick["vehicle_type"], "vehicle")
                parts = [f"{label.capitalize()} {'suits this waste' if pick['vehicle_type'] in preference[:2] else 'is available'}"]
                parts.append("driver checked in" if driver_check.info.get("attendance") == "on_duty" else f"driver {elig.ATTENDANCE_TEXT[driver_check.info.get('attendance', 'not_checked_in')]}")
                if ward and pick["home_ward_id"] == ward:
                    parts.append("based in this ward")
                if fresh(pick):
                    parts.append("shared its location in the last 2 minutes")
                parts.append(f"{pending(pick)} pickup{'s' if pending(pick) != 1 else ''} waiting")
                vehicle_choice = {
                    "vehicle_id": pick["id"],
                    "registration": pick["registration"],
                    "vehicle_type": pick["vehicle_type"],
                    "driver_id": pick["driver_id"],
                    "driver_name": pick["display_name"],
                    "helper_id": vehicle_check.info.get("helper_id"),
                    "helper_name": vehicle_check.info.get("helper_name"),
                    "helper_borrowed": bool(vehicle_check.info.get("helper_borrowed")),
                    "reason": "; ".join(parts) + ".",
                }
                if vehicle_choice["helper_borrowed"]:
                    notes.append(f"{pick['registration']} has no helper of its own. {vehicle_choice['helper_name']} is free and checked in; confirm with them first.")
                if stream == "construction_demolition" and pick["vehicle_type"] == "auto_tipper":
                    notes.append("Only an auto tipper is free. Debris is better moved by a tractor or a heavier vehicle.")
                if window is None:
                    notes.append("This crew has no common free time left today. Choose another day when you assign.")
                break
            if vehicle_choice is None:
                notes.append(
                    f"No vehicle passes the checks right now (for example {first_problem[0]}: {first_problem[1]}). Keep the report pending or assign later."
                    if first_problem else "No vehicle with an on-duty driver is free right now. Keep the report pending or assign later."
                )

    return {
        "worker": worker_choice,
        "needs_vehicle": needs_vehicle,
        "vehicle_reason": vehicle_reason,
        "vehicle": vehicle_choice,
        "window": f"{elig.hhmm(window[0])}–{elig.hhmm(window[1])}" if window else None,
        "window_start": elig.hhmm(window[0]) if window else None,
        "window_note": "A booked slot for the worker and the vehicle crew to meet at the spot. It is not a travel-time estimate." if window else None,
        "notes": notes,
        "generated_at": _iso(datetime.now(timezone.utc)),
    }
