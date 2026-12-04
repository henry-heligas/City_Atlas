"""Website pictures for the atlas: one text-free tile per sampled square and
per transit origin, light linework on a dark ground. Captions are page text.

Uses the study's own graph and drawing code (render.py), so a tile shows
exactly what was measured. Writes only to --out (default outputs/tiles/).

    .venv/bin/python src/tiles.py [--out DIR] [--only "Chicago, IL--IN"]

The pictures show OpenStreetMap data, so they carry the credit
"(c) OpenStreetMap contributors" (ODbL 1.0); the transit tiles also draw on
each agency's GTFS feed (data/processed/gtfs_feeds.csv).

Outputs: <slug>-sqNN.webp (NN = order by streets score, best first),
<slug>-transitN.webp, tiles.json (captions and review flags for every tile).
"""
import argparse, json, re, sys, time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

ap = argparse.ArgumentParser()
ROOT = Path(__file__).resolve().parents[1]
ap.add_argument("--out", default=str(ROOT / "outputs" / "tiles")); ap.add_argument("--only")
ap.add_argument("--labels-only", action="store_true", help="only (re)write the place names into an existing tiles.json")
ap.add_argument("--workers", type=int, default=6); ap.add_argument("--transit-workers", type=int, default=3)
args = ap.parse_args()
OUT = Path(args.out).resolve()

import numpy as np, pandas as pd, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection
from common import load_config
import render
from transit import transit_fingerprint

BG, LINE, FAINT = "#232326", "#ecebe4", "#48484a"
DEAD, FOUR = "#ff6a3d", "#c8f31d"                     # less connected: orange; more connected: acid green
REACH = ["#55555a", "#6b7a2c", "#a8c636", "#e9ff7a"]          # never .. all week
LONG_LINK_M = 6000   # less-frequent links longer than this (express, commuter rail) are drawn faint and dashed
FREQ_LINE, OTHER_LINE, LONG_LINE = "#f4f3ec", "#8f8f93", "#e0a030"
WEBP = {"quality": 80, "method": 6}


def config():
    cfg = load_config()
    real = cfg["paths"]["processed"]; shadow = OUT / "_scratch" / "processed"
    shadow.mkdir(parents=True, exist_ok=True)
    for p in real.iterdir():
        if p.name != "gtfs_tmp" and not (shadow / p.name).exists():
            try: (shadow / p.name).symlink_to(p)
            except FileExistsError: pass
    (shadow / "gtfs_tmp").mkdir(exist_ok=True)
    cfg["paths"]["processed"] = shadow
    return cfg


def place_names(cfg, sq, cities):
    """Each square's place: the municipality or census-designated place its centre
    lies in, else its county (not called unincorporated: in township states it is
    not). The state is added where the urban area spans states. Where
    OpenStreetMap names a district or neighbourhood near the centre, that too."""
    import geopandas as gpd
    raw = cfg["paths"]["raw"]
    g = gpd.GeoDataFrame(sq[["slug", "uace", "point", "tract_geoid"]].copy(), geometry=gpd.points_from_xy(sq["lon"], sq["lat"]), crs=4326)
    pl = gpd.read_file(raw / "cb_2023_us_place_500k.zip", columns=["NAME", "STATEFP", "STUSPS"]).to_crs(4326)
    abbr = dict(zip(pl["STATEFP"], pl["STUSPS"]))             # every state has places
    j = gpd.sjoin(g, pl[["NAME", "STUSPS", "geometry"]], how="left", predicate="within").drop_duplicates(["uace", "point"])
    l1 = pd.read_excel(raw / "list1_2023.xlsx", header=2, dtype=str).dropna(subset=["FIPS County Code"])
    county = dict(zip(l1["FIPS State Code"].str.zfill(2) + l1["FIPS County Code"].str.zfill(3), l1["County/County Equivalent"]))
    # 2020 tracts in Connecticut carry its former counties, which OMB's 2023 list no longer has
    county.update({"09001": "Fairfield County", "09003": "Hartford County", "09005": "Litchfield County", "09007": "Middlesex County",
                   "09009": "New Haven County", "09011": "New London County", "09013": "Tolland County", "09015": "Windham County"})
    hoods = neighbourhoods(cfg, sq)
    multi = {c["uace"]: "--" in c["name"].split(",")[-1] for c in cities.to_dict("records")}
    out = {}
    for r in j.itertuples():
        fips = r.tract_geoid[:5]
        if isinstance(r.NAME, str):
            name, state, kind = r.NAME, r.STUSPS, "place"
        else:
            if fips not in county: raise SystemExit(f"no county name for {fips}")
            name, state, kind = county[fips], abbr[fips[:2]], "county"
        rec = {"place": name + (f", {state}" if multi[r.uace] else ""), "place_kind": kind}
        h = hoods.get((r.uace, int(r.point)))
        if h and h.lower() != name.lower(): rec["neighbourhood"] = h
        out[(r.slug, int(r.point))] = rec
    return out


