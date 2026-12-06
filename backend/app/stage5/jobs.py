from __future__ import annotations

import json
import uuid
from typing import Any

from app.settings import Settings
from app.stage2.db import DatabaseUnavailable, connection_privileged
from app.stage5.protocol import (
    COORDINATE_SPACE,
    EXPECTED_CHECKPOINT_SHA256,
    MODEL_NAME,
    MODEL_VERSION,
)


def schedule_analysis(
    complaint_id: str,
    image_id: str,
    image_sha256: str,
    settings: Settings,
    reporter_email: str = "",
) -> None:
    try:
        connection_cm = connection_privileged()
    except DatabaseUnavailable:
        return
    with connection_cm as connection:
        # Allowlist is an extra demonstration gate only. It never grants a role,
        # never bypasses complaint RLS, and never authorizes retry or staff RPC.
        allowed = settings.detection_email_allowlist
        if allowed and reporter_email.strip().lower() not in allowed:
            connection.execute(
                """
                insert into public.image_predictions (
                  complaint_id, complaint_image_id, image_sha256, status,
                  error_class, error_message, completed_at
                ) values (%s, %s, %s, 'unavailable', 'detection_not_authorized',
                  'Advisory detection is limited to authorized demonstration accounts.', now())
                on conflict (complaint_image_id) do nothing
                """,
                (complaint_id, image_id, image_sha256),
            )
            return
        if not settings.detection_enabled:
            connection.execute(
                """
                insert into public.image_predictions (
                  complaint_id, complaint_image_id, image_sha256, status,
                  error_class, error_message, completed_at
                ) values (%s, %s, %s, 'unavailable', 'detection_disabled',
                  'Advisory detection is turned off for this process.', now())
                on conflict (complaint_image_id) do nothing
                """,
                (complaint_id, image_id, image_sha256),
            )
            return
        prediction_id = str(uuid.uuid4())
        inserted = connection.execute(
            """
            insert into public.image_predictions (
              id, complaint_id, complaint_image_id, image_sha256, status
            ) values (%s, %s, %s, %s, 'pending')
            on conflict (complaint_image_id) do nothing
            returning id
            """,
            (prediction_id, complaint_id, image_id, image_sha256),
        ).fetchone()
        if not inserted:
            return
        connection.execute(
            """
            insert into public.detection_jobs (
              complaint_id, complaint_image_id, prediction_id, image_sha256,
              status, max_attempts
            ) values (%s, %s, %s, %s, 'pending', %s)
            on conflict (complaint_image_id) do nothing
            """,
            (complaint_id, image_id, inserted["id"], image_sha256, settings.detection_max_attempts),
        )


def recover_interrupted_jobs(timeout_seconds: int) -> int:
    with connection_privileged() as connection:
        result = connection.execute(
            """
            update public.detection_jobs
            set status = 'pending',
                locked_at = null,
                locked_by = null,
                updated_at = now()
            where status = 'processing'
              and (
                locked_at is null
                or locked_at < now() - make_interval(secs => %s)
              )
            """,
            (str(int(timeout_seconds)),),
        )
        connection.execute(
            """
            update public.image_predictions as prediction
            set status = 'pending', updated_at = now()
            from public.detection_jobs as job
            where prediction.id = job.prediction_id
              and job.status = 'pending'
              and prediction.status = 'processing'
            """
        )
        return int(result.rowcount or 0)


def claim_job(worker_id: str) -> dict[str, Any] | None:
    with connection_privileged() as connection:
        row = connection.execute(
            """
            with due as (
              select id
              from public.detection_jobs
              where status = 'pending' and run_after <= now()
              order by created_at
              for update skip locked
              limit 1
            )
            update public.detection_jobs as job
            set status = 'processing',
                locked_at = now(),
                locked_by = %s,
                claim_id = gen_random_uuid(),
                attempts = job.attempts + 1,
                updated_at = now()
            from due
            where job.id = due.id
            returning job.*
            """,
            (worker_id,),
        ).fetchone()
        if not row:
            return None
        connection.execute(
            """
            update public.image_predictions
            set status = 'processing', started_at = coalesce(started_at, now()), updated_at = now()
            where id = %s
            """,
            (str(row["prediction_id"]),),
        )
        return dict(row)


def load_current_image(image_id: str) -> dict[str, Any] | None:
    with connection_privileged() as connection:
        return connection.execute(
            """
            select id, complaint_id, storage_path, sha256, width_px, height_px
            from public.complaint_images
            where id = %s
            """,
            (image_id,),
        ).fetchone()


def finish_unavailable(job: dict[str, Any], error_class: str, message: str) -> None:
    _finish(job, "unavailable", error_class, message, None)


def finish_failed(job: dict[str, Any], error_class: str, message: str) -> None:
    terminal = "failed" if int(job["attempts"]) >= int(job["max_attempts"]) else "pending"
    _finish(job, terminal, error_class, message, None)


def finish_completed(job: dict[str, Any], result: Any, image_sha256: str) -> None:
    persisted = [
        {
            "score": box.score,
            "band": box.band,
            "xyxy_normalized": box.xyxy_normalized,
            "xyxy_oriented_px": box.xyxy_oriented_px,
        }
        for box in result.detections
        if box.band in {"advisory", "uncertain"}
    ]
    payload = {
        "status": "completed",
        "model_name": result.model_name,
        "model_version": result.model_version,
        "checkpoint_sha256": result.checkpoint_sha256,
        "image_width_px": result.width,
        "image_height_px": result.height,
        "coordinate_space": result.coordinate_space or COORDINATE_SPACE,
        "detections": persisted,
        "advisory_count": len(result.advisory),
        "uncertain_count": len(result.uncertain),
        "suppressed_count": result.suppressed_count,
        "duration_ms": result.duration_ms,
        "error_class": None,
        "error_message": None,
    }
    _finish(job, "completed", None, None, payload, image_sha256=image_sha256)


