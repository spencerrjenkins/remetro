---
title: "ReMetro v2.0: Literature Review"
subtitle: "What a credible algorithmic redesign of the Washington, DC rapid transit network has to get right"
bibliography: ../paper/references.bib
link-citations: true
---

# Purpose and scope

v1 of this project generated alternative rapid-transit networks for the Washington region. It did so by sampling candidate points, building a Gabriel graph, contracting it with Louvain, and scoring nodes with a kernel density estimate (KDE) and an untrained "GNN-style" aggregation. Lines were grown with random walks, a genetic algorithm and a one-iteration ant-colony variant. The networks were then priced with fixed per-km unit rates and assigned ridership with an uncalibrated gravity model.

The v1 citation audit (`docs/v1_citation_audit.md`) found three fabricated references, several misattributed ones, and a cost-and-demand chain whose stated sources do not support it.

This review rebuilds the intellectual foundation. Each section is organized around a decision v2 must make. For each, it states (a) what the state of the art is and (b) what that implies for the v2 design. Every citation resolves to an entry in `paper/references.bib` that was verified against Crossref, DataCite, arXiv or the issuing agency.

# 1. The transit network design problem: what is being optimized

**State of the art.** Ceder and Wilson [@ceder1986] framed bus network planning as a hierarchy of decisions: network (route) design, frequency setting, timetabling, vehicle scheduling and crew scheduling. Their framing also distinguished passenger-oriented from operator-oriented objectives. Later work kept this decomposition. The "transit route network design problem" (TRNDP or TNDP), and its frequency-integrated variant (TNDFSP), take a street or candidate-link graph, a demand matrix and operating constraints. They return a set of routes, usually with frequencies, that trades off passenger cost (in-vehicle time, waiting, transfers, unsatisfied demand) against operator cost (fleet, route length).

Mandl's Swiss network [@mandl1980] is the small benchmark against which three decades of heuristics were tested. Baaj and Mahmassani's demand-driven route generation algorithm [@baaj1991] is the canonical "constructive heuristic" lineage: grow routes from high-demand skeletons, then evaluate them with a transit assignment.

Several surveys map the field:
- Guihaire and Hao [@guihaire2008] review design and scheduling jointly.
- Kepaptsoglou and Karlaftis [@kepaptsoglou2009] classify TRNDP studies by objective, decision variables, demand assumptions and solution method.
- Farahani et al. [@farahani2013] place transit design within the broader family of urban network design problems.
- Ibarra-Rojas et al. [@ibarrarojas2015] cover planning, operations and control of bus systems.
- Durán-Micco and Vansteenwegen [@duranmicco2022] give the current state of the TNDFSP. They show the field has converged on a small number of evaluation conventions: a fixed demand matrix, a shortest-path or frequency-based assignment with transfer penalties, and the Mandl and Mumford benchmarks.

Three properties of the problem matter here. First, it is NP-hard and highly non-convex, so exact methods are limited to small instances. Second, the objective is evaluated *through* a passenger assignment: how riders route on a candidate network determines its value. Third, the problem is multi-objective, and passenger and operator costs conflict.

**Implications for v2.**
1. v1 had no explicit problem statement. Its "fitness" summed KDE density along a route's nodes, which rewards passing through dense places. It does not measure whether trips between origins and destinations are served, or at what travel time and transfer burden.

   v2 must state a TNDP formulation:
   - decision variables: a set of lines (node sequences) and, optionally, headways;
   - constraints: number of lines, line length, station spacing, terminal rules, budget;
   - objectives: a passenger-side objective computed by assigning an origin–destination (OD) matrix to the network (generalized time including walk, wait, in-vehicle and transfer penalties, plus unserved demand), and an operator/capital cost objective.

2. The evaluation function must be a transit assignment on the candidate network, not a density sum.
3. Before running on Washington, v2 should reproduce published results on Mandl's network so that the evaluator and optimizer can be validated against the literature.

# 2. Metaheuristics and learning methods for route-set design, and how to compare them

**State of the art.**

