"""Wards, routine duties, unloading, and live vehicle positions."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from app.deps import AuthenticatedUser, current_user, require_admin, require_manager
from app.ops import eligibility as elig
from app.workflow.routes import _as, _iso, _privileged, _today

router = APIRouter()

GUIDANCE = (
    "SwachhaSetu is an independent academic application, not an official municipal complaint system. "
    "For an official complaint call 1533 or use Sahaaya 2.0 (Namma Bengaluru)."
)
OSM_CREDIT = "Ward boundaries © OpenStreetMap contributors, ODbL. Community-mapped, not an official gazette."
LIVE_SECONDS = 45
STALE_SECONDS = 180
THROTTLE_SECONDS = 10


def _sees_complaint(connection, user: AuthenticatedUser, complaint_id: str) -> dict[str, Any]:
    row = connection.execute("select * from public.complaints where id = %s", (complaint_id,)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="That report is not available.")
    if "administrator" in user.roles:
        return row
    if "supervisor" not in user.roles:
        raise HTTPException(status_code=403, detail="Only a supervisor can do that.")
    if row["gba_ward_id"]:
        allowed = connection.execute(
            "select 1 from public.supervisor_wards where user_id = %s and ward_id = %s",
            (user.id, str(row["gba_ward_id"])),
        ).fetchone()
        if not allowed:
            raise HTTPException(status_code=404, detail="That report is not available.")
        return row
    if row["location_match"] in ("unmatched", "ambiguous"):
        flag = connection.execute(
            "select reviews_unassigned from public.profiles where id = %s", (user.id,)
        ).fetchone()
        if flag and flag["reviews_unassigned"]:
            return row
    raise HTTPException(status_code=404, detail="That report is not available.")


def _vehicle_for_driver(connection, user_id: str) -> dict[str, Any] | None:
    return connection.execute(
        """
        select * from public.fleet_vehicles
        where driver_id = %s and status <> 'retired'
        order by status = 'available' desc
        limit 1
        """,
        (user_id,),
    ).fetchone()


def _checked_in(connection, user_id: str) -> bool:
    return bool(connection.execute(
        "select 1 from public.musters where user_id = %s and service_date = %s and ended_at is null",
        (user_id, _today()),
    ).fetchone())


def ensure_runs(connection, day=None) -> None:
    """Create today's run for every active routine duty scheduled on this weekday.

    The default assignee is the duty's worker (sweeping) or driver (collection, transfer).
    Runs exist whether or not the person turns up, so an absence is visible to the supervisor.
    """
    day = day or _today()
    connection.execute(
        """
        insert into public.duty_runs (duty_id, service_date, assignee_id, original_assignee_id, vehicle_id, helper_id)
        select duty.id, %s,
          case when duty.kind = 'sweeping' then coalesce(duty.worker_id, duty.driver_id) else coalesce(duty.driver_id, duty.worker_id) end,
          case when duty.kind = 'sweeping' then coalesce(duty.worker_id, duty.driver_id) else coalesce(duty.driver_id, duty.worker_id) end,
          duty.vehicle_id,
          case when duty.kind = 'sweeping' then null
            else coalesce((select vehicle.helper_id from public.fleet_vehicles as vehicle where vehicle.id = duty.vehicle_id),
                          case when duty.driver_id is not null then duty.worker_id end) end
        from public.routine_duties as duty
        where duty.active and position(%s in duty.days) > 0
        on conflict (duty_id, service_date) do nothing
        """,
        (day, str(day.isoweekday())),
    )


def _supervises_ward(connection, user: AuthenticatedUser, ward_id: str | None) -> bool:
    if "administrator" in user.roles or ward_id is None:
        return True
    return bool(connection.execute(
        "select 1 from public.supervisor_wards where user_id = %s and ward_id = %s", (user.id, ward_id)
    ).fetchone())


def _location_state(row: dict[str, Any] | None) -> str:
    if row is None or not row["sharing"]:
        return "tracking_disabled"
    if row["latitude"] is None or row["recorded_at"] is None:
        return "waiting"
    age = (datetime.now(timezone.utc) - row["recorded_at"]).total_seconds()
    if age <= LIVE_SECONDS:
        return "live"
    if age <= STALE_SECONDS:
        return "stale"
    return "offline"


def _location_out(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "vehicle_id": str(row["vehicle_id"]),
        "registration": row.get("registration"),
        "driver_id": str(row["driver_id"]),
        "driver_name": row.get("driver_name"),
        "latitude": row["latitude"],
        "longitude": row["longitude"],
        "accuracy_m": row["accuracy_m"],
        "low_accuracy": bool(row["low_accuracy"]),
        "recorded_at": _iso(row["recorded_at"]),
        "sharing": bool(row["sharing"]),
        "state": _location_state(row),
    }


class TrackingBody(BaseModel):
    enabled: bool


class LocationBody(BaseModel):
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    accuracy_m: float = Field(ge=0, le=5000)


class MusterIn(BaseModel):
    ppe_confirmed: bool
    helper_present: bool | None = None
    vehicle_ready: bool | None = None
    latitude: float | None = None
    longitude: float | None = None


class SafetyBody(BaseModel):
    ppe_confirmed: bool | None = None
    helper_present: bool | None = None
    vehicle_ready: bool | None = None


class UnloadBody(BaseModel):
    facility_id: UUID | None = None
    stream: Literal["wet", "dry", "sanitary", "special_care", "construction_demolition", "mixed"] | None = None
    note: str | None = Field(default=None, max_length=300)
    weight_kg: float | None = Field(default=None, ge=0, le=100000)


class ProviderBody(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    kind: Literal["contractor", "operator", "government"] = "contractor"
    notes: str | None = Field(default=None, max_length=300)


class PointBody(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    ward_id: UUID | None = None
    latitude: float | None = None
    longitude: float | None = None
    notes: str | None = Field(default=None, max_length=300)


class AreaBody(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    ward_id: UUID | None = None
    notes: str | None = Field(default=None, max_length=500)


class FacilityBody(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    facility_type: Literal["plant", "dwcc", "landfill", "transfer", "cd_plant", "other"] = "transfer"
    streams: list[str] = Field(default_factory=list)
    latitude: float | None = None
    longitude: float | None = None


class DutyBody(BaseModel):
    ward_id: UUID | None = None
    kind: Literal["sweeping", "collection", "transfer"]
    title: str = Field(min_length=2, max_length=160)
    street_notes: str | None = Field(default=None, max_length=500)
    days: str = Field(default="1234567", pattern=r"^[1-7]{1,7}$")
    worker_id: UUID | None = None
    driver_id: UUID | None = None
    vehicle_id: UUID | None = None
    citizen_note: str | None = Field(default=None, max_length=300)
    start_time: str | None = Field(default=None, pattern=r"^([01][0-9]|2[0-3]):[0-5][0-9]$")
    end_time: str | None = Field(default=None, pattern=r"^([01][0-9]|2[0-3]):[0-5][0-9]$")
    mustering_point_id: UUID | None = None


class StaffBody(BaseModel):
    designation: str | None = None
    employment_type: Literal["permanent", "direct_payment", "contract"] | None = None
    service_provider_id: UUID | None = None
    home_ward_id: UUID | None = None
    ward_ids: list[UUID] | None = None
    reviews_unassigned: bool | None = None


class NoteBody(BaseModel):
    note: str = Field(min_length=3, max_length=500)


class ReassignBody(BaseModel):
    assignee_id: UUID
    helper_id: UUID | None = None


class VerifyBody(BaseModel):
    accept: bool
    note: str | None = Field(default=None, max_length=300)


METRIC_LABELS = {
    "pourakarmikas": "Pourakarmikas working",
    "pourakarmika_supervisors": "Pourakarmika supervisors",
    "junior_health_inspectors": "Junior health / sanitary inspectors",
    "assistant_executive_engineers_sanitation": "Assistant executive engineers (sanitation)",
    "auto_tipper_drivers": "Auto-tipper drivers",
    "auto_tipper_helpers": "Auto-tipper helpers",
    "transport_drivers": "Compactor (transport) drivers",
    "transport_helpers": "Compactor (transport) helpers",
    "compactors_listed": "Compactors listed",
    "crewed_transport_vehicles": "Transport vehicles with a crew",
    "waste_tonnes_per_day": "Waste generated",
    "dry_waste_centres": "Dry waste collection centres",
}
UNIT_LABELS = {"people": "people", "posts": "posts", "vehicles": "vehicles", "tonnes_per_day": "tonnes a day", "facilities": "centres"}
SCOPE_LABELS = {"city": "Whole city", "north": "North corporation", "south": "South corporation", "east": "East corporation", "west": "West corporation", "central": "Central corporation"}


# --------------------------------------------------------------------------- place and reference


@router.get("/geo/place")
def place(lat: float = Query(ge=-90, le=90), lng: float = Query(ge=-180, le=180), user: AuthenticatedUser = Depends(current_user)) -> dict[str, Any]:
    with _privileged() as connection:
        point = (lng, lat)
        count = connection.execute(
            """
            select count(*) as n from public.gba_wards as ward
            where ST_Covers(ward.geom, ST_SetSRID(ST_MakePoint(%s, %s), 4326))
            """,
            point,
        ).fetchone()["n"]
        row = {"location_match": "unmatched", "ward_label": None, "corporation_label": None, "gba_ward_id": None}
        if count == 1:
            hit = connection.execute(
                """
                select ward.id::text as gba_ward_id,
                  case when ward.ward_no is null then ward.name else 'Ward ' || ward.ward_no || ' · ' || ward.name end as ward_label,
                  corp.name as corporation_label
                from public.gba_wards as ward
                left join public.corporations as corp on corp.id = ward.corporation_id
                where ST_Covers(ward.geom, ST_SetSRID(ST_MakePoint(%s, %s), 4326))
                """,
                point,
            ).fetchone()
            row = {"location_match": "matched", **hit}
        elif count > 1:
            row = {"location_match": "ambiguous", "ward_label": None, "corporation_label": None, "gba_ward_id": None}
        notes: list[str] = []
        centres: list[dict[str, Any]] = []
        if row["gba_ward_id"]:
            duties = connection.execute(
                """
                select citizen_note from public.routine_duties
                where ward_id = %s and active and citizen_note is not null and citizen_note <> ''
                limit 3
                """,
                (row["gba_ward_id"],),
            ).fetchall()
            notes = [item["citizen_note"] for item in duties]
            centres = [
                {
                    "name": item["name"],
                    "latitude": item["latitude"],
                    "longitude": item["longitude"],
                    "label": "OpenStreetMap, community-mapped, may be out of date" if item["verification"] == "community_mapped" else "Entered in SwachhaSetu",
                }
                for item in connection.execute(
                    """
                    select name, latitude, longitude, verification
                    from public.facilities_ops
                    where latitude is not null and longitude is not null
                      and verification in ('community_mapped', 'administrator_entered')
                      and ST_DWithin(
                        ST_SetSRID(ST_MakePoint(longitude, latitude), 4326)::geography,
                        ST_SetSRID(ST_MakePoint(%s, %s), 4326)::geography,
                        2000
                      )
                    limit 5
                    """,
                    (lng, lat),
                ).fetchall()
            ]
    match = row["location_match"] if row else "unmatched"
    return {
        "location_match": match,
        "ward_label": row["ward_label"] if row else None,
        "corporation_label": row["corporation_label"] if row else None,
        "collection_notes": notes,
        "nearby_centres": centres,
        "guidance": GUIDANCE,
        "attribution": OSM_CREDIT,
        "official_channels": ["1533", "Sahaaya 2.0"],
    }


@router.get("/reference/figures")
def figures(user: AuthenticatedUser = Depends(current_user)) -> dict[str, Any]:
    with _privileged() as connection:
        rows = connection.execute(
            """
            select figure.metric, figure.scope, figure.value, figure.unit, figure.reference_date, figure.status_label,
              source.title, source.publisher, source.code, source.url, source.document_date
            from public.reference_figures as figure
            join public.reference_sources as source on source.code = figure.source_code
            order by figure.status_label, figure.metric, figure.scope
            """
        ).fetchall()
        zones = connection.execute(
            "select corporation_code, name, source_code, status_label from public.zones order by corporation_code, name"
        ).fetchall()
        sources = connection.execute(
            """
            select code, publisher, title, document_date, licence, status_label, note, url
            from public.reference_sources order by document_date desc nulls last, code
            """
        ).fetchall()
    return {
        "notice": "These are published reference figures. They are not today's attendance or fleet.",
        "figures": [
            {
                "metric": row["metric"],
                "label": METRIC_LABELS.get(row["metric"], row["metric"].replace("_", " ").capitalize()),
                "scope": row["scope"],
                "scope_label": SCOPE_LABELS.get(row["scope"], row["scope"]),
                "value": float(row["value"]),
                "unit": row["unit"],
                "unit_label": UNIT_LABELS.get(row["unit"], row["unit"]),
                "publisher": row["publisher"],
                "reference_date": row["reference_date"].isoformat() if row["reference_date"] else None,
                "status_label": row["status_label"],
                "source": row["code"],
                "title": row["title"],
                "url": row["url"],
                "document_date": row["document_date"].isoformat() if row["document_date"] else None,
            }
            for row in rows
        ],
        "zones": [dict(row) for row in zones],
        "sources": [
            {**row, "document_date": row["document_date"].isoformat() if row["document_date"] else None}
            for row in sources
        ],
    }


@router.get("/reference/coverage")
def coverage(user: AuthenticatedUser = Depends(require_admin)) -> dict[str, Any]:
    with _privileged() as connection:
        row = connection.execute(
            """
            select
              (select count(*) from public.corporations) as corporations,
              (select count(*) from public.gba_wards) as wards,
              (select count(*) from public.gba_wards where corporation_id is null) as wards_without_corporation,
              (select checksum from public.reference_sources where code = 'D1') as checksum
            """
        ).fetchone()
    return {**{key: (int(row[key]) if key != "checksum" else row[key]) for key in row}, "attribution": OSM_CREDIT}


@router.get("/wards")
def search_wards(
    q: str = "", corporation: UUID | None = None, user: AuthenticatedUser = Depends(require_manager)
) -> list[dict[str, Any]]:
    term = q.strip()
    with _privileged() as connection:
        rows = connection.execute(
            """
            select ward.id::text, ward.ward_no, ward.name, ward.name_kn, corp.name as corporation
            from public.gba_wards as ward
            left join public.corporations as corp on corp.id = ward.corporation_id
            where (%s = '' or ward.name ilike %s or ward.ward_no = %s or corp.name ilike %s)
              and (%s::uuid is null or ward.corporation_id = %s::uuid)
            order by corp.name nulls last, ward.ward_no nulls last, ward.name
            limit 40
            """,
            (term, f"%{term}%", term, f"%{term}%", corporation, corporation),
        ).fetchall()
    return rows


@router.get("/corporations")
def list_corporations(user: AuthenticatedUser = Depends(require_manager)) -> list[dict[str, Any]]:
    with _privileged() as connection:
        return connection.execute(
            """
            select corp.id::text, corp.name, (select count(*) from public.gba_wards where corporation_id = corp.id) as wards
            from public.corporations as corp order by corp.name
            """
        ).fetchall()


# --------------------------------------------------------------------------- administrator setup


@router.get("/service-providers")
def list_providers(user: AuthenticatedUser = Depends(require_manager)) -> list[dict[str, Any]]:
    with _privileged() as connection:
        rows = connection.execute(
            "select id::text, name, kind, notes, active, record_class from public.service_providers order by active desc, name"
        ).fetchall()
    return rows


@router.post("/service-providers", status_code=201)
def create_provider(body: ProviderBody, user: AuthenticatedUser = Depends(require_admin)) -> dict[str, Any]:
    with _privileged() as connection:
        row = connection.execute(
            """
            insert into public.service_providers (name, kind, notes) values (%s, %s, %s)
            returning id::text, name, kind, notes, active, record_class
            """,
            (body.name.strip(), body.kind, (body.notes or "").strip() or None),
        ).fetchone()
    return row


class ProviderUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=120)
    kind: Literal["contractor", "operator", "government"] | None = None
    notes: str | None = Field(default=None, max_length=300)
    active: bool | None = None


@router.patch("/service-providers/{provider_id}")
def update_provider(provider_id: UUID, body: ProviderUpdate, user: AuthenticatedUser = Depends(require_admin)) -> dict[str, Any]:
    return _patch_row("service_providers", provider_id, body.model_dump(exclude_unset=True), "That contractor was not found.")


REQUIRED_COLUMNS = {"name", "title", "kind", "facility_type", "days", "active", "streams"}


def _patch_row(table: str, row_id: UUID, values: dict[str, Any], missing: str) -> dict[str, Any]:
    """Update listed columns of one administrator-managed record. Column names come from Pydantic models only."""
    # Required columns cannot be cleared; optional ones (ward, vehicle, location, notes) can be set to null.
    values = {key: value for key, value in values.items() if value is not None or key not in REQUIRED_COLUMNS}
    if not values:
        raise HTTPException(status_code=422, detail="Nothing to change.")
    for key in ("name", "title", "notes", "street_notes", "citizen_note"):
        if isinstance(values.get(key), str):
            values[key] = values[key].strip() or None
    columns = ", ".join(f"{column} = %({column})s" for column in values)
    with _privileged() as connection:
        row = connection.execute(
            f"update public.{table} set {columns} where id = %(row_id)s returning id::text",
            {**{key: (str(value) if isinstance(value, UUID) else value) for key, value in values.items()}, "row_id": str(row_id)},
        ).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail=missing)
    return {"id": row["id"], **{key: (str(value) if isinstance(value, UUID) else value) for key, value in values.items()}}


@router.get("/mustering-points")
def list_points(user: AuthenticatedUser = Depends(require_manager)) -> list[dict[str, Any]]:
    with _privileged() as connection:
        return connection.execute(
            """
            select point.id::text, point.name, point.ward_id::text, ward.name as ward_name, ward.ward_no,
              corp.name as corporation, point.latitude, point.longitude, point.notes, point.active, point.record_class
            from public.mustering_points as point
            left join public.gba_wards as ward on ward.id = point.ward_id
            left join public.corporations as corp on corp.id = ward.corporation_id
            order by point.active desc, point.name
            """
        ).fetchall()


@router.post("/mustering-points", status_code=201)
def create_point(body: PointBody, user: AuthenticatedUser = Depends(require_admin)) -> dict[str, str]:
    if (body.latitude is None) != (body.longitude is None):
        raise HTTPException(status_code=422, detail="Enter both latitude and longitude, or neither.")
    with _privileged() as connection:
        row = connection.execute(
            """
            insert into public.mustering_points (name, ward_id, latitude, longitude, notes)
            values (%s, %s, %s, %s, %s) returning id::text
            """,
            (body.name.strip(), str(body.ward_id) if body.ward_id else None, body.latitude, body.longitude, body.notes),
        ).fetchone()
    return {"id": row["id"]}


class PointUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=120)
    ward_id: UUID | None = None
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    notes: str | None = Field(default=None, max_length=300)
    active: bool | None = None


@router.patch("/mustering-points/{point_id}")
def update_point(point_id: UUID, body: PointUpdate, user: AuthenticatedUser = Depends(require_admin)) -> dict[str, Any]:
    if (body.latitude is None) != (body.longitude is None):
        raise HTTPException(status_code=422, detail="Enter both latitude and longitude, or neither.")
    return _patch_row("mustering_points", point_id, body.model_dump(exclude_unset=True), "That mustering point was not found.")


@router.get("/collection-areas")
def list_areas(user: AuthenticatedUser = Depends(require_manager)) -> list[dict[str, Any]]:
    with _privileged() as connection:
        return connection.execute(
            """
            select area.id::text, area.name, area.notes, area.ward_id::text, ward.name as ward_name
            from public.collection_areas as area
            left join public.gba_wards as ward on ward.id = area.ward_id
            order by area.name
            """
        ).fetchall()


@router.post("/collection-areas", status_code=201)
def create_area(body: AreaBody, user: AuthenticatedUser = Depends(require_admin)) -> dict[str, str]:
    with _privileged() as connection:
        row = connection.execute(
            "insert into public.collection_areas (name, ward_id, notes) values (%s, %s, %s) returning id::text",
            (body.name.strip(), str(body.ward_id) if body.ward_id else None, body.notes),
        ).fetchone()
    return {"id": row["id"]}


@router.get("/facilities")
def list_facilities(user: AuthenticatedUser = Depends(current_user)) -> list[dict[str, Any]]:
    if not user.has("supervisor", "administrator", "driver", "worker"):
        raise HTTPException(status_code=403, detail="This account cannot list facilities.")
    with _privileged() as connection:
        rows = connection.execute(
            """
            select id::text, name, facility_type, streams, latitude, longitude, source_code, verification, record_class, active
            from public.facilities_ops order by active desc, record_class, name
            """
        ).fetchall()
    return [{**row, "streams": list(row["streams"] or [])} for row in rows]


@router.post("/facilities", status_code=201)
def create_facility(body: FacilityBody, user: AuthenticatedUser = Depends(require_admin)) -> dict[str, str]:
    if not set(body.streams) <= STREAM_VALUES:
        raise HTTPException(status_code=422, detail="Choose waste types from the list.")
    if (body.latitude is None) != (body.longitude is None):
        raise HTTPException(status_code=422, detail="Enter both latitude and longitude, or neither.")
    with _privileged() as connection:
        row = connection.execute(
            """
            insert into public.facilities_ops (name, facility_type, streams, latitude, longitude, verification, record_class)
            values (%s, %s, %s, %s, %s, 'administrator_entered', 'operational')
            returning id::text
            """,
            (body.name.strip(), body.facility_type, body.streams, body.latitude, body.longitude),
        ).fetchone()
    return {"id": row["id"]}


class FacilityUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=160)
    facility_type: Literal["plant", "dwcc", "landfill", "transfer", "cd_plant", "other"] | None = None
    streams: list[str] | None = None
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    active: bool | None = None


STREAM_VALUES = {"wet", "dry", "sanitary", "special_care", "construction_demolition"}


@router.patch("/facilities/{facility_id}")
def update_facility(facility_id: UUID, body: FacilityUpdate, user: AuthenticatedUser = Depends(require_admin)) -> dict[str, Any]:
    if (body.latitude is None) != (body.longitude is None):
        raise HTTPException(status_code=422, detail="Enter both latitude and longitude, or neither.")
    if body.streams is not None and not set(body.streams) <= STREAM_VALUES:
        raise HTTPException(status_code=422, detail="Choose waste types from the list.")
    values = body.model_dump(exclude_unset=True)
    if set(values) - {"active"}:
        with _privileged() as connection:
            row = connection.execute("select record_class from public.facilities_ops where id = %s", (str(facility_id),)).fetchone()
        if row and row["record_class"] in ("historical_reference", "community_reference"):
            raise HTTPException(status_code=409, detail="Reference records keep their published details. Add your own facility instead.")
    return _patch_row("facilities_ops", facility_id, values, "That facility was not found.")


@router.get("/routine-duties")
def list_duties(user: AuthenticatedUser = Depends(require_manager)) -> list[dict[str, Any]]:
    with _privileged() as connection:
        if "administrator" not in user.roles:
            rows = connection.execute(
                """
                select duty.*, ward.name as ward_name, ward.ward_no, corp.name as corporation,
                  worker.display_name as worker_name, driver.display_name as driver_name,
                  vehicle.registration, point.name as mustering_point
                from public.routine_duties as duty
                left join public.corporations as corp on corp.id = (select corporation_id from public.gba_wards where id = duty.ward_id)
                left join public.fleet_vehicles as vehicle on vehicle.id = duty.vehicle_id
                left join public.mustering_points as point on point.id = duty.mustering_point_id
                left join public.gba_wards as ward on ward.id = duty.ward_id
                left join public.profiles as worker on worker.id = duty.worker_id
                left join public.profiles as driver on driver.id = duty.driver_id
                where duty.ward_id in (select ward_id from public.supervisor_wards where user_id = %s)
                   or duty.ward_id is null
                order by duty.title
                """,
                (user.id,),
            ).fetchall()
        else:
            rows = connection.execute(
                """
                select duty.*, ward.name as ward_name, ward.ward_no, corp.name as corporation,
                  worker.display_name as worker_name, driver.display_name as driver_name,
                  vehicle.registration, point.name as mustering_point
                from public.routine_duties as duty
                left join public.corporations as corp on corp.id = (select corporation_id from public.gba_wards where id = duty.ward_id)
                left join public.fleet_vehicles as vehicle on vehicle.id = duty.vehicle_id
                left join public.mustering_points as point on point.id = duty.mustering_point_id
                left join public.gba_wards as ward on ward.id = duty.ward_id
                left join public.profiles as worker on worker.id = duty.worker_id
                left join public.profiles as driver on driver.id = duty.driver_id
                order by duty.title
                """
            ).fetchall()
    return [
        {
            "id": str(row["id"]),
            "kind": row["kind"],
            "title": row["title"],
            "street_notes": row["street_notes"],
            "days": row["days"],
            "ward_name": row["ward_name"],
            "worker_name": row["worker_name"],
            "driver_name": row["driver_name"],
            "start_time": row["start_time"].strftime("%H:%M") if row["start_time"] else None,
            "end_time": row["end_time"].strftime("%H:%M") if row["end_time"] else None,
            "citizen_note": row["citizen_note"],
            "active": row["active"],
            "record_class": row["record_class"],
            "ward_id": str(row["ward_id"]) if row["ward_id"] else None,
            "ward_no": row["ward_no"],
            "corporation": row["corporation"],
            "worker_id": str(row["worker_id"]) if row["worker_id"] else None,
            "driver_id": str(row["driver_id"]) if row["driver_id"] else None,
            "vehicle_id": str(row["vehicle_id"]) if row["vehicle_id"] else None,
            "registration": row["registration"],
            "mustering_point_id": str(row["mustering_point_id"]) if row["mustering_point_id"] else None,
            "mustering_point": row["mustering_point"],
        }
        for row in rows
    ]


def _check_duty_people(connection, kind: str, worker_id: UUID | None, driver_id: UUID | None) -> None:
    for person_id, role in ((worker_id, "worker"), (driver_id, "driver")):
        if person_id and not connection.execute(
            """
            select 1 from public.user_roles as link join public.roles as role on role.id = link.role_id
            where link.user_id = %s and role.name = %s
            """,
            (str(person_id), role),
        ).fetchone():
            raise HTTPException(status_code=422, detail=f"Choose a {role} for the {role} field.")
    if kind == "sweeping" and not worker_id:
        raise HTTPException(status_code=422, detail="A sweeping duty needs a worker.")
    if kind in ("collection", "transfer") and not driver_id:
        raise HTTPException(status_code=422, detail="A collection or transfer duty needs a driver.")


@router.post("/routine-duties", status_code=201)
def create_duty(body: DutyBody, user: AuthenticatedUser = Depends(require_admin)) -> dict[str, str]:
    with _privileged() as connection:
        _check_duty_people(connection, body.kind, body.worker_id, body.driver_id)
        row = connection.execute(
            """
            insert into public.routine_duties
              (ward_id, kind, title, street_notes, days, worker_id, driver_id, vehicle_id, citizen_note,
               start_time, end_time, mustering_point_id)
            values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            returning id::text
            """,
            (
                str(body.ward_id) if body.ward_id else None,
                body.kind,
                body.title.strip(),
                (body.street_notes or "").strip() or None,
                "".join(sorted(set(body.days))),
                str(body.worker_id) if body.worker_id else None,
                str(body.driver_id) if body.driver_id else None,
                str(body.vehicle_id) if body.vehicle_id else None,
                (body.citizen_note or "").strip() or None,
                body.start_time,
                body.end_time,
                str(body.mustering_point_id) if body.mustering_point_id else None,
            ),
        ).fetchone()
    return {"id": row["id"]}


class DutyUpdate(BaseModel):
    """Every field is optional. A full edit sends the whole duty, as in DutyBody."""

    active: bool | None = None
    ward_id: UUID | None = None
    title: str | None = Field(default=None, min_length=2, max_length=160)
    street_notes: str | None = Field(default=None, max_length=500)
    days: str | None = Field(default=None, pattern=r"^[1-7]{1,7}$")
    worker_id: UUID | None = None
    driver_id: UUID | None = None
    vehicle_id: UUID | None = None
    citizen_note: str | None = Field(default=None, max_length=300)
    start_time: str | None = Field(default=None, pattern=r"^([01][0-9]|2[0-3]):[0-5][0-9]$")
    end_time: str | None = Field(default=None, pattern=r"^([01][0-9]|2[0-3]):[0-5][0-9]$")
    mustering_point_id: UUID | None = None


@router.patch("/routine-duties/{duty_id}")
def update_duty(duty_id: UUID, body: DutyUpdate, user: AuthenticatedUser = Depends(require_admin)) -> dict[str, Any]:
    values = body.model_dump(exclude_unset=True)
    if "days" in values and values["days"]:
        values["days"] = "".join(sorted(set(values["days"])))
    with _privileged() as connection:
        duty = connection.execute("select * from public.routine_duties where id = %s", (str(duty_id),)).fetchone()
        if not duty:
            raise HTTPException(status_code=404, detail="That duty was not found.")
        if set(values) - {"active"}:
            _check_duty_people(
                connection, duty["kind"], values.get("worker_id", duty["worker_id"]), values.get("driver_id", duty["driver_id"])
            )
    row = _patch_row("routine_duties", duty_id, values, "That duty was not found.")
    with _privileged() as connection:
        if body.active is False or set(values) - {"active", "title", "street_notes", "citizen_note"}:
            # Future runs that have not started follow the new schedule; today's run is rebuilt below.
            connection.execute(
                "delete from public.duty_runs where duty_id = %s and service_date >= %s and status = 'scheduled'",
                (str(duty_id), _today()),
            )
            ensure_runs(connection, _today())
    return row


@router.get("/people/{person_id}/assignment")
def read_assignment(person_id: UUID, user: AuthenticatedUser = Depends(require_admin)) -> dict[str, Any]:
    with _privileged() as connection:
        detail = connection.execute(
            """
            select designation, employment_type, service_provider_id::text, home_ward_id::text,
              (select name from public.gba_wards where id = staff_details.home_ward_id) as home_ward_name
            from public.staff_details where user_id = %s
            """,
            (str(person_id),),
        ).fetchone()
        wards = connection.execute(
            """
            select ward.id::text, ward.ward_no, ward.name, corp.name as corporation
            from public.supervisor_wards as link
            join public.gba_wards as ward on ward.id = link.ward_id
            left join public.corporations as corp on corp.id = ward.corporation_id
            where link.user_id = %s order by corp.name, ward.name
            """,
            (str(person_id),),
        ).fetchall()
        flag = connection.execute("select reviews_unassigned from public.profiles where id = %s", (str(person_id),)).fetchone()
    return {**(detail or {}), "wards": wards, "reviews_unassigned": bool(flag and flag["reviews_unassigned"])}


@router.patch("/people/{person_id}/assignment")
def assign_staff(person_id: UUID, body: StaffBody, user: AuthenticatedUser = Depends(require_admin)) -> dict[str, Any]:
    allowed = {
        "pourakarmika", "collection_helper", "ward_inspector", "pourakarmika_supervisor",
        "auto_tipper_driver", "compactor_driver", "tractor_driver", None,
    }
    if body.designation not in allowed:
        raise HTTPException(status_code=422, detail="Choose a listed designation.")
    with _privileged() as connection:
        if not connection.execute("select 1 from public.profiles where id = %s", (str(person_id),)).fetchone():
            raise HTTPException(status_code=404, detail="That person was not found.")
        connection.execute(
            """
            insert into public.staff_details (user_id, designation, employment_type, service_provider_id, home_ward_id)
            values (%s, %s, %s, %s, %s)
            on conflict (user_id) do update set
              designation = coalesce(excluded.designation, staff_details.designation),
              employment_type = coalesce(excluded.employment_type, staff_details.employment_type),
              service_provider_id = coalesce(excluded.service_provider_id, staff_details.service_provider_id),
              home_ward_id = coalesce(excluded.home_ward_id, staff_details.home_ward_id)
            """,
            (
                str(person_id),
                body.designation,
                body.employment_type,
                str(body.service_provider_id) if body.service_provider_id else None,
                str(body.home_ward_id) if body.home_ward_id else None,
            ),
        )
        if body.ward_ids:
            is_supervisor = connection.execute(
                """
                select 1 from public.user_roles as link join public.roles as role on role.id = link.role_id
                where link.user_id = %s and role.name = 'supervisor'
                """,
                (str(person_id),),
            ).fetchone()
            if not is_supervisor:
                raise HTTPException(status_code=422, detail="Only a supervisor can be given wards.")
        if body.ward_ids is not None:
            connection.execute("delete from public.supervisor_wards where user_id = %s", (str(person_id),))
            for ward_id in body.ward_ids:
                connection.execute(
                    "insert into public.supervisor_wards (user_id, ward_id) values (%s, %s) on conflict do nothing",
                    (str(person_id), str(ward_id)),
                )
        if body.reviews_unassigned is not None:
            connection.execute(
                "update public.profiles set reviews_unassigned = %s where id = %s",
                (body.reviews_unassigned, str(person_id)),
            )
        detail = connection.execute(
            "select designation, employment_type, home_ward_id::text from public.staff_details where user_id = %s",
            (str(person_id),),
        ).fetchone()
    return {"id": str(person_id), **(detail or {})}


# --------------------------------------------------------------------------- muster and duties


def _open_streams(connection, user_id: str) -> list[str]:
    rows = connection.execute(
        """
        select distinct complaint.waste_stream
        from public.cleanup_jobs as job
        join public.complaints as complaint on complaint.id = job.complaint_id
        where (job.worker_id = %s or job.driver_id = %s)
          and job.status in ('assigned', 'in_progress')
          and complaint.waste_stream is not null
        """,
        (user_id, user_id),
    ).fetchall()
    return [row["waste_stream"] for row in rows]


def _safety(designation: str | None, streams: list[str]) -> list[str]:
    lines = [
        "Gloves, a mask, footwear and a reflective jacket are required for this work (SWM Rules 2026, rule 39(29)). Confirming records your answer only.",
    ]
    if designation in ("pourakarmika", None):
        lines.append("Street sweeping: wear gloves and a mask. Leave the sweepings at the agreed point for the collection vehicle.")
    if designation == "collection_helper":
        lines.append("You ride with the collection vehicle. Do not jump on or off while it is moving.")
    if "sanitary" in streams or "special_care" in streams:
        lines.append("Sanitary or possibly hazardous waste: do not open the bags. Keep gloves and a mask on.")
    if "construction_demolition" in streams:
        lines.append("Construction debris is heavy. Do not lift it alone. A tractor is the usual vehicle.")
    return lines


def _vehicle_out(connection, vehicle: dict[str, Any] | None) -> dict[str, Any] | None:
    if not vehicle:
        return None
    helper = connection.execute(
        "select display_name from public.profiles where id = %s", (str(vehicle["helper_id"]),)
    ).fetchone() if vehicle.get("helper_id") else None
    return {
        "id": str(vehicle["id"]),
        "registration": vehicle["registration"],
        "status": vehicle["status"],
        "type": vehicle["vehicle_type"],
        "streams": list(vehicle.get("waste_streams") or []),
        "capacity_note": vehicle.get("capacity_note"),
        "helper_name": helper["display_name"] if helper else None,
        "needs_helper": vehicle["vehicle_type"] in elig.HELPER_TYPES,
    }


def _unready_issue(connection, vehicle: dict[str, Any], user_id: str, today) -> None:
    # The supervisor sees this under vehicle problems and decides whether it goes for repair.
    connection.execute(
        """
        insert into public.vehicle_issues (vehicle_id, reported_by, description)
        select %s, %s, 'Not ready at muster (reported at check-in).'
        where not exists (
          select 1 from public.vehicle_issues
          where vehicle_id = %s and status = 'open' and created_at::date = %s
            and description = 'Not ready at muster (reported at check-in).'
        )
        """,
        (str(vehicle["id"]), user_id, str(vehicle["id"]), today),
    )


def _muster_state(connection, user: AuthenticatedUser) -> dict[str, Any]:
    today = _today()
    row = connection.execute(
        "select * from public.musters where user_id = %s and service_date = %s", (user.id, today)
    ).fetchone()
    detail = connection.execute("select designation from public.staff_details where user_id = %s", (user.id,)).fetchone()
    streams = _open_streams(connection, user.id)
    driver = "driver" in user.roles
    vehicle = _vehicle_for_driver(connection, user.id) if driver else None
    needs_helper = bool(vehicle and vehicle["vehicle_type"] in elig.HELPER_TYPES)
    state = elig.attendance(connection, user.id, today)
    blockers = elig.safety_blockers(row, driver=driver, needs_helper=needs_helper)
    return {
        "vehicle": _vehicle_out(connection, vehicle),
        "checked_in": bool(row and row["ended_at"] is None),
        "checked_in_at": _iso(row["checked_in_at"]) if row else None,
        "ppe_confirmed": bool(row and row["ppe_confirmed"]),
        "helper_present": row["helper_present"] if row else None,
        "vehicle_ready": row["vehicle_ready"] if row else None,
        "needs_helper": needs_helper,
        "attendance": state["state"],
        "attendance_label": elig.ATTENDANCE_TEXT[state["state"]],
        "report_time": state["report_time"],
        "can_start": not blockers,
        "blockers": blockers,
        "clock": elig.clock_info(),
        "safety": _safety(detail["designation"] if detail else None, streams),
    }


@router.get("/muster/today")
def muster_today(user: AuthenticatedUser = Depends(current_user)) -> dict[str, Any]:
    if not user.has("worker", "driver", "supervisor", "administrator"):
        raise HTTPException(status_code=403, detail="This account has no muster.")
    with _privileged() as connection:
        ensure_runs(connection)
        return _muster_state(connection, user)


@router.post("/muster/in")
def muster_in(body: MusterIn, user: AuthenticatedUser = Depends(current_user)) -> dict[str, Any]:
    """Attendance. Checking in does not by itself allow work to start: the safety answers do."""
    if not user.has("worker", "driver"):
        raise HTTPException(status_code=403, detail="Only a worker or driver checks in here.")
    today = _today()
    with _privileged() as connection:
        vehicle = _vehicle_for_driver(connection, user.id) if "driver" in user.roles else None
        if vehicle and body.vehicle_ready is None:
            raise HTTPException(status_code=422, detail="Say whether the vehicle is ready.")
        if vehicle and vehicle["vehicle_type"] in elig.HELPER_TYPES and body.helper_present is None:
            raise HTTPException(status_code=422, detail="Say whether your helper is present.")
        connection.execute(
            """
            insert into public.musters
              (user_id, vehicle_id, service_date, latitude, longitude, ppe_confirmed, helper_present, vehicle_ready)
            values (%s, %s, %s, %s, %s, %s, %s, %s)
            on conflict (user_id, service_date) do update set
              ended_at = null,
              checked_in_at = now(),
              latitude = excluded.latitude,
              longitude = excluded.longitude,
              ppe_confirmed = excluded.ppe_confirmed,
              helper_present = excluded.helper_present,
              vehicle_ready = excluded.vehicle_ready,
              vehicle_id = excluded.vehicle_id
            """,
            (
                user.id,
                str(vehicle["id"]) if vehicle else None,
                today,
                body.latitude,
                body.longitude,
                body.ppe_confirmed,
                body.helper_present,
                body.vehicle_ready,
            ),
        )
        connection.execute("update public.profiles set on_duty = true where id = %s", (user.id,))
        if vehicle and body.vehicle_ready is False:
            _unready_issue(connection, vehicle, user.id, today)
        ensure_runs(connection, today)
        return _muster_state(connection, user)


@router.patch("/muster/today")
def correct_safety(body: SafetyBody, user: AuthenticatedUser = Depends(current_user)) -> dict[str, Any]:
    """Correct a missing or wrong safety answer after checking in, without changing the check-in time."""
    if not user.has("worker", "driver"):
        raise HTTPException(status_code=403, detail="Only a worker or driver checks in here.")
    today = _today()
    with _privileged() as connection:
        row = connection.execute(
            "select * from public.musters where user_id = %s and service_date = %s and ended_at is null", (user.id, today)
        ).fetchone()
        if not row:
            raise HTTPException(status_code=409, detail="Check in for duty first.")
        values = body.model_dump(exclude_none=True)
        if values:
            assignments = ", ".join(f"{column} = %({column})s" for column in values)
            connection.execute(f"update public.musters set {assignments} where id = %(id)s", {**values, "id": str(row["id"])})
        vehicle = _vehicle_for_driver(connection, user.id) if "driver" in user.roles else None
        if vehicle and body.vehicle_ready is False:
            _unready_issue(connection, vehicle, user.id, today)
        return _muster_state(connection, user)


@router.post("/muster/out")
def muster_out(user: AuthenticatedUser = Depends(current_user)) -> dict[str, Any]:
    if not user.has("worker", "driver"):
        raise HTTPException(status_code=403, detail="Only a worker or driver checks out here.")
    with _privileged() as connection:
        connection.execute(
            "update public.musters set ended_at = now() where user_id = %s and service_date = %s and ended_at is null",
            (user.id, _today()),
        )
        connection.execute("update public.profiles set on_duty = false where id = %s", (user.id,))
        connection.execute("update public.vehicle_locations set sharing = false where driver_id = %s", (user.id,))
    return {"checked_in": False}


@router.get("/duties/today")
def duties_today(user: AuthenticatedUser = Depends(current_user)) -> list[dict[str, Any]]:
    """Today's regular work, generated from the active schedules. Helpers see the runs they ride on."""
    if not user.has("worker", "driver"):
        raise HTTPException(status_code=403, detail="This account has no routine duties.")
    today = _today()
    with _privileged() as connection:
        ensure_runs(connection, today)
        rows = connection.execute(
            """
            select run.id::text, run.status, run.note, duty.kind, duty.title, duty.street_notes, duty.start_time, duty.end_time,
              ward.name as ward_name, point.name as mustering_point, run.assignee_id::text as assignee_id,
              vehicle.registration, vehicle.vehicle_type, vehicle.status as vehicle_status, vehicle.waste_streams,
              lead.display_name as lead_name, helper.display_name as helper_name, run.helper_id::text as helper_id
            from public.duty_runs as run
            join public.routine_duties as duty on duty.id = run.duty_id
            left join public.gba_wards as ward on ward.id = duty.ward_id
            left join public.mustering_points as point on point.id = duty.mustering_point_id
            left join public.fleet_vehicles as vehicle on vehicle.id = run.vehicle_id
            left join public.profiles as lead on lead.id = run.assignee_id
            left join public.profiles as helper on helper.id = run.helper_id
            where run.service_date = %(day)s and (run.assignee_id = %(me)s or run.helper_id = %(me)s)
            order by duty.start_time nulls last, duty.kind, duty.title
            """,
            {"day": today, "me": user.id},
        ).fetchall()
        muster = connection.execute(
            "select * from public.musters where user_id = %s and service_date = %s", (user.id, today)
        ).fetchone()
    result = []
    for row in rows:
        lead = row["assignee_id"] == user.id
        needs_helper = row["kind"] != "sweeping" and row["vehicle_type"] in elig.HELPER_TYPES
        blockers = _run_blockers(row, muster, driver=row["kind"] != "sweeping", needs_helper=needs_helper) if lead else []
        result.append({
            "id": row["id"],
            "status": row["status"],
            "note": row["note"],
            "kind": row["kind"],
            "title": row["title"],
            "street_notes": row["street_notes"],
            "ward_name": row["ward_name"],
            "mustering_point": row["mustering_point"],
            "start_time": elig.hhmm(row["start_time"]),
            "end_time": elig.hhmm(row["end_time"]),
            "my_part": "lead" if lead else "helper",
            "registration": row["registration"],
            "streams": list(row["waste_streams"] or []),
            "driver_name": row["lead_name"] if row["kind"] != "sweeping" else None,
            "helper_name": row["helper_name"],
            "needs_helper": needs_helper,
            "can_start": lead and not blockers,
            "blockers": blockers if lead else ["You ride with this vehicle. The driver starts and closes the run."],
        })
    return result


