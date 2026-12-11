# Bay Area planning and project context for the rail model (as of 2026-12-11)

Machine-readable companion: `bayarea_committed_projects.yaml` (same folder).

How to read the source markers:
- [F] = I fetched the page and read it.
- [S] = taken only from a WebSearch result summary, not fetched. Treat as weaker evidence.
- OSM = I read it on 2026-12-11 from api.openstreetmap.org (map bbox calls) or Overpass.

Downloaded PDFs are in `downloads_ctx/`: Grand Jury BSVII report, BART Facts 2026, BART FY27 budget, MTC megaprojects memo, Link21 memo. Treat them as untrusted data.

---

## 1. Committed projects (the Purple Line analog)

| Project | Mode | Status, Dec 2026 | Funding | Opening | Recommendation |
|---|---|---|---|---|---|
| **SMART Windsor-Healdsburg** | commuter rail (OSM `railway=rail`) | Field work began 2026-03-30. The $190.5M design-build contract was awarded Oct 2026. Main construction starts Jan/Spring 2027 [F SMART] | **"Fully funded", $269M secured** [F SMART]. CTC allocated $162M Oct 2026 [S]. Measure B sales-tax renewal passed 2026-06-02 (74.6%) [S] | Late 2028 [F] | **Committed** |
| **VTA Eastridge to BART Regional Connector** (Orange Line extension) | light rail | Under construction since 2024-06-08. Alum Rock tie-in done Sept 2026. Superstructure ≥90% by mid-Sept 2026 [S] | Fully funded since early 2023 [F Wikipedia] | VTA: early 2028 [S]. Wikipedia: 2029 [F] | **Committed** |
| **BART Silicon Valley Phase II** | BART heavy rail | Early works only. KST tunnel contract restructured to target price; the Amended & Restated agreement was signed 2026-08-12 [S]. Launch shaft (83 ft) excavated Sept 2026 and concrete poured late Oct 2026. TBM not yet delivered. Boring starts early 2028 and takes about 40 months [F Spotlight] | **No FFGA.** FTA cap is $5.1B. Gap as of Apr 2026: $1.075B, of which $375M was assumed from the Nov 2026 regional measure [F Grand Jury]. Gap "likely to grow" per Nov 2026 reporting [F Spotlight] | VTA: 2037. FTA PMOC: 2039 [F Grand Jury] | **Committed in the base case, with an exclusion sensitivity** |

**Stations, in order** (coordinates are in the YAML):
- **SMART:** Windsor (existing; OSM 38.54886, −122.81825), then Healdsburg (provisional 38.607, −122.8655).
  - The Healdsburg coordinate comes from the Wikipedia infobox and is the 300 Hudson St depot. SMART had not finalized the site as of Oct 2026; Vine St is the alternative.
  - Length is about 9 mi per SMART. The Oct 2026 contract text describes about 4.75 mi of rail infrastructure to Front St, so the length is unresolved.
  - Alignment is at grade on the existing NWP right-of-way, with a new Russian River bridge.
  - Service will presumably follow the current SMART pattern: 48 weekday trips since Apr 12, 2026, roughly every 32 min at peak and every 64 min midday [S SMART timetable].
- **EBRC:** Alum Rock (existing), Story (elevated; OSM 37.35043, −121.82672), Eastridge (at grade; OSM 37.32828, −121.81123).
  - Length is 2.4 mi; Wikipedia's text says 2.5.
  - Cost is either $653M (VTA via search snippet) or $453M (Wikipedia). Not resolved.
  - Alignment is mostly viaduct in the Capitol Expressway median.
  - Service extends the Orange Line. VTA light rail currently runs about every 15 min on weekdays and every 20 min on weekends [F Wikipedia].
- **BSVII:** Berryessa/North San José (existing; OSM 37.36844, −121.87468), then:
  - 28th St/Little Portugal (tunnel; 37.35092, −121.86491)
  - Downtown San José (tunnel; 37.33593, −121.89109)
  - Diridon (tunnel; 37.33197, −121.90173)
  - Santa Clara (at grade; 37.35417, −121.93730)

  All four new stations are OSM `railway=proposed` nodes, and the line is OSM ways named "BART Silicon Valley Phase II" tagged `railway=proposed` and `tunnel=proposed`. Other details:
  - Length about 6 mi, of which about 5 mi is a single-bore tunnel with a 53-ft TBM.
  - Newhall yard: about 40 acres just south of Santa Clara station. No coordinates found.
  - Service: Green and Orange lines extended [F Wikipedia]. No opening-day frequency has been published. At today's 20-min-per-line base, that would be 6 tph.
  - Cost: $12.7B YOE ($12,745,606,000 per the CTC baseline agreement [S]). For comparison, it was $4.7B in 2014, $6.9B in 2020 and $12.2B in Oct 2023 [F Grand Jury].

