# Bengaluru's real waste-management operation, and what SwachhaSetu should change

Research and repository audit, 6 December 2026. **This is a proposal for review. Nothing in the application, database or AWS has been changed for it.**

SwachhaSetu is an independent MCA research prototype. It is not a service of the Greater Bengaluru Authority (GBA), any city corporation or Bengaluru Solid Waste Management Limited (BSWML). It does not send reports to any government system.

---

## How to read this report

Every fact carries one status label:

| Label | Meaning |
|---|---|
| **CURRENT** | An official document shows it applies in the GBA era (from September 2025). |
| **HISTORICAL** | BBMP era, before 2 September 2025. Useful as a reference, not as today's operation. |
| **PROPOSED** | A draft, tender, cabinet approval, internal proposal or announcement. Not confirmed as implemented. |
| **UNVERIFIED** | Only from news or search-engine text whose page could not be opened. |

Source codes in square brackets, such as [G3], point to the source register in section 15. All sources were opened on 6 December 2026. Files were saved under `data/raw/bengaluru_ops/`, which is gitignored, with SHA-256 checksums in each folder's `SHA256SUMS.txt`.

Several key orders are scanned Kannada documents. They were read from the page images and translated during research. **A Kannada reader should check any wording before it is quoted in the thesis.**

### Research limits, stated once

- **OpenCity:** every page on `data.opencity.in` returned HTTP 403 behind a Cloudflare challenge. That covers the pages, the API and search. OpenCity's file store did serve two PDFs.
- **BBMP sites:** `apps.bbmpgov.in` has a TLS certificate for a different host name. `site.bbmp.gov.in` timed out. `bbmp.gov.in` had a certificate error.
- **GBA site:** `gba.karnataka.gov.in` returned only a JavaScript shell.
- **Tenders:** the Karnataka procurement portal (KPPP) is JavaScript-only.
- **News:** Deccan Herald returned 403 on every article. Figures from it come from search snippets and are marked UNVERIFIED.
- **Other:** the CPCB site has a self-signed certificate. India Code returned 403.

None of these blocks was bypassed. Each was recorded once.

---

## 1. How Bengaluru's waste system operates today

**The short version.** Bengaluru produces about **5,500 tonnes a day** (BBMP Form IV 2023-24 [F2]; BSWML company profile [F27]). News in 2026 puts it at 5,800–6,000 (UNVERIFIED).

The daily operation works like this:

1. **Sweeping.** Pourakarmikas (municipal sanitation workers) sweep streets and public places from early morning. They leave the sweepings at fixed points for pickup [G4].
2. **Door-to-door collection.** Contractor-run auto-tippers, each with a driver and a helper, muster empty between **5:30 and 6:30 am** (BSWML CEO, 26 Aug 2025 [F24]; SOP [G1]). After muster:
   - They spend about an hour clearing blackspots and the sweepers' leaf piles (UNVERIFIED snippet).
   - They then collect segregated waste door to door along a fixed route. A route deviation is penalised [G1].
3. **Transfer.** Auto-tippers hand over waste, still segregated, "at designated place and at specified time" [G1]. It is shifted into compactors at transfer points. There are no secondary street bins ("No Garbage On Ground" [F2]).
4. **Secondary transport.** Compactors carry wet waste to the processing plants, residue to landfill, and dry waste onward [F2].
5. **Dry waste.** Goes to dry waste collection centres (DWCCs) run by waste-picker groups and NGOs, and to material recovery facilities. Low-grade plastic and refuse-derived fuel go to the Bidadi waste-to-energy plant and to cement kilns [F2, F17].
6. **Monitoring and payment.** Contractor vehicles are checked through RFID scans at muster and GPS in the "We Monitor" app. Monthly bills need:
   - weighbridge slips from the plant and the landfill;
   - attendance registers;
   - a performance certificate from residents' associations or citizen volunteers for each ward.

   Deductions apply per incident [G1, G2].

**Who runs it is in flux.** This is the most important uncertainty.

| Date | Change | Status | Source |
|---|---|---|---|
| 1 June 2024 | BSWML took over collection, transport, processing and disposal from BBMP | HISTORICAL | G5, G1 |
| 6 Aug 2025 | Interim BBMP order: primary collection and transport go to Zonal Commissioners; BSWML keeps processing, disposal and infrastructure | HISTORICAL interim | G6 |
| 26 Aug and 23 Sep 2025 | BSWML still certifies and pays collection contractors | CURRENT as issued | G1, G2 |
| August 2026 | Collection reported as handed to the corporations and zones | UNVERIFIED (news). No government order found | — |
| May 2025 onward | New collection tender: 33 packages over 7 years, Rs 4,791.95 cr. Status reports conflict: "21 approved, start within two months" (Sep 2026) and "6 under litigation" (Jul 2026) | PROPOSED | F15, F12 |

**Design consequence.** The application must not hard-code which body runs collection in a ward. "Operating body" and "service provider" should be configuration, set per ward by the administrator.

---

## 2. Administrative and operational hierarchy

### 2.1 Legal and territorial frame (CURRENT unless marked)

| Level | What exists | Source |
|---|---|---|
| State | Urban Development Department (UDD) issues government orders. SWM was declared an **essential service** under Karnataka ESMA 2013 on 19 Sep 2025 | G13 |
| Metropolitan | Greater Bengaluru Authority, in force 15 May 2025 under the Greater Bengaluru Governance Act 2024 (Karnataka Act 36 of 2025). The GBA Chief Commissioner is also BSWML's Managing Director | G12, G15 |
| City corporations | **Five**, constituted 2 Sep 2025 (Gazette 522): Central, East, North, South, West | G12 |
| Zones | **Ten, two per corporation** (GBA order of 11 Sep 2025): Central (C.V. Raman Nagar, Gandhinagar), East (Mahadevapura, K.R. Puram), South (Jayanagar, Bommanahalli), West (Rajarajeshwari Nagar, Malleshwaram), North (Byatarayanapura, Yelahanka) | G8 |
| Divisions and sub-divisions | About 50 divisions and 150 sub-divisions, stated as an estimate in the GBA cadre note | G9, PROPOSED |
| Wards | **369.** Draft notices of 30 Sep 2025 gave North 72, South 72, West 111, East 50 (Central draft not seen). The final split reported by The Hindu is Central 63, North 72, East 50, South 72, West 112. A GBA internal note of 20 Nov 2025 also uses 369. The OpenStreetMap boundary set matches the final split exactly (section 8) | G14 (draft), G9, D1; final gazette **not inspected** |
| Collection blocks | 2017 method: blocks of about 750 households, one auto-tipper per block [F2/F3, BBMP microplan page]. The 2025 SOP requires a **block number painted on each vehicle** [G1]. No 2026 block list or microplan was found | HISTORICAL method; CURRENT requirement |

### 2.2 BSWML (CURRENT structure)

BSWML is a Government of Karnataka company, incorporated 22 May 2021 under GO UDD 256 MNY 2020.

**Board:**
- Chairman: Additional Chief Secretary, UDD.
- Managing Director: GBA Chief Commissioner.
- Members include the GBA Special Commissioner (SWM), and corporation commissioners and mayors by rotation [G15].

Organisation chart, published about February 2026 [G16]:

