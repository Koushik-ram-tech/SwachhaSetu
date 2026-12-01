# Data provenance

Every operational row carries one provenance value:

- `official_historical` — a figure read from a cited public document, with the reconciliation flag.
- `other_public` — a non-municipal public source, such as OSM or a research dataset.
- `user_submitted` — a citizen report created inside this prototype.
- `supervisor_verified` — a supervisor decision on a user-submitted or synthetic incident.
- `derived_estimate` — a calculation, such as a travel time from an OSM matrix.
- `synthetic_simulation` — attendance, capacity, breakdowns, shifts, and generated complaints.
- `experimental_result` — a solver or model run.

## Rules

1. The Ejipura 2017 extract and the BBMP indexed citywide counts never share a table with simulated availability.
2. A screen that shows workers, vehicles, routes, GPS, or generated complaints shows the word Simulation.
3. 2017 registration numbers stay in the historical table. Simulated vehicles use ids such as `SIM-AT-01`.
4. Scenario files store the random seed, the attendance rule, the capacity assumption, and the team-size assumption. They do not overwrite historical statistics.
5. A missing polygon is stored as `geometry_type = none`. It is not replaced with a hand-drawn official boundary.
6. Waste quantity entered by a citizen is `user_submitted`. The supervisor's quantity is `supervisor_verified`. A detector score is neither a weight nor a quantity.
7. Raw PDFs, OSM caches, and model weights stay in gitignored directories. The audit stores the URL, retrieval date, and checksum when a binary exists.

## What is simulated because no public feed was found

Individual worker identities, shifts, daily attendance, absences, vehicle capacity in kilograms, remaining load, breakdowns, start locations, service minutes, transfer waiting time, facility hours, and newly arriving complaints.

The 20 extracted Ejipura block household counts and auto-tipper identifiers may calibrate how many simulated blocks and vehicles exist. They do not certify that those vehicles operated on any later date.

Stage 3 adds another simulated layer. Collection-task locations on the research grid are `synthetic_simulation`. A label such as `block-01` is a research association with the extracted block code, not a verified point inside a block polygon. The 100 kg demand is assumption `stage3-pilot-1`, not a conversion from household counts. The road graph kind is `synthetic_hand_checked` or `synthetic_research_grid`.

Stage 3.2 uses the manually downloaded BBBike extract at `data/cache/stage3/ejipura.osm`. The file is gitignored. Road geometry and connectivity are OpenStreetMap. Travel time is estimated at 30 km/h unless a way has a plain numeric km/h maxspeed. Nine ways in this extract had such a value. Collection locations, workforce, vehicles, and demand remain simulated. The research extent and the larger downloaded bounds are both kept. OpenStreetMap tiles are still only a background. From `backend`, repeat the import with:

```text
.venv/bin/python -c "from app.stage3.osm_import import graph_from_osm_file; from pathlib import Path; g=graph_from_osm_file(Path('../data/cache/stage3/ejipura.osm')); print(g.kind, len(g.nodes), len(g.edges), g.checksum(), g.meta)"
```

That command does not contact a server. To obtain the file, open https://extract.bbbike.org/, draw the box south 12.9352450, west 77.6174776, north 12.9552450, east 77.6374776, and choose OSM XML. The site asks for an email address. This project did not submit one. Do not download the full India Geofabrik extract for this study box.
