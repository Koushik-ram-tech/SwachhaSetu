"""Shared eligibility rules (D46).

One set of checks is used by complaint assignment, routine-duty cover, the day board and
Setu AI, so a plan proposed in one place cannot be refused in another for a different reason.

Planning assumptions (documented, not official standards):
- WORK_DAY: extra cleanups are planned between 06:00 and 18:00 local time.
- JOB_WINDOW: a shared service window for an extra cleanup is 90 minutes. It is a booked slot,
  not a travel-time or arrival estimate.
- LATE_GRACE: someone who has not checked in within 60 minutes of their first duty is absent;
  before that they are late; before their reporting time they are not yet due.
- Auto tippers and compactors run with a helper (driver plus helper crew, published practice
  noted in app/ops/demo_setup.py). Tractors, pushcarts and other vehicles do not need one here.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from app.settings import get_settings

ZONE = ZoneInfo("Asia/Kolkata")
WORK_DAY = (time(6, 0), time(18, 0))
JOB_WINDOW = timedelta(minutes=90)
LATE_GRACE = timedelta(minutes=60)
STEP = timedelta(minutes=15)
HELPER_TYPES = {"auto_tipper", "compactor"}
MIXED = {"wet", "dry"}
TEST_PEOPLE = ("automated_test",)
TEST_REPORTS = ("academic_test",)
# Automated tests switch this off to look at their own records.
HIDE_TEST_RECORDS = True


# --------------------------------------------------------------------------- clock


def _demo_clock() -> time | None:
    """A fixed time of day for local demonstrations outside working hours. Ignored off localhost."""
    settings = get_settings()
    value = (getattr(settings, "demo_clock", "") or "").strip()
    local = any(host in settings.supabase_url for host in ("127.0.0.1", "localhost"))
    if not value or not local:
        return None
    try:
        hours, minutes = (int(part) for part in value.split(":", 1))
        return time(hours, minutes)
    except ValueError:
        return None


def now_local() -> datetime:
    real = datetime.now(ZONE)
    fixed = _demo_clock()
    return real.replace(hour=fixed.hour, minute=fixed.minute, second=0, microsecond=0) if fixed else real


def clock_info() -> dict[str, Any]:
    now = now_local()
    demo = _demo_clock() is not None
    return {
        "date": now.date().isoformat(),
        "time": now.strftime("%H:%M"),
        "demo": demo,
        "label": f"Demonstration clock: the app treats the time as {now:%H:%M}. Local testing only." if demo else None,
    }


def hhmm(value: time | None) -> str | None:
    return value.strftime("%H:%M") if value else None


# --------------------------------------------------------------------------- record classes


def sees_test_records(connection, user) -> bool:
    """Test data is shown only to the development and test accounts that create it, never to administrators' dashboards."""
    if not HIDE_TEST_RECORDS:
        return True
    if "administrator" in user.roles:
        return False
    row = connection.execute("select record_class from public.profiles where id = %s", (user.id,)).fetchone()
    return bool(row and row["record_class"] in ("development", "automated_test"))


def other_world(record_class: str | None) -> list[str]:
    """People classes never proposed for work of this class: test work stays with test and development
    accounts, demonstration and operational work with demonstration and operational accounts."""
    if record_class in ("automated_test", "academic_test", "development"):
        return ["demonstration", "operational"]
    return ["automated_test", "development"]


def hidden_people(show_tests: bool) -> list[str]:
    return [] if show_tests else list(TEST_PEOPLE)


def hidden_reports(show_tests: bool) -> list[str]:
    return [] if show_tests else list(TEST_REPORTS)


# --------------------------------------------------------------------------- waste streams


def stream_needs(stream: str | None) -> set[str]:
    """Mixed or unconfirmed waste needs a vehicle and a facility that take both wet and dry waste."""
    if stream in (None, "", "uncertain", "mixed"):
        return set(MIXED)
    return {stream}


def carries(streams: list[str] | None, stream: str | None) -> bool | None:
    """None when the vehicle's waste types were never set."""
    if not streams:
        return None
    return stream_needs(stream) <= set(streams)


def facility_takes(streams: list[str] | None, stream: str | None) -> bool:
    return bool(streams) and stream_needs(stream) <= set(streams)