```
Board
 └ Managing Director (GBA Chief Commissioner)
    └ Chief Executive Officer
       ├ Company Secretary, CFO, Audit, Legal, PRO
       ├ Chief Marshal → zonal/divisional marshal supervisors → ward marshals
       └ Chief Operations Officer (primary collection and secondary transport)
          └ Chief General Manager (Tech) / Chief Engineer (tenders, plants, landfill)
             ├ Collection & transport works: GM → 4 DGMs → AGMs
             ├ Plants: GM → DGM (centralised / decentralised) → plant managers
             └ Landfill: GM → DGM → AGM → plant managers
```

- The live Officers page lists **one Deputy General Manager (DGM) per city corporation**.
- It lists about 21 or more **Assistant General Managers (AGMs)**, each for a "division" named after assembly constituencies [G17].
- The COO handles operations and the CGM (Tech) handles tenders and plants (work allocation of 7 Jul 2025) [G7].

### 2.3 Corporation sanitation and health wing

The current posts come from UDD GO 235 BBS 2025 of 1 Sep 2025, Table 15 [W1]. The figures were read from the scanned page image, and each corporation column sums correctly.

| Post | North | South | East | West | Central | Total | Status |
|---|---|---|---|---|---|---|---|
| Pourakarmikas ("Actual Working") | 3,405 | 3,295 | 1,429 | 4,942 | 2,746 | **15,817** | CURRENT |
| Pourakarmika supervisors | 162 | 156 | 110 | 183 | 136 | **747** | CURRENT |
| Junior Health / Sanitary Inspectors (JHI/SWI) | 39 | 39 | 28 | 52 | 40 | **198** | CURRENT |
| Assistant Executive Engineers (sanitation) | | | | | | 27 | CURRENT |
| Assistant Engineers (Environment) | | | | | | 97 sanctioned, **0 working** | CURRENT |

The GBA cadre note of 20 Nov 2025 [G9] proposes this pattern. It was sent to the corporations for comment. Adoption is not confirmed, so it is PROPOSED.

- **Sanitation wing:**
  - AEE: 1 per division (50)
  - AE/JE: 1 per sub-division (150)
  - **JHI: 1 per ward (369)**
  - pourakarmika supervisors 747 and pourakarmikas 15,817, carried over from the GO
- **Public health wing:**
  - Medical Officer of Health: 1 per division (50)
  - Health Supervisor: 1 per sub-division (150)
  - **Senior Health Inspector: 1 per ward (369)**
  - Deputy Health Officer: 1 per zone (10)
  - Health Officer: 1 per corporation

### 2.4 Text organisation chart (field level)

The structure below is assembled from G4, G6, G9 and G16. It mixes HISTORICAL role definitions with CURRENT posts. Section 3 gives the status of each part.

```
Corporation (Commissioner)                      BSWML
 └ Zone (Zonal Commissioner / Joint Commissioner) └ DGM for this corporation
    └ Division: AEE (Health & Sanitation)            └ AGM for the division
       └ Ward: JHI / Junior SWM Inspector,              ├ Ward marshals (enforcement)
               Senior Health Inspector                  └ Contractor (service provider)
          └ Pourakarmika supervisor                         ├ Auto-tipper driver + helper (primary)
             └ Pourakarmikas (sweeping beats)               ├ Compactor driver + helper (secondary)
          └ Link workers (door-to-door awareness)           └ Divisional tractor (bulky waste, debris)
Facilities: plant managers (BSWML) · DWCC operators (waste-picker groups/NGOs) · landfill operators
```

---

## 3. Responsibilities: who actually does what

| Task | Responsible official or entity | Status | Source |
|---|---|---|---|
| SWM policy and circulars | State UDD (GOs); GBA Chief Commissioner (as BSWML MD and through GBA circulars) | CURRENT | G13, G15, G18 |
| Street and public-place sweeping | Corporation pourakarmikas, directed by JHI / Junior SWM Inspector and pourakarmika supervisor, under the divisional AEE (Health & Sanitation). Sweepings are left at fixed points for BSWML pickup | Role defined in a HISTORICAL order (6 Aug 2024); posts CURRENT | G4, W1 |
| Door-to-door awareness, illegal dumping | Link workers, daily, ward-wide | HISTORICAL order | G4 |
| Door-to-door segregated collection | Contractor auto-tipper crews (driver + helper), paid and penalised through BSWML | CURRENT as issued | G1, G2 |
| Daily operating control of collection | Zonal Commissioners (interim order, Aug 2025); BSWML COO; corporations (news, Aug 2026) | **Contested** | G6, G7 |
| Secondary transport | Contractor compactors (driver + helper), stream-wise | CURRENT as issued | G1, F2 |
| Contractor attendance | The contractor keeps muster and attendance registers. The BSWML AGM certifies them. RFID scans at the mustering point | CURRENT as issued | G1, G2 |
| **Pourakarmika attendance** | Biometric (fingerprint) attendance since January 2018 (news). **No current document names who takes it or how** | HISTORICAL / UNVERIFIED | W-news |
| Vehicle deployment and replacement | The contractor provides vehicles. BSWML deactivates a vehicle that has been non-compliant for more than a month and recommends cancelling the contract. **There is no standby clause** in the SOP | CURRENT as issued | G1 |
| Bulky waste and debris | One hired tractor per division, under the AGM, with marshals and health inspectors | CURRENT (ordered 20 Sep 2025) | G10/F4 |
| Tree fall and branches | 28 constituency tree teams (8 staff each); zonal teams | HISTORICAL (2024) | F5 |
| Blackspots | Weekly Saturday drives; marshals and health inspectors; a 2% contractor deduction per blackspot complaint | CURRENT deduction; drives HISTORICAL/news | G1, F8 |
| Enforcement and fines | BSWML marshals; health inspectors; SWM Bye-laws 2020 still invoked (for example vacant-site fines) | CURRENT | G16; PTI news (28 Jul 2026) |
| Processing and landfill | BSWML plant managers and contracted operators | CURRENT | G6, G16 |
| Bulk waste generators | Generator processes on site, uses a BSWML-notified Authorised Waste Processor, or pays a user fee through property tax | CURRENT (circular 6 Apr 2026) | F23 |
| Complaint intake | BSWML 1533; Sahaaya 2.0 (Namma Bengaluru app); GBA portal; WhatsApp chatbot 9448197197 | CURRENT | G17 |
| Facility authorisation and annual-report audit | KSPCB, under SWM Rules 2026 rule 20 | CURRENT rule | F7 |
| Collection schedules and routes | An "approved implementation plan" per contract, referenced by the SOP. **No published schedule or route was found** | CURRENT reference only | G1 |

---

## 4. Workforce data and its availability

### 4.1 Verified and reference figures

