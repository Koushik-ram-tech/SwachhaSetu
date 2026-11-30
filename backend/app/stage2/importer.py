from __future__ import annotations

import json
import uuid
from typing import Any

import psycopg

from app.stage2.extract import (
    BLOCKED_RUN_ID,
    DISCREPANCIES,
    SUMMARY,
    VERSION,
    VERSION_ID,
    WARD_ID,
    SOURCE,
    block_rows,
    validate_block,
)

QUALITY = "text_extract_unreconciled. Column alignment in the ward summary is imperfect. These figures are not a live roster."


class ImportRejected(Exception):
    def __init__(self, errors: list[str]) -> None:
        self.errors = errors
        super().__init__("; ".join(errors))


def import_extract(
    connection: psycopg.Connection,
    rows: list[dict[str, Any]] | None = None,
    *,
    record_blocked_binary: bool = True,
) -> dict[str, Any]:
    payload = block_rows() if rows is None else rows
    errors: list[str] = []
    seen: set[str] = set()
    for row in payload:
        row_errors = validate_block(row)
        code = str(row.get("block_code", ""))
        if code in seen:
            row_errors.append(f"duplicate block {code}")
        if code:
            seen.add(code)
        errors.extend(f"{code or 'row'}: {item}" for item in row_errors)
    if errors:
        _record_run(connection, "rejected", 0, len(errors), {"errors": errors})
        return {
            "status": "rejected",
            "accepted_count": 0,
            "rejected_count": len(errors),
            "errors": errors,
        }

    _upsert_source(connection)
    accepted = _upsert_blocks(connection, payload)
    _upsert_statistics(connection)
    _upsert_discrepancies(connection)
    _upsert_vehicle_references(connection, payload)
    _record_run(
        connection,
        "imported_with_unresolved_discrepancies",
        accepted,
        0,
        {"discrepancy_count": len(DISCREPANCIES), "missing_blocks": ["21", "22"]},
    )
    if record_blocked_binary:
        connection.execute(
            """
            insert into public.import_runs (
              id, dataset_version_id, status, accepted_count, rejected_count, detail
            ) values (%s, %s, 'blocked', 0, 0, %s::jsonb)
            on conflict (id) do nothing
            """,
            (
                BLOCKED_RUN_ID,
                VERSION_ID,
                '{"http_status":403,"resource":"binary pdf","retried":false}',
            ),
        )
    return {
        "status": "imported_with_unresolved_discrepancies",
        "accepted_count": accepted,
        "rejected_count": 0,
        "block_count": accepted,
        "discrepancy_count": len(DISCREPANCIES),
    }


def main() -> None:
    from app.stage2.db import connection_as

    with connection_as("55555555-5555-4555-8555-555555555555") as connection:
        result = import_extract(connection)
    print(result["status"], result.get("accepted_count", 0))


if __name__ == "__main__":
    main()


def _record_run(connection: psycopg.Connection, status: str, accepted: int, rejected: int, detail: dict) -> None:
    _upsert_source(connection)
    connection.execute(
        """
        insert into public.import_runs (
          id, dataset_version_id, status, accepted_count, rejected_count, detail
        ) values (%s, %s, %s, %s, %s, %s::jsonb)
        """,
        (str(uuid.uuid4()), VERSION_ID, status, accepted, rejected, json.dumps(detail)),
    )


def _upsert_source(connection: psycopg.Connection) -> None:
    connection.execute(
        """
        insert into public.data_sources (id, title, url, publisher, license_status, source_type)
        values (%(id)s, %(title)s, %(url)s, %(publisher)s, %(license_status)s, %(source_type)s)
        on conflict (id) do update set
          title = excluded.title,
          license_status = excluded.license_status
        """,
        SOURCE,
    )
    connection.execute(
        """
        insert into public.dataset_versions (
          id, source_id, ward_id, reference_period, boundary_version, retrieval_on,
          retrieval_method, retrieval_result, verification_status, checksum, byte_size, license_status
        ) values (
          %(id)s, %(source_id)s, %(ward_id)s, %(reference_period)s, %(boundary_version)s,
          %(retrieval_on)s, %(retrieval_method)s, %(retrieval_result)s, %(verification_status)s,
          %(checksum)s, %(byte_size)s, %(license_status)s
        )
        on conflict (id) do update set retrieval_result = excluded.retrieval_result
        """,
        VERSION,
    )


