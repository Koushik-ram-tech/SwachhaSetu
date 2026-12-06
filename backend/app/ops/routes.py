"""Wards, routine duties, unloading, and live vehicle positions."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from app.deps import AuthenticatedUser, current_user, require_admin, require_manager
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
        insert into public.duty_runs (duty_id, service_date, assignee_id, original_assignee_id, vehicle_id)
        select duty.id, %s,
          case when duty.kind = 'sweeping' then coalesce(duty.worker_id, duty.driver_id) else coalesce(duty.driver_id, duty.worker_id) end,
          case when duty.kind = 'sweeping' then coalesce(duty.worker_id, duty.driver_id) else coalesce(duty.driver_id, duty.worker_id) end,
          duty.vehicle_id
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
    ppe_confirmed: bool = False
    helper_present: bool | None = None
    vehicle_ready: bool | None = None
    latitude: float | None = None
    longitude: float | None = None


class UnloadBody(BaseModel):
    facility_id: UUID | None = None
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


@router.get("/muster/today")
def muster_today(user: AuthenticatedUser = Depends(current_user)) -> dict[str, Any]:
    if not user.has("worker", "driver", "supervisor", "administrator"):
        raise HTTPException(status_code=403, detail="This account has no muster.")
    with _privileged() as connection:
        row = connection.execute(
            "select * from public.musters where user_id = %s and service_date = %s",
            (user.id, _today()),
        ).fetchone()
        detail = connection.execute(
            "select designation from public.staff_details where user_id = %s", (user.id,)
        ).fetchone()
        streams = _open_streams(connection, user.id)
        vehicle = _vehicle_for_driver(connection, user.id) if "driver" in user.roles else None
    designation = detail["designation"] if detail else None
    return {
        "vehicle": (
            {"id": str(vehicle["id"]), "registration": vehicle["registration"], "status": vehicle["status"]} if vehicle else None
        ),
        "checked_in": bool(row and row["ended_at"] is None),
        "checked_in_at": _iso(row["checked_in_at"]) if row else None,
        "ppe_confirmed": bool(row and row["ppe_confirmed"]),
        "helper_present": row["helper_present"] if row else None,
        "vehicle_ready": row["vehicle_ready"] if row else None,
        "safety": _safety(designation, streams),
    }


@router.post("/muster/in")
def muster_in(body: MusterIn, user: AuthenticatedUser = Depends(current_user)) -> dict[str, Any]:
    if not user.has("worker", "driver"):
        raise HTTPException(status_code=403, detail="Only a worker or driver checks in here.")
    today = _today()
    with _privileged() as connection:
        vehicle = _vehicle_for_driver(connection, user.id) if "driver" in user.roles else None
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
                (str(vehicle["id"]), user.id, str(vehicle["id"]), today),
            )
        ensure_runs(connection, today)
    return muster_today(user)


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
    if not user.has("worker", "driver"):
        raise HTTPException(status_code=403, detail="This account has no routine duties.")
    with _privileged() as connection:
        ensure_runs(connection)
        rows = connection.execute(
            """
            select run.id::text, run.status, run.note, duty.kind, duty.title, duty.street_notes, duty.start_time, duty.end_time,
              ward.name as ward_name, point.name as mustering_point
            from public.duty_runs as run
            join public.routine_duties as duty on duty.id = run.duty_id
            left join public.gba_wards as ward on ward.id = duty.ward_id
            left join public.mustering_points as point on point.id = duty.mustering_point_id
            where run.service_date = %s and run.assignee_id = %s
            order by duty.kind, duty.title
            """,
            (_today(), user.id),
        ).fetchall()
    return [
        {
            **row,
            "start_time": row["start_time"].strftime("%H:%M") if row["start_time"] else None,
            "end_time": row["end_time"].strftime("%H:%M") if row["end_time"] else None,
        }
        for row in rows
    ]


def _run_for_user(connection, run_id: UUID, user_id: str) -> dict[str, Any]:
    row = connection.execute(
        "select * from public.duty_runs where id = %s and assignee_id = %s",
        (str(run_id), user_id),
    ).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="That duty is not on your list.")
    return row


@router.post("/duties/{run_id}/start")
def start_duty(run_id: UUID, user: AuthenticatedUser = Depends(current_user)) -> dict[str, str]:
    with _privileged() as connection:
        _run_for_user(connection, run_id, user.id)
        if not _checked_in(connection, user.id):
            raise HTTPException(status_code=409, detail="Check in for duty first.")
        connection.execute(
            "update public.duty_runs set status = 'in_progress' where id = %s and status = 'scheduled'",
            (str(run_id),),
        )
    return {"status": "in_progress"}


@router.post("/duties/{run_id}/complete")
def complete_duty(run_id: UUID, user: AuthenticatedUser = Depends(current_user)) -> dict[str, str]:
    with _privileged() as connection:
        row = _run_for_user(connection, run_id, user.id)
        if row["status"] == "blocked":
            raise HTTPException(status_code=409, detail="This duty was handed back.")
        if not _checked_in(connection, user.id):
            raise HTTPException(status_code=409, detail="Check in for duty first.")
        connection.execute("update public.duty_runs set status = 'done', updated_at = now() where id = %s", (str(run_id),))
    return {"status": "done"}


@router.post("/duties/{run_id}/cannot")
def cannot_duty(run_id: UUID, body: NoteBody, user: AuthenticatedUser = Depends(current_user)) -> dict[str, str]:
    with _privileged() as connection:
        _run_for_user(connection, run_id, user.id)
        connection.execute(
            "update public.duty_runs set status = 'blocked', note = %s where id = %s",
            (body.note.strip(), str(run_id)),
        )
    return {"status": "blocked"}


# --------------------------------------------------------------------------- unloading and supervisor day


@router.post("/jobs/{job_id}/unload")
def unload(job_id: UUID, body: UnloadBody, user: AuthenticatedUser = Depends(current_user)) -> dict[str, Any]:
    note = (body.note or "").strip() or None
    if body.facility_id is None and (note is None or len(note) < 3):
        raise HTTPException(status_code=422, detail="Choose a facility or write where the waste was handed over.")
    with _privileged() as connection:
        job = connection.execute("select * from public.cleanup_jobs where id = %s", (str(job_id),)).fetchone()
        if not job or str(job["driver_id"]) != user.id:
            raise HTTPException(status_code=404, detail="That pickup is not on your route.")
        if job["pickup_status"] != "collected":
            raise HTTPException(status_code=409, detail="Confirm collection before recording unloading.")
        facility = None
        if body.facility_id:
            facility = connection.execute(
                "select * from public.facilities_ops where id = %s", (str(body.facility_id),)
            ).fetchone()
            if not facility:
                raise HTTPException(status_code=422, detail="That facility is not on the list.")
            streams = list(facility["streams"] or [])
            if job["waste_stream"] and streams and job["waste_stream"] not in streams:
                raise HTTPException(status_code=422, detail="That facility does not take this kind of waste.")
        connection.execute(
            """
            insert into public.unloadings (job_id, vehicle_id, facility_id, stream, weight_kg, note, created_by)
            values (%s, %s, %s, %s, %s, %s, %s)
            on conflict (job_id) do update set
              facility_id = excluded.facility_id, note = excluded.note, weight_kg = excluded.weight_kg, created_at = now()
            """,
            (
                str(job_id),
                str(job["vehicle_id"]) if job["vehicle_id"] else None,
                str(body.facility_id) if body.facility_id else None,
                job["waste_stream"],
                body.weight_kg,
                note,
                user.id,
            ),
        )
    return {"unloaded": True}


WORKER_KINDS = {"sweeping"}


def _scope_wards(connection, user: AuthenticatedUser) -> list[str] | None:
    if "administrator" in user.roles:
        return None
    return [row["ward_id"] for row in connection.execute(
        "select ward_id::text from public.supervisor_wards where user_id = %s", (user.id,)
    ).fetchall()]


def _replacement(connection, run: dict[str, Any], today, exclude: set[str]) -> dict[str, Any] | None:
    """Suggest a checked-in person for an uncovered duty: right role, same ward, least work left.

    A driver only qualifies with an available vehicle that was not reported unready at muster.
    """
    role = "worker" if run["kind"] in WORKER_KINDS else "driver"
    rows = connection.execute(
        """
        select profile.id::text, profile.display_name, detail.designation, detail.home_ward_id::text as home_ward_id,
          muster.vehicle_ready,
          (select vehicle.registration from public.fleet_vehicles as vehicle
            where vehicle.driver_id = profile.id and vehicle.status = 'available' limit 1) as registration,
          (select vehicle.waste_streams from public.fleet_vehicles as vehicle
            where vehicle.driver_id = profile.id and vehicle.status = 'available' limit 1) as streams,
          (select count(*) from public.duty_runs as other
            where other.assignee_id = profile.id and other.service_date = %s and other.status in ('scheduled', 'in_progress')) as left_today,
          (select count(*) from public.cleanup_jobs as job
            where (job.worker_id = profile.id or job.driver_id = profile.id) and job.status in ('assigned', 'in_progress')) as open_jobs
        from public.profiles as profile
        join public.user_roles as link on link.user_id = profile.id
        join public.roles as role on role.id = link.role_id
        join public.musters as muster on muster.user_id = profile.id and muster.service_date = %s and muster.ended_at is null
        left join public.staff_details as detail on detail.user_id = profile.id
        where role.name = %s and profile.active and profile.on_duty
        """,
        (today, today, role),
    ).fetchall()
    wanted = {"sweeping": "pourakarmika", "collection": "auto_tipper_driver", "transfer": "compactor_driver"}.get(run["kind"])
    best = None
    needed = set(run.get("streams") or [])
    for person in rows:
        if person["id"] in exclude:
            continue
        if role == "driver":
            carried = set(person["streams"] or [])
            if not person["registration"] or person["vehicle_ready"] is False or (needed and carried and not needed <= carried):
                continue
        key = (
            0 if run["ward_id"] and person["home_ward_id"] == run["ward_id"] else 1,
            0 if person["designation"] in (None, wanted) else 1,
            int(person["left_today"]) + int(person["open_jobs"]),
        )
        if best is None or key < best[0]:
            best = (key, person)
    if best is None:
        return None
    person = best[1]
    parts = ["checked in"]
    if run["ward_id"] and person["home_ward_id"] == run["ward_id"]:
        parts.append("same ward")
    if role == "driver":
        parts.append(f"vehicle {person['registration']} ready")
    parts.append(f"{int(person['left_today'])} routine and {int(person['open_jobs'])} extra jobs left")
    return {
        "id": person["id"],
        "name": person["display_name"],
        "registration": person["registration"] if role == "driver" else None,
        "reason": ", ".join(parts).capitalize() + ".",
    }


def load_day_runs(connection, wards: list[str] | None, day) -> list[dict[str, Any]]:
    """Today's duty runs in the given wards (None = all), with check-in and vehicle state."""
    in_scope = "true" if wards is None else "(duty.ward_id is null or duty.ward_id = any(%(wards)s::uuid[]))"
    return connection.execute(
            f"""
            select run.id::text, run.status, run.note, run.assignee_id::text as assignee_id,
              run.original_assignee_id::text as original_assignee_id, duty.record_class,
              duty.start_time, duty.end_time,
              duty.kind, duty.title, duty.street_notes, duty.ward_id::text as ward_id, ward.name as ward_name,
              profile.display_name as assignee_name,
              vehicle.registration, vehicle.status as vehicle_status, vehicle.waste_streams as streams,
              muster.id is not null as checked_in, muster.ended_at is not null as ended, muster.vehicle_ready
            from public.duty_runs as run
            join public.routine_duties as duty on duty.id = run.duty_id
            left join public.gba_wards as ward on ward.id = duty.ward_id
            left join public.profiles as profile on profile.id = run.assignee_id
            left join public.fleet_vehicles as vehicle on vehicle.id = run.vehicle_id
            left join public.musters as muster on muster.user_id = run.assignee_id and muster.service_date = run.service_date
            where run.service_date = %(today)s and {in_scope}
            order by duty.kind, duty.title
            """,
            {"today": day, "wards": wards or []},
        ).fetchall()