def _run_blockers(run: dict[str, Any], muster: dict[str, Any] | None, *, driver: bool, needs_helper: bool) -> list[str]:
    blockers = elig.safety_blockers(muster, driver=driver, needs_helper=needs_helper)
    if driver and run.get("registration") and run.get("vehicle_status") not in (None, "available"):
        blockers.append(f"{run['registration']} is not usable. Your supervisor will move this run.")
    if needs_helper and not run.get("helper_id"):
        blockers.append("No helper is assigned to this run. Your supervisor must add one.")
    return blockers


def _run_for_user(connection, run_id: UUID, user_id: str) -> dict[str, Any]:
    row = connection.execute(
        """
        select run.*, run.helper_id::text as helper_id, duty.kind, vehicle.registration, vehicle.vehicle_type,
          vehicle.status as vehicle_status
        from public.duty_runs as run
        join public.routine_duties as duty on duty.id = run.duty_id
        left join public.fleet_vehicles as vehicle on vehicle.id = run.vehicle_id
        where run.id = %s and run.assignee_id = %s
        """,
        (str(run_id), user_id),
    ).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="That duty is not on your list.")
    return row


def _require_safe(connection, run: dict[str, Any], user_id: str) -> None:
    muster = connection.execute(
        "select * from public.musters where user_id = %s and service_date = %s", (user_id, _today())
    ).fetchone()
    driver = run["kind"] != "sweeping"
    blockers = _run_blockers(run, muster, driver=driver, needs_helper=driver and run["vehicle_type"] in elig.HELPER_TYPES)
    if blockers:
        raise HTTPException(status_code=409, detail=" ".join(blockers))


