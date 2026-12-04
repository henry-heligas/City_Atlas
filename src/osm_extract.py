"""Stage 1, step 2a: cut every sampled neighbourhood out of state-wide
OpenStreetMap files, so the street networks are read locally rather than
fetched one by one from the public Overpass servers (about 150 s per query
when tested, November 2026, and often refused).

For each state named in a sampled city's name, the Geofabrik extract is
downloaded once (data/raw/osm/) and read in three passes:
  1. node ids of every highway way;
  2. the locations of those nodes, kept if inside a neighbourhood's square
     (plus OSMnx's 500 m margin, so intersections on the edge keep their
     true number of streets);
  3. the highway ways touching a square, cut to the stretches inside it.
Each square is written as a small PBF (data/processed/osm_boxes/), one per
state it draws from. Every highway is kept; the network type is applied
when the graph is built, so a walk network needs no new extract.

    python src/osm_extract.py                # every state the sample needs
    python src/osm_extract.py --states DE IL # just these
"""
import argparse
import array
import json
import math
import time
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor, as_completed

import numpy as np
import osmium
import osmnx as ox
import pandas as pd

from common import append_csv, load_config
from fetch_inputs import download

GEOFABRIK_INDEX = "https://download.geofabrik.de/index-v1-nogeom.json"
MARGIN_M = 500          # the buffer OSMnx's graph_from_polygon downloads
CELL_DEG = 0.02         # grid cell for finding which squares a node is in


def box_id(uace, point, tract):
    return f"{uace}_{int(point):02d}_{tract}"


def state_urls(cfg):
    path = cfg["paths"]["raw"] / "osm" / "geofabrik_index.json"
    download(GEOFABRIK_INDEX, path)
    urls = {}
    for f in json.load(open(path))["features"]:
        p = f["properties"]
        for code in p.get("iso3166-2", []):
            if code.startswith("US-"):
                urls[code[3:]] = p["urls"]["pbf"]
    return urls


def sample_states(cities):
    return sorted({s for n in cities["name"] for s in n.rsplit(", ", 1)[1].split("--")})


def build_boxes(points, half_m):
    """(left, bottom, right, top) of each square plus margin, as OSMnx draws it."""
    boxes = np.array([ox.utils_geo.bbox_from_point((lat, lon), dist=half_m + MARGIN_M)
                      for lat, lon in zip(points["lat"], points["lon"])])
    grid = defaultdict(list)
    for i, (l, b, r, t) in enumerate(boxes):
        for gy in range(math.floor(b / CELL_DEG), math.floor(t / CELL_DEG) + 1):
            for gx in range(math.floor(l / CELL_DEG), math.floor(r / CELL_DEG) + 1):
                grid[(gy, gx)].append(i)
    return boxes, dict(grid)


def runs_inside(refs, inside):
    """Stretches of consecutive nodes for which inside(ref) is true."""
    runs, cur = [], []
    for r in refs:
        if inside(r):
            cur.append(r)
        else:
            if len(cur) >= 2:
                runs.append(cur)
            cur = []
    if len(cur) >= 2:
        runs.append(cur)
    return runs


