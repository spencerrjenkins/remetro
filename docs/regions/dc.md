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
  water km as tunnel plus the premium. Washington's designs cross only 0.6–1.6 km of
  water, so the default would add $0.35–0.88B (1–4%) to their capital costs.

## Results

| Network | Capital cost (P50) | User benefit | Added benefit | Weekday trips | User-benefit BCR |
|---|---|---|---|---|---|
| Metrorail today | $101B (replacement) | $1,658M/yr | — | 438k | — |
| + Purple Line (committed, 2027) | sunk | $1,663M/yr | +$5M/yr | 440k | n/a |
| Expansion, $10B budget | +$10.0B | $1,737M/yr | +$74M/yr | 458k | 0.055 |
| Expansion, $25B budget | +$25.0B | $1,781M/yr | +$118M/yr | 469k | 0.050 |
| Expansion, $50B budget | +$48.7B | $1,823M/yr | +$160M/yr | 482k | 0.035 |
| Greenfield redesign | $101B (replacement) | $1,771M/yr | +$113M/yr vs. Metrorail | 464k | dominates |

- **A network designed from scratch would serve the region better than Metrorail.** At
  Metrorail's replacement cost, it yields 6.8% more user benefit and costs $114M/yr
  less to operate. The advantage holds (5–11%) in all 16 sensitivity cases.
- **Expansion rankings are robust; their benefit levels are lower bounds.** Design
  rankings hold under every plausible assumption change (Spearman ρ ≥ 0.96). The BCRs
  above count rider time savings only. The model also undervalues new lines: it gives
  the Purple Line about 7% of MTA's ridership forecast, because it under-represents
  transfers and has no bus alternative. Do not read them as "expansion does not pay"
  ([VALIDATION.md](../VALIDATION.md) §7–8).
- **Equity.** The $50B expansion cuts the share of residents who can reach fewer than
  100,000 jobs within 45 minutes from 35.9% to 24.1% (low-income residents: 26.3% to
  16.7%).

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
