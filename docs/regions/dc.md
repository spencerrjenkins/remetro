# Case study: Washington, DC (Metrorail)

Config: [configs/dc.yaml](../../configs/dc.yaml). Region data:
`data/reference/dc/`, `data/processed/dc/`, `outputs/dc/`. The paper (`paper/`) reports
this case study.

**Question.** Which rapid-transit lines would add the most value to the Washington
region per dollar, and how does a network designed from scratch compare with today's
Metrorail?

## Region definition

| Item | Value |
|---|---|
| Design area (new lines may be built) | District of Columbia; Montgomery and Prince George's (MD); Arlington, Fairfax, Loudoun counties and the cities of Alexandria, Fairfax and Falls Church (VA) |
| Commute shed (trips only) | Anne Arundel, Calvert, Charles, Frederick, Howard (MD); Prince William, Stafford, Manassas city, Manassas Park city (VA) |
| Existing network (`wmata`) | WMATA Metrorail, 98 stations, 6 lines (GTFS route type 1) |
| Committed network (`wmata_purple`) | Metrorail + the Purple Line (MDOT, light rail, 21 stations, opening 2027), built from MDOT's station and alignment layers (`data/reference/dc/legacy/`) |
| ACS rail category | B08301 line 12 (subway or elevated rail) only; MARC and VRE riders (line 13) are outside the network |
| Ridership target | 438,000 average weekday entries (WMATA FY2025); FY2019 (610,000) in the sensitivity analysis |
| Out-of-sample data | WMATA ridership-portal station entries (snapshot 2026-12-10); WMATA PlanItMetro OD, October 2015 (Internet Archive) |

The commute shed was set by judgment in the original study. The commute-shed rule
added later (`remetro commute-shed`: every county sending at least 10% and at least
5,000 of its resident workers into the design area) keeps all nine counties but would
add about ten more, including Baltimore City. Baltimore has its own subway and light
rail, so the rule ring would bring riders of an out-of-network system into the
estimation sample. That is the problem the Bay Area case study ran into
(see [bayarea.md](bayarea.md) §4). The Washington ring is left as published.

Two region-specific inputs exist only here:

- **Worksite supplement.** LODES omits uniformed military and the legislative branch.
  These are large employers near Metrorail (the Pentagon, Capitol Hill, the Navy Yard),
  so a sourced supplement adds 102,000 jobs (`federal_worksites_supplement.csv`,
  `LODES_FEDERAL_COVERAGE.md`).
- **Legacy v1 layers.** The Purple Line alignment, the neighborhood gazetteers used for
  station naming, and other v1 open-data layers whose endpoints no longer exist are kept
  in `data/reference/dc/legacy/` with their original source manifest.

Three method parameters are pinned to the values the published results used, where the
generic rule would give something else:

- `candidates.max_edge_km: 6.0`. The rule (the longest existing station-to-station hop)
  would give 8.8 km.
- `access.feeder_max_km: 40`. The profile rule also selects 40 km here.
- `cost.water_alignment: as_classified`. The method default (`tunnel`) prices every
  water km as tunnel plus the premium. Washington's expansions cross only 0.6–1.3 km of
  new water, so the default would add $0.34–0.47B (1–3%) to their capital costs, and
  $0.88B (1%) to the greenfield design's.

## Results

| Network | Capital cost (P50) | User benefit | Added benefit | Weekday trips | User-benefit BCR |
|---|---|---|---|---|---|
| Metrorail today | $101B (replacement) | $1,658M/yr | — | 438k | — |
| + Purple Line (committed, 2027) | sunk | $1,663M/yr | +$5M/yr | 440k | n/a |
| Expansion, $10B budget | +$10.0B | $1,738M/yr | +$75M/yr | 459k | 0.059 |
| Expansion, $25B budget | +$23.5B | $1,780M/yr | +$117M/yr | 470k | 0.047 |
| Expansion, $50B budget | +$47.1B | $1,815M/yr | +$152M/yr | 481k | 0.034 |
| Greenfield redesign | $101B (replacement) | $1,771M/yr | +$113M/yr vs. Metrorail | 464k | dominates |

- **A network designed from scratch would serve the region better than Metrorail.** At
  Metrorail's replacement cost, it yields 6.8% more user benefit and costs $114M/yr
  less to operate. The advantage is 5–11% across the 16 sensitivity cases. None of them
  lets riders board whichever suitable line comes first (line pooling). With that, the
  lead falls to 3.6%; the redesign was not re-optimized for it.
- **Expansion rankings are more reliable than their benefit levels.** Design
  rankings hold under every plausible assumption change (Spearman ρ ≥ 0.96). The BCRs
  above count rider time savings only, and ridership error can run in either direction.
  The model gives the Purple Line about 7% of MTA's ridership forecast, because it
  under-represents transfers and has no bus alternative. It over-predicts outer
  extensions: 1.6 times the observed riders on the Silver Line's second phase. Do not
  read the BCRs as "expansion does not pay" ([VALIDATION.md](../VALIDATION.md) §7–8).
- **Search.** The design found at $50B when the search aims for trips adds slightly more
  benefit (+$156M a year) than the one found when it aims for benefit (+$152M). A design
  from the search before the train-cost correction still fits the budget at corrected costs
  ($49.0B) and adds $160M. So the $50B search is not fully converged, and its added benefit
  is at least $8M a year short of the best possible in the model.
- **Equity.** The $50B expansion cuts the share of residents who can reach fewer than
  100,000 jobs within 45 minutes from 35.9% to 27.3% (low-income residents: 26.3% to
  19.1%). Access here is by rail, reached on foot or by a bus or car
  feeder at 25 km/h that the model gives everyone, or by walking alone. Bus-only trips are
  not counted. If people could only walk to stations, the share today would
  be 72.7%, so the levels depend on that assumption.

Validation, sensitivity and the limits of these results: [VALIDATION.md](../VALIDATION.md)
and [SCIENTIFIC_ASSESSMENT.md](../SCIENTIFIC_ASSESSMENT.md).

## Reproducing

```bash
make all REGION=dc         # or: remetro <stage> --region dc
```

Re-running the generalized pipeline on this config reproduces the published processed
data exactly. Zones, OD, tract modes, the universe of candidate stations and edges, the
access tables, the alignment classifier and the station names are byte-identical; the
networks, segment table and run-time fit differ only by added fields
([TRANSFERABILITY.md](../TRANSFERABILITY.md) §2).
