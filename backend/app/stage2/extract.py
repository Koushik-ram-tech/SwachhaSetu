"""Audited Ejipura January 2017 text extract.

Only values written in docs/DATASET_AUDIT.md are included. Blocks 21 and 22 are
not invented. Registration numbers that were not retained are not reconstructed.
"""

from __future__ import annotations

import uuid

WARD_ID = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa1"
SOURCE_ID = str(uuid.uuid5(uuid.UUID(WARD_ID), "opencity-ejipura-microplan"))
VERSION_ID = str(uuid.uuid5(uuid.UUID(WARD_ID), "ejipura-2017-text-extract"))
BLOCKED_RUN_ID = str(uuid.uuid5(uuid.UUID(WARD_ID), "ejipura-2017-binary-blocked"))

SOURCE = {
    "id": SOURCE_ID,
    "title": "BBMP ward microplan, Ejipura Ward 148, January 2017",
    "url": "https://data.opencity.in/dataset/c7cbb05f-e919-4547-b4b9-3f4f36d6cf3e/resource/5170c9f0-16b6-4f3b-8343-9f51dc6ab603/download/18bbe8fd-e227-4dd1-bac9-605d4c77303f.pdf",
    "publisher": "Bruhat Bengaluru Mahanagara Palike, via OpenCity",
    "license_status": "unresolved_no_license_provided",
    "source_type": "municipal_microplan_text_extract",
}

VERSION = {
    "id": VERSION_ID,
    "source_id": SOURCE_ID,
    "ward_id": WARD_ID,
    "reference_period": "2017-01",
    "boundary_version": "bbmp-198-2017",
    "retrieval_on": "2026-12-01",
    "retrieval_method": "document_text_extract",
    "retrieval_result": "text_returned_binary_http_403",
    "verification_status": "text_extract_unreconciled",
    "checksum": None,
    "byte_size": None,
    "license_status": "unresolved_no_license_provided",
}

HOUSEHOLDS = [
    680, 621, 650, 610, 620, 650, 620, 620, 600, 600,
    620, 640, 590, 690, 670, 620, 680, 650, 680, 690,
]

BLOCK_DETAILS = {
    "01": {
        "regular_households": 677,
        "small_apartment_households": 3,
        "auto_tipper": "KA 02 C 8436",
    },
    "02": {
        "regular_households": 612,
        "small_apartment_households": 9,
        "auto_tipper": "KA-01-AC-0272",
    },
}

COMPACTORS = ("KA-01-AC-5771", "KA-01-AC-5753", "KA-01-AE-9175")

SUMMARY = [
    ("households", "total_households", 14151, "households"),
    ("households", "slum_households", 439, "households"),
    ("households", "large_apartment_households", 2362, "households"),
    ("households", "regular_households", 11332, "households"),
    ("households", "high_income_households", 2024, "households"),
    ("households", "mixed_type_households", 5016, "households"),
    ("households", "low_income_households", 4156, "households"),
    ("households", "commercial_establishments", 164, "establishments"),
    ("households", "printed_block_count", 22, "blocks"),
    ("fleet", "auto_tippers", 22, "vehicles"),
    ("fleet", "luggage_autos", 0, "vehicles"),
    ("fleet", "pushcarts", 0, "vehicles"),
    ("workforce", "auto_tipper_drivers", 22, "people"),
    ("workforce", "auto_tipper_helpers", 22, "people"),
    ("workforce", "sweepers", 165, "people"),
    ("workforce", "pushcart_handlers", 0, "people"),
    ("workforce", "supervisors", 3, "people"),
    ("fleet", "compactors_10t", 2, "vehicles"),
    ("fleet", "compactors_5t", 0, "vehicles"),
    ("workforce", "secondary_drivers", 2, "people"),
    ("workforce", "secondary_helpers", 2, "people"),
    ("fleet", "bbmp_owned_pushcarts", 0, "vehicles"),
    ("fleet", "bbmp_owned_auto_tippers", 0, "vehicles"),
    ("fleet", "bbmp_owned_compactors", 0, "vehicles"),
    ("workforce", "bbmp_owned_pourakarmikas", 0, "people"),
]

DISCREPANCIES = [
    {
        "code": "blocks_summary_versus_extracted_sheets",
        "left_label": "Ward summary printed block count",
        "left_value": 22,
        "right_label": "Extracted block sheets",
        "right_value": 20,
        "note": "Sheets 21 and 22 were not in the extract and are not invented.",
    },
    {
        "code": "households_summary_versus_block_sum",
        "left_label": "Ward summary households",
        "left_value": 14151,
        "right_label": "Sum of 20 extracted block sheets",
        "right_value": 12801,
        "note": "Difference 1350. The sheets are not repaired by adding the large-apartment figure.",
    },
    {
        "code": "household_category_sum_versus_total",
        "left_label": "Regular plus slum plus large apartments",
        "left_value": 14133,
        "right_label": "Printed household total",
        "right_value": 14151,
        "note": "11332 + 439 + 2362 = 14133, which is 18 below 14151.",
    },
    {
        "code": "compactors_summary_versus_identifiers",
        "left_label": "Summary 10-tonne compactors",
        "left_value": 2,
        "right_label": "Compactor registration numbers named on extracted sheets",
        "right_value": 3,
        "note": "The same three numbers are described on every extracted block. They are historical references, not simulated vehicle ids.",
    },
    {
        "code": "auto_tippers_summary_versus_sheet_identifiers",
        "left_label": "Summary auto-tippers",
        "left_value": 22,
        "right_label": "Auto-tipper identifiers reported on extracted sheets",
        "right_value": 20,
        "note": "Only two registration strings, for blocks 01 and 02, were retained. The other identifiers were not reconstructed.",
    },
]


def block_rows() -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    for index, households in enumerate(HOUSEHOLDS, start=1):
        code = f"{index:02d}"
        detail = BLOCK_DETAILS.get(code, {})
        rows.append(
            {
                "id": str(uuid.uuid5(uuid.UUID(WARD_ID), f"block-{code}")),
                "block_code": code,
                "household_count": households,
                "regular_households": detail.get("regular_households"),
                "small_apartment_households": detail.get("small_apartment_households"),
                "auto_tipper": detail.get("auto_tipper"),
            }
        )
    return rows


def validate_block(row: dict[str, object]) -> list[str]:
    errors: list[str] = []
    code = row.get("block_code")
    if not isinstance(code, str) or not code.strip():
        errors.append("block_code is required")
    count = row.get("household_count")
    if not isinstance(count, int) or isinstance(count, bool):
        errors.append("household_count must be an integer")
    elif count < 0:
        errors.append("household_count cannot be negative")
    for field in ("regular_households", "small_apartment_households"):
        value = row.get(field)
        if value is None:
            continue
        if not isinstance(value, int) or isinstance(value, bool) or value < 0:
            errors.append(f"{field} must be a non-negative integer")
    return errors
