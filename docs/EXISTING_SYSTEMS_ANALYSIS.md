# Existing systems

Status labels used here: documented, proposed, verified deployed, unverified, unknown. "Unknown" means this session did not establish the capability. It does not mean the city lacks it.

## Sources opened or attempted on 1 December 2026

- BSWML home, board, complaint, and office-order pages were opened. Home: [https://bswml.karnataka.gov.in/en](https://bswml.karnataka.gov.in/en). The board page cites GO UDD 256 MNY 2020 dated 05.03.2021 and lists directors connected to the Greater Bengaluru Authority and the city corporations. Complaint page: toll-free 1533 and WhatsApp chatbot 9448197197 ([complaints](https://bswml.karnataka.gov.in/174/register-complaint/en)). Office orders list an item titled "SOP for collection & transportation of MSW" dated 26.08.2025 ([orders](https://bswml.karnataka.gov.in/159/office-orders-&-circulars/en)). The SOP file was not opened. Officer pages name deputy general managers for East, West, North, South, and Central city corporations.
- The BBMP microplan method page was opened and describes the 2017 block method ([microplan](https://apps.bbmpgov.in/SWM/Home/Forms/swmplan.aspx?Page=Microplan)).
- The BBMP SWM statistics site returned HTTP 504: [https://site.bbmp.gov.in/departmentwebsites/swm/](https://site.bbmp.gov.in/departmentwebsites/swm/). Indexed text, not a live fetch, shows historical citywide counts and conflicting compactor totals of 593, 618, and 625. Those counts are unverified against the live page.
- Fix My Street returned HTTP 504: [https://site.bbmp.gov.in/departmentwebsites/BBMPIT/fms.html](https://site.bbmp.gov.in/departmentwebsites/BBMPIT/fms.html). Capabilities unknown.
- The Hindu, 20 November 2025, reports that BBMP ceased on 2 September 2025 and that the 19 November 2025 notification created 369 wards: Central 63, North 72, East 50, South 72, West 112 ([article](https://www.thehindu.com/news/national/karnataka/karnataka-govt-notifies-369-wards-delimitation-for-five-bengaluru-corporations/article70300300.ece)). This is a news report. The gazette was not inspected. OpenCity lists a 369-ward KML that was not downloaded ([dataset](https://data.opencity.in/dataset/gba-wards-delimitation-2025)).
- NIUA ICCC, Swachhata-MoHUA, public GPS feeds, geofencing, biometric attendance, and blackspot cameras were not opened. Their presence or absence is unknown.

## Comparison

| Function | What this session could support | SwachhaSetu |
| --- | --- | --- |
| Complaint intake | Documented on the BSWML page as phone and WhatsApp. Fix My Street unknown after HTTP 504. | Academic in-app report. It is not sent to a government endpoint. |
| Ward and fleet statistics | 2017 microplans exist on OpenCity. The live BBMP statistics page timed out. | Imports a cited historical extract and labels it historical. |
| Vehicle tracking and attendance | Not established as a public feed. Municipal documents may describe them. Unknown here. | Simulated and labelled. |
| Route optimization | Not established from the pages opened. | Supervisor-approved proposals from OR-Tools. |
| Sanitation team plus vehicle repair | Not established from the pages opened. | Essential planner, with an independent validator. |
| Waste-object detection on a citizen photo | Not established from the pages opened. | Essential advisory detector. |
| Duplicate merge | Unknown. | Supporting candidates. A person merges. |

SwachhaSetu does not claim that BSWML or the city corporations lack an internal planner, tracker, or camera system. It claims only that those systems were not available as inspectable public data for this study, and that the prototype is a separate academic tool.