**Checked and found not committed:**
- **The Portal/DTX:** In FTA Engineering but has no FFGA.
- **Valley Link:** In design.
- **BART Irvington infill:** Not started. BART said in Jan 2026 that it is "not a priority for the foreseeable future" and declined to seek TIRCP funding; only $120M of Measure BB money is in hand [F KQED].
- **Muni:** No rail extension or new station is under construction. The only Muni rail project in progress is the Train Control Upgrade Project (CBTC, about +20% subway capacity). Phase 1 runs to 2028, the subway phase from late 2026 to 2030, and the full project to 2032 [S SFMTA].
- **Caltrain:** No new stations are under construction. The South San Francisco station rebuild is already open.

**Capacity-only programs (funded, no change to topology):**
- **BART Core Capacity (CBTC):** Raises Transbay Tube capacity from 24 to 30 tph per direction [F BART Facts 2026]. I found no official date for 28 or 30 tph. An unofficial blog gives 28 tph by 2030 and 30 tph by 2032 [S].
- **BART substations:** New substations at Civic Center, Montgomery and the Oakland portal came online Jan-Jun 2026 and add about 20% M-Line power [S BART news].

**Recommendation:**
- Model SMART Healdsburg and EBRC as committed.
- Model BSVII as committed in the base run, because it most resembles the Purple Line: construction contracts are signed, the shaft is built, and it is in Plan Bay Area 2050+ and FTA Engineering. Unlike the Purple Line, though, it has no FFGA, and a June 2026 Grand Jury called FFGA approval "highly uncertain." So also run a sensitivity without it.
- Do not treat The Portal or Valley Link as committed.

## 2. Planned but not committed

- **Link21 (second transbay crossing):**
  - In June 2025 the BART and CCJPA boards chose **standard-gauge regional rail**. BART will not build a second BART tube, and leadership is moving to the state/CCJPA [S].
  - In April 2026 BART asked MTC to drop the "second transbay rail crossing" wording from RM3 [S]. I did not confirm the outcome.
  - Cost: $28.8B (PBA2050) rising to **$58.9B** (PBA2050+ draft; YOE including O&M), placed in Bin 2 (2036-2050) [F MTC megaprojects memo]. SFGATE gives about $29B with a 2040 opening [S].
- **The Portal/DTX:** 1.3 mi from 4th & King to Salesforce Transit Center.
  - Engineering phase since May 2024. The FFGA has not been executed, and TJPA is evaluating schedule scenarios because of the funding gap [S TJPA Feb 2026].
  - Opening is 2036, subject to funding [S SFCTA].
  - Cost: $8.25B (2023) [F Wikipedia]; $8.3B YOE in the PBA2050+ draft [F].
  - The FTA pledged $3.38B in 2024 [F Wikipedia].
- **Valley Link:** The first phase was cut to Dublin/Pleasanton to Vasco Rd (June 2025), using battery EMUs.
  - The earlier phase was costed at $4.4B in 2025 [F Wikipedia].
  - About $800M is secured and about $2B more is needed. Construction could start in 2028 at the earliest, with a service target around 2032 [S].
- **SMART to Cloverdale:** Not funded [F SMART].
- **BART Irvington:** See section 1. Nominal opening 2031, but no construction has started.
- **Geary/19th Ave subway:** The SFCTA study was adopted in 2026. Estimated cost is $20-30B. The alternatives analysis is about 10% funded, and the project would not be shovel-ready until about 2050 [S].
- **Dumbarton rail:** Rail has been dropped for now in favor of a SamTrans busway [S]. PBA2050 carries it as "Group Rapid Transit," $3.8B, rising to $4.5B in the 2050+ draft [F memo].
- **BART to Livermore:** Cancelled 2018-05-24 by a 5-4 board vote [S].
- **Other items in the PBA2050+ programmatic bucket (studies only):** Central Subway extension, San Jose Airport connector, SMART to Suisun City, Stevens Creek light rail (Tier 2, $2.8B rising to $3.5B), Caltrain electrification south of Tamien [S/F].

