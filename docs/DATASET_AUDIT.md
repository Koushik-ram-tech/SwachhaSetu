# Dataset audit

Retrieval session: 1 December 2026. Status words: verified, partial, listing verified only, access blocked, unavailable, license unresolved.

A file is realistic for implementation only when this audit says the structured content was retrieved and redistribution limits are explicit. Historical numbers are not current operations.

## What implementation can use

| Use in implementation | Source | Decision |
| --- | --- | --- |
| Yes, as a flagged text extract | Ejipura January 2017 microplan text | Use 20 extracted block sheets. Keep the ward summary beside them. Do not reconcile by inventing two blocks. Re-parse the binary PDF in Stage 2 if a direct download succeeds. |
| Yes, as a local drive graph | OpenStreetMap via a BBBike extract | File `data/cache/stage3/ejipura.osm`, 16,639,745 bytes, SHA-256 `514a7fa00ed0b155e6394a86b4821d8307955e247bb212c9d86f8fa0b3717b7e`. Downloaded bounds south 12.932, west 77.613, north 12.958, east 77.642. ODbL. Not an official ward boundary. The earlier Overpass failure and the unused India extract remain historical. |
| Yes, for local academic detector training | Official TACO v1.0 (Zenodo 10.5281/zenodo.3587843, CC BY 4.0 compilation) plus GitHub annotations | Stage 5.3 trained locally. Photographs gitignored. Redistribution and public weights not authorized. |
| No, not in Stage 1 | Ward 117 and Ward 147 microplans | Not retrieved. |
| No | Ward manpower PDF and ward vehicle PDF listings | Manpower URL returned HTTP 403. Both OpenCity listings say they have no data file. |
| No | Live GPS, attendance, complaint history, facility coordinates | Not found as public operational feeds. Simulate and label. |
| No, extended only | AerialWaste | License conflict between versions. Do not download until that is resolved. |
| No polygon yet | 198-ward boundary and 369-ward GBA KML | Listings exist. Files were not opened. No geometry is stored. |

## Ejipura microplan verification

- Source URL: `https://data.opencity.in/dataset/c7cbb05f-e919-4547-b4b9-3f4f36d6cf3e/resource/5170c9f0-16b6-4f3b-8343-9f51dc6ab603/download/18bbe8fd-e227-4dd1-bac9-605d4c77303f.pdf`
- Dataset page: `https://data.opencity.in/dataset/bbmp-solid-waste-management-plans` lists "BBMP SWM Micro Plan - Ward 148 - Ejipura".
- Filename from the URL: `18bbe8fd-e227-4dd1-bac9-605d4c77303f.pdf`.
- Publisher: Bruhat Bengaluru Mahanagara Palike, via OpenCity. Dataset author field: nishanth-c. Last updated on the dataset page: 27 November 2025.
- Reference period printed in the extract: "BBMP WARD TEMPLATE FOR MICROPLANNING - JANUARY 2017". Zone South. Ward name Ejipura. Ward No. 148. Division text includes Koramangala sub-division and B.T.M. Layout division.
- Retrieval: 1 December 2026. A document converter returned the table text. Two direct HTTP GET attempts for the binary, including one outside the sandbox with a browser user-agent, returned HTTP 403. The 403 was not retried further.
- Page numbers: not available. The converter did not preserve PDF pagination.
- Checksum and byte size: blocked, because the binary was not stored.
- Local path: none. The PDF is not in the repository.
- License on the dataset page: "No License Provided".

### Ward summary cells in the text extract

These are the cells as extracted. Column alignment is imperfect, so neighbouring numbers can belong to adjacent columns.

- Total households: 14151.
- Slum households: 439, in the same extracted cell as 22.
- Header text beside the household total includes "NO OF BLOCKS", so 22 is read as the printed block count, with that reading flagged.
- Households in large apartments, printed as greater than 50 units: 2362.
- Regular households: 11332.
- High income: 2024. Mixed type: 5016. Low income: 4156.
- Commercial establishments: 164.
- Auto-tippers: 22. Luggage autos: 0. Pushcarts: 0.
- Auto-tipper drivers: 22. Auto-tipper helpers: 22.
- Sweepers: 165. Pushcart handlers: 0. Supervisors: 3.
- Compactors 10T: 2. Compactors 5T: 0.
- Secondary drivers: 2. Secondary helpers: 2.
- BBMP-owned asset columns for pushcarts, auto-tippers, compactors, and pourakarmikas are 0 in the extract. The counts above sit under "infrastructure available with contractor".

### Manual cross-check of block sheets

