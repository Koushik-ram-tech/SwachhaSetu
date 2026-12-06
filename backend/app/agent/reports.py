"""Plain-text operational reports built straight from database results (D45).

These work without OpenRouter and are what the quick actions return. Every number
comes from app.agent.data; nothing is estimated.
"""

from __future__ import annotations

from typing import Any

KINDS = {
    "daily": "Daily operations report",
    "duties": "Duties today",
    "workforce": "Attendance and workload",
    "fleet": "Vehicles and GPS",
    "complaints": "Pending reports and bottlenecks",
    "absence": "Worker absence recovery plan",
    "breakdown": "Vehicle breakdown recovery plan",
    "reassign": "Reassignment suggestions",
    "next_day": "Plan for tomorrow",
}


def _line(label: str, value: Any) -> str:
    return f"- {label}: **{value}**"


def _header(title: str, data: dict[str, Any]) -> list[str]:
    weekday = f" ({data['weekday']})" if data.get("weekday") else ""
    date = f"Date: {data['date']}{weekday} · " if data.get("date") else ""
    return [f"# {title}", f"{date}Scope: {data['scope']}", ""]


def _duty_line(item: dict[str, Any]) -> str:
    who = item.get("assignee") or "no one"
    vehicle = f", {item['vehicle']}" if item.get("vehicle") else ""
    helper = f" + helper {item['helper']}" if item.get("helper") else ""
    time = f", {item['time']}" if item.get("time") else ""
    return f"- {item['duty']} ({item.get('ward') or 'no ward'}{time}): {who}{helper}{vehicle} · {item['status']} · {item.get('attendance', '')}"


def _plan_lines(steps: list[dict[str, Any]]) -> list[str]:
    lines = []
    for step in steps:
        time = f", {step['time']}" if step.get("time") else ""
        lines.append(f"- **{step['duty']}** ({step.get('ward') or 'no ward'}{time}): {step['problem']}.")
        if step.get("proposal"):
            proposal = step["proposal"]
            vehicle = f" with {proposal['vehicle']}" if proposal.get("vehicle") else ""
            helper = ""
            if proposal.get("helper"):
                helper = f" and helper {proposal['helper']}" + (" (from another crew, if they agree)" if proposal.get("helper_from_another_crew") else "")
            lines.append(f"  - Proposed (not applied): give to **{proposal['give_to']}**{vehicle}{helper}. {proposal['why']}")
            lines.append(f"  - Checked now: {', '.join(step.get('checks_passed') or [])}.")
        elif step.get("infeasible"):
            lines.append(f"  - No valid option, keep it pending: {step.get('infeasible')}")
        else:
            lines.append(f"  - {step.get('status', '').capitalize()}.")
    return lines


def _pickup_lines(items: list[dict[str, Any]]) -> list[str]:
    lines = []
    for item in items:
        lines.append(f"- **{item['job']}** ({item.get('ward') or 'no ward'}, {item.get('waste') or 'waste type not given'}), now on {item.get('current_vehicle') or 'no vehicle'}.")
        if item.get("proposal"):
            proposal = item["proposal"]
            helper = f" and helper {proposal['helper']}" if proposal.get("helper") else ""
            window = f", window {proposal['window']}" if proposal.get("window") else ""
            lines.append(f"  - Proposed (not applied): {proposal['vehicle']} with {proposal['driver']}{helper}{window}. {proposal['why']}")
            lines.append(f"  - Checked now: {', '.join(item.get('checks_passed') or [])}.")
        else:
            lines.append(f"  - No valid option, keep it pending: {item.get('infeasible')}")
    return lines


def _booked_lines(booked: list[dict[str, Any]], alerts: list[dict[str, Any]]) -> list[str]:
    lines = []
    if booked:
        lines += ["", "## Extra cleanups booked today (confirmed)"] + [
            f"- {item['window']} · {item['job']} ({item['ward']}): worker {item['worker'] or '—'}"
            f"{', driver ' + item['driver'] if item['driver'] else ''}{', helper ' + item['helper'] if item['helper'] else ''}"
            f"{', ' + item['vehicle'] if item['vehicle'] else ''} · {item['stage']}"
            for item in booked
        ]
    if alerts:
        lines += ["", "## Cleanups to reassign or reschedule"] + [f"- {item['job']}: {item['reason']}" for item in alerts]
    return lines


