# Cost estimation, appraisal and accessibility/equity: limits and evidence-based improvements

Research date: 12 December 2026.

**Evidence labels.**
- **[V]** = I opened the document and read the passage.
- **[S]** = seen only as a search excerpt. Treat as a lead; check before quoting as fact.
- **[C]** = my own calculation from the repository's outputs or data. Not a published result; inputs are stated.

**Ranking: what most changes conclusions** (reasoning in the sections below)

| Rank | Weakness | Size of effect on the model's benefit-cost ratio (BCR) | Fix supported by evidence? | Feasible with public data? |
|---|---|---|---|---|
| 1 | Demand on new lines (outside this brief, but it dominates) | Model gives the Purple Line about 7% and BART Silicon Valley II about 26% of official forecasts (docs/VALIDATION.md §7, docs/regions/bayarea.md) | Yes | Yes, partly |
| 2 | O&M: flat average rate and fixed all-day service | O&M is 46% of annual cost in the DC $10B plan and 49% in the Bay Area. Added rider benefit covers only 11-12% of added O&M, so BCR would be about 0.12 **with free construction** [C] | Yes | Yes (NTD) |
| 3 | Decongestion omitted | +5% of user benefit with USDOT per-mile values, about +100% with Anderson-type values (DC $10B) [C] | Yes, but the range is very wide | Yes |
| 4 | Capital cost: tiny classes, no station term, spread too narrow | Half-price construction lifts the DC $10B BCR only 0.055 to 0.074. Doubling it is equally plausible for tunnels [C] | Partly | Yes |
| 5 | Rail + walk accessibility (no bus) | Distorts levels, Palma ratio and sufficiency share; the sign of the bias by group is unknown until tested | Yes | Yes (GTFS + r5) |
| 6 | Discount rate (7 vs 3.1 vs 2%) | DC $10B: 0.055 / 0.072 / 0.078. Muted because O&M is not discounted away [C] | Policy choice | Trivial |
| 7 | Fare revenue from new riders omitted | about +19% of user benefit (DC $10B, at an assumed $2.50 per trip) [C] | Yes (accounting) | Yes (NTD) |
| 8 | Agglomeration | about +10-25% of user benefits in UK practice; not monetizable under USDOT rules | Moderate | Yes |
| 9 | No construction period | Lowers BCR by about 25% at 7% (0.055 to 0.046). **This bias runs the other way** [C] | Yes | Trivial |
| 10 | Emissions, residual value, crash savings | Each a few percent at most at 7% | Yes | Yes |

## 1. Current US appraisal rules (December 2026)

### Takeaway
The model's 7% rate and $20.10/h value of time match current USDOT guidance. The biggest live change is FTA's 1 October 2026 proposal for the Capital Investment Grants (CIG) program, which would rate any project costing over $20 per trip "Low". It is a proposal, not final.

### Cited Findings

