"""Paper / README figures (matplotlib, SVG + PNG) and LaTeX tables.

Palette: validated categorical order (blue, orange, aqua, yellow, magenta, green,
violet, red); single-hue blue ramp for magnitude; thin marks, recessive grid,
direct labels where ≤ 4 series.  Algorithm comparisons put algorithms on a
categorical axis in one hue so identity never depends on color.
"""

from __future__ import annotations

import json
import logging

import numpy as np
import pandas as pd

from . import paths
from .config import Cfg

log = logging.getLogger(__name__)
CAT = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
INK, INK2, GRID, AXIS = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
ALGO_LABEL = {
    "random": "Random",
    "greedy": "Greedy",
    "sa": "Sim. annealing",
    "alns": "ALNS",
    "mmas": "MAX–MIN ant",
    "ga": "Genetic",
    "nsga2": "NSGA-II",
}


def _style():
    import matplotlib as mpl

    mpl.rcParams.update(
        {
            "font.family": "sans-serif",
            "font.size": 9,
            "axes.edgecolor": AXIS,
            "axes.labelcolor": INK2,
            "axes.titlesize": 10,
            "axes.titleweight": "bold",
            "axes.titlecolor": INK,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.grid": True,
            "grid.color": GRID,
            "grid.linewidth": 0.6,
            "xtick.color": INK2,
            "ytick.color": INK2,
            "legend.frameon": False,
            "lines.linewidth": 2,
            "savefig.dpi": 200,
            "savefig.bbox": "tight",
        }
    )


def _save(fig, name: str) -> None:
    out = paths.OUTPUTS / "figures"
    out.mkdir(parents=True, exist_ok=True)
    fig.savefig(out / f"{name}.svg")
    fig.savefig(out / f"{name}.png")
    import matplotlib.pyplot as plt

    plt.close(fig)


def _primary(runs: pd.DataFrame) -> pd.DataFrame:
    """Phase-1 runs (primary objective) only; phase 2 is the objective sensitivity."""
    if "objective" not in runs:
        return runs
    counts = runs["objective"].value_counts()
    return runs[runs["objective"] == counts.index[0]]


def fig_algorithms(runs: pd.DataFrame) -> None:
    import matplotlib.pyplot as plt

    runs = _primary(runs)

    scen = sorted(runs["scenario"].unique(), key=lambda s: (s == "greenfield", s))
    algos = [a for a in ALGO_LABEL if a in runs["algorithm"].unique()]
    fig, axes = plt.subplots(1, len(scen), figsize=(2.6 * len(scen), 2.8), sharey=False)
    axes = np.atleast_1d(axes)
    for ax, sc in zip(axes, scen):
        g = runs[runs["scenario"] == sc]
        for i, a in enumerate(algos):
            v = g.loc[(g["algorithm"] == a) & g["feasible"], "value"].to_numpy()
            ax.plot([i] * len(v), v, "o", ms=4, color=CAT[0], alpha=0.75, mec="white", mew=0.6)
            if len(v):
                ax.hlines(np.median(v), i - 0.3, i + 0.3, color=INK, lw=1.5)
        ax.set_xticks(range(len(algos)), [ALGO_LABEL[a] for a in algos], rotation=45, ha="right")
        ax.set_title(sc.replace("_", " "))
        ax.grid(axis="x", visible=False)
    axes[0].set_ylabel("Annual user benefit ($M/yr)")
    fig.suptitle(
        "Best design per run (dots = seeds, bar = median)", x=0.01, ha="left", fontsize=10, color=INK
    )
    fig.tight_layout()
    _save(fig, "algorithms")


def fig_convergence(runs: pd.DataFrame, budget: int) -> None:
    import matplotlib.pyplot as plt

    runs = _primary(runs)

    scen = sorted(runs["scenario"].unique(), key=lambda s: (s == "greenfield", s))
    algos = [a for a in ALGO_LABEL if a in runs["algorithm"].unique()]
    fig, axes = plt.subplots(1, len(scen), figsize=(2.6 * len(scen), 2.6))
    axes = np.atleast_1d(axes)
    grid = np.linspace(1, budget, 120)
    for ax, sc in zip(axes, scen):
        for i, a in enumerate(algos):
            curves = []
            for c in runs.loc[(runs["scenario"] == sc) & (runs["algorithm"] == a), "curve"]:
                c = json.loads(c) if isinstance(c, str) else c
                c = [(e, t) for e, t in c if t == t]
                if not c:
                    continue
                e, t = np.array(c).T
                curves.append(np.interp(grid, e, t, left=np.nan))
            if curves:
                ax.plot(grid, np.nanmedian(np.array(curves), 0), color=CAT[i], lw=1.6, label=ALGO_LABEL[a])
        ax.set_title(sc.replace("_", " "))
        ax.set_xlabel("Evaluations")
    axes[0].set_ylabel("Best user benefit ($M/yr)")
    axes[-1].legend(loc="lower right", fontsize=7)
    fig.tight_layout()
    _save(fig, "convergence")