def render(kind: str, data: dict[str, Any]) -> str:
    title = KINDS[kind]
    out = _header(title, data)
    if kind == "daily":
        duties, people, fleet = data["duties"], data["attendance"], data["fleet"]
        out += [
            "## Routine duties",
            _line("Scheduled", duties["total"]), _line("Done", duties["done"]), _line("In progress", duties["in_progress"]),
            _line("Not started", duties["not_started"]), _line("Handed back", duties["handed_back"]), _line("Need cover", duties["uncovered"]),
        ]
        out += [_line("Crew late, not yet absent", duties["crew_late"]), _line("Not yet due", duties["not_yet_due"])]
        out += [f"  - {item['duty']}: {item['problem']}" for item in data["uncovered_duties"]]
        out += [
            "", "## Attendance",
            _line("Staff scheduled today", people["scheduled_today"]), _line("Checked in", people["checked_in"]),
            _line("Absent", people["absent"]), _line("Late", people["late"]), _line("Not yet due", people["not_yet_due"]),
        ]
        if data["absent_today"]:
            out.append(f"  - Absent: {', '.join(data['absent_today'])}")
        if data["late_not_yet_absent"]:
            out.append(f"  - Late: {', '.join(data['late_not_yet_absent'])}")
        out += [
            "", "## Vehicles",
            _line("Vehicles", fleet["vehicles"]), _line("Ready", fleet["ready"]), _line("Under repair", fleet["under_repair"]),
            _line("Not ready or no helper", fleet["not_ready_or_no_helper"]), _line("Not checked in", fleet["not_checked_in"]),
            _line("GPS live", fleet["gps_live"]), _line("GPS stale or offline", fleet["gps_stale_or_offline"]),
        ]
        out += [f"  - {item['vehicle']}: {item['readiness']}{'; ' + item['open_issues'] if item['open_issues'] else ''}" for item in data["vehicles_with_problems"]]
        reports, cleanups = data["reports"], data["cleanups"]
        out += [
            "", "## Reports and cleanups",
            _line("New reports to review", reports["new"]), _line("Waiting for the citizen", reports["waiting_for_citizen"]),
            _line("Cleanups needing a new assignee", cleanups["needs_new_assignee"]), _line("Not started", cleanups["cleanup_not_started"]),
            _line("In progress", cleanups["cleanup_in_progress"]), _line("Waiting for pickup", cleanups["waiting_for_pickup"]),
            _line("Collected, unloading not recorded", cleanups["collected_not_unloaded"]),
            _line("Unloading to verify", cleanups["unloading_to_verify"]), _line("Waiting for approval", cleanups["waiting_for_approval"]),
        ]
        out += _booked_lines(data["extra_cleanups_booked_today"], data["cleanups_needing_reassignment_or_reschedule"])
    elif kind == "duties":
        counts = data["counts"]
        out += [
            _line("Scheduled", counts["total"]), _line("Done", counts["done"]), _line("In progress", counts["in_progress"]),
            _line("Not started", counts["not_started"]), _line("Handed back", counts["handed_back"]), _line("Need cover", counts["uncovered"]),
            _line("Crew late, not yet absent", counts["crew_late"]), _line("Not yet due", counts["not_yet_due"]), "",
        ]
        for label, test in (
            ("Need cover", lambda item: item["problem"]),
            ("In progress", lambda item: item["status"] == "in progress" and not item["problem"]),
            ("Not started", lambda item: item["status"] == "not started" and not item["problem"]),
            ("Done", lambda item: item["status"] == "done"),
        ):
            group = [item for item in data["duties"] if test(item)]
            if group:
                out.append(f"## {label} ({len(group)})")
                out += [_duty_line(item) + (f" · {item['problem']}" if item["problem"] else "") for item in group]
                out.append("")
    elif kind == "workforce":
        counts = data["counts"]
        out += [
            _line("Staff in scope", counts["staff_in_scope"]), _line("Scheduled today", counts["scheduled_today"]),
            _line("Checked in", counts["checked_in"]), _line("Absent", counts["absent"]), _line("Late", counts["late"]),
            _line("Not yet due", counts["not_yet_due"]),
            _line("Ended duty", counts["ended_duty"]), _line("Checked in with no work left", counts["available_with_no_work_left"]), "",
            "| Name | Job | Attendance | Routine left | Extra jobs |", "|---|---|---|---|---|",
        ]
        out += [
            f"| {person['name']} | {person['designation'] or person['role']} | {person['attendance']} | {person['routine_duties_left']} | {person['open_extra_jobs']} |"
            for person in data["people"]
        ]
    elif kind == "fleet":
        counts = data["counts"]
        out += [
            _line("Vehicles", counts["vehicles"]), _line("Ready", counts["ready"]), _line("Under repair", counts["under_repair"]),
            _line("Not ready or no helper", counts["not_ready_or_no_helper"]), _line("Not checked in", counts["not_checked_in"]),
            _line("GPS live", counts["gps_live"]), _line("GPS stale or offline", counts["gps_stale_or_offline"]),
            _line("Not sharing location", counts["gps_not_sharing"]), "",
            "| Vehicle | Type | Driver | Helper | Readiness | GPS | Pickups waiting |", "|---|---|---|---|---|---|---|",
        ]
        out += [
            f"| {item['vehicle']} | {item['type']} | {item['driver'] or '—'} | {item['helper'] or '—'} | {item['readiness']} | "
            f"{item['gps']}{' (' + item['last_position'] + ')' if item['last_position'] else ''} | {item['pickups_waiting']} |"
            for item in data["vehicles"]
        ]
        issues = [item for item in data["vehicles"] if item["open_issues"]]
        if issues:
            out += ["", "## Open vehicle issues"] + [f"- {item['vehicle']}: {item['open_issues']}" for item in issues]
        out += ["", "GPS shows how recent the last shared position is. Positions themselves are not included here."]
    elif kind == "complaints":
        reports, counts = data["reports_waiting_for_review"], data["cleanup_counts"]
        out += [
            _line("New reports to review", reports["new"]), _line("Waiting for the citizen", reports["waiting_for_citizen"]), "",
            "## Cleanups by stage",
            _line("Need a new assignee", counts["needs_new_assignee"]), _line("Not started", counts["cleanup_not_started"]),
            _line("In progress", counts["cleanup_in_progress"]), _line("Waiting for pickup", counts["waiting_for_pickup"]),
            _line("Collected, unloading not recorded", counts["collected_not_unloaded"]),
            _line("Unloading to verify", counts["unloading_to_verify"]), _line("Waiting for approval", counts["waiting_for_approval"]),
        ]
        out += _booked_lines(data["extra_cleanups_booked_today"], data["cleanups_needing_reassignment_or_reschedule"])
        if data["oldest_waiting_reports"]:
            out += ["", "## Oldest reports waiting"] + [
                f"- {item['reference']} · {item['ward']} · {item['waste'] or 'type not given'} · {item['status']} · waiting {item['waiting']}"
                for item in data["oldest_waiting_reports"]
            ]
        labels = {
            "needs_new_assignee": "Need a new assignee", "cleanup_not_started": "Not started", "cleanup_in_progress": "In progress",
            "waiting_for_pickup": "Waiting for pickup", "collected_not_unloaded": "Collected, unloading not recorded",
            "unloading_to_verify": "Unloading to verify", "waiting_for_approval": "Waiting for approval",
        }
        for key, items in data["bottlenecks"].items():
            out += ["", f"## {labels[key]}"] + [
                f"- {item['job']} · {item['ward']} · {item['worker'] or 'no worker'} · {item['vehicle'] or 'no vehicle'} · {item['age']}" for item in items
            ]
        out += ["", data["excluded"]]
    elif kind == "absence":
        out += [_line("Duties needing cover", len(data["plan"])), _line("Can be covered now", data["covered"]), _line("Cannot be covered now", data["not_covered"]), ""]
        out += _plan_lines(data["plan"]) or ["Every routine duty has its person checked in."]
        out += ["", data["how_to_apply"]]
    elif kind == "breakdown":
        out += ["## Routine duties on a broken or unready vehicle"] + (_plan_lines(data["routine_duties"]) or ["None."])
        out += ["", "## Extra pickups on an unavailable vehicle"] + (_pickup_lines(data["extra_pickups"]) or ["None."])
        out += ["", data["how_to_apply"]]
    elif kind == "reassign":
        out += ["## Routine duties"] + (_plan_lines(data["routine_duties"]) or ["Nothing needs reassigning."])
        out += ["", "## Cleanups"] + (_pickup_lines(data["cleanups"]) or ["Nothing needs reassigning."])
        out += ["", data["how_to_apply"]]
    elif kind == "next_day":
        out += [_line("Routine duties scheduled", len(data["duties"])), _line("With a risk to check", data["duties_with_risks"]), ""]
        for item in data["duties"]:
            risk = f" · ⚠ {'; '.join(item['risks'])}" if item["risks"] else ""
            out.append(f"- {item['time'] or 'no time set'} · {item['duty']} ({item['ward'] or 'no ward'}): {item['assignee'] or 'no one'}{', ' + item['vehicle'] if item['vehicle'] else ''}{risk}")
        if data["extra_cleanups_booked"]:
            out += ["", "## Extra cleanups booked"] + [
                f"- {item['window'] or 'no window'} · {item['job']} ({item['ward']}): {item['worker'] or 'no worker'}"
                f"{', ' + item['driver'] + ' with ' + item['vehicle'] if item['driver'] and item['vehicle'] else ''}"
                for item in data["extra_cleanups_booked"]
            ]
        carried = data["carried_over"]
        out += [
            "", "## Carried over",
            _line("Reports waiting for review", carried["reports_waiting_for_review"]["new"]),
            _line("Cleanups needing a new assignee", carried["cleanups"]["needs_new_assignee"]),
            _line("Cleanups not finished", carried["cleanups"]["cleanup_not_started"] + carried["cleanups"]["cleanup_in_progress"]),
            _line("Cleanups to reassign or reschedule", len(carried["needing_reassignment_or_reschedule"])),
            "", data["unknown"],
        ]
    return "\n".join(out).rstrip() + "\n"
