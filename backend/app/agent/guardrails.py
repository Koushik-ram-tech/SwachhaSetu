"""Setu AI tool guardrails: allowlisted tools, strict arguments, safe free text."""

from __future__ import annotations

import re
from typing import Any

ALLOWED_TOOLS = frozenset({
    "get_daily_report",
    "get_duties",
    "get_workforce",
    "get_fleet",
    "get_complaints",
    "plan_absence_recovery",
    "plan_breakdown_recovery",
    "suggest_reassignments",
    "plan_next_day",
})

_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")
_UNTRUSTED_TEXT_KEYS = frozenset({
    "open_issues",
    "problem",
    "reason",
    "why",
    "infeasible",
    "excluded",
    "how_to_apply",
    "unknown",
})


def normalize_tool_arguments(raw: Any) -> tuple[dict[str, Any], str | None]:
    """Only optional ward is allowed. Returns normalized args and an error message."""
    if raw is None:
        return {}, None
    if not isinstance(raw, dict):
        return {}, "Tool arguments must be a JSON object."
    extra = set(raw) - {"ward"}
    if extra:
        return {}, f"Unexpected fields: {', '.join(sorted(extra))}."
    ward = raw.get("ward")
    if ward is None:
        return {}, None
    if not isinstance(ward, str):
        return {}, "ward must be a string."
    cleaned = ward.strip()
    if len(cleaned) > 80:
        return {}, "ward is too long."
    if not cleaned:
        return {}, None
    return {"ward": cleaned}, None


def _clean_free_text(text: str) -> str:
    text = _CONTROL.sub("", text).replace("\n", " ").replace("\r", " ")
    return " ".join(text.split())[:240]


def sanitize_tool_result(payload: Any) -> Any:
    """Flatten control characters in untrusted free-text fields before the model sees them."""
    if isinstance(payload, dict):
        return {
            key: _clean_free_text(value) if key in _UNTRUSTED_TEXT_KEYS and isinstance(value, str) else sanitize_tool_result(value)
            for key, value in payload.items()
        }
    if isinstance(payload, list):
        return [sanitize_tool_result(item) for item in payload]
    return payload