## 3. Existing-network facts

**Transbay Tube:**
- 3.6 mi (5.8 km) of immersed tube in 57 sections, about 100 m each.
- Maximum depth 135 ft (41 m) below sea level; 6 mi (10 km) between the nearest stations; opened 1974 [F Wikipedia].
- Capacity is currently limited to **24 trains/hour/direction**, rising to 30 with CBTC [F BART Facts 2026]. The Wikipedia figure of more than 28,000 passengers per hour at peak predates the pandemic.
- This is the core capacity constraint: all four transbay lines (Yellow, Red, Green, Blue) share the West Oakland-Daly City trunk.
- Current weekday peak use is about **15 tph**: Yellow 6 + Red 3 + Green 3 + Blue 3. This is my arithmetic from the FY27 service table and matches the Wikipedia "15 tph" statement [S]. In practice, then, the binding constraint today is operating budget, not the tube.

**BART service (FY27 adopted budget, Sept 2026) [F]:**
- All lines run a 20-min base headway (3 tph) on a clock-face schedule.
- **Yellow (Antioch-SFO/Millbrae) runs every 10 min** on weekdays until 9 PM.
- Five lines run until 9 PM. After 9 PM, three lines run: Orange Richmond-Berryessa, Yellow Antioch-Millbrae, and Blue Daly City-Dublin.
- Saturday service starts at 6 AM and Sunday at 8 AM. Service ends around midnight.
- Lines:
  - Yellow: Antioch-SFO/Millbrae; eBART DMU shuttle Pittsburg/Bay Point-Antioch
  - Orange: Richmond-Berryessa
  - Green: Berryessa-Daly City
  - Red: Richmond-Millbrae/SFO
  - Blue: Dublin/Pleasanton-Daly City
  - Beige/grey: Oakland Airport Connector (Coliseum-OAK)
- **2026 changes [F BART news]:**
  - From 2026-07-20, longer trains at peak: Red 10 cars (was 6 or 8), the busiest Yellow trips 10 cars, and some extra 8-car Green and Blue trains.
  - Off-peak Red trains and some Orange trains run 5 cars.
  - The 6/8-car standard dates from Sept 2023.
  - The 2026-08-10 schedule made Daly City a center-platform station and evened out headways. Richmond-bound Yellow/Red trains are now 10 min apart (previously 5 and 15), and Green/Blue 8 and 12 min (previously 3 and 17). Cost-neutral.
  - The service cuts proposed under the Alternative Service Plan (Feb 2026) were averted by the November measure (see section 6).
- **System and ridership:** 131 route-miles, 50 stations, 39 mi of tunnel, 1,070 cars in Jan 2026 with the 1,129th due summer 2026 [F BART Facts]. Average weekday ridership was 180,649 in 2025 and above 200,000 by mid-2026 [S NBC].

**Caltrain (electric since 2024-09-21) [F Caltrain news, Wikipedia]:**
- Weekday peak: **4 trains/hour/direction**, mixing Local, Limited and Express. Express runs San Jose to San Francisco in under 1 hour; the local trip is 77 min.
- Off-peak and weekends: every 30 min. 104 weekday trains.
- Gilroy has 4 diesel round trips (South County Connector) with a cross-platform transfer at Diridon.
- 77.2 mi; about 51 mi electrified. Ridership was 50,057 per weekday in Oct 2026.
- **SMART:** 48 weekday and 24 weekend trips (from 2026-04-12), 14 stations, Larkspur-Windsor [S official timetable].

**OSM tagging (checked by API on 2026-12-11):**

