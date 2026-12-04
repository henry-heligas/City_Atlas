"""GIS export: one GeoPackage of what the atlas measured, so that people who
work in QGIS or ArcGIS can check it without running the code.

It rebuilds the street graphs src/render.py draws, from the local
OpenStreetMap extracts, and writes their geometry with the published measures
attached, instead of a picture. Two checks run as it goes: in every square,
the nodes it marks in_square must number n_nodes and the merged intersections
must number n_intersections (point_metrics.csv). With --transit it also
rebuilds each urban area's transit graph from the GTFS schedules, as render.py
does, and checks its week reach against transit_points.csv. The release file
leaves transit out until each agency's terms are checked.

    python src/export_gpkg.py                  # release: outputs/gis/city_connectivity_atlas.gpkg
    python src/export_gpkg.py --transit        # with the two transit layers
    python src/export_gpkg.py --only "Madison, WI" --out /tmp/madison.gpkg

Layers (EPSG:4326), rows in order of urban area (UACE) and square:
  urban_areas            polygons  the 100 urban areas with index, pillars, ranks and driving
  sample_squares         polygons  the 20 two-km squares per urban area with their street and transit measures
  street_segments        lines     streets in each square and its 500 m margin, with the detour ratio drawn in the atlas
  intersections          points    street nodes with the number of streets meeting there
  counted_intersections  points    the merged intersections indicator A1 counts
  tracts                 points    census tract centres with population and share near frequent transit
  transit_corridors      lines     (--transit) stop-to-next-stop links, departures an hour over the service week
  transit_stops          points    (--transit) stops used, flagged if any rail route serves them
  layer_notes            table     what every layer and column means, its source and licence

The file is offered as a whole under the Open Database License 1.0,
(c) OpenStreetMap contributors. Its Census geometry is public domain.
"""
import argparse
import json
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import geopandas as gpd
import numpy as np
import osmnx as ox
import pandas as pd
import pyogrio
from shapely.geometry import LineString, Point, box

import render
from common import ROOT, load_config
from connectivity import graph_local
from osm_extract import box_id
from transit import transit_fingerprint

OUT = ROOT / "outputs" / "gis" / "city_connectivity_atlas.gpkg"
ODBL = "Open Database License (ODbL) 1.0, (c) OpenStreetMap contributors"
FEEDS = ("each transit agency's own terms also apply (the feeds are listed in data/processed/gtfs_feeds.csv, "
         "with licence links where the Mobility Database catalogue gives them)")


