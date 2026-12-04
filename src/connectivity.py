"""Stage 1, step 2: measure street-network connectivity in each sampled
neighbourhood, then average to cities (index pillar A; src/index.py
combines the pillars).

Each neighbourhood is a square around a sampled tract's population centre.
Its streets come from the local extracts made by src/osm_extract.py
(network.source: local), or from the Overpass API through OSMnx
(network.source: overpass; cached in cache/osmnx, but slow).

Resumable: one row per neighbourhood is appended as it is measured, tagged
with a fingerprint of the network settings and this file's METHOD. A rerun
skips rows with the current fingerprint and recomputes the rest (rows from
an older method, failed squares, half-written lines). Each square draws its
circuity origins from its own seed, so a value never depends on the order
squares were measured in, on resumes, or on --only.

Writes
    data/processed/point_metrics.csv   one row per neighbourhood
    data/processed/city_metrics.csv    one row per city

    python src/connectivity.py                       # everything (~1 s a square per worker)
    python src/connectivity.py --cities 2 --points 3 # quick check
    python src/connectivity.py --only "Chicago, IL--IN"
    python src/connectivity.py --aggregate           # rebuild city_metrics.csv only
"""
import argparse
import math
import time
from concurrent.futures import ProcessPoolExecutor, as_completed

import networkx as nx
import numpy as np
import osmium
import osmnx as ox
import pandas as pd
from shapely.geometry import Point

from common import append_csv, fingerprint, load_config, load_resumable, write_csv_atomic
from osm_extract import MARGIN_M, box_id

# Bump when the measurement changes, so resume recomputes every square.
METHOD = "2026-11-26 circuity on square+margin, capped detours, per-square seeds"

METRICS = [
    "n_nodes", "n_intersections", "intersection_density", "street_density_km",
    "streets_per_node", "share_4way", "share_dead_end", "link_node_ratio",
    "meshedness", "route_circuity", "route_circuity_connected",
    "share_pairs_unreachable", "share_pairs_capped", "n_circuity_pairs",
    "orientation_entropy",
]
# Averaged to the city as geometric means: circuity is a ratio >= 1 with a
# long right tail, so a few extreme squares dominated the arithmetic mean.
GEOMETRIC = ["route_circuity", "route_circuity_connected"]
KEYS = ["uace", "point", "tract_geoid"]


def connectivity_fingerprint(cfg):
    return fingerprint(cfg, ["network", "sample.seed"], METHOD)


def square_rng(cfg, uace, point):
    """The square's own random stream: same origins whatever else ran first."""
    return np.random.default_rng([int(cfg["sample"]["seed"]), int(uace), int(point)])


def simple_weighted(Gu):
    """Undirected simple graph, shortest parallel edge kept, no self-loops."""
    W = nx.Graph()
    W.add_nodes_from(Gu.nodes)
    for u, v, d in Gu.edges(data=True):
        if u == v:
            continue
        length = d["length"]
        if not W.has_edge(u, v) or length < W[u][v]["length"]:
            W.add_edge(u, v, length=length)
    return W


