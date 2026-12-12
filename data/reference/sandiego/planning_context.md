# San Diego planning context for the rail model (as of 2026-12-12)

[S] = taken from a search-result summary, not from the fetched page. DERIVED = computed here. Project status and evidence are in `committed_projects_research.yaml`.

## 1. What planners propose

SANDAG adopted its 2025 Regional Plan in December 2025 [S]: about $125 billion to 2050, against $163 billion in the 2021 plan ([KPBS](https://www.kpbs.org/news/quality-of-life/2026/02/09/breaking-down-sandags-125-billion-spending-plan)). It moves money from new rail to Rapid bus and to improving existing lines. Costs below are in millions of 2024 dollars, from [Appendix A](https://www.sandag.org/-/media/SANDAG/Documents/PDF/planning/2025-regional-plan/chapters-and-appendices/2025-regional-plan-appendix-a.pdf).

| Project | Phase | Cost | New corridor? |
|---|---|---|---|
| Purple Line light rail: Mission Valley-City Heights-National City-Chula Vista-border | 2050 | 11,314 | Yes |
| Airport Transit Connection: airport-downtown | 2050 | 2,782 | Yes |
| Regional Rail 398: Camp Pendleton and UTC stations, Miramar Tunnel, grade separations | 2050 | 9,144 | Partly |
| SPRINTER: double track, grade separations, extension to North County Mall | 2050 | 1,950 | Partly |
| SPRINTER: double track and grade separations | 2035 | 796 | No |
| Streetcar: downtown-Golden Hill-North Park-Hillcrest | 2050 | 1,060 | Yes |
| Blue Line grade separations | 2035 / 2050 | 239 / 957 | No |
| Orange Line grade separations | 2035 / 2050 | 112 / 530 | No |
| Green Line grade separations | 2035 / 2050 | 113 / 788 | No |
| Purple Line north: Mission Valley-Kearny Mesa-UTC-Sorrento Mesa | Unconstrained | none given | Yes |
| Ocean Beach light rail spur | Unconstrained | none given | Yes |

By 2035 the plan runs the Blue, Orange and Green lines every 7.5 minutes all day, up from 15 minutes on Orange and Green.

### By corridor

- **Kearny Mesa, UTC and Sorrento Mesa** are large job centers. The adopted plan has no funded rail to Kearny Mesa or Sorrento Mesa; Rapid bus covers them instead. A model design that serves them matches the earlier Purple Line concept, not the adopted plan.
- **Mission Valley** already has the Green Line. It is the northern end of the adopted Purple Line.
- **City Heights and National City** are the strongest part of the Purple Line. SANDAG identified National City-Mission Valley (9.1 miles) as a minimum operable segment because of "relatively strong demand".
- **Airport** concepts all run to downtown, not to Old Town.

### Purple Line study, December 2024

The [study](https://www.sandag.org/-/media/SANDAG/Documents/PDF/projects-and-programs/transit/transit-projects/purple-line/purple-line-conceptual-planning-study-executive-summary-2024-12-05.pdf) assumed a fast, fully grade-separated line from National City to Sorrento Mesa, a little over 22 miles.

- Cost: $20.7 billion (elevated and tunnel) to $27.2 billion (mostly tunnel), in 2024 dollars, without real estate or financing. At 22 miles that is at most $585-770 million per km (DERIVED).
- Ridership: 25,700-29,100 a day in 2029 and 23,200-25,800 in 2050. National City-UTC (19.3 miles) carries almost as many (26,100-28,800), and National City-Mission Valley 15,800-18,600.

### Airport concepts, September 2026

From the [addendum summary](https://www.sandag.org/-/media/SANDAG/Documents/PDF/projects-and-programs/transit/airport-transit-connection/atc-concept-study-addendum-executive-summary-2026-09-11.pdf). Costs are 2025 dollars, midpoints, without right-of-way or escalation. Ridership is the 2050 forecast of daily boardings.

| Concept | Miles | Cost | Daily boardings | $M per route-km (DERIVED) |
|---|---|---|---|---|
| 6A Trolley to 12th & Imperial, mostly existing track | 3.89 | $1.5B | 8,800 | 240 (new track is much shorter, so higher) |
| 6B Trolley, extended trench | 3.89 | $3.1B | 8,800 | 495 |
| 8A People mover to Santa Fe Depot, elevated | 2.51 | $2.2B | 4,500 | 545 |
| 8B People mover to Santa Fe Depot, elevated and underground | 2.50 | $3.3B | 4,500 | 820 |
| 9A People mover to Convention Center, elevated | 3.45 | $2.6B | 5,800 | 470 |

## 2. Recent local cost: Mid-Coast Trolley

The Blue Line extension to UTC opened 21 November 2021 with 11 new miles and nine stations on a budget of about $2.17 billion ([SANDAG](https://www.sandag.org/projects-and-programs/transit/transit-projects/mid-coast-trolley)). That is about **$123 million per km** in nominal dollars, including vehicles if the budget covers them (not checked). In 2025 dollars it is about $154 million per km, using CPI from 2019, the middle of construction (DERIVED). About 4 miles are elevated and almost none is underground [S, FTA profile]. The figure is the budget; no audited final cost was found.

The planned lines above cost about three to five times as much per km (2025 dollars), because they are mostly tunnel or viaduct. Mid-Coast is the right comparison only for light rail along an existing rail or freeway corridor.

## 3. Large worksites missing from LODES

LODES excludes uniformed military. Counts are FY2025, from [SDMAC 2025 Military Economic Impact Report](https://rady.ucsd.edu/_files/info/military/2025-SDMAC-Report.pdf), Exhibit 6a (PDF page 8). Uniformed = Navy + Marine Corps + Coast Guard + active-duty medical (DERIVED sum). Civilians are listed for scale and should not be added without first checking LODES for federal jobs at the same blocks. Coordinates are from each installation's Wikipedia article.

| Installation | Uniformed | Civilian | lon, lat | Nearest rail |
|---|---|---|---|---|
| Naval Base San Diego (32nd Street) | 27,150 | 6,614 | -117.1300, 32.6848 | Blue Line: Pacific Fleet, Harborside |
| Naval Base Coronado | 25,674 | 4,341 | -117.2153, 32.6992 (North Island); -117.1606, 32.6755 (Amphibious Base) | None |
| Camp Pendleton (with air station and hospital) | 38,169 | 4,776 | -117.3875, 33.2148 | None at the main base |
| MCAS Miramar | 7,970 | 623 | -117.1417, 32.8678 | None |
| Naval Base Point Loma | 2,796 | 5,557 | -117.2447, 32.6769 | None |
| MCRD San Diego | 1,396 | 244 | -117.1972, 32.7419 | Blue and Green: Washington Street, Middletown |
| Naval Medical Center San Diego | 2,925 | 1,953 | -117.1458, 32.7250 | None adjacent |

All listed sites in the region total about 109,200 uniformed.

Limits on using these as jobs:
- Many people live on base or aboard ship, and ships deploy, so daily commuters are well below the headcount. No commuter share was found.
- Naval Base Coronado covers several sites and the report does not split them.
- Camp Pendleton is about 30 km across. One point misplaces most of its workers.
- MCRD counts appear to exclude recruits, who do not commute.
- Observed Trolley boardings at Pacific Fleet (543-686 in FY2025) and Harborside (892-940) are small next to 27,150 people. Adding the full headcount as ordinary jobs would overstate demand.

## 4. Cross-border riders at San Ysidro

LODES covers only workers living in the US, so residents of Mexico who work in San Diego are absent from the model's demand.

- **Pedestrians entering at San Ysidro:** 7,192,491 in FY2025, or 19,700 a day; 7,968,038 in calendar 2025, or 21,800 a day; 10,799,398 in 2019, or 29,600 a day (daily values DERIVED). Counts are northbound only and average all days, weekends included. Source: [BTS Border Crossing Entry Data](https://data.bts.gov/resource/keg4-3bc2.csv).
- **Otay Mesa pedestrians:** 3,179,526 in FY2025, or 8,700 a day. There is no rail there.
- **Trolley boardings at San Ysidro:** about 13,500 on an average FY2025 weekday, the highest of any station and 12% of all station boardings (`trolley_station_boardings_fy2025.csv`). MTS "estimates the overwhelming majority are pedestrians who cross from Tijuana" ([Voice of San Diego, 2022](https://voiceofsandiego.org/2022/07/25/could-an-elevated-trolley-be-the-answer-to-long-border-wait-times/)).
- **Cross-border workers living in Tijuana:** 34,520 in 2020 (38,036 in 2015), from Mexican census microdata ([Estudios Fronterizos, 2023](https://www.scielo.org.mx/scielo.php?script=sci_arttext&pid=S0187-69612023000100107&lng=pt&nrm=iso&tlng=en)). Press estimates run from 50,000 to 90,000 [S]. These workers use all modes and all crossings.
- **Trip purpose:** 52% of surveyed Mexico residents crossed mainly to shop. Those crossing for work did so 4.3 weekdays a week. At San Ysidro, 7% of trips involved the Trolley, counting car crossers too ([SANDAG, 2021](https://www.sandag.org/-/media/SANDAG/Documents/PDF/data-and-research/applied-research-and-performance-monitoring/surveys/infobits-crossborder-travel-into-the-san-diego-region-2021-01-01.pdf)).

San Ysidro station and the port of entry are at about -117.0298, 32.5444 ([Wikipedia](https://en.wikipedia.org/wiki/San_Ysidro_Transit_Center)).

**For the model:** treat San Ysidro as an external gateway with observed boardings. If it is left out, the model will underpredict the Blue Line's southern end, and calibrating to the full system total will push those trips onto other stations.
