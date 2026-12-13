# Progress: fixing the train-cost bug and correct the published wording

## The job

`remetro` designs and appraises rail networks for Washington (`dc`), the Bay Area (`bayarea`) and San Diego (`sandiego`). A Python model in `src/remetro` writes results to `outputs/<region>/`, and a static web app in `web/` reads an exported copy. A research review found two problems that can be fixed without rebuilding the model:

1. **New trains are under-costed.** The search spent money it did not have, so most published expansion plans exceed their budgets once costed correctly.
2. **Some published wording claims more than the evidence supports**, above all that benefits are "lower bounds".

**Done means:** the fix and its tests are in, the affected searches have been re-run, every published table matches the new outputs, and the wording below is corrected.

**Not part of this job:** the station-access model, line pooling, waiting times, the scale factor κ, better search starting points, and the app features. They are in `reports/Rail model limits and improvements.md`. Mixing them in would make it impossible to say what the cost fix changed.

## State of the repository

- **Nothing in this job has been applied to the repo.** The patch below was tested only in a throwaway copy.
- **Uncommitted, finished work from 12 December:** the WMATA key field was removed. It touches `configs/dc.yaml`, `web/public/data/dc/meta.json`, `web/src/live.ts`, `web/src/trains.ts`, `README.md`, `docs/DATA.md` and `CHANGELOG.md`. Keep those edits. Committing them first makes this job's diff easier to read.
- **Untracked:** `reports/` and `research_notes/`. The report links to the notes, so commit them together.
- **Commands:** `.venv/bin/python -m remetro <stage> --region <dc|bayarea|sandiego>`; `.venv/bin/python -m pytest -q`; `.venv/bin/ruff check src tests`. In `web/`: `npx tsc --noEmit`, `npx vitest run`, `npm run build`.
- `ruff format --check` already fails on 4 files. That is not caused by this work, and CI runs only `ruff check`.

## Part 1: the train-cost bug

### What is wrong

In `src/remetro/cost.py`, `_fleet_capex` (line 266) prices the trains for the **whole** network, then multiplies by `_new_line_fraction` (line 298). That fraction is the new lines' share of **running time**. It ignores how often each line runs, so a new line every 4 minutes added to a network of 15-minute lines is charged far too little.

`docs/METHODS.md` §6 already describes the right rule: each line needs ⌈cycle time × 1.10 / headway⌉ trains, and existing trains are free in expansion scenarios. **The code is wrong, not the documentation.**

Example: one new San Diego light-rail line every 4 minutes needs 13 trains ($276M). The code charges $124M. Because frequency looks cheap, the search favors it: nearly every new San Diego light-rail line runs at the 4-minute minimum.

### What it changes

Same designs, correct train costs. I recomputed these with the patch below; the old values match the published files exactly.

| Design | Trains, $M | Total capital, $M | Against budget | BCR |
|---|---|---|---|---|
| San Diego $2B | 521 → 935 | 1,975 → 2,389 | **+19.5%** | 0.271 → 0.240 |
| San Diego $5B | 353 → 680 | 4,916 → 5,243 | +4.9% | 0.180 → 0.170 |
| San Diego $10B light rail | 609 → 1,062 | 9,999 → 10,453 | +4.5% | 0.186 → 0.179 |
| Bay Area $10B | 1,362 → 2,513 | 9,868 → 11,019 | **+10.2%** | 0.056 → 0.053 |
| Bay Area $25B | 1,408 → 2,365 | 24,919 → 25,877 | +3.5% | 0.038 → 0.037 |
| Bay Area $50B | 2,593 → 4,472 | 49,999 → 51,878 | +3.8% | 0.027 → 0.027 |
| Washington $10B | 1,326 → 1,546 | 9,986 → 10,206 | +2.1% | 0.055 → 0.054 |
| Washington $25B | 1,172 → 1,378 | 24,959 → 25,165 | +0.7% | 0.050 → 0.050 |
| Washington $50B | 2,240 → 2,621 | 48,657 → 49,038 | −1.9% (fits) | 0.035 → 0.035 |