NOT_A_NEIGHBOURHOOD = re.compile(r"historic district|campground|mobile home|trailer|subdivision|apartments|condominium|\bphase\b|\bunit\b|\d", re.I)


def neighbourhoods(cfg, sq):
    """Nearest named OpenStreetMap district (place=suburb or quarter, within 1.5 km
    of the square's centre), else nearest neighbourhood (place=neighbourhood,
    within 1 km). Points, not boundaries: a nearby name, not a certified one."""
    import osmium
    from scipy.spatial import cKDTree
    pts = {"district": [], "neighbourhood": []}
    for f in sorted((cfg["paths"]["raw"] / "osm").glob("*.osm.pbf")):
        for n in osmium.FileProcessor(str(f), osmium.osm.NODE).with_filter(osmium.filter.KeyFilter("place")):
            p, name = n.tags.get("place"), n.tags.get("name")
            if name and p in ("suburb", "quarter", "neighbourhood") and not NOT_A_NEIGHBOURHOOD.search(name):
                pts["neighbourhood" if p == "neighbourhood" else "district"].append((n.location.lat, n.location.lon, name))
    lat, lon = sq["lat"].to_numpy(), sq["lon"].to_numpy()
    out = {}
    for kind, reach in (("neighbourhood", 1000), ("district", 1500)):       # district overwrites
        a = np.array([(p[0], p[1]) for p in pts[kind]])
        if not len(a): continue
        for i in range(len(sq)):                                           # local projection per square
            near = np.flatnonzero((np.abs(a[:, 0] - lat[i]) < 0.02) & (np.abs(a[:, 1] - lon[i]) < 0.03))
            if not len(near): continue
            d = np.hypot((np.radians(a[near, 1] - lon[i])) * 6371000 * np.cos(np.radians(lat[i])), np.radians(a[near, 0] - lat[i]) * 6371000)
            j = int(d.argmin())
            if d[j] <= reach: out[(sq["uace"].iloc[i], int(sq["point"].iloc[i]))] = pts[kind][near[j]][2]
    return out


def streets_job(cfg, city, rows):
    import osmnx as ox
    ox.settings.use_cache = True; ox.settings.cache_folder = str(cfg["paths"]["osmnx_cache"]); ox.settings.log_console = False
    hw = cfg["network"]["half_width_m"]; slug = city["slug"]; tiles = []
    for k, r in enumerate(rows):
        t = {"file": f"{slug}-sq{k:02d}.webp", "point": int(r["point"]), **{x: r[x] for x in
             ["location", "streets_score", "intersection_density", "share_4way", "share_dead_end", "route_circuity"]}}
        try:
            Gu, c = render.street_graph(cfg, r)
        except Exception as e:
            t["file"] = None; t["flag"] = f"no drawing: {str(e)[:80]}"; tiles.append(t); continue
        segs, ends = render.edge_lines(Gu)
        inner = [render.inside_square(s, c, hw) for s in segs]
        fig = plt.figure(figsize=(5, 5), dpi=100, facecolor=BG); ax = fig.add_axes([0, 0, 1, 1]); ax.set_facecolor(BG)
        ax.add_collection(LineCollection([s for s, i in zip(segs, inner) if not i], colors=FAINT, linewidths=0.8))
        ax.add_collection(LineCollection([s for s, i in zip(segs, inner) if i], colors=LINE, linewidths=1.3, capstyle="round"))
        n_in = 0
        for colour, lo, hi, size in [(DEAD, 1, 1, 22), (FOUR, 4, 99, 24)]:
            ns = [n for n, d in Gu.nodes(data=True) if d.get("street_count") is not None and lo <= d["street_count"] <= hi
                  and abs(d["x"] - c[0]) <= hw and abs(d["y"] - c[1]) <= hw]
            n_in += len(ns)
            ax.scatter([Gu.nodes[n]["x"] for n in ns], [Gu.nodes[n]["y"] for n in ns], s=size, color=colour, edgecolor=BG, linewidth=0.5, zorder=3)
        m = hw + 180; ax.set_xlim(c[0] - m, c[0] + m); ax.set_ylim(c[1] - m, c[1] + m); ax.set_aspect("equal"); ax.axis("off")
        fig.savefig(OUT / t["file"], facecolor=BG, pil_kwargs=WEBP); plt.close(fig)
        if sum(inner) < 15: t["flag"] = f"sparse: {sum(inner)} street segments in the square"
        t["segments"] = int(sum(inner))
        tiles.append(t)
    return slug, tiles