*Genetic algorithms.* Genetic algorithms were among the first metaheuristics applied to the TNDP. Chien, Yang and Hou [@chien2001] used a GA for route location and headway design. Chakroborty [@chakroborty2003] gave a GA formulation for route network design and scheduling that became a common reference point.

*Mumford's benchmarks and operators.* The modern benchmark lineage begins with Mumford [@mumford2013]. Her paper introduced heuristic route-set construction and route-set-specific mutation operators for the multi-objective urban transit routing problem (UTRP). It also introduced larger benchmark instances (Mumford0–Mumford3) to complement Mandl's 15-node network. Two lines of work build on it:
- John, Mumford and Lewis [@john2014] embedded improved construction and operators in NSGA-II [@deb2002] and reported improved Pareto fronts on these instances.
- Ahmed, Mumford and Kheiri [@ahmed2019] showed that selection hyper-heuristics, which choose among low-level route-set operators online, can match or improve earlier results.

Iliopoulou, Kepaptsoglou and Vlahogianni [@iliopoulou2019] review TRNDP metaheuristics and compare representative ones on common benchmark instances.

*Swarm methods.* Ant colony optimization (ACO) is a constructive, pheromone-guided method [@dorigo2004]. In the MAX–MIN Ant System (MMAS) [@stutzle2000], pheromone trails are bounded and only the best solutions deposit pheromone. This counteracts stagnation, but it only matters across *many* iterations. Bee Colony Optimization is a different swarm paradigm. Nikolić and Teodorović [@nikolic2013] applied it to the TNDP with Mandl tests, so it is a legitimate *comparison* method. It is not the basis of an ACO formulation, which is how v1 cited it.

*Learning-based methods.* These are now credible competitors:
- Wei et al. [@wei2020] framed metro network expansion as sequential station selection and trained a reinforcement-learning (RL) policy, with OD-based and equity-based rewards, on a real city.
- Holliday and Dudek [@holliday2023] used a graph neural network trained by RL to supply route-construction heuristics inside existing TNDP algorithms.
- Holliday, El-Geneidy and Dudek [@holliday2025] extended this to learned heuristics inside an evolutionary algorithm. Their arXiv preprint reports state-of-the-art results on the Mumford benchmarks; see the published version for final figures.
- Yoo, Lee and Han [@yoo2023] used RL to design bus routes and frequencies jointly on the Mandl network.

What these methods share is *trained* parameters optimized against the TNDP objective. That is the core difference from v1's fixed neighborhood averaging, which used no learning (see §8).

*Experimental methodology.* For stochastic optimizers this is not optional:
- Derrac et al. [@derrac2011] lay out the accepted protocol: multiple independent runs per algorithm and instance, then non-parametric tests (Wilcoxon signed-rank for pairs; Friedman with post-hoc corrections for multiple algorithms) instead of comparing single runs or means.
- For multi-objective outputs, Zitzler and Thiele [@zitzler1999] introduced the dominated-space ("hypervolume") measure. It is now the standard Pareto-compliant way to compare fronts, given a fixed reference point.
- Comparisons are only fair under equal budgets of objective-function evaluations (or wall-clock time on fixed hardware). Otherwise a method can "win" simply by being given more evaluations.

**Implications for v2.**
1. Treat route-set design as a multi-objective problem. Report Pareto fronts (passenger cost vs. capital and operating cost), not single "best" networks.
2. Port Mumford's route-set operators [@mumford2013] and an NSGA-II baseline [@john2014; @deb2002]. These are the reference implementations the field compares against.
3. If ACO is kept, run MMAS for enough iterations under the same evaluation budget as the other methods. Cite it to Stützle and Hoos and to Dorigo and Stützle. A single-iteration MMAS (v1) is just a randomized construction heuristic.
4. Use at least 30 seeds per method and instance. Report median and IQR of hypervolume, and test differences with Wilcoxon/Friedman as in Derrac et al. Publish run logs.
5. Validate on Mandl and Mumford instances before Washington. If a learned method is added, follow Holliday et al.: train on synthetic cities and test on held-out benchmarks.

