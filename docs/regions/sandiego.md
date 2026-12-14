# Case study: San Diego County

Config: [configs/sandiego.yaml](../../configs/sandiego.yaml). Region data:
`data/reference/sandiego/`, `data/processed/sandiego/`, `outputs/sandiego/`.

San Diego is the third region and the first smaller one. The question is what it could get
by expanding its light rail, by building a heavy-rail metro, or both.

**In short**

- Every design of $5B or more builds the same thing: a north–south line inland of the
  existing Blue Line, joining Chula Vista and National City to Mission Valley, Kearny Mesa
  or Sorrento Mesa. SANDAG's Purple Line concept serves the same corridor.
- For the same $10B, light rail beats a metro: +$154M a year for riders against +$106M.
  It does so in all 13 sensitivity cases.
- **The size of the gains cannot be trusted.** The model fits San Diego far worse than
  Washington or the Bay Area (§3). It gives a Purple Line-like corridor about three times
  the ridership SANDAG forecasts (§6). Use the results to compare plans with each other.

## 1. Region definition

| Item | Value |
|---|---|
| Design area | San Diego County |
| Commute shed (by rule) | Imperial County: 10.2% and 6,864 of its resident workers commute in. Riverside (7.2%) and Orange (3.3%) fall below the 10% rule |
| Zones | 2,172 block groups (2,058 in the design area) |
| Demand | LODES8: 1.15 M commuters in 477,457 block-group pairs. 0.6% of design-area jobs are held by ring residents |
| Candidate universe | 340 stations (87 existing + 253 candidates), 702 edges |

**Existing network** (`sdrail`)

| System | Mode | Stations | Lines | Peak headway |
|---|---|---|---|---|
| MTS Trolley | light rail | 64 | Blue, Orange, Green, Copper | Blue 7.5 min, others 15 |
| NCTD SPRINTER | hybrid rail (diesel light rail) | 15 | 1 | 30 min |
| NCTD COASTER | commuter rail | 8 | 1 | 60 min |
| **Total** | | **87** | **6**, 203 route-km | |

The heritage Silver Line and Amtrak are left out.

## 2. Region-specific inputs

| Item | Value and source |
|---|---|
| ACS rail categories | 14 (light rail), 13 (commuter rail) and 12 (subway or elevated). The county has no subway, so the 1,395 workers who answer 12 are taken to be Trolley riders |
| Ridership target | 136,733 average weekday boardings, FY2025: Trolley 128,083, SPRINTER 5,892, COASTER 2,758. Transfers count twice, so this is an upper bound on trips. The sensitivity case uses the FY2019 sum (127,378) |
| Light-rail cost per km (P50, 2025 $) | at grade $143.5M; elevated $323.6M; tunnel $726.2M. The elevated figure is borrowed from heavy rail. Mid-Coast Trolley (opened 2021) cost about $154M per km in 2025 dollars, with about 4 of its 11 miles elevated |
| Track capacity | 24 trains/h per direction (no published limit) |
| Train capacity | light rail 360 (3 cars × 120); metro 460 (4 cars × 115) |
| Alignment | Light rail may run at grade in arterial medians, which the rule treats like a rail or freeway corridor |

**Two technologies.** Light rail is the design mode, because San Diego has it. The metro is
an alternative. San Diego has no metro to fit one to, so its run times and alignment rule
are borrowed from BART. Two rules follow from the technologies being different:

- a metro cannot use Trolley track, so it pays for every km it runs on;
- a new light-rail line can share Trolley track for free, up to the track capacity.

New lines run as straight segments between candidate stations. They are not surveyed routes.

## 3. Model checks