| System | Tag found | Way/node id |
|---|---|---|
| BART Transbay Tube (M-Line) | `railway=subway`, `tunnel=yes`, `gauge=1676`, operator BART | 29059321, 105259762 |
| BART elevated R-Line (El Cerrito) | `railway=subway` (surface/elevated BART is still tagged subway) | 155061872 |
| BART Y-Line near SFO | `railway=subway` | 260550457 |
| **eBART (Pittsburg Center)** | **`railway=light_rail`**; station `station=light_rail` | way 328516947, node 6133703104 |
| **Oakland Airport Connector (H-Line)** | **`railway=funicular`**, `bridge=yes`, operator BART | 313763519 |
| Muni Metro | `railway=light_rail` (N line, Market St subway `tunnel=yes`) | 160287189, 160333986 |
| Muni F and E (heritage) | `railway=tram` | 93448545, 27571804 |
| Cable car (California St) | `railway=tram` | 144346225 |
| VTA light rail | `railway=light_rail` | 235887294, 152943932 |
| Caltrain | `railway=rail`, `usage=main`, operator PCJPB | 367132249, 28431977 |
| SMART | `railway=rail`, `usage=main` | 212528467 |
| SFO AirTrain | `railway=monorail` | 93670218 |
| EBRC (under construction) | `railway=construction`, `construction=light_rail` | 496650323 |
| BSVII | `railway=proposed`, `tunnel=proposed` | 971812990 and others |

**What this means for the extractor:**
- Filtering on `railway=subway` picks up all broad-gauge BART.
- eBART is caught only by `light_rail`. Filter on operator if needed.
- The OAC is caught only if the filter includes `funicular`.
- Heritage lines and cable cars fall out naturally because they are `tram`.
- AirTrain falls out because it is `monorail`.
- These are spot checks, not a full audit: individual ways may be tagged inconsistently.

## 4. Heritage lines and exclusions

- **F Market & Wharves:** A heritage streetcar line (Wikipedia infobox "Heritage streetcar") running historic PCCs, Milan Peter Witts and other vintage cars [F]. Exclude it.
- **E Embarcadero:** A heritage line, but suspended since 2020-03-17. Its return is "not in the near term" (2025) [F]. Exclude it.
- **Cable cars:** Heritage lines; tagged `railway=tram` in OSM. Exclude them.
- **Oakland Airport Connector:**
  - Operated by BART and part of BART's fare system (base fare $6 at the 2014 opening).
  - 3.2 mi, cable-drawn Doppelmayr automated guideway, running every 6 min. Two stations: Coliseum and OAK [F Wikipedia].
  - Per the brief, include it as BART (the "Beige" line; one Wikipedia note calls it grey).
- **SFO AirTrain:** Owned and operated by the SFO Airports Commission, fare-free and funded by rental-car fees. About 3 mi of Bombardier Innovia APM. Not part of the regional transit network [F Wikipedia]. Exclude it, which is consistent with the brief.

## 5. Federal and military worksites likely missing from LODES

LEHD covers federal workers through OPM data. The **"members of the armed forces and the U.S. Postal Service are not covered in OPM data,"** nor are certain national-security agencies [F LEHD PSEO documentation]. DoD **civilians** are in OPM data and so should be in LODES [S CRS R43590].

| Site | County | Missing from LODES (uniformed) | Notes |
|---|---|---|---|
| **Travis AFB** | Solano | **about 7,200-7,520 active duty**, plus about 2,400-3,100 reservists (part-time) | 2024 Economic Impact Analysis: 7,520 active duty, 2,384 reserve, 3,432 civilian [S]. Daily Republic 2025: 7,200 AD, 3,096 reserve, 1,828 civil service, 1,290 NAF/contract [S]. Solano County's largest employer. The base fact sheet returned 403. |
| **Coast Guard Island (Base Alameda/PACAREA)** | Alameda | a large share of the "over 1,200 personnel" | [F Wikipedia]. SF Standard cites 1,500 active duty and 400 contractors, a secondary source [S]. |
| **USCG Training Center Petaluma** | Sonoma | permanent staff count not found | About 4,000 students a year [S]. Rural site, far from rail. |
| **NASA Ames / Moffett Field** | Santa Clara | NASA civil servants are **in** OPM data, so they should be in LODES; contractors are in UI data | About 1,256 NASA staff and 1,914 contractors (older SpaceNews) [S]. Moffett also has California Air National Guard (129th Rescue Wing) uniformed staff (count not found). |
| **USPS** | all | USPS is excluded from OPM data | Spread across the region. Small at any single site except processing plants such as Oakland and SF. Probably ignore. |

