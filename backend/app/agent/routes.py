"""Setu AI endpoints and the administrator overview (D45).

Supervisors and administrators only. Every tool is read-only and scoped to the caller's
wards on the server; arguments from the model can only narrow that scope, never widen it.
"""

from __future__ import annotations

import time
from collections import defaultdict, deque
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app.agent import data
from app.agent.guardrails import normalize_tool_arguments, sanitize_tool_result
from app.agent.llm import AgentUnavailable, model_problem, run_agent
from app.agent.reports import KINDS, render
from app.deps import AuthenticatedUser, require_admin, require_manager
from app.ops.routes import ensure_runs
from app.settings import Settings, get_settings
from app.workflow.routes import _privileged, _today

router = APIRouter()

Kind = Literal["daily", "duties", "workforce", "fleet", "complaints", "absence", "breakdown", "reassign", "next_day"]
_ASKS: dict[str, deque[float]] = defaultdict(deque)
ASK_LIMIT = 20
ASK_WINDOW_SECONDS = 600

WARD_SCHEMA = {
    "type": "object",
    "properties": {
        "ward": {
            "type": "string",
            "maxLength": 80,
            "description": "Optional ward name or number to narrow the answer. Only the user's own wards are allowed.",
        }
    },
    "additionalProperties": False,
}
TOOLS: list[dict[str, Any]] = [
    {"type": "function", "function": {"name": name, "description": description, "parameters": WARD_SCHEMA}}
    for name, description in (
        ("get_daily_report", "Today's full summary: automatically generated routine duties, attendance (on duty, late, absent, not yet due), vehicles, GPS freshness, extra citizen cleanups booked with their crew and window, and cleanups that need reassigning."),
        ("get_duties", "Today's routine duties generated from the schedules, with crew, time, attendance and status, and which need cover or are delayed."),
        ("get_workforce", "Today's attendance (on duty, late, absent, not yet due, ended) and each person's remaining routine duties and extra cleanups."),
        ("get_fleet", "Vehicles: readiness, breakdowns and open issues, driver and helper, waste types, GPS freshness."),
        ("get_complaints", "Citizen reports waiting for review, extra cleanups booked today (crew and shared window), cleanups stuck at each stage, unloading to verify, and cleanups whose crew became unavailable."),
        ("plan_absence_recovery", "Proposed cover for duties whose person is absent, handed them back or has no helper, checked with the shared eligibility rules. Late crews are listed as delayed, not replaced."),
        ("plan_breakdown_recovery", "Proposed cover for duties and pickups affected by a vehicle breakdown: a replacement driver, vehicle and helper that pass the shared checks, or 'no valid option'."),
        ("suggest_reassignments", "All current reassignment proposals for routine duties and cleanups."),
        ("plan_next_day", "Tomorrow's routine duties from the schedule with risks, extra cleanups booked for tomorrow, and outstanding work carried over."),
    )
]
TOOL_TOPICS = {
    "get_daily_report": "daily summary", "get_duties": "duties", "get_workforce": "attendance", "get_fleet": "vehicles",
    "get_complaints": "reports and cleanups", "plan_absence_recovery": "absence plan", "plan_breakdown_recovery": "breakdown plan",
    "suggest_reassignments": "reassignments", "plan_next_day": "tomorrow",
}
TOOL_KINDS = {
    "get_daily_report": "daily", "get_duties": "duties", "get_workforce": "workforce", "get_fleet": "fleet",
    "get_complaints": "complaints", "plan_absence_recovery": "absence", "plan_breakdown_recovery": "breakdown",
    "suggest_reassignments": "reassign", "plan_next_day": "next_day",
}


def build(kind: str, user: AuthenticatedUser, ward: str | None = None) -> dict[str, Any]:
    """Run one read-only tool for this user. Raises 403/404 for anything outside their wards."""
    with _privileged() as connection:
        ensure_runs(connection, _today())
    with _privileged() as connection:
        scope = data.scope_for(connection, user, ward)
        if kind == "daily":
            return data.daily_report(connection, scope, user)
        if kind == "duties":
            return data.duties(connection, scope)
        if kind == "workforce":
            return data.workforce(connection, scope)
        if kind == "fleet":
            return data.fleet(connection, scope)
        if kind == "complaints":
            return data.complaints(connection, scope)
        if kind == "absence":
            return data.absence_recovery(connection, scope)
        if kind == "breakdown":
            return data.breakdown_recovery(connection, scope, user)
        if kind == "reassign":
            return data.reassignments(connection, scope, user)
        if kind == "next_day":
            return data.next_day(connection, scope)
    raise HTTPException(status_code=422, detail="Unknown report.")