# 3. Rapid transit specifically: lines, corridors and network shape

**State of the art.** Metro design differs from bus TNDP in four ways: capital cost dominates, alignments are constrained by geology and right-of-way, stations are expensive and sparse, and networks are built incrementally over decades.

*Operations-research models.* The OR literature on rapid transit network design was surveyed by Laporte and Mesa [@laporte2015]. Representative models include:
- Bruno, Gendreau and Laporte [@bruno2002] locate a single line to maximize population coverage within walking distance, subject to inter-station spacing.
- Gutiérrez-Jarpa et al. [@gutierrezjarpa2013] trade off construction cost against captured OD demand. The key distinction from coverage models is that a trip is only "captured" if *both* ends are served and the transit option is competitive.
- Canca et al. [@canca2017] integrate network design with line planning using adaptive large-neighborhood search.

*Continuum-approximation models.* Daganzo [@daganzo2010] derived the structure of cost-minimizing transit networks for an idealized city. The result is a hybrid of a grid in the dense core and radial branches outside it, which outperforms both pure radial and pure grid layouts across a wide range of demand. Badia, Estrada and Robusté [@badia2014] extended this to cities with radial street patterns. These models give a principled prior for what a "good" network should look like at the sketch-planning stage.

*Empirical network science.* This gives a complementary check on realism:
- Derrible and Kennedy [@derrible2010] define graph indicators of metro state, form and structure (coverage, directness, connectivity), computed for world metros.
- Roth et al. [@roth2012] show that large subway networks converge to a core-and-branches shape. In the core, the average degree is about 2.5 and more than 60% of nodes have degree 2. The number of branches scales roughly with the square root of the number of stations.

*Spacing and capacity.* These define what a "station" is. Vuchic and Newell [@vuchic1968] derived interstation spacings that minimize passenger travel time given acceleration, deceleration and dwell. The TCQSM [@tcqsm2013] provides the standard U.S. method for line capacity (train control, dwell, terminal constraints) and for quality of service.

**Implications for v2.**
1. Score candidate networks by *OD demand captured*, in the sense of Gutiérrez-Jarpa et al.: a trip counts only if the transit path, including access and egress, is competitive. Do not score by coverage of points, as v1 did.
2. Enforce rapid-transit constraints explicitly:
   - minimum and maximum interstation spacing, informed by Vuchic and Newell;
   - maximum turn angle and grade, as proxies for alignment feasibility;
   - line terminals and interlining rules;
   - capacity checks per TCQSM.
3. Use Daganzo-style hybrid networks and the Roth et al. core-and-branch statistics as **diagnostics**, not targets. v2 should report whether generated networks are plausibly shaped (degree distribution in the core, number of branches against the square root of N, directness) next to the incumbent WMATA network.
4. Model the existing WMATA network as the baseline and evaluate *increments* (lines added to it) as well as greenfield redesigns. Increments are the policy-relevant question, and the expansion literature [@wei2020; @laporte2015] is set up that way.

# 4. Demand: where trips come from and how many would use rail

**State of the art.**

*The four-step model.* The textbook reference is Ortúzar and Willumsen [@ortuzar2011], with Cascetta [@cascetta2009] for the systems-analysis formulation. The steps are trip generation, distribution, mode choice and assignment.

*Distribution.* Wilson [@wilson1971] derived the family of gravity and spatial-interaction models (unconstrained, singly constrained, doubly constrained) by entropy maximization. The deterrence parameter is *calibrated*, classically by Hyman's method [@hyman1969], so that the model reproduces the observed mean trip cost or trip-length distribution. A doubly constrained gravity model with an assumed β is not a forecast.

*Mode choice.* Mode choice rests on random-utility theory: the multinomial and nested logit models [@benakiva1985] and simulation-based extensions [@train2009]. For new-line appraisal, practitioners typically pivot from observed shares (incremental logit) rather than predict absolute shares, because pivoting cancels much of the unexplained variation [@ortuzar2011].

