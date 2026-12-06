"""Read-only operational data for Setu AI and the administrator overview (D45).

Every function takes an open connection and a ward scope (None = every ward, for an
administrator) and returns plain dictionaries. Numbers are counted here, in SQL and
Python, never by the language model. Nothing here writes, except ensure_runs, which
creates today's scheduled duty rows exactly as opening the supervisor's day board does.

Automated-test and academic-test records are left out. Coordinates, photographs,
emails, phone numbers and complaint descriptions are never returned.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from typing import Any

from fastapi import HTTPException

from app.deps import AuthenticatedUser
from app.ops import eligibility as elig
from app.ops.routes import (
    LIVE_SECONDS, STALE_SECONDS, WORKER_KINDS, _due_state, _replacement, ensure_runs, job_alerts, load_day_runs, run_problem,
)
from app.workflow.routes import _today

# The same record-class rule as the dashboards (app/ops/eligibility.py): test records are left out
# unless the person asking is a development or test account. It travels on the Scope.

DAY_NAMES = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


class Scope:
    """The wards a user may see. Supervisors: their own wards. Administrators: all (None)."""

    def __init__(self, wards: list[str] | None, label: str, reviews_unassigned: bool, strict: bool = False, show_tests: bool = False) -> None:
        self.show_tests = show_tests
        self.wards = wards
        self.label = label
        self.reviews_unassigned = reviews_unassigned
        self.strict = strict  # one chosen ward: leave out records with no ward

    def sql(self, column: str, allow_null: bool = True) -> str:
        if self.wards is None:
            return "true"
        null = f"{column} is null or " if allow_null and not self.strict else ""
        return f"({null}{column} = any(%(wards)s::uuid[]))"

    @property
    def params(self) -> dict[str, Any]:
        return {"wards": self.wards or []}


def scope_for(connection, user: AuthenticatedUser, ward: str | None = None) -> Scope:
    """Resolve the user's ward scope, optionally narrowed to one ward they are allowed to see."""
    admin = "administrator" in user.roles
    if not admin and "supervisor" not in user.roles:
        raise HTTPException(status_code=403, detail="Only supervisors and administrators can use this.")
    show_tests = elig.sees_test_records(connection, user)
    if admin:
        wards = None
        flag = True
    else:
        wards = [row["ward_id"] for row in connection.execute(
            "select ward_id::text from public.supervisor_wards where user_id = %s", (user.id,)
        ).fetchall()]
        flag = bool(connection.execute(
            "select reviews_unassigned from public.profiles where id = %s", (user.id,)
        ).fetchone()["reviews_unassigned"])
    if ward and ward.strip():
        term = ward.strip()
        rows = connection.execute(
            """
            select id::text, ward_no, name from public.gba_wards
            where (name ilike %s or ward_no = %s) and (%s::uuid[] is null or id = any(%s::uuid[]))
            order by name = %s desc, name limit 2
            """,
            (f"%{term}%", term, wards, wards, term),
        ).fetchall()
        if not rows:
            raise HTTPException(status_code=404, detail=f"No ward called '{term}' is in your area.")
        row = rows[0]
        return Scope([row["id"]], _ward_text(row), False, strict=True, show_tests=show_tests)
    if wards is None:
        return Scope(None, "All wards (administrator)", flag, show_tests=show_tests)
    if not wards:
        return Scope([], "No wards assigned", flag, show_tests=show_tests)
    names = connection.execute(
        "select ward_no, name from public.gba_wards where id = any(%s::uuid[]) order by name limit 4", (wards,)
    ).fetchall()
    label = ", ".join(_ward_text(row) for row in names[:3])
    if len(wards) > 3:
        label = f"{len(wards)} wards (including {label})"
    return Scope(wards, label, flag, show_tests=show_tests)


def _in_scope(run: dict[str, Any], scope: Scope) -> bool:
    return not scope.strict or run["ward_id"] in (scope.wards or [])


def _ward_text(row: dict[str, Any]) -> str:
    return f"Ward {row['ward_no']} · {row['name']}" if row.get("ward_no") else row["name"]


