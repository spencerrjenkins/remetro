# v1 Citation Audit

**Scope.** Every reference in v1: the 51 entries in `report/sample-base.bib` (excluding `@String` macros), the `README.md` "References" list (21 items), and citations in code docstrings (`core/aco.py`, `core/cost.py`, `core/ridership.py`, `core/gnn_scoring.py`, `core/lodes.py`, `core/row_snap.py`). README items that duplicate a bib entry are folded into that row. That leaves **54 distinct references**.

**Method (2026-12-10).**
- Each DOI was resolved with `https://api.crossref.org/works/<DOI>`.
- Each title was searched with `https://api.crossref.org/works?query.bibliographic=…&rows=3`.
- arXiv IDs were resolved with the arXiv API, and Zenodo/DRUM DOIs with DataCite.
- Each URL was fetched with `curl` (HTTP status) and opened where content mattered.
- For disputed numbers, the primary PDF was opened. Flyvbjerg et al. 2002 (arXiv:1303.6604), Flyvbjerg et al. 2008 (arXiv:1303.6569), Flyvbjerg 2007 (arXiv:1303.7402) and LODES Format Version 8.5 were all read directly.

**How each reference was used** was checked against `report/sample-manuscript.tex`: which `\cite` keys appear, on which lines, and for which claim.

**Status legend**
- **VERIFIED**: the reference exists, the metadata is correct, and its use is defensible. Minor caveats are noted.
- **METADATA ERROR**: the work exists, but the authors, title, venue, year, DOI or URL are wrong. The table gives the correct record.
- **MISUSED**: the work exists, but it does not support the claim it is cited for.
- **NOT FOUND**: no work matching the citation could be found, and the DOI resolves to an unrelated paper.
- **NON-SCHOLARLY**: Wikipedia, an advocacy page, a generic portal, or a commercial dataset.

## Summary counts

| Status | Count |
|---|---|
| VERIFIED | 27 |
| METADATA ERROR | 9 |
| MISUSED | 9 |
| NOT FOUND | 3 |
| NON-SCHOLARLY | 6 |
| **Total** | **54** |

Some rows carry two problems. For example, `zhao2022ridership` is both a METADATA ERROR and MISUSED. Each row is counted once, under the more severe status.

### Most consequential findings

1. **Three bib entries are fabricated or chimeric (NOT FOUND).** These are `bib:libera1986btrees`, `bib:dib2017ga` (plus a third title variant in the README) and `bib:camporeale2017equity`. In each case the DOI resolves to an unrelated paper: an IEEE "Authors' reply", an allergy-epidemiology paper, and a railway stop-skipping paper.
2. **`zhao2022ridership` has the wrong authors and the wrong DOI.** The DOI points to a Tehran-subway COVID study. The real paper (Yousefzadeh Barri et al.) is not a gravity-model study, so it cannot inform gravity calibration.
3. **The cost model's provenance is wrong in three places.**
   - (a) `core/cost.py` gives Flyvbjerg 2003 the DOI of Camporeale et al. 2016.
   - (b) "Halcrow Fox (2000) … Transportation Research Record, arXiv:1303.6569" is actually Flyvbjerg, Bruzelius & van Wee (2008, EJTIR). That paper only reports Halcrow Fox secondarily.
   - (c) "44.7% across 258 projects" conflates two figures. 44.7% is the mean over **58 rail** projects in Flyvbjerg, Holm & Buhl **2002** (JAPA, Table 1). The 258-project mean is 27.6%.
4. **The ACO module's main transit reference is a bee-colony paper.** Nikolić & Teodorović 2013 is Bee Colony Optimization, not ACO.
5. **The LODES reference is the wrong version, and the pipeline only reads OD "main" files.** The citation names v7.5 but points to the v7.3 PDF, while the pipeline uses LODES8. By the LODES 8.5 definition, "main" files contain only jobs where home and work are in the same state. For a DC-anchored region, that drops most DC-bound commuters, who live in MD or VA and appear only in `dc_od_aux_*` files.

## Audit table

### A. Bibliography entries (`report/sample-base.bib`)