@router.post("/duties/{run_id}/start")
def start_duty(run_id: UUID, user: AuthenticatedUser = Depends(current_user)) -> dict[str, str]:
    with _privileged() as connection:
        run = _run_for_user(connection, run_id, user.id)
        if run["status"] not in ("scheduled", "in_progress"):
            raise HTTPException(status_code=409, detail="This duty is not open.")
        _require_safe(connection, run, user.id)
        connection.execute(
            "update public.duty_runs set status = 'in_progress', updated_at = now() where id = %s and status = 'scheduled'",
            (str(run_id),),
        )
    return {"status": "in_progress"}


@router.post("/duties/{run_id}/complete")
def complete_duty(run_id: UUID, user: AuthenticatedUser = Depends(current_user)) -> dict[str, str]:
    with _privileged() as connection:
        run = _run_for_user(connection, run_id, user.id)
        if run["status"] == "blocked":
            raise HTTPException(status_code=409, detail="This duty was handed back.")
        if run["status"] == "done":
            return {"status": "done"}
        _require_safe(connection, run, user.id)
        connection.execute("update public.duty_runs set status = 'done', updated_at = now() where id = %s", (str(run_id),))
    return {"status": "done"}


@router.post("/duties/{run_id}/cannot")
def cannot_duty(run_id: UUID, body: NoteBody, user: AuthenticatedUser = Depends(current_user)) -> dict[str, str]:
    with _privileged() as connection:
        run = _run_for_user(connection, run_id, user.id)
        if run["status"] == "done":
            raise HTTPException(status_code=409, detail="This duty is already done.")
        connection.execute(
            "update public.duty_runs set status = 'blocked', note = %s, updated_at = now() where id = %s",
            (body.note.strip(), str(run_id)),
        )
    return {"status": "blocked"}


