"""Ejipura academic demonstration: a small, fictional team for manual testing (D45).

    cd backend && .venv/bin/python -m app.ops.demo_setup

Safe to run again: every record has a fixed id and is updated in place, never duplicated.
Runs only against a local database. Nothing here is a municipal record:

- People are fictional demonstration identities with realistic names. They are not
  real municipal employees. Their accounts use @demo.swachhasetu.local and are
  classified "demonstration", separate from automated-test and real records.
- Vehicle registrations are "DEMO-…" labels, not number plates.
- Wards, streets and landmarks are real OpenStreetMap features (© OpenStreetMap
  contributors, ODbL; Overpass snapshot of 7 Dec 2026). Mustering points and the transfer
  point are placed at those landmarks for the demonstration only.
- Practices follow published sources: auto-tipper crew of a driver and a helper and
  segregated hand-over at a transfer point (BSWML SOP, 26 Aug 2025, G1); one tractor per
  division for debris (BSWML, 20 Sep 2025, G10); auto-tipper capacity range from BBMP's
  2023-24 Form IV report (F2). Pourakarmika hours are not set by any circular found, so
  the 06:00–14:30 shift is a demonstration choice.
- The dry waste centre used for unloading is an existing OpenStreetMap record.
"""

from __future__ import annotations

import sys
import uuid
from urllib.parse import urlparse

import psycopg
from psycopg.rows import dict_row

from app.ops.routes import ensure_runs
from app.settings import get_settings
from app.workflow.routes import _today

NAMESPACE = uuid.UUID("6f1d2c3a-5b4e-4f60-9a71-8c2d3e4f5a6b")
PASSWORD = "LocalDev-148"
EJIPURA_OSM = 19883295
NGV_OSM = 19883471
DRY_CENTRE_OSM = 166560378
SHIFT = ("06:00", "14:30")
COLLECTION = ("06:30", "13:30")


def uid(key: str) -> str:
    return str(uuid.uuid5(NAMESPACE, key))


# key, display name, email local part, role, designation, employment, home ward, contractor
PEOPLE = [
    ("sup-e", "Lakshmi Narasimhaiah", "lakshmi.narasimhaiah", "supervisor", "ward_inspector", "permanent", "E", None),
    ("sup-n", "Ravi Shankar Gowda", "ravi.gowda", "supervisor", "pourakarmika_supervisor", "permanent", "N", None),
    ("pk-e1", "Manjula Venkatesh", "manjula.venkatesh", "worker", "pourakarmika", "direct_payment", "E", None),
    ("pk-e2", "Shivamma Krishnappa", "shivamma.krishnappa", "worker", "pourakarmika", "direct_payment", "E", None),
    ("pk-e3", "Gowramma Hanumanthaiah", "gowramma.h", "worker", "pourakarmika", "direct_payment", "E", None),
    ("pk-e4", "Muniyamma Ramaiah", "muniyamma.ramaiah", "worker", "pourakarmika", "permanent", "E", None),
    ("pk-n1", "Lakshmamma Chikkanna", "lakshmamma.chikkanna", "worker", "pourakarmika", "direct_payment", "N", None),
    ("pk-n2", "Sarojamma Narayan", "sarojamma.narayan", "worker", "pourakarmika", "direct_payment", "N", None),
    ("pk-n3", "Yellappa Muniswamy", "yellappa.muniswamy", "worker", "pourakarmika", "permanent", "N", None),
    ("hl-e1", "Prakash Shivanna", "prakash.shivanna", "worker", "collection_helper", "contract", "E", "ct-a"),
    ("hl-e2", "Raghavendra Murthy", "raghavendra.murthy", "worker", "collection_helper", "contract", "E", "ct-a"),
    ("hl-n1", "Naveen Kumar S", "naveen.kumar", "worker", "collection_helper", "contract", "N", "ct-a"),
    ("hl-cp", "Manjunath Gowda", "manjunath.gowda", "worker", "collection_helper", "contract", "E", "ct-b"),
    ("dr-e1", "Suresh Babu K", "suresh.babu", "driver", "auto_tipper_driver", "contract", "E", "ct-a"),
    ("dr-e2", "Mohammed Irfan", "mohammed.irfan", "driver", "auto_tipper_driver", "contract", "E", "ct-a"),
    ("dr-n1", "Anand Raju", "anand.raju", "driver", "auto_tipper_driver", "contract", "N", "ct-a"),
    ("dr-sb", "Kiran Kumar M", "kiran.kumar", "driver", "auto_tipper_driver", "contract", "E", "ct-a"),
    ("dr-tr", "Venkatesh Prasad", "venkatesh.prasad", "driver", "tractor_driver", "contract", "E", "ct-b"),
    ("dr-cp", "Syed Imran Pasha", "imran.pasha", "driver", "compactor_driver", "contract", "E", "ct-b"),
    ("cit-1", "Kavitha Rao", "kavitha.rao", "citizen", None, None, None, None),
]