def _age_text(seconds: float | None) -> str | None:
    if seconds is None:
        return None
    if seconds < 90:
        return f"{int(seconds)} s ago"
    if seconds < 5400:
        return f"{int(seconds // 60)} min ago"
    return f"{seconds / 3600:.1f} h ago"


def _hhmm(value) -> str | None:
    return value.strftime("%H:%M") if value else None


# --------------------------------------------------------------------------- duties


def duties(connection, scope: Scope, day: date | None = None) -> dict[str, Any]:
    day = day or _today()
    now = elig.now_local()
    ensure_runs(connection, day)
    runs = [run for run in load_day_runs(connection, scope.wards, day, scope.show_tests) if _in_scope(run, scope)]
    rows = []
    counts = {"total": 0, "done": 0, "in_progress": 0, "not_started": 0, "handed_back": 0, "uncovered": 0, "crew_late": 0, "not_yet_due": 0}
    for run in runs:
        problem = run_problem(run, now)
        if problem and problem[0] == "late":
            counts["crew_late"] += 1
        elif run["status"] == "scheduled" and not run["checked_in"] and not run["ended"] and _due_state(run, now) == "not_due":
            counts["not_yet_due"] += 1
        counts["total"] += 1
        if run["status"] == "done":
            counts["done"] += 1
        elif run["status"] == "in_progress":
            counts["in_progress"] += 1
        elif run["status"] == "blocked":
            counts["handed_back"] += 1
        else:
            counts["not_started"] += 1
        if problem and problem[0] != "late":
            counts["uncovered"] += 1
        rows.append({
            "duty": run["title"],
            "kind": run["kind"],
            "ward": run["ward_name"],
            "assignment": "confirmed (generated from the schedule)",
            "assignee": run["assignee_name"],
            "helper": run["helper_name"],
            "vehicle": run["registration"],
            "time": f"{_hhmm(run['start_time'])}–{_hhmm(run['end_time'])}" if run["start_time"] else None,
            "status": {"scheduled": "not started", "blocked": "handed back"}.get(run["status"], run["status"].replace("_", " ")),
            "attendance": (
                "on duty" if run["checked_in"] and not run["ended"] else "ended duty" if run["ended"]
                else {"not_due": "not yet due", "late": "late", "absent": "absent"}[_due_state(run, now)]
            ),
            "covering_for_someone": bool(run["original_assignee_id"] and run["original_assignee_id"] != run["assignee_id"]),
            "problem": problem[1] if problem else None,
            "problem_type": problem[0] if problem else None,
        })
    return {"date": day.isoformat(), "scope": scope.label, "counts": counts, "duties": rows}


# --------------------------------------------------------------------------- people