def process_state(pbf, state, ids, boxes, grid, out_dir):
    t0 = time.time()
    highway = osmium.filter.KeyFilter("highway")

    refs = array.array("q")
    for w in osmium.FileProcessor(str(pbf), osmium.osm.WAY).with_filter(highway):
        refs.extend(n.ref for n in w.nodes)
    wanted = np.unique(np.frombuffer(refs, dtype=np.int64))
    del refs

    loc, in_boxes = {}, {}
    nodes = osmium.FileProcessor(str(pbf), osmium.osm.NODE).with_filter(
        osmium.filter.IdFilter(wanted))
    del wanted
    for n in nodes:
        lat, lon = n.location.lat, n.location.lon
        cand = grid.get((math.floor(lat / CELL_DEG), math.floor(lon / CELL_DEG)))
        if not cand:
            continue
        hit = [i for i in cand
               if boxes[i, 0] <= lon <= boxes[i, 2] and boxes[i, 1] <= lat <= boxes[i, 3]]
        if hit:
            loc[n.id] = (lon, lat)
            in_boxes[n.id] = hit

    per_box = defaultdict(list)
    for w in osmium.FileProcessor(str(pbf), osmium.osm.WAY).with_filter(highway):
        refs = [n.ref for n in w.nodes]
        touched = {b for r in refs for b in in_boxes.get(r, ())}
        if not touched:
            continue
        tags = dict(w.tags)
        for b in touched:
            runs = runs_inside(refs, lambda r, b=b: b in in_boxes.get(r, ()))
            if len(runs) == 1 and len(runs[0]) == len(refs):
                per_box[b].append((w.id, refs, tags))
            else:   # cut at the square's edge: give each stretch its own (negative) id
                per_box[b].extend((-(w.id * 100 + k), run, tags) for k, run in enumerate(runs))

    for b, ways in per_box.items():
        node_ids = sorted({r for _, run, _ in ways for r in run})
        path = out_dir / f"{ids[b]}__{state}.osm.pbf"
        with osmium.SimpleWriter(str(path), overwrite=True) as wr:
            for nid in node_ids:
                wr.add_node(osmium.osm.mutable.Node(id=nid, location=loc[nid]))
            for wid, run, tags in ways:
                wr.add_way(osmium.osm.mutable.Way(id=wid, nodes=run, tags=tags))

    header = osmium.io.Reader(str(pbf), osmium.osm.NOTHING).header()
    snapshot = header.get("osmosis_replication_timestamp")
    print(f"  {state}: {len(per_box)} squares, {len(loc):,} nodes kept, "
          f"snapshot {snapshot}, {time.time() - t0:.0f} s", flush=True)
    # logged by the main process, so parallel workers never write one file at once
    return {"state": state, "file": pbf.name, "snapshot": snapshot, "squares": len(per_box)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--states", nargs="*", help="state codes (default: all the sample needs)")
    ap.add_argument("--downloads", type=int, default=3, help="parallel downloads")
    ap.add_argument("--force", action="store_true", help="redo states already extracted")
    ap.add_argument("--workers", type=int, default=2,
                    help="states read at once (California needs about 1 GB)")
    args = ap.parse_args()

    cfg = load_config()
    proc = cfg["paths"]["processed"]
    osm_dir = cfg["paths"]["raw"] / "osm"
    out_dir = proc / "osm_boxes"
    osm_dir.mkdir(parents=True, exist_ok=True)
    out_dir.mkdir(parents=True, exist_ok=True)

    cities = pd.read_csv(proc / "cities.csv", dtype={"uace": str})
    points = pd.read_csv(proc / "sample_points.csv", dtype={"uace": str, "tract_geoid": str})
    ids = [box_id(u, p, t) for u, p, t in
           zip(points["uace"], points["point"], points["tract_geoid"])]
    boxes, grid = build_boxes(points, cfg["network"]["half_width_m"])

    urls = state_urls(cfg)
    states = args.states or sample_states(cities)
    print(f"{len(points)} squares; states: {' '.join(states)}")

    log_path = proc / "osm_snapshots.csv"
    if log_path.exists() and not args.force:
        done = set(pd.read_csv(log_path)["state"])
        if done & set(states):
            print(f"already extracted, skipped (--force to redo): {' '.join(sorted(done & set(states)))}")
        states = [s for s in states if s not in done]
    failed = []
    # downloads and state passes overlap: a state is read as soon as it lands
    with ThreadPoolExecutor(args.downloads) as dl, ProcessPoolExecutor(args.workers) as work:
        fetched = {}
        for s in states:
            pbf = osm_dir / urls[s].rsplit("/", 1)[-1]
            fetched[dl.submit(download, urls[s], pbf)] = (s, pbf)
        passes = {}
        for fut in as_completed(fetched):
            s, pbf = fetched[fut]
            try:
                fut.result()
            except Exception as exc:   # one bad download must not stop the rest
                print(f"  {s}: download failed ({type(exc).__name__}); rerun to retry", flush=True)
                failed.append(s)
                continue
            passes[work.submit(process_state, pbf, s, ids, boxes, grid, out_dir)] = s
        for fut in as_completed(passes):
            try:
                append_csv(pd.DataFrame([fut.result()]), log_path)
            except Exception as exc:
                print(f"  {passes[fut]}: extraction failed: {type(exc).__name__}: {exc}", flush=True)
                failed.append(passes[fut])
    if failed:
        raise SystemExit(f"states not extracted: {' '.join(sorted(failed))} (rerun to retry)")


if __name__ == "__main__":
    main()