# --------------------------------------------------------------------------- unloading and supervisor day


STREAM_TEXT = {
    "wet": "wet", "dry": "dry", "sanitary": "sanitary", "special_care": "special care",
    "construction_demolition": "construction debris", "mixed": "mixed wet and dry", "uncertain": "mixed wet and dry",
}


def _driver_job(connection, job_id: UUID, user_id: str) -> dict[str, Any]:
    job = connection.execute("select * from public.cleanup_jobs where id = %s", (str(job_id),)).fetchone()
    if not job or str(job["driver_id"]) != user_id:
        raise HTTPException(status_code=404, detail="That pickup is not on your route.")
    return job


def _needs_confirmation(job: dict[str, Any]) -> bool:
    return job["waste_stream"] in (None, "uncertain")


@router.get("/jobs/{job_id}/unload-options")
def unload_options(job_id: UUID, stream: str | None = Query(default=None), user: AuthenticatedUser = Depends(current_user)) -> dict[str, Any]:
    """Facilities that take this load. Mixed or unconfirmed waste needs one that takes wet and dry waste."""
    with _privileged() as connection:
        job = _driver_job(connection, job_id, user.id)
        effective = stream if (_needs_confirmation(job) and stream) else job["waste_stream"]
        rows = connection.execute(
            """
            select id::text, name, facility_type, streams, latitude, longitude, record_class from public.facilities_ops
            where coalesce(active, true) and record_class <> all(%s)
            """,
            (elig.hidden_people(elig.sees_test_records(connection, user)),),
        ).fetchall()
    from app.workflow.routes import _distance_m

    usable = [row for row in rows if elig.facility_takes(row["streams"], None if effective == "mixed" else effective)]
    here = (job["latitude"], job["longitude"])
    usable.sort(key=lambda row: (row["record_class"] not in ("operational", "demonstration"),
                                 _distance_m(here, (row["latitude"], row["longitude"])) if row["latitude"] is not None else 1e9))
    return {
        "stream": job["waste_stream"],
        "stream_label": STREAM_TEXT.get(job["waste_stream"] or "uncertain"),
        "confirm_stream": _needs_confirmation(job),
        "facilities": [
            {"id": row["id"], "name": row["name"], "type": row["facility_type"], "streams": list(row["streams"] or [])}
            for row in usable[:25]
        ],
        "order_note": "Listed nearest first in a straight line. That is not a road distance.",
    }