def _upsert_blocks(connection: psycopg.Connection, rows: list[dict[str, Any]]) -> int:
    for row in rows:
        connection.execute(
            """
            insert into public.collection_blocks (
              id, dataset_version_id, ward_id, block_code, household_count,
              regular_households, small_apartment_households, verification_status,
              geometry_type, geom, quality_note, provenance
            ) values (%s, %s, %s, %s, %s, %s, %s, 'text_extract_unreconciled', 'none', null, %s, 'official_historical')
            on conflict (dataset_version_id, block_code) do update set
              household_count = excluded.household_count,
              regular_households = excluded.regular_households,
              small_apartment_households = excluded.small_apartment_households
            """,
            (
                row["id"],
                VERSION_ID,
                WARD_ID,
                row["block_code"],
                row["household_count"],
                row.get("regular_households"),
                row.get("small_apartment_households"),
                "Household total from the text extract. No official polygon. Not a live count.",
            ),
        )
    return len(rows)


def _upsert_statistics(connection: psycopg.Connection) -> None:
    for group, name, value, unit in SUMMARY:
        connection.execute(
            """
            insert into public.historical_statistics (
              id, dataset_version_id, ward_id, statistic_group, name, numeric_value, unit,
              verification_status, quality_status, reconciliation_note, provenance
            ) values (%s, %s, %s, %s, %s, %s, %s, 'text_extract_unreconciled', 'unreconciled', %s, 'official_historical')
            on conflict (dataset_version_id, statistic_group, name) do update set
              numeric_value = excluded.numeric_value
            """,
            (
                str(uuid.uuid5(uuid.UUID(WARD_ID), f"stat-{group}-{name}")),
                VERSION_ID,
                WARD_ID,
                group,
                name,
                value,
                unit,
                QUALITY,
            ),
        )


def _upsert_discrepancies(connection: psycopg.Connection) -> None:
    for item in DISCREPANCIES:
        connection.execute(
            """
            insert into public.data_discrepancies (
              id, dataset_version_id, code, left_label, left_value, right_label, right_value, note, status
            ) values (%s, %s, %s, %s, %s, %s, %s, %s, 'unresolved')
            on conflict (dataset_version_id, code) do update set note = excluded.note
            """,
            (
                str(uuid.uuid5(uuid.UUID(WARD_ID), f"gap-{item['code']}")),
                VERSION_ID,
                item["code"],
                item["left_label"],
                item["left_value"],
                item["right_label"],
                item["right_value"],
                item["note"],
            ),
        )


def _upsert_vehicle_references(connection: psycopg.Connection, rows: list[dict[str, Any]]) -> None:
    for row in rows:
        registration = row.get("auto_tipper")
        if not isinstance(registration, str):
            continue
        connection.execute(
            """
            insert into public.historical_vehicle_references (
              id, dataset_version_id, block_code, registration_text, vehicle_kind, sheet_label, note, provenance
            ) values (%s, %s, %s, %s, 'auto_tipper', 'mix waste', %s, 'official_historical')
            on conflict (id) do nothing
            """,
            (
                str(uuid.uuid5(uuid.UUID(WARD_ID), f"tipper-{row['block_code']}")),
                VERSION_ID,
                row["block_code"],
                registration,
                "Historical registration retained from this block sheet. Not a simulated vehicle id.",
            ),
        )
    for registration in ("KA-01-AC-5771", "KA-01-AC-5753", "KA-01-AE-9175"):
        connection.execute(
            """
            insert into public.historical_vehicle_references (
              id, dataset_version_id, block_code, registration_text, vehicle_kind, sheet_label, note, provenance
            ) values (%s, %s, null, %s, 'compactor', 'mix waste', %s, 'official_historical')
            on conflict (id) do nothing
            """,
            (
                str(uuid.uuid5(uuid.UUID(WARD_ID), f"compactor-{registration}")),
                VERSION_ID,
                registration,
                "Named on the extracted sheets. The summary instead says two 10-tonne compactors.",
            ),
        )