def transit_job(cfg, city, feed_ids, points, tracts, ring_w, ref, fp, rows, shapes):
    # render.py's colours, set for the dark ground in this worker process only
    render.UA_FILL, render.CENTRAL_FILL, render.MINOR, render.INK, render.ORANGE_D = "#2e2e31", "#3c3c41", "#5c5c5f", LINE, DEAD
    render.REACH_COLOURS = REACH
    slug = city["slug"]; t = cfg["transit"]
    keep, pts_out, _ = render.transit_city(cfg, city, feed_ids, points, tracts, ring_w, ref, fp)
    if not keep: return slug, [], "no usable feed"
    periods = list(t["periods"]); plane, txy, ua_rings, c_rings = render.city_frame(city["uace"], tracts, shapes)
    cor = render.week_corridors(keep, periods); pts = points.reset_index(drop=True)
    wk = pts_out[pts_out["period"] == "week"].set_index("point"); picks = render.pick_origins(rows)
    oxy = [plane.xy([pts.loc[pts["point"] == p["point"], "lat"].iloc[0]], [pts.loc[pts["point"] == p["point"], "lon"].iloc[0]])[0] for _, p in picks]
    rr = t["reach_band_km"][1] * 1000 * 1.12; xs, ys = [o[0] for o in oxy], [o[1] for o in oxy]
    cx, cy, half = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, max(max(xs) - min(xs), max(ys) - min(ys)) / 2 + rr
    extent = (cx - half, cx + half, cy - half, cy + half); out = []
    n_freq = int((cor["w"] >= t["frequent_per_hour"]).sum())
    for j, ((label, p), o) in enumerate(zip(picks, oxy)):
        fig = plt.figure(figsize=(7, 7), dpi=110, facecolor=BG); ax = fig.add_axes([0, 0, 1, 1]); ax.set_facecolor(BG)
        i = int(np.flatnonzero(pts["point"].to_numpy() == p["point"])[0])
        render.draw_transit(ax, plane, keep, periods, i, o, txy, cor, ua_rings, c_rings, extent, cfg)
        n_long = 0
        for col in list(ax.collections):
            if isinstance(col, LineCollection):
                freq = col.get_linewidths()[0] >= 1
                if not freq:
                    segs = col.get_segments(); is_long = [np.hypot(*(s[-1] - s[0])) > LONG_LINK_M for s in segs]
                    n_long = sum(is_long); col.set_segments([s for s, l in zip(segs, is_long) if not l])
                    ax.add_collection(LineCollection([s for s, l in zip(segs, is_long) if l], colors=LONG_LINE, linewidths=0.6,
                                                     linestyles=[(0, (1.5, 3.5))], alpha=0.5, zorder=2.5))
                col.set_linewidth(0.9 if freq else 0.5); col.set_color(FREQ_LINE if freq else OTHER_LINE)
            elif len(col.get_offsets()): col.set_edgecolor(BG)
        for txt in ax.texts: txt.set_fontsize(13)
        f = f"{slug}-transit{j}.webp"
        fig.savefig(OUT / f, facecolor=BG, pil_kwargs=WEBP); plt.close(fig)
        out.append({"file": f, "label": label, "point": int(p["point"]), "score": float(p["transit_score"]),
                    "reach": float(wk.loc[p["point"], "transit_reach"]), "long_links_dashed": int(n_long), "frequent_links": n_freq})
    return slug, out, ""