**Must not change:** San Diego's metro plans ($9,605M and $19,746M), every `greenfield` design, every existing network, and the committed networks (which cost $0). Ridership, user benefit and operating cost of a given design do not change either. Only capital cost does.

### The patch

It does three things:

- **Costs each new line's own trains at its own headway.** One method, `purchased_trains`, replaces `_new_line_fraction`. The search, the evaluation, the sensitivity runs and the cost simulation all call `_fleet_capex`, so they all pick it up.
- **Fixes a crash when resuming a partial search.** `_save` in `optimize/experiment.py` fails when old cached runs and new runs are mixed. I reproduced it. Part 2 needs this.
- **Adds a test for each.** The fleet test fails on the old code (115.2 instead of 198.0).

To apply it, run this from the repo root:

```bash
awk '/^```diff$/{f=1;next} /^```$/{f=0} f' "reports/Train cost and wording handoff.md" > /tmp/fleet.patch
git apply --check /tmp/fleet.patch && git apply /tmp/fleet.patch
```

```diff
--- a/src/remetro/cost.py
+++ b/src/remetro/cost.py
@@ -235,18 +235,36 @@
         dm = self.U.cfg.design.get("mode", "heavy_rail")
         m = getattr(net, "modes", None) or []
         return list(m) if len(m) == len(net.lines) else [dm] * len(net.lines)
+
+    @staticmethod
+    def _cycle_min(seg) -> float:
+        """Round-trip running time with 10% terminal recovery (min)."""
+        return 2 * float(np.sum(seg)) * 1.10
+
+    @classmethod
+    def _peak_trains(cls, seg, headway_min: float) -> int:
+        return int(np.ceil(cls._cycle_min(seg) / headway_min))
+
+    def purchased_trains(self, net) -> dict[str, int]:
+        """Peak trains to buy per parameter group: every line's, or only the new lines' when the
+        existing system is sunk.  Each line needs its own trains at its own headway."""
+        existing = getattr(net, "existing", None) or [False] * len(net.lines)
+        out: dict[str, int] = {}
+        for seg, hw, mode, ex in zip(net.seg_min, net.headway_min, self._line_modes(net), existing):
+            g = self.group(mode)
+            out[g] = out.get(g, 0) + (0 if self.sunk and ex else self._peak_trains(seg, hw))
+        return out
 
     def fleet_by_group(self, net) -> dict[str, tuple[int, float]]:
         """Peak trains and annual vehicle (car) revenue hours per parameter group."""
         sh = self.p["service_hours"]
-        layover = 1.10  # +10% terminal recovery
         off = float(self.U.cfg.service["default_offpeak_headway_min"])
         fac = getattr(self, "vrh_factor", {}) or {}
         out: dict[str, list] = {}
         for seg, hw, mode in zip(net.seg_min, net.headway_min, self._line_modes(net)):
             g = self.group(mode)
-            cycle = 2 * float(np.sum(seg)) * layover
-            trains = int(np.ceil(cycle / hw))
+            cycle = self._cycle_min(seg)
+            trains = self._peak_trains(seg, hw)
             tph_peak, tph_off = 60 / hw, 60 / max(off, hw)
             train_hours_day = cycle / 60 * (tph_peak * sh["weekday_peak"] + tph_off * sh["weekday_offpeak"])
             train_hours_we = cycle / 60 * tph_off * sh["weekend_hours"]
@@ -264,13 +282,10 @@
         return sum(t for t, _ in fb.values()), sum(v for _, v in fb.values())
 
     def _fleet_capex(self, net, car_key: str = "p50", draw=None) -> float:
-        """Rolling stock (M$): cars × unit cost per group; only the new lines' share when sunk."""
+        """Rolling stock (M$): cars × unit cost per group; only the new lines' trains when sunk."""
         total = 0.0
-        fb = self.fleet_by_group(net)
-        for g, (trains, _) in fb.items():
+        for g, trains in self.purchased_trains(net).items():
             cars = trains * self.gparam(g, "cars_per_train") * (1 + self.gparam(g, "spare_ratio"))
-            if self.sunk:  # only incremental fleet for new lines
-                cars *= self._new_line_fraction(net, g)
             unit = self.gparam(g, "car_musd")
             total += cars * (draw(unit) if draw is not None else unit[car_key])
         return total
@@ -295,14 +310,6 @@
             / 1e6
         )
 
-    def _new_line_fraction(self, net, group: str | None = None) -> float:
-        ex = getattr(net, "existing", None) or [False] * len(net.lines)
-        modes = self._line_modes(net)
-        sel = [group is None or self.group(m) == group for m in modes]
-        tot = sum(float(np.sum(s)) for s, k in zip(net.seg_min, sel) if k) or 1.0
-        new = sum(float(np.sum(s)) for s, e, k in zip(net.seg_min, ex, sel) if k and not e)
-        return new / tot
-
     # ---------------------------------------------------------------- reporting
     def breakdown(self, net) -> CostBreakdown:
         eids = self.edges_of(net)
--- a/src/remetro/optimize/experiment.py
+++ b/src/remetro/optimize/experiment.py
@@ -309,7 +309,8 @@
 def _save(rows: list[dict], f) -> None:
     df = pd.DataFrame(rows)
     for c in ("best", "curve", "front"):
-        df[c] = df[c].map(json.dumps) if c in df and not isinstance(df[c].iloc[0], str) else df.get(c)
+        if c in df:  # cached rows are already JSON text; new rows are lists
+            df[c] = df[c].map(lambda v: v if isinstance(v, str) else json.dumps(v))
     df.to_parquet(f, index=False)
 
 
--- a/tests/test_core.py
+++ b/tests/test_core.py
@@ -476,3 +476,51 @@
 
     r = _bench_task("mumford0", algo, 11, 600)
     assert r["feasible"] and np.isfinite(r["cp"])
+
+
+def test_new_lines_pay_for_their_own_trains():
+    """A new line's rolling stock depends on its own headway, not on its share of running time."""
+    from types import SimpleNamespace
+
+    from remetro.cost import CostModel
+
+    cm = CostModel.__new__(CostModel)  # only the fleet arithmetic is under test
+    cfg = SimpleNamespace(design={"mode": "light_rail"}, service={"default_offpeak_headway_min": 15})
+    cm.U = SimpleNamespace(cfg=cfg)
+    cm.mode_params = {}
+    hours = {
+        "weekday_peak": 6,
+        "weekday_offpeak": 13,
+        "weekend_hours": 18,
+        "weekdays": 255,
+        "weekend_days": 110,
+    }
+    cm.p = {"cars_per_train": 3, "spare_ratio": 0.2, "car_musd": {"p50": 5.0}, "service_hours": hours}
+    old, new = np.array([30.0]), np.array([20.0])  # one-way running minutes
+
+    def net(headway):
+        return SimpleNamespace(
+            lines=[0, 1], seg_min=[old, new], headway_min=[15.0, headway], existing=[True, False]
+        )
+
+    cm.sunk = True
+    # cycle = 2 x 20 x 1.1 = 44 min: 11 trains every 4 min, 4 every 12 min; a car costs 3 x 1.2 x 5
+    assert cm._fleet_capex(net(4.0)) == pytest.approx(11 * 18.0)
+    assert cm._fleet_capex(net(12.0)) == pytest.approx(4 * 18.0)
+    cm.sunk = False  # replacement cost: the old line's 5 trains (66 / 15) are bought as well
+    assert cm._fleet_capex(net(4.0)) == pytest.approx((5 + 11) * 18.0)
+
+
+def test_resumed_runs_can_be_saved(tmp_path):
+    """Rows loaded from the cache hold JSON text and new rows hold lists; both must save."""
+    import json
+
+    import pandas as pd
+
+    from remetro.optimize.experiment import _save
+
+    new = {"best": [[[1, 2], 4.0]], "curve": [[1, 2.0]], "front": [[1.0, 2.0, 3.0]]}
+    cached = {k: json.dumps(v) for k, v in new.items()}
+    _save([cached, new], tmp_path / "runs.parquet")
+    out = pd.read_parquet(tmp_path / "runs.parquet")
+    assert out.iloc[0].to_dict() == out.iloc[1].to_dict() == cached
```

