import jwt
from jwt import PyJWKClient
from jwt.exceptions import PyJWTError

from app.settings import Settings


class AuthError(Exception):
    """The bearer token is missing, malformed, or not issued for this API."""


def verify_access_token(token: str, settings: Settings) -> dict[str, object]:
    try:
        header = jwt.get_unverified_header(token)
    except PyJWTError as exc:
        raise AuthError("invalid token") from exc

    algorithm = header.get("alg")
    if algorithm == "HS256":
        if not settings.supabase_jwt_secret:
            raise AuthError("invalid token")
        key: object = settings.supabase_jwt_secret
        algorithms = ["HS256"]
    elif algorithm in {"ES256", "RS256"}:
        try:
            jwks = PyJWKClient(f"{settings.issuer}/.well-known/jwks.json")
            key = jwks.get_signing_key_from_jwt(token).key
        except Exception as exc:
            raise AuthError("invalid token") from exc
        algorithms = [str(algorithm)]
    else:
        raise AuthError("invalid token")

    try:
        claims = jwt.decode(
            token,
            key,
            algorithms=algorithms,
            audience=settings.jwt_audience,
            issuer=settings.issuer,
            options={"require": ["exp", "sub", "iss", "aud"]},
        )
    except PyJWTError as exc:
        raise AuthError("invalid token") from exc

    if not isinstance(claims, dict) or not claims.get("sub"):
        raise AuthError("invalid token")
    return claims
