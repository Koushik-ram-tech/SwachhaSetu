from uuid import UUID

from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from app.auth import AuthError, verify_access_token
from app.identity import names_from, rest_get
from app.settings import Settings, get_settings
from app.stage2.routes import register as register_stage2
from app.stage2.routes import router as stage2_router
from app.stage3.routes import register as register_stage3
from app.stage3.routes import router as stage3_router
from app.stage4.routes import register as register_stage4
from app.stage4.routes import router as stage4_router

app = FastAPI(title="SwachhaSetu API", version="0.1.0")
settings = get_settings()
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "apikey"],
)


class CurrentUser(BaseModel):
    id: str
    email: str
    display_name: str
    roles: list[str]
    ward_ids: list[str]


class AuthenticatedUser(CurrentUser):
    token: str


class WardView(BaseModel):
    id: str
    name: str
    geometry_type: str
    provenance: str


def bearer_token(authorization: str | None = Header(default=None)) -> str:
    if authorization is None or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Authentication required")
    token = authorization.removeprefix("Bearer ").strip()
    if not token:
        raise HTTPException(status_code=401, detail="Authentication required")
    return token


def current_user(
    token: str = Depends(bearer_token),
    active_settings: Settings = Depends(get_settings),
) -> AuthenticatedUser:
    try:
        claims = verify_access_token(token, active_settings)
    except AuthError as exc:
        raise HTTPException(status_code=401, detail="Authentication required") from exc

    user_id = str(claims["sub"])
    email = claims.get("email")
    profiles = rest_get(
        f"profiles?id=eq.{user_id}&select=id,display_name",
        token,
        active_settings,
    )
    if not profiles:
        raise HTTPException(status_code=403, detail="This account has no profile")

    role_rows = rest_get(
        f"user_roles?user_id=eq.{user_id}&select=roles(name)",
        token,
        active_settings,
    )
    roles = [name for row in role_rows for name in names_from(row.get("roles"))]
    if not roles:
        raise HTTPException(status_code=403, detail="This account has no role")

    assignments = rest_get(
        f"user_ward_assignments?user_id=eq.{user_id}&select=ward_id",
        token,
        active_settings,
    )
    ward_ids = [str(row["ward_id"]) for row in assignments if row.get("ward_id")]
    return AuthenticatedUser(
        id=user_id,
        email=email if isinstance(email, str) else "",
        display_name=str(profiles[0].get("display_name") or ""),
        roles=roles,
        ward_ids=ward_ids,
        token=token,
    )


def require_supervisor(user: AuthenticatedUser = Depends(current_user)) -> AuthenticatedUser:
    if "supervisor" not in user.roles and "administrator" not in user.roles:
        raise HTTPException(status_code=403, detail="This role cannot use that action")
    return user


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "swachhasetu-api"}


@app.get("/me", response_model=CurrentUser)
def me(user: AuthenticatedUser = Depends(current_user)) -> CurrentUser:
    return user


@app.get("/authorization/supervisor-probe")
def supervisor_probe(_: AuthenticatedUser = Depends(require_supervisor)) -> dict[str, str]:
    return {"status": "allowed"}


@app.get("/wards/{ward_id}", response_model=WardView)
def read_ward(
    ward_id: UUID,
    user: AuthenticatedUser = Depends(current_user),
    active_settings: Settings = Depends(get_settings),
) -> WardView:
    rows = rest_get(
        f"wards?id=eq.{ward_id}&select=id,name,geometry_type,provenance",
        user.token,
        active_settings,
    )
    if not rows:
        raise HTTPException(status_code=403, detail="This ward is outside your assignment")
    row = rows[0]
    return WardView(
        id=str(row["id"]),
        name=str(row["name"]),
        geometry_type=str(row["geometry_type"]),
        provenance=str(row["provenance"]),
    )


register_stage2(current_user)
app.include_router(stage2_router)
register_stage3(current_user)
app.include_router(stage3_router)
register_stage4(current_user)
app.include_router(stage4_router)