CONTRACTORS = [
    ("ct-a", "Demo Koramangala Collection Services (fictional contractor)", "Door-to-door auto-tipper crews for the Ejipura demonstration."),
    ("ct-b", "Demo South Transport Services (fictional contractor)", "Compactor and tractor crews for the Ejipura demonstration."),
]

AUTO_CAPACITY = "About 1.2–1.5 cubic metres is the published range for auto-tippers (BBMP Form IV 2023-24). Not measured for this demo vehicle."
# key, registration, type, driver, helper, home ward, contractor, streams, capacity note, notes
VEHICLES = [
    ("v-at1", "DEMO-AT-01", "auto_tipper", "dr-e1", "hl-e1", "E", "ct-a", ["wet", "dry", "sanitary"], AUTO_CAPACITY, "Demonstration vehicle."),
    ("v-at2", "DEMO-AT-02", "auto_tipper", "dr-e2", "hl-e2", "E", "ct-a", ["wet", "dry", "sanitary"], AUTO_CAPACITY, "Demonstration vehicle."),
    ("v-at3", "DEMO-AT-03", "auto_tipper", "dr-n1", "hl-n1", "N", "ct-a", ["wet", "dry", "sanitary"], AUTO_CAPACITY, "Demonstration vehicle."),
    ("v-at4", "DEMO-AT-04", "auto_tipper", "dr-sb", None, "E", "ct-a", ["wet", "dry", "sanitary"], AUTO_CAPACITY,
     "Demonstration standby vehicle with no routine route, used to show breakdown cover."),
    ("v-tr1", "DEMO-TR-01", "tractor", "dr-tr", None, "E", "ct-b", ["construction_demolition", "dry"], None,
     "Demonstration tractor for roadside debris and bulky items in both wards (one tractor per division, BSWML 20 Sep 2025)."),
    ("v-cp1", "DEMO-CP-01", "compactor", "dr-cp", "hl-cp", "E", "ct-b", ["wet", "dry"], None,
     "Demonstration compactor for secondary transport from the transfer point."),
]

# key, name, ward, lat, lng, OSM reference
POINTS = [
    ("mp-e1", "Demo muster point near GHS Ejipura", "E", 12.944778, 77.628804, "node 6734571279 (GHS Ejipura)"),
    ("mp-e2", "Demo vehicle muster near KG Playground", "E", 12.949005, 77.620624, "way 613381978 (KG Playground)"),
    ("mp-n1", "Demo muster point near NGV Park", "N", 12.944654, 77.623897, "way 172883350 (NGV Park)"),
]

# key, name, type, streams, lat, lng
FACILITIES = [
    ("fa-tp", "Demo transfer point, 80 Feet Road, Ejipura", "transfer", ["wet", "dry", "sanitary"], 12.951491, 77.621455),
    ("fa-cd", "Demo debris holding point, Ejipura Main Road", "other", ["construction_demolition"], 12.948049, 77.627834),
]

# key, kind, title, ward, streets, person, vehicle, muster point, (start, end), citizen note
DUTIES = [
    ("du-e1", "sweeping", "Ejipura beat 1", "E", "Ejipura Main Road (both stretches)", "pk-e1", None, "mp-e1", SHIFT, None),
    ("du-e2", "sweeping", "Ejipura beat 2", "E", "Pipeline Road and Sri Rama Temple Road", "pk-e2", None, "mp-e1", SHIFT, None),
    ("du-e3", "sweeping", "Ejipura beat 3", "E", "20th B, 20th C, 20D, 20G, 20H and 20 I Cross Roads", "pk-e3", None, "mp-e1", SHIFT, None),
    ("du-e4", "sweeping", "Ejipura beat 4", "E", "21st Cross Road, 21st A Cross, Gundappa Gowda Road and 2nd Cross Road", "pk-e4", None, "mp-e1", SHIFT, None),
    ("du-n1", "sweeping", "NGV beat 1", "N", "National Games Village Road", "pk-n1", None, "mp-n1", SHIFT, None),
    ("du-n2", "sweeping", "NGV beat 2", "N", "3rd to 10th Main Roads (Rajendranagar side)", "pk-n2", None, "mp-n1", SHIFT, None),
    ("du-n3", "sweeping", "NGV beat 3", "N", "Srinivagilu Main Road, 4th and 5th Cross Roads", "pk-n3", None, "mp-n1", SHIFT, None),
    ("du-c1", "collection", "Ejipura door-to-door route A", "E", "Ejipura Main Road, Pipeline Road, Sri Rama Temple Road",
     "dr-e1", "v-at1", "mp-e2", COLLECTION,
     "Demonstration schedule: door-to-door collection from about 6:30 am, wet, dry and sanitary kept separate. Not an official timetable."),
    ("du-c2", "collection", "Ejipura door-to-door route B", "E", "20th–21st Cross Roads, Gundappa Gowda Road and 2nd Cross Road",
     "dr-e2", "v-at2", "mp-e2", COLLECTION, None),
    ("du-c3", "collection", "NGV door-to-door route", "N", "National Games Village Road and 3rd–10th Main Roads",
     "dr-n1", "v-at3", "mp-n1", COLLECTION,
     "Demonstration schedule: door-to-door collection from about 6:30 am, wet, dry and sanitary kept separate. Not an official timetable."),
    ("du-t1", "transfer", "Transfer point to compactor", "E", "Collect segregated loads at the demonstration transfer point on 80 Feet Road",
     "dr-cp", "v-cp1", "mp-e2", ("10:30", "15:00"), None),
    ("du-d1", "collection", "Debris and bulky items, both wards", "E", "Roadside debris and bulky items in Ejipura and National Games Village",
     "dr-tr", "v-tr1", "mp-e2", ("07:00", "11:00"), None),
]