def _expansion_order(name: str) -> tuple[int, float]:
    """Design mode first, then alternatives; each by budget ('expansion_metro_10B')."""
    parts = name.removesuffix("_tripsobj").split("_")
    return len(parts), float(parts[-1][:-1])


def fig_pareto(cfg: Cfg) -> None:
    import matplotlib.pyplot as plt

    from .config import existing_key

    f = paths.OUTPUTS / "optimization" / "pareto.json"
    if not f.exists():
        return
    fronts = {k: v for k, v in json.loads(f.read_text()).items() if not k.startswith("_")}
    fig, axes = plt.subplots(1, 2, figsize=(7, 2.8))
    exp = sorted((k for k in fronts if k.startswith("expansion")), key=_expansion_order)
    for i, k in enumerate(exp):
        d = pd.DataFrame(fronts[k]["points"])
        if len(d):
            axes[0].step(
                d["capex_musd"] / 1000,
                d["value"] - fronts[k]["do_minimum_value"],
                where="post",
                color=CAT[i],
                label=" ".join(["$" + k.split("_")[-1], *k.split("_")[1:-1]]) + " budget",
            )
    axes[0].set_title("Expansions: added benefit by new capital cost")
    axes[0].set_xlabel("New capital cost P50 ($B, 2025)")
    axes[0].set_ylabel("Added user benefit ($M/yr)")
    axes[0].legend(fontsize=7)
    if "greenfield" in fronts:
        d = pd.DataFrame(fronts["greenfield"]["points"])
        axes[1].step(
            d["capex_musd"] / 1000, d["value"], where="post", color=CAT[0], label="Greenfield designs"
        )
        ev = paths.OUTPUTS / "evaluation" / f"{existing_key(cfg)}.json"
        if ev.exists():
            w = json.loads(ev.read_text())
            if "user_benefit" in w:
                axes[1].plot(
                    w["cost"]["capex_full_replacement_musd"] / 1000,
                    w["user_benefit"]["musd_per_year"],
                    "s",
                    color=CAT[1],
                    ms=7,
                    mec="white",
                    label=f"{cfg.region.get('metro_name', 'Existing')} today",
                )
        axes[1].legend(fontsize=7)
    axes[1].set_title("Greenfield: benefit by system cost")
    axes[1].set_xlabel("Capital cost P50 ($B, 2025)")
    axes[1].set_ylabel("User benefit ($M/yr)")
    fig.tight_layout()
    _save(fig, "pareto")


def fig_validation(cfg: Cfg) -> None:
    import matplotlib.pyplot as plt

    metro = cfg.region.get("metro_name", "rail")

    v = paths.OUTPUTS / "validation"
    fig, axes = plt.subplots(1, 3, figsize=(9, 2.9))
    t = v / "choice_tracts.parquet"
    if t.exists():
        d = pd.read_parquet(t)
        ax = axes[0]
        pcol = "cv_predicted_share" if "cv_predicted_share" in d else "predicted_share"
        d = d[d[pcol].notna()]
        ax.scatter(
            d[pcol] * 100,
            d["observed_share"] * 100,
            s=np.clip(d["commuters"] / 300, 2, 30),
            color=CAT[0],
            alpha=0.35,
            lw=0,
        )
        m = max(d["observed_share"].max(), d[pcol].max()) * 100
        ax.plot([0, m], [0, m], color=INK2, lw=1, ls="--")
        ax.set_xlabel(f"Predicted {metro} share (%), county held out")
        ax.set_ylabel("ACS observed share (%)")
        ax.set_title("Mode choice, census tracts (leave-one-county-out)")
    s = v / "station_entries.csv"
    if s.exists():
        d = pd.read_csv(s)
        ax = axes[1]
        for i, (_src, g) in enumerate(d.groupby(d.get("source", pd.Series("", index=d.index)), sort=False)):
            ax.loglog(
                g["modeled"],
                g["observed"],
                "o",
                ms=4,
                color=CAT[i % len(CAT)],
                alpha=0.8,
                mec="white",
                mew=0.5,
                label=(str(g["system"].iloc[0]) if "system" in g and g["system"].notna().any() else None),
            )
        if d.get("source", pd.Series([""])).nunique() > 1:
            ax.legend(fontsize=6)
        lo, hi = 100, max(d["observed"].max(), d["modeled"].max()) * 1.2
        ax.plot([lo, hi], [lo, hi], color=INK2, lw=1, ls="--")
        for r in d.nlargest(4, "observed").itertuples():
            ax.annotate(
                r.station,
                (r.modeled, r.observed),
                xytext=(4, 2),
                textcoords="offset points",
                fontsize=7,
                color=INK,
            )
        ax.set_xlabel("Modeled weekday entries / boardings")
        ax.set_ylabel("Observed (agency counts)")
        ax.set_title("Station counts (out of sample)")
    r = paths.PROCESSED / "existing_segments.parquet"
    rp = paths.PROCESSED / "runtime_params.json"
    if r.exists() and rp.exists():
        from .network.runtime import run_time_s

        d = pd.read_parquet(r)
        p = json.loads(rp.read_text())
        if "mode" in d and p.get("design_mode"):
            d = d[d["mode"] == p["design_mode"]]
        p = p.get("params", p)
        kw = {k: p[k] for k in ("vmax_kmh", "accel", "decel", "dwell_s", "padding") if k in p}
        ax = axes[2]
        ax.plot(
            run_time_s(d["track_m"].to_numpy(), **kw),
            d["sched_s"],
            "o",
            ms=3.5,
            color=CAT[0],
            alpha=0.7,
            mec="white",
            mew=0.4,
        )
        m = d["sched_s"].max() * 1.05
        ax.plot([0, m], [0, m], color=INK2, lw=1, ls="--")
        ax.set_xlabel("Kinematic model (s)")
        ax.set_ylabel("GTFS scheduled (s)")
        ax.set_title("Segment run times")
    fig.tight_layout()
    _save(fig, "validation")