| Figure | What it counts | Reference date | Source | Status |
|---|---|---|---|---|
| **15,817 pourakarmikas; 747 PK supervisors; 198 JHI/SWI** | By corporation (table in 2.3) | 1 Sep 2025 | W1 (UDD GO 235 BBS 2025) | **CURRENT, official** |
| Pourakarmikas: BBMP 1,300 + Direct Payment about 15,400 | Street sweeping | 2023-24 | F2 (Form IV) | HISTORICAL, official |
| 4,646 auto-tipper drivers + 4,646 helpers; 593 transport drivers + 593 helpers; 400 processing/disposal staff | Contractor crews | 2023-24 | F2 | HISTORICAL, official |
| 12,904 sweepers; 4,663 AT drivers; 4,663 AT helpers; 479 compactor drivers; 479 compactor helpers; 1,587 pushcart handlers; 507 supervisors | Column sums for **151 of 198** old wards. The table has no date; the PDF was created 22 Feb 2017 | about 2017 | D2 (summed during research) | HISTORICAL, incomplete |
| Ward 148 Ejipura: 165 sweepers, 22 AT drivers, 22 helpers, 3 supervisors, 2+2 secondary crew | One ward | Jan 2017 | Existing `DATASET_AUDIT.md` | HISTORICAL |
| 12,692 direct-payment pourakarmikas regularised (3,628 orders on 1 May 2025); about 9,000 drivers, helpers and operators "to be regularised" | Regularisation | May 2025 | News (TNM, countryandpolitics) | UNVERIFIED; the 9,000 is PROPOSED |
| 18,500 pourakarmikas | BBMP SWM page | undated | Indexed text only | UNVERIFIED |
| About 32,000 on payroll fell to about 18,000 after biometric checks | Payroll clean-up | May 2025 | TNM | UNVERIFIED |

**How the figures fit together.** The official 2025 figure of 15,817 sits close to the 2023-24 figure of about 16,700 (1,300 + 15,400) and to news reports of "about 16,000". The 18,500 figure is an older website count.

**What is missing.** No current official count of contractor drivers and helpers was found. Those numbers sit in tender, supply-order and bill files.

### 4.2 Norms

| Norm | Value | Status | Source |
|---|---|---|---|
| Households per block | About 750, with one auto-tipper per block | HISTORICAL (2017; 2021 compliance annex) | F3 |
| Auto-tippers per households (state strategy) | 1 per 1,000 households or establishments | State norm, not a deployment | F3 |
| Pushcart | 1 pushcart with 6 bins per 200 households, 1 pourakarmika | State norm | F3 |
| Pourakarmikas per houses | "1 per 700 houses", reported in 2018 as proposed for scrapping; unions asked for 1:500 | HISTORICAL / UNVERIFIED, conflicting | W-news |
| Sweeping length | 350–500 m per pourakarmika | UNVERIFIED (NGO estimate and news) | W-news |
| Auto-tipper crew | 1 driver + 1 helper | CURRENT (SOP penalties assume it); HISTORICAL counts match | G1, F2 |
| Compactor crew | 1 driver + 1 helper | HISTORICAL | F2 |
| Supervision | JHI 1 per ward; Health Supervisor 1 per sub-division; AEE 1 per division | PROPOSED | G9 |

### 4.3 Shifts, mustering, attendance, safety

- **Auto-tipper muster** is 5:30–6:30 am. Vehicles arriving after 6:30 are not mustered. The time was moved from 6:00–7:30 [F24, news quoting the BSWML CEO]. The SOP penalises:
  - a vehicle that fails to arrive at the mustering point (2% per instance);
  - a vehicle that arrives already loaded (2%);
  - a missing muster or attendance register (0.30%) [G1].
- **Pourakarmika hours** are reported as 6 am–3 pm (ending 10:30 am on Wednesdays and Sundays), 6 am–2:30 pm, or 6:30 am–2:30 pm. All are news reports, they conflict, and **no official shift circular was found**.
- **Attendance technology:** fingerprint attendance since January 2018 (news). **No evidence of face-recognition attendance in Bengaluru** was found; it exists in Mysuru and Kalaburagi.
- **Safety (CURRENT, SWM Rules 2026):**
  - Rule 8(vii): staff must have appropriate PPE and training.
  - Rule 39(29): uniform, fluorescent jacket, gloves, raincoat, footwear and masks must be provided, and their use ensured.
  - Rule 39(53): a ward-wise database of all SWM personnel must be uploaded to a central portal [F7, W7].
  - The SOP deducts 0.5% per instance when contractor staff lack uniform, ID card, gloves, shoes or mask [G1].
- **Pay and compliance (CURRENT as issued):** contractor bills must show salary paid by bank at the notified 2025-26 Labour Department rates, ESI/EPF challans, and a certificate that staff are not counted in more than one ward [G1].
- **Absence handling:** no published reliever or replacement rule was found. The only mechanisms found are the contractor deductions above and, in news, deductions from workers' pay for absence.

### 4.4 Public versus restricted

| Public (usable as reference) | Restricted (needs authorised municipal access) |
|---|---|
| Totals by corporation (W1); 2023-24 crew totals (F2); 2017 ward table (D2); norms and rules | Names, IDs and phone numbers; beat and route assignments; mustering-point locations; daily attendance, biometric and HRMS logs; RFID and We Monitor GPS logs; contractor crew lists per ward; leave and reliever rosters |

---

## 5. Fleet data, vehicle categories and capacities

### 5.1 Categories

| Category | Purpose | Published capacity | Streams | Crew | Role | Status |
|---|---|---|---|---|---|---|
| Auto-tipper (3-wheeler) | Door-to-door collection; post-muster blackspot and leaf clearing | "about 1.2–1.5 cum" [F2]; "500 kg" in news | Wet, dry and sanitary collected separately; small bulky items in the dry-waste auto | Driver + helper | Primary | HISTORICAL (2023-24) |
| Colour-coded 3- and 4-wheelers (new tender) | Blue = dry; green = wet; yellow bag = sanitary; purple = commercial waste up to 100 kg; brown open vehicle = blackspots, sweepings, debris | Not published; "3-tonne GPS vehicles to replace 1-tonne auto-tippers" (minister, Sep 2026) | As listed | — | Primary | PROPOSED / UNVERIFIED |
| Pushcart | Narrow lanes | Norm: 6 bins | — | 1 pourakarmika | Primary | Norm / HISTORICAL |
| Compactor | Transfer point to plant or landfill | **No size in any current document.** 10 t and 5 t appear only in the 2017 Ejipura sheet | Stream-wise | Driver + helper | Secondary | HISTORICAL |
| Tractor, one per division | Bulky items, debris, branches, roadside rubble, vacant plots | Hired at about Rs 1.65 lakh a month | Bulky, debris, horticulture | Not stated | On demand | CURRENT (ordered 20 Sep 2025) |
| Tree-team vehicle | Tree falls | — | Horticulture | 8-person team | On demand | HISTORICAL |
| Mechanical sweeper | Main and sub-arterial roads | 26 deployed in 2023-24; 7-year hire approved at Rs 613.25 cr, then sent for third-party review | Sweepings | — | — | HISTORICAL / PROPOSED |
| Landfill plant (excavator, dozer, loaders, tipper, roller) | Landfill operations | — | — | — | Disposal | HISTORICAL |
| Electric vehicles | "40 EVs" in news | — | — | — | — | UNVERIFIED |
| Hook loader, goods auto, bulk refuse carrier | — | **No document found** | — | — | — | Not found |

**SWM Rules 2026 (CURRENT).** Vehicles must have separate compartments for wet and dry waste. They must also provide separately for sanitary, special-care and horticultural waste, and be covered [F7].

### 5.2 Counts