def _local_only(url: str) -> None:
    host = urlparse(url).hostname or ""
    if host not in ("127.0.0.1", "localhost"):
        sys.exit(f"Refusing to write demonstration records to a non-local database ({host or 'unknown host'}).")


def _ensure_user(connection, key: str, name: str, local: str) -> str:
    user_id = uid(f"person:{key}")
    email = f"{local}@demo.swachhasetu.local"
    connection.execute(
        """
        insert into auth.users (instance_id, id, aud, role, email, encrypted_password, email_confirmed_at,
          raw_app_meta_data, raw_user_meta_data, created_at, updated_at, confirmation_token, email_change,
          email_change_token_new, recovery_token)
        values ('00000000-0000-0000-0000-000000000000', %s, 'authenticated', 'authenticated', %s,
          extensions.crypt(%s, extensions.gen_salt('bf')), now(), '{"provider":"email","providers":["email"]}'::jsonb,
          jsonb_build_object('display_name', %s::text), now(), now(), '', '', '', '')
        on conflict (id) do nothing
        """,
        (user_id, email, PASSWORD, name),
    )
    connection.execute(
        """
        insert into auth.identities (id, user_id, identity_data, provider, provider_id, last_sign_in_at, created_at, updated_at)
        values (%s, %s, jsonb_build_object('sub', %s::text, 'email', %s::text), 'email', %s, now(), now(), now())
        on conflict do nothing
        """,
        (user_id, user_id, user_id, email, user_id),
    )
    return user_id