def main():
    t0 = time.time(); OUT.mkdir(parents=True, exist_ok=True)
    cfg = config(); proc, rep = cfg["paths"]["processed"], cfg["paths"]["outputs"] / "report"
    cities = pd.DataFrame(json.loads((rep / "profiles" / "cities.json").read_text())["rows"])
    squares = pd.DataFrame(json.loads((rep / "profiles" / "squares.json").read_text())["rows"])
    pm = pd.read_csv(proc / "point_metrics.csv", dtype={"uace": str, "tract_geoid": str}).drop_duplicates(["uace", "point"], keep="last")
    sq = squares.merge(cities[["slug", "uace"]], on="slug").merge(pm[["uace", "point", "lat", "lon"]], on=["uace", "point"]).rename(columns={"tract": "tract_geoid"})
    todo = cities if not args.only else cities[cities["name"] == args.only]
    if todo.empty: raise SystemExit(f"no city named {args.only!r}")
    rows_of = lambda slug: sq[sq["slug"] == slug].sort_values(["streets_score", "point"], ascending=[False, True])
    names = place_names(cfg, sq, cities)
    if args.labels_only:
        d = json.loads((OUT / "tiles.json").read_text())
        for slug, v in d["cities"].items():
            for t in v["squares"]: t.update(names[(slug, t["point"])])
        (OUT / "tiles.json").write_text(json.dumps(d, indent=0))
        import shutil; shutil.rmtree(OUT / "_scratch", ignore_errors=True)
        print("place names written"); return
    res = {c["slug"]: {"name": c["name"]} for c in todo.to_dict("records")}

    with ProcessPoolExecutor(args.workers) as pool:
        futs = [pool.submit(streets_job, cfg, c, rows_of(c["slug"]).to_dict("records")) for c in todo.to_dict("records")]
        for i, f in enumerate(as_completed(futs), 1):
            slug, tiles = f.result()
            for t in tiles: t.update(names[(slug, t["point"])])
            res[slug]["squares"] = tiles
            print(f"  streets {i}/{len(futs)} {slug}", flush=True)

    t = cfg["transit"]; ref = np.datetime64(str(t["reference_date"]), "D"); fp = transit_fingerprint(cfg)
    points = pd.read_csv(proc / "sample_points.csv", dtype={"uace": str, "tract_geoid": str})
    tracts = pd.read_csv(proc / "tracts.csv", dtype={"uace": str, "tract_geoid": str})
    feeds = pd.read_csv(proc / "gtfs_feeds.csv", dtype={"uace": str})
    ring_w = pd.read_csv(proc / "transit_ring_weights.csv")["weight"].to_numpy()
    shapes = render.city_shapes(cfg, set(todo["uace"]))
    nf = feeds.groupby("uace").size()
    order = todo.assign(nf=todo["uace"].map(nf).fillna(0)).sort_values("nf", ascending=False)
    with ProcessPoolExecutor(args.transit_workers) as pool:
        futs = []
        for c in order.to_dict("records"):
            u = c["uace"]
            futs.append(pool.submit(transit_job, cfg, c, list(feeds.loc[feeds["uace"] == u, "id"]), points[points["uace"] == u],
                                    tracts[tracts["uace"] == u], ring_w, ref, fp, rows_of(c["slug"]),
                                    (shapes[0].loc[shapes[0].index == u], {u: shapes[1].get(u)})))
        for i, f in enumerate(as_completed(futs), 1):
            slug, out, note = f.result(); res[slug]["transit"] = out
            if note: res[slug]["transit_flag"] = note
            print(f"  transit {i}/{len(futs)} {slug} {note}", flush=True)

    def clean(o):                      # NaN is not JSON: an unmeasured value is null
        if isinstance(o, float) and np.isnan(o): return None
        if isinstance(o, dict): return {k: clean(v) for k, v in o.items()}
        if isinstance(o, list): return [clean(v) for v in o]
        return o.item() if isinstance(o, np.generic) else o
    (OUT / "tiles.json").write_text(json.dumps(clean({"long_link_m": LONG_LINK_M, "cities": dict(sorted(res.items()))}), indent=0, allow_nan=False))
    import shutil; shutil.rmtree(OUT / "_scratch", ignore_errors=True)
    print(f"done in {time.time() - t0:.0f} s", flush=True)


if __name__ == "__main__":
    main()