def fig_maps(cfg: Cfg) -> None:
    import geopandas as gpd
    import matplotlib.pyplot as plt

    from .config import existing_key

    nets = {}
    # the middle budget of the design mode, and of each alternative technology
    budgets = cfg["scenarios"]["expansion"]["budgets_busd"]
    show = [existing_key(cfg), "greenfield", f"expansion_{int(budgets[len(budgets) // 2])}B"]
    for alt in cfg["scenarios"]["expansion"].get("alternatives") or []:
        show.append(f"expansion_{alt['id']}_{int(alt['budgets_busd'][0])}B")
    for n in show:
        for d in (paths.PROCESSED / "networks", paths.OUTPUTS / "networks"):
            if (d / f"{n}.json").exists():
                nets[n] = json.loads((d / f"{n}.json").read_text())
    if not nets:
        return
    shp = gpd.read_parquet(paths.PROCESSED / "zone_shapes.parquet")
    z = pd.read_parquet(paths.PROCESSED / "zones.parquet")[["bg", "pop", "jobs", "area_km2", "design_area"]]
    shp = shp.merge(z, on="bg")
    shp = shp[shp["design_area"]]
    shp["dens"] = (shp["pop"] + shp["jobs"]) / shp["area_km2"].clip(lower=0.05)
    fig, axes = plt.subplots(1, len(nets), figsize=(3.4 * len(nets), 3.6))
    axes = np.atleast_1d(axes)
    for ax, (n, net) in zip(axes, nets.items()):
        shp.plot(ax=ax, column=np.log10(shp["dens"].clip(lower=100)), cmap="Blues", lw=0, alpha=0.55)
        st = {s["id"]: s for s in net["stations"]}
        for ln in net["lines"]:
            xy = np.array([[st[s]["lon"], st[s]["lat"]] for s in ln["stations"]])
            ax.plot(
                xy[:, 0],
                xy[:, 1],
                color=ln.get("color", INK),
                lw=1.8 if not ln.get("existing") else 1.4,
                solid_capstyle="round",
                alpha=1 if not ln.get("existing") else 0.8,
            )
            ax.plot(xy[:, 0], xy[:, 1], "o", ms=1.8, color="white", mec=INK, mew=0.4)
        ax.set_title(net.get("name", n)[:48], fontsize=8)
        ax.set_axis_off()
        ax.set_aspect(1 / np.cos(np.radians(float(shp.geometry.representative_point().y.median()))))
    fig.tight_layout()
    _save(fig, "maps")