| Item | Value | Date | Status |
|---|---|---|---|
| Auto-tipper crews | 4,646 | 2023-24 | HISTORICAL, official [F2] |
| Compactors (vehicle table) / crewed transport vehicles | **664 / 593.** This explains the old "593 vs 618 vs 625" conflict. 618 and 625 were not found in any opened document | 2023-24 | HISTORICAL, official [F2] |
| Auto-tippers 5,150 (none with GPS); compactors 680 (all with GPS) | — | Jul 2026 | UNVERIFIED [F12] |
| Auto-tippers 4,200 registered, about 2,000 suspected actually deployed | — | 2019 | HISTORICAL news [F14] |
| Collection packages | 89 (old system) → 33 (new tender, PROPOSED) | 2023-24 / 2025-26 | F2 / F15 |

**Contracted and deployed counts differ.** The official figures are crews paid in 2023-24. Per-package vehicle requirements in the new tender are **not public**, because the bid documents could not be retrieved.

---

## 6. Routine daily workflow, by waste stream

| Stream | Collection | Transport | Destination | Status / gaps |
|---|---|---|---|---|
| **Wet** | Daily door to door by auto-tipper, wet compartment (green) | Transfer point → compactor | Seven BBMP-owned composting plants: Kannahalli, Seegehalli, Doddabidarakallu, Lingadheeranahalli, Chikkanagamangala, Subbarayanapalya, KCDC. Combined 2,120 TPD composting capacity. Also the private MSGP plant (500 TPD on tipping fee) and biomethanation plants (14 plants, 115 TPD, figures conflict within the source) [F2] | HISTORICAL capacities; current throughput not public |
| **Dry** | Separate compartment or vehicle (blue). The state norm allows designated dry days where vehicles are not partitioned | Auto-tipper → DWCC; low-value plastic/RDF onward | **119 DWCCs** (357 TPD, 2023-24; 18 being upgraded and 6 new per Aug 2025); 3 MRFs tendered; Bidadi WtE, 600 TPD design (about 200 TPD intake per Nov 2025 news); cement kilns [F2, F8, F17] | DWCC names, addresses and coordinates **not public in any reachable file** |
| **Sanitary** | Collected separately (yellow bag, red-cross marking campaigns) | — | Incinerators (2 × 10 TPD + 1 × 5 TPD) PROPOSED in 2023-24 [F2] | Disposal route not published |
| **Special care** (paint, pesticide cans, CFLs, medicines, batteries, sharps) | SWM Rules 2026 require collection and deposition centres [F7] | — | Domestic hazardous waste facility at Dabaspete (2021) [F3] | No Bengaluru deposition-centre list |
| **Construction and demolition** | Generator delivers and pays Rs 134/t (2019 notice); contractors remove C&D under 300 kg (news); divisional tractors for roadside debris | Tractor or tipper | Kannur (750 TPD) and Chikkajala (combined 1,750 TPD with Kannur); 4 × 750 TPD packages tendered (Aug 2024); 3 reportedly awarded (Jan 2026, UNVERIFIED) [F11, F2, F20] | The NGT recorded a C&D processing gap of about 3,000 TPD (18 Mar 2025) [F13] |
| **Horticulture** | Tree teams; zonal teams | — | Shredding planned; sites with the Forest department [F5, F2] | — |
| **Bulky** | Small items in the dry auto-tipper; large items by tractor, requested through the Dclutter app | Tractor | DWCC for reuse; residue to WtE [F25] | CURRENT (May 2026 review) |
| **Residual / mixed** | — | Compactor | Mitganahalli landfill "presently working" (2023-24). Bellahalli near capacity, with trucks blocked by residents in Feb 2026. Gundlahalli reopening PROPOSED [F2, F18, F19] | Landfill availability is unstable |
| **Bulk generators** (more than 100 units, 20,000 m², 40,000 L/day water, 100 kg/day, or a site over 5,000 m²) | Own arrangement | Authorised Waste Processor | Per-corporation AWP list on the BSWML page [F22, F23] | CURRENT |

**Daily reporting (CURRENT as issued):** RFID muster scans, GPS logs, weighbridge slips at plants and landfill, attendance registers, and ward-level citizen performance certificates feed the monthly bill [G1, G2]. No public daily completion report was found.

**Facility locations.** Of the facilities above, only the landfills and plants have survey numbers (KSPCB 2020-21 Annexure III [D12]). **No official coordinates were found.** OpenStreetMap has 117 waste-related features in the GBA area, including about 15 named dry waste centres, mixed with private scrap dealers (section 8).

---

## 7. How citizen complaints fit into municipal operations

**Current official channels (CURRENT)** [G17]:
- the 1533 toll-free line;
- Sahaaya 2.0 (the Namma Bengaluru app);
- the GBA web portal;
- the WhatsApp chatbot 9448197197. BSWML's home page also labels this number a helpline for sanitary workers, which is inconsistent.

Also in use:
- BSWML platforms Dclutter (bulky waste), ClearIt (C&D) and AAWMS (animal waste);
- a GBA WhatsApp channel taking photo and GPS reports of uncleaned vacant sites (PTI, Jul 2026).

**How complaints reach the work.** In the SOP, complaints **directly reduce contractor payment**:
- 1% for each complaint of missed segregated collection or irregular door-to-door timing;
- 2% for each blackspot complaint [G1].

Bulky waste and debris go to the divisional tractor. Vacant-site waste is cleared by BSWML with marshals, and the cost is recovered from the owner [G4, G10].

**Not public:** service-level timelines and the escalation rules are unpublished. News mentions windows of up to 7 days and a "double escalation" in Sahaaya 2.0 (UNVERIFIED). No public complaint API exists.

**Implications for SwachhaSetu:**
- A SwachhaSetu report is **not** an official complaint. The citizen screens must say so and give the official channels (1533, Sahaaya 2.0).
- No integration should be claimed or built without an authorised API.
- Complaint work is **additional** to routine duties. In practice it is absorbed by:
  1. the ward's auto-tipper after its route, for small waste;
  2. pourakarmikas, for sweeping-type litter;
  3. the divisional tractor, for bulky waste and debris.

  The application should mirror that instead of pulling crews off scheduled routes.

---

## 8. Available datasets: actual record counts

The counts below were made by the research run on the downloaded files.