@router.post("/jobs/{job_id}/unload")
def unload(job_id: UUID, body: UnloadBody, user: AuthenticatedUser = Depends(current_user)) -> dict[str, Any]:
    note = (body.note or "").strip() or None
    if body.facility_id is None and (note is None or len(note) < 3):
        raise HTTPException(status_code=422, detail="Choose a facility or write where the waste was handed over.")
    with _privileged() as connection:
        job = _driver_job(connection, job_id, user.id)
        if job["pickup_status"] != "collected":
            raise HTTPException(status_code=409, detail="Confirm collection before recording unloading.")
        stream = job["waste_stream"]
        if _needs_confirmation(job):
            if body.stream is None:
                raise HTTPException(status_code=422, detail="Confirm what kind of waste was loaded.")
            stream = body.stream
        verification = "pending"
        if body.facility_id:
            facility = connection.execute("select * from public.facilities_ops where id = %s", (str(body.facility_id),)).fetchone()
            if not facility or facility.get("active") is False:
                raise HTTPException(status_code=422, detail="That facility is not on the list.")
            if not elig.facility_takes(facility["streams"], None if stream == "mixed" else stream):
                raise HTTPException(status_code=422, detail=f"That facility does not take {STREAM_TEXT.get(stream or 'uncertain')} waste.")
            verification = "verified"
        connection.execute(
            """
            insert into public.unloadings (job_id, vehicle_id, facility_id, stream, weight_kg, note, created_by, driver_id, verification)
            values (%s, %s, %s, %s, %s, %s, %s, %s, %s)
            on conflict (job_id) do update set
              facility_id = excluded.facility_id, note = excluded.note, weight_kg = excluded.weight_kg, stream = excluded.stream,
              verification = excluded.verification, verified_by = null, verified_at = null, created_at = now()
            """,
            (
                str(job_id),
                str(job["vehicle_id"]) if job["vehicle_id"] else None,
                str(body.facility_id) if body.facility_id else None,
                stream,
                body.weight_kg,
                note,
                user.id,
                user.id,
                verification,
            ),
        )
    return {"unloaded": True, "verification": verification}