def workforce(connection, scope: Scope, day: date | None = None) -> dict[str, Any]:
    day = day or _today()
    ensure_runs(connection, day)
    rows = connection.execute(
        f"""
        with scheduled as (
          select person as assignee_id, count(*) filter (where status in ('scheduled', 'in_progress')) as left_today,
            count(*) as runs_today
          from (
            select run.assignee_id as person, run.status from public.duty_runs as run
            join public.routine_duties as duty on duty.id = run.duty_id
            where run.service_date = %(day)s and duty.record_class <> all(%(hidden)s) and {scope.sql('duty.ward_id')}
            union all
            select run.helper_id, run.status from public.duty_runs as run
            join public.routine_duties as duty on duty.id = run.duty_id
            where run.helper_id is not null and run.service_date = %(day)s and duty.record_class <> all(%(hidden)s) and {scope.sql('duty.ward_id')}
          ) as work
          group by person
        )
        select profile.id::text, profile.display_name, profile.on_duty, detail.designation,
          ward.name as home_ward, role.name as role,
          muster.checked_in_at, muster.ended_at,
          coalesce(scheduled.left_today, 0) as left_today, coalesce(scheduled.runs_today, 0) as runs_today,
          (select count(*) from public.cleanup_jobs as job
            where (job.worker_id = profile.id or job.driver_id = profile.id or job.helper_id = profile.id)
              and job.status in ('assigned', 'in_progress')) as open_jobs
        from public.profiles as profile
        join public.user_roles as link on link.user_id = profile.id
        join public.roles as role on role.id = link.role_id and role.name in ('worker', 'driver')
        left join public.staff_details as detail on detail.user_id = profile.id
        left join public.gba_wards as ward on ward.id = detail.home_ward_id
        left join scheduled on scheduled.assignee_id = profile.id
        left join public.musters as muster on muster.user_id = profile.id and muster.service_date = %(day)s
        where profile.active and profile.record_class <> all(%(hidden)s)
          and ({scope.sql('detail.home_ward_id', allow_null=False)} or scheduled.assignee_id is not null)
        order by role.name, profile.display_name
        """,
        {**scope.params, "day": day, "hidden": elig.hidden_people(scope.show_tests)},
    ).fetchall()
    people = []
    now = elig.now_local()
    for row in rows:
        state = elig.ATTENDANCE_TEXT[elig.attendance(connection, row["id"], day, now, on_duty=row["on_duty"])["state"]]
        people.append({
            "name": row["display_name"],
            "role": row["role"],
            "designation": (row["designation"] or "").replace("_", " ") or None,
            "home_ward": row["home_ward"],
            "attendance": state,
            "routine_duties_left": int(row["left_today"]),
            "open_extra_jobs": int(row["open_jobs"]),
            "scheduled_today": int(row["runs_today"]) > 0,
        })
    scheduled = [person for person in people if person["scheduled_today"]]
    counts = {
        "staff_in_scope": len(people),
        "scheduled_today": len(scheduled),
        "checked_in": sum(1 for person in people if person["attendance"] == "checked in"),
        "absent": sum(1 for person in scheduled if person["attendance"] in ("absent (not checked in)", "not checked in")),
        "late": sum(1 for person in scheduled if person["attendance"] == "late, not checked in yet"),
        "not_yet_due": sum(1 for person in scheduled if person["attendance"] == "not yet due"),
        "ended_duty": sum(1 for person in people if person["attendance"] == "ended duty"),
        "available_with_no_work_left": sum(
            1 for person in people
            if person["attendance"] == "checked in" and person["routine_duties_left"] == 0 and person["open_extra_jobs"] == 0
        ),
    }
    return {"date": day.isoformat(), "scope": scope.label, "counts": counts, "people": people}


# --------------------------------------------------------------------------- vehicles


def fleet(connection, scope: Scope, day: date | None = None) -> dict[str, Any]:
    day = day or _today()
    now = datetime.now(timezone.utc)
    rows = connection.execute(
        f"""
        select vehicle.registration, vehicle.vehicle_type, vehicle.status, vehicle.waste_streams, vehicle.capacity_note,
          driver.display_name as driver, helper.display_name as helper, ward.name as home_ward,
          muster.id is not null as mustered, muster.ended_at, muster.vehicle_ready, muster.helper_present,
          loc.sharing, loc.recorded_at, loc.latitude is not null as has_position, loc.low_accuracy,
          (select string_agg(left(issue.description, 120), ' | ' order by issue.created_at desc)
            from public.vehicle_issues as issue where issue.vehicle_id = vehicle.id and issue.status = 'open') as open_issues,
          (select count(*) from public.cleanup_jobs as job
            where job.vehicle_id = vehicle.id and job.pickup_status = 'pending' and job.status in ('assigned', 'in_progress', 'awaiting_review')) as pickups_waiting
        from public.fleet_vehicles as vehicle
        left join public.profiles as driver on driver.id = vehicle.driver_id
        left join public.profiles as helper on helper.id = vehicle.helper_id
        left join public.gba_wards as ward on ward.id = vehicle.home_ward_id
        left join public.musters as muster on muster.user_id = vehicle.driver_id and muster.service_date = %(day)s
        left join public.vehicle_locations as loc on loc.vehicle_id = vehicle.id
        where vehicle.status <> 'retired' and vehicle.record_class <> all(%(hidden)s) and {scope.sql('vehicle.home_ward_id')}
        order by vehicle.registration
        """,
        {**scope.params, "day": day, "hidden": elig.hidden_people(scope.show_tests)},
    ).fetchall()
    vehicles = []
    for row in rows:
        age = (now - row["recorded_at"]).total_seconds() if row["recorded_at"] else None
        if not row["sharing"]:
            gps = "not sharing"
        elif not row["has_position"] or age is None:
            gps = "sharing, no position yet"
        else:
            gps = "live" if age <= LIVE_SECONDS else "stale" if age <= STALE_SECONDS else "offline"
        readiness = (
            "under repair" if row["status"] == "under_repair"
            else "not checked in" if not row["mustered"]
            else "ended duty" if row["ended_at"]
            else "not ready" if row["vehicle_ready"] is False
            else "no helper" if row["helper_present"] is False
            else "ready"
        )
        vehicles.append({
            "vehicle": row["registration"],
            "type": row["vehicle_type"].replace("_", " "),
            "carries": list(row["waste_streams"] or []),
            "capacity": row["capacity_note"],
            "driver": row["driver"],
            "helper": row["helper"],
            "home_ward": row["home_ward"],
            "readiness": readiness,
            "gps": gps,
            "last_position": _age_text(age) if row["sharing"] else None,
            "low_accuracy": bool(row["low_accuracy"]) if row["sharing"] else None,
            "open_issues": row["open_issues"],
            "pickups_waiting": int(row["pickups_waiting"]),
        })
    counts = {
        "vehicles": len(vehicles),
        "ready": sum(1 for item in vehicles if item["readiness"] == "ready"),
        "under_repair": sum(1 for item in vehicles if item["readiness"] == "under repair"),
        "not_ready_or_no_helper": sum(1 for item in vehicles if item["readiness"] in ("not ready", "no helper")),
        "not_checked_in": sum(1 for item in vehicles if item["readiness"] == "not checked in"),
        "gps_live": sum(1 for item in vehicles if item["gps"] == "live"),
        "gps_stale_or_offline": sum(1 for item in vehicles if item["gps"] in ("stale", "offline")),
        "gps_not_sharing": sum(1 for item in vehicles if item["gps"] == "not sharing"),
    }
    return {"date": day.isoformat(), "scope": scope.label, "counts": counts, "vehicles": vehicles}