*STOPS.* For U.S. federal funding, FTA's STOPS [@fta_stops] is the de facto sketch-planning ridership tool. It uses GTFS service data and stratifies trips by household car ownership, which avoids a full regional model. FTA reports that most Capital Investment Grant forecasts now use it.

*Direct ridership models.* These regress station boardings on station-area characteristics:
- Kuby, Barranda and Upchurch [@kuby2004] did this for U.S. light rail.
- Cervero [@cervero2006] contrasts direct ridership models with four-step models for land-use-sensitive questions.
- Upchurch and Kuby [@upchurch2014] tested such a model's predictions against observed post-opening boardings in Phoenix. This is the right validation design for a sketch model.

*Catchments.* Guerra, Cervero and Tischler [@guerra2012] studied 1,449 U.S. high-capacity stations in 21 cities. They found that the choice of catchment radius (including the conventional half-mile) has little effect on the *predictive power* of station ridership models. So a simple radius is acceptable for prediction, though it says nothing about who can actually walk there. El-Geneidy et al. [@elgeneidy2014] measured actual walking distances to transit in Montreal. They found that the distances vary with mode and service characteristics, which argues for network-based and mode-specific access thresholds rather than a single crow-fly buffer.

*Forecast accuracy.* This is the sobering backdrop:
- Pickrell [@pickrell1992] documented large ridership shortfalls and cost overruns in U.S. federally funded rail projects.
- Flyvbjerg [@flyvbjerg2007] reports, for urban rail, average cost escalation of about 45% and actual ridership on average 51% below forecast. For a quarter of projects ridership was at least 68% below forecast.
- Reference class forecasting [@flyvbjerg2008rcf] corrects for this optimism bias by taking adjustments from the empirical distribution of outcomes in comparable past projects.
- Voulgaris [@voulgaris2020] analyzes the correlates of ridership-forecast accuracy for U.S. fixed-guideway projects.

**Implications for v2.**
1. **Demand matrix.** Build a tract-to-tract (or block-group) commuter OD matrix from LODES, using main *and* aux files (§9). State that it covers work trips only, and scale or supplement it explicitly if non-work trips are modeled.
2. **Distribution.** If a gravity model is used, for example to synthesize non-work trips or to forecast with changed accessibility, calibrate β so that the model reproduces the observed LODES trip-length distribution [@hyman1969]. Report the fit.
3. **Mode choice.** Use an incremental (pivot-point) logit on observed transit shares from ACS or CTPP, with level-of-service changes taken from the network skims. Report elasticities and compare them with published values. Do not rescale outputs to a "350,000 riders" target, as v1 did.
4. **Validation.** Before scoring new networks, back-cast WMATA's existing station boardings and report the error, following the Upchurch and Kuby design.
5. **Uncertainty.** Report ridership as a range. Apply reference-class adjustments [@flyvbjerg2008rcf; @flyvbjerg2007] or at least sensitivity bands, and label results as sketch-level.
6. **Catchments.** Measure catchments on the walk network (OSM) with distance decay, not as Euclidean buffers. Run sensitivity on the radius, since Guerra et al. show predictive power is robust to it while equity conclusions are not.

# 5. Accessibility and equity: what "better for whom" means

**State of the art.**

*Accessibility.* This is the potential to reach opportunities. It is the dominant evaluation concept in the transport-land use literature, going back to Hansen's gravity-type access measure [@hansen1959]. Geurs and van Wee [@geurs2004] distinguish four components (land use, transport, temporal, individual) and four families of measures (infrastructure-based, location-based, person-based, utility-based). Location-based cumulative-opportunity and gravity measures are the practical workhorses.

Levinson and King's *Transport Access Manual* [@levinson2020tam] is a practitioner synthesis. The Accessibility Observatory's *Access Across America* program [@murphy2021aaa] publishes block-level, time-weighted transit access to jobs for U.S. metros. Owen and Levinson [@owen2015] show that transit commute mode share is well explained by continuous accessibility to jobs, which links the access metric to the ridership question.