Results in the throwaway copy: all Python tests passed and `ruff check` was clean. A real partial San Diego search also ran from start to finish and saved.

## Part 2: re-run the affected searches

Re-costing alone is not enough. It would leave published "$2B" plans that cost $2.39B. The designs have to be searched for again under correct costs.

**Recommended:** keep the same seven algorithms, 12 seeds and 2,000 evaluations per run. Then any change in the results comes from the cost fix.

| Region | Scenarios to re-run | Runs | Estimated search time, 7 workers |
|---|---|---|---|
| San Diego | `expansion_2B`, `expansion_5B`, `expansion_10B` | 270 of 540 | 0.7 h |
| Washington | `expansion_10B`, `expansion_25B`, `expansion_50B` | 270 of 360 | 3.2 h |
| Bay Area | `expansion_10B`, `expansion_25B`, `expansion_50B` | 270 of 360 | 3.9 h |

Times come from the recorded run times and leave out evaluation, sensitivity and export. The San Diego metro and all greenfield runs are still valid and can be kept. The machine used so far has 8 GB of RAM, so run one region at a time.

### Steps for each region, San Diego first

1. **Remove the stale runs.** Drop *both* objectives. If you drop only some rows, a different algorithm can win, and old `trips` runs from the previous winner stay mixed in. I saw this happen in testing.

   ```bash
   R=sandiego    # then dc, then bayarea
   F=outputs/$R/optimization/runs.parquet
   cp $F /tmp/runs_$R.before.parquet
   .venv/bin/python - "$F" <<'PY'
   import sys, pandas as pd
   f = sys.argv[1]
   d = pd.read_parquet(f)
   stale = d.scenario.str.fullmatch(r"expansion_\d+B")   # leaves expansion_metro_* and greenfield
   print("dropping", stale.sum(), "of", len(d))          # expect 270
   d[~stale].to_parquet(f, index=False)
   PY
   ```