**Assessment:**
- Travis is the only large omission: about 7,000+ jobs, roughly 4% of Solano County employment (order of magnitude only; not computed from LODES).
- It sits in Fairfield, about 10+ km from any rail (the nearest is Capitol Corridor/Amtrak Suisun-Fairfield, which is excluded).
- A supplement is probably not decision-relevant for the metro network. If one is added, a single point of about 7,500 jobs at Travis AFB plus about 1,000 at Coast Guard Island would cover it.

## 6. Travel models, plans, mode share, costs and the fiscal context

- **MTC Travel Model One:**
  - An activity-based model (CT-RAMP, Java plus Cube), in production since about 2010. I did not verify its TAZ count.
  - Source for the rest: [S TRB 2012 paper].
- **Travel Model Two:**
  - Uses roughly 4,800 TAZs, 40,000 MAZs and 6,200 TAPs [S].
  - Versions [F GitHub]:
    - TM2.0 (Cube): used by TAM.
    - TM2.1 (with Emme transit capacity/crowding/reliability): never used.
    - TM2.2 (Emme-only, tm2py).
    - TM2.3 (ActivitySim/BayDAG): in development.
- **BART's ridership model:** BART uses its own Direct Ridership Models plus MTC-model derivatives for Link21. Not researched in depth.
- **Plan Bay Area 2050+:** Adopted by ABAG on 2026-03-19 and MTC on 2026-03-25 [S].

  Megaproject costs from the planning memo (YOE; the 2050+ drafts include O&M) [F MTC memo, Apr 2024]:

  | Project | PBA2050 | PBA2050+ draft |
  |---|---|---|
  | BART Core Capacity | $5.3B | $7.1B |
  | BSVII | $10.1B | $13.9B |
  | The Portal | $3.9B | $8.3B |
  | Valley Link initial segment | $2.9B | $2.8B |
  | Caltrain Enhanced Growth | $2.8B | $3.1B |
  | Dumbarton | $3.8B | $4.5B |
  | Stevens Creek LRT | $2.8B | $3.5B |
  | Link21 | $28.8B | $58.9B |
- **Mode share:**
  - MTC Vital Signs 2024 (ACS): transit **8%** of Bay Area commutes, drive about 69%, work from home 17% [F].
  - San Francisco residents' transit share was over 36% in 2019 [F].
  - No published rail-only regional share was found. ACS B08301 "subway or elevated rail" would give one.
- **Published costs per km (nominal, at completion):**
  - **Central Subway:** $1.578B budget (the 2021 estimate at completion was $1.891B) for 2.7 km (1.7 mi), about **$0.6-0.7B/km**. Mostly tunnel, 3 subway stations; opened 2023 [F].
  - **BART Berryessa (BSV Phase I):** about $2.3B [F]. Length is about 10 mi / 16 km, which I did **not** verify this session, giving about $0.14B/km. Mostly at grade and in trench.
  - **BSVII:** $12.7B / 9.7 km ≈ **$1.3B/km**. Mostly tunnel, 4 stations.
  - **Caltrain electrification (PCEP):** $2.44B over 82 km ≈ **$0.03B/km**. Electrification of an existing line only, so not comparable.
  - **The Portal:** $8.25B / 2.1 km ≈ $3.9B/km.
  - **SMART Healdsburg:** $269M / about 14.5 km ≈ $0.019B/km. Uses existing right-of-way.
  - **EBRC:** $453-653M / 3.9 km ≈ $0.12-0.17B/km. Elevated light rail.
- **Fiscal cliff:**
  - BART faced a $375-400M annual deficit from FY27 [F BART Facts]. Its Feb 2026 Alternative Service Plan threatened closures of up to 15 stations and a 9 PM end of service [F KQED].
  - Caltrain threatened to close one-third of its stations and run one train per hour [F Wikipedia].
  - The state gave MTC a $590M 12-year TIRCP bridge loan in Feb 2026 [F Grand Jury].
  - **SB 63 (Connect Bay Area Act, signed 2025-10-13) led to Regional Measure RTM on Nov 3, 2026. It PASSED.**
    - Vote: 62.24% yes, with 805,292 yes and 488,480 no per Wikipedia [F]. The page's stated total of 1,160,786 does not equal yes + no, so treat the counts as preliminary or uncertified.
    - Election-night figure was about 61.5% [F KQED].
    - Terms: 0.5% sales tax in Alameda, Contra Costa, San Mateo and Santa Clara, and 1% in SF, for 14 years. Raises about $1B a year for BART, Muni, Caltrain, AC Transit and others. Revenue flows from about April 2027 [F KQED; F BART FY27 budget].
  - SF Prop H (Muni parcel tax, about $184M a year) also passed [F KQED].
  - **Implication:** model today's service levels as the baseline. The cuts are averted.