def route_circuity(W, xy, centre, net, rng):
    """Network distance / straight-line distance over node pairs inside the
    inner square, routed on W (the square plus its margin). Ratio of sums,
    so long pairs weigh more, as trips do.

    Returns (capped, connected, share_unreachable, share_capped, pairs):
      capped     each pair's network distance limited to detour_cap x its
                 straight line; a pair with no route counts at the cap (the
                 index uses this one)
      connected  pairs with a route only, uncapped (the old definition)
    """
    c = net["circuity"]
    cap = c["detour_cap"]
    half = c["inner_fraction"] * net["half_width_m"]
    inner = xy[(np.abs(xy["x"] - centre[0]) <= half) & (np.abs(xy["y"] - centre[1]) <= half)]
    inner = inner.sort_index()      # a fixed order, so the seed fixes the origins
    if len(inner) < 2:
        return math.nan, math.nan, math.nan, math.nan, 0
    ids = inner.index.to_numpy()
    origins = rng.choice(ids, size=min(c["origins"], len(ids)), replace=False)
    pos = inner[["x", "y"]].to_numpy()
    capped_sum = line_sum = conn_net = conn_line = 0.0
    pairs = unreachable = capped = 0
    for o in origins:
        reach = nx.single_source_dijkstra_path_length(W, o, weight="length")
        ox_, oy_ = xy.at[o, "x"], xy.at[o, "y"]
        straight = np.hypot(pos[:, 0] - ox_, pos[:, 1] - oy_)
        keep = (straight >= c["min_m"]) & (straight <= c["max_m"])
        for d, s in zip(ids[keep], straight[keep]):
            pairs += 1
            line_sum += s
            nd = reach.get(d)
            if nd is None:
                unreachable += 1
                capped += 1
                capped_sum += cap * s
                continue
            conn_net += nd
            conn_line += s
            if nd >= cap * s:
                capped += 1
            capped_sum += min(nd, cap * s)
    if not pairs:
        return math.nan, math.nan, math.nan, math.nan, 0
    return (capped_sum / line_sum, conn_net / conn_line if conn_line else math.nan,
            unreachable / pairs, capped / pairs, pairs)


def graph_overpass(lat, lon, net, box_dir=None, box=None):
    """The square and its margin from Overpass; the square cut from it keeps
    the street counts OSMnx computed on the larger graph."""
    G_buff = ox.graph_from_point((lat, lon), dist=net["half_width_m"] + MARGIN_M,
                                 dist_type="bbox", network_type=net["network_type"],
                                 simplify=True, retain_all=True)
    bbox = ox.utils_geo.bbox_from_point((lat, lon), dist=net["half_width_m"])
    return ox.truncate.truncate_graph_bbox(G_buff, bbox), G_buff


def graph_local(lat, lon, net, box_dir, box):
    """The square and its margin from the local extract (src/osm_extract.py):
    simplify the square plus its margin, count streets there, then cut to the
    square, as OSMnx's graph_from_polygon does. Returns (square, square+margin)."""
    frags = sorted(box_dir.glob(f"{box}__*.osm.pbf"))
    if not frags:
        raise FileNotFoundError(f"no extract for {box}: run src/osm_extract.py")
    path = frags[0] if len(frags) == 1 else merge_extracts(frags, box_dir / f"{box}.merged.osm.pbf")
    G_buff = ox.graph.graph_from_pbf(path, network_type=net["network_type"],
                                     simplify=True, retain_all=True)
    bbox = ox.utils_geo.bbox_from_point((lat, lon), dist=net["half_width_m"])
    G = ox.truncate.truncate_graph_bbox(G_buff, bbox)   # keeps street_count from G_buff
    if len(G) == 0:
        raise ValueError("no streets of this network type in the square")
    return G, G_buff


def merge_extracts(frags, out):
    """One file from a square's per-state extracts (squares on a state line).
    Rebuilt if any state extract is newer than the merged copy."""
    if out.exists() and out.stat().st_mtime >= max(f.stat().st_mtime for f in frags):
        return out
    nodes, ways = {}, {}
    for f in frags:
        for n in osmium.FileProcessor(str(f), osmium.osm.NODE):
            nodes[n.id] = (n.location.lon, n.location.lat)
        for w in osmium.FileProcessor(str(f), osmium.osm.WAY):
            ways[w.id] = ([x.ref for x in w.nodes], dict(w.tags))
    tmp = out.with_name(out.name + ".tmp.osm.pbf")
    with osmium.SimpleWriter(str(tmp), overwrite=True) as wr:
        for nid in sorted(nodes):
            wr.add_node(osmium.osm.mutable.Node(id=nid, location=nodes[nid]))
        for wid, (refs, tags) in ways.items():
            wr.add_way(osmium.osm.mutable.Way(id=wid, nodes=refs, tags=tags))
    tmp.replace(out)
    return out


