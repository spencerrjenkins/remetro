# Reference parameters for the DC metro sketch-planning model

Everything in this folder was compiled on **2026-12-10**. Each value is tied to a URL that was actually fetched on that date. Values that could not be sourced are marked **ASSUMPTION** and come with a range and the reasoning behind it.

## Files

| File | Contents |
|---|---|
| `capital_costs_reference.csv` | 327 rail construction projects: all US and Canada rows from the Transit Costs Project (TCP), every TCP row for UK/FR/ES/IT/DE/JP/KR/TR, and 18 US rows sourced from agency documents. Costs are escalated to 2025 USD with CPI-U. |
| `transitcosts_raw.csv` | Official TCP dataset from NYU UltraViolet (`Merged-Costs-1-4.csv`, 884 rows, 2023 $). |
| `transitcosts_live_gsheet_raw.csv` | CSV export of the live TCP Google Sheet (about 1,216 rows, 2025 $). Header is on row 2. |
| `transitcosts_raw_README_ultraviolet.md`, `transitcosts_LICENSE_NOTE.txt` | Data dictionary, plus the license (CC BY-NC 4.0) and the required citation. |
| `operations_reference.yaml` | WMATA ridership, NTD statistics, rolling stock, dwell times, system facts, trip purpose, time-of-day split, peer operating costs, value of travel time (VTTS) and discount rates. |
| `data_sources.yaml` | Download endpoints, tested on 2026-12-10: MWCOG activity centers and forecasts, county points of interest, WMATA station ridership, Overpass, TIGER/Line and the ACS summary file. |
| `ntd_ts21_heavy_rail_extract.csv` | NTD TS2.1 rows for HR/DO at WMATA, MARTA, BART, MBTA, SEPTA, CTA and NYCT, 2015–2025, in long format. |
| `wmata_portal_*_snapshot_2026-12-10.csv` | WMATA Ridership Data Portal CSV exports: station entries, and station entries by time period. |

## Key parameters