*Computing transit accessibility.* Doing this credibly needs a schedule-based router run across many departure times. Conway, Byrd and colleagues developed the R5/Conveyal approach for sketch planning on combined schedule and headway-based networks [@conway2017]. Their method gives "reliable" accessibility and confidence intervals for scenarios whose timetables are not yet specified [@conway2018], which is exactly v2's situation. The same engine is available as r5r [@pereira2021r5r] and r5py [@fink2022r5py].

*Equity.* Equity has to be defined before it can be measured:
- Pereira, Schwanen and Banister [@pereira2017] review distributive-justice theories (utilitarian, libertarian, intuitionist, Rawlsian egalitarian, capabilities). They argue for evaluating the distribution of *accessibility* across *people*, with attention to sufficiency.
- Lucas, van Wee and Maat [@lucas2016] combine ethical theories with accessibility metrics, including minimum-standard (sufficientarian) thresholds.
- Camporeale et al. [@camporeale2017] separate horizontal equity (equal treatment of equals) from vertical equity (favoring the disadvantaged) in route planning.
- Garrett and Taylor [@garrett1999] showed that U.S. transit spending has historically favored suburban rail commuters over transit-dependent bus riders. That is a direct warning for a rail-expansion exercise.

*Inequality indices.* Delbosc and Currie [@delbosc2011] apply Lorenz curves and Gini coefficients to the distribution of transit *supply* relative to *population*. The Palma ratio [@cobham2016] (share held by the top 10% over the bottom 40%) has been applied to transit accessibility in Bogotá [@guzman2018]. It is more sensitive to the tails than the Gini, which is where policy concern usually lies.

**Why v1's "population Gini" is not an equity metric.** v1 split each block's population equally among the stations within 500 m and computed the Gini of these per-station totals. It then reported a lower Gini as "more equitable". The statistic has four defects:
1. **Wrong unit.** It measures inequality *among stations*, not among *people*. A network that gives every station a similar catchment population scores well even if large populations have no station at all. Unserved people do not enter the computation.
2. **No outcome.** Catchment population is an input to ridership, not a benefit to residents. Equity concerns the distribution of a *good* (access to jobs or services, travel time, cost burden) across people.
3. **No population groups.** There is no stratification by income, race or ethnicity, car ownership, or disability. So neither vertical equity [@camporeale2017] nor distributive-justice criteria [@pereira2017; @lucas2016] can be assessed.
4. **Wrong direction.** A planner might *want* stations at high-demand nodes to have large catchments. Equalizing station catchments has no normative justification.

The Lorenz-curve method of Delbosc and Currie is meaningful precisely because its unit of analysis is the population share and its quantity is service received.

**Implications for v2.**
1. **Primary benefit metric.** Use cumulative and gravity-weighted access to jobs by transit (LODES WAC as opportunities), computed with r5py on GTFS for the baseline plus synthetic GTFS for each candidate. Use a range of departure times (for example 07:00–09:00, every minute) and report the median and a percentile [@conway2018].
2. **Equity analysis.** For each scenario:
   - Report the change in access for population groups defined by ACS income and car ownership (vertical equity).
   - Report the Gini and Palma ratio of *person-weighted* access, with Lorenz curves [@delbosc2011; @cobham2016].
   - Report the share of residents below a sufficiency threshold [@lucas2016].
   - Report the distribution of gains, not only of levels.
3. Drop the station-catchment Gini, or relabel it as a descriptive "catchment balance" diagnostic.

# 6. Capital cost: unit rates, contingency and uncertainty

**State of the art.**

*Cost overruns.* Flyvbjerg, Holm and Buhl's study of 258 transport projects [@flyvbjerg2002; @flyvbjerg2003] found that cost underestimation is systematic. Rail projects (N = 58) had the largest mean escalation, 44.7% with a standard deviation of 38.4 points. The 2002 paper argues that strategic misrepresentation, rather than error, best explains the pattern. Reference class forecasting [@flyvbjerg2008rcf] turns such distributions into *uplifts* chosen at an acceptable probability of overrun (for example P50 or P80). A single mean markup is not such an uplift.