| # | Dataset | Publisher / URL | Date | Records (counted) | Licence | Class | Usable for |
|---|---|---|---|---|---|---|---|
| D1 | **GBA corporations and wards, OpenStreetMap** | OSM contributors via Overpass (corporation relations 19369533–19369537; GBA area relation 7902476) | Snapshot 2026-12-06 16:01 UTC | **5 corporations; 369 wards** (West 112, North 72, South 72, Central 63, East 50), plus one stale untagged relation "Gattahalli" (10475787) to exclude | ODbL, attribution required | CURRENT, **community-mapped, not official** | Report → corporation + ward |
| D2 | BBMP Waste Vehicle & Manpower at Ward Level (PDF) | OpenCity file store | PDF created 22 Feb 2017 | **151 ward rows** (of 198) | Page blocked; earlier audit: "No License Provided" | HISTORICAL | Reference only |
| D3 | Ward 188 microplan block sheets | OpenCity file store | 9 May 2017 | 14 block sheets, 12 distinct blocks | Unknown | HISTORICAL | Template evidence only |
| D4 | Ward microplan collection | data.opencity.in | — | **Not counted (403)** | "No License Provided" (earlier) | HISTORICAL | — |
| D5–D9 | DWCC/landfill KML; DWCC and processing plant list (CSV, about 2022, with name, address, zone, ward per snippet); 369-ward KML (official source); corporation KML; Karnataka centres KML (KSRSAC) | data.opencity.in | 2022–2026 | **Blocked (403)** | Snippets conflict: "Public Domain" vs "No License Provided" | Mixed | Would be primary if fetched by hand |
| D10 | OSM waste facilities in GBA | OSM via Overpass | 2026-12-06 | **117 features**: 50 recycling centres, 31 untyped recycling, 1 container, 20 waste disposal, 13 landfill, 2 transfer stations. 58 named; 15 named "Dry Waste" | ODbL | CURRENT, incomplete, includes private scrap dealers | Nearby centres only with a clear label |
| D11 | KSPCB ULB annual SWM status 2020-21 | kspcb.karnataka.gov.in | 27 Dec 2021 | 17 pages, about 283 ULB rows; **no BBMP row**; Annexure III lists BBMP plant and landfill sites by survey number | None stated | HISTORICAL | Facility names |
| D12 | data.gov.in "Solid Waste Management: Bengaluru" | data.gov.in | Updated 17 Feb 2025 | **0 resources** ("No Result Found") | NDSAP | Empty | — |
| D13 | data.gov.in state SWM tables (CPCB 2020-21) | api.data.gov.in | 2 Jun 2025 | Not downloaded (needs a registered key) | NDSAP / GODL | HISTORICAL | State-level only |
| D14 | Ejipura Ward 148 microplan text | OpenCity (binary 403) | Jan 2017 | 20 block sheets | "No License Provided" | HISTORICAL | Already in `DATASET_AUDIT.md` |

**Geometry checks on D1:**
- Wards per corporation: corporations found by interior point; ward numbers run 1–N with no gaps.
- Rings: 0 unclosed, 0 self-intersecting.
- Area: corporations sum to 715.8 km², the same as the GBA outline.
- Coverage: on a 0.0025° grid, 0 points fall in two wards and 0.57% fall in no ward (slivers).
- Ward names may predate later renaming.

**Primary-source documents that are not datasets but carry figures:** W1 (GO 235), F2 (Form IV 2023-24 in the NGT affidavit), G1 (SOP), G9 (cadre note), F8 (compliance report of Aug 2025).

**Licence note.** BSWML and GBA pages carry the state e-Governance copyright notice: republishing needs permission. SwachhaSetu may **cite** their figures with source and date. It should not redistribute the PDFs.

---

## 9. Differences between the current application and Bengaluru practice

| Area | SwachhaSetu today (audited 6 Dec 2026) | Bengaluru practice | Gap |
|---|---|---|---|
| Unit of work | One `cleanup_jobs` row per accepted citizen report | Routine daily duties (sweeping beats, door-to-door routes, transfers) plus extra work | **No routine operations at all** |
| Geography | A rectangle around Bengaluru (`app/area.py`); `wards` table exists, but no ward geometry is used and reports carry no ward | 5 corporations, 10 zones, 369 wards, divisions, blocks | No corporation or ward on a report; no routing to the responsible supervisor |
| Supervisor scope | City-wide (D39 `is_staff_manager`) | Ward (JHI/SHI, PK supervisor) and division (AEE, BSWML AGM) | `user_ward_assignments` exists but is unused |
| Staff | Profiles with role, phone, active, on duty | Pourakarmika, PK supervisor, JHI, link worker, AT driver and helper, compactor crew, marshal; permanent, direct-payment or contract | No designation, employer or contractor |
| Attendance | One "on duty" switch set by the supervisor | Muster at a mustering point, 5:30–6:30 am for vehicles; registers; RFID | No muster, no daily record |
| Vehicles | Type in {auto_tipper, compactor, tractor, pushcart, other}; one usual driver; available/under repair/retired | Driver + helper crews; stream compartments and colour codes; ward and block painted on the vehicle; contractor-owned; primary vs secondary | No helper, streams, service provider, ward or block; no standby concept |
| Transport | A pickup is "collected" with no destination | Transfer point → compactor → plant or landfill; DWCC for dry; C&D sites | No unloading or transfer step; streams not tracked |
| Facilities | None in the running app (Stage 2 `facilities` table is simulation-scoped) | Plants, DWCCs, transfer points, landfills, C&D plants | Missing |
| Driver route | Pickups ordered by straight-line nearest-neighbour + 2-opt; navigation through Google Maps links | Fixed approved routes plus extra pickups | Order is not road-based. The crew suggestion text says "already working 1.2 km away", which is a straight-line distance |
| Complaint channel | In-app report only | 1533, Sahaaya 2.0, WhatsApp, apps | The app does not point citizens to the official channels from the report flow |
| Data classes | Seed demo accounts and real local activity in the same tables; public map counts everything | — | Test records are not separated from operational records |
| Waste streams on a report | Optional type and size (D40) | Four statutory streams plus C&D, horticulture, bulky | Close; needs to drive vehicle and destination choice |
| Research modules | OR-Tools crew and route solver (`app/stage3`), disruption recovery (`app/stage6`) not mounted; detector advisory, local only; duplicate candidates active | — | Algorithms exist but only run on simulated inputs |

---

## 10. Recommended changes to each of the five roles

The guiding rule: **real practice, plain words, few screens.** Additional municipal designations become staff classifications, not new logins.

### Role mapping

| App role | Municipal designations it represents | Classification field (proposed) |
|---|---|---|
| **Citizen** | Residents, RWA volunteers | — |
| **Supervisor** | JHI / Junior SWM Inspector, Senior Health Inspector, pourakarmika supervisor (ward level); AEE (H&S) or BSWML AGM (division level) | `designation`; scope = the wards or division assigned by the administrator |
| **Worker** | Pourakarmika (sweeping beat), collection helper (rides an auto-tipper), link worker | `designation`, `employment_type` (permanent / direct payment / contract), `service_provider` |
| **Driver** | Auto-tipper driver, compactor driver, tractor driver | `designation`, `service_provider`; usual vehicle |
| **Administrator** | **The SwachhaSetu application administrator.** Not a commissioner or government official | — |

### Citizen (keep simple; three screens stay)

- **Report:** after the pin is dropped, show "This spot is in **Ward 24 · A Adugodi, South Corporation**". The ward comes from D1 and carries an OpenStreetMap credit.
- **Disclosure:** a one-line note on the report form, linking 1533 and Sahaaya 2.0: "SwachhaSetu is a study project. For an official complaint call 1533 or use Sahaaya 2.0."
- **Waste guide:** keep the current four-stream guide. Add a "Where does it go?" card per stream (wet → plant; dry → dry waste centre; bulky → Dclutter; debris → C&D facility), citing sources.
- **Nearby centres:** show only facilities from a stored source, labelled with that source. OSM data carries "community-mapped, may be out of date". Hide the card if nothing verified is near.
- **Collection days:** no public timetable was found, so this is shown **only when the ward's supervisor has entered it**. Nothing is invented.
- **Tracking and confirm/reopen:** keep as is.

### Supervisor ("Today" becomes the real day)

**Today:**
1. **Muster:** who checked in, who is absent, vehicles present or missing at the mustering point.
2. **Routine duties:** sweeping beats and collection routes, each with assigned, in progress or done.
3. **New reports for my wards.**
4. **Problems:** a breakdown, an absence, or a job sent back.

