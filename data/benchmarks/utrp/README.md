# UTRP benchmark instances

Standard instances for the urban transit routing problem, used to check that
remetro's optimizers are competitive with published methods
(`remetro benchmark`, `src/remetro/benchmarks/utrp.py`).

| Instance | Nodes | Links | Routes | Stops per route | Total demand | Source |
|---|---|---|---|---|---|---|
| mandl | 15 | 21 | 6 | 2–8 | 15,570 | Mandl (1980) |
| mumford0 | 30 | 90 | 12 | 2–15 | 342,160 | Mumford (2013) |
| mumford1 | 70 | 210 | 15 | 10–30 | 1,926,170 | Mumford (2013) |
| mumford2 | 110 | 385 | 56 | 10–22 | 4,847,900 | Mumford (2013) |
| mumford3 | 127 | 425 | 60 | 12–25 | 6,394,950 | Mumford (2013) |

Route counts and length limits are those of Mumford (2013). They were checked against
the evaluation configuration of Holliday et al.'s open-source code
(github.com/AHolliday/transit_learning, `cfg/eval/*.yaml`).

**Files.** For each instance, `nodes.txt`, `links.txt` (travel time in minutes, both
directions) and `demand.txt` (trips per OD pair). They come from the MIT-licensed
mirror at github.com/RenatoArbex/TransitNetworkDesign (`LICENSE_instances_mirror.txt`).
The original archive is Mumford's CEC 2013 supplement,
users.cs.cf.ac.uk/C.L.Mumford/Research Topics/UTRP/CEC2013Supp.zip.
`mandl/literature_solutions.txt` collects published Mandl route sets (same mirror).

**Objective.** Passenger cost C_p = Σ d_ij (in-vehicle time_ij + 5 min × transfers_ij)
/ Σ d_ij, with paths chosen to minimize that cost. A route set is feasible if it has
exactly the given number of routes, each a simple path within the length limits, and
every OD pair is connected. Operator cost C_o = Σ over routes of route travel time.

**Best-known values** (lower is better; means over 10 seeds), as tabulated by Holliday,
El-Geneidy & Dudek (2025), *Transportmetrica B* 13(1),
doi:10.1080/21680566.2025.2561863:

| Instance | Best C_p (C_o) | Method |
|---|---|---|
| mandl | 10.18 (212) | Ahmed, Mumford & Kheiri (2019) |
| mumford0 | 14.09 (722) | Ahmed et al. (2019) |
| mumford1 | 21.69 (1956) | Ahmed et al. (2019) |
| mumford2 | 25.19 (5257) | Ahmed et al. (2019) |
| mumford3 | 27.96 (6127) | Holliday et al. (2025), NEA |

Holliday (2025) notes that the Ahmed et al. (2019) values could not be reproduced. The
published methods also use far larger evaluation budgets than remetro's comparison
(often 10⁵–10⁶ evaluations).