# --------------------------------------------------------------------------- reports and cleanups


def complaints(connection, scope: Scope) -> dict[str, Any]:
    unassigned = "(complaint.gba_ward_id is null and complaint.location_match in ('unmatched', 'ambiguous') and %(reviews)s)"
    where = f"(({scope.sql('complaint.gba_ward_id', allow_null=False)}) or {unassigned}) and complaint.record_class <> all(%(hidden)s)"
    params = {**scope.params, "reviews": scope.reviews_unassigned, "hidden": elig.hidden_reports(scope.show_tests)}
    status_rows = connection.execute(
        f"""
        select complaint.status, count(*) as n from public.complaints as complaint
        where {where} and complaint.status in ('submitted', 'under_review', 'needs_clarification', 'verified')
        group by complaint.status
        """,
        params,
    ).fetchall()
    waiting = connection.execute(
        f"""
        select complaint.reference, complaint.status, complaint.waste_stream, complaint.quantity_category,
          coalesce(complaint.ward_label, 'Not placed in a ward') as ward,
          extract(epoch from now() - complaint.submitted_at) / 3600 as hours
        from public.complaints as complaint
        where {where} and complaint.status in ('submitted', 'under_review', 'needs_clarification', 'verified')
        order by complaint.submitted_at
        limit 12
        """,
        params,
    ).fetchall()
    jobs = connection.execute(
        f"""
        select job.reference, job.status, job.pickup_status, job.waste_stream, coalesce(complaint.ward_label, '') as ward,
          worker.display_name as worker, vehicle.registration as vehicle, driver.display_name as driver, helper.display_name as helper,
          job.scheduled_for, job.window_start, job.window_end,
          exists (select 1 from public.unloadings as unload where unload.job_id = job.id) as unloaded,
          exists (select 1 from public.unloadings as unload where unload.job_id = job.id and unload.verification <> 'verified') as unload_unverified,
          extract(epoch from now() - job.created_at) / 3600 as hours
        from public.cleanup_jobs as job
        join public.complaints as complaint on complaint.id = job.complaint_id
        left join public.profiles as worker on worker.id = job.worker_id
        left join public.profiles as driver on driver.id = job.driver_id
        left join public.profiles as helper on helper.id = job.helper_id
        left join public.fleet_vehicles as vehicle on vehicle.id = job.vehicle_id
        where {where} and job.status in ('assigned', 'in_progress', 'awaiting_review', 'needs_reassignment')
        order by job.created_at
        """,
        params,
    ).fetchall()
    by_status = {row["status"]: int(row["n"]) for row in status_rows}
    stages = {
        "needs_new_assignee": [job for job in jobs if job["status"] == "needs_reassignment"],
        "cleanup_not_started": [job for job in jobs if job["status"] == "assigned"],
        "cleanup_in_progress": [job for job in jobs if job["status"] == "in_progress"],
        "waiting_for_pickup": [job for job in jobs if job["pickup_status"] == "pending" and job["status"] in ("in_progress", "awaiting_review")],
        "collected_not_unloaded": [job for job in jobs if job["pickup_status"] == "collected" and job["vehicle"] and not job["unloaded"]],
        "unloading_to_verify": [job for job in jobs if job["unload_unverified"]],
        "waiting_for_approval": [job for job in jobs if job["status"] == "awaiting_review"],
    }
    today = _today()
    booked = [
        {
            "job": job["reference"],
            "ward": job["ward"],
            "window": f"{_hhmm(job['window_start'])}–{_hhmm(job['window_end'])}" if job["window_start"] else "worker only, any time today",
            "assignment": "confirmed",
            "worker": job["worker"],
            "driver": job["driver"],
            "helper": job["helper"],
            "vehicle": job["vehicle"],
            "stage": job["status"].replace("_", " ") + (", waiting for pickup" if job["pickup_status"] == "pending" else ""),
        }
        for job in jobs if job["scheduled_for"] == today and job["status"] in ("assigned", "in_progress")
    ][:10]
    alerts = [
        alert for alert in job_alerts(connection, scope.wards, today, scope.show_tests)
        if not scope.strict or alert["reference"] in {job["reference"] for job in jobs}
    ]
    return {
        "scope": scope.label,
        "reports_waiting_for_review": {
            "new": by_status.get("submitted", 0) + by_status.get("under_review", 0) + by_status.get("verified", 0),
            "waiting_for_citizen": by_status.get("needs_clarification", 0),
        },
        "oldest_waiting_reports": [
            {
                "reference": row["reference"],
                "status": row["status"].replace("_", " "),
                "waste": row["waste_stream"],
                "size": row["quantity_category"],
                "ward": row["ward"],
                "waiting": _age_text(float(row["hours"]) * 3600),
            }
            for row in waiting
        ],
        "cleanup_counts": {key: len(value) for key, value in stages.items()},
        "extra_cleanups_booked_today": booked,
        "cleanups_needing_reassignment_or_reschedule": [{"job": alert["reference"], "reason": alert["reason"]} for alert in alerts[:8]],
        "bottlenecks": {
            key: [
                {"job": job["reference"], "ward": job["ward"], "worker": job["worker"], "vehicle": job["vehicle"],
                 "age": _age_text(float(job["hours"]) * 3600)}
                for job in value[:6]
            ]
            for key, value in stages.items() if value
        },
        "excluded": "Test reports from the automated and academic test accounts are not counted.",
    }


