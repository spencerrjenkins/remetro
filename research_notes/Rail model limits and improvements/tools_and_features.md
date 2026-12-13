# Comparable tools, trust evidence and feature gaps for the rail network design web app

Compiled 2026-12-12. Evidence tags on each finding:
**[V]** page, paper, file or API opened and read. **[S]** seen only in search results or abstracts; check before quoting.
**[T]** measured for these notes on the project's own data (method stated). **[R]** read in the repository.
Effort estimates (S ≤ 2 days, M ≈ 1 week, L ≈ 2–4 weeks, XL > 1 month) are my judgment, not sourced.

## 0. What already exists, and the ranked feature gap list

### Takeaway
The largest gap is that a drawn line gets a price but no riders. A test port shows this can be fixed entirely client-side: the exact objective runs in about 80–170 ms in one JavaScript thread, with roughly 2–3 MB of extra gzipped data per region. The most urgent issue is not a feature: WMATA's terms appear to conflict with asking visitors for their own key, which is how Metrorail live positions work today.

### Cited Findings
**Already in the app (do not propose again)** [R] — README.md "Web app", docs/ADAPTING.md, web/src:
- Baseline/proposal comparison with a plain-language Overview table, definitions, who gains, and build order.
- Text ranges: a 90% trip interval ("uncertainty in the estimated travel behavior only"), cost P80 and an optimism-bias median, as bullets (`overview.ts`).
- Trip tab: station-to-station journeys side by side, plus a per-station "stations within reach" view that shades station dots (`trip.ts`). It is not door to door and draws no area isochrone.
- Sketch tab: route along candidate edges, cost, run time, alignment, technology choice and design-rule checks. It saves one line as JSON with a fixed 6-minute headway (`sketch.ts`). No ridership, no multi-line plan, no editing or removal of existing lines, no import, no share link.
- URL hash stores region, base, proposal, tab and section (`main.ts` `syncHash`). Sketches and trips are not in the URL.
- Method tab: good/fair/weak grades, station and OD scatter, trip-length distribution, sensitivity tornado, UTRP benchmarks, coefficients.
- Live trains: BART countdowns (inferred positions) without a key; WMATA and MTS with the visitor's key; Muni, Caltrain and VTA only via the dev-server proxy. Live data "are for display only: no result uses it".
- Tables behind charts, keyboard navigation, reduced motion, forced colors, light/dark, zoom buttons.
- Repository: GTFS export of every design (`outputs/<region>/gtfs`), hashed data manifest, CITATION.cff, generated paper numbers.

### Inferences
**Ranked proposals.** "Client" means static hosting is enough.

| # | Feature | Evidence for it | Runs where / data | Effort | Priority |
|---|---|---|---|---|---|
| 0 | Fix live-feed compliance: stop collecting visitors' WMATA keys; use the owner's key server-side, or ask WMATA in writing | WMATA terms §5, §6, §8 (Q6) | Small worker or scheduled snapshot | S–M | Do first |
| 1 | **Live ridership for sketches** (trips, rider value, new-station entries, cost per trip), with deltas against the chosen baseline | Own benchmark (Q4); rapid iteration is central to Conveyal, Remix and CoAXs | Client, Web Worker; +2–3 MB gzip per region, lazy-loaded | M–L | Highest |
| 2 | **Full scenario editor**: several lines, change headway, extend/cut/remove a line, undo history, save locally, share by URL, import/export JSON and GTFS | Conveyal's modification/scenario model; Remix, Podaris | Client; URL or file | L | Highest |
| 3 | **Uncertainty shown as outcomes, not adjectives**: paired-draw dotplot of the *difference* between plans ("better in 43 of 50 draws") next to a number range | Fernandes 2018; van der Bles 2020; Budescu (Q3) | Pipeline exports 50–200 paired draws; or client re-runs kernel | M | High |
| 4 | **Structural error band from history**: forecast-vs-actual reference class beside the sampling interval | 164 US projects averaged 24.6% below forecast (Q8) | Client; small table | S | High |
| 5 | **Area isochrones and door-to-door trips** from any map click or address, rail + walk, baseline vs proposal | CoAXs evidence (Q2); standard in Conveyal/Remix/Podaris | Client; reuses the access tables from #1 | M | High |
| 6 | **Measured service layer**: observed headways, run times, cancelled trips, from archives; used for baseline waits and shown as "timetable vs reality" | CoAXs participants were disappointed by perfect-schedule baselines; Wessel & Farber (Q2, Q6) | Pipeline; Cal-ITP TIDES for California, self-collected for WMATA/BART | L | High |
| 7 | **Backcast page**: withhold an opened extension, predict it, compare | GAO/FTA before-and-after practice (Q8) | Pipeline + static page | M–L | High |
| 8 | Model card per region + versioned data release with DOI + forecast registry file | FAIR4RS, MATSim on Zenodo, forecastcards (Q7) | CI | S–M | Medium-high |
| 9 | Accessible sketching: add stations from a searchable list, reorder/remove buttons, pan buttons | WCAG 2.2 SC 2.5.7 (Q7) | Client | S | Medium-high |
| 10 | Budget mode: "you have $10B", compare with the optimizer's plan at the same budget, export a one-page brief | Participatory budgeting tools (Q2) | Client after #1 | M | Medium |
| 11 | Live positions via cached proxy for Caltrain/Muni/VTA/SMART | 511 terms allow redistribution; CORS blocks direct use (Q6) | Worker + cache | S–M | Medium |
| 12 | Bus in door-to-door access and isochrones | MOTIS/minotor show feasibility (Q5) | Client timetable file, or precomputed bus skims | L–XL | Medium; only display value unless the demand model uses it |
| 13 | Local optimizer assist: "improve my line" (insert/drop/extend a station, pick best of neighbors) | Possible at ~6–12 evaluations/s per thread in plain JS, more with workers (Q4) | Client | M after #1 | Medium |
| 14 | Pixel/sampling map for zone access change | Mason et al. 2026 (Q3) | Client; needs zone-level draws | M | Low-medium |
| 15 | WebGPU or Pyodide port | No need shown (Q4) | — | L | Not recommended now |

