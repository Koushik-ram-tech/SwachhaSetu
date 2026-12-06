from __future__ import annotations

from typing import Any

from app.stage5.protocol import COORDINATE_SPACE, MODEL_NAME, MODEL_VERSION


def public_analysis(row: dict[str, Any] | None, *, staff: bool) -> dict[str, Any]:
    notices = {
        "advisory": True,
        "empty_result_does_not_mean_no_waste": True,
        "score_is_not_a_calibrated_probability": True,
        "does_not_set_weight_staff_or_dispatch": True,
        "does_not_change_complaint_status": True,
        "uncertain_collapsed_by_default": not staff,
    }
    if row is None:
        return {
            "status": "unavailable",
            "error_class": "not_scheduled",
            **notices,
        }
    detections = row.get("detections") or []
    advisory = [item for item in detections if item.get("band") == "advisory"]
    uncertain = [item for item in detections if item.get("band") == "uncertain"]
    if not staff:
        advisory = [
            {
                "band": item.get("band"),
                "xyxy_normalized": item.get("xyxy_normalized"),
            }
            for item in advisory
        ]
    payload = {
        "status": row["status"],
        "complaint_id": str(row["complaint_id"]),
        "image_sha256": row["image_sha256"],
        "model_name": row.get("model_name") or MODEL_NAME,
        "model_version": row.get("model_version") or MODEL_VERSION,
        "checkpoint_sha256": row.get("checkpoint_sha256"),
        "image_width_px": row.get("image_width_px"),
        "image_height_px": row.get("image_height_px"),
        "coordinate_space": row.get("coordinate_space") or COORDINATE_SPACE,
        "advisory_count": int(row.get("advisory_count") or 0),
        "uncertain_count": int(row.get("uncertain_count") or 0),
        "suppressed_count": int(row.get("suppressed_count") or 0),
        "completed_with_zero_detections": row["status"] == "completed"
        and int(row.get("advisory_count") or 0) == 0
        and int(row.get("uncertain_count") or 0) == 0,
        "duration_ms": row.get("duration_ms"),
        "error_class": row.get("error_class"),
        "error_message": row.get("error_message"),
        "advisory_detections": advisory if row["status"] == "completed" else [],
        **notices,
    }
    if staff and row["status"] == "completed":
        payload["uncertain_detections"] = uncertain
        payload["uncertain_collapsed_by_default"] = False
    else:
        payload["uncertain_detections"] = []
    return payload