# --------------------------------------------------------------------------- recovery plans


def _plan_runs(connection, scope: Scope, categories: set[str], day: date) -> list[dict[str, Any]]:
    """Cover plan using the day board's own shared checks (app/ops/eligibility.py); nobody is proposed twice."""
    ensure_runs(connection, day)
    now = elig.now_local()
    runs = [run for run in load_day_runs(connection, scope.wards, day, scope.show_tests) if _in_scope(run, scope)]
    used: set[str] = set()
    steps = []
    for run in runs:
        problem = run_problem(run, now)
        if not problem or problem[0] not in categories:
            continue
        step = {
            "duty": run["title"],
            "kind": run["kind"],
            "ward": run["ward_name"],
            "time": f"{_hhmm(run['start_time'])}–{_hhmm(run['end_time'])}" if run["start_time"] else None,
            "problem": problem[1],
            "current": {"assignee": run["assignee_name"], "vehicle": run["registration"], "helper": run["helper_name"]},
        }
        if problem[0] == "late":
            step["status"] = "delayed: wait until they are absent before moving the duty"
            steps.append(step)
            continue
        if problem[0] == "no_helper":
            spare = elig.find_helper(connection, day, (run["start_time"], run["end_time"]) if run["start_time"] else None,
                                     exclude=used, prefer=[], now=now, exclude_run=run["id"], avoid=elig.other_world(run["record_class"]))
            pick = {"id": run["assignee_id"], "name": run["assignee_name"], "registration": run["registration"],
                    "helper_id": spare[0], "helper_name": spare[1], "helper_borrowed": True,
                    "reason": f"Keep the driver; add helper {spare[1]}, who is checked in and free.",
                    "checks": ["helper is a worker", "helper checked in", "helper free in that window"]} if spare else None
        else:
            exclude = used | ({run["assignee_id"]} if run["assignee_id"] else set())
            pick = _replacement(connection, run, day, exclude, now, scope.show_tests)
        if pick:
            used.add(pick["id"])
            if pick.get("helper_id"):
                used.add(pick["helper_id"])
            step["status"] = "proposal (not applied)"
            step["proposal"] = {
                "give_to": pick["name"],
                "vehicle": pick.get("registration"),
                "helper": pick.get("helper_name"),
                "helper_from_another_crew": bool(pick.get("helper_borrowed")),
                "why": pick["reason"],
            }
            step["checks_passed"] = pick.get("checks", [])
        else:
            role = "worker" if run["kind"] in WORKER_KINDS else "driver with a working vehicle and a helper"
            step["status"] = "no valid option: keep it pending"
            step["proposal"] = None
            step["infeasible"] = f"No checked-in {role} passes the checks for this duty."
        steps.append(step)
    return steps