@router.post("/jobs/{job_id}/unload/verify")
def verify_unload(job_id: UUID, body: VerifyBody, user: AuthenticatedUser = Depends(require_manager)) -> dict[str, Any]:
    """A supervisor confirms or rejects a hand-over that was written as free text."""
    with _privileged() as connection:
        row = connection.execute(
            """
            select unload.id, complaint.gba_ward_id::text as ward_id from public.unloadings as unload
            join public.cleanup_jobs as job on job.id = unload.job_id
            join public.complaints as complaint on complaint.id = job.complaint_id
            where unload.job_id = %s
            """,
            (str(job_id),),
        ).fetchone()
        if not row or not _supervises_ward(connection, user, row["ward_id"]):
            raise HTTPException(status_code=404, detail="No unloading is recorded for that cleanup.")
        connection.execute(
            "update public.unloadings set verification = %s, verified_by = %s, verified_at = now(), note = coalesce(note, %s) where id = %s",
            ("verified" if body.accept else "rejected", user.id, body.note, str(row["id"])),
        )
    return {"verification": "verified" if body.accept else "rejected"}


WORKER_KINDS = {"sweeping"}


def _scope_wards(connection, user: AuthenticatedUser) -> list[str] | None:
    if "administrator" in user.roles:
        return None
    return [row["ward_id"] for row in connection.execute(
        "select ward_id::text from public.supervisor_wards where user_id = %s", (user.id,)
    ).fetchall()]


def _window(run: dict[str, Any]):
    return (run["start_time"], run["end_time"]) if run.get("start_time") and run.get("end_time") else None


def _crew_vehicle(connection, run: dict[str, Any], driver_id: str, day, now, used: set[str], helper_id: str | None = None):
    """The driver's own working vehicle with a valid helper. A helper may be borrowed from the affected crew or idle helpers."""
    needed = set(run.get("streams") or []) or None
    present = elig.due_now(day, run.get("start_time"), now)
    vehicles = connection.execute(
        "select id::text, registration, vehicle_type, helper_id::text as helper_id from public.fleet_vehicles where driver_id = %s and status = 'available' order by registration",
        (driver_id,),
    ).fetchall()
    first = None
    for vehicle in vehicles:
        options = [helper_id] if helper_id else [None]
        check = elig.check_vehicle(connection, vehicle["id"], driver_id, None, None, day, _window(run), helper_id=options[0],
                                   now=now, exclude_run=run["id"], needed=needed, require_present=present)
        if not check.ok and not helper_id and vehicle["vehicle_type"] in elig.HELPER_TYPES:
            spare = elig.find_helper(connection, day, _window(run), exclude=used | {driver_id}, prefer=[run.get("helper_id")],
                                     now=now, exclude_run=run["id"], avoid=elig.other_world(run.get("record_class")))
            if spare:
                retry = elig.check_vehicle(connection, vehicle["id"], driver_id, None, None, day, _window(run), helper_id=spare[0],
                                           now=now, exclude_run=run["id"], needed=needed, require_present=present)
                check = retry if retry.ok else check
        if check.ok:
            return vehicle, check
        first = first or (vehicle, check)
    return None if first is None else (None, first[1])


def _replacement(connection, run: dict[str, Any], today, exclude: set[str], now=None, show_tests: bool = True) -> dict[str, Any] | None:
    """Suggest a checked-in person for an uncovered duty using the shared checks. Drivers bring a working vehicle and a helper."""
    now = now or elig.now_local()
    role = "worker" if run["kind"] in WORKER_KINDS else "driver"
    rows = connection.execute(
        """
        select profile.id::text, profile.display_name, detail.designation, detail.home_ward_id::text as home_ward_id,
          (select count(*) from public.duty_runs as other
            where (other.assignee_id = profile.id or other.helper_id = profile.id) and other.service_date = %s
              and other.status in ('scheduled', 'in_progress')) as left_today,
          (select count(*) from public.cleanup_jobs as job
            where (job.worker_id = profile.id or job.driver_id = profile.id or job.helper_id = profile.id)
              and job.status in ('assigned', 'in_progress')) as open_jobs
        from public.profiles as profile
        join public.user_roles as link on link.user_id = profile.id
        join public.roles as role on role.id = link.role_id
        join public.musters as muster on muster.user_id = profile.id and muster.service_date = %s and muster.ended_at is null
        left join public.staff_details as detail on detail.user_id = profile.id
        where role.name = %s and profile.active and profile.on_duty and profile.record_class <> all(%s)
        """,
        (today, today, role, elig.other_world(run.get("record_class"))),
    ).fetchall()
    wanted = {"sweeping": "pourakarmika", "collection": "auto_tipper_driver", "transfer": "compactor_driver"}.get(run["kind"])
    best = None
    for person in rows:
        if person["id"] in exclude:
            continue
        if role == "worker" and person["designation"] == "collection_helper":
            continue  # helpers ride with vehicles; they are proposed as helpers, not for sweeping beats
        check = elig.check_person(connection, person["id"], role, today, _window(run), now=now, exclude_run=run["id"])
        if not check.ok:
            continue
        crew = None
        if role == "driver":
            crew = _crew_vehicle(connection, run, person["id"], today, now, exclude)
            if not crew or crew[0] is None:
                continue
        key = (
            0 if run["ward_id"] and person["home_ward_id"] == run["ward_id"] else 1,
            0 if person["designation"] in (None, wanted) else 1,
            int(person["left_today"]) + int(person["open_jobs"]),
        )
        if best is None or key < best[0]:
            best = (key, person, check, crew)
    if best is None:
        return None
    _, person, check, crew = best
    parts = ["checked in"]
    if run["ward_id"] and person["home_ward_id"] == run["ward_id"]:
        parts.append("same ward")
    if run.get("start_time"):
        parts.append(f"free {elig.hhmm(run['start_time'])}–{elig.hhmm(run['end_time'])}")
    result = {"id": person["id"], "name": person["display_name"], "registration": None, "vehicle_id": None,
              "helper_id": None, "helper_name": None, "helper_borrowed": False, "checks": list(check.passed)}
    if crew:
        vehicle, vcheck = crew
        result.update(registration=vehicle["registration"], vehicle_id=vehicle["id"], helper_id=vcheck.info.get("helper_id"),
                      helper_name=vcheck.info.get("helper_name"), helper_borrowed=bool(vcheck.info.get("helper_borrowed")))
        result["checks"] += vcheck.passed
        parts.append(f"vehicle {vehicle['registration']} ready")
        if result["helper_name"]:
            parts.append(
                f"helper {result['helper_name']}" + (" borrowed from another crew, if they agree" if result["helper_borrowed"] else "")
            )
    parts.append(f"{int(person['left_today'])} routine and {int(person['open_jobs'])} extra jobs left")
    result["reason"] = ", ".join(parts).capitalize() + "."
    return result


def load_day_runs(connection, wards: list[str] | None, day, show_tests: bool = True) -> list[dict[str, Any]]:
    """Today's duty runs in the given wards (None = all), with check-in, vehicle and helper state."""
    in_scope = "true" if wards is None else "(duty.ward_id is null or duty.ward_id = any(%(wards)s::uuid[]))"
    return connection.execute(
            f"""
            select run.id::text, run.status, run.note, run.assignee_id::text as assignee_id, run.service_date,
              run.original_assignee_id::text as original_assignee_id, duty.record_class,
              duty.start_time, duty.end_time, run.vehicle_id::text as vehicle_id, run.helper_id::text as helper_id,
              duty.kind, duty.title, duty.street_notes, duty.ward_id::text as ward_id, ward.name as ward_name,
              profile.display_name as assignee_name, helper.display_name as helper_name,
              vehicle.registration, vehicle.vehicle_type, vehicle.status as vehicle_status, vehicle.waste_streams as streams,
              muster.id is not null as checked_in, muster.ended_at is not null as ended, muster.vehicle_ready,
              muster.ppe_confirmed, muster.helper_present,
              helper_muster.id is not null and helper_muster.ended_at is null as helper_checked_in
            from public.duty_runs as run
            join public.routine_duties as duty on duty.id = run.duty_id
            left join public.gba_wards as ward on ward.id = duty.ward_id
            left join public.profiles as profile on profile.id = run.assignee_id
            left join public.profiles as helper on helper.id = run.helper_id
            left join public.fleet_vehicles as vehicle on vehicle.id = run.vehicle_id
            left join public.musters as muster on muster.user_id = run.assignee_id and muster.service_date = run.service_date
            left join public.musters as helper_muster on helper_muster.user_id = run.helper_id and helper_muster.service_date = run.service_date
            where run.service_date = %(today)s and {in_scope} and duty.record_class <> all(%(hidden)s)
            order by duty.start_time nulls last, duty.kind, duty.title
            """,
            {"today": day, "wards": wards or [], "hidden": elig.hidden_people(show_tests)},
        ).fetchall()