- Ordering logic: #1 unlocks #2, #3, #5, #10 and #13, because they all need the same kernel and tables in the browser.
- **Guardrail for #1:** San Diego's own checks are weak, so sketch ridership there should be shown as a rank or ratio against known plans, with the weak badge beside the number. Sketched lines also escape the optimizer's screening.

### Gaps
- No user research exists for this app, so priorities rest on literature from other tools.

## 1. What do comparable tools offer, and how open are they in 2026?

### Takeaway
Professional tools win on live what-if loops, schedule-based multimodal access, bus, operating plans and collaboration. No open, browser-only tool I found combines drawing a line, costed alignment, calibrated ridership, welfare measures, uncertainty and published validation. The nearest product in concept is a closed-source game.

### Cited Findings
**Conveyal Analysis / R5**
- R5 engine: MIT, active (last push 2026-12-03; release v7.6 on 2026-08-01). [V] — [GitHub conveyal/r5](https://github.com/conveyal/r5)
- The public UI repo is MIT but stale: last push 2022-01-13. The README says it needs R5 v6.4, that later versions no longer work with it, and that Conveyal gives no support for third-party deployments. [V] — [analysis-ui](https://github.com/conveyal/analysis-ui). So the engine is open, but the current product is effectively a hosted service.
- Scenarios are named sets of "modifications" (for example adding a line or changing a line's speed), with fixed "No modifications" and "All modifications" scenarios; they can be copied and mapped. [V] — [Conveyal docs: edit scenario](https://docs.conveyal.com/edit-scenario)
- For headway-based routes it simulates many feasible timetables and reports a chosen percentile of the travel-time distribution over a departure window (default median). [V] — [Conveyal methodology](https://docs.conveyal.com/analysis/methodology)

**Remix (Via)**: closed, enterprise
- Vendor page: live scenario planning, simultaneous team editing, street design, on-demand zones, scheduling, GTFS updates, public feedback; a DART quote cites real-time impact on low-income and minority populations. It still lists "Ridership predictions coming to Remix". [V] — [Remix](https://ridewithvia.com/products/remix)
- June 30, 2025 post: "Ridership Modeling" was a roadmap item using anonymized Citymapper data, with a King County Metro case study. [V] — [New in Remix](https://ridewithvia.com/resources/new-in-remix-june)
- Travel-time isochrones ("Jane"), forward and reverse; Title VI report generation. [S] — [Remix documentation exhibit](https://www.prorfx.com/Storage/110S34471_051/ProRFx/Upload/Attachments/General/Exhibit%20A%20-%20Remix%20Software.pdf)
- A competitor puts typical suites at $20,000–150,000+ a year and credits Remix with workshop tools such as side-by-side scenarios and stakeholder voting. Interested party. [V] — [GTFS·X comparison](https://www.gtfsx.com/compare/remix/)

**GTFS·X**: free GTFS editor; $2,988/year Planner plan with cost estimates, coverage, Title VI and feed publishing; states it has no drag-to-edit network design. [V] — [same page](https://www.gtfsx.com/compare/remix/)

**Podaris**: closed, UK
- Bus, rail, demand-responsive and active travel in one model; GTFS/TransXChange/NeTEx exchange; costs update with each edit; isochrones over population; a simplified public "Engage" view with comments on the map. Vendor claims. [S] — [Podaris](https://www.podaris.com/), [planning features](https://www.podaris.com/features/planning)

**Replica**: closed data platform
- On 2026-11-03 Arity (an Allstate subsidiary) announced a definitive agreement to buy the rest of Replica, expected to close in 2026. [V] — [press release](https://www.prnewswire.com/news-releases/arity-to-acquire-replica-giving-businesses-and-agencies-a-more-complete-view-of-mobility-302927072.html). I found no confirmation of closing.

**TBEST (Florida DOT)**: free, Windows, depends on Esri software
- Build 5.2.12 dated 2026-09-30; "Lite Mode" without ArcGIS Pro. Stop-level bus ridership forecasting. [S] — [release notes](https://tbest.org/wp-content/files/TBEST52_ReleaseNotes.html), [What's new in 5.0](https://tbest.org/whats-new-in-tbest-5-0/). Listed as closed source in an older community list. [S] — [awesome-transit](https://github.com/MobilityData/awesome-transit)

**FTA STOPS**: free federal forecasting package
- Latest version found is v2.53 (guide file dated September 2024). [S] — [user guide](https://www.transit.dot.gov/sites/fta.dot.gov/files/2024-09/STOPS-User-Guide-v2-53-v.pdf). FTA's live page returned 403, so a later version cannot be excluded.

**Routing libraries and servers** (license and activity from the GitHub API, 2026-12-12) [V]
- [r5r](https://github.com/ipeaGIT/r5r): v2.5.0 (2026-11-08). [r5py](https://github.com/r5py/r5py): v1.1.7 (2026-06-29). Both are R/Python wrappers on R5, so Java, not browser.
- [OpenTripPlanner](https://github.com/opentripplanner/OpenTripPlanner): v2.10.0 (2026-09-09). Server.
- [MOTIS](https://github.com/motis-project/motis): MIT, v2.11.4 (2026-10-21). Server; it powers [Transitous](https://github.com/public-transport/transitous), a community-run instance.
- [AequilibraE](https://github.com/AequilibraE/aequilibrae): Python transport modeling, active 2026-12.
- [A/B Street](https://github.com/a-b-street/abstreet): Apache-2.0; last release January 2024, last push 2025-09. Precedent for serious transport simulation compiled to run in a browser; now slow-moving.
- [minotor](https://github.com/aubryio/minotor): MIT, active; RAPTOR in TypeScript running in the browser (see Q5).
- [transitland-lib](https://github.com/interline-io/transitland-lib): v1.4.2 (2026-11-26). Transitland's pricing page returned 403, so I could not verify current plans.

**Fantasy-map and game tools**
- [MetroDreamin'](https://metrodreamin.com): draw lines anywhere, share publicly, browse others' maps [V]; source [AGPL-3.0](https://github.com/the-nemz/metro-dreamin), last push 2026-02. Its strength is public galleries and sharing.
- [Rail Map Painter](https://github.com/railmapgen/rmp): GPL-3.0, schematic map drawing, very active. [V]
- [Subway Builder](https://www.subwaybuilder.com/simulation): commercial desktop game. It uses LODES for homes and workplaces, a distance gravity model calibrated per city, separate airport and college demand, income-based value of time, and range-RAPTOR over a 30-minute window. Weights: walk 1.39×, wait 1.37×. Transit competes with driving and walking each time the network changes. [V] Released on Steam 2026-07-17 at about $30–40. [S] — [review coverage](https://insertcoins.press/en/articles/subway-builder-test). I found no published validation against observed ridership.

**Academic optimization / RL**
- Holliday et al.: GNN-guided transit design, up to 19% lower simulated cost than the existing network in Laval. [S] — [paper](https://www.tandfonline.com/doi/full/10.1080/21680566.2025.2561863). Code is GPL-3.0 and command-line. [V license] — [transit_learning](https://github.com/AHolliday/transit_learning)
- [MetroGNN](https://arxiv.org/pdf/2403.09197) and a [tabular RL paper on fair metro expansion](https://arxiv.org/pdf/2606.04167). [S] My one search found no interactive planner-facing demo of these methods.

### Inferences
- What this app lacks against the field, most useful first: live evaluation of edits; a composable scenario model; area isochrones; bus; time-of-day and schedule variability; collaboration/comments; sharing of user work; non-commute demand; fleet and crew schedules.
- What this app has that they mostly do not show: an optimizer baseline to beat, published per-region failure flags, sensitivity of the *conclusion*, cost reference classes and full open code. Lean into these.
- Subway Builder shows public appetite for demand feedback on drawn lines. "Same idea, but open, calibrated and with its errors published" is a clear position. Its airport and college treatment is also a plain precedent for the app's missing non-commute trips.
- Skip: crew scheduling, GTFS feed management and street design. They are crowded markets and off-mission.

### Gaps
- Prices, accuracy and current ridership features of Remix and Podaris are not public. I did not test any closed product.

## 2. Why are planning tools not used, and what improves use and understanding?

### Takeaway
Usability alone does not make a planning tool useful. Fit to the decision, transparency and facilitated dialogue matter more. Interactive accessibility maps can improve dialogue, but samples are small, and tools that assume perfect schedules can lower enthusiasm and credibility.

### Cited Findings
- **CoAXs framing experiment** (Stewart & Zegras 2022; small workshops): accessibility/isochrone version vs path/travel-time version. Both were judged useful. The accessibility version seemed to mitigate skepticism and car users' predispositions and focused people on others' travel, at some cost in usability. Many participants reported *decreased* enthusiasm after either version, which the authors suggest may stem from "an unrealistic baseline, which assumes perfect schedule adherence". They recommend showing actual service and reliability, and note both views could be superimposed in one tool. [V, full text] — [JTLU 15(1)](https://jtlu.org/index.php/jtlu/article/view/1760)
- **CoAXs workshops** (Stewart 2017): use of accessibility features correlated with alignment and imagination, which correlated with self-reported learning and dialogue quality. The author says results are not robustly generalizable and calls for adding unreliable service. [V abstract] — [MIT](https://mobility.mit.edu/biblio/stewart-mapping-transit-accessibility-possibilities-public-participation/)
- **Tshwane, South Africa**, four sessions in July 2018: modest effect. [S] — [University of Pretoria repository](https://repository.up.ac.za/server/api/core/bitstreams/4d1da295-318e-4647-8efd-809ba2c0d330/content)
- **Systematic review of 16 interactive map-table studies** (2000–2018): all report intensive collaboration, but only 3 of 16 set a framework in advance and measured it systematically; only 4 of 16 involved laypeople; 176 positive statements vs 20 negative, which the authors link to publication bias; adoption in practice is not shown. [V, about two-thirds of the text] — [IJGI 9(1):49](https://www.mdpi.com/2220-9964/9/1/49)
- **te Brömmelstroet**, five experiments: tools scored well on user-friendliness and that tracked enthusiasm, but improvements in planning quality appeared only in a few cases, mainly insight and consensus. [S] — [TR-A](https://www.sciencedirect.com/science/article/abs/pii/S0965856416306838)
- **Jiang, Geertman & Witte 2020**, international questionnaire: utility and usability raise usefulness; context can undermine it. [S] — [CEUS 83](https://www.researchgate.net/publication/342093236_Ignorance_is_bliss_An_empirical_analysis_of_the_determinants_of_PSS_usefulness_in_practice). Their companion paper argues better technology alone does not secure uptake. [S] — [EPB](https://journals.sagepub.com/doi/full/10.1177/2399808320934824). Work on contextual factors found no significant effect of user-friendliness on usefulness. [S] — [thesis chapter](https://d-nb.info/1217655085/34). These two sets of results partly conflict on usability.
- **Budget-allocation engagement tools**: "Design Your Transit System" has been commissioned by more than 40 agencies, per its vendor. [S] — [BlinkTag](https://blinktag.com/projects/design-your-transit-system). Denver's 2017 version gave $100 to spend, e.g. $20 frequency and $15 transit lanes. [S] — [Streetsblog Denver](https://denver.streetsblog.org/2017/05/08/imagine-the-money-to-improve-denver-transit-is-in-your-hands-how-would-you-spend-it/). TCRP Report 46 gives a priced trade-off survey method. [S] — [TCRP 46](https://onlinepubs.trb.org/onlinepubs/tcrp/tcrp_rpt_46-e.pdf)

### Inferences
- Put isochrones (access framing) and trips (time framing) on one screen: a clicked origin should show both the reachable area and jobs, and named example trips.
- A "timetable vs what riders got" switch addresses the most specific failure reported in the CoAXs work.
- For workshops: a presenter mode (large type, locked view, saved scenario list), side-by-side maps, and a printable one-page summary with limits printed on it. Low cost, and aimed at context fit.
- A budget mode with hard trade-offs is better grounded in practice than open drawing with no constraint.

### Gaps
- I found no controlled evidence that standalone online sketch tools improve decisions. Outcome data from the budget tools were not found. CoAXs results are small-sample and workshop-based.

## 3. How should model uncertainty be shown to lay and expert users, including on maps?

### Takeaway
Show numeric ranges beside the estimate and discrete outcomes (quantile dotplots) for decisions. Avoid bare words. On maps, do not rely on a bivariate color scheme to hide weak signals; sampling-based maps do better but need care.

### Cited Findings
- **Quantile dotplots improve transit decisions** (Fernandes et al., CHI 2018, incentivized experiment): 50-dot plots gave 97% of the optimal expected payoff (95% CI 95–98), 5 points above the no-uncertainty control (CI 2–8), with within-person SD 4 points lower (CI 2–6). CDF plots were nearly as good. Both beat text, which was sensitive to the interval stated. [V] — [paper](https://idl.cs.washington.edu/files/2018-UncertaintyBus-CHI.pdf)
- **Numeric ranges barely cost trust; words do** (van der Bles et al., PNAS 2020, five experiments, n = 5,780). Meta-analytic effect on trust in the number: numeric range d = −0.15, verbal statement d = −0.55. On trust in the source: −0.03 vs −0.21. [V] — [PMC7149229](https://pmc.ncbi.nlm.nih.gov/articles/PMC7149229/)
- **Words are misread** (IPCC studies, Budescu et al.): readers pull likelihood terms toward 50%. Guideline-consistent readings were 27% with a lookup table and 40% with numbers printed beside the words. [S] — [multi-country study](https://www.academia.edu/82974752/The_interpretation_of_IPCC_probabilistic_statements_around_the_world), [2012 paper](https://storm.colorado.edu/~whan/ATOC4800_5000/Spring_2018/Materials/Effective_communication_of_unc.pdf)
- **Maps** (Mason, Rogers, Kleffner & Cook, IEEE VIS 2026; 137 participants; five designs): a bivariate value/uncertainty map was "functionally identical to a choropleth map" at suppressing invalid signals. Value-suppressing palettes interfered but did not track significance, hiding everything at the highest variance. Pixel and transparency maps that show sampled draws followed the theoretical tests best. Limits: color only, equal variances, online convenience sample; transparency colors drift from the legend. [V] — [arXiv 2608.17976](https://arxiv.org/html/2608.17976)
- Earlier value-suppressing palette work found users made more cautious choices than with bivariate maps. [S] — [Correll, Moritz & Heer, CHI 2018](https://www.domoritz.de/papers/2018-VSUPs-CHI.pdf)
- **Hypothetical outcome plots**: a review credits animation with making uncertainty harder to ignore. [S] — [Padilla, Kay & Hullman](http://space.ucmerced.edu/Downloads/publications/Uncertainty_Visualization_Padilla_Kay_Hullman_2022.pdf). A 202-person scatterplot study found only slight promise. [S] — [VIS 2022](https://ryanrossi.com/pubs/VIS22-Uncertainty-Visualizations.pdf)

### Inferences
- **Replace the range bullets with a figure.** Headline in frequency form ("In 43 of 50 model runs this plan beats the baseline plan X on rider value"), a 50-dot plot of the difference, then the numeric range. Draws must be *paired* across plans (same coefficients, same costs); separate intervals overstate doubt about the ranking.
- **Split two kinds of doubt.** Sampling error (bootstrap draws) and structural error (model misses in this region; history of forecasts). The present 90% range covers only the first, and the app says so. Show both bars together; a narrow bar alone may be read as total uncertainty.
- **Keep good/fair/weak, but always with the number and its consequence** beside it ("weak: typical station is off by N%; use for ranking only"). The Method tab mostly does this. The grade should also appear next to headline ridership on Overview and in any sketch result.
- **Maps:** for zone access change, mask or pixelate zones whose sign is unstable across draws rather than adding a second color axis. For line and station loads, print ranges in the tooltip and the table. Avoid animated outcome plots on the map: trains already move, and reduced-motion users need a static equivalent.
- If draws are not available for user sketches, the client can compute them: about 50 coefficient draws at 80–170 ms per single-threaded evaluation is roughly 4–9 s per network before optimization, acceptable in the background after the point estimate appears (Q4).

### Gaps
- I found no study of uncertainty displays for transit *ridership forecasts*, or for network maps made of lines. Transfer from bus-arrival and choropleth studies is an assumption.

## 4. Can user-drawn lines be evaluated for ridership live in the browser?

### Takeaway
Yes, with ordinary JavaScript in a Web Worker and no approximation. In my test the exact kernel took 80–97 ms (Washington) and 128–170 ms (Bay Area) on one thread, plus about 8–38 ms for the station skim. WebAssembly, WebGPU, Pyodide and shared memory are optional, not prerequisites.

### Cited Findings
**Benchmark on this project's data [T]** (Apple M2, 8 cores, Node 26, the same V8 engine family as Chrome; plain JS port of `zone_to_station` and `od_trips`; median of 10 runs after warm-up; baseline = committed network, proposal = `expansion_10B`). Trips matched the Numba kernel to about 1e-9 relative.

| Region, network | OD pairs in kernel | Active stations | 1 worker | 2 | 4 | 8 | Numba (8 threads) |
|---|---|---|---|---|---|---|---|
| Washington baseline | 1,215,533 | 119 | 80 ms | 42 | 30 | 20 | 20 ms |
| Washington + $10B | 1,215,533 | 130 | 97 ms | 54 | 37 | 28 | 21 ms |
| Bay Area baseline | 1,499,227 | 274 | 128 ms | 74 | 67 | 40 | 45 ms |
| Bay Area + $10B | 1,499,227 | 283 | 170 ms | 78 | 60 | 43 | 46 ms |

- Pairs that can never use rail are dropped (servable filter): 2,517,880 → 1,499,227 in the Bay Area.
- Timing covers zone-to-station plus the OD pass for trips and rider value. It excludes compacting access tables to active stations, the low-wage and zero-car sums, and the station skim.
- **Station skim**: the app's *existing* TypeScript router (`router.ts`), run from every active station, took 8.4 ms (Washington, 130 stations), 38.2 ms (Bay Area, 283) and 2.7 ms (San Diego, 97).

**Payload [T]** (zlib level 9; GitHub Pages serves gzip)

| | Washington | Bay Area |
|---|---|---|
| OD table, all pairs (origin counts, delta-coded destination, 8-bit flow) | 1.17 MB | 2.50 MB |
| Access tables (two 32-column tables, costs rounded to 0.1 min) | 0.56 MB | 0.69 MB |
| **Total** | **~1.7 MB** | **~3.2 MB** |

- Flows above 255 need an escape code (maxima are 235 and 532). Static utility is recomputed in the browser from zone attributes, adding a few kB per zone column. San Diego is smaller (477,457 pairs).
- For scale: the Bay Area bundle already ships a 4.1 MB uncompressed `zones.geojson`. [R]

**Aggregation options [T]** (error in the *gain* of the $10B plan over the baseline)

| Method | Pairs kept (DC / Bay) | Error in added trips | Error in added rider value |
|---|---|---|---|
| Systematic flow-weighted sample, 25% | 304k / 375k | 0.4% / 0.4% rms | 0.5% / 0.3% rms |
| Same, 10% | 122k / 150k | 1.4% / 0.7% | 1.6% / 1.2% |
| Destinations merged to tracts | 961k / 1.22M | −2.5% / −1.5% | −3.1% / −3.5% |
| Both ends merged to tracts | 593k / 764k | −3.9% / −1.5% | −4.6% / −3.7% |

- Samples: 8 draws each, same sample on both networks. One large plan per region was tested; a single short line will have larger *relative* error.

**Platform facts**
- GitHub Pages does not let sites set the COOP/COEP headers needed for `SharedArrayBuffer`. [S] — [GitHub discussion #13309](https://github.com/orgs/community/discussions/13309). Workaround: [coi-serviceworker](https://github.com/gzuidhof/coi-serviceworker) (MIT, last push December 2023 [V]), which reloads the page on first visit and does not work where service workers are off. [S] — [example report](https://github.com/ElekLabs/digikit/issues/73)
- WebGPU ships in Chrome/Edge, Safari 26 and Firefox on some platforms; Linux and older devices vary, so a fallback is needed. [S] — [web.dev](https://web.dev/blog/webgpu-supported-major-browsers), [November 2026 support table](https://threejsresources.com/webgpu/browser-support)
- Pyodide: Python threads are unavailable and Numba has no wheel on the standard PyPI route. [S] — [python-graphblas PR](https://github.com/python-graphblas/python-graphblas/pull/683). A Numba build exists via emscripten-forge/JupyterLite. [S] — [HARK issue](https://github.com/econ-ark/HARK/issues/1806)
- One solver author reports native about 2.5–3× faster than WASM SIMD. [S] — [felupe-faer](https://github.com/adtzlr/felupe-faer/issues/26)
- GitHub Pages: 1 GB site, soft 100 GB/month traffic; gzip observed, Brotli not. [S] — [limits summary](https://supadrop.host/blog/github-pages-limits/), [SpeedVitals](https://speedvitals.com/blog/github-pages-vs-cloudflare/)

### Inferences
**Recommended design**
1. `remetro export` writes `kernel.bin` per region: OD sorted by origin, quantized access tables, zone attributes, coefficients and scale. Fetch it only when Sketch opens. Make sure the host compresses it (or store it gzipped and use `DecompressionStream`).
2. One Web Worker holds the data. On each edit: skim (Router), compact access, zone-to-station, OD pass. Expect about 0.1–0.3 s on a laptop. On a phone assume 3–6× slower (my assumption; measure it).
3. **No shared memory needed for parallelism.** OD is grouped by origin, so each worker can own a block of origins and compute its own zone-to-station rows. Only the small station matrix (≤ 283² floats ≈ 320 kB) is sent per edit.
4. On slow devices evaluate a 10–25% flow-weighted sample first, then refine to the full set. Prefer sampling to tract aggregation, which is biased downward here and saves less.
5. Test parity in CI: same networks through Python and TypeScript, tolerance from quantization (target < 0.1% on gains).
6. Port in stages: trips + rider value → station entries and line loads → equity splits and jobs within 45 minutes. The Python assignment step takes 377 ms and the full report 1.9 s [R, docs/PERFORMANCE.md], so do those on "pause", not on every drag.
7. Incremental speed-up if needed: adding a line changes costs only for affected origins; or use WASM SIMD. WebGPU adds precision, readback and fallback work for a task already under 0.2 s.
- Pyodide is the wrong tool for the live loop. It could serve a "reproduce this in Python" notebook.
- An exact browser kernel also permits a small local search ("improve my line"): tens to hundreds of candidates in a few seconds to a minute. It should be labeled a local improvement, not an optimum.
- Headway feedback matters: the sketch is fixed at 6 minutes. Let users set it, and charge fleet and operating cost, or longer trains become free.

### Gaps
- Not tested in actual browsers, on phones, or in Safari/Firefox engines. Memory on low-end phones is untested: raw Bay Area arrays are ~24 MB for OD (four 4-byte arrays × 1.5M), and zone-to-station adds ~10 MB, plus access tables ~4 MB.
- Numbers are from one machine under normal background load.

## 5. Isochrones, door-to-door trips and buses in the browser

### Takeaway
Rail-plus-walk isochrones and door-to-door trips can reuse the access tables needed for live ridership, so they are cheap once that ships. Bus is feasible client-side with a RAPTOR library and one-day timetable files of a few MB, but belongs in the model first; otherwise the map and the ridership would disagree.

### Cited Findings
- **minotor** (MIT, TypeScript): RAPTOR point and range queries and isochrones in the browser, with a web-worker demo. GTFS must be pre-parsed in Node. One service day for all Switzerland is about 20 MB (5 MB compressed); Denmark 7 MB (1.8 MB). Whole-minute times; one day per file; default 5 transfers; no real-time mentioned. [V] — [README](https://github.com/aubryio/minotor)
- **MOTIS/Transitous**: a public community API that answered my geocoding request with `Access-Control-Allow-Origin: *`. [T, one request] — [api.transitous.org](https://api.transitous.org/api/v1/geocode?text=union+station). It only knows real networks, not proposals.
- **Address search without a key**: Photon and Nominatim both returned open CORS headers. [T] — [Photon](https://photon.komoot.io/), [Nominatim](https://nominatim.openstreetmap.org/). Check their usage policies before relying on them.
- **GTFS for bus**: the Mobility Database catalog and its keyless feed mirrors send `Access-Control-Allow-Origin: *` (catalog 3.2 MB). [T] — [catalog CSV](https://files.mobilitydatabase.org/feeds_v2.csv). The project already uses these mirrors. [R]
- Conveyal treats the spread of travel time over a departure window as part of the result. [V] — [methodology](https://docs.conveyal.com/analysis/methodology)

### Inferences
- **Isochrone recipe (M):** clicked point → nearest block group's access row → station times → each zone's best egress → zone shading at 15/30/45/60 minutes, with jobs and people reached, for baseline, proposal and difference. Zones already have polygons. This matches the model's own "jobs within 45 minutes". A smoother contour from a grid with straight-line walk × circuity is cosmetic, and should be labeled approximate.
- Precision caveat: block-group access means everyone in a zone gets the same walk. Say "from this neighborhood", not "from this address". Street-level walking needs an OSM walk graph per region (several MB tiled), with little gain for a sketch tool.
- **Bus stages:** (1) show bus lines and frequency on the map (S); (2) precompute block-group-to-station bus access times in the pipeline and add them to the access tables (M–L; improves the model, no browser cost beyond the same tables); (3) full bus routing client-side with a RAPTOR library (L–XL). Stage 2 is the best value.
- Stage 3 has a design problem no library solves: what the buses do when a new rail line opens. Present real bus schedules with a new metro as "buses unchanged".

### Gaps
- I did not measure bus timetable size for WMATA/Muni/AC Transit/MTS, nor minotor's query speed (not published in the README).

## 6. Real-time data: keyless access, CORS, caching patterns and archives

### Takeaway
Only BART is usable from a static page without a key. WMATA's terms bar requiring or collecting user keys, so the present design needs a server-held key or WMATA's permission. The best source for *improving the model* is Cal-ITP's open TIDES archive of vehicle positions for California; Washington has no equivalent public archive that I found.

### Cited Findings
**Feed status, tested 2026-12-12 with a foreign `Origin` header [T]**; authentication from the [Mobility Database catalog](https://files.mobilitydatabase.org/feeds_v2.csv) and [Cal-ITP feed table](https://github.com/cal-itp/watch-the-tides/) [V]

| Agency | Vehicle positions | Key | Browser (CORS) |
|---|---|---|---|
| BART | None published: trip updates and alerts only | None | `etd` JSON: `*`. The GTFS-RT URLs returned 200 **without** a CORS header, so proxy needed |
| WMATA rail | `api.wmata.com/gtfs/rail-gtfsrt-vehiclepositions.pb` | Yes (401 without) | `*` |
| San Diego MTS | `realtime.sdmts.com/.../MTS.pb` | Yes (500 without) | Echoes the origin, so allowed |
| Muni, Caltrain, VTA, SMART | `api.511.org/transit/vehiclepositions?agency=SF / CT / SC / SA` (`RG` = whole region) | Yes (401 without) | No CORS header: blocked |
| NCTD (COASTER, SPRINTER) | `api.goswift.ly/real-time/nctd/gtfs-rt-vehicle-positions` | Yes, Swiftly key (401 without) | No CORS header: blocked |

- BART lists only trip updates and service alerts, with no registration, under a short license agreement. [V] — [BART GTFS-RT](https://www.bart.gov/schedules/developers/gtfs-realtime)
- 511.org's default limit is 60 requests per hour per token; a higher limit can be requested. [S] — [511 transit data](https://511.org/open-data/transit). The app already assumes this. [R]

**WMATA terms** [V] — [developer.wmata.com/license](https://developer.wmata.com/license)
- §5: "do not require your users to obtain their own keys from WMATA to use your Application (for example, in an attempt to circumvent call limits)".
- §6 prohibits "To request, collect, solicit or otherwise obtain access to ... API Keys ... other than what WMATA provides to you for your own account", and creating an API that enables access to the data outside WMATA's API.
- §8(a) prohibits sharing transit data "except with your Application's users"; §8(b) requires written authorization to re-serve data to third parties through your own API. §9 requires deleting stored data on termination.

**511 terms** [V] — [511 Data Disseminator Agreement](https://511.org/sites/default/files/pdfs/511_Data_Agreement_Final.pdf)
- Grant a royalty-free license to "use, sublicense, copy, distribute, and store" the data, create derivatives and display it publicly. Conditions include not selling it standalone as received, acknowledging the source, not using agency logos without permission, and documenting the product to MTC within 30 days of launch.

**Cheap server patterns**
- Cloudflare Workers Free: 100,000 requests a day, 10 ms CPU per call; R2 has no egress fee. [S] — [Cloudflare pricing](https://developers.cloudflare.com/workers/platform/pricing/). Five cron triggers per account on Free. [S] — [third-party limits sheet](https://workerfuse.com/blog/cloudflare-workers-limits)
- GitHub Actions cron: minimum 5-minute interval, runs delayed or dropped under load, schedules disabled after 60 days without activity in public repos. [S] — [community thread](https://github.com/orgs/community/discussions/214082), [guide quoting docs](https://cronit.app/posts/github-actions-cron.html)

**Archives for measuring actual service**
- **Cal-ITP TIDES bucket** `gs://calitp-tides`: `vehicle_locations` (position, time, vehicle, trip, stop, speed) and `trips_performed`, for 120+ California organizations; Parquet partitioned by organization, feed and date; updated Mondays and Thursdays; **CC BY 4.0**; requester-pays (needs a Google Cloud billing project; "pennies for a day or two"). A small LA sample needs no account. [V] — [watch-the-tides](https://github.com/cal-itp/watch-the-tides/)
- Its published feed table lists vehicle-position feeds for **Muni, Caltrain, VTA, SMART, San Diego MTS and NCTD**. I found no BART vehicle feed there, consistent with BART not publishing one. [V, reference CSV] — [feed reference table](https://github.com/cal-itp/watch-the-tides/tree/main/sample/reference/tides_gtfs_datasets_latest)
- **us-rail-performance-archiver** (MIT): polls about 23 US rail agencies including WMATA, BART, MTS, SFMTA, VTA, Caltrain and SMART, and computes headway, dwell and on-time tables in Parquet. NCTD is disabled. Public access to its data is not stated. [V] — [repo](https://github.com/ankoure/us-rail-performance-archiver)
- WMATA: search found collectors but no official public archive. [S] — [wmata-dashboard](https://github.com/wlovotti/wmata-dashboard)
- TIDES is an active open specification for this data (Apache-2.0). [V] — [TIDES](https://github.com/TIDES-transit/TIDES)

**Why it matters for model inputs**
- Schedule-based measures overestimated job access "on average by five to 15 percent or more" (Wessel & Farber 2019), as quoted in [Realizable accessibility](https://pmc.ncbi.nlm.nih.gov/articles/PMC9122481/) [V]. That paper also finds realizable access consistently below both scheduled and retrospective measures (Columbus bus). Counter-example: in Brazil the median gap was only about 1.5%, with the timetable slightly *under*. [S] — [Braga et al. 2023](https://www.ipea.gov.br/acessooportunidades/files/2023_Braga_public_transport_travel_time_inaccuracy_variability_accessibility.pdf). None isolates rail.

### Inferences
- **WMATA compliance.** Live trains are optional, so one could argue users are not "required" to get a key, but the app does ask for and store visitors' keys (in their own browser). That is close enough to §5–6 that it should be changed or cleared with WMATA. This is my reading, not legal advice. Options: (a) the owner's key in a worker that returns only app-shaped train positions (line, position, time) to the app's own pages; §8(a) allows sharing with the application's users, but ask WMATA whether this counts as an "API"; (b) simulated trains only. I did not review MTS's terms; check them too.
- **Pattern for #11:** worker endpoint per region → edge cache 20–60 s → small JSON with CORS limited to the app's origin. One upstream call per interval regardless of visitors. On 511's default 60/hour, one `RG` call a minute covers all four Bay operators, vs the app's present 250-second interval across four feeds. Filter `RG` on the server; CPU may exceed 10 ms for a large protobuf (untested).
- GitHub Actions cron is too coarse for live trains but fine for a daily "service yesterday" file.
- **Measured-service pipeline (feature 6):** pick 20–30 ordinary weekdays → match pings to stops with the existing `track.ts` logic ported to Python → per line and period: observed headway mean and CV, run-time median and P90, share of trips run. Replace `wait = headway/2` by expected wait `(H/2)(1+CV²)` (standard random-arrival result) and refit the run-time model on observed data. California first. For WMATA and BART start collecting now under one's own key: a 30–60 s poll is enough, and history cannot be bought back later. BART must be inferred from trip updates or countdowns.
- WMATA §9's deletion duty and §8's sharing limits mean raw Metrorail archives should stay private; aggregate statistics are likely safer to publish, but confirm.

### Gaps
- TIDES start date, per-agency completeness and whether rail vehicles are fully covered in each feed were not checked (needs a billing account). Keyed feeds' content was not tested. MTS and Swiftly terms unread.

## 7. Reproducibility, shareable formats and accessibility standards

### Takeaway
The repository is already strong on provenance and generated numbers. Missing pieces are a DOI-versioned data release, a one-page model card per region, a published scenario schema with import, and a non-drag, non-map way to sketch.

### Cited Findings
- **FAIR4RS Principles v1.0** (2022) adapt FAIR to research software. [S] — [Zenodo 6623556](https://zenodo.org/records/6623556)
- **Precedent in transport:** MATSim open scenarios are archived on Zenodo with a DOI per version, e.g. [Dresden v1.1, June 2026](https://zenodo.org/records/20592956). A Berlin release note says changing upstream dependencies forced a new tag for reruns. [S] — [Berlin 5.6.1](https://zenodo.org/records/15126422)
- **Model cards** come from machine learning (Mitchell et al. 2019); reviews report patchy completion, especially of limitations and evaluation. [S] — [MetaGAI related work](https://arxiv.org/pdf/2604.23539). I found no transport-model equivalent in one search.
- **GMNS** (General Modeling Network Specification): README describes v0.97 for static models, recommends GTFS for transit and links to it through `gtfs_stop_id`; has conversion and validation tools. [V] — [GMNS](https://github.com/zephyr-data-specs/GMNS). It has no transit-scenario format in what I read.
- **TIDES** is built on Frictionless data packages (`datapackage.json`). [V] — [watch-the-tides](https://github.com/cal-itp/watch-the-tides/)
- **WCAG 2.2 SC 2.5.7 Dragging Movements (AA):** the W3C example is a map with up/down/left/right buttons, and "achieving keyboard equivalence for a dragging operation does not automatically meet this success criterion". [V] — [W3C Understanding 2.5.7](https://www.w3.org/WAI/WCAG22/Understanding/dragging-movements.html)
- **SC 2.5.8 Target Size (AA, 24 px):** dense map pins can fall under the Essential exception, but W3C strongly encourages equivalent functionality by other means. [V] — [W3C Understanding 2.5.8](https://www.w3.org/WAI/WCAG22/Understanding/target-size-minimum.html)

### Inferences
- **Likely 2.5.7 gap:** the map has zoom buttons and keyboard panning, but the code I read adds only MapLibre's NavigationControl, with no pan buttons. [R] Panning by drag has no single-pointer alternative except indirect ones. Add four pan buttons or "tap to center".
- **Sketch is map-click only** [R]: `Sketch.add` takes a station id from the map. Add a station combobox, a list of stops with move/remove buttons, and spoken summaries. The Trip tab already has the station-list pattern. This also helps mouse users on dense downtowns.
- **Scenario format:** keep the existing network JSON as native. Publish a JSON Schema with `schema_version`, `region`, `data_version`, `base`, `lines[]` (stations, headway by period, mode, existing/removed) and `author_note`. Offer GTFS export (frequency-based) for use in Conveyal, r5py, OTP and Remix-type tools, and document losses. Use GMNS only for the candidate graph if at all; low demand.
- **Share link:** station indices + headways as base64url in the hash. 2–4 lines of 20 stations at 2 bytes each is under about 250 characters. It must carry `data_version`, and the page should warn when results were computed on another version. Privacy-friendly: nothing is stored on a server.
- **Data release:** attach processed tables and web bundles to a GitHub release, mirror to Zenodo for a DOI, and show the version and commit in the app footer and in every export.
- **Model card per region** (one page, generated): intended use, not-for use, data vintage, what was fitted, held-out checks with numbers, known biases (e.g. San Ysidro, federal worksites, no non-commute trips), subgroup errors, version, contact. Most fields already exist in `validation.json` and `meta.json`, so S effort.
- **Benchmarks:** UTRP results exist. Publish the evaluation kernel's test vectors (network in, trips out) so others can check ports; the browser kernel needs them anyway.

### Gaps
- No accessibility audit was run (no screen reader or contrast testing). FAIR4RS detail was not opened.

## 8. Validation features: backcasts and forecast registries

### Takeaway
History says forecasts of this kind miss widely and mostly high, so the app should show its record on real openings and an outside-view range. A small public registry of predictions, frozen before openings, would be rare and cheap.

### Cited Findings
- **164 US transit projects:** observed ridership averaged 24.6% below forecast. Accuracy has improved over time but uncertainty remains large. Mode, area and ramp-up help explain misses. The share below forecast is about 70% in the abstract but almost 80% in another excerpt: unresolved. [S] — [Hoque, Zhang, Schmitt & Erhardt 2024, TR-A 186](https://www.sciencedirect.com/science/article/abs/pii/S0965856424001903), [dissertation](https://uknowledge.uky.edu/ce_etds/118)
- **FTA 2020 study of 29 projects opened 2007–2015:** 48% landed within ±20% on ridership, while 86% were within ±10% on capital cost. [S] — [Railway Age on GAO](https://www.railwayage.com/regulatory/pandemic-complicates-transit-project-ridership-predictions-gao/), [FTA report page](https://www.transit.dot.gov/grant-programs/capital-investments/predicted-versus-actual-impacts-capital-investment-grants)
- **GAO 2023:** two of eight projects had finished Before and After studies, both blaming optimistic assumptions for a miss of around 30%. [S] — [GAO-23-105479](https://www.gao.gov/assets/gao-23-105479.pdf). GAO's 2025 report adds only TEXRail and SunRail Phase 2 South. [S] — [GAO-25-107672](https://files.gao.gov/reports/GAO-25-107672/index.html)
- **Registry precedent:** NCHRP 934 produced a forecast archive design; `forecastcards` is a data specification for travel forecasts (last push 2026-06), with a companion data repo. [V repos exist; contents not read] — [forecastcards](https://github.com/uky-transport-data-science/forecastcards), [forecastcarddata](https://github.com/uky-transport-data-science/forecastcarddata), [NCHRP 934](https://onlinepubs.trb.org/onlinepubs/nchrp/nchrp_rpt_934.pdf). Evidence base is roads: 1,291 projects. [S] — [PMC7908952](https://pmc.ncbi.nlm.nih.gov/articles/PMC7908952)
- Quantile regression on past errors gives empirical forecast ranges (shown for road traffic). [S] — [Hoque et al. 2021](https://scholars.uky.edu/en/publications/estimating-the-uncertainty-of-traffic-forecasts-from-their-histor/)

### Inferences
- **Backcast page design.** For each opened project: the network as it was before opening, the model's predicted station entries and system gain with ranges, observed counts 1–3 years after, and a naive benchmark (e.g. average entries of similar stations). Show misses first. Candidates in the regions: Silver Line phases 1 and 2 (DC), Milpitas/Berryessa and the Central Subway (Bay), the Mid-Coast Trolley extension (San Diego). These are my suggestions from general knowledge; check data for pre- and post-opening counts.
- Separate two tests: *conditional* backcast (actual jobs and homes, actual service; tests the choice model) and *true* backcast (only data available before; tests forecasting). COVID-era openings need care: the scale factor is tied to current system ridership.
- **Forecast registry.** A versioned `forecasts/` folder with one JSON per committed project not yet open (e.g. the Purple Line), frozen with commit hash and date, and a page that fills in actuals later. Reuse forecastcards field names where they fit. Effort S; its value accumulates with time.
- **Outside view on every plan.** Beside the model range, show "If this plan misses the way past US projects did": multiply by the reference-class distribution. Only the mean (−24.6%) is available from the sources I read; obtain percentiles from the paper or its data before building this. Caution: the class describes sponsors' forecasts, which carry selection and optimism effects that an independent model may not share, so present it as context, not a correction.

### Gaps
- Percentiles of the transit forecast error distribution were not accessible (publisher pages returned 403).
- STOPS validation figures were not read.