def absence_recovery(connection, scope: Scope) -> dict[str, Any]:
    day = _today()
    steps = _plan_runs(connection, scope, {"absence", "handed_back", "unassigned", "no_helper", "late"}, day)
    return {
        "date": day.isoformat(),
        "scope": scope.label,
        "plan": steps,
        "covered": sum(1 for step in steps if step.get("proposal")),
        "not_covered": sum(1 for step in steps if step.get("infeasible")),
        "delayed_not_yet_absent": sum(1 for step in steps if step["problem"] and "not checked in yet" in step["problem"]),
        "how_to_apply": "Proposals only. A supervisor applies each one with 'Give to' on the Today page.",
    }


def breakdown_recovery(connection, scope: Scope, user: AuthenticatedUser) -> dict[str, Any]:
    day = _today()
    steps = _plan_runs(connection, scope, {"breakdown"}, day)
    affected = connection.execute(
        f"""
        select job.id::text, job.reference, job.status, job.waste_stream, vehicle.registration,
          vehicle.status as vehicle_status, coalesce(complaint.ward_label, '') as ward
        from public.cleanup_jobs as job
        join public.complaints as complaint on complaint.id = job.complaint_id
        left join public.fleet_vehicles as vehicle on vehicle.id = job.vehicle_id
        where job.pickup_status = 'pending'
          and complaint.record_class <> all(%(hidden)s)
          and ({scope.sql('complaint.gba_ward_id', allow_null=False)})
          and (job.status = 'needs_reassignment' or (vehicle.status is not null and vehicle.status <> 'available'))
          and job.status in ('assigned', 'in_progress', 'awaiting_review', 'needs_reassignment')
        order by job.created_at
        limit 10
        """,
        {**scope.params, "hidden": elig.hidden_reports(scope.show_tests)},
    ).fetchall()
    pickups = [_job_proposal(connection, job, user) for job in affected]
    return {
        "date": day.isoformat(),
        "scope": scope.label,
        "routine_duties": steps,
        "extra_pickups": pickups,
        "how_to_apply": (
            "Proposals only. Routine duties: 'Give to' on the Today page. Extra pickups: open the cleanup "
            "and change the vehicle. Mark a repaired vehicle available on the Vehicles page."
        ),
    }