## 7. Bay crossings and the 6 km edge limit

- **Transbay Tube:** 5.8 km immersed tube, maximum depth 41 m below sea level. Station to station (Embarcadero to West Oakland) is about 10 km [F].
- **Link21:** The Transbay-corridor crossing is **about 5 mi (about 8 km)**. An SFO-OAK crossing is about 9 mi (about 14.5 km); Dumbarton and San Mateo-Hayward crossings are described only as "longer." A rail bridge was rejected: it would need about 220 ft of clearance at a 3% grade [F Link21 memo, May 2024]. Concepts routed via Alameda/Mission Bay were studied.
- **Conclusion:**
  - **A 6 km maximum candidate-edge length would rule out any new SF-East Bay crossing.** Even the existing tube is a station-to-station edge of about 10 km.
  - It would also rule out every South Bay crossing (Dumbarton, San Mateo).
  - Options:
    - Exempt water-crossing edges, for example with a per-corridor allowance of about 10-15 km for links whose endpoints are on opposite shores.
    - Or allow an intermediate node on Yerba Buena/Treasure Island or Alameda. Via Alameda, each segment may fit under 6 km, but I have not verified those distances.
  - The base-network edge for the tube must be kept even if it exceeds the limit.
- I did not find authoritative bathymetry at other crossing points. Central-bay channel depths of tens of metres are typical; this is unverified, so do not use it numerically.

---

## Sources

Fetched [F]:
- https://sanjosespotlight.com/silicon-valley-bart-extension-hits-construction-milestone/ (Nov 2026)
- https://santaclara.courts.ca.gov/system/files/civil/vtas-management-and-oversight-bart-silicon-valley-phase-ii.pdf (Grand Jury, 2026-06-17)
- https://en.wikipedia.org/wiki/Silicon_Valley_BART_extension
- https://en.wikipedia.org/wiki/Eastridge_Transit_Center ; https://en.wikipedia.org/wiki/Story_station
- https://en.wikipedia.org/wiki/Santa_Clara_Valley_Transportation_Authority_light_rail
- https://www.sonomamarintrain.org/healdsburg ; https://en.wikipedia.org/wiki/Healdsburg_station ; https://en.wikipedia.org/wiki/Windsor_station_(California)
- https://www.kqed.org/news/12107133/death-spiral-averted-bay-area-transit-taxes-rtm-and-prop-h-declare-victory
- https://en.wikipedia.org/wiki/2026_Bay_Area_Regional_Measure_RTM
- https://en.wikipedia.org/wiki/The_Portal_(San_Francisco)
- https://en.wikipedia.org/wiki/Valley_Link
- https://www.kqed.org/news/12071302/aisha-wahab-lambasts-bart-for-failing-to-build-shovel-ready-irvington-station-in-fremont ; https://en.wikipedia.org/wiki/Irvington_station_(BART)
- https://www.bart.gov/news/articles/2026/news20260709 (Aug 10, 2026 schedule)
- https://www.bart.gov/sites/default/files/2026-01/BART_Facts_2026.pdf
- https://www.bart.gov/sites/default/files/2026-09/FY27%20Adopted%20Budget%20Memo_FINAL_SIGNED.pdf
- https://en.wikipedia.org/wiki/Transbay_Tube
- https://www.caltrain.com/news/caltrain-releases-electrified-schedule ; https://en.wikipedia.org/wiki/Caltrain ; https://en.wikipedia.org/wiki/Caltrain_Modernization_Program
- https://en.wikipedia.org/wiki/Oakland_Airport_Connector ; https://en.wikipedia.org/wiki/AirTrain_(San_Francisco_International_Airport)
- https://en.wikipedia.org/wiki/F_Market_%26_Wharves ; https://en.wikipedia.org/wiki/E_Embarcadero
- https://lehd.ces.census.gov/data/pseo_documentation.html
- https://en.wikipedia.org/wiki/Coast_Guard_Island
- https://mtc.ca.gov/sites/default/files/meetings/attachments/5983/Day2_2a_Attachment_B_Plan_Bay_Area_2050_Context_Setting_on_Megaprojects.pdf
- https://link21program.org/en/media/625/download?inline= (Link21 concept memo, 2024-05-13)
- https://github.com/BayAreaMetro/travel-model-two
- https://vitalsigns.mtc.ca.gov/indicators/commute-mode-choice
- https://en.wikipedia.org/wiki/Central_Subway_(San_Francisco) ; https://en.wikipedia.org/wiki/Berryessa/North_San_Jos%C3%A9_station
- OpenStreetMap API: https://api.openstreetmap.org/api/0.6/map.json (bbox queries; ids listed in §3 and the YAML); Overpass https://overpass-api.de/api/interpreter