2. **Search, then evaluate, then export.**

   ```bash
   .venv/bin/python -m remetro optimize    --region $R           # no --force: that would redo everything
   .venv/bin/python -m remetro evaluate    --region $R --force   # --force is required
   .venv/bin/python -m remetro sensitivity --region $R --force   # --force is required
   .venv/bin/python -m remetro export      --region $R
   ```

   **Do not skip `--force` on `evaluate` and `sensitivity`.** They reuse results by file name, so the new `expansion_2B` would silently keep the old design's numbers.

3. **Check the results.**
   - Every `outputs/$R/evaluation/expansion_*.json` has `cost.capex_p50_musd` at or below its budget.
   - The metro, greenfield and existing networks have the same capital cost, trips and benefit as before (`git diff`).
   - Added benefit rises with budget. If a larger budget does worse, report it. It means the search has not converged, which is already known for San Diego.

4. **Review the diff before keeping it.** `export` also rewrites figures and the GTFS zip files in `outputs/`, sometimes with no real change. Restore a file only after confirming that its content did not change.

### What to expect

- **Added benefit will probably fall**, most of all for San Diego at $2B. Among the designs already saved, the best that truly fits $2B gains $38M a year, against $64M published. A new search may do better.
- **Plans may change shape**, so the route descriptions in the region pages may no longer be true.
- **"Light rail beats a metro at $10B" will probably survive.** The best saved light-rail design that fits gains $139M, against $106M for the metro. Confirm it.

### Where the results are quoted by hand

Update these from the new outputs, including the prose around the tables:

- `README.md`: the three results tables and the bullets below each.
- `docs/regions/dc.md`, `docs/regions/bayarea.md` §4, `docs/regions/sandiego.md` §5–6: tables, route descriptions, equity figures, robustness ranges and search notes.
- `docs/VALIDATION.md` §8: the sensitivity table, the conclusions below it and the BCRs at other discount rates. Also §9.
- `docs/SCIENTIFIC_ASSESSMENT.md`, "What the full run showed".
- `docs/TRANSFERABILITY.md`: the comparison table (lines 189–195) and San Diego §8.
- `paper/`: most numbers come from `outputs/dc/tables/numbers.tex`, which `export` rewrites. Some are typed into `results.tex` and `main.tex` (for example "5--11\%", "39\%" and "45\%"). Rebuild with `make paper`.
- `CHANGELOG.md`: say that expansion results changed, and why.