def _job_proposal(connection, job: dict[str, Any], user: AuthenticatedUser) -> dict[str, Any]:
    """Reuse the existing assignment suggestion for the report behind a cleanup, then validate it."""
    from app.workflow.community import suggest_assignment  # local import: community imports workflow routes

    complaint = connection.execute("select complaint_id::text from public.cleanup_jobs where id = %s", (job["id"],)).fetchone()
    entry = {"job": job["reference"], "ward": job["ward"], "waste": job["waste_stream"], "current_vehicle": job["registration"]}
    try:
        suggestion = suggest_assignment(complaint["complaint_id"], user)
    except HTTPException:
        entry["infeasible"] = "The report behind this cleanup is not available to you."
        return entry
    vehicle = suggestion.get("vehicle")
    if not vehicle or vehicle["registration"] == job["registration"]:
        entry["status"] = "no valid option: keep it pending"
        entry["infeasible"] = next((note for note in suggestion["notes"] if note.startswith("No vehicle")), "No other vehicle passes the checks.")
        return entry
    entry["status"] = "proposal (not applied)"
    entry["proposal"] = {
        "vehicle": vehicle["registration"],
        "driver": vehicle["driver_name"],
        "helper": vehicle.get("helper_name"),
        "helper_from_another_crew": bool(vehicle.get("helper_borrowed")),
        "window": suggestion.get("window"),
        "why": vehicle["reason"],
    }
    entry["checks_passed"] = ["driver and vehicle pass the shared checks", "carries this waste", "helper available" if vehicle.get("helper_name") else "no helper needed"]
    return entry


def reassignments(connection, scope: Scope, user: AuthenticatedUser) -> dict[str, Any]:
    absence = absence_recovery(connection, scope)
    breakdown = breakdown_recovery(connection, scope, user)
    jobs = connection.execute(
        f"""
        select job.id::text, job.reference, job.status, job.waste_stream, vehicle.registration,
          coalesce(complaint.ward_label, '') as ward
        from public.cleanup_jobs as job
        join public.complaints as complaint on complaint.id = job.complaint_id
        left join public.fleet_vehicles as vehicle on vehicle.id = job.vehicle_id
        where job.status = 'needs_reassignment' and complaint.record_class <> all(%(hidden)s)
          and ({scope.sql('complaint.gba_ward_id', allow_null=False)})
        order by job.created_at limit 8
        """,
        {**scope.params, "hidden": elig.hidden_reports(scope.show_tests)},
    ).fetchall()
    listed = {item["job"] for item in breakdown["extra_pickups"]}
    return {
        "date": absence["date"],
        "scope": scope.label,
        "routine_duties": absence["plan"] + breakdown["routine_duties"],
        "cleanups": breakdown["extra_pickups"] + [_job_proposal(connection, job, user) for job in jobs if job["reference"] not in listed],
        "how_to_apply": "Proposals only. Apply them on the Today page or the cleanup's page after checking.",
    }


