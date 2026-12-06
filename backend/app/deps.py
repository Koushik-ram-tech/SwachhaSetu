"""Request authentication shared by every router."""

from __future__ import annotations

from fastapi import Depends, Header, HTTPException
from pydantic import BaseModel

from app.auth import AuthError, verify_access_token
from app.db import DatabaseUnavailable, connection_privileged
from app.settings import Settings, get_settings


class CurrentUser(BaseModel):
    id: str
    email: str
    display_name: str
    roles: list[str]
    ward_ids: list[str]
    phone: str | None = None
    on_duty: bool = True


class AuthenticatedUser(CurrentUser):
    token: str

    def has(self, *names: str) -> bool:
        return any(name in self.roles for name in names)

    @property
    def is_manager(self) -> bool:
        return self.has("supervisor", "administrator")


def bearer_token(authorization: str | None = Header(default=None)) -> str:
    if authorization is None or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Please sign in again.")
    token = authorization.removeprefix("Bearer ").strip()
    if not token:
        raise HTTPException(status_code=401, detail="Please sign in again.")
    return token


def load_account(user_id: str) -> dict | None:
    with connection_privileged() as connection:
        return connection.execute(
            """
            select
              profile.display_name,
              profile.phone,
              profile.active,
              profile.on_duty,
              users.email,
              coalesce(
                array(
                  select role.name from public.user_roles as link
                  join public.roles as role on role.id = link.role_id
                  where link.user_id = profile.id
                ),
                '{}'
              ) as roles,
              coalesce(
                array(
                  select assignment.ward_id::text from public.user_ward_assignments as assignment
                  where assignment.user_id = profile.id
                ),
                '{}'
              ) as ward_ids
            from public.profiles as profile
            left join auth.users as users on users.id = profile.id
            where profile.id = %s
            """,
            (user_id,),
        ).fetchone()


def current_user(
    token: str = Depends(bearer_token),
    active_settings: Settings = Depends(get_settings),
) -> AuthenticatedUser:
    try:
        claims = verify_access_token(token, active_settings)
    except AuthError as exc:
        raise HTTPException(status_code=401, detail="Please sign in again.") from exc
    user_id = str(claims["sub"])
    try:
        row = load_account(user_id)
    except DatabaseUnavailable as exc:
        raise HTTPException(status_code=503, detail="The service is unavailable. Try again shortly.") from exc
    if not row:
        raise HTTPException(status_code=403, detail="This account is not set up.")
    if not row["active"]:
        raise HTTPException(status_code=403, detail="This account has been deactivated.")
    roles = list(row["roles"] or [])
    if not roles:
        raise HTTPException(status_code=403, detail="This account has no role.")
    email = claims.get("email") if isinstance(claims.get("email"), str) else None
    return AuthenticatedUser(
        id=user_id,
        email=email or row["email"] or "",
        display_name=str(row["display_name"] or ""),
        roles=roles,
        ward_ids=list(row["ward_ids"] or []),
        phone=row["phone"],
        on_duty=bool(row["on_duty"]),
        token=token,
    )


def require_manager(user: AuthenticatedUser = Depends(current_user)) -> AuthenticatedUser:
    if not user.is_manager:
        raise HTTPException(status_code=403, detail="Only a supervisor can do that.")
    return user


def require_admin(user: AuthenticatedUser = Depends(current_user)) -> AuthenticatedUser:
    if "administrator" not in user.roles:
        raise HTTPException(status_code=403, detail="Only an administrator can do that.")
    return user