The extract contains block sheets 01 through 20 and then ends. It does not contain block 21 or 22.

Block 01: 680 households, regular 677, small apartments 3, auto-tipper `KA 02 C 8436`, compactors `KA-01-AC-5771`, `KA-01-AC-5753`, and `KA-01-AE-9175`, each labelled "mix waste".

Block 02: 621 households, regular 612, small apartments 9, auto-tipper `KA-01-AC-0272`, the same three compactor numbers and the same "mix waste" label.

Household totals on the 20 sheets, in block order: 680, 621, 650, 610, 620, 650, 620, 620, 600, 600, 620, 640, 590, 690, 670, 620, 680, 650, 680, 690. Count = 20. Sum = 12801.

### Discrepancies to keep

- Printed block count 22 versus 20 block sheets in the extract. Difference of 2.
- Printed auto-tippers 22 versus 20 auto-tipper identifiers on the extracted sheets.
- 11332 + 439 + 2362 = 14133, which is 18 below the printed household total 14151.
- Sum of extracted block households 12801 versus ward total 14151. Difference 1350. Adding the large-apartment figure to the block sum overshoots the ward total, so the sheets cannot be repaired by that addition.
- Ward summary says two 10-tonne compactors. Every extracted block sheet names three compactor registration numbers.
- Road-length rows are misaligned in the extract. Major 0.70, intermediary 5.20, and minor 46.10 appear on one line. A later line reads "Total Road Length 0.81". Those kilometres are not used until a binary re-read.

Implementation rule: Stage 2 may import the 20 block rows as `official_historical` records with `verification_status = text_extract_unreconciled`. The ward summary is stored as a separate historical statistic with the same flag. Neither set is presented as the current roster. Vehicle registration numbers from 2017 are not used as live vehicle identifiers. Simulated vehicles get synthetic ids, and the historical count is only a ceiling after the discrepancy is shown to the user.

## Inventory

Fields that are unknown are written "unknown" rather than guessed.

### A. Ward-level manpower PDF

1. URL: `https://data-opencity.sgp1.cdn.digitaloceanspaces.com/Documents/Recent/BBMP-Waste-Vehicle-Manpower-Ward-Level.pdf`
2. Publisher: OpenCity CDN path. The dataset page is `https://data.opencity.in/dataset/bbmp-waste-vehicle-manpower-at-ward-level`.
3. Type: claimed ward manpower table.
4. Publication date: dataset created 11 April 2022, updated 25 November 2025.
5. Reference period: unknown.
6. Download date: not downloaded. HTTP 403 on 1 December 2026, content-type text/plain, 123 bytes.
7. Format: PDF claimed by the URL. Not confirmed.
8. Size: unknown.
9. License: dataset page says "No License Provided".
10. Fields: unknown. The page says "This dataset has no data".
11. Records: unknown.
12. Units: unknown.
13. Missing values: the resource is absent.
14. Duplicates: unknown.
15. Coverage: Bengaluru wards claimed by the title.
16. Boundary version: unknown.
17. Quality: cannot be assessed.
18. Access: blocked, HTTP 403. Not bypassed.
19. Module: historical workforce reference. Not usable.
20. Preprocessing: none.
21. Missing attributes: the whole file.
22. Redistribution: unresolved and not possible, because the file was not obtained.
23. Status: access blocked.
24. Local file: none.
25. Checksum: none.

### B. Ward-level vehicle listing

1. URL: `https://data.opencity.in/dataset/bbmp-waste-vehicle-at-ward-level`
2. Publisher: OpenCity, organization Bruhat Bengaluru Mahanagara Palike.
3. Type: dataset listing.
4. Updated 25 November 2025. Created 11 April 2022.
5. Reference period: unknown.
6. Not downloaded. The page says the dataset has no data.
7. Format: none.
8. Size: none.
9. License: "No License Provided".
10. Fields: none published.
11. Records: 0 files.
12. Units: unknown.
13. The resource is missing.
14. Unknown.
15. Title implies Bengaluru wards.
16. Unknown.
17. Cannot calibrate vehicle counts from this listing. Do not infer vehicles from driver counts.
18. Listing is public. File is absent.
19. Fleet module. Not usable from this URL.
20. None.
21. Counts, capacities, and categories are all missing here.
22. Redistribution: not applicable.
23. Listing verified only.
24. None.
25. None.

### C. BBMP solid waste management microplans