def needs_transport(stream: str | None, size: str | None) -> tuple[bool, str]:
    if stream == "construction_demolition":
        return True, "Construction debris is heavy, so it needs a vehicle."
    if size == "large":
        return True, "The citizen marked this as a large pile."
    if size == "small":
        return False, "A small pile can be cleared by the worker alone."
    if size == "medium":
        return True, "A medium pile usually needs to be taken away."
    return False, "No size was given, so no vehicle is suggested. Add one if the photo shows a big pile."


# --------------------------------------------------------------------------- attendance


def _muster(connection, person_id: str, day: date) -> dict[str, Any] | None:
    return connection.execute(
        "select * from public.musters where user_id = %s and service_date = %s", (person_id, day)
    ).fetchone()


def reporting_time(connection, person_id: str, day: date) -> time | None:
    row = connection.execute(
        """
        select min(duty.start_time) as start from public.duty_runs as run
        join public.routine_duties as duty on duty.id = run.duty_id
        where run.service_date = %s and (run.assignee_id = %s or run.helper_id = %s)
        """,
        (day, person_id, person_id),
    ).fetchone()
    return row["start"] if row else None


def attendance(connection, person_id: str, day: date, now: datetime | None = None, on_duty: bool = True) -> dict[str, Any]:
    """not_due, late, absent, on_duty, ended, off_duty or not_checked_in (no reporting time known)."""
    now = now or now_local()
    muster = _muster(connection, person_id, day)
    report = reporting_time(connection, person_id, day)
    if muster and muster["ended_at"] is None:
        state = "on_duty"
    elif muster:
        state = "ended"
    elif not on_duty:
        state = "off_duty"
    elif day > now.date():
        state = "not_due"
    elif report is None:
        state = "not_checked_in"
    else:
        due = datetime.combine(day, report, ZONE)
        state = "not_due" if now < due else "late" if now < due + LATE_GRACE else "absent"
    return {
        "state": state,
        "report_time": hhmm(report),
        "checked_in": state == "on_duty",
        "ppe_confirmed": bool(muster and muster["ppe_confirmed"]),
        "vehicle_ready": muster["vehicle_ready"] if muster else None,
        "helper_present": muster["helper_present"] if muster else None,
    }


ATTENDANCE_TEXT = {
    "on_duty": "checked in",
    "ended": "ended duty",
    "off_duty": "marked off duty",
    "not_due": "not yet due",
    "late": "late, not checked in yet",
    "absent": "absent (not checked in)",
    "not_checked_in": "not checked in",
}


def safety_blockers(muster: dict[str, Any] | None, *, driver: bool, needs_helper: bool) -> list[str]:
    """What stops someone from starting work right now. Attendance alone is not permission to start."""
    if not muster or muster.get("ended_at"):
        return ["Check in for duty first."]
    blockers = []
    if not muster.get("ppe_confirmed"):
        blockers.append("Confirm your safety gear (gloves, mask, footwear, reflective jacket).")
    if driver and muster.get("vehicle_ready") is not True:
        blockers.append("Confirm the vehicle is ready.")
    if driver and needs_helper and muster.get("helper_present") is not True:
        blockers.append("Confirm your helper is present.")
    return blockers


def vehicle_needs_helper(connection, vehicle_id: str | None) -> bool:
    if not vehicle_id:
        return False
    row = connection.execute("select vehicle_type from public.fleet_vehicles where id = %s", (vehicle_id,)).fetchone()
    return bool(row and row["vehicle_type"] in HELPER_TYPES)


# --------------------------------------------------------------------------- busy windows


def _overlap(a: tuple[time, time], b: tuple[time, time]) -> bool:
    return a[0] < b[1] and b[0] < a[1]


def busy(connection, person_id: str, day: date, *, exclude_run: str | None = None, exclude_job: str | None = None) -> list[dict[str, Any]]:
    """Timed routine runs and booked cleanups for one person on one day."""
    rows = connection.execute(
        """
        select 'routine' as kind, duty.title as label, duty.start_time as start, duty.end_time as finish
        from public.duty_runs as run join public.routine_duties as duty on duty.id = run.duty_id
        where run.service_date = %(day)s and (run.assignee_id = %(p)s or run.helper_id = %(p)s)
          and run.status in ('scheduled', 'in_progress') and duty.start_time is not null and duty.end_time is not null
          and run.id::text is distinct from %(run)s
        union all
        select 'cleanup', 'cleanup ' || job.reference, job.window_start, job.window_end
        from public.cleanup_jobs as job
        where job.scheduled_for = %(day)s and (job.worker_id = %(p)s or job.driver_id = %(p)s or job.helper_id = %(p)s)
          and job.status in ('assigned', 'in_progress') and job.window_start is not null
          and job.id::text is distinct from %(job)s
        """,
        {"day": day, "p": person_id, "run": exclude_run, "job": exclude_job},
    ).fetchall()
    return [dict(row) for row in rows]