**USDOT benefit-cost guidance**
- The current edition I found is the "2026 Update", posted December 2025. It calls for a 7% real rate on all benefits and costs, citing OMB Circular A-94, and discounting to 2024 for FY 2026. [V] — [USDOT guidance, NCDOT-hosted copy](https://connect.ncdot.gov/resources/BIP2026-Div04/Documents/Benefit%20Cost%20Analysis%20Guidance%202026%20Update%20(Final).pdf); [USDOT original link](https://www.transportation.gov/sites/dot.gov/files/2025-12/Benefit%20Cost%20Analysis%20Guidance%202026%20Update%20(Final).pdf)
- Value of time, 2024 dollars per person-hour: personal $20.10, business $34.60, all purposes $21.80. Walking, cycling, waiting, standing and transfer time: $40.20. Commuting is explicitly valued at the personal rate. [V] — [same guidance, Table A-2](https://connect.ncdot.gov/resources/BIP2026-Div04/Documents/Benefit%20Cost%20Analysis%20Guidance%202026%20Update%20(Final).pdf)
- Transfer penalty: 5 minutes of all-purpose time per avoided transfer, on top of the time saved (US range 3-7 minutes). [V] — same guidance §5.5
- CO2 and other greenhouse gases: USDOT no longer recommends monetizing them, citing Executive Order 14154 and OMB M-25-27. Local air pollutants are still monetized. [V] — same guidance, footnote 18
- External highway costs per urban light-duty vehicle-mile avoided (2024 dollars): congestion $0.147, noise $0.0021, safety $0.019. An all-locations emission value is $0.013. Only about 10% of light-vehicle crash cost is treated as external. The congestion value is updated from a 1997 study. [V] — same guidance, Table A-14 and footnote 25
- Rail quality values relative to an ordinary bus: heavy rail $4.00 per boarding plus $4.36 per passenger-hour; off-street light rail $3.63 plus $3.92; on-street light rail or streetcar $2.18 plus $2.18; commuter rail $5.81 plus $4.36. They derive from FTA's STOPS model constants. [V] — same guidance, Table A-12
- Health: $8.36 per walking trip induced from inactive modes (ages 20-74). [V] — same guidance, Table A-13
- Reliability: no recommended method. Agglomeration: describe qualitatively only, because USDOT "has not yet developed guidance". Property value: do not add it to travel-time benefits; count only otherwise unquantified effects, once, net of losses elsewhere. [V] — same guidance §5
- The analysis covers up to 30 years of operation, plus a straight-line residual value for longer-lived assets. Residual value goes in the **numerator**. Net O&M also goes in the numerator, not the denominator. [V] — same guidance §4.4, §6.3, §7

**OMB circulars**
- Circular A-94: the 1992 text governs again as of 8 April 2025, so 7% replaces the 3.1% of the November 2023 version, according to FEMA. [S] — [FEMA BCA news](https://www.fema.gov/grants/guidance-tools/benefit-cost-analysis/news). The White House site now hosts the 1992-style text with its 7% base case and an instruction to show sensitivity to other rates. [V] — [A-94 as posted December 2025](https://www.whitehouse.gov/wp-content/uploads/2025/12/a094.pdf)
- The rescinding memo is cited as M-25-23 in an annotated copy. I could not open the memo itself. [S] — [annotated A-94](https://www.regulationwriters.com/downloads/CircularA-94.pdf)
- Circular A-4: Executive Order 14192 (31 January 2025) ordered a return to the 2003 text. [S] — [EO text](https://www.govinfo.gov/content/pkg/DCPD-202500205/pdf/DCPD-202500205.pdf). The rescission of the 2023 version in February 2025 is confirmed in a 2025-26 working paper. [V] — [TSE WP 1773](https://www.tse-fr.eu/sites/default/files/TSE/documents/doc/document/wp_tse_1773.pdf)

**FTA Capital Investment Grants**
- The regulation remains 49 CFR part 611. The guidance in force is the November 2025 version (90 FR 50886), which changed only the environmental-benefits method. [V, as described in the 2026 notice] — [91 FR 62586](https://www.govinfo.gov/content/pkg/FR-2026-10-01/html/2026-20179.htm)
- That change dropped the social cost of carbon and went back to air-quality attainment status. [S] — [November 2025 notice](https://www.federalregister.gov/documents/2025/11/12/2025-19848/notice-of-availability-of-final-policy-guidance-for-the-capital-investment-grants-program)
- **Proposed 1 October 2026**; comments closed 16 November 2026. FTA says the final version would take effect at once with no grandfathering. [V] — [91 FR 62586](https://www.govinfo.gov/content/pkg/FR-2026-10-01/html/2026-20179.htm)
  - One cost-effectiveness measure for all projects: annualized capital plus O&M per **linked trip on the project**.
  - Breakpoints: High under $8.00; Medium-High $8.00-9.99; Medium $10.00-12.99; Medium-Low $13.00-19.99; Low over $20.00.
  - Federal CIG share starts at 40% and moves with ratings: +10 points for High cost-effectiveness, -25 for Low.
  - Up to 10 further points for corridors with birth and marriage rates at or near or above the national average.
  - Drops the "access to essential services" land-use measure because its source dataset was discontinued.
- Ranking members of the relevant congressional committees say cost-effectiveness would rise from 16.66% to 25% of the justification rating and environmental benefits would fall to 5%. They argue that this breaks the statute's "comparable" weights rule and that more than half of pipeline projects could become ineligible. [V; partisan source] — [letter, 16 November 2026](https://democrats-transportation.house.gov/imo/media/doc/CIG%20Oversight%20Letter%20and%20Comments%20on%20Proposed%20CIG%20Guidance%2011.16%20FINAL.pdf)
- APTA says its early modeling puts every New Starts rail project in the pipeline at Low. [S; trade group] — [APTA](https://www.apta.com/press-release/apta-urges-fta-to-withdraw-proposed-guidance-on-capital-investment-grants-program/)

### Inferences
- The model's own "cost per project boarding" [C, from outputs/*/evaluation/summary.csv] against the proposed scale: San Diego light rail $2B = $9.07 (Medium-High), $5B = $16.74 and $10B = $19.31 (Medium-Low); DC $10B = $41.70, Bay Area $10B = $37.31 (Low). These are indicative only. The model divides by boardings, not linked trips, uses its own capital annualization, and over-predicts San Diego ridership about threefold (docs/regions/sandiego.md §6).
- Use a switchable "appraisal rules" profile with a date stamp: *USDOT FY2026* (7%, no CO2, qualitative agglomeration), *2023 A-94* (3.1%, historic), *Social-welfare sensitivity* (2%, with CO2). Federal rules changed twice in about two years, so hard-coding one is fragile.
- USDOT's 30-year period plus residual value gives almost the same capital charge at 7% as the model's 50 years: 0.0806 x (1 - 0.092) = 0.073, against 0.0725 (assuming a 100-year life) [C]. This difference does not matter.
- The model puts O&M in the denominator. USDOT's convention puts net O&M in the numerator. With O&M larger than user benefit, the USDOT-style ratio for the DC and Bay Area plans is **negative**. Report net present value as well as BCR, because the ratio depends on this convention.
- The rail quality values in Table A-12 should generally **not** be added to the model's logsum. The estimated rail constant already contains the unobserved rail appeal, so adding them risks double counting. They become useful if bus is added as a competing mode without its own constant.

### Gaps
- FTA's site refused automated access, so I did not read the November 2025 guidance, the proposed guidance PDF or the current (pre-proposal) breakpoints. The April 2024 *proposal* used under $8 for High and over $35 for Low [S] — [Eno](https://enotrans.org/article/fta-updates-cig-program-guidance/). I did not verify what was finalized.
- The CIG capital annualization rate and asset lives are unverified. They sit in FTA's Standard Cost Category workbook.
- I found no USDOT guidance newer than the 2026 Update and no replacement A-4 or A-94 in 2026. Absence from search is not proof.

## 2. Which omitted benefits are largest, and the double-counting risks

### Takeaway
Decongestion is the only omitted external benefit that could rival rider time savings, and its value is uncertain by a factor of about 20 between USDOT's per-mile figure and strike-based evidence. Agglomeration adds perhaps 10-25%. Emissions, crash savings and residual value are small at 7%.

### Cited Findings

**Decongestion**
- Los Angeles 2003 strike: average highway delay rose 47%. Implied annual relief was $1.2-4.1 billion, or $1.20-4.10 per peak-hour transit passenger-mile (2003-era dollars). [V] — [Anderson, author PDF](https://anderson.are.berkeley.edu/pdf/Anderson%202014.pdf)
- Rider consumer surplus in the same paper's calibrated model is only $0.24 per mile for rail and $0.11 for bus. Decongestion is thus several times larger than rider benefit in that setting. [V] — same
- Long-run delay effects are smaller because drivers adapt: 56-63% of the short-run effect in his low-elasticity case and 45-51% in his high case (with arterial effects and a delay multiplier). His rail appraisal uses $2.50 per peak-hour transit passenger-mile short-run and $1.61 long-run (2003 dollars). [V] — same, Tables 10-11
- His estimate for the LA rail system at a 5% discount rate is gross benefits of $13.7 billion against $7.1 billion construction cost, from congestion relief. [V] — same
- Rotterdam strikes: congestion relief is worth about half the transit subsidy in the working paper (range 21-61%), and about 80% according to an abstract of the published version. [S] — [working paper](https://papers.tinbergen.nl/15011.pdf); [published](https://ideas.repec.org/a/eee/juecon/v92y2016icp106-119.html)
- Parry and Small: optimal fare subsidies are 68-90% or more of average operating cost in 11 of 12 city/mode/period cases for Washington, Los Angeles and London. Scale economies and reduced car externalities explain most of it. [V, 2007 working paper] — [RFF DP 07-38](https://grist.org/wp-content/uploads/2009/02/rff-dp-07-38.pdf)
- **Contrary long-run evidence.** Duranton and Turner find no detectable link between bus provision and vehicle travel in US metros. [S] — [working paper](https://cep.lse.ac.uk/pubs/download/sercdp0030.pdf). One US panel implies an elasticity of driving to transit capacity of about -0.07 at first and +0.04 later, as cited by others. [S] — [Auckland WP](https://www.auckland.ac.nz/assets/business/about/our-research/research-institutes-and-centres/Economic-Policy-Centre--EPC-/011WP.pdf). Anderson argues that Duranton-Turner's confidence interval is wide, and that which trips transit removes matters more than how many. [V] — Anderson, above

**Agglomeration and land-use effects**
- UK TAG Unit A2.4 (November 2025): economy-wide productivity elasticity 0.043 with respect to access-weighted employment, distance decay 1.655. It treats agglomeration as additional to user benefits. [V] — [TAG A2.4](https://assets.publishing.service.gov.uk/media/693812f633c7ace9c4a41e46/tag-unit-a2-4-productivity-impacts-may-25.pdf)
- Crossrail 2005 case: BCR 1.80 without wider impacts, 2.60 with. Agglomeration alone was about 20% of scheme benefits. [S] — [ITF/OECD 2011-27](https://www.itf-oecd.org/sites/default/files/docs/dp201127.pdf)
- All-Ireland rail review: wider impacts about 15% of conventional benefits under TAG and about 10% under the Irish framework. [S] — [report](https://assets.gov.ie/static/documents/work-package-3-appraisal-and-definition.pdf)
- Bogotá BRT: in a full spatial-equilibrium model, time savings were only 54% of total welfare gains in the August 2023 draft. [V] — [Tsivanidis](https://www.nicktsivanidis.com/s/TsivanidisTransMillenio_82023.pdf). The 2026 version puts full welfare 21% above time savings without spillovers and 85% above with them. [V, as cited] — [Philadelphia Fed WP 26-13](https://www.philadelphiafed.org/-/media/frbp/assets/working-papers/2026/wp26-13.pdf)
- **Los Angeles is very different.** Commuting between connected tracts rose 15% in 10 years and 25% in 25, but welfare effects in Bogotá were 20-40 times larger, because driving is so attractive in Los Angeles. [V] — [same WP 26-13](https://www.philadelphiafed.org/-/media/frbp/assets/working-papers/2026/wp26-13.pdf). An earlier abstract put LA rail's annual benefits by 2000 at $246 million, about a third of annualized cost. [S] — [Severen, SSRN](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=3178460)

**Other categories**
- Air quality: subways reduced particulates about 4% in initially polluted cities, and not on average across all cities. Each polluted city gained roughly $1 billion a year in avoided deaths. [S] — [AEJ Applied 2022](https://escholarship.org/content/qt8xc9j5sm/qt8xc9j5sm_noSplash_046a24ad6c3d402d774e87cf94163155.pdf)
- Option and non-use value: UK figures are £243 per household per year for train and £123 for bus (2010 prices), meant for gaining or losing a service. DfT calls the evidence fairly limited. [S] — [TAG A4.1](https://assets.publishing.service.gov.uk/media/63a32a8d8fa8f539198d9bf3/TAG_Unit_A4.1_-_Social-impact-appraisal_Nov_2022_Accessible_v1.0.pdf.pdf)
- Land value: the first phase of New York's Second Avenue Subway (about $4.5 billion) raised nearby property values 10.2%, about $7.1 billion in total. [V] — [Gupta et al.](https://www.lincolninst.edu/app/uploads/legacy-files/pubfiles/gupta_wp20ag1.pdf)

### Inferences
- **Scale test [C].** DC $10B plan: 18,589 added weekday trips x 300 days, +$73.75M/yr user benefit.
  - USDOT per-mile values (assume 50% diverted from car, 8 miles, 1.1 persons per car): about $4M/yr, **+5%**.
  - Anderson-type (assume 60% peak, 8 miles, $1.61 inflated by CPI to about $2.75): about $73M/yr, **+100%**.
  - Agglomeration at 25% of user benefit: +$18M. Fare revenue at $2.50: +$14M (**+19%**).
  - BCR moves from 0.055 to 0.068 (USDOT-style plus fares) or 0.133 (all generous values). It stays far below 1.
- **San Diego light rail $2B [C]:** 0.27 becomes 0.46 (USDOT-style) or 1.30 (generous). Here the omitted benefits can flip the sign. However, they scale with a trip count that is probably about three times too high.
- **So omitted external benefits cannot by themselves explain the DC and Bay Area BCRs, but they can change the answer for cheaper plans that add many riders.**
- Anderson's value averages existing heavily used LA corridors. Apply it only to diverted peak car-miles parallel to congested freeways, not to every new trip. A corridor-specific speed-flow estimate is better. Public inputs exist, such as FHWA HPMS volumes, but I did not review them here.
- Fare revenue: the model has no fare term. Riders' surplus is net of fares (the constant absorbs them), so new fare revenue is a real gain to the operator and belongs in the social account. Net out fares lost from other transit.
- **Double-counting rules to encode**
  1. Never add land value or land-value capture to user benefits. Use it only as a cross-check or a financing metric.
  2. Add static agglomeration to commuting time savings only with the TAG-style formula. Do not add job-creation or GDP totals.
  3. Do not add accessibility gains in dollars to the logsum; they measure the same thing.
  4. Do not add parking or vehicle operating savings to the logsum for riders who switch. Their perceived savings are already in their choice. Only externalities and unperceived costs are extra.
  5. Full crash costs per mile overstate the gain. Use the external share only.
  6. Do not add option value where existing transit already serves the area. Count only the net change.

### Gaps
- No US agglomeration elasticity for transit that a tool could adopt off the shelf was verified. The UK elasticity is transferable only as a sensitivity.
- I did not find a rail-specific long-run elasticity of vehicle travel for US metros.
- Reliability values for US rail were not found. USDOT has no recommended method.

## 3. What full benefit-cost analyses of US rail show: bad projects or missing benefits?

### Takeaway
Both. Published US estimates with fuller benefit lists run from strongly negative to moderately positive, and the sign usually turns on congestion relief and ridership. The model's 0.03-0.06 is well below Sound Transit's published full BCA (1.12), so it signals under-predicted demand and over-supplied service as well as omitted benefits.

### Cited Findings

**Evidence that low ratios reflect weak projects**
- Winston and Maheshri (2007, US urban rail systems, year 2000): only BART raised welfare once the cost of raising public funds is included. Congestion savings of about $2.6 billion a year cut the total loss from about $6.3 billion to $3.8 billion but did not reverse it. With that cost excluded, Chicago is also slightly positive. [V] — [author PDF, Table 5](https://vmaheshri.github.io/files/papers/rail%20transit.pdf)
- Forecast bias runs against rail. Average actual/forecast cost is 1.40 (n = 264) and average actual/forecast benefit is 0.66 (n = 74). [V] — [Flyvbjerg and Bester](https://arxiv.org/pdf/2112.03171)
- GAO 2023: two US projects with completed before-and-after studies (Seattle and Charlotte) had about 30% fewer riders than forecast, but came in 9% and 14% under forecast cost. [S] — [GAO-23-105479](https://www.gao.gov/products/gao-23-105479)

**Evidence that benefits are missing from narrow appraisals**
- Anderson (2014) reaches large positive net benefits for LA rail from congestion relief alone; Winston and Maheshri had LA negative. [V] — sources in section 2
- Nelson et al. (2007) found that Washington's transit system has positive net benefits even after capital costs, though 76% is rider surplus that depends on the logit form. [V, as reported by Anderson] — [Anderson](https://anderson.are.berkeley.edu/pdf/Anderson%202014.pdf)
- Sound Transit 3's published BCA gave 1.12; the expert panel and regional council judged the method consistent with industry practice. [V] — [Expert Review Panel letter](https://www.wsdot.wa.gov/partners/erp/Letters/ERPFinalLetterSeptember262016.pdf). Transit users' time savings were more than half of benefits; reliability for riders was not counted. [S] — [panel minutes](https://wsdot.wa.gov/Partners/erp/ERPmeetingsummaryJune_6_2016final.pdf). A critic's rerun with half the highway-user benefit gives 0.97. [S; advocacy] — [Washington Policy Center](https://www.washingtonpolicy.org/publications/detail/cost-exceeds-benefits-in-sound-transits-st3-light-rail-expansion)
- That result predates large cost growth. Ballard Link alone went from $11.9B in the original plan to $17.4-20.5B (2025 dollars) in March 2026. [S] — [Sound Transit slides](https://westseattleblog-assets.s3.amazonaws.com/uploads/2026/06/soundtransitwsbudgetprez.pdf)
- Harford (2006), for whole transit systems and counting mainly congestion: average ratios 0.75 for metros under 1 million, 1.34 for 2.5-5 million, 1.62 above 8 million. [V, as tabulated] — [Mineta review](https://transweb.sjsu.edu/sites/default/files/1425-US-transit-benefit-cost-analysis-study.pdf)

### Inferences
- A pattern fits both sides: rail pays in large, congested, dense corridors, and tends not to where costs are high and few riders come from congested roads. The tool should screen corridors on this basis instead of issuing one verdict per metro.
- **Decomposition for DC $10B [C].** To reach BCR = 1 at 7%, benefits must rise 18-fold. No single missing item does this. Correcting demand (the Purple Line gap is about 14-fold and the BART one about 4-fold, though docs/VALIDATION.md §7 attributes two- to threefold of the Purple Line gap to the forecast's 2040, all-purpose, pre-pandemic basis), right-sizing O&M, and adding decongestion together could raise the ratio several-fold. I cannot say whether it would pass 1 without rerunning the model.
- Honest wording for the tool: "User benefit is a partial account. Under any mix of omitted benefits we tested, plans of $10B+ in DC and the Bay Area stay below 1 **unless ridership is several times higher than modeled**. The model is known to under-predict new lines, so we cannot say whether they would pass." This is more defensible than calling the ratios "lower bounds": construction delay, optimistic costs and optimistic service plans push the other way.
- In San Diego, "lower bound" is wrong, because ridership is probably over-predicted about threefold.

### Gaps
- I found no published USDOT-format BCA for Second Avenue Subway Phase 2, BART Silicon Valley Phase II, the Purple Line or the Interborough Express. CIG projects are rated on cost per trip and do not require a BCA, which helps explain the scarcity.
- No meta-analysis of ex-post BCRs for US urban rail was found.

## 4. Capital cost: data, predictors and small reference classes

### Takeaway
Pooling all 1,058 usable Transit Costs Project (TCP) rows with a US effect improves typical US error and adds a station term, but US errors remain about a factor of 1.9 (one standard deviation). The realistic gain is an honest, wider range and a station-sensitive cost, not a precise estimate.

### Cited Findings

**Datasets and licenses**
- TCP: the repository already holds the archived file (884 rows, 2023 dollars) and the live sheet (about 1,216 rows, 2025 dollars). The license is **CC BY-NC 4.0**, so commercial reuse is barred. — repository note `data/reference/transitcosts_LICENSE_NOTE.txt`; [dataset DOI](https://doi.org/10.58153/9wnjp-kez15)
- FTA Capital Cost Database: 65 projects in the September 2024 release, offered as Access and CSV; a third-party guide says 77 projects as of October 2026. FTA says it suits order-of-magnitude work. [S] — [FTA page](https://www.transit.dot.gov/capital-cost-database); [third-party guide](https://miragemetrics.com/guides/fta-standard-cost-categories)
- An earlier version analyzed by Eno held 54 projects: 18 heavy rail and **27 light rail**. A fully elevated light-rail line (Sacramento South) cost less than the median, and mostly elevated lines showed no clear pattern by elevated share. [V] — [Eno](https://projectdelivery.enotrans.org/fta-capital-costs-database/)
- Eno's own database covered almost 300 projects by June 2025. Its US primarily at-grade average was $132M per mile (about $82M/km) in 2021 dollars. [S] — [Eno update](https://enotrans.org/article/comparing-the-costs-of-transit-projects-new-report-and-interactive-graphs/); [Eno 2022 report](https://libraryarchives.metro.net/dpgtl/studies/2022-eno-center-on-the-right-track-rail-transit-project-delivery-around-the-world-september.pdf)

**Stations**
- Second Avenue Subway Phase 1: stations were **77% of hard costs**. Oversized station digs alone multiplied project cost by 2.06. The 96th Street dig was 2.6 times the platform length, against 3-20% longer in comparison cases. [V] — [TCP executive summary](https://transitcosts.com/wp-content/uploads/TCP_Executive_Summary.pdf)
- Across US tunneled projects more broadly, stations were about a quarter of the budget, and average station spacing had no clear link to cost per km. [S] — [Eno 2021 report](https://projectdelivery.enotrans.org/wp-content/uploads/2021/07/Saving-Time-and-Making-Cents-A-Blueprint-for-Building-Transit-Better.pdf). This conflicts with a simple "stations drive cost" rule; my pooled regression below finds a station effect.
- Soft costs: TCP comparison cases commonly 7-8% of cost; English-speaking countries add much more. [V] — TCP executive summary
- Station depth: a Greek model on six stations reports R² 0.74 and about ±25% error. [S] — [Buildings 2023](https://www.mdpi.com/2075-5309/13/2/382)

**Overruns**
- UK DfT's 2020 update: 355 rail projects, mean overrun 30%, median 19%, 80th percentile 60%. [V] — [DfT optimism bias update](https://assets.publishing.service.gov.uk/media/6093d448e90e0726f52fc54c/updating-the-evidence-behind-the-optimism-bias-uplifts-for-transport-appraisals.pdf)
- US transit: mean overrun 31.2% across a set of 81 projects, with heavy rail much worse than light. [S] — [later paper citing Gao and Touran](https://www.sciencedirect.com/science/article/abs/pii/S0926580524002024); [2020 article](https://ascelibrary.org/doi/abs/10.1061/(ASCE)CO.1943-7862.0001827)
- BART Silicon Valley Phase II: the adopted budget is still $12.746B, described as a P65 forecast, with a revised estimate pending. The federal monitor had received no updated detailed risk register since January 2024. [V] — [July 2026 monitoring report](https://vtabart.org/wp-content/uploads/2026/09/2026-07-CA-BSVII-OP25-ProjectMonitoringReport_08-28-2026-091626-v1.pdf)
- Honolulu: $10.19B at a P65 level, about double early projections of $5.1B. [S] — [Civil Beat, August 2026](https://www.civilbeat.org/2026/08/cost-of-honolulu-rail-line-may-be-climbing-again/)
- West Seattle Link light rail (4.1 miles, mostly elevated with a tunnel): $4.9-5.3B in 2025 dollars in March 2026, down from a $7.1-7.9B peak. [S] — [Sound Transit slides](https://westseattleblog-assets.s3.amazonaws.com/uploads/2026/06/soundtransitwsbudgetprez.pdf)

**Method support**
- A usual floor for a reference class is 20-30 projects. [S] — [Flyvbjerg, Edinburgh Tram report](https://arxiv.org/pdf/1805.12106). The model uses 2-3.
- DfT's update favors combining past-project evidence with bottom-up risk estimates and cites Bayesian work. [S] — DfT update above

### Inferences
- **Pilot regression [C].** Data: TCP live sheet, 1,058 projects, 59 countries, 22 US rows. Log cost per km on tunnel share, regional-rail flag, year, stations per km, stations per km x tunnel share, and log length, with a random intercept per country (maximum likelihood).
  - US intercept: +0.98 in logs, so US projects cost about **2.7 times** the average country after these controls.
  - All-tunnel against no-tunnel: about 2.4x at zero station density, less with dense stations.
  - One more station per km: about +60% at zero tunnel share and +32% when fully tunneled.
  - Leave-one-US-project-out error, excluding New York (17 projects), in logs: current-style US class median RMSE 0.65, median absolute 0.48; pooled model RMSE 0.64, median absolute **0.36**. Typical error improves by about a quarter; the tail does not improve.
- **The uncertainty bands are too narrow.** An RMSE of 0.64 implies P80/P50 of about 1.7. The model uses 1.52 for elevated and at-grade (floor sigma 0.35) and 1.72 for tunnel. Raise the floor to about 0.6 for every class.
- **Independence across classes understates risk.** A large agency or country effect hits all classes together. Use a shared random effect plus a class effect.
- At-grade heavy rail ($223M/km) rests on two Silver Line phases, in a freeway median and outer suburbs. It should not price urban street or rail corridors elsewhere.
- **Light-rail elevated:** stop borrowing heavy rail's $324M/km without a flag. Use FTA's 27+ light-rail projects. Mid-Coast ($154M/km with about a third elevated, docs/regions/sandiego.md) and SANDAG's own $585-770M/km for a fully grade-separated line show the span is about fivefold.
- **Separate stations without double-counting.** TCP totals are all-in, so do not add a station cost on top. Either use the pooled regression (per-km cost depends on station density), or use FTA category costs (guideway per mile, stations each, systems, sitework, right-of-way, vehicles, professional services) throughout. Why it matters for the optimizer: today an extra infill station on a new line is free, so designs are biased to too many stops.
- A hierarchical Bayesian version (agency within country within mode) is natural here. I found no published application to rail transit cost, so validate it yourself by leave-one-project-out.
- TCP rows mix completed and forecast costs. Ballard and West Seattle are forecasts. Fit on completed projects and apply overrun uplift to forecasts only, or the uplift is double-counted.
- The flat 44.7% uplift is older than the DfT update. Use the curve (P50 +19%, P80 +60%), but only on a sponsor's *estimate*. Outturn-based unit costs already contain past overruns, so the model is right not to apply it in the optimizer.

### Gaps
- I could not open the FTA database, so station unit costs and cost shares by category were not extracted. This is the most valuable next data task.
- Eno's reuse license was not verified. FTA data are a federal product, but I did not verify stated terms.
- No large study of US station cost against depth was found.

## 5. Open data on alignment, terrain, geology and utilities: does it predict cost?

### Takeaway
Elevation, water, wetlands and density have peer-reviewed links to US construction cost, but for highways, and they explain little of the cost growth over time. Geology and utility data are either too shallow or not public, so treat them as wider uncertainty, not as point adjustments.

### Cited Findings
- Interstate highways: population density, slope (USGS) and water/wetlands (US Fish and Wildlife Service) are the core cost covariates. Changes in geography explain roughly 10% of the rise in cost; adding state effects takes the net explained share to about -2%. [V] — [Brooks and Liscow, 2021 draft](https://www.volckeralliance.org/sites/default/files/2023-10/SSRN-id3428675.pdf); [published](https://www.aeaweb.org/articles?id=10.1257%2Fapp.20200398)
- Income and home values together explain 53% of that increase statistically, and adding land-use litigation raises it to 65%. Labor, materials and land prices explain little. [V] — same draft
- An earlier draft reports about $9.4M more per mile for each extra 1,000 residents per square mile. [S] — [2019 draft](https://www.brookings.edu/wp-content/uploads/2019/07/DRAFT_Brooks_Liscow_Infrastructure_Costs_2019_05_17_v2.pdf)
- Tunnels: the main planning-level US/Canada regression uses diameter, length, use type and broad ground class. Excerpts show no depth or groundwater term. [S] — [Rostami et al. 2013](https://www.sciencedirect.com/science/article/abs/pii/S0886779812001459)
- SSURGO soil maps: bedrock depth is null in more than half of polygons in many areas, with mismatches between survey areas. [S] — [USGS ScienceBase entry](https://www.sciencebase.gov/catalog/item/4fc52eb9e4b00e9c12d8c3ab)
- Utilities: TCP reports that utility maps are "perpetually out of date" and that the problem is mainly coordination and who pays, not density or the physical state of the pipes. [V] — [TCP executive summary](https://transitcosts.com/wp-content/uploads/TCP_Executive_Summary.pdf)
- FHWA publishes bridge replacement cost per square foot by state each year. The 2023 national figure for main-network bridges is $377/ft², up from $232 in 2017. [S] — [FHWA 2023](https://www.fhwa.dot.gov/Bridge/nbi/sd2023.cfm); [FHWA 2017](https://www.fhwa.dot.gov/bridge/nbi/sd2017.cfm)

### Inferences

| Data | Use it for | Do not use it for |
|---|---|---|
| USGS 3DEP elevation | Grade feasibility (steel-wheel limits), portal locations, forced tunnel or viaduct, station depth | A learned cost-per-slope coefficient; rail samples are too small |
| Water and wetlands layers | Replacing the flat +50% premium with crossing type (viaduct, bored tube), and permitting flags | Precise premium |
| SSURGO | Shallow bedrock or poor soils for at-grade and cut-and-cover | Bored tunnels; survey depth is too shallow (from general knowledge; I did not verify the limit in a source) |
| State geologic maps | Class label (rock, soft ground, mixed face) that widens the tunnel range | Point estimate |
| FHWA bridge cost index | Relative state price factor for elevated structures | Level of guideway cost |
| County parcels | Right-of-way for at-grade and station boxes where counties publish them openly | National coverage; aggregators are commercial |

- **The alignment guess matters more than geology.** Tunnel against elevated is a 2.4x price step in the model. With 65-78% cross-validated accuracy, the main error is class assignment. Carry class *probabilities* through the Monte Carlo instead of one hard label, or let users set the class. DC totals are nearly right (tunnel km within 6%), but errors on single lines do not cancel, and the optimizer will seek out segments wrongly labeled cheap.
- The rule was calibrated on lines built decades ago. It predicts what was built then, not what would be approved now.

### Gaps
- I found no study testing whether open terrain, geology or utility layers improve *rail transit* cost prediction out of sample. Any such adjustment in the tool would be an assumption.
- License terms for 3DEP and SSURGO were not confirmed in the sources opened.

## 6. Operations and maintenance: how wrong is a flat rate?

### Takeaway
A flat average cost per vehicle-hour overstates the cost of adding service on existing track by roughly one third to two thirds. It is about right for whole new lines. This matters more than the discount rate, because O&M is nearly half of annual cost in the DC and Bay Area $10B plans.

### Cited Findings
- Savage (1997), 22 US systems, 1985-91: the elasticity of short-run variable cost with respect to car-hours on a fixed network is **0.668**; the paper states returns to density of 1.50. Returns to system size are about constant (0.97-1.05). [V] — [author PDF](https://faculty.wcas.northwestern.edu/ipsavage/423.pdf)
- Adding load-factor effects raises density economies to 2.08. Returns vary: BART 2.08, Washington 1.61, San Diego 1.06, in the version including track maintenance. [V] — same, Table 7
- Track and structure maintenance rises only 33% when heavy-rail service doubles. [V] — same
- BART's own cost model (FY2025, about $1.06B): 37% varies with service, 36% is semi-flexible, 27% is fixed. Cutting service about 40% cut costs about 12%. [V; grand jury report using BART figures] — [Contra Costa Grand Jury 2608](https://contracosta.courts.ca.gov/system/files/general/report-2608-signed-cover.pdf)
- Automated ticketing and train control were associated with 27% lower variable cost in Savage's US sample. [V] — Savage. Unattended operation cut staffing 30-70% across 23 lines in operators' self-reports, with extra capital cost of 0-30%. [S] — [Cohen et al. poster](https://communityofmetros.org/wp-content/uploads/2015/02/Impacts-of-UTO-in-Metros-TRB-poster-Cohen-et-al-for-CN-website.pdf)
- Contrary: Winston and Maheshri estimate New York's marginal cost per passenger-mile at 1.45 times average, and about 0.96 elsewhere. That is per passenger-mile, not per vehicle-hour. [S] — [paper](https://vmaheshri.github.io/files/papers/rail%20transit.pdf)

### Inferences
- **The model's O&M result needs checking first [C].** From `outputs/*/evaluation/summary.csv`, the DC $10B plan adds **$628M/yr** O&M (+31% of the system) for 4% more trips and $74M user benefit. Bay Area $10B adds $701M/yr for $79M. Even with free construction the ratios would be 0.12 and 0.11. The plans simply run too much all-day, full-length service for the riders modeled.
- Effect of fixes on BCR [C]:

| Plan | Base | O&M x 0.67 | O&M x 0.30 (BART-type) | Capital halved | 3.1% rate |
|---|---|---|---|---|---|
| DC $10B | 0.055 | 0.064 | 0.081 | 0.074 | 0.072 |
| Bay Area $10B | 0.056 | 0.067 | 0.086 | 0.075 | 0.073 |
| San Diego light rail $2B | 0.271 | 0.312 | 0.375 | 0.388 | 0.373 |

  The x0.30 column applies a short-run figure from emergency cuts, so it is a lower limit on cost, not a long-run value.
- **Rankings may change.** A flat rate penalizes frequency on existing track against new construction. San Diego's $2B plan is mostly more trains on existing track, so its advantage over construction is probably *understated*. The same applies to DC and Bay Area designs that add services on existing lines.
- **Fix, feasible with NTD.** Cost = a x vehicle-hours + b x vehicle-miles + c x directional route-miles + d x stations (with underground stations separate). Fit on the NTD function-level expenses (vehicle operations, vehicle maintenance, facility maintenance, administration) across US heavy- and light-rail systems over several years, with agency effects. Scaling to the local agency's total keeps the baseline exact.
- **Also let headways, train length and off-peak service vary by line**, or at least match service to load. This is probably the largest controllable cost lever in the tool.
- Automation belongs as a scenario for fully separated new lines only.

### Gaps
- No recent (post-2000) US cost function per vehicle-hour was opened. Savage's data are 35 years old. Re-estimation on NTD is needed.

## 7. Accessibility and equity measurement

### Takeaway
The priority is to replace rail + walk access with full transit access (bus included) across departure times, then report the *change* by group. The 100,000-job threshold has no empirical basis; use several thresholds, including one relative to car access. Federal disparate-impact requirements were removed in June 2026, so equity metrics now rest on state law and local policy.

### Cited Findings

**Bus, time of day, competition, fares**
- Minneapolis light rail: low-wage job access rose sharply near stations **and** around bus stops with direct connections to rail, after bus routes were reworked to feed the line. A rail + walk measure would miss the second group. [S] — [Hiawatha study](https://www.researchgate.net/publication/46475774_Impact_of_Light_Rail_Implementation_on_Labor_Market_Accessibility_A_Transportation_Equity_Perspective)
- Time of day: in Chicago, low-income Black workers lost about 7,700 reachable jobs moving from peak to off-peak (95,400 to 87,700), against about 4,000 for Asian and white low-income workers. [S] — [JTLU](https://www.jtlu.org/index.php/jtlu/article/download/2229/1675)
- BART: ending service at 9 pm removed roughly 90% of late-evening job access, against 14% from lower frequency. [S] — [BART case study](https://www.sciencedirect.com/science/article/pii/S1077291X24000225)
- Competition: adjusting for rival workers strengthens the link between access and employment in Los Angeles. [S] — [Merlin and Hu type study](https://sciencedirect.com/science/article/abs/pii/S0966692317302405?via=ihub%3D). Simple cumulative counts and gravity measures did as well or better at explaining commuting in three Canadian cities. [S] — [JTLU](https://www.jtlu.org/index.php/jtlu/article/download/2832/1845)
- Switching from cumulative counts to a floating-catchment measure reversed the fairness ranking of transit and car in a 2026 study of urban services. [S] — [IET 2026](https://ietresearch.onlinelibrary.wiley.com/doi/10.1049/itr2.70165)
- Fares: time-only measures overstate reachable jobs. In Montreal the reduction from adding fares was *smaller* for disadvantaged areas. [V, abstract] — [El-Geneidy et al.](https://tram.mcgill.ca/Research/Publications/Cost_of_equity.pdf). A 2022 Rio study finds that equity conclusions shift with how fares are treated, as reported by a review. [S] — [review](https://doi.org/10.1080/01441647.2025.2601689)

**Sufficiency thresholds**
- Martens, Singer and Cohen-Zada (49 large US metros) set cutoffs as a share of **car-based** job access (1% and 10%), test levels up to 50%, and concede that the choice is partly arbitrary. About 11 million poor residents fall below the 1% bar. [S] — [preprint](https://www.academia.edu/83276068/Equity_in_accessibility_moving_from_disparity_to_insufficiency_analyses?f_ri=3767261); [APA summary](https://www.planning.org/blog/9260039/its-time-to-rethink-disparity-analyses-in-transportation/)
- A study cited there found that poor residents gained almost no earnings until transit access reached the top quartile of their metro. [S] — same preprint
- Evidence linking transit access to employment is mixed: positive for people without cars in San Francisco and Los Angeles, near zero for welfare recipients in six metros. [S] — [Detroit paper page](https://www.researchgate.net/publication/275320672_Equity_and_the_social_distribution_of_job_accessibility_in_Detroit)

**Displacement**
- National panel of US households: no detectable income difference in exit rates near new stations. [S] — [Delmelle and Nilsson 2020](https://doi.org/10.1177/0042098019836631). Some work finds that fewer poor households move *in*. [S] — [2021 paper](https://par.nsf.gov/servlets/purl/10296359)
- A review reports more null than positive findings on transit-oriented development causing gentrification. Other studies do find it. [S] — [ETH paper](https://www.research-collection.ethz.ch/server/api/core/bitstreams/545e6067-458c-4b3e-a079-d10299ea4c3a/content)

**Title VI**
- DOT removed disparate-impact liability from its Title VI regulations, effective **11 June 2026** (91 FR 35424). The preamble lists FTA Circular 4702.1B's facility-siting, service and fare equity analyses among the disparate-impact-related submissions affected. [V] — [final rule](https://www.govinfo.gov/content/pkg/FR-2026-06-11/pdf/2026-11790.pdf)
- The circular itself was reportedly still posted unchanged in late September 2026. [S; consultant page] — [Ariana Nexus](https://ariananexus.com/capabilities/title-vi-language-access-plan-consulting-for-state-and-local-agencies-after-executive-order-14224). State civil-rights law may still apply. [S] — [analysis](https://mainstreetindependent.com/analyses/2026-07-24-dot-eliminates-title-vi-disparate-impact-rule-ending-enforcement-tool-that-block)

**Distributional weights**
- The 2023 A-4 allowed optional weights, with an income elasticity of 1.4 relative to US median income, beside unweighted results. [S] — [OMB response document](https://bidenwhitehouse.archives.gov/wp-content/uploads/2023/11/CircularA-4Explanation.pdf). It was rescinded in February 2025. [V] — [TSE WP 1773](https://www.tse-fr.eu/sites/default/files/TSE/documents/doc/document/wp_tse_1773.pdf)
- The White House reported in June 2025 that no final rule had relied on such weights. [S] — [CEA](https://www.whitehouse.gov/wp-content/uploads/2025/03/The-Economic-Benefits-of-Current-Deregulatory-Efforts.pdf)
- A single national value of time already gives low-income riders more weight than market values would. The 2023 A-4 therefore said not to weight benefits valued with a common unit value. The TSE authors argue that only a *partial* further weight is justified in most cases. [V] — [TSE WP 1773](https://www.tse-fr.eu/sites/default/files/TSE/documents/doc/document/wp_tse_1773.pdf)
- The restored A-94 (1992) has a section on incidence and distributional effects. Reporting who gains is consistent with current rules. [V] — [A-94](https://www.whitehouse.gov/wp-content/uploads/2025/12/a094.pdf)

**Data**
- Spatial Access of America (2025): about 600 access metrics for block groups in the 50 largest metros, including competition-adjusted ones. Job counts come from LODES; other destinations use SafeGraph. License unverified. [S] — [Scientific Data](https://www.nature.com/articles/s41597-025-05440-8); [Figshare](https://springernature.figshare.com/articles/dataset/Spatial_Access_of_America_Multiple_indicators_of_accessibility_to_opportunities/28330463)
- Access Across America transit files: older years are under CC BY 3.0 and 2018 was the newest transit dataset found. Useful as an outside check on a bus + rail baseline. [S] — [2018](https://earthworks.stanford.edu/catalog/a184c5bc-6a7a-41d0-a88e-f5e33a1396de); [2015](https://geodata.lib.berkeley.edu/catalog/24f8bb36-750a-4b3d-b188-975bae8f63d6)

### Inferences
- **Omitting buses can change conclusions, not only levels.** (a) Baseline access is understated, most of all in bus-served, lower-income areas. So the drop in "below 100,000 jobs" (DC low-income 26.3% to 16.7% at $50B) counts people who may already pass by bus. (b) Gains via bus feeders are missed. The net sign by group is an empirical question that the repository can answer.
- The Palma ratios in the model (21.8-35.4) are so high because many zones have near-zero rail + walk access. Adding a station in a near-zero area moves the ratio a lot. With bus included, the Palma values and rankings could differ. Do not publish the San Diego finding that light rail "raises inequality" as robust until this is rerun.
- The FTA-style x2 weight for transit-dependent riders is an equity weight too. Show results unweighted beside it.
- **Recommended equity panel, in order**
  1. Bus + rail + walk access from GTFS (r5r or r5py), median and 85th percentile over a two-hour window, at AM peak, midday, 9 pm and Sunday.
  2. Change in access and in *user benefit in minutes* by income, race and car ownership. Minutes avoid the value-of-time weighting argument.
  3. Sufficiency at several levels: 1%, 10% and 25% of car access, plus the metro's 75th percentile. Report as a curve, not one number.
  4. Low-wage jobs for low-income workers (LODES has wage bands), then a competition-adjusted version as a sensitivity.
  5. Fare-constrained access where fares differ by distance (WMATA, BART); flat-fare systems matter less.
  6. A displacement *exposure* flag: low-income renters within 800 m of new stations. Do not forecast displacement; the evidence does not support a rate.
- Weighted BCR should stay an optional sensitivity. Apply partial weights only, show unweighted first, and include who **pays**, because regional sales taxes are regressive (general knowledge; not sourced here).

### Gaps
- No study was found that quantifies how rail-only access measures bias equity findings for a new US line. This is a small, publishable test that the repository could run.
- No validated absolute job threshold exists in the sources found.
- FTA's plans for Circular 4702.1B after September 2026, and any litigation, are unknown.

## 8. Uncertainty and decisions for long-lived infrastructure

### Takeaway
Present plans as ranges across named futures and choose those that do acceptably in most of them. US planning agencies have free tools and guides for this, and they work with an existing model.

### Cited Findings
- FHWA's exploratory modeling tool (TMIP-EMAT) supports both probabilistic risk analysis and exploratory analysis around an existing travel model. [S] — [desk reference](https://rosap.ntl.bts.gov/view/dot/58168/dot_58168_DS1.pdf)
- A US guide for metropolitan planning organizations describes layering deep-uncertainty methods on current demand models and includes a post-COVID transit case. [S] — [guide](https://rosap.ntl.bts.gov/view/dot/64646/dot_64646_DS1.pdf)
- Boston scoped a transit use (North Shore Busway) pairing the tool with its regional model in 2022. [S] — [work program](https://www.ctps.org/data/calendar/pdfs/2022/MPO_0217_Work_Program_North_Shore_Busway_Study.pdf)
- A-94 (current text) requires showing sensitivity of net present value to other discount rates and assumptions, and has a section on characterizing uncertainty. [V] — [A-94](https://www.whitehouse.gov/wp-content/uploads/2025/12/a094.pdf)
- USDOT tells applicants to stop growing volumes after the last year with a reliable forecast, because long predictions lose reliability. [V] — [USDOT guidance](https://connect.ncdot.gov/resources/BIP2026-Div04/Documents/Benefit%20Cost%20Analysis%20Guidance%202026%20Update%20(Final).pdf)

### Inferences
- The model's "90% CI" covers only the choice coefficients. DC's 438k (419-456k) looks precise beside a structural error of 4-14x on new lines. Rename it "coefficient uncertainty" or add structural scenarios to it.
- The repository already shows the right kind of scenario: the FY2019 ridership scale moves every gain +39%.
- **Minimum design:** about 1,000 Latin-hypercube draws over ridership recovery, κ, cost (shared + class effects), alignment class, O&M elasticity, decongestion value ($0.15 per vehicle-mile up to Anderson), discount rate, opening delay, and regional growth. Report for each plan:
  - the probability that it beats the next-best plan;
  - regret (the worst shortfall against the best plan in each future);
  - the conditions under which its BCR passes 1, for example "only if riders exceed 4x modeled **and** O&M per added hour is under 70% of average".
- Use common random draws for all plans, so that comparisons are sharper than levels.
- One-at-a-time sensitivity cannot find combinations. Every current case is one at a time.
- Phasing has option value: build the segment that pays in most futures, protect right-of-way for the rest. The greedy phasing curve is a good base, but it needs build times.
- Label outputs: "Screening level. Good for comparing plans in one region. Not a forecast, a fundability test or a cost estimate."

### Gaps
- No US transit agency example with published results from these methods after the pandemic was found.

## 9. Recommended work order

### Takeaway
Fix accounting and O&M first (days, high impact), then costs and bus access (weeks, public data), then external benefits as bounded sensitivities.

### Cited Findings
- Sources for each item are in the sections above. This section adds no new facts.

### Inferences

| Order | Change | Why | Effort | Evidence strength |
|---|---|---|---|---|
| 1 | Break out O&M against capital in every result; show NPV; add an O&M-elasticity parameter (1.0 for new track, about 0.67 for added service on existing track) | O&M alone exceeds benefits in DC and the Bay Area | Small | Strong direction, dated number |
| 2 | Fit service to load (headway, train length, off-peak) | Largest controllable cost | Medium | Model logic |
| 3 | Add construction period, fare revenue, and dated appraisal profiles (7 / 3.1 / 2%) | Standard accounting; biases run in both directions | Small | Strong |
| 4 | Pooled hierarchical cost model with station term; sigma about 0.6; shared agency effect; alignment-class probabilities | Corrects free stations and false precision | Medium | Pilot done here; needs FTA data |
| 5 | FTA database for light rail by category | Removes the heavy-rail loan | Medium | Good (27+ light-rail projects) |
| 6 | Bus + rail access across times of day; threshold curves | Can change equity conclusions | Medium | Good |
| 7 | Decongestion as a low/high band; USDOT value low, corridor-limited Anderson value high | The only external benefit that can flip a result | Small-medium | Strong that it exists, weak on size |
| 8 | Agglomeration with UK 0.043 elasticity as a sensitivity outside the headline BCR | +10-25% | Small | Moderate; not US-approved |
| 9 | Scenario ensemble with regret | Replaces one-at-a-time tests | Medium | Accepted practice |
| Skip for now | Geology/utility cost coefficients, land-value benefits, option value, displacement forecasts, CO2 in the headline | Weak predictive evidence, double counting, or against current federal guidance | — | — |

### Gaps
- Items 1, 3, 4 and 7 were tested only by arithmetic on published outputs, with designs held fixed. Re-optimizing with corrected O&M and station costs could change which lines are chosen. Nobody has tested that yet.