| # | Key | As cited (v1) | Status | Evidence / correction | Recommendation |
|---|---|---|---|---|---|
| 1 | `lit:prod` | Litman, *Evaluating Public Transit Benefits and Costs*, VTPI, 2015, vtpi.org/tranben.pdf | VERIFIED | The URL returns HTTP 200. It is a grey-literature guidebook that VTPI revises continuously, so the year is the version accessed. Not cited in the manuscript. | Drop, or cite with an access date if benefit categories are needed. |
| 2 | `lit:equity` | Garrett & Taylor, "Reconsidering Social Equity in Public Transit", *Berkeley Planning J.* 13:6–27, 1999 | MISUSED (partial) | Crossref confirms it: DOI 10.5070/BP313113028, vol. 13, no. 1. The paper argues that U.S. transit subsidies favor suburban rail riders over inner-city bus riders. It does not discuss DC neighborhoods. The manuscript cites it for "Georgetown … and Anacostia have been historically underserved" and for "lack of direct connections … limits economic opportunity" (lines 43, 45). | Keep for the general bus-vs-rail equity argument and add the DOI. Support the DC-specific claims with Schrag (2006) or primary WMATA planning documents. |
| 3 | `lit:env` | Chester & Horvath, *Environ. Res. Lett.* 4(2):024008, 2009 | MISUSED | Crossref confirms the metadata. The paper is a life-cycle energy and emissions inventory of passenger modes. It does not evaluate whether WMATA reduced regional VMT or car dependency, which is the claim at line 43. | Remove that claim or support it with a VMT or mode-share time-series analysis. Keep the paper only for life-cycle emissions statements. |
| 4 | `lit:wmata_stats` | WMATA, *Facts and Figures*, 2023, wmata.com/about/facts/ | NON-SCHOLARLY | The URL returns **HTTP 404** as of 2026-12-10. Not cited in the manuscript; it is README #3. | Replace with the WMATA ridership data portal or the NTD agency profile, with an access date. |
| 5 | `lit:wmata_wikipedia` | Wikipedia, "Washington Metro", accessed 2026-05-13 | NON-SCHOLARLY | Cited four times (lines 29, 588, 648) for system length (208 km), lines and stations. | Replace with WMATA or NTD official figures. Do not cite Wikipedia. |
| 6 | `lit:us_transit_policy` | APTA, *Public Transportation Facts*, 2022 | NON-SCHOLARLY | This is an industry advocacy page (the fetch returned HTTP 403 to automated clients). It is cited for economic productivity, environmental sustainability, and "a primary goal … in the U.S. is to reduce car dependency" (lines 29, 39). An advocacy fact sheet cannot establish a policy goal. | Replace with peer-reviewed sources or remove the claims. |
| 7 | `lit:commute_stats` | Census, ACS 1-yr S0801, 2022, data.census.gov | VERIFIED (data) | The URL returns 200. Caveats: the geography in the URL is a free-text query, so the "14% of commuters" figure (line 39) does not identify which geography (DC city, or MSA 47900) it describes. No margin of error is given. | Cite the table ID, the geography code, the vintage and the MOE. |
| 8 | `lit:toronto` | Statistics Canada, *Journey to Work: Key Results from the 2016 Census*, 2017 | MISUSED (partial) | The URL resolves to *The Daily*, 2017-11-29. It supports Toronto figures only. Line 39 also cites it for "many European and Latin American cities", which it does not cover. It also compares a Canadian CMA definition with a U.S. MSA without comment. | Keep for Toronto only. Add proper sources or drop the European and Latin American claim. |
| 9 | `lit:barcelona` | Ajuntament de Barcelona, *Mobility and Transport in Barcelona*, 2020 | NON-SCHOLARLY | The URL resolves, but to a "zero-emission city" page, not mode-share data. Not cited. | Drop. |
| 10 | `lit:guadalajara` | INEGI, *Encuesta Origen-Destino … Guadalajara 2018*, 2020 | NON-SCHOLARLY | The URL is INEGI's `/programas/eod/2017/` page (HTTP 200). The title (2018) and year (2020) do not match the URL path. Not cited. | Drop, or fix the survey year against the INEGI page. |
| 11 | `lit:wmata_history` | Schrag, *The Great Society Subway*, JHU Press, 2006, ISBN 9780801882463 | VERIFIED | The ISBN and imprint were confirmed in library and publisher records. The book is an appropriate source for the history of Metro planning (lines 41). | Keep (`schrag2006`). Add page cites for the specific historical claims. |
| 12 | `lit:us_highways` | Mohl, *The Interstates and the Cities*, PRRAC, 2002 | VERIFIED | The URL returns 200 (PRRAC PDF). Not cited. | Optional background only. Dropped from v2. |
| 13 | `bib:bast2016route` | Bast et al., "Route Planning in Transportation Networks", LNCS 9220:19–80, 2016 | MISUSED | Crossref confirms DOI 10.1007/978-3-319-49487-6_2. This entry duplicates #24. The survey covers **journey-planning (shortest-path query) algorithms**. It does not cover network *design*, greedy design heuristics or metaheuristics, which is what line 109 claims. | Remove from the design-methods paragraph. It could be cited only if v2 implements its own journey planner. |
| 14 | `bib:overview-field` | Grengs, "Nonwork Accessibility as a Social Equity Indicator", *IJST* 9(1):1–14, 2015 | VERIFIED | Crossref confirms it (online 2014, vol. 9 is 2015). Not cited. The key name is misleading. | Optional. Dropped from v2 for length. |
| 15 | `bib:wmata-vmt` | WMATA, *FY2023 Environmental Sustainability Annual Report* | VERIFIED | The PDF resolves (4 MB) and its embedded file name matches the title. Not cited. | Optional grey source. |
| 16 | `bib:camporeale2017equity` | "Camporeale, Caggiani, Ottomanelli & Szeto, Equitable Transit Network Design Under Uncertainty, *TR-C* 78:484–496, 2017", DOI 10.1016/j.trc.2017.03.012 | **NOT FOUND** | The DOI resolves to **Altazin et al., "Rescheduling through stop-skipping in dense railway systems", TR-C 79:73–84**. A paper with this title exists, but it is by **Yu Jiang** (CASPT 2018; arXiv:2005.02174), not Camporeale et al., and it is not in TR-C. The v1 entry is a chimera. | Delete. For equity-aware design, use `camporeale2017` (TPT, verified) and the equity literature in the v2 review. |
| 17 | `lit:opendata` | DC Government, Open Data DC, 2024 | VERIFIED | The portal returns 200. Line 132 also refers to the MD and VA portals, which this entry does not cover. | Cite each portal and each dataset used, with access dates. |
| 18 | `lit:census` | Census Bureau, 2020 Census Data, data.census.gov | VERIFIED | The portal resolves. It is generic. | Cite the specific product (P.L. 94-171 Redistricting Data) and the table IDs. |
| 19 | `bib:silverman1986density` | Silverman, *Density Estimation…*, Chapman & Hall, 1986 | VERIFIED | The book is confirmed (Routledge reissue 2018, DOI 10.1201/9781315140919). The citation is appropriate for KDE. Note that v1 uses a fixed 1,000 m bandwidth with no selection procedure. | Keep (`silverman1986`). See the review (§8) for what the KDE actually measures. |
| 20 | `bib:samet1984quadtrees` | Samet, "The Quadtree and Related Hierarchical Data Structures", *ACM Comput. Surv.* 16(2):187–260, 1984 | VERIFIED | Crossref confirms it. Minor problem at line 107: it says "Samet *et al.* … introducing quadtree structures". The paper is a single-author **survey**; quadtrees predate it. | Fix the attribution if kept. Dropped from v2 because quadtrees are not used in the v2 design. |
| 21 | `bib:libera1986btrees` | "G. Di Libera & H. Samet, B-trees, k-d Trees, and Quadtrees: A Comparison Using Two-Dimensional Keys, *IEEE TPAMI* 8(5):586–593, 1986", DOI 10.1109/TPAMI.1986.4767842 | **NOT FOUND** | The DOI resolves to **Mokhtarian & Mackworth, "Authors' reply", TPAMI PAMI-8(5):675**. No paper with this author and title was found in Crossref or by web search. The claim at line 107 that "Libera introduced B-tree structures for GIS" is also historically wrong. | Delete. |
| 22 | `chien2001genetic` | "Chien & Schonfeld, Optimization of Grid Transit System in Heterogeneous Urban Environment, *J. Transp. Eng.* 127(4):281–290, 2001", DOI 10.1061/(ASCE)0733-947X(2001)127:4(281) | METADATA ERROR | The DOI returns **404**. The title and authors belong to **Chien & Schonfeld (1997), JTE 123(1):28–35**, DOI 10.1061/(ASCE)0733-947X(1997)123:1(28), which is an analytical grid model, not a GA. The key name and the claim (GA for transit route planning, line 109) match **Chien, Yang & Hou (2001), "Genetic algorithm approach for transit route planning and design", JTE 127(3):200–207, DOI 10.1061/(ASCE)0733-947X(2001)127:3(200)**. | Replace with the Chien, Yang & Hou record (`chien2001`). |
| 23 | `bib:dib2017ga` | "Dib & Adeli, Optimization of Transit Network Design Using Genetic Algorithms, *J. Adv. Transp.* 2017:1–12", DOI 10.1155/2017/8969352. The README gives a different title: "Genetic algorithm for the design of urban transit networks". | **NOT FOUND** | The DOI resolves to **Oh et al., "Risk Factors of Allergic Disease…", BioMed Research International 2017**. Crossref and web searches found no Dib–Adeli transit-GA paper under either title. (Omar Dib et al. 2017 published GA–VNS *route planning* papers, e.g. ESWA 72:67–82, but that is passenger itinerary planning, not network design.) | Delete. For GA-based TNDP, cite `chakroborty2003`, `mumford2013` or `john2014`. |
| 24 | `bast2016route` | Duplicate of #13 | MISUSED | Same problem as #13. The entry also has the editor and series fields. | Merge with #13 and apply the same recommendation. |
| 25 | `davis2007greedy` | Davis & Impagliazzo, "Models of greedy algorithms for graph problems", *Algorithmica* 54(3):269–317, 2007 | MISUSED | Crossref confirms it (online 2007; vol. 54 is 2009). It is a theory paper that formalizes "priority algorithm" models and proves lower bounds. It is not a survey showing that greedy methods "offer computational efficiency" for network design (line 109). | Remove. |
| 26 | `camporeale2016equity` | Camporeale, Caggiani, Fonzone & Ottomanelli, "Quantifying the impacts of horizontal and vertical equity in transit route planning", *TPT* 40(1):28–44, 2016, DOI 10.1080/03081060.2016.1238569 | VERIFIED | Crossref confirms it (online 2016, issue 2017). It appropriately supports the horizontal/vertical equity framing (line 115). Note that `core/cost.py` mistakenly reuses this DOI for Flyvbjerg 2003 (see C4). | Keep (`camporeale2017`). |
| 27 | `fan2004optimal` | W. Fan, PhD thesis, **North Carolina State University**, 2004, ProQuest 3143741 | METADATA ERROR | The ProQuest record and catalogue entries show the thesis is from the **University of Texas at Austin** (2004, advisor Machemehl). The ProQuest URL resolves. Not cited. | Fix the school, or cite the peer-reviewed Fan & Machemehl (2006) JTE 132(1):40–51 instead. |
| 28 | `mahmoudi2024optimal` | R. Mahmoudi, PhD thesis, U. Calgary, 2024, prism.ucalgary.ca | VERIFIED | The thesis exists (PRISM/Scholaris PDF resolves). The URL in the entry is the repository root, not the item. Not cited. | Optional. Use the item URL if kept. |
| 29 | `nayan2016bus` | A. Nayan, `@article`, journal = "Nanyang Technological University", DOI 10.32657/10356/69546 | METADATA ERROR | The DOI is valid, but Crossref types it as a **dissertation** (NTU). It is not a journal article. Not cited. | Change to `@phdthesis` or drop. |
| 30 | `owais2022frequency` | Owais & Ahmed, *IEEE Access* 10:62991–63003, 2022 | VERIFIED | Crossref confirms it. Not cited. | Optional. |
| 31 | `perivier2021realtime` | Périvier et al., "Real-time approximate routing for smart transit systems", 2021, pp. 73–74 | VERIFIED (minor) | Crossref lists it as a journal article in *ACM SIGMETRICS Performance Evaluation Review* 49(1):73–74, a 2-page extended abstract, not `@inproceedings`. Its topic is on-demand routing, not station location (line 115). The connection is tangential. | Optional. Fix the entry type. |
| 32 | `roy2023hsr` | Roy & Maji, *IEEE ITS Magazine* 15(3):26–35, 2023 | VERIFIED | Crossref confirms it. The connection is tangential (HSR station location). | Optional. |
| 33 | `toman2014algorithm` | "Toman & Olszewska, Algorithm for Building Graphs from Maps for Route Planning, ITSC 2014, pp. 3022–3027", DOI 10.1109/ITSC.2014.6958142 | METADATA ERROR | The DOI resolves to **Dai et al., "Urban traffic flow prediction: a MapReduce…", ITSC 2014**. The real paper is **Toman & Olszewska, "Algorithm for graph building based on Google Maps and Google Earth", IEEE CINTI 2014, pp. 55–60, DOI 10.1109/CINTI.2014.7028728**. | Fix if kept. Low relevance; dropped from v2. |
| 34 | `nikolic2013aco` | Nikolić & Teodorović, "Transit network design by bee colony optimization", *ESWA* 40(15):5945–5955, 2013 | MISUSED | Crossref confirms the metadata. The paper is **Bee Colony Optimization (BCO)**, not ant colony optimization. v1 cites it as the source of "a MAX-MIN Ant System formulation for the TNDP" (lines 20, 109, 335) and as a "key reference" in `core/aco.py`, and names the key `…aco`. | Keep as a BCO benchmark for the TNDP (`nikolic2013`). Do not cite it as the basis for ACO. For ACO, cite `stutzle2000` and `dorigo2004`. |
| 35 | `stutzle2000mmas` | Stützle & Hoos, "MAX-MIN Ant System", *FGCS* 16(**9**):889–914, 2000 | METADATA ERROR (minor) | Crossref gives the issue as **16(8)**. The citation itself is appropriate. However, v1 runs MMAS for a **single generation** (line 353). With one iteration the pheromone trails never feed back into construction, so the bounds "that prevent premature convergence" are never exercised. | Fix the issue number (`stutzle2000`). In v2, run several iterations with an equal evaluation budget. |
| 36 | `hamilton2017graphsage` | Hamilton, Ying & Leskovec, NeurIPS 30, 2017, arXiv:1706.02216 | VERIFIED (claim overreach) | The arXiv record and the NeurIPS page are confirmed. The citation is correct for the mean-aggregator formula. However, line 111 claims GNNs "have recently been applied to transportation demand modeling" and cites only generic GNN papers. v1's untrained mean pooling is not GraphSAGE, which learns its weight matrices. | Keep only if a trained model is used (`hamilton2017`). Otherwise describe the step as fixed neighborhood smoothing. |
| 37 | `velickovic2018gat` | Veličković et al., "Graph Attention Networks", ICLR 2018, arXiv:1710.10903 | VERIFIED (claim overreach) | The arXiv record is confirmed. The same problem as #36 applies. GAT is also not an "extension" of GraphSAGE. | Same as #36 (`velickovic2018`). |
| 38 | `li2018dcrnn` | Li et al., DCRNN, `@article` journal = ICLR, 2018 | VERIFIED (minor) | The arXiv record (1707.01926) is confirmed. The entry type is wrong (conference, not journal). Not cited. | Drop. |
| 39 | `grover2016node2vec` | Grover & Leskovec, node2vec, KDD 2016, pp. 855–864 | VERIFIED | Crossref confirms it. It is cited only in a `gnn_scoring.py` docstring, and node2vec is not used anywhere. | Drop. |
| 40 | `flyvbjerg2003overruns` | Flyvbjerg, Holm & Buhl, *Transport Reviews* 23(1):71–88, 2003, DOI 10.1080/01441640309904 | MISUSED (figure misattributed) | The bib metadata is correct according to Crossref. However, lines 113 and 476 state "a systematic 44.7% average rail overrun … across 258 projects". The primary source of 44.7% is **Flyvbjerg, Holm & Buhl (2002), JAPA 68(3):279–295, DOI 10.1080/01944360208976273, Table 1: rail N = 58, mean 44.7%, SD 38.4; all 258 projects mean 27.6%** (verified in arXiv:1303.6604). Using the *mean* as a 40% contingency also ignores the SD of 38.4 points. A mean-based markup is roughly a P50 uplift, not a risk-adequate contingency. `core/cost.py` cites this paper with the wrong DOI (see C4). | Cite `flyvbjerg2002` for the 44.7% figure and `flyvbjerg2003` and `flyvbjerg2007` for the general pattern. Replace the fixed 1.4 multiplier with reference-class percentiles (`flyvbjerg2008rcf`). |
| 41 | `halcrow2000cost` | "Halcrow Fox and Associates, Comparison of Capital Costs per Route-Kilometre in Urban Rail Transit, DFID, 2000", url = arxiv.org/pdf/1303.6569. The cost.py docstring says "Transportation Research Record". | METADATA ERROR | arXiv:1303.6569 is **Flyvbjerg, Bruzelius & van Wee (2008), "Comparison of Capital Costs per Route-Kilometre in Urban Rail", EJTIR 8(1):17–30, DOI 10.18757/ejtir.2008.8.1.3327**. That paper cites Halcrow Fox (2000) secondarily: underground construction costs 4–6× and elevated 2–2.5× at-grade. It is not a TRR paper. Its headline range is about US$50–150M per route-km (2002 prices, all-in). That cannot be the source of v1's US$750M/km tunnel rate. | Cite `flyvbjerg2008cost`. Document each unit rate's real source, base year and escalation index. |
| 42 | `fta2023ntd` | FTA, "National Transit Database: Capital Cost Database", 2023, url = transit.dot.gov/ntd | METADATA ERROR | The **Capital Cost Database** is a separate product of FTA's Capital Investment Grants program (transit.dot.gov/capital-cost-database, "2024 Sept Update"). It holds as-built costs for 65 federally funded projects and is intended for order-of-magnitude conceptual estimates. It is not part of the NTD. The URL points to the NTD home page. | Cite `fta_ccd` with the version, and state which projects and cost categories calibrate each rate. |
| 43 | `boeing2017osmnx` | Boeing, *CEUS* 65:126–139, 2017 | VERIFIED | Crossref confirms it. Appropriate. | Keep (`boeing2017`) and add `boeing2025`. |
| 44 | `newson2009mapmatching` | Newson & Krumm, SIGSPATIAL 2009, pp. 336–343 | MISUSED (mild) | Crossref confirms it. v1 classifies right-of-way by nearest OSM-edge midpoint in a KD-tree (line 472, `core/row_snap.py`). That is not hidden-Markov map matching, so "in the spirit of" overstates the connection. | Remove the citation, or implement HMM matching if it is actually needed. |
| 45 | `wilson1971gravity` | Wilson, *Environment & Planning A* 3(1):1–32, 1971 | VERIFIED (usage caveat) | Crossref confirms it. Appropriate for the doubly-constrained gravity model. However, β = 0.0008 is uncalibrated, and the model is rescaled to a 350,000-boardings "project baseline" (line 509). It is used without calibration (cf. Hyman 1969). | Keep (`wilson1971`). Calibrate β to LODES trip-length distributions (`hyman1969`). |
| 46 | `zhao2022ridership` | "Zhao, Li, Deng, Zhao & Luo, Understanding transit ridership in an equity context through a comparison of statistical and machine learning algorithms, *JTG* 105:103461, 2022" | METADATA ERROR + MISUSED | DOI 10.1016/j.jtrangeo.2022.103461 resolves to **Maljaee & Khadem Sameni, "Investigating factors affecting university students' use of subway before and after COVID-19 outbreak: Tehran"**. The real paper with this title is **Yousefzadeh Barri, Farber, Jahanshahi & Beyazit (2022), JTG 105:103482, DOI 10.1016/j.jtrangeo.2022.103482**. It compares statistical and machine-learning ridership models. It is **not a gravity-model study**, so it cannot inform gravity calibration as line 113 claims. | Remove from the ridership-calibration argument. Use direct-demand and gravity calibration sources (`kuby2004`, `hyman1969`, `ortuzar2011`). |
| 47 | `lodes2023` | Census LEHD, "LODES Technical Documentation **v7.5**", 2023, url = LODES7/LODESTechDoc**7.3**.pdf | METADATA ERROR | The version in the title and the version in the URL disagree, and the pipeline downloads **LODES8**. The current documentation is **LODES Dataset Structure, Format Version 8.5 (Rev. 20261019)**, which uses 2020 census blocks. Substantive issue: v1 used "2021 OD main files" (line 235). By the 8.5 definition, *main* covers only jobs with home and work in the same state, while *aux* covers out-of-state residents. Cross-state commuting into DC is therefore excluded. | Cite `lodes85` and `onthemap_v8`. Use main + aux files and de-duplicate. |
| 48 | `lit:acs2022` | Census, "ACS 5-Year Data (2018–2022)" portal | VERIFIED | The portal resolves. It does not name the tables used. | Cite table IDs and the vintage, propagate MOEs (`spielman2014`). |
| 49 | `lit:tiger2023` | Census, TIGER/Line 2023 tabblock20 | VERIFIED | The portal resolves. | Keep (`tiger2023`). |
| 50 | `blondel2008louvain` | Blondel et al., *J. Stat. Mech.* P10008, 2008 | VERIFIED | Crossref confirms it. Appropriate for Louvain. | Keep (`blondel2008`). Note the connectivity defect identified by Traag et al. (2019). |
| 51 | `gabriel1969` | Gabriel & Sokal, *Systematic Zoology* 18(3):259–278, 1969 | VERIFIED | Crossref confirms it. Appropriate for the Gabriel graph. | Keep. |