def streets_job(cfg, city, rows):
    """Segments, nodes and merged intersections of one urban area's squares, as lon/lat frames,
    with any square whose counts differ from point_metrics.csv reported."""
    ox.settings.use_cache = True
    ox.settings.cache_folder = str(cfg["paths"]["osmnx_cache"])
    ox.settings.log_console = False
    hw = cfg["network"]["half_width_m"]
    segs, nodes, squares, counted_pts, problems = [], [], [], [], []
    for r in rows:
        try:
            # as render.street_graph, but keeping the graph cut to the square: its nodes are the ones the study counted
            G, G_buff = graph_local(r["lat"], r["lon"], cfg["network"], cfg["paths"]["processed"] / "osm_boxes",
                                    box_id(r["uace"], r["point"], r["tract_geoid"]))
            Gp = ox.project_graph(G_buff)
            cp, _ = ox.projection.project_geometry(Point(r["lon"], r["lat"]), to_crs=Gp.graph["crs"])
            Gu, c, counted = ox.convert.to_undirected(Gp), (cp.x, cp.y), set(G.nodes)
            # indicator A1 counts these: intersections of the cut square, merged where closer than the tolerance
            merged = ox.consolidate_intersections(ox.project_graph(G, to_crs=Gp.graph["crs"]),
                                                  tolerance=cfg["network"]["consolidate_tolerance_m"],
                                                  rebuild_graph=False, dead_ends=False)
        except Exception as e:
            # the square is still published, without streets, and the reason is given in export_note
            cp, crs = ox.projection.project_geometry(Point(r["lon"], r["lat"]))
            sq = gpd.GeoDataFrame([{"point": r["point"], "export_note": str(e)[:120]}],
                                  geometry=[box(cp.x - hw, cp.y - hw, cp.x + hw, cp.y + hw)], crs=crs).to_crs(4326)
            squares.append(sq)
            problems.append(f"{city['name']} square {r['point']}: no street graph ({str(e)[:80]})")
            continue
        crs = Gu.graph["crs"]
        field = render.detour_field(Gu, c, cfg["network"])
        lines, ends = render.edge_lines(Gu)
        rec = []
        for pts, (u, v), (_, _, d) in zip(lines, ends, Gu.edges(data=True)):
            vals = [field.get(u, np.nan), field.get(v, np.nan)]
            det = float(np.nanmean(vals)) if not np.isnan(vals).all() else None
            hwy, nm = d.get("highway"), d.get("name")
            rec.append({"point": r["point"], "in_square": u in counted and v in counted,
                        "length_m": round(float(d.get("length", 0)), 1),
                        "detour_ratio": None if det is None else round(det, 3),
                        # a simplified street merges ways and lists their tags in no fixed order: sort them
                        "highway": "; ".join(sorted(map(str, hwy))) if isinstance(hwy, list) else hwy,
                        "name": "; ".join(sorted(map(str, nm))) if isinstance(nm, list) else nm,
                        "geometry": LineString(pts)})
        if rec:
            segs.append(gpd.GeoDataFrame(rec, crs=crs).to_crs(4326))
        nrec = []
        for n, d in Gu.nodes(data=True):
            f, k = field.get(n, np.nan), d.get("street_count")
            kind = None if k is None else "dead end" if k == 1 else "3-way" if k == 3 else "4-way or more" if k >= 4 else "other"
            nrec.append({"point": r["point"], "in_square": n in counted, "street_count": k, "kind": kind,
                         "detour_ratio": None if np.isnan(f) else round(float(f), 3), "geometry": Point(d["x"], d["y"])})
        if nrec:
            nodes.append(gpd.GeoDataFrame(nrec, crs=crs).to_crs(4326))
        if len(merged):
            counted_pts.append(gpd.GeoDataFrame({"point": [r["point"]] * len(merged)}, geometry=list(merged),
                                                crs=crs).to_crs(4326))
        squares.append(gpd.GeoDataFrame([{"point": r["point"], "export_note": None}],
                                        geometry=[box(c[0] - hw, c[1] - hw, c[0] + hw, c[1] + hw)], crs=crs).to_crs(4326))
        # the two checks against the published counts
        if len(counted) != r["n_nodes"] or len(merged) != r["n_intersections"]:
            problems.append(f"{city['name']} square {r['point']}: {len(counted)} nodes and {len(merged)} intersections, "
                            f"published {r['n_nodes']} and {r['n_intersections']}")
    tag = lambda d: d.assign(uace=city["uace"], urban_area=city["name"])
    cat = lambda xs: tag(pd.concat(xs, ignore_index=True)) if xs else None
    return cat(segs), cat(nodes), cat(squares), cat(counted_pts), problems


def transit_job(cfg, city, feeds, points, tracts, ring_w, ref, fp):
    """One urban area's corridors and stops, and whether its rebuilt week reach equals the published one."""
    keep, pts_out, _ = render.transit_city(cfg, city, feeds, points, tracts, ring_w, ref, fp)
    if not keep:
        return None, None, None
    pub = pd.read_csv(cfg["paths"]["processed"] / "transit_points.csv", dtype={"uace": str})
    pub = pub[(pub["uace"] == city["uace"]) & (pub["period"] == "week")].set_index("point")["transit_reach"]
    mine = pts_out[pts_out["period"] == "week"].set_index("point")["transit_reach"]
    diff = (mine - pub.reindex(mine.index)).abs().max()
    problem = f"{city['name']}: rebuilt transit reach differs from transit_points.csv by {diff:.2g}" if not diff <= 1e-9 else None
    cor = render.week_corridors(keep, list(cfg["transit"]["periods"]))
    st = keep["stops"]                                  # lat, lon
    a, b, w = st[cor["stop"].to_numpy()], st[cor["nxt"].to_numpy()], cor["w"].to_numpy()
    lines = gpd.GeoDataFrame({"uace": city["uace"], "urban_area": city["name"], "departures_per_hour": np.round(w, 3),
                              "frequent": w >= cfg["transit"]["frequent_per_hour"]},
                             geometry=[LineString([(x[1], x[0]), (y[1], y[0])]) for x, y in zip(a, b)], crs=4326)
    used = np.unique(np.concatenate([cor["stop"].to_numpy(), cor["nxt"].to_numpy()]))
    stops = gpd.GeoDataFrame({"uace": city["uace"], "urban_area": city["name"], "rail": keep["stop_rail"][used]},
                             geometry=[Point(st[i, 1], st[i, 0]) for i in used], crs=4326)
    return lines, stops, problem