def conflicts(connection, person_id: str, day: date, window: tuple[time, time] | None, **exclude) -> list[str]:
    if not window:
        return []
    return [
        f"busy with {row['label']} {hhmm(row['start'])}–{hhmm(row['finish'])}"
        for row in busy(connection, person_id, day, **exclude) if _overlap(window, (row["start"], row["finish"]))
    ]


def plan_window(connection, people: list[str], day: date, now: datetime | None = None, *, exclude_job: str | None = None) -> tuple[time, time] | None:
    """The earliest slot in the working day when every crew member is free. None when there is none."""
    now = now or now_local()
    start = datetime.combine(day, WORK_DAY[0], ZONE)
    if day == now.date():
        rounded = now.replace(second=0, microsecond=0)
        rounded += timedelta(minutes=(-rounded.minute) % 15)
        start = max(start, rounded)
    end_of_day = datetime.combine(day, WORK_DAY[1], ZONE)
    taken = [(row["start"], row["finish"]) for person in people if person for row in busy(connection, person, day, exclude_job=exclude_job)]
    while start + JOB_WINDOW <= end_of_day:
        slot = (start.time(), (start + JOB_WINDOW).time())
        if not any(_overlap(slot, other) for other in taken):
            return slot
        start += STEP
    return None


# --------------------------------------------------------------------------- people and vehicles


@dataclass
class Check:
    ok: bool = True
    passed: list[str] = field(default_factory=list)
    problems: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    info: dict[str, Any] = field(default_factory=dict)

    def good(self, text: str) -> None:
        self.passed.append(text)

    def bad(self, text: str) -> None:
        self.ok = False
        self.problems.append(text)

    def merge(self, other: "Check", prefix: str = "") -> None:
        self.passed += [prefix + item for item in other.passed]
        self.notes += [prefix + item for item in other.notes]
        for item in other.problems:
            self.bad(prefix + item)


def check_person(
    connection, person_id: str | None, role: str, day: date, window: tuple[time, time] | None = None,
    *, now: datetime | None = None, exclude_run: str | None = None, exclude_job: str | None = None, label: str | None = None,
    require_present: bool = False,
) -> Check:
    """require_present: the work is due now, so the person must already be checked in."""
    label = label or role
    check = Check()
    if not person_id:
        check.bad(f"no {label} chosen")
        return check
    row = connection.execute(
        """
        select profile.display_name, profile.active, profile.on_duty, detail.designation, detail.home_ward_id::text as home_ward_id,
          exists (select 1 from public.user_roles as link join public.roles as r on r.id = link.role_id
                  where link.user_id = profile.id and r.name = %s) as right_role
        from public.profiles as profile left join public.staff_details as detail on detail.user_id = profile.id
        where profile.id = %s
        """,
        (role, person_id),
    ).fetchone()
    if not row or not row["right_role"]:
        check.bad(f"is not a {role}")
        return check
    check.info = {"name": row["display_name"], "designation": row["designation"], "home_ward_id": row["home_ward_id"]}
    check.good(f"is a {role}")
    if not row["active"]:
        check.bad("account is deactivated")
    now = now or now_local()
    state = attendance(connection, person_id, day, now, on_duty=row["on_duty"]) if day <= now.date() else {"state": "not_due", "ppe_confirmed": False}
    check.info["attendance"] = state["state"]
    if state["state"] in ("absent", "ended", "off_duty", "late"):
        check.bad(ATTENDANCE_TEXT[state["state"]])
    elif state["state"] == "on_duty":
        check.good("checked in")
        if not state["ppe_confirmed"]:
            check.notes.append("safety gear not confirmed yet; work cannot start until it is")
    elif require_present:
        check.bad(f"{ATTENDANCE_TEXT[state['state']]}, and this work is due now")
    else:
        check.notes.append(ATTENDANCE_TEXT[state["state"]])
    for text in conflicts(connection, person_id, day, window, exclude_run=exclude_run, exclude_job=exclude_job):
        check.bad(text)
    if window and not any(text.startswith("busy") for text in check.problems):
        check.good("free in that window")
    return check


