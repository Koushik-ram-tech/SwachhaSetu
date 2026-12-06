from __future__ import annotations

from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException

from app.stage2.db import DatabaseUnavailable, connection_as
from app.stage5.jobs import privileged_prediction, retry_job
from app.stage5.present import public_analysis

router = APIRouter()


def _staff(user: Any) -> bool:
    return "supervisor" in user.roles or "administrator" in user.roles


def register(current_user: Any) -> None:
    @router.get("/complaints/{complaint_id}/analysis")
    def read_analysis(complaint_id: UUID, user=Depends(current_user)) -> dict[str, Any]:
        try:
            with connection_as(user.id) as connection:
                complaint = connection.execute(
                    "select id from public.complaints where id = %s",
                    (str(complaint_id),),
                ).fetchone()
                if not complaint:
                    raise HTTPException(status_code=404, detail="That complaint is not available.")
                if not _staff(user) and "citizen" not in user.roles:
                    raise HTTPException(status_code=403, detail="This role cannot read analysis.")
        except DatabaseUnavailable as exc:
            raise HTTPException(status_code=503, detail="Operational records are unavailable.") from exc
        row = privileged_prediction(str(complaint_id))
        return public_analysis(row, staff=_staff(user))

    @router.post("/complaints/{complaint_id}/analysis/retry")
    def retry_analysis(
        complaint_id: UUID,
        user=Depends(current_user),
    ) -> dict[str, Any]:
        if not _staff(user):
            raise HTTPException(status_code=403, detail="This role cannot retry analysis.")
        try:
            with connection_as(user.id) as connection:
                complaint = connection.execute(
                    "select id from public.complaints where id = %s",
                    (str(complaint_id),),
                ).fetchone()
                if not complaint:
                    raise HTTPException(status_code=404, detail="That complaint is not available.")
        except DatabaseUnavailable as exc:
            raise HTTPException(status_code=503, detail="Operational records are unavailable.") from exc
        job = retry_job(str(complaint_id))
        if job is None:
            raise HTTPException(status_code=409, detail="There is no analysis job to retry.")
        row = privileged_prediction(str(complaint_id))
        return public_analysis(row, staff=True)