NOTES = [
    ("urban_areas", "", "The 100 largest US urban areas (2020 Census delineation). One polygon each, with every published measure.",
     "US Census Bureau TIGER/Line 2023; measures from this study", "ODbL 1.0 as part of this file; the boundaries are public domain"),
    ("urban_areas", "connectivity_index", "Average of the streets and transit pillars, in standard deviations from the average of the 100.", "", ""),
    ("urban_areas", "pillar_streets / pillar_transit", "Each pillar is the average of its indicators, standardised across the 100.", "", ""),
    ("urban_areas", "dvmt_per_capita", "Vehicle-miles per person per day, all vehicles driving in the urban area.", "FHWA Highway Statistics 2024, table HM-72", ""),
    ("sample_squares", "", "Twenty 2 km squares per urban area, centred on census tracts drawn with probability proportional to population. Street measures are taken inside the square.",
     "This study, from OpenStreetMap", ODBL),
    ("sample_squares", "intersection_density", "Intersections per square km (indicator A1).", "", ""),
    ("sample_squares", "share_4way / share_dead_end", "Share of nodes where four or more streets meet (A2) or one does (A3).", "", ""),
    ("sample_squares", "route_circuity", "Network distance over straight-line distance between random pairs 400 to 1,200 m apart in the square's inner part, capped at 4 (A4).", "", ""),
    ("sample_squares", "service_intensity / transit_reach / frequent_share", "Transit measures at the square's tract, service-week average (B1, B3, B2).", "", ""),
    ("sample_squares", "export_note", "Empty unless the square's street graph could not be rebuilt; then the reason.", "", ""),
    ("street_segments", "", "Drivable streets in each square and its 500 m margin, simplified to one line between intersections, exactly as measured.",
     "OpenStreetMap contributors, via Geofabrik state extracts", ODBL),
    ("street_segments", "in_square", "True if both ends are nodes the study counted in the 2 km square. Margin segments are used for routing only.", "", ""),
    ("street_segments", "detour_ratio", "Mean of the two end intersections' detour: network over straight-line distance to intersections 400 to 1,200 m away, capped at 4. This is the colouring on the atlas pictures. It shows where a square's circuity comes from and is not the A4 value itself.", "", ""),
    ("intersections", "", "Street nodes of the same networks. street_count is the number of streets meeting at the node; the study counts a node with three or more as an intersection. in_square marks the nodes the study counted (n_nodes).",
     "OpenStreetMap contributors", ODBL),
    ("counted_intersections", "", "The intersections indicator A1 counts: nodes of three or more streets inside the square, merged into one where they lie within 10 m of each other (a divided road or a roundabout counts once). The number per square is n_intersections.",
     "OpenStreetMap contributors", ODBL),
    ("tracts", "", "Census tract population centres in each urban area.", "US Census Bureau, 2020 Centers of Population; measures from this study",
     "ODbL 1.0 as part of this file; the centres are public domain"),
    ("tracts", "frequent_share", "Share of the tract's residents taken to be near frequent transit (indicator B2 input).", "", ""),
    ("tracts", "location", "central or suburb: whether the tract lies in a title city of the metro area.", "", ""),
]
TRANSIT_NOTES = [
    ("transit_corridors", "", "A straight link from each stop to the next stop any route serves from it. Not the route's street alignment.",
     "Transit agencies' published GTFS schedules, found through the Mobility Database", f"ODbL 1.0 as part of this file; {FEEDS}"),
    ("transit_corridors", "departures_per_hour", "Departures on the link, all routes together, averaged over the service week. frequent is 4 an hour or more.", "", ""),
    ("transit_stops", "", "Stops at either end of a corridor link, with location only. rail is true if any rail route serves the stop.",
     "Transit agencies' published GTFS schedules", f"ODbL 1.0 as part of this file; {FEEDS}"),
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(OUT))
    ap.add_argument("--only", help='one urban area, e.g. "Madison, WI"')
    ap.add_argument("--transit", action="store_true", help="add the transit layers (not in the release file yet)")
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--transit-workers", type=int, default=3)
    args = ap.parse_args()
    t0 = time.time()
    cfg = load_config()
    proc, rep = cfg["paths"]["processed"], cfg["paths"]["outputs"] / "report"
    prof = json.loads((rep / "profiles" / "cities.json").read_text())
    cities = pd.DataFrame(prof["rows"]).sort_values("uace", kind="mergesort")
    built = next((m["value"] for m in prof["meta"] if m["label"] == "Built"), "unknown")
    squares = pd.DataFrame(json.loads((rep / "profiles" / "squares.json").read_text())["rows"])
    pm = pd.read_csv(proc / "point_metrics.csv", dtype={"uace": str, "tract_geoid": str}).drop_duplicates(["uace", "point"], keep="last")
    sq = (squares.merge(cities[["slug", "uace"]], on="slug")
          .merge(pm[["uace", "point", "lat", "lon", "n_nodes", "n_intersections"]], on=["uace", "point"])
          .rename(columns={"tract": "tract_geoid"}).sort_values(["uace", "point"], kind="mergesort"))
    todo = cities if not args.only else cities[cities["name"] == args.only]
    if todo.empty:
        raise SystemExit(f"no urban area named {args.only!r}")

    out = Path(args.out)
    part = out.with_name(out.stem + ".partial.gpkg")   # written in full, then renamed
    out.parent.mkdir(parents=True, exist_ok=True)
    part.unlink(missing_ok=True)

    def put(gdf, layer):                           # a new layer is added to the file, an existing one extended
        if gdf is not None and len(gdf):
            pyogrio.write_dataframe(gdf, part, layer=layer, driver="GPKG", append=part.exists())

    # urban areas and tracts
    ua = gpd.read_file(cfg["paths"]["raw"] / "tl_2023_us_uac20.zip", columns=["UACE20"]).rename(columns={"UACE20": "uace"})
    ua = ua[ua["uace"].isin(todo["uace"])].to_crs(4326).merge(todo.drop(columns=["slug"]), on="uace")
    put(ua.sort_values("uace", kind="mergesort"), "urban_areas")
    tr = pd.read_csv(proc / "tracts.csv", dtype={"uace": str, "tract_geoid": str})
    tr = tr[tr["uace"].isin(todo["uace"])]
    tt = pd.read_csv(proc / "transit_tracts.csv", dtype={"uace": str, "tract_geoid": str})[["uace", "tract_geoid", "frequent_share"]]
    tl = pd.read_csv(proc / "tract_location.csv", dtype={"uace": str, "tract_geoid": str})[["uace", "tract_geoid", "location"]]
    trg = (tr.merge(tt, on=["uace", "tract_geoid"], how="left").merge(tl, on=["uace", "tract_geoid"], how="left")
           .merge(cities[["uace", "name"]].rename(columns={"name": "urban_area"}), on="uace")
           .sort_values(["uace", "tract_geoid"], kind="mergesort"))
    put(gpd.GeoDataFrame(trg.drop(columns=["lat", "lon"]), geometry=gpd.points_from_xy(trg["lon"], trg["lat"]), crs=4326), "tracts")
    print(f"urban_areas {len(ua)}; tracts {len(trg)}", flush=True)

    # streets: run in parallel, written in UACE order as each urban area's turn comes
    problems, sq_geo, n = [], [], {"street_segments": 0, "intersections": 0, "counted_intersections": 0}
    with ProcessPoolExecutor(args.workers) as pool:
        futs = [(c, pool.submit(streets_job, cfg, c, sq[sq["uace"] == c["uace"]].to_dict("records")))
                for c in todo.to_dict("records")]
        for i, (c, f) in enumerate(futs, 1):
            segs, nodes, sqg, cnt, probs = f.result()
            for gdf, layer in ((segs, "street_segments"), (nodes, "intersections"), (cnt, "counted_intersections")):
                put(gdf, layer)
                n[layer] += 0 if gdf is None else len(gdf)
            sq_geo.append(sqg)
            problems += probs
            print(f"  streets {i}/{len(futs)} {c['name']}" + (f"  {len(probs)} problem(s)" if probs else ""), flush=True)
    sqg = pd.concat(sq_geo, ignore_index=True)
    attrs = sq.drop(columns=["lat", "lon"]).merge(
        pm.drop(columns=["tract_geoid", "error", "fingerprint", "n_nodes", "n_intersections",
                         "intersection_density", "share_4way", "share_dead_end", "route_circuity"], errors="ignore"),
        on=["uace", "point"], how="left")
    sqg = gpd.GeoDataFrame(sqg.merge(attrs, on=["uace", "point"], how="left"), geometry="geometry", crs=4326)
    put(sqg.sort_values(["uace", "point"], kind="mergesort"), "sample_squares")
    print(f"sample_squares {len(sqg)}; " + "; ".join(f"{k} {v}" for k, v in n.items()), flush=True)

    # transit (optional): run largest first, written in UACE order at the end
    if args.transit:
        t = cfg["transit"]
        ref, fp = np.datetime64(str(t["reference_date"]), "D"), transit_fingerprint(cfg)
        points = pd.read_csv(proc / "sample_points.csv", dtype={"uace": str, "tract_geoid": str})
        feeds = pd.read_csv(proc / "gtfs_feeds.csv", dtype={"uace": str})
        ring_w = pd.read_csv(proc / "transit_ring_weights.csv")["weight"].to_numpy()
        order = todo.assign(nf=todo["uace"].map(feeds.groupby("uace").size()).fillna(0)).sort_values("nf", ascending=False)
        res = {}
        with ProcessPoolExecutor(args.transit_workers) as pool:
            futs = {c["uace"]: pool.submit(transit_job, cfg, c, list(feeds.loc[feeds["uace"] == c["uace"], "id"]),
                                           points[points["uace"] == c["uace"]], tr[tr["uace"] == c["uace"]], ring_w, ref, fp)
                    for c in order.to_dict("records")}
            for i, (u, f) in enumerate(futs.items(), 1):
                res[u] = f.result()
                print(f"  transit {i}/{len(futs)} {u}", flush=True)
        for u in sorted(res):
            lines, stops, problem = res[u]
            put(lines, "transit_corridors")
            put(stops, "transit_stops")
            if problem:
                problems.append(problem)

    checks = ("In every square, the nodes marked in_square number n_nodes and the merged intersections number "
              "n_intersections (point_metrics.csv)")
    if args.transit:
        checks += "; every urban area's rebuilt transit reach equals transit_points.csv"
    file_row = ("(file)", "", f"City connectivity atlas, GIS export, built {time.strftime('%Y-%m-%d')} by src/export_gpkg.py "
                f"from the study's data dated {built}. Checks: "
                + (checks + "." if not problems else "FAILED: " + "; ".join(problems[:20])),
                "This study; OpenStreetMap contributors; US Census Bureau" + ("; transit agencies' GTFS schedules" if args.transit else ""),
                "The whole file: " + ODBL + ". Census geometry in it is public domain."
                + (" The transit layers come from agencies' schedules, so " + FEEDS + "." if args.transit else ""))
    notes = pd.DataFrame([file_row, *NOTES, *(TRANSIT_NOTES if args.transit else [])],
                         columns=["layer", "column", "meaning", "source", "licence"])
    pyogrio.write_dataframe(notes, part, layer="layer_notes", driver="GPKG", append=True)
    part.replace(out)
    print(f"done in {time.time() - t0:.0f} s; {out} {out.stat().st_size / 1e6:.0f} MB; problems: {problems or 'none'}", flush=True)
    if problems:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
