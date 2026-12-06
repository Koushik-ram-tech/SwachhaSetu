import json
from collections.abc import Iterator
from contextlib import contextmanager

import psycopg
from psycopg.rows import dict_row

from app.settings import get_settings


class DatabaseUnavailable(RuntimeError):
    pass


@contextmanager
def connection_privileged() -> Iterator[psycopg.Connection]:
    """Server-side connection for detection jobs. Does not impersonate a citizen."""
    settings = get_settings()
    if not settings.database_url:
        raise DatabaseUnavailable("DATABASE_URL is not configured")
    connection = psycopg.connect(settings.database_url, row_factory=dict_row)
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


@contextmanager
def connection_as(user_id: str) -> Iterator[psycopg.Connection]:
    settings = get_settings()
    if not settings.database_url:
        raise DatabaseUnavailable("DATABASE_URL is not configured")
    connection = psycopg.connect(settings.database_url, row_factory=dict_row)
    try:
        connection.execute("set role authenticated")
        connection.execute("select set_config('request.jwt.claim.sub', %s, false)", (user_id,))
        connection.execute("select set_config('request.jwt.claim.role', 'authenticated', false)")
        connection.execute(
            "select set_config('request.jwt.claims', %s, false)",
            (json.dumps({"sub": user_id, "role": "authenticated"}),),
        )
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()
