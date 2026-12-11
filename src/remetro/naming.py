"""Unique, human-readable names for candidate stations and new lines.

v1 named stations "<county> <n>" (e.g. "Potomac 12") and repeated names freely.
Here, in priority order and within a search radius:
  1. existing and committed station names (never changed)
  2. local neighborhood layers listed in the region config (``naming.gazetteers``;
     Washington: DC Office of Planning labels and Arlington neighborhood areas)
  3. OpenStreetMap place nodes (neighbourhood > quarter > suburb > village > hamlet > town > city)
  4. Census TIGER incorporated places / CDPs
A name already taken gets the next nearest unused candidate; only if none exists
within the radius is a compass qualifier added ("Bethesda North").  Names are
computed once for the whole candidate universe so all networks share them.
"""

from __future__ import annotations

import json
import logging
import math

import pandas as pd

from . import paths
from .config import Cfg
from .geo import transformer

log = logging.getLogger(__name__)
PRIORITY = {
    "neighbourhood": 1,
    "quarter": 1,
    "suburb": 2,
    "village": 3,
    "hamlet": 3,
    "town": 4,
    "city": 5,
    "tiger": 6,
}
LINE_COLORS = [
    ("Teal", "#00897B"),
    ("Gold", "#C99A06"),
    ("Rose", "#D81B60"),
    ("Sky", "#039BE5"),
    ("Lime", "#7CB342"),
    ("Copper", "#B5651D"),
    ("Indigo", "#3949AB"),
    ("Coral", "#F4511E"),
    ("Plum", "#8E24AA"),
    ("Slate", "#546E7A"),
]


def _gazetteer(cfg: Cfg) -> pd.DataFrame:
    import geopandas as gpd

    crs = cfg.region["crs_metric"]
    rows = []
    for gz in cfg.get("naming", {}).get("gazetteers", []) or []:
        f = paths.resolve(gz["file"])
        if not f.exists():
            log.warning("gazetteer missing: %s", f)
            continue
        layer = gpd.read_file(f).to_crs(crs)
        pts = layer.geometry if (layer.geom_type == "Point").all() else layer.geometry.representative_point()

        def fmt(n, gz=gz):
            n = str(n).strip()
            if gz.get("title_case") or (gz.get("title_case_upper") and n.isupper()):
                return n.title()
            return n

        PRIORITY.setdefault(gz["source"], gz.get("priority", 0))
        rows += [(gz["source"], fmt(n), p.x, p.y) for n, p in zip(layer[gz["field"]], pts)]
    f = paths.RAW_REGION / "osm" / "places.json"
    if f.exists():
        el = [e for e in json.loads(f.read_text())["elements"] if "lat" in e]
        tr = transformer("EPSG:4326", crs)
        x, y = tr.transform([e["lon"] for e in el], [e["lat"] for e in el])
        rows += [(e["tags"]["place"], e["tags"]["name"], xi, yi) for e, xi, yi in zip(el, x, y)]
    for st in cfg.region["states"]:
        z = paths.RAW / "tiger" / f"cb_{cfg.data['tiger_year']}_{st}_place_500k.zip"
        if z.exists():
            pl = gpd.read_file(z).to_crs(crs)
            c = pl.geometry.representative_point()
            rows += [("tiger", n, p.x, p.y) for n, p in zip(pl["NAME"], c)]
    g = pd.DataFrame(rows, columns=["src", "name", "x", "y"]).dropna()
    g = g[g["name"].str.len() > 1]
    g["prio"] = g["src"].map(PRIORITY).fillna(9)
    return g.reset_index(drop=True)


def _compass(dx: float, dy: float) -> str:
    ang = (math.degrees(math.atan2(dx, dy)) + 360) % 360
    return ["North", "Northeast", "East", "Southeast", "South", "Southwest", "West", "Northwest"][
        int((ang + 22.5) // 45) % 8
    ]


def station_names(cfg: Cfg, force: bool = False, radius_m: float = 1500.0) -> dict[str, str]:
    out = paths.PROCESSED / "universe" / "station_names.json"
    if out.exists() and not force:
        return json.loads(out.read_text())
    from scipy.spatial import cKDTree

    st = pd.read_parquet(paths.PROCESSED / "universe" / "stations.parquet")
    g = _gazetteer(cfg)
    tree = cKDTree(g[["x", "y"]].to_numpy())
    names: dict[str, str] = {}
    used: set[str] = set()
    for r in st[st["kind"] != "candidate"].itertuples():
        names[r.id] = r.name
        used.add(r.name.lower())
    cand = st[st["kind"] == "candidate"].sort_values("density", ascending=False)  # busiest pick first
    for r in cand.itertuples():
        idx = tree.query_ball_point([r.x, r.y], radius_m)
        opts = sorted(
            idx, key=lambda i: (g.at[i, "prio"], math.hypot(g.at[i, "x"] - r.x, g.at[i, "y"] - r.y))
        )
        choice = next((g.at[i, "name"] for i in opts if g.at[i, "name"].lower() not in used), None)
        if choice is None:
            d, i = tree.query([r.x, r.y])
            base = g.at[i, "name"]
            choice = f"{base} {_compass(r.x - g.at[i, 'x'], r.y - g.at[i, 'y'])}"
            n = 2
            while choice.lower() in used:
                choice = f"{base} {_compass(r.x - g.at[i, 'x'], r.y - g.at[i, 'y'])} {n}"
                n += 1
        names[r.id] = choice
        used.add(choice.lower())
    out.write_text(json.dumps(names, indent=1, ensure_ascii=False))
    dup = len(names) - len({v.lower() for v in names.values()})
    log.info("named %d stations (%d candidates; %d duplicate names)", len(names), len(cand), dup)
    return names


def name_network(cfg: Cfg, net: dict) -> dict:
    names = station_names(cfg)
    for s in net["stations"]:
        s["name"] = names.get(s["id"], s["name"])
    k = 0
    for ln in net["lines"]:
        if ln.get("existing"):
            continue
        cname, col = LINE_COLORS[k % len(LINE_COLORS)]
        k += 1
        ends = [names.get(ln["stations"][0], ""), names.get(ln["stations"][-1], "")]
        ln["name"] = f"{cname} Line"
        ln["color"] = col
        ln["description"] = f"{ends[0]} – {ends[1]}"
    return net