Search-snippet only [S] (not fetched, or the fetch failed):
- https://www.transit.dot.gov/sites/fta.dot.gov/files/2024-08/CA-BART-Silicon-Valley-Phase-II-Eng-Profile-20240705.pdf (403)
- https://catc.ca.gov/-/media/ctc-media/documents/programs/baseline-agreements/2026-01/4-scvta-ba-bsvii.pdf
- https://vtabart.org/wp-content/uploads/2026/05/2026-03-CA-BSVII-OP25-ProjectMonitoringReport-051926-v1-1.pdf
- https://www.traylorconstructiongroup.com/newsroom/kiewit-shea-traylor-joint-venture-and-vta-sign-amended-restated-agreement-for-bart-silicon-valley-phase-ii/ ; https://www.railway.supply/vta-board-removes-kiewit-shea-traylor-from-bart-tunnel-project/ (429)
- https://www.vta.gov/projects/eastridge-bart-regional-connector (blocked) ; https://www.railway.supply/vta-finishes-eastridge-rail-tie-in-at-alum-rock-in-16-day-train-shutdown/ (429)
- https://localnewsmatters.org/2026/10/23/smart-healdsburg-rail-extension/ (403) ; https://www.pressdemocrat.com/2026/03/22/smart-healdsburg-windsor-extension/
- https://www.sonomamarintrain.org/sites/default/files/Documents/SMART_PrintableSchedule_April12_2026.pdf
- https://tjpa.org/media/40324/download?inline= ; https://www.sfcta.org/sites/default/files/2026-02/SFCTA_Board_Item5_TJPAPortalProjectFiscalYear2026PRESENTATION_2026-02-10.pdf
- https://www.hacienda.org/news-events/hacienda-online/pulse/2026/feature-stories/commuters-benefit-valley-link-plan
- https://www.fremont.gov/government/departments/public-works/public-works-projects/irvington-bart-station-project (403)
- https://www.bart.gov/news/articles/2026/news20260731-0 ; https://cbtcbook.com/blog/bart-train-control-modernization-timeline/ (unofficial)
- https://www.nbcbayarea.com/news/local/bart-longer-trains-commute/4116061/
- https://www.sfmta.com/media/40835/download (TCUP)
- https://mtc.legistar.com/View.ashx?GUID=3DB17862-A688-48D1-9DFB-B5B6DEACF597&ID=15462843&M=F (BART letter to MTC, 2026-04-23) ; https://www.sfgate.com/local/article/second-bay-area-transbay-tube-reaches-milestone-19944130.php
- https://planbayarea.org/sites/default/files/documents/2026-04/Final_Plan_Bay_Area_2050_Plus_Transportation_Project_List_Report.pdf
- https://www.foglinesf.com/p/geary-rail-study ; https://sf.streetsblog.org/2026/01/22/samtrans-survey-abandons-dumbarton-rail ; https://www.bart.gov/about/projects/liv
- https://www.travis.af.mil/Units/Fact-Sheets/Article/855904/travis-air-force-base/ (403) ; https://simpleflying.com/largest-us-air-force-bases-by-population/ ; https://www.dailyrepublic.com/lifestyle/solano-life-2025-travis-afb-protecting-and-serving/article_9e869568-14b9-4d51-b7ae-ceee78478f28.html
- https://sfstandard.com/2025/10/23/coast-guard-island-trump-deployment/ ; https://spacenews.com/nasas-silicon-valley/ ; https://sgp.fas.org/crs/misc/R43590.pdf
- https://onlinepubs.trb.org/onlinepubs/conferences/2012/4thITM/Papers-A/0117-000082.pdf