| Check | San Diego | Washington | Bay Area |
|---|---|---|---|
| Share of commuters using rail | 0.6% | 4.8% | 3.9% |
| Choice model, weighted R² in sample | 0.27 | 0.65 | 0.49 |
| Choice model, weighted R² held out | 0.20 (spatial blocks) | 0.46 (counties) | 0.34 (counties) |
| Station counts, Pearson r | **0.29** (86 stations) | 0.78 | 0.85 |
| Station counts, median error | 72% | 36% | 56% |
| Weekday trips per modeled commuter (κ) | **19.4** | 3.0 | 2.7 |
| Run-time model, design mode R² | 0.61 | 0.88 | 0.62 |
| Alignment rule, CV accuracy | 0.78 | 0.77 | 0.65 |

By system, station correlation is 0.14 for the Trolley (64 stations), 0.52 for SPRINTER (15)
and −0.08 for COASTER (8). COASTER gets 13,600 modeled boardings against 2,800 observed.

**Why it fits badly**

- **Few people commute by rail here.** The model is fitted to commuting, and finds about
  7,060 rail commuters. Observed ridership is 137,000, so κ multiplies each by 19.4. Most
  Trolley riders are not commuters in this data, yet the model places all of them where
  commuters would be. New lines inherit the same multiplier.
- **The border.** LODES has no workers who live in Mexico. San Ysidro has about 13,500
  weekday boardings, the most of any station, and most are people who cross on foot. It is
  excluded from the station check. Its riders are still in the ridership target, so the
  model spreads them over other stations.
- **The military.** LODES omits uniformed personnel: about 109,000 at the county's bases.
  No source says how many commute from off base, so nothing was added. Naval Base San
  Diego (27,000 uniformed) is next to the Blue Line; Naval Base Coronado has no rail.
- **A coefficient with the wrong sign.** The free estimate said that denser job centers
  attract *fewer* rail commuters. That would steer lines away from jobs, so the effect is
  held at zero (the sign rule, [METHODS.md](../METHODS.md)). The rule changes nothing in the
  other two regions.

## 4. No committed project

The committed network is the same as today's. No new line or station in the county is both
funded and under construction (evidence: `committed_projects_research.yaml`). The COASTER
platform at the Convention Center is left out for the same reason. The proposals in
SANDAG's plan are in `planning_context.md` and are used only for comparison (§6).

## 5. Results

| Network | Capital cost (P50) | Added user benefit | Weekday trips (90% range, choice coefficients only) | User-benefit BCR |
|---|---|---|---|---|
| San Diego rail today | $45B (replacement) | — ($181M/yr in total) | 137k (121–152k) | — |
| Light rail, $2B budget | +$2.0B | +$45M/yr | 170k (150–190k) | 0.21 |
| Light rail, $5B | +$5.0B | +$66M/yr | 185k (162–211k) | 0.13 |
| Light rail, $10B | +$9.7B | +$138M/yr | 237k (197–271k) | 0.17 |
| Metro, $10B | +$9.6B | +$106M/yr | 214k (183–241k) | 0.13 |
| Metro, $20B | +$19.7B | +$186M/yr | 274k (227–307k) | 0.11 |
| Greenfield (light rail) | $44B (replacement) | +$253M/yr | 321k (251–374k) | 3.7 |

The 90% ranges cover uncertainty in the estimated choice coefficients only. They do not
cover the weak fit in §3 or the model's structure, so the true uncertainty is much wider.

**The designs**

- **Light rail, $2B** adds only 7 km of new track. It mostly runs a train every 6 minutes
  on existing Trolley track, on a new El Cajon–SDSU–Mission Valley–UC San Diego service,
  with a short service between southeast San Diego and Lemon Grove every 10 minutes. It has
  the highest benefit–cost ratio of any expansion, and its lesson is about frequency: the
  Orange and Green lines run every 15 minutes today.
- **Light rail, $5B** follows the same idea. It builds 15 km of new track in short links and
  adds three services, mostly over existing track: San Ysidro–downtown and
  Spring Street–SDSU–Old Town every 4 minutes, and Lemon Grove–downtown–UC San Diego
  (Nobel Drive) every 6 minutes.
- **Light rail, $10B** builds 34 km, nearly all of it on a line from Chula Vista through
  National City, southeast San Diego and SDSU to Kearny Mesa, every 4 minutes. It also runs
  more frequent trains between the border area (Beyer Blvd) and downtown.