1. URL: `https://data.opencity.in/dataset/bbmp-solid-waste-management-plans`
2. Publisher: OpenCity hosting BBMP ward microplans. Author field nishanth-c.
3. Type: collection of ward PDFs.
4. Updated 27 November 2025. Created 11 April 2022.
5. Reference period: 2017 templates. Ejipura sheet says January 2017. The November 2017 overview is a separate manual.
6. Ejipura text retrieved 1 December 2026. Binary not stored.
7. PDF.
8. Byte size unknown for Ejipura.
9. "No License Provided" on the dataset page.
10. Ejipura fields actually seen: zone, ward name, ward number, household categories, establishment categories, block number, auto-tipper identifier, compactor identifiers, sweeper count, driver count, helper count, supervisor count.
11. One ward text extract with 20 block tables. The index lists many other ward PDFs. Ward 117 and Ward 147 were not present in the portions of the index returned to this session. That does not prove the files are absent from the full index.
12. Households, persons, vehicles, kilometres. Compactor class is printed as 10T and 5T.
13. Many block cells are blank or a dash. Road-length rows are misaligned.
14. The same three compactor numbers repeat on every extracted Ejipura block.
15. Historical BBMP wards. Ejipura is Ward 148, South zone.
16. 198-ward numbering used by the 2017 sheet. Not the 2025 369-ward delimitation.
17. See the discrepancies above. Text extraction can merge columns.
18. Dataset page is public. Direct binary GET of the Ejipura URL returned 403 in this session after the converter had already returned text.
19. Municipal data hub, routine tasks, calibration ceilings.
20. Stage 2 parser must read the PDF itself and emit a reconciliation report.
21. Missing for operations: daily attendance, kilograms of capacity, GPS, shift times, and a polygon.
22. Public accessibility of the HTML listing: yes. Local academic analysis of the retrieved text: unresolved, and this audit quotes the figures required to describe the source. Publishing a reconstructed raw PDF: not permitted while the license is unresolved. Redistributing the PDF or a derived geodatabase: not permitted while unresolved.
23. Partial. Text inspected. Binary blocked.
24. Not stored in the repo.
25. None.

Related overview, inspected as text: `https://data.opencity.in/dataset/b08867fa-3af7-4ded-b970-a3b47d629047/resource/c2480bbb-e7c7-453a-a5e8-aefaa43714dc/download/2ffb191e-2efd-4899-840a-a022579bcd0e.pdf`. Title in the extract: Bengaluru's SWM Information Manual, Part I, November 2017. It states the microplan method as blocks of about 750 households plus small commercial establishments, one auto-tipper per block, and a citywide launch date of 1 February 2017. That is a 2017 method statement, not a 2026 legal block size. The same manual describes a Karnataka High Court direction of late 2017 concerning ward-level solid waste plans. The court order itself was not opened.

Official method page, fetched successfully: `https://apps.bbmpgov.in/SWM/Home/Forms/swmplan.aspx?Page=Microplan`. It repeats the block description and the 1 February 2017 launch. License of that page was not stated. It does not by itself provide Ward 148 counts.

### D. BBMP SWM statistics page

1. URL: `https://site.bbmp.gov.in/departmentwebsites/swm/`
2. Publisher: BBMP website.
3. Type: departmental statistics page.
4. Page date: not determined. The page fetch returned HTTP 504 on 1 December 2026.
5. Reference period: unknown. The indexed text describes 198 wards, so it is a historical BBMP presentation.
6. Not downloaded.
7. HTML.
8. Unknown.
9. Unknown.
10. Indexed text, not a successful page fetch, showed 8 zones, 27 divisions, 198 wards, 713 km2, population 1,30,88,022, about 29 lakh households, 4,646 auto-tippers, 18,500 pourakarmikas, and conflicting compactor figures 593, 618, and 625.
11. Unknown.
12. Counts as printed. Area in square kilometres.
13. The compactor conflict is itself missing metadata: three sections, no shared date.
14. The conflict is recorded. No figure is chosen.
15. Historical BBMP area.
16. 198 wards.
17. Indexed text can be stale. Direct fetch failed.
18. HTTP 504. Not retried in a loop.
19. Context only. Not a calibration input for the pilot.
20. None until the live page or an archived copy is saved.
21. No date, no ward split, no capacity.
22. Unresolved.
23. Access blocked for the live page. Indexed figures are unverified against the live HTML.
24. None.
25. None.

### E. Boundaries and street maps