### B. README-only references (`README.md` § References)

The README items not listed here duplicate bib entries and are covered above. Item 10 (Dib et al.) gives a different title from the bib entry; both are NOT FOUND (#23).

| # | Item | As cited | Status | Evidence | Recommendation |
|---|---|---|---|---|---|
| R21 | "Subway data. *Simple Maps*." simplemaps.com/data/business/subway | Commercial dataset | NON-SCHOLARLY | The page refused automated access (HTTP 403). `pipeline.py:stage_subway_graph_points` documents it as **"Subway restaurant locations"** used as graph seed points (`data/subway.csv`). The name invites readers to confuse it with subway (metro) data. Sandwich-shop locations are not a defensible proxy for transit demand. | Remove from the v2 pipeline and references. If a POI proxy is wanted, use a documented employment or activity source (LODES WAC). |

### C. Code-docstring references

| # | Location | As cited | Status | Evidence | Recommendation |
|---|---|---|---|---|---|
| C1 | `core/aco.py` | Nikolić & Teodorović 2013 (BCO) as an ACO key reference | MISUSED | See #34. | Cite as BCO only. |
| C2 | `core/aco.py` | Zhao, F. & Gan, A. (2003). *Optimization of Transit Network to Minimize Transfers*. FDOT Final Report BD015-02 | VERIFIED | The FDOT-hosted PDF returns HTTP 200 (fdot-bd015-02rpt.pdf). Authors Fang Zhao and Albert Gan, FIU, December 2003. It also appears in Kepaptsoglou & Karlaftis (2009). Kepaptsoglou & Karlaftis (2009) classify its method as heuristic/metaheuristic (simulated annealing, tabu search), **not ACO**. | Valid as a transfer-minimization reference. Do not list it as an ACO source. Not carried into v2. |
| C3 | `core/aco.py` | Stützle & Hoos 2000 | METADATA ERROR (minor) | Same as #35 (issue 8). | Fix. |
| C4 | `core/cost.py` | Flyvbjerg, Skamris Holm & Buhl (2003) … *Transport Reviews* 23(1), **doi 10.1080/03081060.2016.1238569** | METADATA ERROR | That DOI is **Camporeale et al. (2016), TPT 40(1)**. The correct DOI is **10.1080/01441640309904**. Same entry as #40, so it is not counted twice. | Fix the DOI. |
| C5 | `core/cost.py` | "Halcrow Fox (2000) … *Transportation Research Record*. arxiv.org/pdf/1303.6569" | METADATA ERROR | See #41. The document is Flyvbjerg, Bruzelius & van Wee (2008), EJTIR, not TRR. | Fix. |
| C6 | `core/ridership.py` | Cascetta (2009), *Transportation Systems Analysis*, 2nd ed., Springer, doi 10.1007/978-0-387-75857-2 | VERIFIED | Crossref confirms it (monograph, Springer). | Keep (`cascetta2009`). |
| C7 | `core/ridership.py` | Zhao et al. (2022) JTG 105:103461 | METADATA ERROR + MISUSED | See #46. | Fix or remove. |
| C8 | `core/gnn_scoring.py` | Hamilton 2017; Veličković 2018; Grover 2016 | VERIFIED | See #36, #37 and #39. | See those rows. |
| C9 | `core/row_snap.py` | Boeing 2017; Newson & Krumm 2009 | VERIFIED / MISUSED (mild) | See #43 and #44. | See those rows. |
| C10 | `core/lodes.py` | LODES Tech Doc "v7.5", URL to 7.3 PDF | METADATA ERROR | See #47. The module downloads from `LODES8`. | Cite `lodes85`. |

C3, C4, C5, C7, C8, C9 and C10 duplicate bib entries and are not counted separately. C2 (Zhao & Gan) and C6 (Cascetta) are counted, along with R21.

## Status by row (for the count)

- **VERIFIED (27):** `lit:prod`, `lit:commute_stats`, `lit:wmata_history`, `lit:us_highways`, `bib:overview-field`, `bib:wmata-vmt`, `lit:opendata`, `lit:census`, `bib:silverman1986density`, `bib:samet1984quadtrees`, `camporeale2016equity`, `mahmoudi2024optimal`, `owais2022frequency`, `perivier2021realtime`, `roy2023hsr`, `hamilton2017graphsage`, `velickovic2018gat`, `li2018dcrnn`, `grover2016node2vec`, `boeing2017osmnx`, `wilson1971gravity`, `lit:acs2022`, `lit:tiger2023`, `blondel2008louvain`, `gabriel1969`, Zhao & Gan 2003 (C2), Cascetta 2009 (C6).
- **METADATA ERROR (9):** `chien2001genetic`, `fan2004optimal`, `nayan2016bus`, `toman2014algorithm`, `stutzle2000mmas`, `halcrow2000cost`, `fta2023ntd`, `zhao2022ridership` (also MISUSED), `lodes2023`.
- **MISUSED (9):** `lit:equity`, `lit:env`, `lit:toronto`, `bib:bast2016route`, `bast2016route`, `davis2007greedy`, `nikolic2013aco`, `flyvbjerg2003overruns`, `newson2009mapmatching`.
- **NOT FOUND (3):** `bib:libera1986btrees`, `bib:dib2017ga` (and its README variant), `bib:camporeale2017equity`.
- **NON-SCHOLARLY (6):** `lit:wmata_stats`, `lit:wmata_wikipedia`, `lit:us_transit_policy`, `lit:barcelona`, `lit:guadalajara`, README #21 (SimpleMaps "Subway" restaurant locations).

## Carry-over into `2.0/paper/references.bib`

These v1 references survive, corrected where needed:
- `schrag2006`, `garrett1999`, `camporeale2017` (was `camporeale2016equity`)
- `chien2001` (corrected record), `nikolic2013` (as BCO), `stutzle2000` (issue fixed)
- `hamilton2017`, `velickovic2018`
- `flyvbjerg2003`, `flyvbjerg2002` (true source of 44.7%), `flyvbjerg2008cost` (was "Halcrow Fox")
- `fta_ccd` (was `fta2023ntd`)
- `boeing2017`, `wilson1971`, `cascetta2009`, `silverman1986`, `gabriel1969`, `blondel2008`
- `lodes85` (was `lodes2023`), `acs5yr`, `tiger2023`

Everything else is dropped, either as unreliable or as not relevant to v2.

## Verification log (abbreviated)

| Query / check | Result |
|---|---|
| `works/10.1016/j.trc.2017.03.012` | Altazin et al. 2017, stop-skipping (not Camporeale) |
| `works/10.1109/TPAMI.1986.4767842` | Mokhtarian & Mackworth, "Authors' reply" |
| `works/10.1155/2017/8969352` | Oh et al. 2017, allergic disease |
| `works/10.1016/j.jtrangeo.2022.103461` | Maljaee & Khadem Sameni 2022 (Tehran) |
| `query: "Understanding transit ridership in an equity context…"` | Yousefzadeh Barri et al. 2022, 10.1016/j.jtrangeo.2022.103482 |
| `works/10.1109/ITSC.2014.6958142` | Dai et al. 2014, traffic flow (not Toman) |
| `query: Toman Olszewska` | 10.1109/CINTI.2014.7028728 |
| `works/10.1061/(ASCE)0733-947X(2001)127:4(281)` | 404 |
| `query: Chien Yang Hou GA` | 10.1061/(ASCE)0733-947X(2001)127:3(200) |
| `works/10.1080/03081060.2016.1238569` | Camporeale et al. 2016 (TPT) |
| arXiv `1303.6569` | Flyvbjerg, Bruzelius, van Wee, EJTIR 8(1):17–30 (2008) |
| arXiv `1303.6604` (Flyvbjerg et al. 2002) Table 1 | Rail N = 58, 44.7%, SD 38.4; all N = 258, 27.6% |
| arXiv `1303.7402` (Flyvbjerg 2007) | Urban rail: mean cost escalation 45%, mean ridership 51% below forecast |
| LODESTechDoc8.5.pdf | main = home and work in state; aux = work in state, home out of state |
| OnTheMapDataOverview.pdf | "LODES Version 8 is a partially synthetic dataset" |
| `curl` wmata.com/about/facts/ | HTTP 404 |
| FDOT BD015-02 PDF | HTTP 200 |