def run_problem(run: dict[str, Any]) -> tuple[str, str] | None:
    """Why a run is not covered: (category, plain reason), or None when it is fine."""
    absent = run["status"] == "scheduled" and (not run["checked_in"] or run["ended"])
    broken = run["status"] in ("scheduled", "in_progress") and run["kind"] not in WORKER_KINDS and bool(run["registration"]) and (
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
    if absent:
        return "absence", f"{run['assignee_name']} has not checked in"
    return None


@router.get("/supervisor/day")
def supervisor_day(user: AuthenticatedUser = Depends(require_manager)) -> dict[str, Any]:
    today = _today()
    with _privileged() as connection:
        ensure_runs(connection, today)
        wards = _scope_wards(connection, user)
        params = {"today": today, "wards": wards or []}
        runs = load_day_runs(connection, wards, today)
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
            where muster.service_date = %(today)s and {crew_scope}
            order by profile.display_name
            """,
            params,
        ).fetchall()
        vehicle_scope = "true" if wards is None else "(vehicle.home_ward_id is null or vehicle.home_ward_id = any(%(wards)s::uuid[]))"
        vehicles = connection.execute(
            f"""
            select vehicle.id::text, vehicle.registration, vehicle.vehicle_type, vehicle.status, profile.display_name as driver_name,
              muster.vehicle_ready, muster.helper_present, muster.id is not null as mustered,
              (select count(*) from public.vehicle_issues as issue where issue.vehicle_id = vehicle.id and issue.status = 'open') as open_issues
            from public.fleet_vehicles as vehicle
            left join public.profiles as profile on profile.id = vehicle.driver_id
            left join public.musters as muster on muster.user_id = vehicle.driver_id and muster.service_date = %(today)s
            where vehicle.status <> 'retired' and {vehicle_scope}
            order by vehicle.registration
            """,
            params,
        ).fetchall()
        review = connection.execute(
            """
            select count(*) as n from public.complaints as complaint
            where complaint.location_match in ('unmatched', 'ambiguous')
              and complaint.status in ('submitted', 'under_review', 'needs_clarification')
              and (%(admin)s or exists (select 1 from public.profiles where id = %(uid)s and reviews_unassigned))
            """,
            {"admin": wards is None, "uid": user.id},
        ).fetchone()["n"]
        problems = []
        for run in runs:
            problem = run_problem(run)
            if problem:
                reason = problem[1]
                problems.append({
                    "run_id": run["id"],
                    "title": run["title"],
                    "kind": run["kind"],
                    "ward_name": run["ward_name"],
                    "reason": reason,
                    "suggestion": _replacement(connection, run, today, {run["assignee_id"]} if run["assignee_id"] else set()),
                })
    return {
        "date": today.isoformat(),
        "duties": [
            {
                "run_id": run["id"],
                "kind": run["kind"],
                "title": run["title"],
                "street_notes": run["street_notes"],
                "ward_name": run["ward_name"],
                "assignee_name": run["assignee_name"],
                "registration": run["registration"],
                "status": run["status"],
                "covering": bool(run["original_assignee_id"] and run["original_assignee_id"] != run["assignee_id"]),
            }
            for run in runs
        ],
        "uncovered": problems,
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
                "readiness": (
                    "under_repair" if row["status"] != "available"
                    else "not_checked_in" if not row["mustered"]
                    else "not_ready" if row["vehicle_ready"] is False
                    else "no_helper" if row["helper_present"] is False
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
    with _privileged() as connection:
        run = connection.execute(
            """
            select run.*, duty.kind, duty.ward_id::text as ward_id
            from public.duty_runs as run join public.routine_duties as duty on duty.id = run.duty_id
            where run.id = %s for update of run
            """,
            (str(run_id),),
        ).fetchone()
        if not run or not _supervises_ward(connection, user, run["ward_id"]):
            raise HTTPException(status_code=404, detail="That duty is not in your wards.")
        if run["status"] == "done":
            raise HTTPException(status_code=409, detail="This duty is already done.")
        role = "worker" if run["kind"] in WORKER_KINDS else "driver"
        person = connection.execute(
            """
            select profile.id from public.profiles as profile
            join public.user_roles as link on link.user_id = profile.id
            join public.roles as role on role.id = link.role_id
            where profile.id = %s and role.name = %s and profile.active
            """,
            (str(body.assignee_id), role),
        ).fetchone()
        if not person:
            raise HTTPException(status_code=422, detail=f"Choose an active {role} for this duty.")
        vehicle_id = run["vehicle_id"]
        if role == "driver":
            # The run moves to the new driver's own working vehicle (covers a breakdown as well as an absence).
            vehicle = connection.execute(
                "select id from public.fleet_vehicles where driver_id = %s and status = 'available' limit 1",
                (str(body.assignee_id),),
            ).fetchone()
            if not vehicle:
                raise HTTPException(status_code=422, detail="That driver has no working vehicle today.")
            vehicle_id = vehicle["id"]
        connection.execute(
            """
            update public.duty_runs
            set assignee_id = %s, vehicle_id = %s, status = 'scheduled', note = null, reassigned_by = %s, updated_at = now(),
                original_assignee_id = coalesce(original_assignee_id, assignee_id)
            where id = %s
            """,
            (str(body.assignee_id), str(vehicle_id) if vehicle_id else None, user.id, str(run_id)),
        )
    return {"run_id": str(run_id), "assignee_id": str(body.assignee_id), "status": "scheduled"}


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