def next_day(connection, scope: Scope) -> dict[str, Any]:
    tomorrow = _today() + timedelta(days=1)
    rows = connection.execute(
        f"""
        select duty.title, duty.kind, duty.start_time, duty.end_time, ward.name as ward,
          assignee.display_name as assignee, assignee.active, assignee.on_duty,
          vehicle.registration, vehicle.status as vehicle_status,
          (select count(*) from public.vehicle_issues as issue where issue.vehicle_id = vehicle.id and issue.status = 'open') as issues
        from public.routine_duties as duty
        left join public.gba_wards as ward on ward.id = duty.ward_id
        left join public.profiles as assignee on assignee.id = case when duty.kind = 'sweeping'
          then coalesce(duty.worker_id, duty.driver_id) else coalesce(duty.driver_id, duty.worker_id) end
        left join public.fleet_vehicles as vehicle on vehicle.id = coalesce(duty.vehicle_id,
          (select id from public.fleet_vehicles where driver_id = duty.driver_id and status <> 'retired' limit 1))
        where duty.active and duty.record_class <> all(%(hidden)s) and position(%(weekday)s in duty.days) > 0
          and {scope.sql('duty.ward_id')}
        order by duty.start_time nulls last, duty.kind, duty.title
        """,
        {**scope.params, "weekday": str(tomorrow.isoweekday()), "hidden": elig.hidden_people(scope.show_tests)},
    ).fetchall()
    plan = []
    for row in rows:
        risks = []
        if not row["assignee"]:
            risks.append("no one assigned")
        elif not row["active"]:
            risks.append("assignee account is deactivated")
        elif not row["on_duty"]:
            risks.append("assignee is marked off duty")
        if row["kind"] not in WORKER_KINDS:
            if not row["registration"]:
                risks.append("no vehicle set")
            elif row["vehicle_status"] != "available":
                risks.append(f"{row['registration']} is {row['vehicle_status'].replace('_', ' ')} today")
            elif int(row["issues"]):
                risks.append(f"{row['registration']} has an open issue")
        plan.append({
            "duty": row["title"],
            "kind": row["kind"],
            "ward": row["ward"],
            "time": f"{_hhmm(row['start_time'])}–{_hhmm(row['end_time'])}" if row["start_time"] else None,
            "assignee": row["assignee"],
            "vehicle": row["registration"],
            "risks": risks,
        })
    carry = complaints(connection, scope)
    booked = connection.execute(
        f"""
        select job.reference, job.window_start, job.window_end, coalesce(complaint.ward_label, '') as ward,
          worker.display_name as worker, driver.display_name as driver, vehicle.registration as vehicle
        from public.cleanup_jobs as job
        join public.complaints as complaint on complaint.id = job.complaint_id
        left join public.profiles as worker on worker.id = job.worker_id
        left join public.profiles as driver on driver.id = job.driver_id
        left join public.fleet_vehicles as vehicle on vehicle.id = job.vehicle_id
        where job.scheduled_for = %(day)s and job.status in ('assigned', 'needs_reassignment')
          and complaint.record_class <> all(%(hidden)s) and ({scope.sql('complaint.gba_ward_id', allow_null=False)})
        order by job.window_start nulls last limit 10
        """,
        {**scope.params, "day": tomorrow, "hidden": elig.hidden_reports(scope.show_tests)},
    ).fetchall()
    return {
        "date": tomorrow.isoformat(),
        "weekday": DAY_NAMES[tomorrow.weekday()],
        "scope": scope.label,
        "duties": plan,
        "duties_with_risks": sum(1 for item in plan if item["risks"]),
        "extra_cleanups_booked": [
            {"job": row["reference"], "ward": row["ward"], "window": f"{_hhmm(row['window_start'])}–{_hhmm(row['window_end'])}" if row["window_start"] else None,
             "worker": row["worker"], "driver": row["driver"], "vehicle": row["vehicle"]}
            for row in booked
        ],
        "carried_over": {
            "reports_waiting_for_review": carry["reports_waiting_for_review"],
            "cleanups": carry["cleanup_counts"],
            "needing_reassignment_or_reschedule": carry["cleanups_needing_reassignment_or_reschedule"],
        },
        "unknown": "Tomorrow's attendance is not known until people check in.",
    }


def daily_report(connection, scope: Scope, user: AuthenticatedUser) -> dict[str, Any]:
    day = _today()
    duty = duties(connection, scope, day)
    people = workforce(connection, scope, day)
    vehicles = fleet(connection, scope, day)
    reports = complaints(connection, scope)
    return {
        "date": day.isoformat(),
        "scope": scope.label,
        "duties": duty["counts"],
        "uncovered_duties": [item for item in duty["duties"] if item["problem"]],
        "attendance": people["counts"],
        "absent_today": [
            person["name"] for person in people["people"]
            if person["scheduled_today"] and person["attendance"] in ("absent (not checked in)", "not checked in")
        ],
        "late_not_yet_absent": [person["name"] for person in people["people"] if person["attendance"] == "late, not checked in yet"],
        "fleet": vehicles["counts"],
        "vehicles_with_problems": [
            {"vehicle": item["vehicle"], "readiness": item["readiness"], "open_issues": item["open_issues"]}
            for item in vehicles["vehicles"] if item["readiness"] in ("under repair", "not ready", "no helper") or item["open_issues"]
        ],
        "reports": reports["reports_waiting_for_review"],
        "cleanups": reports["cleanup_counts"],
        "extra_cleanups_booked_today": reports["extra_cleanups_booked_today"],
        "cleanups_needing_reassignment_or_reschedule": reports["cleanups_needing_reassignment_or_reschedule"],
    }