def _due_state(run: dict[str, Any], now) -> str:
    """not_due, late or absent for someone who has not checked in."""
    if not run.get("start_time") or run["service_date"] < now.date():
        return "absent"
    due = datetime.combine(run["service_date"], run["start_time"], elig.ZONE)
    return "not_due" if now < due else "late" if now < due + elig.LATE_GRACE else "absent"


def run_problem(run: dict[str, Any], now=None) -> tuple[str, str] | None:
    """Why a run is not covered: (category, plain reason), or None when it is fine or not yet due."""
    now = now or elig.now_local()
    open_run = run["status"] in ("scheduled", "in_progress")
    broken = open_run and run["kind"] not in WORKER_KINDS and bool(run["registration"]) and (
        run["vehicle_status"] != "available" or run["vehicle_ready"] is False
    )
    if run["assignee_id"] is None:
        return "unassigned", "No one is assigned"
    if run["status"] == "blocked":
        return "handed_back", f"{run['assignee_name']} handed it back: {run['note']}"
    if broken:
        if run["vehicle_status"] == "under_repair":
            return "breakdown", f"{run['registration']} is under repair"
        if run["vehicle_status"] != "available":
            return "breakdown", f"{run['registration']} is not usable"
        return "breakdown", f"{run['registration']} was reported not ready at muster"
    if run["status"] == "scheduled":
        if run["ended"]:
            return "absence", f"{run['assignee_name']} has ended duty"
        if not run["checked_in"]:
            state = _due_state(run, now)
            if state == "late":
                return "late", f"{run['assignee_name']} has not checked in yet (due {elig.hhmm(run['start_time'])})"
            if state == "absent":
                return "absence", f"{run['assignee_name']} has not checked in"
            return None
    if open_run and run["kind"] not in WORKER_KINDS and run.get("vehicle_type") in elig.HELPER_TYPES:
        if not run["helper_id"]:
            return "no_helper", f"{run['registration']} has no helper for this run"
        if not run["helper_checked_in"] and _due_state(run, now) == "absent":
            return "no_helper", f"Helper {run['helper_name']} has not checked in"
    return None


def job_alerts(connection, wards: list[str] | None, day, show_tests: bool, now=None) -> list[dict[str, Any]]:
    """Booked cleanups whose crew or vehicle can no longer do them. The supervisor reassigns or reschedules."""
    now = now or elig.now_local()
    in_scope = "true" if wards is None else "complaint.gba_ward_id = any(%(wards)s::uuid[])"
    rows = connection.execute(
        f"""
        select job.id::text, job.reference, job.status, job.pickup_status, job.scheduled_for, job.window_start,
          job.worker_id::text as worker_id, job.driver_id::text as driver_id, job.helper_id::text as helper_id,
          worker.display_name as worker_name, driver.display_name as driver_name, helper.display_name as helper_name,
          worker.on_duty as worker_on, driver.on_duty as driver_on, helper.on_duty as helper_on,
          vehicle.registration, vehicle.status as vehicle_status
        from public.cleanup_jobs as job
        join public.complaints as complaint on complaint.id = job.complaint_id
        left join public.profiles as worker on worker.id = job.worker_id
        left join public.profiles as driver on driver.id = job.driver_id
        left join public.profiles as helper on helper.id = job.helper_id
        left join public.fleet_vehicles as vehicle on vehicle.id = job.vehicle_id
        where job.status in ('assigned', 'in_progress') and job.scheduled_for <= %(day)s
          and {in_scope} and job.record_class <> all(%(hidden)s)
        order by job.scheduled_for, job.window_start nulls last
        limit 60
        """,
        {"day": day, "wards": wards or [], "hidden": elig.hidden_reports(show_tests)},
    ).fetchall()
    alerts = []
    for job in rows:
        reasons = []
        if job["scheduled_for"] < day:
            reasons.append(f"was booked for {job['scheduled_for'].isoformat()}; reschedule it")
        if job["registration"] and job["pickup_status"] == "pending" and job["vehicle_status"] != "available":
            reasons.append(f"{job['registration']} is {job['vehicle_status'].replace('_', ' ')}")
        for part, on in (("worker", "worker_on"), ("driver", "driver_on"), ("helper", "helper_on")):
            person = job[f"{part}_id"]
            if not person or (part != "worker" and job["pickup_status"] != "pending"):
                continue
            state = elig.attendance(connection, person, day, now, on_duty=bool(job[on]))["state"]
            if state in ("absent", "ended", "off_duty"):
                reasons.append(f"{part} {job[f'{part}_name']} is {elig.ATTENDANCE_TEXT[state]}")
        if reasons:
            alerts.append({"job_id": job["id"], "reference": job["reference"], "reason": "; ".join(reasons).capitalize() + "."})
    return alerts


@router.get("/supervisor/day")
def supervisor_day(user: AuthenticatedUser = Depends(require_manager)) -> dict[str, Any]:
    today = _today()
    now = elig.now_local()
    with _privileged() as connection:
        ensure_runs(connection, today)
        wards = _scope_wards(connection, user)
        show_tests = elig.sees_test_records(connection, user)
        params = {"today": today, "wards": wards or [], "hidden": elig.hidden_people(show_tests)}
        runs = load_day_runs(connection, wards, today, show_tests)
        crew_scope = "true" if wards is None else "(detail.home_ward_id is null or detail.home_ward_id = any(%(wards)s::uuid[]))"
        crew = connection.execute(
            f"""
            select profile.id::text, profile.display_name, detail.designation, muster.checked_in_at, muster.ended_at,
              muster.ppe_confirmed, muster.helper_present, muster.vehicle_ready, vehicle.registration,
              array(select role.name from public.user_roles as link join public.roles as role on role.id = link.role_id
                    where link.user_id = profile.id) as roles
            from public.musters as muster
            join public.profiles as profile on profile.id = muster.user_id
            left join public.staff_details as detail on detail.user_id = profile.id
            left join public.fleet_vehicles as vehicle on vehicle.id = muster.vehicle_id
            where muster.service_date = %(today)s and {crew_scope} and profile.record_class <> all(%(hidden)s)
            order by profile.display_name
            """,
            params,
        ).fetchall()
        vehicle_scope = "true" if wards is None else "(vehicle.home_ward_id is null or vehicle.home_ward_id = any(%(wards)s::uuid[]))"
        vehicles = connection.execute(
            f"""
            select vehicle.id::text, vehicle.registration, vehicle.vehicle_type, vehicle.status, profile.display_name as driver_name,
              helper.display_name as helper_name, vehicle.waste_streams,
              muster.vehicle_ready, muster.helper_present, muster.id is not null as mustered,
              (select count(*) from public.vehicle_issues as issue where issue.vehicle_id = vehicle.id and issue.status = 'open') as open_issues
            from public.fleet_vehicles as vehicle
            left join public.profiles as profile on profile.id = vehicle.driver_id
            left join public.profiles as helper on helper.id = vehicle.helper_id
            left join public.musters as muster on muster.user_id = vehicle.driver_id and muster.service_date = %(today)s
            where vehicle.status <> 'retired' and {vehicle_scope} and vehicle.record_class <> all(%(hidden)s)
            order by vehicle.registration
            """,
            params,
        ).fetchall()
        review = connection.execute(
            """
            select count(*) as n from public.complaints as complaint
            where complaint.location_match in ('unmatched', 'ambiguous')
              and complaint.status in ('submitted', 'under_review', 'needs_clarification')
              and complaint.record_class <> all(%(hidden)s)
              and (%(admin)s or exists (select 1 from public.profiles where id = %(uid)s and reviews_unassigned))
            """,
            {"admin": wards is None, "uid": user.id, "hidden": elig.hidden_reports(show_tests)},
        ).fetchone()["n"]
        unload_scope = "true" if wards is None else "complaint.gba_ward_id = any(%(wards)s::uuid[])"
        unloads = connection.execute(
            f"""
            select job.id::text as job_id, job.reference, unload.note, unload.stream, unload.created_at, unload.verification,
              facility.name as facility, driver.display_name as driver
            from public.unloadings as unload
            join public.cleanup_jobs as job on job.id = unload.job_id
            join public.complaints as complaint on complaint.id = job.complaint_id
            left join public.facilities_ops as facility on facility.id = unload.facility_id
            left join public.profiles as driver on driver.id = coalesce(unload.driver_id, unload.created_by)
            where unload.verification <> 'verified' and job.status not in ('completed', 'cancelled')
              and {unload_scope} and job.record_class <> all(%(hidden)s)
            order by unload.created_at
            """,
            {"wards": wards or [], "hidden": elig.hidden_reports(show_tests)},
        ).fetchall()
        problems = []
        used: set[str] = set()
        for run in runs:
            problem = run_problem(run, now)
            if problem:
                exclude = used | ({run["assignee_id"]} if run["assignee_id"] else set())
                suggestion = None
                if problem[0] == "no_helper":
                    spare = elig.find_helper(connection, today, _window(run), exclude=used, prefer=[], now=now, exclude_run=run["id"],
                                             avoid=elig.other_world(run["record_class"]))
                    if spare:
                        suggestion = {"id": run["assignee_id"], "name": run["assignee_name"], "registration": run["registration"],
                                      "helper_id": spare[0], "helper_name": spare[1], "helper_borrowed": True,
                                      "reason": f"Keep {run['assignee_name']} and add helper {spare[1]}, who is checked in and free."}
                elif problem[0] != "late":
                    suggestion = _replacement(connection, run, today, exclude, now, show_tests)
                if suggestion:
                    used.add(suggestion["id"])
                    if suggestion.get("helper_id"):
                        used.add(suggestion["helper_id"])
                problems.append({
                    "run_id": run["id"],
                    "title": run["title"],
                    "kind": run["kind"],
                    "ward_name": run["ward_name"],
                    "category": problem[0],
                    "reason": problem[1],
                    "suggestion": suggestion,
                    "no_valid_option": suggestion is None and problem[0] != "late",
                })
        alerts = job_alerts(connection, wards, today, show_tests, now)
    return {
        "date": today.isoformat(),
        "clock": elig.clock_info(),
        "duties": [
            {
                "run_id": run["id"],
                "kind": run["kind"],
                "title": run["title"],
                "street_notes": run["street_notes"],
                "ward_name": run["ward_name"],
                "assignee_name": run["assignee_name"],
                "helper_name": run["helper_name"],
                "registration": run["registration"],
                "time": f"{elig.hhmm(run['start_time'])}–{elig.hhmm(run['end_time'])}" if run["start_time"] else None,
                "status": run["status"],
                "attendance": (
                    "on_duty" if run["checked_in"] and not run["ended"] else "ended" if run["ended"] else _due_state(run, now)
                ),
                "covering": bool(run["original_assignee_id"] and run["original_assignee_id"] != run["assignee_id"]),
            }
            for run in runs
        ],
        "uncovered": problems,
        "cleanup_alerts": alerts,
        "unloads_to_verify": [
            {**row, "created_at": _iso(row["created_at"]), "stream": STREAM_TEXT.get(row["stream"] or "", row["stream"])} for row in unloads
        ],
        "crew": [
            {
                "id": row["id"],
                "name": row["display_name"],
                "designation": row["designation"],
                "role": "driver" if "driver" in row["roles"] else "worker" if "worker" in row["roles"] else (row["roles"] or ["staff"])[0],
                "checked_in_at": _iso(row["checked_in_at"]),
                "on_duty_now": row["ended_at"] is None,
                "ppe_confirmed": row["ppe_confirmed"],
                "helper_present": row["helper_present"],
                "vehicle_ready": row["vehicle_ready"],
                "registration": row["registration"],
            }
            for row in crew
        ],
        "vehicles": [
            {
                "id": row["id"],
                "registration": row["registration"],
                "type": row["vehicle_type"],
                "status": row["status"],
                "driver_name": row["driver_name"],
                "helper_name": row["helper_name"],
                "streams": list(row["waste_streams"] or []),
                "readiness": (
                    "under_repair" if row["status"] != "available"
                    else "not_checked_in" if not row["mustered"]
                    else "not_ready" if row["vehicle_ready"] is False
                    else "no_helper" if row["helper_present"] is False and row["vehicle_type"] in elig.HELPER_TYPES
                    else "ready"
                ),
                "open_issues": int(row["open_issues"]),
            }
            for row in vehicles
        ],
        "unassigned_reports": int(review),
    }