def run() -> dict[str, int]:
    settings = get_settings()
    _local_only(settings.database_url)
    with psycopg.connect(settings.database_url, row_factory=dict_row) as connection:
        wards = {
            code: connection.execute("select id::text from public.gba_wards where osm_id = %s", (osm,)).fetchone()
            for code, osm in (("E", EJIPURA_OSM), ("N", NGV_OSM))
        }
        if not all(wards.values()):
            sys.exit("Import the wards first: .venv/bin/python -m app.ops.import_boundaries")
        ward = {code: row["id"] for code, row in wards.items()}

        for key, name, notes in CONTRACTORS:
            connection.execute(
                """
                insert into public.service_providers (id, name, kind, notes, record_class) values (%s, %s, 'contractor', %s, 'demonstration')
                on conflict (id) do update set name = excluded.name, notes = excluded.notes, active = true, record_class = 'demonstration'
                """,
                (uid(key), name, notes),
            )

        people: dict[str, str] = {}
        for key, name, local, role, designation, employment, home, contractor in PEOPLE:
            person = _ensure_user(connection, key, name, local)
            people[key] = person
            connection.execute(
                "update public.profiles set display_name = %s, record_class = 'demonstration', active = true where id = %s",
                (name, person),
            )
            current = [row["name"] for row in connection.execute(
                "select role.name from public.user_roles as link join public.roles as role on role.id = link.role_id where link.user_id = %s",
                (person,),
            ).fetchall()]
            if current != [role]:
                connection.execute("delete from public.user_roles where user_id = %s", (person,))
                connection.execute(
                    "insert into public.user_roles (user_id, role_id) select %s, id from public.roles where name = %s", (person, role)
                )
            if role != "citizen":
                connection.execute(
                    """
                    insert into public.staff_details (user_id, designation, employment_type, service_provider_id, home_ward_id)
                    values (%s, %s, %s, %s, %s)
                    on conflict (user_id) do update set designation = excluded.designation, employment_type = excluded.employment_type,
                      service_provider_id = excluded.service_provider_id, home_ward_id = excluded.home_ward_id
                    """,
                    (person, designation, employment, uid(contractor) if contractor else None, ward[home]),
                )
            if role == "supervisor":
                connection.execute(
                    "insert into public.supervisor_wards (user_id, ward_id) values (%s, %s) on conflict do nothing", (person, ward[home])
                )

        for key, registration, kind, driver, helper, home, contractor, streams, capacity, notes in VEHICLES:
            connection.execute(
                """
                insert into public.fleet_vehicles (id, registration, vehicle_type, driver_id, helper_id, home_ward_id,
                  service_provider_id, waste_streams, capacity_note, notes, record_class, status)
                values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 'demonstration', 'available')
                on conflict (id) do update set registration = excluded.registration, vehicle_type = excluded.vehicle_type,
                  driver_id = excluded.driver_id, helper_id = excluded.helper_id, home_ward_id = excluded.home_ward_id,
                  service_provider_id = excluded.service_provider_id, waste_streams = excluded.waste_streams,
                  capacity_note = excluded.capacity_note, notes = excluded.notes, record_class = 'demonstration'
                """,
                (uid(key), registration, kind, people[driver], people[helper] if helper else None, ward[home], uid(contractor),
                 streams, capacity, notes),
            )

        for key, name, home, lat, lng, osm in POINTS:
            connection.execute(
                """
                insert into public.mustering_points (id, name, ward_id, latitude, longitude, notes, record_class)
                values (%s, %s, %s, %s, %s, %s, 'demonstration')
                on conflict (id) do update set name = excluded.name, ward_id = excluded.ward_id, latitude = excluded.latitude,
                  longitude = excluded.longitude, notes = excluded.notes, active = true, record_class = 'demonstration'
                """,
                (uid(key), name, ward[home], lat, lng,
                 f"Placed at OpenStreetMap {osm} for the demonstration. Not an official mustering point."),
            )

        for key, name, kind, streams, lat, lng in FACILITIES:
            connection.execute(
                """
                insert into public.facilities_ops (id, name, facility_type, streams, latitude, longitude, verification, record_class)
                values (%s, %s, %s, %s, %s, %s, 'demonstration', 'demonstration')
                on conflict (id) do update set name = excluded.name, facility_type = excluded.facility_type, streams = excluded.streams,
                  latitude = excluded.latitude, longitude = excluded.longitude, active = true, record_class = 'demonstration'
                """,
                (uid(key), name, kind, streams, lat, lng),
            )

        for key, kind, title, home, streets, person, vehicle, point, (start, end), note in DUTIES:
            worker = people[person] if kind == "sweeping" else None
            driver = people[person] if kind != "sweeping" else None
            connection.execute(
                """
                insert into public.routine_duties (id, ward_id, kind, title, street_notes, days, worker_id, driver_id, vehicle_id,
                  citizen_note, start_time, end_time, mustering_point_id, record_class, active)
                values (%s, %s, %s, %s, %s, '1234567', %s, %s, %s, %s, %s, %s, %s, 'demonstration', true)
                on conflict (id) do update set ward_id = excluded.ward_id, kind = excluded.kind, title = excluded.title,
                  street_notes = excluded.street_notes, worker_id = excluded.worker_id, driver_id = excluded.driver_id,
                  vehicle_id = excluded.vehicle_id, citizen_note = excluded.citizen_note, start_time = excluded.start_time,
                  end_time = excluded.end_time, mustering_point_id = excluded.mustering_point_id, record_class = 'demonstration'
                """,
                (uid(key), ward[home], kind, title, streets, worker, driver, uid(vehicle) if vehicle else None, note, start, end, uid(point)),
            )

        dry = connection.execute("select id from public.facilities_ops where osm_id = %s", (DRY_CENTRE_OSM,)).fetchone()
        ensure_runs(connection, _today())
        connection.commit()
    return {
        "people": len(PEOPLE),
        "vehicles": len(VEHICLES),
        "duties": len(DUTIES),
        "mustering_points": len(POINTS),
        "facilities": len(FACILITIES) + (1 if dry else 0),
        "contractors": len(CONTRACTORS),
    }


if __name__ == "__main__":
    result = run()
    print("Ejipura demonstration ready:", ", ".join(f"{value} {key.replace('_', ' ')}" for key, value in result.items()))
    print(f"Sign in with any @demo.swachhasetu.local account below; password {PASSWORD} (local only).")
    for _, name, local, role, designation, *_ in PEOPLE:
        print(f"  {local}@demo.swachhasetu.local  {role:<10} {name}{' · ' + designation.replace('_', ' ') if designation else ''}")
