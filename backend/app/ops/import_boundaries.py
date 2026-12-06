"""Load the local OpenStreetMap snapshot of the five corporations and 369 wards (D44).

Run from backend/:  .venv/bin/python -m app.ops.import_boundaries

The JSON stays in data/raw (gitignored). Each OSM relation is a set of open boundary
ways, so the polygon is built in PostGIS with ST_BuildArea over the noded ways. Nothing
is invented: a relation that does not close into an area is skipped and reported.
Relation 10475787 (Gattahalli, an untagged stale ward) is excluded.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from app.db import connection_privileged

ROOT = Path(__file__).resolve().parents[3]
BOUNDARIES = ROOT / "data/raw/bengaluru_ops/datasets/osm_gba_corporations_wards/osm_gba_admin_boundaries_overpass.json"
FACILITIES = ROOT / "data/raw/bengaluru_ops/datasets/osm_bengaluru_waste_facilities/osm_waste_facilities_overpass.json"
EXCLUDE = {10475787}
CORP_CODE = {19369533: "east", 19369534: "south", 19369535: "north", 19369536: "west", 19369537: "central"}
EXPECTED = {"west": 112, "north": 72, "south": 72, "central": 63, "east": 50}
DEMO_SUPERVISOR = "supervisor@swachhasetu.local"

AREA_SQL = """
ST_Multi(ST_CollectionExtract(ST_MakeValid(ST_BuildArea(ST_Node(ST_Collect(
  array(select ST_GeomFromText(line, 4326) from unnest(%s::text[]) as line)
)))), 3))
"""


def _lines(relation: dict) -> list[str]:
    lines = []
    for member in relation.get("members") or []:
        points = member.get("geometry") or []
        if member.get("type") == "way" and len(points) >= 2:
            lines.append("LINESTRING (" + ", ".join(f"{p['lon']} {p['lat']}" for p in points) + ")")
    return lines


def _load(path: Path) -> tuple[dict, str]:
    raw = path.read_bytes()
    return json.loads(raw), hashlib.sha256(raw).hexdigest()


def import_boundaries() -> dict:
    if not BOUNDARIES.exists():
        raise SystemExit(f"Missing {BOUNDARIES}. Download it as described in docs/BENGALURU_REAL_OPERATIONAL_MODEL.md.")
    data, checksum = _load(BOUNDARIES)
    skipped: list[int] = []
    with connection_privileged() as connection:
        connection.execute("update public.reference_sources set checksum = %s where code = 'D1'", (checksum,))
        for element in data["elements"]:
            tags = element.get("tags") or {}
            osm_id = element.get("id")
            if element.get("type") != "relation" or osm_id in EXCLUDE or tags.get("boundary") != "administrative":
                continue
            level = tags.get("admin_level")
            if level == "8" and osm_id in CORP_CODE:
                table_sql = f"""
                    insert into public.corporations (code, name, name_kn, osm_id, geom)
                    values (%s, %s, %s, %s, {AREA_SQL})
                    on conflict (osm_id) do update
                      set code = excluded.code, name = excluded.name, name_kn = excluded.name_kn, geom = excluded.geom
                    returning ST_IsEmpty(geom) as empty
                """
                params = (CORP_CODE[osm_id], tags.get("name") or "", tags.get("name:kn"), osm_id, _lines(element))
            elif level == "10" and tags.get("ward") and tags.get("local_authority:IN") == "ward":
                table_sql = f"""
                    insert into public.gba_wards (ward_no, name, name_kn, osm_id, geom)
                    values (%s, %s, %s, %s, {AREA_SQL})
                    on conflict (osm_id) do update
                      set ward_no = excluded.ward_no, name = excluded.name, name_kn = excluded.name_kn, geom = excluded.geom
                    returning ST_IsEmpty(geom) as empty
                """
                params = (tags.get("ward"), tags.get("name") or "", tags.get("name:kn"), osm_id, _lines(element))
            else:
                continue
            row = connection.execute(table_sql, params).fetchone()
            if row["empty"]:
                skipped.append(osm_id)
        connection.execute("delete from public.gba_wards where geom is null or ST_IsEmpty(geom)")
        connection.execute("delete from public.corporations where geom is null or ST_IsEmpty(geom)")
        # A ward belongs to the one corporation that contains a point inside it.
        connection.execute(
            """
            update public.gba_wards as ward
            set corporation_id = (
              select corp.id from public.corporations as corp
              where ST_Covers(corp.geom, ST_PointOnSurface(ward.geom))
            )
            where (
              select count(*) from public.corporations as corp
              where ST_Covers(corp.geom, ST_PointOnSurface(ward.geom))
            ) = 1
            """
        )
        counts = {
            row["code"]: int(row["n"])
            for row in connection.execute(
                """
                select corp.code, count(ward.id) as n
                from public.corporations as corp
                left join public.gba_wards as ward on ward.corporation_id = corp.id
                group by corp.code
                """
            ).fetchall()
        }
        # Local demo only: the seed supervisor covers every ward so the demo works anywhere.
        # Real supervisors are given their wards by the administrator.
        connection.execute(
            """
            insert into public.supervisor_wards (user_id, ward_id)
            select users.id, ward.id from auth.users as users cross join public.gba_wards as ward
            where users.email = %s
            on conflict do nothing
            """,
            (DEMO_SUPERVISOR,),
        )
        # Place reports that were made before the import. The trigger only re-reads coordinates.
        placed = connection.execute("update public.complaints set latitude = latitude where geom is not null").rowcount
        facilities = _import_named_centres(connection)
    return {
        "corporations": len(counts),
        "wards": sum(counts.values()),
        "wards_by_corporation": counts,
        "matches_reported_split": counts == EXPECTED,
        "skipped_relations": skipped,
        "reports_placed": placed,
        "dry_waste_centres": facilities,
        "checksum": checksum,
    }


def _import_named_centres(connection) -> int:
    """Only OSM features named as dry waste centres. Private scrap dealers are left out."""
    if not FACILITIES.exists():
        return 0
    data, checksum = _load(FACILITIES)
    connection.execute("update public.reference_sources set checksum = %s where code = 'D10'", (checksum,))
    written = 0
    for element in data.get("elements") or []:
        tags = element.get("tags") or {}
        name = (tags.get("name") or "").strip()
        lat = element.get("lat") or (element.get("center") or {}).get("lat")
        lon = element.get("lon") or (element.get("center") or {}).get("lon")
        if "dry waste" not in name.lower() or lat is None or lon is None:
            continue
        if connection.execute("select 1 from public.facilities_ops where osm_id = %s", (element["id"],)).fetchone():
            continue
        taken = connection.execute("select 1 from public.facilities_ops where name = %s", (name,)).fetchone()
        connection.execute(
            """
            insert into public.facilities_ops
              (name, facility_type, streams, latitude, longitude, source_code, verification, record_class, osm_id)
            values (%s, 'dwcc', '{dry}', %s, %s, 'D10', 'community_mapped', 'community_reference', %s)
            """,
            (f"{name} (OSM {element['id']})" if taken else name, lat, lon, element["id"]),
        )
        written += 1
    return written


if __name__ == "__main__":
    print(json.dumps(import_boundaries(), indent=2))