## Part 3: wording corrections

These do not depend on the new results, so they can be done while a search runs. Search for the quoted text if a line number has moved. The replacements are suggestions.

### A. "Lower bound" (most important)

**Why it is wrong.** Five tests removed a recently opened segment, refitted the model without its corridor and predicted it. All five came out too high:

| Segment | Predicted ÷ observed riders |
|---|---|
| San Diego Mid-Coast | 1.95 |
| Silver Line Phase 2 | 1.63 |
| Silver Line Phases 1 and 2 | 1.54 |
| BART Milpitas and Berryessa | 1.42 |
| Potomac Yard | 1.18 |

Crosstown lines that depend on transfers go the other way: the Purple Line gets 7% of its official forecast. So the error can run in either direction. These are not true forecast tests, because some of the input data are from after the openings.

**Standard replacement:** "These ratios count rider time savings only. Ridership error can run in either direction."

It is still fine to say that a BCR leaves out some *kinds* of benefit, such as congestion relief and safety.

| Where | Now | Change to |
|---|---|---|
| `README.md:56` | "Expansion rankings are robust; benefit levels are lower bounds." | "Expansion rankings are more reliable than benefit levels." Then the standard replacement |
| `docs/regions/dc.md:65` | "…their benefit levels are lower bounds", and "The model also undervalues new lines" | As above. Keep the Purple Line figure, and add that outer extensions are over-predicted |
| `docs/regions/bayarea.md:89–90` | "As there, these are lower bounds that count rider time savings only." | Standard replacement. Also correct "Expansion returns look like Washington's" (section D) |
| `docs/VALIDATION.md:245–249` | "New lines… are undervalued", "best read as **lower bounds**", "heavily conservative" | Crosstown and transfer-fed lines are undervalued; outer extensions are over-predicted. Add the table above |
| `docs/SCIENTIFIC_ASSESSMENT.md:85–91` | "ranked robustly but valued conservatively", "The BCRs are therefore lower bounds" | "ranked more reliably than they are valued". Keep "should not be read as 'rail expansion does not pay'" |
| `docs/SCIENTIFIC_ASSESSMENT.md:109` | "BCRs are lower bounds; useful to rank, not to fund" | "BCRs leave out these benefits; useful to rank, not to fund" |
| `docs/METHODS.md:266` | "so it is a lower bound on a full USDOT BCA" | "so it is a partial ratio, not a full USDOT BCA" |
| `paper/main.tex:233–234` | "new crosstown and transfer-feeding lines are undervalued, so added benefits and benefit--cost ratios are lower bounds" | Keep the first half. End with "while outer extensions are over-predicted, so the error can run in either direction" |
| `paper/results.tex:31–33` | "These are lower bounds…", "the demand model undervalues new lines" | "These omit non-user benefits, and ridership error can run in either direction" |
| `src/remetro/report.py:230` | `", a lower bound)."` | `", rider benefits only)."` This text feeds `numbers.tex` in all three regions, so run `export` afterwards |
| `src/remetro/evaluate.py:410` (comment) | "a *partial* BCR, conservative relative to a full USDOT BCA" | "a *partial* BCR, not a full USDOT BCA" |

### B. Claims about the search