*Unit costs.* Flyvbjerg, Bruzelius and van Wee [@flyvbjerg2008cost] compared capital costs per route-km for urban rail. Their European projects were mostly US$50–100M per route-km in 2002 prices (US$50–150M including U.S. projects). They report Halcrow Fox's finding that underground construction costs 4–6 times, and elevated 2–2.5 times, as much as at-grade. They warn that the sample is too small for statistical significance.

The NYU Transit Costs Project [@goldwyn2023] built a database of more than 900 rail projects worldwide. Through detailed case studies it explains why U.S. costs, especially in the Northeast, are among the highest anywhere: labor, procurement, station design, and agency capacity.

FTA's Capital Cost Database [@fta_ccd] holds as-built costs for 65 federally funded U.S. projects in FTA's Standard Cost Categories. FTA itself says it is for *order-of-magnitude conceptual* estimates.

*Estimate classes.* The AACE classification [@aace98r18] formalizes this: an estimate made at concept-screening maturity (Class 5) carries a very wide accuracy range. It should be presented as a range, not a point.

**Implications for v2.**
1. Build a documented unit-cost table: tunnel (bored vs. cut-and-cover), elevated, at-grade, and reuse of existing rail right-of-way, plus stations by type. Draw it from the FTA Capital Cost Database and the Transit Costs Project data, filtered to U.S. heavy-rail projects. Escalate every number to a common base year with a stated index, and record its source project IDs.
2. Replace v1's fixed ×1.4 contingency with a probabilistic cost:
   - a distribution for each unit rate;
   - a reference-class uplift reported at P50 and P80 [@flyvbjerg2008rcf; @flyvbjerg2002];
   - an explicit AACE Class 5 label on all cost outputs.
3. Cite figures to their primary sources. 44.7% comes from the 2002 JAPA paper and applies to rail (N = 58). The "Halcrow Fox" ratios come via Flyvbjerg et al. (2008).
4. Include operating cost (train-hours and train-km × unit cost) alongside capital cost. TNDP objectives are about both.

# 7. Operations and run times

**State of the art.** Vuchic [@vuchic2007] is the standard reference for rail system technology and performance: acceleration and braking, maximum speeds by right-of-way category, dwell times, and line capacity. Vuchic and Newell [@vuchic1968] formalize the spacing trade-off. Closer stations reduce access distance but add acceleration, deceleration and dwell penalties for everyone already on board, so optimal spacing grows where on-board through-volumes are high relative to local boardings and alightings. The TCQSM [@tcqsm2013] gives U.S. procedures for line capacity, station dwell, and passenger quality-of-service measures.

**Implications for v2.**
1. Compute inter-station run times from a kinematic model: acceleration and deceleration limits, maximum speed by alignment type, curve speed limits where geometry is known, and dwell time. Do not use straight-line distance at a constant speed.
2. Derive headways from demand and capacity. Check peak-load-point volumes against TCQSM-style line capacity. Synthesize GTFS from these run times and headways so the accessibility router (§5) uses consistent service.
3. Set spacing bounds using the Vuchic–Newell trade-off, then benchmark them against WMATA's existing spacings. Treat them as tunable constraints and run sensitivity tests, not fixed constants. Report average spacing next to WMATA's.

# 8. Spatial methods inherited from v1: which ones fit?

**Kernel density estimation.** KDE [@silverman1986] is a legitimate way to smooth point data, but what it measures depends on the points. v1 fitted KDE to *candidate points*. These were block centroids plus point-of-interest and transit-stop locations, and in one configuration Subway-restaurant locations. The resulting surface measures *the density of mapped features*, which partly reflects how complete each jurisdiction's open-data portal is. It does not measure travel demand. KDE can serve as a visualization or a smoothing kernel for a well-defined quantity (residents, jobs). It cannot replace an OD matrix.