**Assign a report:**
- The suggestion prefers someone already working nearby whose routine duty is done or light.
- For bulky waste or debris it proposes the divisional tractor.
- For dry or wet waste it proposes adding the pickup to the ward's auto-tipper as an "extra stop after the route".

**Absence or breakdown:** "Reassign today's duties" proposes replacements; the supervisor confirms. This reuses the Stage 6 recovery logic behind the scenes.

**Verify:** before/after photos, the pickup confirmation, and **where it was unloaded**. Approval waits for the unloading step when a vehicle was used.

**Scope:** supervisors see their assigned wards by default, with a switch to see all.

### Worker ("My day")

- **Check in** at the mustering point. This is one tap, recording the time and an optional location at check-in only. There is **no continuous tracking**.
- **Today's beat:** street names, a map of the area, start and end times.
- **Extra jobs:** today's cleanups (current flow).
- Done, Cannot do (with reason), and after photo.
- A PPE reminder at check-in: "Gloves, mask, jacket?" with yes/no. It is recorded, not enforced, and noted as SWM Rules 2026 r.39(29).

### Driver ("My route")

- **Check in vehicle** at muster: fuel/OK, compartments OK, helper present.
- **Today's collection route:** the ordered streets or blocks set by the supervisor or administrator, not a straight-line order.
- **Extra pickups:** inserted after the route. Road order uses a road-network service when one is available. Otherwise the stops are shown as a list with "Open in Google Maps", and no km figure is shown.
- **Unload:** choose the destination from the allowed list for the stream (transfer point, DWCC, plant, C&D site). The weight is entered only if a weighbridge slip shows it.
- **Report breakdown:** keep the current flow. It now also moves the remaining route stops to the supervisor's problem list.

### Administrator ("Setup", plain forms)

- **Areas:** corporations and wards (imported, read-only), mustering points and collection blocks. Blocks can be drawn or named; they are **not invented**.
- **People:** create staff and set designation, employer type, service provider and home ward. Assign supervisors to wards.
- **Service providers:** contractors and operators, with the wards they serve.
- **Vehicles:** registration (entered by a person, never generated), category, compartments/streams, service provider, usual driver and helper, home ward.
- **Routine schedules:** sweeping beats (streets, days, times) and collection routes (blocks or streets in order, days).
- **Facilities:** name, type, streams accepted, operator, source and verification status.
- **Reference figures:** a read-only page listing the published figures (W1, F2) with source, date and status. These are never shown as live counts.

No raw IDs, solver settings or model details appear on any screen.

---

## 11. Proposed database and operational architecture

### 11.1 Principles

1. **Four data classes, kept apart:**
   - `municipal_reference`: verified current figures and boundaries.
   - `historical_reference`: BBMP-era records.
   - Operational records created in SwachhaSetu.
   - `academic_test`: demo accounts and test activity.

   Reference figures live in their own tables. Operational tables get a `record_class` column (`operational` or `academic_test`). Public pages count only `operational`.
2. **New operational tables, not the Stage 2 simulation tables.** The Stage 2 tables (`workers`, `shifts`, `facilities`, `collection_blocks`, `vehicles`) are tied to scenarios and synthetic provenance. Reusing them would mix classes, which AGENTS.md forbids. They stay for the research record.
3. **SQL migrations only, additive, with RLS.** No reset of local or hosted data.

### 11.2 Proposed tables (sketch for review)

| Table | Key fields | Class |
|---|---|---|
| `corporations` | code (central/east/north/south/west), name, name_kn, geom, source_id | Reference (D1) |
| `zones` | corporation, name | Reference (G8) |
| `gba_wards` | corporation, ward_no, name, name_kn, geom, source_id, snapshot_at | Reference (D1). A separate table avoids changing the meaning of the existing `wards` table |
| `reference_sources` | publisher, URL, document date, reference period, coverage, licence, checksum, verification method, status label | Metadata for every imported figure |
| `reference_figures` | source, metric, scope (city/corporation/ward), value, unit, reference date, status | Reference/historical (W1, F2, D2) |
| `service_providers` | name, kind (contractor / operator / government), wards served | Operational (entered by the administrator) |
| `staff_details` | profile, designation, employment_type, service_provider, home ward | Operational |
| `supervisor_wards` | profile, ward | Operational (replaces the unused `user_ward_assignments` for the new geography) |
| `mustering_points` | ward, name, location (entered) | Operational |
| `collection_blocks` (new, `ops_` prefix if needed) | ward, name, optional area | Operational |
| `facilities_ops` | name, type, streams accepted, operator, location (optional), source, verification status | Reference or operational, per row |
| `routine_duties` | kind (sweeping beat / collection route / transfer run), ward, block(s) or street list, days, start/end time, default assignee, vehicle | Operational |
| `duty_days` | date, ward | Operational |
| `musters` | date, person or vehicle, mustering point, checked-in time, optional point, PPE confirmed | Operational |
| `duty_assignments` | duty, date, assignee, vehicle, status, notes | Operational |
| `unloadings` | vehicle, date, facility, stream, weight from slip (nullable), slip photo (optional) | Operational |
| existing `complaints` | **add** corporation, ward (set by PostGIS on insert) | Operational |
| existing `cleanup_jobs` | **add** stream, required vehicle category, unloading link | Operational |
| existing `fleet_vehicles` | **add** category list, compartments/streams, service provider, helper, home ward | Operational |

### 11.3 Flow

```
05:30  muster ──► duties for the day are created from routine_duties
                  (absent person / missing vehicle → supervisor "Problems")
06:00  sweeping beats · collection routes ──► unloading at transfer/DWCC/plant
any    citizen report ─PostGIS─► ward ─► ward supervisors
                  ─► cleanup job (extra work), suggestion avoids routine disruption
                  ─► worker after-photo ─► driver pickup ─► unloading ─► approval
                  ─► citizen confirms or reopens
end    day summary per ward (counts only, from recorded activity)
```

---

## 12. Reusing the existing ML and optimisation work

| Component | Where it is | Reuse |
|---|---|---|
| Faster R-CNN photo check | `app/stage5`, local card (D43) | Keep as an advisory supervisor card. It could also flag "photo may not show waste" before acceptance. It never sets staffing or weight. Remains off on the hosted site |
| Duplicate detection | `app/stage7` (PostGIS distance, time window, photo hashes) | Keep. Scope candidates by ward |
| PostGIS | Supabase | New: point-in-polygon ward assignment, ward-scoped queries, nearest facility for a stream |
| Crew and vehicle suggestion | `app/workflow/community.py` | Add routine load, home ward, stream compatibility and the "after route" slot. Replace the straight-line wording |
| Nearest-neighbour + 2-opt | `order_stops` in `routes.py` | Keep as the fallback order for extra pickups, without showing a distance. Feed it road travel times when a routing service exists |
| OR-Tools crew assignment and routing | `app/stage3` (`workforce.py`, `routing.py`, `secondary.py`, `solve.py`) | **Feasible behind the scenes** once routine duties, musters and vehicles exist as records. A daily "plan the extra work" step can build a `Problem` from today's musters, duties and open jobs. It would solve with a short time limit and present the result as a suggestion to accept or edit. Infeasible and failed results stay distinct (AGENTS.md) and appear as "No full plan found; assign by hand". No scenario IDs or seeds appear |
| Disruption recovery | `app/stage6/recover.py` | Absence or breakdown → proposed reassignment of the rest of the day's duties and pickups, confirmed by the supervisor |
| Secondary transport | `app/stage3/secondary.py` | Later: compactor trips from transfer points, once transfer points are configured |