def measure_point(G, G_buff, lat, lon, net, rng):
    hw = net["half_width_m"]
    Gp = ox.project_graph(G)
    crs = Gp.graph["crs"]
    centre_geom, _ = ox.projection.project_geometry(Point(lon, lat), to_crs=crs)
    centre = (centre_geom.x, centre_geom.y)

    # street_count is counted before the square is cut out, so nodes on
    # the cut edge keep their true number of streets
    sc = pd.Series(dict(Gp.nodes(data="street_count")), dtype=float)
    area_km2 = (2 * hw / 1000) ** 2
    inters = ox.consolidate_intersections(Gp, tolerance=net["consolidate_tolerance_m"],
                                          rebuild_graph=False, dead_ends=False)
    Gu = ox.convert.to_undirected(Gp)
    W = simple_weighted(Gu)
    n, e = W.number_of_nodes(), W.number_of_edges()
    comps = nx.number_connected_components(W)
    street_km = sum(d["length"] for _, _, d in Gu.edges(data=True)) / 1000

    # circuity: origins and destinations in the inner square, routes on the
    # square plus its margin, so a path is not cut off at the square's edge
    Gbp = ox.project_graph(G_buff, to_crs=crs)
    Wb = simple_weighted(ox.convert.to_undirected(Gbp))
    xy = pd.DataFrame({k: dict(Gbp.nodes(data=k)) for k in ("x", "y")})
    circ, circ_conn, unreach, capped, pairs = route_circuity(Wb, xy, centre, net, rng)

    try:
        Gb = ox.bearing.add_edge_bearings(ox.convert.to_undirected(G))
        entropy = ox.bearing.orientation_entropy(Gb, num_bins=36, weight="length")
    except Exception:  # bearings are a descriptor only; never fail a point on them
        entropy = math.nan

    return {
        "n_nodes": n,
        "n_intersections": len(inters),
        "intersection_density": len(inters) / area_km2,
        "street_density_km": street_km / area_km2,
        "streets_per_node": sc.mean(),
        "share_4way": (sc >= 4).mean(),
        "share_dead_end": (sc == 1).mean(),
        "link_node_ratio": e / n if n else math.nan,
        "meshedness": (e - n + comps) / (2 * n - 5) if n > 2 else math.nan,
        "route_circuity": circ,
        "route_circuity_connected": circ_conn,
        "share_pairs_unreachable": unreach,
        "share_pairs_capped": capped,
        "n_circuity_pairs": pairs,
        "orientation_entropy": entropy,
    }


# ---------------------------------------------------------------------------
# One square, run in a worker process
# ---------------------------------------------------------------------------
def init_worker(cache_folder):
    ox.settings.use_cache = True
    ox.settings.cache_folder = cache_folder
    ox.settings.requests_timeout = 180
    ox.settings.log_console = False


def measure_square(cfg, row, fp):
    """One row of point_metrics.csv; errors are recorded, never raised."""
    net = cfg["network"]
    build = graph_local if net["source"] == "local" else graph_overpass
    box_dir = cfg["paths"]["processed"] / "osm_boxes"
    rec = {"uace": row["uace"], "point": int(row["point"]), "tract_geoid": row["tract_geoid"],
           "lat": row["lat"], "lon": row["lon"], "error": ""}
    try:
        G, G_buff = build(row["lat"], row["lon"], net, box_dir,
                          box_id(row["uace"], row["point"], row["tract_geoid"]))
        rec.update(measure_point(G, G_buff, row["lat"], row["lon"], net,
                                 square_rng(cfg, row["uace"], row["point"])))
    except Exception as exc:  # no streets in the square, Overpass refusal, ...
        rec.update({m: math.nan for m in METRICS})
        rec["error"] = f"{type(exc).__name__}: {exc}"[:200]
    rec["fingerprint"] = fp        # last column: a half-written line lacks it
    return rec