class ReportBody(BaseModel):
    kind: Kind
    ward: str | None = Field(default=None, max_length=80)


class Turn(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(max_length=4000)


class AskBody(BaseModel):
    question: str = Field(min_length=3, max_length=500)
    history: list[Turn] = Field(default_factory=list, max_length=6)


@router.get("/agent/status")
def agent_status(user: AuthenticatedUser = Depends(require_manager), settings: Settings = Depends(get_settings)) -> dict[str, Any]:
    problem = model_problem(settings)
    return {"ai_available": problem is None, "model": settings.openrouter_model if problem is None else None, "reason": problem, "reports": KINDS}


@router.post("/agent/report")
def agent_report(body: ReportBody, user: AuthenticatedUser = Depends(require_manager)) -> dict[str, Any]:
    result = build(body.kind, user, body.ward)
    return {"kind": body.kind, "title": KINDS[body.kind], "markdown": render(body.kind, result), "date": result.get("date"), "scope": result["scope"], "data": result}


def _staff_names(user: AuthenticatedUser) -> list[str]:
    """Names the model must not see, so a question that names someone is redacted too."""
    with _privileged() as connection:
        return [row["display_name"] for row in connection.execute(
            """
            select distinct profile.display_name from public.profiles as profile
            join public.user_roles as link on link.user_id = profile.id
            join public.roles as role on role.id = link.role_id
            where role.name in ('worker', 'driver', 'supervisor', 'administrator')
            """
        ).fetchall()]


def _guess_kind(question: str) -> str:
    text = question.lower()
    for words, kind in (
        (("tomorrow", "next day", "next-day"), "next_day"),
        (("breakdown", "broke", "repair"), "breakdown"),
        (("absent", "absence", "cover", "missing"), "absence"),
        (("reassign", "move", "swap"), "reassign"),
        (("vehicle", "gps", "truck", "tipper", "fleet", "location"), "fleet"),
        (("attendance", "worker", "staff", "workload", "available"), "workforce"),
        (("complaint", "report", "pending", "bottleneck", "approval", "pickup"), "complaints"),
        (("duty", "duties", "sweeping", "route", "uncovered"), "duties"),
    ):
        if any(word in text for word in words):
            return kind
    return "daily"


@router.post("/agent/ask")
def agent_ask(body: AskBody, user: AuthenticatedUser = Depends(require_manager), settings: Settings = Depends(get_settings)) -> dict[str, Any]:
    now = time.monotonic()
    window = _ASKS[user.id]
    while window and now - window[0] > ASK_WINDOW_SECONDS:
        window.popleft()
    if len(window) >= ASK_LIMIT:
        raise HTTPException(status_code=429, detail="Too many questions in a few minutes. Use the quick reports, or wait a little.")
    window.append(now)

    def call_tool(name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        kind = TOOL_KINDS.get(name)
        if not kind:
            return {"error": f"Unknown tool {name}."}
        normalized, arg_error = normalize_tool_arguments(arguments)
        if arg_error:
            return {"error": arg_error}
        ward = normalized.get("ward")
        try:
            return sanitize_tool_result(build(kind, user, ward))
        except HTTPException as exc:
            return {"error": exc.detail}

    with _privileged() as connection:
        scope_label = data.scope_for(connection, user).label
    try:
        answer, used = run_agent(
            settings, body.question.strip(), [turn.model_dump() for turn in body.history], TOOLS, call_tool, _staff_names(user)
        )
        if not used:
            raise AgentUnavailable("The AI model answered without looking at current data.")
        return {
            "source": "ai",
            "answer": answer.strip() + f"\n\n---\nBased on current records ({', '.join(sorted({TOOL_TOPICS.get(name, name) for name in used}))}) · {_today().isoformat()} · {scope_label}\n",
            "tools_used": sorted(set(used)),
            "notice": None,
        }
    except AgentUnavailable as exc:
        kind = _guess_kind(body.question)
        result = build(kind, user)
        return {
            "source": "standard",
            "answer": render(kind, result),
            "tools_used": [kind],
            "notice": f"{exc} Showing the standard report instead.",
        }


# --------------------------------------------------------------------------- administrator overview


@router.get("/admin/summary")
def admin_summary(user: AuthenticatedUser = Depends(require_admin)) -> dict[str, Any]:
    today = _today()
    with _privileged() as connection:
        ensure_runs(connection, today)
    with _privileged() as connection:
        people = connection.execute(
            """
            select profile.record_class, profile.active,
              coalesce((select role.name from public.user_roles as link join public.roles as role on role.id = link.role_id
                        where link.user_id = profile.id
                        order by array_position(array['administrator','supervisor','driver','worker','citizen'], role.name) limit 1), 'citizen') as role,
              count(*) as n
            from public.profiles as profile group by 1, 2, 3
            """
        ).fetchall()
        vehicles = connection.execute(
            "select record_class, status, count(*) as n from public.fleet_vehicles group by 1, 2"
        ).fetchall()
        facilities = connection.execute(
            "select record_class, count(*) filter (where active) as n from public.facilities_ops group by 1"
        ).fetchall()
        setup = connection.execute(
            """
            select
              (select count(*) from public.corporations) as corporations,
              (select count(*) from public.gba_wards) as wards,
              (select count(distinct link.ward_id) from public.supervisor_wards as link
                join public.profiles as profile on profile.id = link.user_id
                where profile.active and profile.record_class in ('operational', 'demonstration')) as wards_with_supervisor,
              (select count(*) from public.routine_duties where active and record_class in ('operational', 'demonstration')) as duties,
              (select count(*) from public.mustering_points where active and record_class in ('operational', 'demonstration')) as points,
              (select count(*) from public.service_providers where active and record_class in ('operational', 'demonstration')) as providers,
              (select count(*) from public.reference_figures) as figures,
              (select count(*) from public.reference_sources) as sources
            """
        ).fetchone()
        reports = connection.execute(
            """
            select record_class, count(*) as total,
              count(*) filter (where status in ('submitted', 'under_review', 'needs_clarification', 'verified')) as waiting
            from public.complaints group by 1
            """
        ).fetchall()
        scope = data.Scope(None, "All wards (administrator)", True)
        today_state = data.daily_report(connection, scope, user)

    def tally(record_classes: tuple[str, ...]) -> dict[str, Any]:
        rows = [row for row in people if row["record_class"] in record_classes]
        by_role: dict[str, dict[str, int]] = {}
        for row in rows:
            entry = by_role.setdefault(row["role"], {"active": 0, "deactivated": 0})
            entry["active" if row["active"] else "deactivated"] += int(row["n"])
        return {
            "total": sum(int(row["n"]) for row in rows),
            "active": sum(int(row["n"]) for row in rows if row["active"]),
            "deactivated": sum(int(row["n"]) for row in rows if not row["active"]),
            "by_role": by_role,
        }

    def vehicle_tally(record_classes: tuple[str, ...]) -> dict[str, int]:
        result = {"available": 0, "under_repair": 0, "retired": 0}
        for row in vehicles:
            if row["record_class"] in record_classes:
                result[row["status"]] += int(row["n"])
        return result

    report_classes = {row["record_class"]: {"total": int(row["total"]), "waiting": int(row["waiting"])} for row in reports}
    return {
        "date": today.isoformat(),
        "registered": {
            "operational": {"people": tally(("operational",)), "vehicles": vehicle_tally(("operational",))},
            "demonstration": {"people": tally(("demonstration",)), "vehicles": vehicle_tally(("demonstration",))},
            "facilities": {row["record_class"]: int(row["n"]) for row in facilities},
            "duties": int(setup["duties"]),
            "mustering_points": int(setup["points"]),
            "contractors": int(setup["providers"]),
        },
        "coverage": {
            "corporations": int(setup["corporations"]),
            "wards": int(setup["wards"]),
            "wards_with_supervisor": int(setup["wards_with_supervisor"]),
        },
        "today": today_state,
        "test_activity": {
            "automated_test_accounts": tally(("automated_test",)),
            "local_development_accounts": tally(("development",)),
            "test_vehicles": vehicle_tally(("automated_test", "development")),
            "reports": report_classes,
        },
        "published": {"figures": int(setup["figures"]), "sources": int(setup["sources"])},
    }