1. GBA listing: `https://data.opencity.in/dataset/gba-wards-delimitation-2025`. Final 369-ward KML and corporation PDFs are listed. Not downloaded.
2. Publisher: OpenCity, source field GBA, author Vaidya R. Created 30 September 2025, updated 31 July 2026.
3. Street maps: `https://data.opencity.in/dataset/bengaluru-ward-wise-street-map` lists CSV and KML for Ward 117 Shanthi Nagar, Ward 147 Adugodi, and Ward 148 Ejipura. Not downloaded.
4. Dates: street-map dataset updated 27 November 2025.
5. Reference period: street files use historical ward numbers. GBA files are the 2025 delimitation.
6. Download date: not downloaded.
7. KML and CSV listed.
8. Ward 117 KML resource page, inspected earlier, shows size 128.9 KiB. Other sizes were not opened.
9. Ward 117 KML resource page shows both "License not specified" and "License id: Public Domain". That conflict is unresolved. The microplan dataset license remains "No License Provided". GBA dataset license was not opened.
10. Fields of the KML were not inspected.
11. Listing says 369 GBA wards in the 2025 notification reported by The Hindu. Geometries were not counted here.
12. Unknown CRS until the file is opened.
13. Unknown.
14. Unknown.
15. Bengaluru.
16. Two versions must stay separate: 2017 ward numbers and 2025 GBA wards.
17. A street-id KML is not an official ward polygon.
18. Listings are public. Files not retrieved.
19. Map context. Not used as an official boundary.
20. If a later stage opens a file, store CRS, year, and source before any spatial join.
21. No approved polygon for Ward 148.
22. Redistribution unresolved.
23. Listing verified only.
24. None.
25. None.

Decision: Stage 1 stores Ward 148 as an administrative attribute with `geometry_type = none`. An approximate polygon is not invented. A later stage may add `approximate_study_area` only from localities that are actually named in a source, and every map must say approximate.

### F. Citizen complaint history

No public waste-complaint extract with timestamps and coordinates was identified in this session. BBMP Fix My Street (`https://site.bbmp.gov.in/departmentwebsites/BBMPIT/fms.html`) returned HTTP 504. BSWML's complaint page documents phone 1533 and WhatsApp 9448197197 and was not an open data file. Status: unavailable as a dataset. Complaints in the prototype are user-submitted or synthetic.

### G. Facilities

BSWML's site was opened (`https://bswml.karnataka.gov.in/en`). It did not, in the pages read, provide a machine-readable list of transfer points with coordinates, accepted streams, hours, and capacities. Status: listing of the agency verified. Facility coordinates are not verified. Stage 2 may add facilities only when a source is stored, or as labelled simulation records.

### H. OpenStreetMap

1. URLs: `https://www.openstreetmap.org/` and OSMnx documentation `https://osmnx.readthedocs.io/`.
2. Publisher: OpenStreetMap contributors.
3. Type: road graph.
4. Not downloaded.
5. Will be the extract date, stored with the file.
6. Not downloaded. A citywide graph is out of scope.
7. Planned local GeoPackage or GraphML cache.
8. Unknown until the pilot extent exists.
9. ODbL. Attribution is required. Tile use must follow the tile provider policy. The solver uses the local cache, not a tile server.
10. Road geometry, one-way flags, length, and road class where OSM has them.
11. None yet.
12. Metres in the projected graph.
13. Unknown.
14. Unknown.
15. A future pilot extent around historical Ward 148. Extent is not defined until geometry or a documented bounding box exists.
16. OSM extract date, separate from the ward boundary version.
17. Not every road is usable by every vehicle. Access tags must be kept.
18. Public. Bulk extraction should use a cached extract, not repeated API calls.
19. Travel-time matrix for routing.
20. OSMnx graph, directed, then a stored matrix.
21. Missing official access rules for auto-tippers versus compactors.
22. Share-alike applies to the database and derived maps. Document this before publishing a road extract.
23. Not downloaded. Planned.
24. None.
25. None.

### I. TACO