def fig_lorenz(cfg: Cfg) -> None:
    import matplotlib.pyplot as plt

    f = paths.OUTPUTS / "evaluation" / "access_by_zone.parquet"
    if not f.exists():
        return
    acc = pd.read_parquet(f)
    z = pd.read_parquet(paths.PROCESSED / "zones.parquet").set_index("bg")
    pop = z.loc[acc["bg"], "pop"].to_numpy(float)
    cols = [c for c in acc.columns if c.endswith("_45")]
    from .config import baseline_keys

    bk = [f"{k}_45" for k in baseline_keys(cfg)]
    order = sorted(cols, key=lambda c: (c not in bk, c))[:4]
    fig, ax = plt.subplots(figsize=(3.6, 3.2))
    for i, c in enumerate(order):
        v = acc[c].to_numpy(float)
        o = np.argsort(v)
        cp = np.r_[0, np.cumsum(pop[o])] / pop.sum()
        ca = np.r_[0, np.cumsum((v * pop)[o])] / max((v * pop).sum(), 1)
        ax.plot(cp, ca, color=CAT[i], lw=1.6, label=c.removesuffix("_45").replace("_", " "))
    ax.plot([0, 1], [0, 1], color=INK2, lw=0.8, ls="--")
    ax.set_xlabel("Cumulative share of residents")
    ax.set_ylabel("Cumulative share of job access")
    ax.set_title("Jobs reachable in 45 min: Lorenz curves")
    ax.legend(fontsize=7)
    fig.tight_layout()
    _save(fig, "lorenz")


def _num(dp: int):
    return lambda x: "—" if pd.isna(x) else f"{x:,.{dp}f}"


def tables() -> None:
    s = paths.OUTPUTS / "evaluation" / "summary.csv"
    if not s.exists():
        return
    d = pd.read_csv(s)
    cols = {
        "network": "Network",
        "route_km": "Route-km",
        "stations": "Stations",
        "weekday_trips": "Weekday trips",
        "transfers_per_trip": "Transfers/trip",
        "jobs_45_all": "Jobs ≤45 min",
        "jobs_45_low_income": "…low-income",
        "capex_p50_busd": "Capex P50 $B",
        "capex_p80_busd": "Capex P80 $B",
        "usd_per_trip_full_cost": "$/trip (full cost)",
        "delta_trips": "Δ trips",
        "usd_per_new_trip": "$/new trip",
        "delta_benefit_musd_yr": "Δ benefit $M/yr",
        "bcr": "BCR (user benefits)",
        "below_sufficiency_45_all": "Below 100k jobs@45",
    }
    t = d[[c for c in cols if c in d]].rename(columns=cols)
    out = paths.OUTPUTS / "tables"
    out.mkdir(parents=True, exist_ok=True)
    t.to_csv(out / "networks.csv", index=False)
    fmt = {c: _num(0) for c in t.columns}
    fmt.update({cols["transfers_per_trip"]: _num(3), cols["bcr"]: _num(3)})
    fmt.update({cols[c]: _num(1) for c in ("capex_p50_busd", "capex_p80_busd")})
    fmt[cols["below_sufficiency_45_all"]] = lambda x: "—" if pd.isna(x) else f"{x * 100:.1f}\\%"
    fmt[cols["network"]] = str
    (out / "networks.tex").write_text(
        t.to_latex(index=False, formatters={k: v for k, v in fmt.items() if k in t}, escape=True, na_rep="—")
    )
    c = paths.OUTPUTS / "optimization" / "comparison.json"
    if c.exists():
        cmp = json.loads(c.read_text())
        rows = []
        for sc, r in cmp.items():
            if sc.startswith("_"):
                continue
            pw = {p["vs"]: p for p in r.get("pairwise_vs_best", [])}
            for a, sm in r["summary"].items():
                rows.append(
                    {
                        "Scenario": sc,
                        "Algorithm": ALGO_LABEL.get(a, a),
                        "Median benefit $M/yr": sm["median"],
                        "IQR": sm["q3"] - sm["q1"],
                        "Best": sm["best"],
                        "Â12 (best vs this)": pw.get(a, {}).get("A12"),
                        "p (Holm)": pw.get(a, {}).get("p_holm"),
                    }
                )
        t2 = pd.DataFrame(rows)
        t2.to_csv(out / "algorithms.csv", index=False)
        (out / "algorithms.tex").write_text(
            t2.to_latex(
                index=False,
                formatters={
                    "Median benefit $M/yr": _num(0),
                    "IQR": _num(1),
                    "Best": _num(0),
                    "Â12 (best vs this)": _num(2),
                    "p (Holm)": lambda x: "—" if pd.isna(x) else ("<0.001" if x < 1e-3 else f"{x:.3f}"),
                },
                escape=True,
                na_rep="—",
            )
        )


def make_figures(cfg: Cfg) -> None:
    _style()
    runs_f = paths.OUTPUTS / "optimization" / "runs.parquet"
    if runs_f.exists():
        runs = pd.read_parquet(runs_f)
        fig_algorithms(runs)
        fig_convergence(runs, int(runs["n_evals"].max()))
    fig_pareto(cfg)
    fig_validation(cfg)
    fig_maps(cfg)
    fig_lorenz(cfg)
    tables()
    log.info("figures and tables written to %s", paths.OUTPUTS)
