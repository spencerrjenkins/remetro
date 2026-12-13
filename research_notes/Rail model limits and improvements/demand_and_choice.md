# Demand and mode choice: limits of commute-only, binary-logit rail modeling, and fixes with open US data

Researched 2026-12-12. Evidence tags: **[V]** = read in the source document or its published abstract, or returned by the live data/API; **[S]** = seen only in a search-result extract, not opened, so verify before quoting. Items tagged "old" predate 2020. FTA, GAO (partly), ScienceDirect, SSRN, NAP and Sage blocked automated reading, so several FTA figures are cited through GAO or are [S]. Model facts (kappa, beta, station fit) come from the repository's docs/METHODS.md, docs/VALIDATION.md and docs/regions/sandiego.md.

## 0. Summary: which weaknesses matter most, and what to do

### Takeaway
Three changes matter most: (1) segment demand by purpose and car ownership, (2) add competing car and bus level of service, and (3) pivot to observed station or OD ridership. Together these are essentially what FTA's STOPS does, and public data support all of them. In Washington and the Bay Area, kappa is almost exactly explained by return trips plus survey work shares. In San Diego it is not: about a 3.6x gap remains, so the San Diego problem is missing riders and weak identification as well as missing purposes.

### Cited Findings
- Current kappa values and fits: see repository docs. Work shares used below: Washington 65% work (35% non-work) — [WMATA board item](https://wmata.com/about/board/meetings/board-pdfs/upload/3A-Fleet-of-the-Future-Design-Review.pdf) [V]; BART 66% weekday — [BART 2024 survey](https://www.bart.gov/sites/default/files/2025-05/CS2024_Report_050225.pdf) [V]; San Diego Trolley 37.3% home-work — [SANDAG 2023 onboard survey](https://www.sandag.org/-/media/SANDAG/Documents/PDF/data-and-research/applied-research-and-performance-monitoring/surveys/2023-onboard-transit-survey-report.pdf) [V].
- STOPS uses three purposes, car-ownership strata, highway impedances and station-count adjustment, and it makes home-based-other flows by scaling work flows — [FTA STOPS slides, 2014](https://planfortransit.com/wp-content/uploads/downloads/2014/06/STOPS.pdf) [V, old].

### Inferences
**Decomposing kappa (own arithmetic).** Expected kappa = 2 (there and back) / work share.

| Region | 2 / work share | kappa in model | Residual |
|---|---|---|---|
| Washington | 2/0.65 = 3.1 | 3.0 | 1.0 |
| Bay Area (BART share used as proxy for all rail) | 2/0.66 = 3.0 | 2.7 | 0.9 |
| San Diego | 2/0.373 = 5.4 | 19.4 | **3.6** |

- The residual mixes many things: commuters who do not travel every day (pushes it below 1), boardings counted instead of trips, riders absent from LODES/ACS (Mexico residents are 16.6% of Trolley riders, a factor of only 1.2), and ACS "usual mode" coding. The close match in Washington may therefore be partly luck.
- A correct residual of about 1 in two regions does **not** mean non-work trips are in the right *places*. Kappa puts them on commute OD pairs, which is why Smithsonian is modeled at 6% of observed.
- Cross-check: 128,083 Trolley boardings x 37.3% is about 48,000 home-work boardings a day, or about 24,000 daily round-trip commuters (upper bound, since transfers count twice). The model finds about 7,060 for all rail.

**Ranked weaknesses and fixes.** Effort is in person-time for one developer who knows this codebase. Effort and gain are researcher judgment unless a number is cited.

| Rank | Weakness | Fix with open data | Effort | Expected gain | Confidence |
|---|---|---|---|---|---|
| 1 | Non-work trips placed on commute OD pairs | Add home-based-other and non-home-based matrices; control totals from published onboard-survey shares; separate purpose constants | 2–4 weeks | Large for San Diego and for museum/airport/event stations; moderate elsewhere | High on need, medium on gain |
| 2 | No car or bus level of service | Car and bus skims (r5py/R5 or OSRM + GTFS); move to nested or multinomial logit (car, bus, rail, walk) | 4–8 weeks | Addresses trips that are too short (16.6 vs 25.0 min), missing bus-to-rail switching and the Purple Line result | High on direction |
| 3 | Absolute prediction with one scale factor | Pivot: keep observed station (or BART OD) trips as base, apply only modeled *change*; station-group and per-system factors, shrunk to 1 | 1–2 weeks | Removes base-year station error on existing lines by construction; no gain for greenfield networks | High |
| 4 | One average traveler; zero-car share enters only as a shifter | 0-car vs 1+-car segments (STOPS style), low-wage segment from LODES | 1–2 weeks | Large where riders are transit-dependent (36% of Trolley riders have no car) | High |
| 5 | Wait capped at 10 min, so every headway beyond 20 min costs the same | Half headway to about 10 min, then about one third of each extra minute; no cap at untimed transfers | 1–2 days | Corrects direction for COASTER/SPRINTER; gives frequency upgrades value | High |
| 6 | Special markets (border, airport, visitors, military) | Exogenous generators pinned to counts | 1–2 weeks per region | Essential at a few stations; small elsewhere | High |
| 7 | No parking supply or price | Parking capacity limit on drive access | About 1 week | Fixes over-predicted park-and-ride stations (2–3x in VALIDATION §6) | Medium |
| 8 | LODES errors | CTPP blend/raking to ACS, telework factor, headquarters screening | 1–2 weeks | Moderate; removes some systematic bias, not noise | Medium |
| 9 | Point forecasts | Reference-class band from US outcomes (§7) | 1–2 days | Honest uncertainty | High |
| 10 | Fixed land use | Scenario only | Days | Small in the first decade on average | Medium |

- Suggested order: 5, 9, 3, 4, 1, 6, 7, 2, 8, 10. This puts cheap fixes first. Item 2 is the most important structural change and should be decided early because it changes estimation.
- Minimum viable version for a light-rail region: purpose matrices + 0-car segment + border/airport generators + per-system factors + corrected wait.

### Gaps
- No published study isolates how much each fix improves a sketch model. Ablation tests in this repository (station r, MAPE, trip length, transfer rate, Purple Line boardings) would be the best evidence.

## 1. How large are non-commute shares of US rail trips?

### Takeaway
About one third of Metrorail and Caltrain trips, 40% of BART trips, and roughly 60% of San Diego Trolley trips are not commutes. Commuting is a minority of light-rail travel and still a majority on heavy and commuter rail. The shift since 2019 is largest on the latter.

### Cited Findings

| System (type) | Survey | Commute share | Pre-pandemic | Source |
|---|---|---|---|---|
| Metrorail (heavy) | Latest rail passenger survey as of 2023 (probably 2022) | 65% (35% non-work) | 80% | [WMATA](https://wmata.com/about/board/meetings/board-pdfs/upload/3A-Fleet-of-the-Future-Design-Review.pdf) [V] |
| BART (heavy) | 2024, n=4,408 | 59% all days; 75% weekday peak, 57% weekday off-peak, 66% weekday, 21% weekend | 70% (2018); 61% (2022) | [BART](https://www.bart.gov/sites/default/files/2025-05/CS2024_Report_050225.pdf) [V] |
| Caltrain (commuter) | Fall 2025, n=3,622 | 67% all; 84% peak, 61% off-peak, 15% weekend | 81% (2019); 61% (2022) | [Caltrain](https://www.caltrain.com/media/37005) [V] |
| San Diego Trolley (light) | 2023 | 37.3% home-work (+3.1% work-other) | All transit: 34.2% in 2015 vs 35.0% | [SANDAG](https://www.sandag.org/-/media/SANDAG/Documents/PDF/data-and-research/applied-research-and-performance-monitoring/surveys/2023-onboard-transit-survey-report.pdf) [V] |
| SPRINTER (hybrid rail) | 2023 | 30.1% (home-school 20.8%) | n/a | same [V] |
| COASTER (commuter) | 2023 | 42.1% (home-recreation 26.1%) | n/a | same [V] |
| UTA, all modes (bus, light, commuter rail) | 2024 | 37% home-based work | 42% (2019) | [UTA](https://www.rideuta.com/-/media/Files/Projects-and-Studies/Planning/UTA_2024_OD_Final_Report1.pdf) [V] |
| Newark Light Rail | Nov 2022–Feb 2023 | About 35% had work as destination (different definition) | n/a | [NJDOT](https://www.njdottechtransfer.net/wp-content/uploads/2025/01/FHWA-NJ-2024-004.pdf) [S] |

- Caltrain's work share rose from 61% to 67% between 2022 and 2025, so commuting is partly returning; 42% of riders "always" use it to get to work — [Caltrain](https://www.caltrain.com/media/37005) [V].
- Full Trolley breakdown: home-work 37.3, home-other 23.9, home-recreation 13.6, home-school 10.8, other-other 6.6, work-other 3.1, home-medical 2.9, school-other 1.8 — SANDAG, Table 3 [V].
- Trolley rider profile: 36.2% have no household vehicle (COASTER 14.0%); 79.7% walk to their first stop; only 4.6% drive and park (COASTER 25.1%); 34.3% of trips involve at least one transfer; 16.6% live in Mexico — SANDAG, Tables 5, 9, 27, 29 [V].
- Washington's morning peak is still 83% work — [Maryland DOT report, 2025](https://dlslibrary.state.md.us/publications/Exec/MDOT/TR7-708_2025.pdf) [S].
- A replication of a Metrorail station-to-station model with 2022 farecard data found that the effects of jobs within half a mile, parking, bus lines and income had fallen since 2014, "sometimes drastically", with weaker fit — [Chapman et al. 2025, Case Studies on Transport Policy](https://www.sciencedirect.com/science/article/pii/S2213624X25000318) [V, abstract]. Destination-job coefficient 0.753 (2014) to 0.319 (2022), period not labeled in the extract [S].

### Inferences
- Work shares are not comparable to the decimal: San Diego and UTA classify by both trip ends, while BART, Caltrain and WMATA ask for main purpose.
- The 40-km feeder range fits San Diego badly: about 80% of Trolley riders walk to their first stop.
- ACS 2020–24 and 2022-era surveys mix pandemic and recovery conditions. Recalibrate when WMATA's next survey (three-year cycle, so about 2025) is published.

### Gaps
- No single current national table by rail mode was found. APTA's *Who Rides Public Transportation* (2017) pools 2008–2015 surveys (just under 50% work for all transit) — [press release](https://www.masstransitmag.com/home/press-release/12312370/american-public-transportation-association-nearly-90-of-public-transit-trips-impact-economy-through-work-commute-and-consumer-spending) [S, old].
- No WMATA 2022 table splitting non-work purposes by station was found, and no purpose table for Muni Metro or VTA.

## 2. LODES limitations and published corrections

### Takeaway
LODES is a job-address link file, not a trip table. It sends too many workers too far: 54.9% work in their home county in LODES against 72.5% in ACS. The main published remedies are aggregation, blending with ACS/CTPP, and splitting modes with ACS shares. No published post-pandemic telework correction for LODES was found.

### Cited Findings
- Within-county commuting is 54.9% in LODES vs 72.5% in ACS. Linked microdata point to workplace location, not job coverage, as the main cause — [Green, Kutzbach & Vilhuber 2017](https://www2.census.gov/ces/wp/2017/CES-WP-17-34.pdf) [V, old].
- About 44% of LEHD jobs are at multi-establishment employers, and outside Minnesota the worker's establishment is imputed with a model fitted to Minnesota data that favors larger and closer sites — [Foote 2025, LODES Methodology Report](https://www2.census.gov/library/working-papers/2025/adrm/ces/CES-WP-25-52.pdf) [V].
- Headquarters reporting: non-reporting of multiple sites is "especially common with state and local governments and school districts", and then all workers are put at the main address. Nationally 5.6% of multi-unit employers, with 4.45% of multi-unit employment, do not comply — Foote 2025 [V].
- Not covered: military and security agencies, postal workers, some nonprofit and religious employees, informal workers, self-employed. OPM data cover about half of federal civilian employment — Foote 2025 [V]. (That report documents version 7, with federal coverage through 2018.)
- "A worker may telework from home or another site regularly, or work only infrequently"; LODES has no information on this — Foote 2025 [V].
- Home ends are synthetic, with geography coarsened for long-distance flows. Census measures the error at tract level and says many anomalies shrink with aggregation — Foote 2025 [V].
- ACS covers workers regardless of employer type, but only one job, and treats respondents who report working from home as working at home — [Graham, Kutzbach & McKenzie 2014](https://www2.census.gov/ces/wp/2014/CES-WP-14-38.pdf) [V, old].
- Credit & Arnao (2022/23) publish an open method that combines LODES flows with ACS mode shares to make tract OD flows by mode, including work-from-home; shown for Cook County 2015 — [Environment and Planning B](https://journals.sagepub.com/doi/10.1177/23998083221129614) [V, abstract].
- Roughly 9.8 million of 139 million LODES commuters link places more than three hours apart — [Spatial Implications of Telecommuting](https://rosap.ntl.bts.gov/view/dot/66389/dot_66389_DS1.pdf) [S].

### Inferences: a practical correction recipe
1. Estimate at tract or finer level, but judge flows only after aggregation. Do not read single block-group pairs.
2. Rake LODES to ACS/CTPP resident workers by tract and to CTPP county-to-county flows. This adds self-employed, postal and off-base military workers and corrects the long-distance bias.
3. Multiply by (1 − work-from-home share) by home tract (ACS B08301), or better by industry: LODES has three broad industry groups in OD files and 20 sectors in workplace files. This turns "jobs" into "commuters" before mode choice.
4. Flag blocks where public-sector or education jobs are implausibly high for their floor area or school enrollment. Spread school-district jobs over schools with NCES locations.
5. Kappa already absorbs *uniform* telework. The gain comes only from *spatial* variation (office cores vs hospitals and ports).

### Gaps
- No validation of LODES against observed post-2020 travel was found.

## 3. Which open data could give all-purpose demand?

### Takeaway
No ready-made open US file gives small-area, all-purpose, by-mode OD demand. The feasible route is to synthesize non-work trips from LODES, population and points of interest, and calibrate to published survey totals and observed station counts or OD. CTPP 2017–2021 improves the work trips only.

### Cited Findings

| Source | What it gives | Status and access (late 2026) | Use here |
|---|---|---|---|
| CTPP 2017–2021 | Residence, workplace and flow tables, flows including travel mode; tract is the smallest zone (no TAZ) | Free, no registration, API — [AASHTO considerations](https://ctppdata.transportation.org/2017_2021_Data_Key_Considerations.pdf) [V]; released March 2025 [S] | Workplace-end mode shares and county flows by mode |
| CTPP limits | All tables perturbed; tract flows need 3+ sampled responses; workplace tables need 50 cases | same [V] | Too sparse for tract OD by rail; use margins |
| NextGen NHTS OD | 583 zones for the nation; rail as one category; work/non-work only; imputed from phone data; 2020–2022 posted, 2023–24 unconfirmed | [ORNL release note](https://nhts.ornl.gov/od/assets/doc/NextGen_NHTS_Passenger_OD_Technical_Release_Note.pdf) [S] | Not usable inside a metro; weak check on visitors |
| NHTS 2022 | 7,893 households, 31,074 trips; no support below census division | [ORNL](https://nhts.ornl.gov/assets/2022/doc/2022%20NextGen%20NHTS%20Technical%20Release%20Notes%20V1.pdf) [S] | National trip rates only |
| MWCOG Regional Travel Survey 2017/18 | Summary tables open; microdata by request, without block detail | [Tabulations](https://rtdc-mwcog.opendata.arcgis.com/datasets/e831ce1e59dd483d9f3ede760b24622d) [S, old] | Trip rates and lengths by purpose (pre-pandemic) |
| MTC BATS 2023 | 8,258 households | Microdata requires a non-disclosure agreement, for public agencies and university research; release was "expected June 2026" — [MTC](https://mtc.ca.gov/bay-area-travel-study) [V]. [Dashboard](https://bats2019-2023.mtcanalytics.org/) is public [S] | Published aggregates only |
| SANDAG 2022 household survey | Report on request | [SANDAG](https://www.sandag.org/data-and-research/applied-research-and-performance-monitoring/surveys/san-diego-transportation-study) [S] | Ask data@sandag.org |
| SANDAG 2023 onboard survey | 282-page report with purpose, access, transfers, cars by mode and route | Public PDF [V]; no microdata found | Best San Diego calibration target |
| BART OD | Monthly station-to-station matrices through November 2026 and hourly OD files, Creative Commons Attribution | [BART](https://www.bart.gov/about/reports/ridership) [V] | Best open US target: calibrate distribution by hour (off-peak and weekend as a proxy for non-work) |
| WMATA | Station entries by period; newest public OD file found is October 2015 | [Portal guide](https://www.wmata.com/initiatives/ridership-portal/upload/RDP-Metadata.pdf) [S] | Station pivot by time of day |
| SANDAG ABM3 | Full activity-based model for residents, cross-border, visitors, airport passengers | Code public and active (commit 2026-12-12), but **no license file seen at the repository root** — [GitHub](https://github.com/SANDAG/ABM) [V] | Read the design; do not copy code without permission |
| ActivitySim, PopulationSim | Open activity-based engine and population synthesizer | BSD-3-Clause, active — [ActivitySim](https://github.com/ActivitySim/activitysim), [PopulationSim](https://github.com/ActivitySim/populationsim) [V] | Long-term option |
| MTC models | tm2py is Apache-2.0; travel-model-one has no license file at root | [tm2py](https://github.com/BayAreaMetro/tm2py), [TM1](https://github.com/BayAreaMetro/travel-model-one) [V] | Coefficients as priors |

- ABM3 Table M.1 lists residents, Mexico-resident cross-border travel, overnight visitors and airport passengers (airport and the CBX border terminal) as separate markets — [SANDAG 2025 Regional Plan model documentation](https://www.sandag.org/-/media/A571E24905644B328708328395E734E6.ashx) [V].

### Inferences
- **Recommended non-work generator.**
  - Home-based-other: productions from population by car ownership; attractions from LODES workplace jobs by sector (retail 44–45, arts 71, food 72, health 62, education 61), school and college enrollment (NCES/IPEDS), and OSM or Overture points of interest for parks and museums.
  - Distribution: gravity or destination choice by purpose, calibrated to published mean trip lengths.
  - Non-home-based: derived from the attraction ends of rail trips already in the model, as STOPS does.
  - Mode choice: shared cost coefficients with purpose-specific constants, so onboard-survey purpose shares and time-of-day station counts identify the levels.
- Running ActivitySim per region would take months and needs estimated inputs per metro. It is poor value for a sketch model and too slow inside an optimizer. A one-off ActivitySim run could supply *fixed* non-work matrices where an example exists (Bay Area, San Diego).
- Commercial phone data (Replica, StreetLight and similar) are not open and cannot be redistributed, so they do not suit an open repository.

### Gaps
- NextGen NHTS OD documents did not load, so its details are [S].
- The exact CTPP flow table crossing tract-to-tract with rail sub-modes was not confirmed. Check the API before planning on it.
- No open station-level OD for San Diego was found.

## 4. STOPS, direct-demand models, hybrids and pivoting

### Takeaway
STOPS is the closest proven template: census work flows scaled to other purposes, car-ownership strata, highway times, and calibration to counts. But its accuracy as a *forecast* has not been independently published. Direct-demand models transfer poorly to single light-rail stations (r = 0.33–0.47 in the one true out-of-sample US test). Pivoting is the best-supported cheap improvement for existing networks.

### Cited Findings
**How STOPS works**
- Modified four-step: home-based work, home-based other, non-home-based; peak and off-peak service; walk, park-and-ride and drop-off access; stratified by car ownership. Worker flows become work trips, are *scaled* to represent home-based-other, and non-home-based flows are developed from home-based transit trip ends — [FTA slides 2014](https://planfortransit.com/wp-content/uploads/downloads/2014/06/STOPS.pdf) [V, old].
- It needs zone-to-zone highway times and distances from the regional agency — same [V].
- National calibration used 24 fixed-guideway systems (13 light rail, 6 commuter rail, 1 heavy rail, 2 streetcar, 2 BRT), then local adjustment to district work shares, total ridership and station counts. Three San Diego systems are in the calibration set — same [V].
- Synthetic mode uses CTPP flows; incremental mode uses a rider survey; special generators may need a separate special-market run — [STOPS Overview 2024](https://www.transit.dot.gov/sites/fta.dot.gov/files/2024-09/STOPS-Overview.pdf) [S]. Newest version found: 2.53 — [FTA](https://www.transit.dot.gov/funding/grant-programs/capital-investments/stops-documentation-and-software) [S].
- A 2023-base synthetic run for Philadelphia gives 50% home-based work, 36% home-based other, 14% non-home-based, with 56% of transit trips by zero-car households. It matched total boardings within 1.7%, metro 0%, city light rail +6%, but one suburban bus division was +169% — [Roosevelt Blvd STOPS draft report, Dec 2024](https://www.pa.gov/content/dam/copapwp-pagov/en/penndot/documents/projects-near-you/District-6-Projects/us-1-roosevelt-boulevard/2024.12.11%20-%202040%20route%20for%20change%20pel%20-%202023%20stops%20ridership%20report%20-%20draft%20-%20v3.pdf) [V]. These are *calibrated* matches, not forecasts.

**STOPS accuracy**
- FTA said at least 85% of current projects used STOPS, but FTA "officials have not evaluated predictions made with STOPS" — [GAO-23-105479](https://www.gao.gov/assets/gao-23-105479.pdf) [V, as of 2023].
- FTA claimed accurate predictions for 4 of 4 recently opened projects withheld from calibration. Against local models on eight proposed projects, STOPS was within 10% on three, 40% higher on two, 50% lower on two and 80% lower on one — FTA slides 2014 [V, old; developer's own claim].

**Direct-demand models**
- Phoenix test: a model fitted to 268 stations in nine cities, applied to the new line, gave station correlations of only 0.33–0.47. Large misses were at universities, sports venues and line ends — [Upchurch & Kuby 2014](https://link.springer.com/article/10.1007/s11116-013-9499-9) [S].
- San Francisco test: models fitted on 2009 predicted 2016 levels about as well as 2009. Rail change (+9% observed) had the right sign but was too small. Bus change was wrong in sign (+2% vs −13%), and the bus model was too sensitive to frequency — [Mucci & Erhardt 2018](https://doi.org/10.1177/0361198118758632) [V, abstract].
- The 2004 light-rail model found a significant positive effect for an international-border station and a terminal effect of about +660 weekday boardings — [Kuby et al. 2004](https://www.sciencedirect.com/science/article/abs/pii/S0965856403001046) [S, old].

**Pivoting and hybrids**
- "By focussing the modelling effort on predicting changes it is possible to make significant reductions in the expected forecast error"; pivoting is required practice in the UK. The "8-case" method handles zero and extreme cells — [Daly, Fox, Patruni & Milthorpe 2012](https://alogit.com/papers/2012_Daly_Fox_Patruni_Milthorpe.pdf) [V].
- Sound Transit used fully incremental nests so that mode constants cancel, pivoting on a 27x27 district matrix — [ST3 methodology](https://www.wsdot.wa.gov/partners/erp/background/ST3%20Draft%20RidershipForecastingMethodologyReport_6March2015.pdf) [S, old]. Sound Transit's earlier incremental forecast was still about 30% high — GAO-23-105479 [V].

### Inferences
- The model's own San Diego station r (0.29) is close to the bottom of what a transferred direct-demand model achieves (0.33–0.47); Washington (0.78) and Bay Area (0.85) are far better. San Diego needs structural work, not a different regression.
- Direct-demand models respond badly to frequency in cross-section. They should not drive an optimizer that chooses headways. Use one only as (a) a station benchmark, (b) a prior for non-work attraction weights, or (c) a correction on residuals.
- **Pivot design.** For station pairs already served by rail, trips_new = observed × modeled_new / modeled_base, with 8-case handling. For unserved pairs use the synthetic model with district-level factors. Show both, because greenfield designs get no pivot benefit and the two network types would otherwise be scored inconsistently.
- Observed OD can be approximated by fitting the model's OD matrix to station entries by time period (iterative proportional fitting). BART needs no approximation.

### Gaps
- No study measuring pivoted vs unpivoted rail forecasts on the same projects, and no US test of ensembles of logit and direct-demand models, was found. Claims that ensembles help here would be extrapolation.
- TCRP Report 167's project-level model fit could not be read (page blocked).

## 5. Car and bus level of service

### Takeaway
Leaving out car and bus times departs from standard practice: STOPS, for example, requires highway times. Open tools can now produce both skims. The weak point is congestion: free tools give free-flow car times unless corrected.

### Cited Findings
- Transit takes on average 1.4–2.6 times as long as driving. The ratio rises quickly with distance up to about 3 km and then stabilizes near 2 — [Liao et al. 2020, Scientific Reports](https://doi.org/10.1038/s41598-020-61077-0) (São Paulo, Stockholm, Sydney, Amsterdam) [V, abstract].
- A binomial logit of US block-group transit share on job access by transit and by car plus demographics reached rho-squared 0.597 — [Owen & Levinson 2015](https://conservancy.umn.edu/items/4338b2d6-75ba-494d-b993-ef481d2faef0) [S, old].
- STOPS takes highway times as an input and lets the user scale them; the Philadelphia run settled on an auto-time factor of 1.29–1.3 — Roosevelt Blvd report above [V].
- R5's default car times follow OSM speeds and ignore congestion. r5r accepts per-edge speeds or a congestion polygon (`new_carspeeds`, `carspeed_scale`) — [r5r vignette](https://cran.r-project.org/web/packages/r5r/vignettes/scenarios.html) [S].
- Tool status: r5py 1.1.5 (May 2026), on R5 v7.5.1, dual GPL-3.0-or-later/MIT — [r5py](https://github.com/r5py/r5py) [V]; R5 MIT — [Conveyal](https://github.com/conveyal/r5) [V]; OSRM BSD-2-Clause, active — [OSRM](https://github.com/Project-OSRM/osrm-backend) [V]; OpenTripPlanner active — [OTP](https://github.com/opentripplanner/OpenTripPlanner) [V, license not read].
- In congested conditions, car time is valued 1.33 times free-flow time in major metropolises and 1.51 elsewhere — [Wardman et al. 2026](https://eprints.whiterose.ac.uk/id/eprint/239301/1/1-s2.0-S0965856426000662-main.pdf) [V].
- How riders got to the Mid-Coast extension corridor before it opened: of surveyed Trolley riders, 36.5% used other bus or rail routes, 14.9% came by car, and 29.6% had not gone there — SANDAG 2023 survey, Table 23 [V].

### Inferences
- The Mid-Coast table is direct local evidence for the missing bus mode: more than a third of riders came from existing transit, which a rail/not-rail logit treats the same as drivers.
- **Skim recipe.**
  1. Car: OSRM table on tract or block-group centroids (minutes to hours of compute). Scale by road class and period so that modeled drive-alone times match ACS mean commute times by county (B08136/B08301) or CTPP times. Add terminal time and parking cost in dense job areas (proxy: job density).
  2. Bus and walk: R5 on GTFS with rail routes removed, median over the departure window.
  3. Precompute both once. They do not depend on the rail design, so the optimizer stays fast: only the rail utility changes, and the logsum of the other modes is a constant per OD pair.
- **Specification.** Nested logit: car; transit nest {bus, rail}; walk/bike. ACS gives tract shares for car, bus, rail, walk, so the same likelihood extends to a multinomial. Tie time coefficients across modes to keep identification with aggregate data; fix wait and walk weights from the literature. The existing finding that a free β_jd goes negative in San Diego suggests too few degrees of freedom for free estimation there: pool regions with region-specific constants, or use priors.
- Direction of bias today: ln(distance) and job density stand in for car time, parking cost and congestion. Because GC correlates with both, β_gc (and user benefit, which scales with 1/|β_gc|) is not cleanly identified. The sign of the net bias is an empirical question.

### Gaps
- No US study quantifying the bias from omitting car time in a rail/not-rail logit was found. The expected effects are theory plus the repository's own diagnostics.
- OSM speed tags are incomplete in US suburbs, and no validated open congestion layer for all US metros was found.

## 6. Waiting, transfers, reliability and park-and-ride

### Takeaway
The 10-minute wait cap is the clearest parameter error: it makes a 60-minute headway as good as a 20-minute one. The newest meta-analysis supports walk 1.5–1.75 and wait 1.5–2.0 times in-vehicle time. The 10-minute transfer penalty is inside, and toward the high end of, revealed-preference evidence.

### Cited Findings
- Meta-analysis of 2,872 multipliers from 606 studies in 52 countries (1963–2023): long-standing weights of 2 for walk and wait should fall to about 1.75 for walk (revealed preference) or 1.5 for both (stated preference). With revealed preference alone, the authors see no justification for lowering *wait* — [Wardman et al., Transportation Research Part A 207, 2026](https://eprints.whiterose.ac.uk/id/eprint/239301/1/1-s2.0-S0965856426000662-main.pdf) [V].
- Same study: headway multipliers are below 1, and official values fall as service becomes less frequent (range 0.2–1). Reliability ratio (standard deviation of time) 0.6–0.9 [V]. An earlier European mean headway multiplier was about 0.63 — [Wardman et al. 2016](https://eprints.whiterose.ac.uk/id/eprint/104595/1/European) [S, old].
- London Underground farecard data: marginal wait is more than half the headway at very high frequency and about *one third* of each extra headway minute beyond 2–3 minutes. Earlier literature puts the shift to timed arrival at 5–11-minute headways — [Singh, Graham, Hörcher & Anderson 2021](https://spiral.imperial.ac.uk/server/api/core/bitstreams/d3b1d171-cdc7-4a7d-9fe7-38d2cecffc20/content) [V].
- Transfer penalty, on top of walk and wait: about 5 in-vehicle minutes (Dutch smart cards, revealed) — [Yap, Cats & van Arem](https://www.tandfonline.com/doi/full/10.1080/23249935.2018.1537319) [S]; about 7 minutes (Tokyo GPS) — [arXiv 2510.12381](https://arxiv.org/pdf/2510.12381) [S]; 15.2–17.7 minutes (Madrid, mostly stated) — [Garcia-Martinez et al. 2018](https://www.sciencedirect.com/science/article/abs/pii/S0965856417303117) [S].
- STOPS Philadelphia run used a transfer-penalty factor of 1.2 to fit observed transfers — Roosevelt report [V].
- Park-and-ride: about 1.3–2.3 riders per space at Metrorail stations, cross-section — [UNC thesis](https://cdr.lib.unc.edu/downloads/7d278v90z?locale=en) [S]. Extra spaces help mainly where lots are over 90% full — [station access guidelines](https://www.researchgate.net/publication/254609872_Guidelines_for_Providing_Access_to_Public_Transportation_Stations) [S].
- Over-estimated park-and-ride and feeder bus use is a recurring cause of forecast error (Charlotte Blue Line Extension, about 30% high) — GAO-23-105479 [V]. Unmodeled walk time to station entrances was blamed in Seattle — same [V].
- The Loudoun County forecast moved from 1,492 to 6,961 boardings at Ashburn mainly because planned parking rose from 0 to 3,300 spaces — [Loudoun County memo](https://lfportal.loudoun.gov/LFPortalinternet/0/doc/164448/Electronic.aspx) [V].

### Inferences
**Weighted first-wait cost, minutes of in-vehicle time (own arithmetic, weight 2).** Proposed wait = h/2 up to a 10-minute headway, then 5 + (h − 10)/3.

| Headway | Current (2 × min(h/2, 10)) | Proposed |
|---|---|---|
| 7.5 min | 7.5 | 7.5 |
| 15 | 15 | 13.3 |
| 20 | 20 | 16.7 |
| 30 | 20 | 23.3 |
| 60 (COASTER) | 20 | 43.3 |

- With the Washington β_gc (−0.033), 23 extra minutes cut COASTER's odds by about 54%. This would shrink, not close, the gap between 13,600 modeled and 2,800 observed boardings. Fares and missing car times are other likely causes.
- This gives frequency upgrades beyond 20 minutes a value, which is now zero.
- At an untimed transfer the rider cannot time arrival: use h/2 without the cap, or scheduled connection times from GTFS. A timed cross-platform transfer deserves a smaller penalty.
- The transfer term today is 2·wait + 3 + 10. The repository's sensitivity test shows results barely change for 5 or 15, so this is low priority until bus feeders are explicit.
- Parking: cap drive access at spaces × about 1.1–1.3 riders per space (agency parking inventories), and split walk, bus and drive access.

### Gaps
- No US smart-card transfer-penalty estimate from the last few years was found.
- Reliability needs archived GTFS-realtime; whether open archives exist for every agency was not checked.

## 7. Forecast accuracy and how recent projects did

### Takeaway
US transit projects have averaged about 25% below forecast, and fewer than half land within ±20%. Post-pandemic suburban heavy-rail extensions did far worse: BART Berryessa is about 86% below its 2020 forecast. A model calibrated to today's ridership should carry an error band of at least ±40% (researcher judgment from these figures).

### Cited Findings
- 164 US projects: ridership averaged about 24.6% below forecast; accuracy varied with mode, project length and forecast year; newer forecasts are better but biased — [Hoque, Zhang, Schmitt & Erhardt 2024](https://www.sciencedirect.com/science/article/abs/pii/S0965856424001903) [S]; same result in [Hoque's dissertation](https://uknowledge.uky.edu/ce_etds/118) [V, abstract]. Share over-forecast is about 70% in the preprint and "nearly 80%" in the article [S, conflict].
- Share of projects within 20% of predicted ridership: 0% (FTA's 1990 report), 32% (2003), 11% (2007), 48% (2020) — GAO-23-105479 [V]. In the 2020 report, 13 of 27 were within ±20% and 22 of 27 within ±40% — [FTA 2020](https://www.transit.dot.gov/sites/fta.dot.gov/files/2021-08/Predicted-vs-Actual-Impacts-of-CIG-Projects-2020.pdf) [S]; sample opened 2007–2015.
- Recent pre-pandemic results: Seattle and Charlotte about 30% below, Denver A Line about 21% below, Second Avenue Subway about 4% below — GAO-23-105479 [V].
- Voulgaris (67 New Starts projects, 1983–2012) links error to construction duration, not planning duration — [Transportation 2020](https://link.springer.com/article/10.1007/s11116-019-10024-8) [S].

| Project | Forecast | Actual | Ratio | Notes |
|---|---|---|---|---|
| BART Berryessa + Milpitas | 20,110 weekday (VTA 2020 forecast, for June 2021) | 2,789 (Jan 2026, mean of entries and exits) | **0.14** | [Santa Clara County Civil Grand Jury 2026, Table 2](https://santaclara.courts.ca.gov/system/files/civil/vtas-management-and-oversight-bart-silicon-valley-phase-ii.pdf) [V]. If the forecast counted both entries and exits, the ratio is about 0.28 (inference) |
| same | 46,000 by 2030 | 3,072 entries/exits, Aug 2025 | n/a | [VTA fact sheet](https://www.vta.gov/sites/default/files/2023-12/VTABSV_FactSheet_2023_Phase%20I%20Berryessa_0.pdf) [S]; [BART snapshot](https://www.bart.gov/sites/default/files/2025-09/202508%20Monthly%20Ridership%20Snapshot.pdf) [V] |
| Silver Line Phase 2, two Loudoun stations | 11,446 boardings in 2025 (Final EIS, 2004: 4,485 + 6,961) | 3,661 weekday trips, Feb 2025 (Loudoun Gateway 676 + Ashburn 2,985) | **0.32** | [Loudoun memo](https://lfportal.loudoun.gov/LFPortalinternet/0/doc/164448/Electronic.aspx) [V]; [Fairfax County/WMATA](https://www.fairfaxcounty.gov/transportation/sites/transportation/files/Assets/Documents/PDF/dulles%20tax%20advisory%20board/March%2025%202025/Silver%20Line%20Update_Commission2025.pdf) [V]. "Trips" is not defined |
| Silver Line Phase 2, all six | About 20,000 a day hoped for in early 2000s | 12,760 weekday (Feb 2025), +16% in a year | 0.64 | [FFXnow](https://www.ffxnow.com/2023/11/22/one-year-in-silver-line-phase-2-ridership-modest-for-fairfax-county-stations/) [V]; informal forecast |
| Mid-Coast Trolley (9 stations, opened Nov 2021) | 20,000 a day opening year (SANDAG) [S]; 13,500 a day — [MTS 2021](https://www.sdmts.com/sites/default/files/attachments/trolley_extension_feeder_bus_study_2021.02.11_0.pdf) [V] | About 13,000 a day, average of first five years (an economist's figure) | 0.65 / 0.96 | [Mass Transit, Dec 2026](https://masstransitmag.com/rail/news/55423249/ca-econometer-is-san-diego-trolleys-blue-line-extension-a-success) [V]; another panelist says 30% short. Not an official study |
| Purple Line (MD) | About 60,000–65,000 a day in recent press; 74,160 in 2040 (FEIS-era, cited in VALIDATION.md) | Not open; contract date 30 Dec 2027 | n/a | [WTOP, Oct 2026](https://wtop.com/transportation/2026/10/fw-purple-line-update-opening-date-is-dynamic-according-to-mta-official/) [S] |

### Inferences
- **The San Diego STOPS case is the best benchmark for this project.** SANDAG is the only GAO-reviewed sponsor that used STOPS, and Mid-Coast (light rail, walk-heavy, university and hospital destinations) did much better than the suburban park-and-ride heavy-rail extensions. Back-cast it: remove the nine stations, re-run, and compare the added boardings with about 13,000.
- Good back-cast set: Mid-Coast, Silver Line Phase 2, BART Berryessa, plus Central Subway in San Francisco. LODES years before and after are available. This tests *changes*, which is what the optimizer uses; current validation tests only levels.
- Reference-class adjustment: do not multiply this model's outputs by 0.75. That correction applies to sponsor forecasts made with growth assumptions before 2020, while this model is calibrated to current ridership. Use the *spread* (about half outside ±20%, about a fifth outside ±40%) as the minimum error band.
- The Purple Line comparison (5,032 vs 74,160) should also be read against this record: an outcome 25–65% below 74,160 would still be about 26,000–56,000, so the model is low by at least 5x even against a pessimistic outcome.

### Gaps
- No completed FTA Before-and-After study was found for Mid-Coast, Berryessa or Silver Line Phase 2. No updated post-pandemic Purple Line forecast was found.
- Silver Line Phase 2 total from the FEIS was not found.

## 8. Land-use response and induced demand

### Takeaway
Average land-use effects near new US rail are small and slow within five years and depend on zoning and walk routes, with large effects in some light-rail cities over about 15 years. Fixed land use is an acceptable default for ranking; growth belongs in a scenario.

### Cited Findings
- Minneapolis parcels: "virtually no effect" within circular station buffers, but more land-use change along arterials crossing the line at stations — [Agustini 2022/23, Real Estate Economics](https://onlinelibrary.wiley.com/doi/full/10.1111/1540-6229.12407) [V, abstract].
- Four US metros: tracts that received light rail gained 35.7% more housing stock than control tracts over 15 years. The author ties this to transit-oriented development policy and zoning changes, so it is not a pure rail effect — [Tyndall 2020 working paper](https://www.justintyndall.com/tyndall_lrt.pdf) [V].
- Los Angeles: no measurable change in job density, home sales or construction in five years after opening — [Schuetz et al.](https://www.lincolninst.edu/app/uploads/2024/04/schuetz_is_los_angeles_becoming_transit_oriented.pdf) [S, old].
- Using planned-but-unbuilt stations as controls (15 lines), much of the housing response came during construction — [Transit Investment and Neighborhood Transitions, 2025](https://www.researchgate.net/publication/390724050_Transit_Investment_and_Neighborhood_Transitions_Evidence_from_the_Routes_Not_Taken) [S].
- Chicago upzoning near stations raised prices with no significant construction in five years — [Freemark](https://yonahfreemark.com/wp-content/uploads/2019/01/Freemark-Upzoning-Chicago.pdf) [S].
- The Silver Line Draft EIS found that denser station-area development would raise ridership by about 15% — [Loudoun memo](https://lfportal.loudoun.gov/LFPortalinternet/0/doc/164448/Electronic.aspx) [V].
- Induced and relocated travel can be immediate: 11.2% of surveyed Trolley riders in the Mid-Coast corridor had moved there in the last two years, and 29.6% had not gone to that location in the last two years — SANDAG 2023, Table 23 [V].

### Inferences
- Simple scenario: raise housing within a 10-minute walk of new stations by 0%, 10% and 35% over 15 years, only where zoning allows, and report the ridership change. Keep total regional population fixed, because most of the gain is relocation.
- New trips (induced demand) need either destination choice with a logsum or a trip-rate elasticity. With fixed LODES OD they are impossible by construction. For non-work purposes, a destination-choice model fed by the mode logsum handles this cheaply.

### Gaps
- No post-pandemic causal estimate of housing or jobs near new US rail was found.

## 9. Border, military, airport and visitor demand

### Takeaway
All four markets can be added as fixed generators pinned to public counts. The border is the largest by far for San Diego; military rail use appears low but not negligible at Naval Base San Diego.

### Cited Findings
- **Border volume.** San Ysidro northbound pedestrians: 10.80M (2019), 6.68M (2022), 6.85M (2023), 7.32M (2024), 7.97M (2025) — [BTS Border Crossing Entry Data, live query](https://data.bts.gov/w/keg4-3bc2/default) [V]. Open data, monthly, no southbound counts.
- **Border behavior.** 16.6% of Trolley riders live in Mexico — SANDAG 2023 [V]. Mexico residents crossing on weekdays in 2019: 52% came mainly to shop, 3.1 stops per visit, 2.7 weekday crossings a week, about 30 miles of travel in the US, 78% of stops in South County. The Trolley carried 5.1% of individual stops, and 7% of trips among San Ysidro crossers — [SANDAG 2021 summary](https://www.sandag.org/-/media/SANDAG/Documents/PDF/data-and-research/applied-research-and-performance-monitoring/surveys/infobits-crossborder-travel-into-the-san-diego-region-2021-01-01.pdf), [full report 2020](https://www.sandag.org/-/media/SANDAG/Documents/PDF/data-and-research/applied-research-and-performance-monitoring/surveys/cross-border-travel-behavior-survey-summary-report-2020-08-17.pdf) [V, 2019 data].
- **Military.** Survey of Naval Base San Diego commuters (August 2018, 1,913 responses): drive alone 88%, transit 18%, carpool 9% (multiple answers, sums over 100%), although the text says "very few" take transit. Homes: City of San Diego 46%, South County 26%, East County 14%, North County 6%, Riverside County 6%. The base has over 4,600 bachelor and 4,900 family housing units — [SANDAG briefing book](https://www.sandag.org/-/media/SANDAG/Documents/PDF/meetings-and-events/working-groups/military/naval-base-san-diego-briefing-book.pdf) [V, old]. Similar books exist for other bases.
- **Airports.** Average weekday station ridership, August 2025: SFO 4,491, Oakland Airport 612 — [BART](https://www.bart.gov/sites/default/files/2025-09/202508%20Monthly%20Ridership%20Snapshot.pdf) [V]. Dulles: 3,410 weekday trips, February 2025 — Fairfax/WMATA [V]. About 180,000 customers a month enter at National and Dulles stations — [WMATA 2023](https://wmata.com/about/board/meetings/board-pdfs/upload/3A-Fleet-of-the-Future-Design-Review.pdf) [V]. Airplane trips are 4% of BART trips — BART 2024 [V].
- Rail share of air passengers at National was about 13% in 2005 — [ACRP Report 4](https://crp.trb.org/acrp0715/wp-content/themes/acrp-child/documents/015/original/ACRP_4_Ground_Access_to_Major_Airports_by_Public_Transportation.pdf) [S, old]. GAO reviewed post-2022 airport mode shares for 12 airports — [GAO-26-107817](https://www.gao.gov/assets/gao-26-107817.pdf) [S].
- **Visitors.** SANDAG models overnight visitors from hotel and household occupancy rates, party sizes and tour rates based on an airport and hotel survey — [ABM3 documentation](https://www.sandag.org/-/media/A571E24905644B328708328395E734E6.ashx) [V].

### Inferences
- **Border generator.** 7.97M / 365 is about 21,800 northbound pedestrians a day. Mexico residents' 16.6% of 128,083 boardings is about 21,300 a day, consistent with San Ysidro's roughly 13,500 boardings plus return boardings elsewhere. Pin San Ysidro to its count; distribute destinations with the South-County-heavy pattern and retail/job attractions; take these riders *out* of the kappa target.
- **Military.** Use 18% as an upper bound for transit among off-base commuters (it counts any use). Homes from the table above, scaled within each area by renter population. CTPP/ACS residence data already include off-base personnel, so raking LODES to ACS picks up much of this without base-by-base work.
- **Airport.** Passenger enplanements (FAA, public) × local-origin share × rail share; calibrate rail share to existing airport stations, then apply it to new airport links (e.g. San Diego) with a range.
- **Visitors.** Hotels (OSM/Overture) and museum attendance as attractions, calibrated to weekend and midday entries at stations such as Smithsonian.

### Gaps
- No current rail share of air passengers for National, Dulles or SFO was confirmed, and no source for uniformed personnel commuting by rail after 2018.