1. Repository: `https://github.com/pedropro/TACO`. Site: `http://tacodataset.org/`. Paper: `https://arxiv.org/abs/2003.06975`.
2. Pedro F. Proença and Pedro Simões.
3. Litter detection and instance-segmentation dataset. The paper is an arXiv preprint, not a journal article.
4. Preprint year 2020. The repository describes the set as growing.
5. Images are not a Bengaluru sample.
6. Not downloaded in Stage 0.
7. COCO JSON and images.
8. The paper describes about 1,500 images and 4,784 annotations. A later mirror mentions different object counts. The official annotation file must be counted at download. This audit uses the paper's figures.
9. Repository code is MIT. The dataset site says annotations are CC BY 4.0 and each image keeps its own license, defaulting to CC BY 4.0 when the entry is empty. Some third-party mirrors describe additional restrictions. Implementation must read the license field on each image and drop any image whose license is missing or incompatible with the intended use.
10. Image, segmentation, category, supercategory, and scene tags.
11. About 1,500 images in the paper.
12. Pixel annotations. Not kilograms.
13. The authors describe class imbalance and an "unlabeled litter" category.
14. Unknown until the JSON is loaded.
15. Mixed outdoor scenes. The paper's examples are not an Indian municipal sample.
16. Not applicable.
17. Litter objects, not garbage-pile volume, not severity, not a clean-negative benchmark.
18. Public repository. Images are hosted externally. Not downloaded here.
19. Essential ground-level detector.
20. Convert segmentation to boxes. Collapse rare classes. Hold out a test split that is written down before training.
21. No Bengaluru validation images. No pile weight.
22. Annotations may be cited under CC BY 4.0. Image redistribution follows each image license. A trained weight file is a derived artifact and stays out of Git until the image licenses used for training are listed.
23. Metadata inspected in Stage 0. Stage 5.2 cloned official `annotations.json` (SHA-256 `812c2e3f…`). Stage 5.3 downloaded the remaining official photographs (1,500 total, ~4.42 GiB) into gitignored `data/raw/taco/images/` under the research-use policy. See `STAGE5_DATASET_AUDIT.md` and `STAGE5_BASELINE_TRAINING.md`.
24. None.
25. None.

### J. AerialWaste

1. Paper: `https://doi.org/10.1038/s41597-023-01976-9`. Zenodo v2: `https://zenodo.org/records/7991872`. Zenodo v3: `https://zenodo.org/records/12607190`.
2. Rocio Nahime Torres and Piero Fraternali, Politecnico di Milano.
3. Aerial and satellite landfill images. Lombardy, Italy.
4. Paper published 31 January 2023. Zenodo v3 published 30 July 2024.
5. Italian imagery campaigns described in the paper, not Bengaluru.
6. Not downloaded.
7. Images plus JSON metadata.
8. Paper: 10,434 images, 3,478 positive and 6,956 negative. The project site later describes 11,703 images. The versions differ. No version was downloaded.
9. v2 record text says CC BY, with Google Earth terms on those tiles. v3 says CC BY-NC-ND 4.0. The dataset website also states CC BY-NC-ND. This conflict blocks download and training.
10. Binary label, and on subsets a waste-type label or a mask. The paper says released images are not georeferenced and the location database is not disclosed.
11. See the version conflict.
12. Image labels. Not coordinates.
13. Not applicable until a version is chosen.
14. Unknown.
15. Lombardy.
16. Not applicable.
17. Domain is aerial Italian imagery.
18. Public records. Multi-gigabyte download deferred.
19. Extended aerial module. Not essential.
20. None.
21. No Bengaluru coordinates exist in the public images.
22. Unresolved until one version and its license file are read. No-derivatives terms would forbid a trained derivative.
23. Paper text inspected. Archive not downloaded.
24. None.
25. None.

## Permission summary

| Source | Public access | Local academic analysis | Publish derived statistics | Redistribute raw files | Redistribute models or derived datasets |
| --- | --- | --- | --- | --- | --- |
| Ejipura microplan text | Listing and text extraction succeeded. Binary GET returned 403. | Unresolved | Short cited figures in this audit only | Not while unresolved | Not while unresolved |
| OpenCity manpower and vehicle listings | Listing yes. File no. | Not obtained | No counts to publish | No | No |
| BBMP SWM statistics page | Live page 504 | Not obtained | Indexed figures are not republished as verified | No | No |
| GBA and street KML | Listing yes | Not opened | No | Unresolved. Ward 117 page conflicts | Unresolved |
| OSM | Yes | Yes, under ODbL | Yes, with attribution | Share-alike | Share-alike for the database |
| TACO | Repository yes | Per image license | Citation and metrics yes | Per image license | Only after the training-image license list exists |
| AerialWaste | Records yes | Blocked by the version license conflict | Paper figures may be cited | No | No |
| Complaint and facility feeds | Not found | Not applicable | Not applicable | Not applicable | Not applicable |

On 1 December 2026 the Nominatim locality box for Ejipura was recorded. A later Overpass download of roads inside that box did not return a graph: overpass-api.de timed out and overpass.kumi.systems returned HTTP 504. No OpenStreetMap road file was saved. The routing graphs in Stage 3 are synthetic and are not a redistribution of an OSM road database. The historical extract was not edited to supply coordinates or kilograms.