| Where | Problem | Change to |
|---|---|---|
| `docs/VALIDATION.md:330`, `docs/SCIENTIFIC_ASSESSMENT.md:75`, `paper/results.tex:68` | "within 1% of each other" is true of total benefit, which is mostly the existing system. On *added* benefit, the third-best algorithm's median is 12%, 4% and 12% below the best at $10B, $25B and $50B | State both, using figures recomputed from the new Washington runs |
| `docs/VALIDATION.md:321`, `docs/SCIENTIFIC_ASSESSMENT.md:74` | "within 1–9%" of the best published solutions. The document's own table shows 13.4% and 14.1% on Mumford1 | "within about 1–14%: greedy 2–9%, simulated annealing 1–13%, ALNS 2–14%" |
| `src/remetro/benchmarks/utrp.py:44` | Two best-known values are out of date | `mumford2: 24.92`, `mumford3: 27.60` ([Holliday et al.](https://arxiv.org/html/2404.05894)). The research notes supplied these; check the source before editing |
| `docs/VALIDATION.md:318–319` | The table uses the old values | New gaps, below |
| `docs/SCIENTIFIC_ASSESSMENT.md:30` and `:110` | Credits Bertsimas et al. (2021) with near-optimal city-scale solutions and valid upper bounds. The research found no optimality gap for their Boston case | "use a pool-based method at city scale". On line 110, drop the citation as evidence of valid bounds |
| `docs/METHODS.md:380–382` | The ALNS operators listed are not the ones in the code (`optimize/algorithms.py:183–233`) | Destroy: random removal of 1–2 lines, removal of a line and those sharing a station with it, or shortening a line. Repair: greedy insertion, random insertion, extension, or a headway change |

New gaps with the updated best-known values:

| Instance | Best known | Greedy | Sim. annealing | ALNS | Genetic | NSGA-II | MMAS | Random |
|---|---|---|---|---|---|---|---|---|
| Mumford2 | 24.92 | 4.3% | 10.1% | 9.7% | 13.1% | 16.5% | 16.5% | 15.6% |
| Mumford3 | 27.60 | 3.4% | 8.5% | 8.3% | 10.5% | 13.1% | 13.0% | 12.1% |

**Do not re-run the `benchmark` stage to update these.** With cached runs it encodes the saved `routes` column a second time. After editing `utrp.py`, update the summary file directly, then run `export --region dc` so the paper picks it up:

```bash
.venv/bin/python - <<'PY'
import pandas as pd
from remetro.benchmarks.utrp import BEST_KNOWN_CP
f = "outputs/benchmarks/utrp_summary.csv"
d = pd.read_csv(f)
d["best_known_cp"] = d["instance"].map(BEST_KNOWN_CP)
d["gap_pct"] = (d["cp_mean"] / d["best_known_cp"] - 1) * 100
d.to_csv(f, index=False)
PY
```

### C. Claims about testing and validation

| Where | Problem | Change to |
|---|---|---|
| `README.md:104`, `docs/METHODS.md:4–5` | "every flagged assumption is re-run" and "each one is covered by a sensitivity test". No case covers the 10-minute wait cap, line pooling, the limit of 32 nearest stations, the feeder time weight or the peak-hour share | "the main assumptions are re-run", and list those five as untested |
| `docs/METHODS.md:232–233` | The peak-hour share is described as "sensitivity tested". It is not | Delete "sensitivity tested". Also fix the comment at `configs/defaults.yaml:70` |
| `docs/VALIDATION.md:163`, `docs/SCIENTIFIC_ASSESSMENT.md:49` | "The network, run times and routing are right" rests on one matching transfer rate (0.36 against 0.30) | "Routing is consistent with observed transfer rates. This does not test which line riders choose" |
| `docs/VALIDATION.md` §6 (line 190) | Station entries are compared with the model without saying that the two totals differ | Add that the portal entries sum to 495,724, which is 13% above the 438,000 the model is scaled to |
| `README.md:54–55`, `docs/regions/dc.md:63–64`, `docs/VALIDATION.md:287–288`, `docs/SCIENTIFIC_ASSESSMENT.md:82–83`, `paper/results.tex:105–106` | The redesign's 5–11% lead over Metrorail "in every case" | Keep it for the cases run. Add that the lead falls to 3.6% when riders can board whichever suitable line comes first. The redesign was not re-optimized for that |
| `docs/regions/bayarea.md:79`, `docs/regions/sandiego.md:104`, `docs/METHODS.md:205`, caption at `paper/results.tex:12` | "90% CI" reads as total uncertainty | "90% range, choice coefficients only". The spread across model structures tested was 6–20 times wider |

### D. Equity and cross-region claims

| Where | Problem | Change to |
|---|---|---|
| `docs/METHODS.md:236–240`, `web/src/overview.ts:33`, `web/src/map.ts:320` | Job access is described as "rail and walking". The code also lets everyone reach stations by a 25 km/h feeder (bus or car), and leaves out trips made only by bus | "by rail, reached on foot or by a bus or car feeder, or by walking alone. Bus-only trips are not counted" |
| `docs/regions/bayarea.md:110`, `paper/results.tex:97–98` | Says the Palma ratio (access of the best-served 10% over the worst-served 40%) improves. If people can only walk to stations it gets *worse*: Washington $50B goes 126.5 → 132.3 instead of 33.4 → 14.4, and the Bay Area $50B goes 70.4 → 75.7 instead of 34.1 → 26.5 | Remove the claim |
| `docs/regions/sandiego.md:137–139` | Also quotes Palma ratios | Remove them, or state the feeder assumption beside them. The walk-only result for San Diego is not quoted here |
| `docs/regions/dc.md:72–74`, `docs/regions/bayarea.md:107–109`, `paper/results.tex:93–97` | Share of residents below 100,000 jobs. The improvement holds with walk-only access in Washington, but the levels do not: 72.7% → 65.9%, against 35.9% → 24.1% published | Keep, and state the feeder assumption beside it |
| `docs/regions/bayarea.md:88` | "Expansion returns look like Washington's." BCRs scale directly with κ, which is fitted separately in each region | Remove the comparison, and say that BCRs should not be compared across regions |
| `README.md:88`, `docs/regions/sandiego.md:121` | The $2B plan "returns the most per dollar" | Decide after the re-run. The published design keeps the highest BCR (0.24) but costs $2.39B |

## Order of work

1. Check `git status`, and commit or set aside the WMATA change.
2. Apply the patch. Run `pytest` and `ruff check`.
3. Start the San Diego re-run. While it runs, make the Part 3 edits to prose. Leave the Python files alone until it finishes.
4. Check the San Diego results, then run Washington, then the Bay Area.
5. Edit `report.py`, `evaluate.py` and `utrp.py`, update the benchmark summary, and run `export` for all three regions.
6. Update every hand-typed number listed in Part 2. Rebuild the paper.
7. Run the final checks.

### Final checks

- `pytest`, `ruff check`, `tsc`, `vitest` and `npm run build` all pass.
- This finds no claim about this project's benefits or BCRs. The only expected hit is `docs/v1_citation_audit.md:75`, which is about a different paper:

  ```bash
  grep -rniE "lower bounds?" README.md docs paper/*.tex src web/src outputs/*/tables
  ```
- Every expansion plan fits its budget.
- The app opens in all three regions, and its figures match `outputs/<region>/evaluation/`.
- The Sketch tab needs no change. It quotes construction cost "without trains".

## Open decisions for the owner

1. **Re-run all three regions?** Recommended. Washington's plans are only 0.7–2.1% over, but all its tables would otherwise rest on the old cost rule. The minimum is San Diego and the Bay Area.
2. **What should the live site say in the meantime?** If the re-runs will take more than a few days, add a short note to the README and region pages: "Expansion budgets are under revision: train costs were understated."
3. **Fix the smaller bugs at the same time?** They were left out to keep this change easy to read. None changes a published design's cost, but the third changes reported crowding:
   - Hops outside the candidate graph cost nothing to build (`cost.py:219–220`). This affects `evaluate-network` on hand-written files only.
   - Boarding and then walking, without riding, can count as a rail trip (`network/skim.py:80–100`). This is at most 0.4% of trips, and fixing it would change ridership slightly.
   - BART's 805-passenger train is applied to Muni, VTA and Caltrain (`configs/bayarea.yaml:195`), so their crowding figures are unreliable.

## Where the evidence is

- `reports/Rail model limits and improvements.md`: the full review, with the ranked list of everything else.
- `research_notes/Rail model limits and improvements/model_diagnostics.md`: §3 recent openings, §7 search, §8 uncertainty, §10 equity, §11 bugs.
- `research_notes/Rail model limits and improvements/assignment_and_optimization.md`: benchmark records and Bertsimas et al.

Links in those notes to `/private/tmp/...` scripts point to a temporary folder and will stop working. Nothing in this job needs them.

**How sure each part is.** The cost table, the patch, the resume crash, the corrected benchmark gaps and the run counts were checked directly for this document. The recent-openings, pooling, equity and uncertainty figures come from the research notes and were not re-run here. The outside sources were not re-read here.