| Parameter | Value | Unit | Source | Confidence | Recommended use |
|---|---|---|---|---|---|
| WMATA rail avg weekday trips, FY2019 | 610,000 | entries/weekday | [WMATA Q4 FY19 Performance Report](https://www.wmata.com/about/records/scorecard/upload/Q4FY19-Metro-Performance-Report.pdf), pdf p.7 (the source text reads "610,00") | high | Pre-pandemic calibration target |
| WMATA rail avg weekday trips, CY2019 | 626,000 | entries/weekday | [WMATA release, republished](https://www.masstransitmag.com/rail/press-release/21121847/wmata-washington-metropolitan-area-transit-authority-wmatas-metrorail-ridership-grew-by-20000-trips-per-weekday-in-2019) | med-high | Pre-pandemic peak |
| WMATA rail avg weekday trips, FY2023 | 303,000 | entries/weekday | [FY23 Performance Report](https://www.wmata.com/about/records/upload/MetroPerformanceReport_FY23Q4_1Report_20230922.pdf), pdf p.9 | high | Trend only. Counting changed in January 2023 (tap only before, tap plus non-tap after). |
| WMATA rail avg weekday trips, FY2024 | 389,000 | entries/weekday | [FY24 Service Excellence Report](https://www.wmata.com/content/dam/wmata-com/migrated-assets/about/board/meetings/board-pdfs/upload/3a-fy24-annual-service-excellence-report.pdf), pdf p.15 | high | Trend |
| WMATA rail avg weekday trips, FY2025 | 438,000 | entries/weekday | [FY25 Service Excellence Report](https://www.wmata.com/content/dam/wmata-com/migrated-assets/about/board/meetings/board-pdfs/upload/3b-fy2025-annual-service-excellence-report.pdf), pdf p.10 | high | **Main current calibration target** |
| WMATA rail avg weekday trips, FY2026 Q1–Q3 | 456,000 | entries/weekday | [FY26 Q3 SER](https://www.wmata.com/content/dam/wmata-com/board-affairs/execcommtgs_ba_2026/may%202026%20meetings/3A-FY-26-Q3-Service-Excellence-Report-vF.pdf), pdf p.10 | high | Latest partial year |
| WMATA rail weekday entries, portal default view (data through 2026-12-03) | 495,724 | entries/weekday | [Ridership portal CSV](https://exttabanalytics.wmata.com/views/RidershipDataPortal-MetroRailRidershipSummary/AvgTotalDailyEntriesbyStation.csv) | med | Station-level distribution. The averaging window is not stated. |
| Annual / avg-weekday ratio | 316 (FY23–25); 287 (FY19) | days | Derived from the rows above and from NTD | high | Annualizing weekday demand |
| NTD WMATA HR unlinked trips, RY2025 (= FY2025) | 179,589,512 | UPT/yr | [NTD TS2.1 (npsm-38gk)](https://data.transportation.gov/resource/npsm-38gk.json) | high | Comparing with other agencies. NTD counts are about 1.30× WMATA entries. |
| NTD WMATA HR passenger miles, RY2025 | 959,561,506 | PMT/yr | same | high | Average trip length is 5.34 mi |
| NTD WMATA HR vehicle revenue miles / hours, RY2025 | 95,577,792 / 4,093,662 | car-mi, car-hr | same | high | Calibrating service supply |
| NTD WMATA HR operating expense, RY2025 | 1,793,514,936 | USD | same | high | |
| **NTD WMATA HR opex per VRH** | **438.12 (2025); 399.65 (2024); 465.76 (2023); 303.38 (2019)** | USD per car revenue-hour | Derived from TS2.1 | high | O&M cost model: about $438 per car-hour in 2025 $ |
| NTD WMATA HR, RY2019 | UPT 228,974,810; PMT 1,313,511,151; VRM 85,106,645; VRH 3,667,616; opex $1,112,675,403; DRM 234.2 | various | TS2.1 | high | Pre-pandemic baseline |
| Peer HR opex per VRH, 2025 | MARTA 417; BART 409; MBTA 309; SEPTA 246; CTA 185; NYCT 298 | USD/VRH | TS2.1 | high | Sensitivity range for the O&M cost model |
| Directional route miles | 256.2 (about 128.1 route mi) | mi | NTD [wwdp-t4re](https://data.transportation.gov/resource/wwdp-t4re.json) | high | Network size check |
| Stations / lines / route miles (Dec 2026) | 98 / 6 / 128 | count, mi | [WMATA All About Metro](https://www.wmata.com/about/all-about-metro.html); NTD k9se-yvyg | high | Real-network benchmark |
| Station types | 47 underground, 43 at-grade, 8 elevated | count | NTD [wfz2-eft6](https://data.transportation.gov/resource/wfz2-eft6.json) RY2025 | high | Benchmarking the grade mix |
| Car length / max train length | 75 ft / 8 cars (600-ft platforms) | ft, cars | [Fleet Mgmt Plan Rev 6](https://www.wmata.com/content/dam/wmata-com/migrated-assets/initiatives/plans/upload/metrorail-fleet-management-plan.pdf), pdf pp.10, 29, 39 | high | Train capacity |
| 7000-series seats | A car 62, B car 68 (average 65) | seats/car | FMP Fig 3-2; LTK white paper Table 11 | high | |
| 7000-series maximum (crush) load | 232 | pax/car | [LTK Capacity White Paper 2015](https://web.archive.org/web/20200618112925/https://planitmetro.com/wp-content/uploads/2016/12/C3788_WMATA-Core-Capacity_20151130.pdf), Table 11 (pdf p.40) | high | Crush capacity: 8 cars × 232 = 1,856 |
| Planning load standard | 100 | pax/car (peak-hour average at the max-load point) | FMP pdf p.23 (Board Res. 2012-29) | high | Design capacity: 8 cars × 100 = 800 per train |
| Initial acceleration / service brake | 2.8 / 2.2 | mph/s (1.25 / 0.98 m/s²) | LTK Table 11 | high | Run-time model |
| Vehicle max speed / top ATC speed command | 80 / 75 | mph | LTK Table 11; ATC command list | high | Cap cruise speed at 75 mph (≤65 is more realistic) |
| NTD average operating speed | 23.35 | mph (including dwells) | NTD wwdp-t4re RY2025 | high | Check modeled speeds against this |
| 8000-series seats, crush load and performance | NOT FOUND | — | [8000-series board update](https://www.wmata.com/content/dam/wmata-com/migrated-assets/about/board/meetings/board-pdfs/upload/3b-8000-series-update.pdf) | — | **ASSUMPTION:** same as the 7000-series. The 8000 has open gangways and its first pilot cars are due June 2027. |
| Dwell time | 30 s (ordinary), 45 s (transfer). Observed 90th percentile: 30.3 / 39.8 s. Busy core stations: about 60 s. | s | LTK white paper pdf pp.6, 45 | high | Run-time model |
| Weekday entries by time period | AM 29.8%, Midday 20.9%, PM 36.9%, Evening 12.2%, Late night 0.3% | share of entries | [Portal CSV by period](https://exttabanalytics.wmata.com/views/RidershipDataPortal-MetroRailRidershipSummary/AvgDailyEntriesbyStation.csv) | med | Peak-hour factors |
| Trip purpose (destination), weekday all day | Home 47%, Work 35%, Personal 7%, Meal/groceries 5%, School 3%, Medical 2% | % | 2022 Metrorail survey, in [WMATA/MDOT report](https://dlslibrary.state.md.us/publications/Exec/MDOT/TR7-708_2025.pdf) pdf p.7 | high | |
| Trip purpose (destination), AM peak | Work 83% | % | same | high | |
| Home-based-work share of weekday rail trips | 60–70% | % | **ASSUMPTION**, derived from the destination shares above | low-med | Split commute vs. non-commute demand |
| VTTS, personal/commute (in-vehicle) | 20.10 | 2024 $/person-hr | [USDOT BCA Guidance 2026](https://connect.ncdot.gov/resources/BIP2026-Div04/Documents/Benefit%20Cost%20Analysis%20Guidance%202026%20Update%20(Final).pdf) Table A-2, pdf p.40 (official URL is on transportation.gov, which returns 403 to scripts) | high | User benefits |
| VTTS, all purposes / walk-wait-transfer | 21.80 / 40.20 | 2024 $/person-hr | same | high | Access and wait time is valued at 2× |
| VTTS method (USDOT VOT guidance, Rev. 2, 2016 Update) | Local personal = 50% of hourly median household income (range 35–60%); $13.60 in 2015 $ | — | [2016 VOT guidance, Wayback copy](https://web.archive.org/web/20231224210604id_/https://www.transportation.gov/sites/dot.gov/files/docs/2016%20Revised%20Value%20of%20Travel%20Time%20Guidance.pdf) | high | Methodology. No newer standalone revision exists. |
| Discount rate, USDOT BCA 2026 | 7% real; discount to 2024 | — | BCA 2026, pdf p.13 | high | Base case |
| Discount rate, OMB A-94 (Nov 2023) | 3.1% real (2.0% if certainty-equivalent) | — | [A-94 Appendix D](https://www.whitehouse.gov/wp-content/uploads/2023/11/CircularA-94AppendixD.pdf) | high | **Revoked 2025-04-08** by [OMB M-25-23](https://www.whitehouse.gov/wp-content/uploads/2025/02/M-25-23-Rescission-and-Reinstatement-of-Circular-No.-A-94.pdf), which reinstated the 1992 A-94 (7%). Use 3.1% only as a sensitivity case. |
| Cost escalation index | BLS CPI-U (CUUR0000SA0) annual averages. 2025 = 321.943 (11-month average; October 2025 was not collected). | index | [BLS API](https://api.bls.gov/publicAPI/v1/timeseries/data/); [BLS shutdown FAQ](https://www.bls.gov/cpi/additional-resources/2025-federal-government-shutdown-impact-cpi-faq.htm) | high | Factor = 321.943 / CPI(cost year). Example factors: 2011 1.4312, 2015 1.3583, 2018 1.2821, 2020 1.2439, 2022 1.1001, 2023 1.0566, 2024 1.0263. |
| MWCOG Activity Centers (Round 10.0, 145 polygons) | [GeoJSON query](https://gis.mwcog.org/wa/rest/services/DCPS/Regional_Activity_Centers/MapServer/0/query?where=1%3D1&outFields=*&f=geojson) | — | gis.mwcog.org (tested 200) | high | Demand attractors. The circles are symbolic, so use centroids. |
| MWCOG Cooperative Forecast Round 10.1 (3,675 TAZs; HH/POP/EMP 2020–2050) | `.../RTDC/CooperativeForecast/MapServer/0` | — | gis.mwcog.org (tested) | high | Land-use inputs for future years |

## Capital costs: method and headline statistics

**Columns.** These follow the requested schema, plus `mode_basis`, `cost_nominal_local_m`/`currency`, `cost_basis`, `cpi_factor_to_2025`, `cost_2025_musd_per_km`, `tcp_real_cost_2025_musd` (TCP's own 2025 figure, for comparison), `includes_rolling_stock`, `includes_finance` and `data_source`. TCP rows do not include underground station counts.

**TCP rows.** `cost_nominal_musd` is TCP's PPP-converted USD in the cost year. `cost_2025_musd` = that value × CPI-U(2025) / CPI-U(cost year). The results match TCP's own 2025-dollar column to within about 0.1%, except where TCP treats 2024 as the base year (for example SAS Phase 2).

**Agency rows (18, data_source = agency).** These are the most recent official totals in year-of-expenditure (YOE) dollars. Construction midpoint is the escalation base year (an ASSUMPTION). Cost years after 2025 get a factor of 1.0, which slightly overstates their real 2025 cost. Many agency totals **include rolling stock and finance charges**, which TCP excludes; the flags show which. The Purple Line has three rows: FFGA $2.41B, design-build $3.4B, and a lifetime P3 figure of $9.85B that includes 30 years of operations and maintenance. **Do not use the P3 row for capital calibration**; its per-km value is left blank.

**Mode.** US and Canada rows were classified by hand. Peer-country modes use a heuristic: TCP's RR flag marks commuter rail, and line names containing tram/LRT/monorail/DLR etc. mark light rail. TCP does not distinguish metro from LRT.

**Median 2025-USD cost per route-km, US heavy rail, by tunnel share:**

| Set | <20% tunnel | 20–80% | ≥80% tunnel |
|---|---|---|---|
| US HR, TCP rows | **$219M/km** (n=5; range 86–456) | n=0 | **$1,271M/km** (n=7; range 570–2,743) |
| US HR, agency rows | $225M/km (n=4; range 191–415) | n=0 | $1,320M/km (n=7; range 744–2,718) |
| US+CA HR, TCP rows | $192M/km (n=9) | $818M/km (n=2) | $848M/km (n=14) |
| Peer HR (UK/FR/ES/IT/DE/JP/KR/TR), TCP rows | $91M/km (n=15) | $148M/km (n=20) | $182M/km (n=166) |

WMATA's own recent projects: Silver Line Phase 1 is about $227–239M/km and Phase 2 about $212–219M/km (2025 $; mostly elevated or at-grade in the median).

## Not found, or low confidence

- **Calendar-year 2025 and 2026 year-to-date WMATA average weekday ridership:** no single published figure was found. The FY2026 full-year (Q4) Service Excellence Report was not found online either. Use the monthly snapshots and the portal view instead.
- **8000-series** seats, crush load and performance: not published in the documents fetched.
- **Purple Line current total capital cost:** no official single figure exists. ASSUMPTION: $4.0–4.5B including owner costs, LRVs and the settlement.
- **Second Avenue Subway Phase 2** updated estimate: redacted in the FTA monitoring reports. The FFGA figure is $7.70B and the risk is upward.
- **7 Line extension:** $2.4B comes from WSP and the trade press. No official final-cost document was found.
- **Grade splits** for Silver Line, Berryessa, Northgate and East Link were not confirmed from agency sources.
- **MWCOG Regional Travel Survey 2017/18 trip-purpose tables and the Cooperative Forecast Excel files:** mwcog.org blocks scripted access (403). The REST layer is the working alternative.
- **Census API data queries** now require a free key. Use the summary-file `.dat` files instead.
- **The WMATA portal's averaging window** is not stated.

## Licensing

TCP data is **CC BY-NC 4.0**. Cite Levy, Goldwyn, Ensari & Chitti (2025), https://doi.org/10.58153/9wnjp-kez15. NTD, Census, BLS and USDOT data are US federal public domain. OSM data is ODbL. WMATA portal exports are public, with no license stated.
