from __future__ import annotations

import json
import threading
from typing import Any

from app.settings import Settings, get_settings
from app.stage2.db import DatabaseUnavailable, connection_privileged
from app.stage7.hashing import hamming_hex

SIGNAL = "spatial_hash"


def schedule_duplicate_scan(complaint_id: str) -> None:
    thread = threading.Thread(target=_safe_generate, args=(complaint_id,), daemon=True)
    thread.start()


def _safe_generate(complaint_id: str) -> None:
    try:
        generate_candidates(complaint_id)
    except Exception:
        return


def generate_candidates(complaint_id: str, settings: Settings | None = None) -> int:
    active = settings or get_settings()
    distance_m = float(active.duplicate_distance_m)
    time_seconds = float(active.duplicate_time_hours) * 3600
    hamming_max = int(active.duplicate_hamming_max)
    try:
        connection_cm = connection_privileged()
    except DatabaseUnavailable:
        return 0
    written = 0
    with connection_cm as connection:
        source = connection.execute(
            """
            select complaint.id, complaint.status, complaint.submitted_at, complaint.geom,
                   image.sha256, image.perceptual_hash
            from public.complaints as complaint
            left join public.complaint_images as image on image.complaint_id = complaint.id
            where complaint.id = %s
            order by image.created_at
            limit 1
            """,
            (complaint_id,),
        ).fetchone()
        if not source:
            return 0
        nearby = connection.execute(
            """
            select other.id
            from public.complaints as other
            join public.complaints as src on src.id = %s
            where other.id <> src.id
              and other.status <> 'rejected'
              and src.geom is not null
              and other.geom is not null
              and ST_DWithin(other.geom, src.geom, %s)
              and abs(extract(epoch from (other.submitted_at - src.submitted_at))) <= %s
              and (
                src.gba_ward_id is null
                or other.gba_ward_id is null
                or src.gba_ward_id = other.gba_ward_id
              )
            """,
            (complaint_id, distance_m, time_seconds),
        ).fetchall()
        hashed = []
        if source["sha256"]:
            hashed = connection.execute(
                """
                select distinct other.complaint_id as id
                from public.complaint_images as other
                where other.sha256 = %s and other.complaint_id <> %s
                """,
                (source["sha256"], complaint_id),
            ).fetchall()
        ids = {str(row["id"]) for row in nearby} | {str(row["id"]) for row in hashed}
        for other_id in ids:
            other = connection.execute(
                """
                select complaint.id, complaint.status, complaint.submitted_at,
                       ST_Distance(complaint.geom, src.geom) as distance_m,
                       abs(extract(epoch from (complaint.submitted_at - src.submitted_at))) / 60.0 as time_delta_min,
                       image.sha256, image.perceptual_hash
                from public.complaints as complaint
                join public.complaints as src on src.id = %s
                left join public.complaint_images as image on image.complaint_id = complaint.id
                where complaint.id = %s
                order by image.created_at
                limit 1
                """,
                (complaint_id, other_id),
            ).fetchone()
            if not other:
                continue
            dist = float(other["distance_m"]) if other["distance_m"] is not None else None
            minutes = float(other["time_delta_min"]) if other["time_delta_min"] is not None else None
            exact = bool(source["sha256"] and other["sha256"] and source["sha256"] == other["sha256"])
            hamm = hamming_hex(source["perceptual_hash"], other["perceptual_hash"])
            reasons: list[str] = []
            if dist is not None and dist <= distance_m:
                reasons.append("nearby")
            if minutes is not None and minutes <= active.duplicate_time_hours * 60:
                reasons.append("within_time_window")
            if exact:
                reasons.append("exact_sha256")
            if hamm is not None and hamm <= hamming_max:
                reasons.append("perceptual_similar")
            if exact and dist is not None and dist > distance_m:
                reasons.append("distant_identical_image")
            if other["status"] in {"resolved", "cleanup_task_created"} and "nearby" in reasons:
                if other["status"] == "resolved":
                    reasons.append("near_resolved")
            if not reasons:
                continue
            left, right = sorted([complaint_id, other_id])
            evidence = {
                "distance_m": round(dist, 2) if dist is not None else None,
                "time_delta_min": round(minutes, 2) if minutes is not None else None,
                "exact_sha256": exact,
                "perceptual_hamming": hamm,
                "other_status": other["status"],
                "thresholds": {
                    "distance_m": distance_m,
                    "time_hours": active.duplicate_time_hours,
                    "hamming_max": hamming_max,
                    "unvalidated": True,
                },
                "note": "These measurements are candidate evidence. They are not a probability that the reports describe the same incident.",
            }
            connection.execute(
                """
                insert into public.complaint_duplicate_candidates (
                  left_complaint_id, right_complaint_id, signal, score, status,
                  distance_m, time_delta_min, exact_sha256, perceptual_hamming,
                  reason_codes, evidence
                ) values (%s, %s, %s, null, 'candidate', %s, %s, %s, %s, %s, %s::jsonb)
                on conflict (left_complaint_id, right_complaint_id, signal) do update
                set distance_m = excluded.distance_m,
                    time_delta_min = excluded.time_delta_min,
                    exact_sha256 = excluded.exact_sha256,
                    perceptual_hamming = excluded.perceptual_hamming,
                    reason_codes = excluded.reason_codes,
                    evidence = excluded.evidence
                where public.complaint_duplicate_candidates.status = 'candidate'
                """,
                (
                    left,
                    right,
                    SIGNAL,
                    dist,
                    minutes,
                    exact,
                    hamm,
                    reasons,
                    json.dumps(evidence),
                ),
            )
            written += 1
            connection.execute(
                """
                insert into public.audit_logs (actor_id, action, entity, snapshot)
                values (null, 'duplicate.candidate_generated', 'complaint_duplicate_candidates', %s::jsonb)
                """,
                (json.dumps({"left": left, "right": right, "reason_codes": reasons}),),
            )
    return written