def check_vehicle(
    connection, vehicle_id: str | None, driver_id: str | None, stream: str | None, size: str | None, day: date,
    window: tuple[time, time] | None = None, *, helper_id: str | None = None, now: datetime | None = None,
    exclude_run: str | None = None, exclude_job: str | None = None, needed: set[str] | None = None, require_present: bool = False,
) -> Check:
    """Vehicle status, readiness, waste types, size and the helper its crew needs. info['helper_id'] is the helper used.

    needed: the waste types a routine run carries (instead of a single complaint stream).
    """
    check = Check()
    vehicle = connection.execute(
        """
        select vehicle.*, helper.display_name as helper_name from public.fleet_vehicles as vehicle
        left join public.profiles as helper on helper.id = vehicle.helper_id where vehicle.id = %s
        """,
        (vehicle_id,),
    ).fetchone() if vehicle_id else None
    if not vehicle:
        check.bad("no vehicle chosen")
        return check
    registration = vehicle["registration"]
    check.info = {"registration": registration, "vehicle_type": vehicle["vehicle_type"]}
    if vehicle["status"] != "available":
        check.bad(f"{registration} is {vehicle['status'].replace('_', ' ')}")
    else:
        check.good(f"{registration} available")
    if driver_id and vehicle["driver_id"] and str(vehicle["driver_id"]) != driver_id:
        check.bad(f"{registration} belongs to another driver's crew")
    if driver_id and day == (now or now_local()).date():
        muster = _muster(connection, driver_id, day)
        if muster and muster["vehicle_ready"] is False:
            check.bad(f"{registration} was reported not ready at check-in")
    if needed is not None:
        fits = (needed <= set(vehicle["waste_streams"])) if vehicle["waste_streams"] and needed else None if not vehicle["waste_streams"] else True
    else:
        fits = carries(vehicle["waste_streams"], stream)
    if fits is None:
        check.notes.append(f"{registration} has no waste types set")
    elif fits:
        check.good("carries the same waste types" if needed is not None else "carries this waste" if stream not in (None, "uncertain") else "carries mixed wet and dry waste")
    elif needed is not None:
        check.bad(f"{registration} does not carry every waste type of this route")
    else:
        check.bad(f"{registration} does not carry {'mixed' if stream in (None, 'uncertain') else stream.replace('_', ' ')} waste")
    if vehicle["vehicle_type"] == "pushcart" and size in ("medium", "large"):
        check.bad("a pushcart is too small for this pile")
    if vehicle["vehicle_type"] in HELPER_TYPES:
        helper = helper_id or (str(vehicle["helper_id"]) if vehicle["helper_id"] else None)
        if not helper:
            check.bad(f"{registration} has no helper assigned")
        else:
            person = check_person(connection, helper, "worker", day, window, now=now, exclude_run=exclude_run, exclude_job=exclude_job,
                                  label="helper", require_present=require_present)
            check.merge(person, "helper ")
            if person.ok:
                check.good("helper available")
            check.info["helper_id"] = helper
            check.info["helper_name"] = person.info.get("name")
            check.info["helper_borrowed"] = bool(helper_id and str(vehicle["helper_id"] or "") != helper_id)
    return check


def due_now(day: date, start: time | None, now: datetime | None = None) -> bool:
    now = now or now_local()
    return day < now.date() or (day == now.date() and (start is None or now >= datetime.combine(day, start, ZONE)))


def find_helper(connection, day: date, window: tuple[time, time] | None, *, exclude: set[str], prefer: list[str | None], now: datetime | None = None,
                exclude_run: str | None = None, exclude_job: str | None = None, avoid: list[str] | None = None) -> tuple[str, str] | None:
    """An eligible checked-in helper: preferred people first (for example the broken vehicle's helper), then idle collection helpers."""
    candidates = [person for person in prefer if person and person not in exclude]
    rows = connection.execute(
        """
        select profile.id::text from public.profiles as profile
        join public.staff_details as detail on detail.user_id = profile.id
        join public.musters as muster on muster.user_id = profile.id and muster.service_date = %s and muster.ended_at is null
        where profile.active and detail.designation = 'collection_helper' and profile.record_class <> all(%s)
        order by profile.display_name
        """,
        (day, avoid or []),
    ).fetchall()
    candidates += [row["id"] for row in rows if row["id"] not in exclude and row["id"] not in candidates]
    for person in candidates:
        check = check_person(connection, person, "worker", day, window, now=now, exclude_run=exclude_run, exclude_job=exclude_job, label="helper")
        if check.ok and check.info.get("attendance") == "on_duty":
            return person, check.info["name"]
    return None