def measure(cfg, cities, points, out_path, workers):
    fp = connectivity_fingerprint(cfg)
    prev = load_resumable(out_path, KEYS, fp, dtype={"uace": str, "tract_geoid": str},
                          drop_errors=True)
    done = set(zip(prev["uace"], prev["point"], prev["tract_geoid"])) if len(prev) else set()
    todo = points[[k not in done for k in zip(points["uace"], points["point"], points["tract_geoid"])]]
    names = cities.set_index("uace")["name"]
    print(f"{len(points) - len(todo)} neighbourhoods already measured (method {fp}), "
          f"{len(todo)} to go, {workers} worker(s)", flush=True)
    if todo.empty:
        return
    if cfg["network"]["source"] != "local" and workers > 1:
        print("  overpass source: one worker, to spare the public servers")
        workers = 1
    t0 = time.time()
    rows = todo.to_dict("records")
    with ProcessPoolExecutor(workers, initializer=init_worker,
                             initargs=(str(cfg["paths"]["osmnx_cache"]),)) as pool:
        futs = [pool.submit(measure_square, cfg, r, fp) for r in rows]
        for i, fut in enumerate(as_completed(futs), 1):
            rec = fut.result()
            append_csv(pd.DataFrame([rec]), out_path)   # written by this process only
            if rec["error"]:
                print(f"  failed {rec['uace']} point {rec['point']}: {rec['error']}", flush=True)
            if i % 100 == 0 or i == len(rows):
                rate = (time.time() - t0) / i
                print(f"  {i}/{len(rows)}  {names.get(rec['uace'], rec['uace'])}  "
                      f"({rate:.2f} s each overall, ~{rate * (len(rows) - i) / 60:.0f} min left)",
                      flush=True)


def aggregate(cfg, cities, point_path, out_path):
    fp = connectivity_fingerprint(cfg)
    pts = pd.read_csv(point_path, dtype={"uace": str, "tract_geoid": str, "fingerprint": str})
    pts = pts[pts["fingerprint"] == fp].drop_duplicates(KEYS, keep="last")
    ok = pts[pts["error"].isna() | (pts["error"] == "")]
    # Points were drawn in proportion to population, so a plain mean over a
    # city's points is its population-weighted mean.
    arith = [m for m in METRICS if m not in GEOMETRIC]
    city = ok.groupby("uace")[arith].mean()
    for m in GEOMETRIC:
        city[m] = np.exp(np.log(ok[m]).groupby(ok["uace"]).mean())
    city = city[METRICS]
    city["n_points"] = ok.groupby("uace").size()
    city["n_failed"] = pts.groupby("uace").size().sub(city["n_points"], fill_value=0)
    out = cities.merge(city.reset_index(), on="uace", how="inner")
    write_csv_atomic(out, out_path)
    print(f"{len(out)} cities -> {out_path}")
    cols = ["name", "population", "intersection_density",
            "share_4way", "share_dead_end", "route_circuity", "share_pairs_capped", "n_points"]
    print(out.sort_values("intersection_density", ascending=False)[cols]
          .to_string(index=False, float_format=lambda v: f"{v:.3f}"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cities", type=int, help="only the first N cities (by population)")
    ap.add_argument("--points", type=int, help="only the first N neighbourhoods per city")
    ap.add_argument("--only", help="one city, by its exact name in cities.csv")
    ap.add_argument("--aggregate", action="store_true", help="skip measuring; rebuild city_metrics.csv")
    ap.add_argument("--workers", type=int, default=6, help="squares measured at once")
    args = ap.parse_args()

    cfg = load_config()
    proc = cfg["paths"]["processed"]
    cfg["paths"]["osmnx_cache"].mkdir(parents=True, exist_ok=True)
    init_worker(str(cfg["paths"]["osmnx_cache"]))

    cities = pd.read_csv(proc / "cities.csv", dtype={"uace": str})
    points = pd.read_csv(proc / "sample_points.csv", dtype={"uace": str, "tract_geoid": str})
    if args.only:
        cities = cities[cities["name"] == args.only]
        if cities.empty:
            raise SystemExit(f"no city named {args.only!r} in cities.csv")
    if args.cities:
        cities = cities.head(args.cities)
    points = points[points["uace"].isin(cities["uace"])]
    if args.points:
        points = points[points["point"] < args.points]

    point_path = proc / "point_metrics.csv"
    if not args.aggregate:
        measure(cfg, cities, points, point_path, args.workers)
    all_cities = pd.read_csv(proc / "cities.csv", dtype={"uace": str})
    aggregate(cfg, all_cities, point_path, proc / "city_metrics.csv")


if __name__ == "__main__":
    main()