def serialize_candidate(row: dict[str, Any], viewed: str) -> dict[str, Any]:
    left = str(row["left_complaint_id"])
    right = str(row["right_complaint_id"])
    other = right if viewed == left else left
    return {
        "id": str(row["id"]),
        "other_complaint_id": other,
        "status": row["status"],
        "distance_m": float(row["distance_m"]) if row["distance_m"] is not None else None,
        "time_delta_min": float(row["time_delta_min"]) if row["time_delta_min"] is not None else None,
        "exact_sha256": bool(row["exact_sha256"]),
        "perceptual_hamming": row["perceptual_hamming"],
        "reason_codes": list(row["reason_codes"] or []),
        "evidence": row["evidence"] or {},
        "reviewed_at": row["reviewed_at"].isoformat() if row.get("reviewed_at") else None,
        "review_note": row.get("review_note"),
        "note": "A suggested duplicate is not a merge, a fraud finding, or a calibrated probability.",
    }


def parse_sql_error(message: str) -> tuple[int, str]:
    text = message.lower()
    if "forbidden" in text:
        return 403, "This role cannot review that duplicate suggestion."
    if "existing_cleanup_conflict" in text:
        return 409, (
            "Both reports already have cleanup tasks. Do not merge them here. "
            "If approved assignments must change, use Stage 6 disruption recovery."
        )
    if "incident_conflict" in text:
        return 409, "Those reports already belong to different incidents."
    if "already_confirmed" in text:
        return 409, "That suggestion was already confirmed."
    if "missing_candidate" in text or "missing_complaint" in text or "missing_evidence" in text:
        return 404, "That duplicate suggestion is not available."
    if "invalid_primary" in text:
        return 422, "Choose one of the two complaints in this suggestion as the primary report."
    first = message.splitlines()[0][:180]
    return 400, f"The duplicate decision could not be stored. {first}"


