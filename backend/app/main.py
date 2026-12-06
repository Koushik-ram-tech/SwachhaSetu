import asyncio
import logging
from contextlib import asynccontextmanager, suppress

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.deps import AuthenticatedUser, CurrentUser, current_user, require_manager
from app.settings import get_settings
from app.stage4.routes import register as register_complaints
from app.stage4.routes import router as complaints_router
from app.stage5.routes import register as register_analysis
from app.stage5.routes import router as analysis_router
from app.stage5.worker import start_worker, stop_worker
from app.agent.routes import router as agent_router
from app.ops.routes import router as ops_router
from app.workflow.community import router as community_router
from app.workflow.routes import router as workflow_router


GENERATE_EVERY_SECONDS = 600


def _generate_today() -> None:
    """Create today's routine duty runs (Asia/Kolkata date) from the active schedules. Idempotent."""
    from app.ops.routes import ensure_runs
    from app.workflow.routes import _privileged

    with _privileged() as connection:
        ensure_runs(connection)


async def _daily_duties() -> None:
    # Regular work exists whether or not anyone opens a dashboard. Runs every 10 minutes, so a new
    # day's runs appear shortly after midnight; every read path also calls ensure_runs.
    while True:
        try:
            await asyncio.to_thread(_generate_today)
        except Exception:  # the database may be down; try again next round
            logging.getLogger("swachhasetu").warning("Could not generate today's duty runs", exc_info=True)
        await asyncio.sleep(GENERATE_EVERY_SECONDS)


@asynccontextmanager
async def lifespan(_: FastAPI):
    start_worker()
    task = asyncio.create_task(_daily_duties())
    try:
        yield
    finally:
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task
        stop_worker()


app = FastAPI(title="SwachhaSetu API", version="0.2.0", lifespan=lifespan)
settings = get_settings()
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "apikey"],
)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "swachhasetu-api"}


@app.get("/clock")
def clock() -> dict:
    """The app's date and time of day, and whether the local demonstration clock is on."""
    from app.ops.eligibility import clock_info

    return clock_info()


@app.get("/me", response_model=CurrentUser)
def me(user: AuthenticatedUser = Depends(current_user)) -> CurrentUser:
    return user


@app.get("/authorization/supervisor-probe")
def supervisor_probe(_: AuthenticatedUser = Depends(require_manager)) -> dict[str, str]:
    return {"status": "allowed"}


register_complaints(current_user)
app.include_router(complaints_router)
register_analysis(current_user)
app.include_router(analysis_router)
app.include_router(workflow_router)
app.include_router(community_router)
app.include_router(ops_router)
app.include_router(agent_router)