### Road-network routing without paid services

| Option | Cost / licence | Fit |
|---|---|---|
| Google Maps links (current) | Free links, no key | Keep for navigation. They give no travel times to the app |
| Public OSRM demo server | Free, but its usage policy forbids production use | Not suitable |
| **Self-hosted OSRM** (BSD-2) with a Bengaluru OSM extract | Free; uses our own compute | **Recommended for evaluation.** Gives road travel times and route geometry. Memory needs to be measured locally before considering the `t4g.small` |
| GraphHopper (Apache-2.0) or Valhalla (MIT), self-hosted | Free | Alternatives if OSRM memory is too high |
| Existing `app/stage3/osm_import.py` graph | Free; already in the repository | Only covers the Ejipura box. Could be extended, but a maintained engine is less work |

Until a road engine is in place, the application shows no road distance or time. It shows an order and a navigation link.

---

## 13. Information that cannot be obtained publicly

These items would need an authorised municipal partner. Without one, the administrator or supervisors enter them as operational records:

1. Names, IDs, phone numbers and designations of real staff. Rosters, beats and routes.
2. Daily attendance, biometric and HRMS logs; RFID muster scans; We Monitor GPS.
3. Mustering-point and transfer-point locations; DWCC addresses (the OpenCity list is blocked); plant coordinates.
4. Contractor packages, per-package vehicle requirements, registrations and crews; standby rules.
5. Collection-day timetables per ward or block; 2026 block lists or microplans.
6. Who runs collection after August 2026 (no order found); the delegation order promised on 6 Aug 2025.
7. The final 369-ward gazette (the OSM copy matches the reported split but is not official).
8. The SWM Bye-laws 2020 text and any new corporation bye-laws.
9. Complaint SLAs and escalation rules; any complaint API.
10. Current plant throughput; sanitary and special-care disposal routes; landfill availability.
11. KSPCB annual reports for Bengaluru after 2020-21.
12. An official pourakarmika shift circular, and the sweeping norm in force.

---

## 14. Phased implementation and verification plan

Each phase is a separate, reviewable change with tests, under these constraints:
- The current five-role cycle (`test_workflow.py`, `workflow.spec.ts`) must keep passing.
- No database reset.
- Nothing is hosted until its own approval.

| Phase | Scope | Verification |
|---|---|---|
| **0. Decisions (now)** | Owner reviews this report and decides the open questions below | — |
| **1. Geography and data classes** | Import D1 (369 wards, 5 corporations) with source and checksum; `reference_sources` and `reference_figures` seeded from W1, F2, D2 with status labels; reports get corporation and ward on insert; `record_class` on operational tables, with demo seed marked `academic_test` and excluded from public counts | Point-in-polygon tests at known points; every report in Bengaluru gets a ward or the nearest-ward fallback; public counts exclude test rows |
| **2. Organisation setup** | Staff designation and employer; service providers; supervisor ↔ ward; mustering points; blocks; facilities with source labels | Admin e2e: create a provider, ward supervisor and mustering point. RLS: a supervisor sees their wards by default |
| **3. Routine day** | Routine duties, daily generation, muster check-in for workers and vehicles, supervisor "Today" | Backend: muster → duties → absence → problem list. e2e for the worker and driver check-in |
| **4. Transport and unloading** | Stream on jobs and vehicles, compatibility rules, unloading step before approval | Approval blocked until unloading when a vehicle was used; a stream/facility mismatch is refused |
| **5. Complaint integration** | Ward routing to supervisors; suggestion with routine load and "after route" slot; tractor for bulky waste and debris; citizen disclosure of official channels | Scenario tests: bulky → tractor; wet litter → ward auto-tipper extra stop; routine not displaced |
| **6. Optimisation behind the scenes** | OR-Tools plan for extra work and Stage 6 recovery from real records; optional self-hosted OSRM measured locally | Feasible, infeasible and failed outcomes shown distinctly; solver never auto-commits; memory measured |
| **7. Hosted update** | Only after separate approval: migrations, images, Caddy, five-role check on the public URL | Backup, rollback and the existing `DEPLOYMENT_UPDATE_PLAN.md` steps. Note: the D43 hosted update is still waiting for the SSH rule to be updated |

### Open questions for the owner

1. **Ward boundaries:** use the OpenStreetMap 369-ward set (verified counts, ODbL, not official) now? Or wait until the official OpenCity KML is downloaded by hand through a browser?
2. **Test records:** mark the demo seed and the hosted demo users `academic_test` and hide them from public counts? This partly reverses D39's "no simulation labels". Test records would be labelled only to staff, as "Demo".
3. **Operating body:** model "who runs collection" per ward as configuration (recommended), given the unresolved BSWML ↔ corporation handover?
4. **Supervisor scope:** move from city-wide access (D39) to ward-assigned access by default?
5. **Routing engine:** evaluate self-hosted OSRM locally, or keep navigation links only?
6. **Manual downloads:** can someone save the OpenCity files by hand in a browser (369-ward KML, DWCC and processing-plant CSV, Karnataka centres KML, with licence screenshots)? They would then be parsed and checksummed the same way.

---

## 15. Source register

Local root: `data/raw/bengaluru_ops/` (gitignored). The full SHA-256 values are in each folder's `SHA256SUMS.txt`; prefixes are shown here. Accessed 6 December 2026.

### Governance (`governance/`)

| Code | Title | Publisher | Document date | URL / file | SHA-256 prefix |
|---|---|---|---|---|---|
| G1 | SOP for monthly C&T bills, BSWML/C&T/E-237221/2025-26 | BSWML CEO | 26 Aug 2025 | bswml.karnataka.gov.in/uploads/media_to_upload1756791686.pdf · `sop_ct_msw_2025-08-26.pdf` | 171363eb510616d6 |
| G2 | Methodology for C&T bill payment | BSWML | 23 Sep 2025 | …/media_to_upload1758868938.pdf · `ct_bill_payment_method_2025-09-23.pdf` | 4ff4bcf9d751292c |
| G3 | Roles of ZCs/JCs, BSWML, H&S | BBMP Chief Commissioner | 27 Aug 2024 | `roles_zc_jc_bswml_hs_2024-08-27.pdf` | cabd7ce1d316b460 |
| G4 | Roles of health and sanitation officers and staff (Kannada) | BBMP | 6 Aug 2024 | …/media_to_upload1756794222.pdf · `roles_hs_staff_2024-08-06.pdf` | 47e13e4ea621fcb2 |
| G5 | Subsumption of the SWM cell into BSWML | BBMP | 23 May 2024 | `subsumption_swm_cell_2024-05-23.pdf` | 0b518733f9199536 |
| G6 | Action for cleanliness and SWM (interim ZC role) | BBMP | 6 Aug 2025 | `action_cleanliness_swm_2025-08-06.pdf` | 1a2123ffb61dedf7 |
| G7 | Work allocation, COO / CGM | BSWML MD | 7 Jul 2025 | `work_allocation_coo_cgm_2025-07-10.pdf` | 31da8b1bb0d7ecdb |
| G8 | Naming of zones | GBA | 11 Sep 2025 | `naming_zones_gba_2025-09-02.pdf` | e607e23fac5d0b52 |
| G9 | Cadre strength of corporations under GBA | GBA | 20 Nov 2025 | …/media_to_upload1763986308.pdf · `cadre_strength_corps_2025-11-20.pdf` | da4e330acf4dbf64 |
| G10 | One tractor per division (Kannada) | BSWML CEO | 20 Sep 2025 | …/media_to_upload1758518467.pdf · `tractor_per_division_2025-09-20.pdf` | 58259ce2bf688e60 |
| G12 | Constitution of five corporations, Gazette 522 | UDD | 2 Sep 2025 | `udd_constitution_5_corps_b_2025-09-02.pdf` | 86112840e52e3197 |
| G13 | SWM under ESMA, UDD 451 MNY 2025 | UDD | 19 Sep 2025 | `udd_swm_esma_2025-09-23.pdf` | 5c554f39dcbdd1ec |
| G14 | Draft ward delimitation, UDD 290–293 | UDD | 30 Sep 2025 | `udd_ward_delimitation_*.pdf` | see SUMS |
| G15 | BSWML board page | BSWML | live | `page_*.html` | see SUMS |
| G16 | BSWML organisation chart | BSWML | about Feb 2026 | `bswml_org_structure_2026.jpg` | 4f187f7c0aa840eb |
| G17 | BSWML officers and Register Complaint pages | BSWML | live | bswml.karnataka.gov.in/174/register-complaint/en · `page_*.html` | see SUMS |
| G18 | Fund flow to BSWML | GBA | 13 Feb 2026 | `fund_flow_bswml_2026-02-13.pdf` | e5b98aa6568b86d1 |

