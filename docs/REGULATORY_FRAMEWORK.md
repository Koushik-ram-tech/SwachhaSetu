# Regulatory framework

Modelling a rule is not a compliance certificate. The prototype does not operate a municipal service.

## Solid Waste Management Rules, 2026

The Ministry of Environment, Forest and Climate Change notified the Solid Waste Management Rules, 2026, S.O. 388(E), on 27 January 2026. They come into force on 1 April 2026 and supersede the 2016 rules except for things already done. PIB summary: [28 January 2026 release](https://www.pib.gov.in/Pressreleaseshare.aspx?PRID=2219676). The gazette text used here is the copy published by the Maharashtra Pollution Control Board: [SWM Rules 2026 PDF](https://mpcb.gov.in/sites/default/files/standing_orders/SWM_2026.pdf). The eGazette viewer linked from the PIB note was not opened. The MPCB copy's short-title paragraph matches the PIB account.

Rules read from that copy and used in the design:

- Waste generators segregate four streams: wet, dry, sanitary, and special care.
- Urban local bodies arrange door-to-door collection of those streams, including from slums and informal settlements.
- Collection vehicles are required to keep wet and dry waste separate and to provide for sanitary waste, special care waste, and horticultural or agricultural waste.
- Local bodies educate workers and supervisors to collect and transport segregated waste without mixing during primary and secondary movement.
- The operator of a facility provides and uses personal protective equipment, including uniform, fluorescent jacket, hand gloves, raincoat, appropriate footwear, and masks.
- The rules do not cover industrial, hazardous, biomedical, electronic, battery, or radioactive waste, which have separate rules.
- Bulk waste generators are defined in the PIB note by floor area, water use, or 100 kg per day. They are out of the pilot's household-block model unless a later source identifies one inside the study area.

Design consequences:

- Stream is a hard compatibility field on tasks, vehicles, and facilities.
- A historical "mix waste" label is stored as historical practice. A simulated day that claims to follow the 2026 rules does not assign mixed waste to a vehicle that is marked stream-separated, and it does not relabel the 2017 sheet.
- Construction debris, which dominated the Shwetmala dump composition, is not given to a normal auto-tipper.
- Special care and possible hazardous waste are sent to manual review.
- PPE is a recorded requirement on waste-handling assignments. Approval fails if the requirement is missing. The software cannot observe the workplace.

## Instruments not finished

The historical BBMP solid waste bye-law PDF on India Code was not compared in this session with the Greater Bengaluru Governance Act, 2024 or with any bye-law notified by the new corporations. Bye-law currency is blocked, not assumed. The 26 August 2025 BSWML collection SOP is listed and was not opened. Draft rules are not treated as the 2026 rules. The 2026 rules are the notified text above.

The November 2017 BBMP manual quotes Karnataka High Court directions about ward solid-waste plans. The court order was not read from the court record. The manual is evidence of what BBMP published in 2017, not a substitute for the order.