**Gabriel graphs.** A Gabriel graph [@gabriel1969] connects two points if no third point lies in the circle that has those two points as its diameter. It is a sparse, planar proximity graph, and a reasonable *candidate-link* generator for spatial networks. It is not a transport network. Its edges ignore rivers, terrain, existing rights-of-way and protected land. v2 can keep it as a candidate generator, provided candidate edges are then filtered or costed against real right-of-way (§6, §9).

**Louvain contraction.** Louvain [@blondel2008] maximizes modularity and can return poorly connected or even internally disconnected communities [@traag2019]. Contracting a candidate graph by modularity communities also has no transport meaning: the communities reflect graph topology, not catchments or corridors. If aggregation is needed, use demand-based zones (tracts or block groups), or use the Leiden algorithm [@traag2019] with a documented purpose.

**"GNN" scoring.** GraphSAGE [@hamilton2017] and GAT [@velickovic2018] are *learned* models. Their aggregation weights and attention coefficients are trained to minimize a loss on labeled data or a downstream objective. v1 applied fixed mean pooling with no trained parameters and no target. That is neighborhood smoothing (a low-pass filter on the graph), and it should be described that way. A GNN is appropriate in v2 only as in Holliday et al. [@holliday2023; @holliday2025]: trained, here by RL, to propose routes that improve a stated TNDP objective, and evaluated against non-learned baselines under equal budgets.

**Coordinate systems.** v1 computed buffers and lengths in EPSG:3857 (Web Mercator). Web Mercator is designed for tiled web display, not measurement [@battersby2014]. Its linear scale factor at latitude φ is sec φ, which is about 1.28 at Washington's 38.9°N. So a "500 m" buffer in EPSG:3857 covers about 390 m on the ground, and track lengths are overstated by roughly 28%. v2 must use a local projected CRS such as UTM zone 18N (EPSG:32618) or Maryland/Virginia State Plane, or geodesic computations.

**Implications for v2.**
1. Base demand on LODES OD flows and residence and workplace counts, never on POI density.
2. Keep the Gabriel graph only as a candidate-link generator.
3. Drop Louvain contraction, or replace it with Leiden for a documented purpose.
4. Drop the untrained "GNN", or replace it with a trained, benchmarked learned heuristic.
5. Do all metric computation in EPSG:32618 or geodesically.

# 9. Data sources and their limitations

**LODES.** LODES (current format version 8.5, 2020 census blocks) provides block-to-block job flows [@lodes85]. Each state's OD data is split into a **main** file (jobs where home and work are both in the state) and an **aux** file (jobs in the state held by residents of *other* states). Washington's commuter shed spans DC, MD, VA and beyond, so analyses that read only main files (as v1 did) drop most commutes into DC.

LODES is a *partially synthetic* dataset [@onthemap_v8]. Its residence side is generated by a formally private synthesizer [@machanavajjhala2008], so small-area flows are noisy and should be aggregated (for example to tracts) before use. Graham, Kutzbach and McKenzie [@graham2014] explain why LODES and ACS commuting products differ (frames, edits, confidentiality, geography). LODES also covers jobs only, not trips by mode, and reflects a primary-job reference period.

**ACS.** Small-area ACS estimates carry large margins of error. Spielman, Folch and Nagle [@spielman2014] document how tract-level uncertainty became pervasive and why. Any equity stratification built on ACS income or car ownership must propagate MOEs, or aggregate to geographies where coefficients of variation are acceptable. Cite specific tables and vintages [@acs5yr]. Census block geometry and 2020 counts come from TIGER/Line tabulation blocks [@tiger2023].

**GTFS.** Schedule data in the General Transit Feed Specification [@gtfs] is the input to both STOPS [@fta_stops] and R5-based accessibility [@conway2017; @fink2022r5py]. v2 needs GTFS for WMATA rail and the regional bus operators as the baseline, and synthetic GTFS for each candidate network (§7).

**OpenStreetMap and OSMnx.** OSMnx [@boeing2017; @boeing2025] is the standard tool for extracting walkable and drivable street networks and amenities from OpenStreetMap. In v2, OSM supplies the walk network for catchments and access legs, and the rail and highway rights-of-way for alignment classification. OSM tags such as `tunnel` and `bridge` describe *existing* infrastructure. They do not show where a new tunnel would be needed. Alignment-type assignment must therefore be a modeled assumption (for example "tunnel in the downtown core and under water"), documented and sensitivity-tested.