### Workforce (`workforce/`)

| Code | Title | Publisher | Document date | URL / file | SHA-256 prefix |
|---|---|---|---|---|---|
| W1 | GO ನಅಇ 235 ಬಿಬಿಎಸ್ 2025, distribution of posts, Table 15 | Karnataka UDD (hosted by BSWML) | 1 Sep 2025 | bswml.karnataka.gov.in/uploads/media_to_upload1756965228.pdf · `bswml/distribution_posts_gba_20250901.pdf` | ed3fddfd… |
| W7 | SWM Rules 2026, S.O. 388(E) (gazette copy) | MoEFCC (hosted by MPCB) | 27 Jan 2026 | mpcb.gov.in/sites/default/files/standing_orders/SWM_2026.pdf · `swm_rules_2026/SWM_2026_mpcb.pdf` | 35dbc986… |
| W8 | CAG Karnataka Report 5 of 2014, chapter 4 (BBMP SWM 2008–13) | CAG | 2014 | cag.gov.in/…/Karnataka_Report_5_2014_chap_4.pdf · `cag/…` | 67fd68e4… |
| W-news | The News Minute (2016–2026), The Federal (2023), The South First (2025), Swarajya (2018), countryandpolitics.in (2025) | News | various | Not saved (copyright) | — |

### Fleet and facilities (`fleet_facilities/`)

| Code | Title | Publisher | Document date | URL / file | SHA-256 prefix |
|---|---|---|---|---|---|
| F2 | BBMP Form IV SWM annual report 2023-24, Annexure III of the CPCB reply in NGT OA 151/2025 (SZ), pp. 104–137 | BBMP, via CPCB / NGT | 28 Aug 2024 (filed 23 Nov 2025) | greentribunal.gov.in · `ngt_oa151_2025_cpcb_reply.pdf` | e45414b9… |
| F3 | Karnataka affidavit in OA 606/2018 (BBMP compliance annex 17 Jul 2021; State Urban SWM Strategy) | Government of Karnataka | 2021 | `ngt_oa606_2018_karnataka_affidavit.pdf` | 9e1767af… |
| F4 | = G10 | | | `bswml_deploy_tractor_division_20250920.pdf` | 58259ce2… |
| F5 | Tree-cutting disposal order (Kannada) | BBMP | 29 Aug 2024 | `bbmp_tree_cuttings_disposal_20240829.pdf` | 8cdd68fc… |
| F6 | Mechanical sweepers letter (Kannada) | UDD | 21 Nov 2025 | `udd_mechanical_sweepers_20251121.pdf` | 3f3eacfc… |
| F7 | SWM Rules 2026 (BSWML copy) | MoEFCC | 2026 | `swm_rules_2026_moefcc.pdf` | 4963ee30… |
| F8 | Compliance report on the Deputy CM review of 29 Jul 2025 (Kannada) | BBMP | 6 Aug 2025 | `bbmp_compliance_report_20250806.pdf` | e160105e… |
| F11 | C&D public notice, Kannur | BBMP | 29 Nov 2019 | `bswml_kannur_dh_notification.pdf` | fed7782b… |
| F13 | NGT order, OA 606/2018 | NGT | 18 Mar 2025 | `ngt_oa606_order_20250318.pdf` | 7be91264… |
| F20 | Invitation for tender: C&D 4 × 750 TPD PPP | BSWML | 31 Aug 2024 | `bswml_ift_cnd_4x750tpd_ppp_20240831.pdf` | eff0e571… |
| F21 | Proceedings, UDD ACS meeting on transfer stations | UDD | 16 Mar 2026 | `bswml_review_acs_udd_2026.pdf` | b25dcdaa… |
| F22 | BSWML bulk waste management page | BSWML | live | `bswml_page_bulk_waste_20261206.html` | 8c963f1b… |
| F23 | Circular to RWAs on bulk generators | BSWML | 6 Apr 2026 | `bswml_om_info_rwa_bwg.pdf` | b1d12738… |
| F25 | BSWML review proceedings | BSWML | 22 May 2026 | `bswml_review_20260522.pdf` | 0fb06b57… |
| F27 | BSWML company profile | BSWML | live | `bswml_page_company_profile_20261206.html` | 4d99af7e… |
| F12, F14, F15, F17–F19, F24 | Constructionworld (16 Jul 2026), TNM (2 May 2019; 27 Mar 2026), Asianet Newsable (23 May 2025; 7 Nov 2025; 20 Feb 2026), OneIndia (26 Aug 2025) | News | various | Not saved (copyright) | — |

### Datasets (`datasets/`)

| Code | File | SHA-256 prefix | Size |
|---|---|---|---|
| D1 | `osm_gba_corporations_wards/osm_gba_admin_boundaries_overpass.json` | b8c6c46b4bb48d19 | 6,427,235 B |
| D10 | `osm_bengaluru_waste_facilities/osm_waste_facilities_overpass.json` | fc0fe76edf82f9e5 | 24,013 B |
| D2 | `opencity_bbmp_waste_vehicle_manpower_ward/BBMP-Waste-Vehicle-Manpower-Ward-Level.pdf` | 09444d34faf151f3 | 141,476 B |
| D3 | `opencity_microplan_ward188/Microplan-Ward-188-Block-Data-Sheets.pdf` | 713d469bae421e5b | 1,240,778 B |
| D11 | `kspcb_msw_annual_report_2020_21/MSW_Annual_report-2020-21-27122021.pdf` | 85be2c84dfcc0c04 | 10,264,407 B |

**Correction to an earlier record:** `DATASET_AUDIT.md` (1 Dec 2026) recorded the ward manpower PDF (D2) as blocked with HTTP 403. On 6 Dec 2026 the same file downloaded from the OpenCity file store and was parsed. The audit should be updated when implementation starts.