@router.post("/duty-runs/{run_id}/reassign")
def reassign_run(run_id: UUID, body: ReassignBody, user: AuthenticatedUser = Depends(require_manager)) -> dict[str, Any]:
    """Give a run to someone else (or add a helper). Every choice is checked again here; nothing infeasible is saved."""
    now = elig.now_local()
    with _privileged() as connection:
        run = connection.execute(
            """
            select run.*, run.id::text as id, run.helper_id::text as helper_id, run.assignee_id::text as assignee_id,
              duty.record_class, duty.kind, duty.ward_id::text as ward_id, duty.start_time, duty.end_time, vehicle.waste_streams as streams
            from public.duty_runs as run join public.routine_duties as duty on duty.id = run.duty_id
            left join public.fleet_vehicles as vehicle on vehicle.id = run.vehicle_id
            where run.id = %s for update of run
            """,
            (str(run_id),),
        ).fetchone()
        if not run or not _supervises_ward(connection, user, run["ward_id"]):
            raise HTTPException(status_code=404, detail="That duty is not in your wards.")
        if run["status"] == "done":
            raise HTTPException(status_code=409, detail="This duty is already done.")
        role = "worker" if run["kind"] in WORKER_KINDS else "driver"
        person = str(body.assignee_id)
        same = person == run["assignee_id"]
        check = elig.check_person(connection, person, role, run["service_date"], _window(run), now=now, exclude_run=run["id"],
                                  require_present=elig.due_now(run["service_date"], run["start_time"], now))
        if not check.ok:
            raise HTTPException(status_code=422, detail=f"Cannot give this duty to them: {'; '.join(check.problems)}.")
        vehicle_id, helper_id = run["vehicle_id"], run["helper_id"]
        if role == "driver":
            # The run moves to the new driver's own working vehicle (covers a breakdown as well as an absence).
            crew = _crew_vehicle(connection, run, person, run["service_date"], now, set(),
                                 helper_id=str(body.helper_id) if body.helper_id else None)
            if crew is None:
                raise HTTPException(status_code=422, detail="That driver has no working vehicle today.")
            vehicle, vcheck = crew
            if vehicle is None:
                raise HTTPException(status_code=422, detail=f"No valid crew: {'; '.join(vcheck.problems)}.")
            vehicle_id, helper_id = vehicle["id"], vcheck.info.get("helper_id")
        connection.execute(
            """
            update public.duty_runs
            set assignee_id = %s, vehicle_id = %s, helper_id = %s,
                status = case when %s and status = 'in_progress' then status else 'scheduled' end,
                note = null, reassigned_by = %s, updated_at = now(),
                original_assignee_id = coalesce(original_assignee_id, assignee_id)
            where id = %s
            """,
            (person, str(vehicle_id) if vehicle_id else None, helper_id, same, user.id, str(run_id)),
        )
    return {"run_id": str(run_id), "assignee_id": person, "helper_id": helper_id, "status": "scheduled"}


# --------------------------------------------------------------------------- live vehicle position


def _require_sharing_driver(connection, user: AuthenticatedUser) -> dict[str, Any]:
    if "driver" not in user.roles:
        raise HTTPException(status_code=403, detail="Only a driver shares a vehicle location.")
    if not _checked_in(connection, user.id):
        raise HTTPException(status_code=409, detail="Check in for duty before sharing location.")
    vehicle = _vehicle_for_driver(connection, user.id)
    if not vehicle:
        raise HTTPException(status_code=409, detail="No vehicle is assigned to you.")
    if vehicle["status"] != "available":
        raise HTTPException(status_code=409, detail="This vehicle is not available for tracking.")
    return vehicle


@router.get("/driver/tracking")
def tracking_state(user: AuthenticatedUser = Depends(current_user)) -> dict[str, Any]:
    if "driver" not in user.roles:
        raise HTTPException(status_code=403, detail="Only a driver shares a vehicle location.")
    with _privileged() as connection:
        row = connection.execute(
            "select * from public.vehicle_locations where driver_id = %s and sharing", (user.id,)
        ).fetchone()
        checked = _checked_in(connection, user.id)
    return {"sharing": bool(row), "checked_in": checked, "state": _location_state(row)}


@router.post("/driver/tracking")
def set_tracking(body: TrackingBody, user: AuthenticatedUser = Depends(current_user)) -> dict[str, Any]:
    with _privileged() as connection:
        if not body.enabled:
            connection.execute("update public.vehicle_locations set sharing = false where driver_id = %s", (user.id,))
            return {"sharing": False}
        vehicle = _require_sharing_driver(connection, user)
        connection.execute(
            """
            insert into public.vehicle_locations (vehicle_id, driver_id, sharing)
            values (%s, %s, true)
            on conflict (vehicle_id) do update set driver_id = excluded.driver_id, sharing = true
            """,
            (str(vehicle["id"]), user.id),
        )
    return {"sharing": True, "vehicle_id": str(vehicle["id"])}


@router.post("/driver/location")
def post_location(body: LocationBody, user: AuthenticatedUser = Depends(current_user)) -> dict[str, Any]:
    with _privileged() as connection:
        vehicle = _require_sharing_driver(connection, user)
        current = connection.execute(
            "select * from public.vehicle_locations where vehicle_id = %s", (str(vehicle["id"]),)
        ).fetchone()
        if not current or not current["sharing"] or str(current["driver_id"]) != user.id:
            raise HTTPException(status_code=409, detail="Location sharing is off for this vehicle.")
        if current["recorded_at"] is not None:
            age = (datetime.now(timezone.utc) - current["recorded_at"]).total_seconds()
            if age < THROTTLE_SECONDS:
                return {"stored": False, "reason": "throttled"}
        low = body.accuracy_m > 100
        connection.execute(
            """
            update public.vehicle_locations
            set latitude = %s, longitude = %s, accuracy_m = %s, recorded_at = now(),
                low_accuracy = %s, sharing = true,
                geom = ST_SetSRID(ST_MakePoint(%s, %s), 4326)::geography
            where vehicle_id = %s and driver_id = %s and sharing
            """,
            (body.latitude, body.longitude, body.accuracy_m, low, body.longitude, body.latitude, str(vehicle["id"]), user.id),
        )
    return {"stored": True, "low_accuracy": low}


def _can_see_location(connection, user: AuthenticatedUser, row: dict[str, Any]) -> bool:
    if "administrator" in user.roles or str(row["driver_id"]) == user.id:
        return True
    if "supervisor" in user.roles:
        if row.get("home_ward_id") and connection.execute(
            "select 1 from public.supervisor_wards where user_id = %s and ward_id = %s",
            (user.id, str(row["home_ward_id"])),
        ).fetchone():
            return True
        return bool(connection.execute(
            """
            select 1 from public.cleanup_jobs as job
            join public.complaints as complaint on complaint.id = job.complaint_id
            join public.supervisor_wards as link on link.ward_id = complaint.gba_ward_id
            where job.vehicle_id = %s and link.user_id = %s
              and job.status in ('assigned', 'in_progress', 'awaiting_review', 'needs_reassignment')
            """,
            (str(row["vehicle_id"]), user.id),
        ).fetchone())
    return bool(connection.execute(
        """
        select 1 from public.cleanup_jobs
        where vehicle_id = %s and (worker_id = %s or driver_id = %s)
          and status in ('assigned', 'in_progress', 'awaiting_review')
        """,
        (str(row["vehicle_id"]), user.id, user.id),
    ).fetchone())


@router.get("/fleet/locations")
def fleet_locations(user: AuthenticatedUser = Depends(current_user)) -> list[dict[str, Any]]:
    if not user.has("supervisor", "administrator", "driver", "worker"):
        raise HTTPException(status_code=403, detail="This account cannot see vehicle locations.")
    with _privileged() as connection:
        rows = connection.execute(
            """
            select loc.*, vehicle.registration, vehicle.home_ward_id, profile.display_name as driver_name
            from public.vehicle_locations as loc
            join public.fleet_vehicles as vehicle on vehicle.id = loc.vehicle_id
            join public.profiles as profile on profile.id = loc.driver_id
            """
        ).fetchall()
        return [_location_out(row) for row in rows if _can_see_location(connection, user, row)]