def _finish(
    job: dict[str, Any],
    status: str,
    error_class: str | None,
    message: str | None,
    result: dict[str, Any] | None,
    image_sha256: str | None = None,
) -> None:
    with connection_privileged() as connection:
        current = connection.execute(
            "select sha256 from public.complaint_images where id = %s",
            (str(job["complaint_image_id"]),),
        ).fetchone()
        if current is None:
            status = "failed"
            error_class = error_class or "image_unreadable"
            message = "The complaint photograph is no longer stored."
        elif image_sha256 and current["sha256"] != image_sha256:
            status = "failed"
            error_class = "stale_image"
            message = "The photograph changed before analysis could be stored."
            result = None
        elif str(job["image_sha256"]) != str(current["sha256"]):
            status = "failed"
            error_class = "stale_image"
            message = "The job no longer matches the stored photograph."
            result = None
        job_status = status
        if status == "pending":
            job_status = "pending"
            prediction_status = "pending"
        else:
            prediction_status = status
        claimed = connection.execute(
            """
            update public.detection_jobs
            set status = %s,
                locked_at = null,
                locked_by = null,
                run_after = case when %s = 'pending' then now() + interval '5 seconds' else run_after end,
                last_error_class = %s,
                last_error_message = %s,
                updated_at = now()
            where id = %s
              and status = 'processing'
              and claim_id is not distinct from %s
            """,
            (
                job_status if status != "pending" else "pending",
                status,
                error_class,
                message,
                str(job["id"]),
                str(job["claim_id"]) if job.get("claim_id") else None,
            ),
        )
        if claimed.rowcount == 0:
            return
        if status == "pending":
            connection.execute(
                """
                update public.image_predictions
                set status = 'pending', error_class = %s, error_message = %s, updated_at = now()
                where id = %s and status = 'processing'
                """,
                (error_class, message, str(job["prediction_id"])),
            )
            return
        if result:
            connection.execute(
                """
                update public.image_predictions
                set status = 'completed',
                    model_name = %s,
                    model_version = %s,
                    checkpoint_sha256 = %s,
                    image_width_px = %s,
                    image_height_px = %s,
                    coordinate_space = %s,
                    detections = %s::jsonb,
                    advisory_count = %s,
                    uncertain_count = %s,
                    suppressed_count = %s,
                    duration_ms = %s,
                    error_class = null,
                    error_message = null,
                    completed_at = now(),
                    updated_at = now()
                where id = %s
                  and image_sha256 = %s
                  and status in ('processing', 'pending')
                """,
                (
                    result["model_name"],
                    result["model_version"],
                    result["checkpoint_sha256"],
                    result["image_width_px"],
                    result["image_height_px"],
                    result["coordinate_space"],
                    json.dumps(result["detections"]),
                    result["advisory_count"],
                    result["uncertain_count"],
                    result["suppressed_count"],
                    result["duration_ms"],
                    str(job["prediction_id"]),
                    str(job["image_sha256"]),
                ),
            )
        else:
            connection.execute(
                """
                update public.image_predictions
                set status = %s,
                    error_class = %s,
                    error_message = %s,
                    model_name = %s,
                    model_version = %s,
                    checkpoint_sha256 = %s,
                    completed_at = now(),
                    updated_at = now()
                where id = %s
                """,
                (
                    prediction_status,
                    error_class,
                    message,
                    MODEL_NAME if prediction_status != "unavailable" else None,
                    MODEL_VERSION if prediction_status != "unavailable" else None,
                    EXPECTED_CHECKPOINT_SHA256 if prediction_status == "failed" else None,
                    str(job["prediction_id"]),
                ),
            )


def retry_job(complaint_id: str) -> dict[str, Any] | None:
    with connection_privileged() as connection:
        job = connection.execute(
            """
            select * from public.detection_jobs
            where complaint_id = %s
            """,
            (complaint_id,),
        ).fetchone()
        if not job:
            return None
        if job["status"] not in {"failed", "unavailable"}:
            return dict(job)
        image = connection.execute(
            "select sha256 from public.complaint_images where id = %s",
            (str(job["complaint_image_id"]),),
        ).fetchone()
        if not image:
            return dict(job)
        connection.execute(
            """
            update public.detection_jobs
            set status = 'pending',
                attempts = 0,
                run_after = now(),
                locked_at = null,
                locked_by = null,
                claim_id = null,
                image_sha256 = %s,
                last_error_class = null,
                last_error_message = null,
                updated_at = now()
            where id = %s
            """,
            (image["sha256"], str(job["id"])),
        )
        connection.execute(
            """
            update public.image_predictions
            set status = 'pending',
                image_sha256 = %s,
                detections = '[]'::jsonb,
                advisory_count = 0,
                uncertain_count = 0,
                suppressed_count = 0,
                error_class = null,
                error_message = null,
                completed_at = null,
                started_at = null,
                updated_at = now()
            where id = %s
            """,
            (image["sha256"], str(job["prediction_id"])),
        )
        return dict(connection.execute("select * from public.detection_jobs where id = %s", (str(job["id"]),)).fetchone())


def prediction_for_complaint(connection, complaint_id: str) -> dict[str, Any] | None:
    return connection.execute(
        """
        select * from public.image_predictions
        where complaint_id = %s
        order by created_at desc
        limit 1
        """,
        (complaint_id,),
    ).fetchone()


def privileged_prediction(complaint_id: str) -> dict[str, Any] | None:
    with connection_privileged() as connection:
        return prediction_for_complaint(connection, complaint_id)