**WMATA history and baseline.** Schrag's history of the Metro [@schrag2006] is the authoritative account of why the system took its regional, suburb-oriented form. It is the right source for the historical-motivation section, which should cite it with page numbers. Current system facts should come from WMATA or the National Transit Database, not Wikipedia (see the audit).

# Design implications for v2.0

1. **Formalize the problem.** State a multi-objective TNDP for rapid transit: decision variables (lines and headways), constraints (number and length of lines, station spacing, turn and grade limits, budget), and objectives (passenger generalized cost or OD demand captured; capital plus operating cost). Evaluate every candidate by transit assignment, not by density sums [@ceder1986; @duranmicco2022; @gutierrezjarpa2013].
2. **Validate before applying.** Reproduce published results on Mandl and the Mumford instances with the v2 evaluator and optimizers before running on Washington [@mandl1980; @mumford2013].
3. **Use proven optimizers, and compare them properly.** Use NSGA-II with Mumford's operators as the baseline [@john2014; @deb2002]. MMAS with many iterations [@stutzle2000] and an optional learned heuristic [@holliday2025] are challengers. Use equal evaluation budgets, at least 30 seeds, hypervolume with a fixed reference point, and Wilcoxon/Friedman tests [@derrac2011; @zitzler1999].
4. **Fix the demand pipeline.** Build the commuter OD matrix from LODES main + aux files at tract level [@lodes85; @onthemap_v8]. Calibrate any gravity component to observed trip lengths [@wilson1971; @hyman1969]. Use an incremental logit for mode shift [@ortuzar2011; @train2009]. Back-cast existing WMATA boardings before forecasting [@upchurch2014].
5. **Measure catchments on the walk network.** Use OSM with distance decay, and test sensitivity to the threshold [@guerra2012; @elgeneidy2014; @boeing2025].
6. **Make accessibility the primary benefit.** Compute transit access to jobs with r5py on baseline and synthetic GTFS over a departure-time window. Report median and percentile access [@conway2017; @conway2018; @fink2022r5py; @owen2015].
7. **Replace the station-catchment Gini with person-based equity measures.** Report access changes by income and car-ownership group, person-weighted Lorenz curves, Gini and Palma ratios, and the share of people below a sufficiency threshold [@pereira2017; @lucas2016; @delbosc2011; @cobham2016; @camporeale2017].
8. **Make cost probabilistic and documented.** Use unit rates from the FTA Capital Cost Database and the Transit Costs Project with base year and escalation stated. Add reference-class uplifts at P50 and P80 instead of ×1.4, and label results AACE Class 5 [@fta_ccd; @goldwyn2023; @flyvbjerg2002; @flyvbjerg2008rcf; @aace98r18].
9. **Model operations kinematically.** Base run times on acceleration, speed and dwell, base headways on demand, and check capacity per TCQSM. Generate synthetic GTFS for each candidate [@vuchic2007; @vuchic1968; @tcqsm2013].
10. **Use a metric CRS everywhere.** Use EPSG:32618 or geodesic computation; never measure in Web Mercator [@battersby2014].
11. **Drop the methods with no transport justification.** Remove POI-density demand, Subway-restaurant seed points, Louvain contraction, and untrained "GNN" scoring. Keep the Gabriel graph only as a candidate-link generator [@gabriel1969; @traag2019].
12. **Report uncertainty and plausibility honestly.** Present ridership and cost as ranges, with reference-class context on forecast error [@flyvbjerg2007; @voulgaris2020; @pickrell1992]. Benchmark network shape against WMATA and world-metro regularities [@derrible2010; @roth2012; @daganzo2010].
13. **Keep the bibliography verified.** Every reference must resolve through Crossref, DataCite or an agency page. The v1 audit (`docs/v1_citation_audit.md`) lists the corrections.