- **Metro, $10B** follows nearly the same inland corridor from Chula Vista to Kearny Mesa
  (27 km). **Metro, $20B** adds branches to Sorrento Mesa and farther into Chula Vista.

**Light rail or metro?** At $10B light rail gives riders about 30% more. It can use track
that exists, and a metro here starts with no network to connect into except by transfer.
Capacity is the argument on the other side. At its busiest point the $10B light-rail line
is loaded to 1.6 times its planning capacity, because the model does not limit crowding.
That rests on ridership that is probably several times too high.

**Equity.** Today 63% of residents can reach fewer than 100,000 jobs within 45 minutes.
That falls to 57% with light rail at $10B, 59% with a metro at $10B and 52% with one at
$20B. Access is by rail, reached on foot or by a bus or car feeder at 25 km/h that the model
gives everyone, or by walking alone. Bus-only trips are not counted. The levels depend on
that assumption.

**Robustness.** Across 13 one-at-a-time sensitivity cases:

| Design | Added user benefit, range |
|---|---|
| Light rail $2B | $34–48M/yr |
| Light rail $5B | $52–73M/yr |
| Light rail $10B | $85–160M/yr |
| Metro $10B | $60–124M/yr |
| Metro $20B | $115–208M/yr |

Every gain stays positive, and the ranking barely moves (Spearman ρ ≥ 0.97). Light rail
beats the metro at $10B in every case. These cases test assumptions inside the model. They
cannot test whether a commuting model suits San Diego at all.

**Search.** Runs from different seeds end further apart than in a converged search:

- The best $2B design ($225M/yr in total benefit) beats the *median* $5B run of four of the
  seven algorithms. The $5B plan is likely well short of the best possible, so its low
  benefit–cost ratio should not be read as "the next $3B buys little".
- The searches that aim for riders instead of value found designs with *fewer* riders in
  every scenario except the $10B metro, where they found the same design. They get 6 seeds
  and one algorithm, against 12 seeds and seven algorithms.

## 6. Against SANDAG's plans

| | This model | SANDAG Purple Line study (Dec 2024) |
|---|---|---|
| Corridor | Chula Vista – SDSU – Kearny Mesa, 27 km metro | National City – Sorrento Mesa, about 35 km, fully grade-separated |
| Weekday riders on the line | 83,000 | 25,700–29,100 (2029) |
| Cost per km | about $360M | $585–770M |

- **Where to build: they agree from $10B up.** The model was not shown SANDAG's plans. Its
  $10B light-rail plan and both metro plans choose the corridor through southeast San
  Diego and City Heights or SDSU, which SANDAG also found to have the strongest demand.
- **How much it is worth: they do not.** The model's line has about three times the riders
  at roughly 50–60% of the price per km. If SANDAG is right on both, the value for money
  would be far below the BCRs in §5. The model's $10B light-rail line on this
  corridor carries even more (99,000).
- **Kearny Mesa and Sorrento Mesa** are served by the larger designs. SANDAG's adopted 2025
  Regional Plan has no funded rail there and uses Rapid bus instead.
- **The airport** is not served by any expansion. Every SANDAG airport concept is
  justified by air travelers, whom a commuting model does not contain. This is no
  evidence against the project.
- **The adopted plan** puts Purple Line light rail (Mission Valley to the border, $11.3B in
  2024 dollars) in its 2050 phase, and runs all three main Trolley lines every 7.5 minutes
  by 2035. The $2B design points the same way as that second item.

## 7. What would make this usable for decisions

1. Trips for all purposes, not only commuting (a household travel survey or SANDAG's
   activity-based model).
2. Cross-border riders as an outside source of trips at San Ysidro.
3. Military commuters by base, net of those living on base or aboard ship.
4. A separate scale factor for each system, so that COASTER is not over-predicted.

## 8. Reproducing

```bash
make all REGION=sandiego      # the optimization took about 1 h 45 min (6 workers on 8 cores)
```
