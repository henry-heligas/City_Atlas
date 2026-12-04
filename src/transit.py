"""Transit layer, step 2: the transit indicators for each city (index pillar B,
docs/INDEX.md), from the published schedules (GTFS) of every feed serving it.

Time covered. Each feed is read over the `weeks` full weeks (Monday-Sunday)
of its own calendar nearest the fixed reference date (config `transit`),
and every trip is weighted by the average number of times it runs on a
weekday, a Saturday and a Sunday in those weeks. So holidays, Friday-only
trips and school-day services count in proportion, and a rerun on another
day reads the same service. The week is split into periods (config
`transit.periods`: weekday AM peak, midday, PM peak, evening; Saturday and
Sunday day and evening). Every indicator is measured in each period and the
periods are averaged, weighted by the hours each covers in a week.

B1  service intensity   departures an hour per km² in each sampled
                         neighbourhood's 2 km square
B2  frequent coverage   share of the city's residents (every tract, by
                         population) within walking distance of a stop with a
                         departure at least every 15 minutes towards one next
                         stop, all routes on that shared stretch combined
B3  transit reach       share of the residents living 3-15 km from each sampled
                         neighbourhood that it reaches door to door by transit
                         within 45 minutes (walk, wait, ride, transfer),
                         standardised for distance: the share is taken in each
                         distance ring and the rings averaged with fixed
                         weights, so a city is not penalised for having more of
                         its residents far out (transit_reach_raw: the plain share)
    (diagnostic)         transit_speed_kmh: population-weighted median of
                         straight-line km/h to the same tracts, unreachable
                         within the cap counted as 0

B3 runs on a frequency-based graph (the standard simplification of
schedule-based routing): stops and route-stops are nodes; boarding costs half
the route's headway at that stop, riding costs the scheduled time between
stops, transfers are walks of up to 400 m.

A departure published by two feeds (a regional aggregator repeats local
operators) is counted once for B1 and B2: where two feeds have departures
at the same place, second and route name, only the lower-numbered feed's
are kept. Departures from one feed are never merged with each other.

Resumable: a city is done when its row is in transit_cities.csv under the
current fingerprint (config `transit` + METHOD). Its rows in the other files
are written first, so on restart the rows of half-finished cities are dropped.

Writes
    data/processed/transit_points.csv       one row per (neighbourhood, period), period "week" = the average
    data/processed/transit_tracts.csv       per tract: share of service hours with a frequent stop in reach
    data/processed/transit_cities.csv       one row per city (week average, and each period)
    data/processed/gtfs_service_weeks.csv   which weeks each feed was read for, or why it failed
    data/processed/transit_ring_weights.csv the fixed ring weights for B3

    python src/transit.py                              # every city with feeds
    python src/transit.py --only "Chicago, IL--IN"     # one city (--redo to recompute it)
"""
import argparse
import shutil
import time
import traceback
import zipfile
from concurrent.futures import ProcessPoolExecutor, as_completed
from datetime import date

import numpy as np
import pandas as pd
import polars as pl
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components, dijkstra
from scipy.spatial import cKDTree

from common import append_csv, fingerprint, load_config, load_resumable, write_csv_atomic

# Bump when the measurement changes, so resume recomputes every city.
METHOD = "2026-11-26c full-service weeks, 8 periods, ring-standardised reach, copies of one service kept once"

GTFS_FILES = ["stops", "routes", "trips", "calendar", "calendar_dates", "stop_times"]
WEEKDAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
DAYTYPES = {"weekday": [0, 1, 2, 3, 4], "saturday": [5], "sunday": [6]}
INDICATORS = ["service_intensity", "frequent_coverage", "transit_reach"]


def transit_fingerprint(cfg):
    return fingerprint(cfg, ["transit", "network.half_width_m"], METHOD,
                       exclude=("transit.workers", "transit.parallel_downloads"))


def city_columns(cfg):
    """Every column of transit_cities.csv, in order (a city without feeds
    still gets them all, as NaN)."""
    cols = ["uace", "name", "feeds_used", "feeds_failed", "stops", *INDICATORS,
            "transit_reach_raw", "transit_speed_kmh", "weekly_departures",
            "duplicate_feed_pairs", "duplicate_events_dropped"]
    for p in cfg["transit"]["periods"]:
        cols += [f"{k}__{p}" for k in INDICATORS]
    return cols + ["seconds"]


def period_hours_per_week(p):
    """Hours a period covers in a week (a weekday period counts five times)."""
    return (p["hours"][1] - p["hours"][0]) * len(DAYTYPES[p["days"]])


def is_rail(route_type):
    """Basic and extended GTFS route types that are rail, ferry or cable."""
    t = route_type
    return (t.isin([0, 1, 2, 4, 5, 6, 7, 12]) | t.between(100, 199) | t.between(400, 499)
            | t.between(900, 1099) | t.between(1300, 1499))


# ---------------------------------------------------------------------------
# Reading one feed
# ---------------------------------------------------------------------------
def unpack(zip_path, tmp):
    """Extract the GTFS tables (some feeds nest them in a folder)."""
    tmp.mkdir(parents=True, exist_ok=True)
    found = {}
    with zipfile.ZipFile(zip_path) as z:
        # .txt is the standard; a few operators publish the tables as .csv
        for ext in (".txt", ".csv"):
            for member in z.namelist():
                base = member.rsplit("/", 1)[-1]
                stem = base[:-4] if base.endswith(ext) else None
                if stem in GTFS_FILES and stem not in found:
                    target = tmp / f"{stem}.txt"
                    with z.open(member) as src, open(target, "wb") as dst:
                        shutil.copyfileobj(src, dst)
                    found[stem] = target
    return found


def scan(path):
    lf = pl.scan_csv(path, infer_schema=False, encoding="utf8-lossy",
                     truncate_ragged_lines=True, quote_char='"')
    names = lf.collect_schema().names()
    clean = {n: n.replace("﻿", "").strip() for n in names}
    return lf.rename(clean).with_columns(pl.all().str.strip_chars())


def to_pandas(df):
    """polars -> pandas column by column (polars' own to_pandas needs pyarrow)."""
    return pd.DataFrame({c: df[c].to_numpy() for c in df.columns})


def seconds(col):
    parts = pl.col(col).str.split(":")
    part = lambda i: parts.list.get(i, null_on_oob=True).cast(pl.Int32, strict=False)
    return part(0) * 3600 + part(1) * 60 + part(2)


def gtfs_dates(s):
    return pd.to_datetime(s, format="%Y%m%d", errors="coerce").to_numpy("datetime64[D]")


def weekday_of(d):
    """Monday = 0 for numpy dates (1970-01-01 was a Thursday)."""
    return (d.astype("datetime64[D]").astype(np.int64) + 3) % 7


def service_weights(files, ref, n_weeks, max_age=None, full_share=0.75, horizon_weeks=52):
    """For each service_id, the average number of times it runs on a weekday,
    a Saturday and a Sunday, over the n_weeks full-service weeks nearest the
    reference date. Returns (weights, info); none if the nearest such week
    is more than max_age days from the reference date.

    Weeks are chosen from the service the feed actually runs, not from the
    dates its calendar.txt claims: some exports give every service a wide
    range and switch it on with calendar_dates from the publication date, so
    weeks inside the claimed range can carry no trips. A full-service week
    has at least full_share of the trips of the feed's busiest week; holiday
    weeks pass, the weeks before a feed starts and part-weeks at either end
    do not. Weeks are looked for within horizon_weeks of the reference date,
    else in the last horizon_weeks of the feed's calendar."""
    per_service = to_pandas(scan(files["trips"]).select("service_id").collect())["service_id"].value_counts()
    cal = (to_pandas(scan(files["calendar"]).collect()) if "calendar" in files
           else pd.DataFrame(columns=["service_id", *WEEKDAYS, "start_date", "end_date"]))
    cd = (to_pandas(scan(files["calendar_dates"]).collect()) if "calendar_dates" in files
          else pd.DataFrame(columns=["service_id", "date", "exception_type"]))
    for w in WEEKDAYS:
        if w not in cal:
            cal[w] = "0"
    for c in ("start_date", "end_date"):
        cal[c] = gtfs_dates(cal[c]) if c in cal else np.array([], "datetime64[D]")
    cd["date"] = gtfs_dates(cd["date"]) if "date" in cd else np.array([], "datetime64[D]")
    span = np.concatenate([cal["start_date"].to_numpy(), cal["end_date"].to_numpy(),
                           cd["date"].to_numpy()]).astype("datetime64[D]")
    span = span[~np.isnat(span)]
    if not len(span):
        return None, {"error": "no calendar dates"}
    lo, hi = span.min(), span.max()
    ref_monday = ref - np.timedelta64(int(weekday_of(ref)), "D")
    week = np.timedelta64(7, "D")
    first = lo + np.timedelta64(int((-weekday_of(lo)) % 7), "D")
    last = hi - np.timedelta64(int((weekday_of(hi) + 1) % 7), "D")    # the Sunday ending the last full week
    if last < first + np.timedelta64(6, "D"):
        return None, {"error": "calendar covers no full week"}
    # candidate weeks: within the horizon of the reference date, else the feed's last ones
    w0 = max(first, ref_monday - horizon_weeks * week)
    w1 = min(last - np.timedelta64(6, "D"), ref_monday + horizon_weeks * week)
    if w1 < w0:
        w1 = last - np.timedelta64(6, "D")
        w0 = max(first, w1 - horizon_weeks * week)
    mondays = w0 + np.arange(int((w1 - w0).astype(int)) // 7 + 1) * week

    sids = pd.Index(pd.unique(np.concatenate([cal["service_id"].astype(str).to_numpy(),
                                              cd["service_id"].astype(str).to_numpy()])))

    def active(days):
        """service x day: does the service run that day (calendar, then exceptions)."""
        dows = weekday_of(days)
        act = np.zeros((len(sids), len(days)), bool)
        if len(cal):
            r = sids.get_indexer(cal["service_id"].astype(str))
            flags = np.column_stack([cal[w].astype(str).str.strip().eq("1").to_numpy() for w in WEEKDAYS])
            on = (flags[:, dows] & (cal["start_date"].to_numpy()[:, None] <= days)
                  & (cal["end_date"].to_numpy()[:, None] >= days))
            np.logical_or.at(act, r, on)          # several rows may share a service_id
        if len(cd):
            dd = cd["date"].to_numpy()
            j = np.searchsorted(days, dd)
            jc = np.clip(j, 0, len(days) - 1)
            hit = (j < len(days)) & (days[jc] == dd)
            r = sids.get_indexer(cd["service_id"].astype(str))
            et = cd["exception_type"].astype(str).str.strip()
            add, rem = hit & et.eq("1").to_numpy(), hit & et.eq("2").to_numpy()
            act[r[add], jc[add]] = True           # exceptions apply on top of calendar
            act[r[rem], jc[rem]] = False
        return act

    # trips each candidate week; full-service weeks; the n nearest the reference
    cand_days = (mondays[:, None] + np.arange(7)).ravel()
    trips_per_sid = per_service.reindex(sids.astype(str)).fillna(0).to_numpy()
    weekly = (trips_per_sid @ active(cand_days)).reshape(len(mondays), 7).sum(axis=1)
    if weekly.max() <= 0:
        return None, {"error": "no service in the weeks searched"}
    full = mondays[weekly >= full_share * weekly.max()]
    gap = np.abs((full - ref_monday).astype(int))
    chosen = np.sort(full[np.lexsort((full, gap))[:n_weeks]])
    days = (chosen[:, None] + np.arange(7)).ravel()
    dows = weekday_of(days)
    act = active(days)
    w = pd.DataFrame(index=sids)
    for name, ds in DAYTYPES.items():
        m = np.isin(dows, ds)
        w[f"w_{name}"] = act[:, m].sum(axis=1) / m.sum()
    w = w[w.sum(axis=1) > 0]
    info = {"first_week": str(chosen[0]), "last_week": str(chosen[-1] + np.timedelta64(6, "D")),
            "weeks": len(chosen), "ref_gap_days": int(np.abs((chosen - ref_monday).astype(int)).min())}
    if max_age is not None and info["ref_gap_days"] > max_age:
        return None, {**info, "error": f"timetable more than {max_age} days from the reference date"}
    if w.empty:
        return None, {**info, "error": "no service in the chosen weeks"}
    return w, info


def read_feed(feed_id, zip_path, tmp, region, cfg, ref):
    """Stop events (one row per trip stop) inside region and the service
    hours, with each trip's weights by day type. Returns ((events, stops,
    route-directions), info); ids are integer codes local to the feed."""
    t = cfg["transit"]
    if not zipfile.is_zipfile(zip_path):
        return None, {"feed": feed_id, "error": "not a zip file"}
    files = unpack(zip_path, tmp / feed_id)
    try:
        if not {"stops", "routes", "trips", "stop_times"} <= files.keys():
            return None, {"feed": feed_id, "error": "missing tables"}
        weights, info = service_weights(files, ref, t["weeks"], t.get("max_feed_age_days"))
        if weights is None:
            return None, {"feed": feed_id, **info}
        wpl = pl.DataFrame({"service_id": weights.index.tolist(),
                            **{c: weights[c].to_numpy(np.float32) for c in weights.columns}})
        s0 = min(p["hours"][0] for p in t["periods"].values()) * 3600
        s1 = (max(p["hours"][1] for p in t["periods"].values()) + 1) * 3600  # +1 h: last rides end

        stops = (scan(files["stops"]).select("stop_id", "stop_lat", "stop_lon")
                 .with_columns(pl.col("stop_lat").cast(pl.Float64, strict=False),
                               pl.col("stop_lon").cast(pl.Float64, strict=False))
                 .filter(pl.col("stop_lat").is_between(region[1], region[3])
                         & pl.col("stop_lon").is_between(region[0], region[2]))
                 .collect().unique("stop_id", keep="first", maintain_order=True)
                 .with_row_index("stop"))
        if stops.height == 0:
            return None, {"feed": feed_id, **info, "error": "no stops in the city"}
        rnames = scan(files["routes"]).collect_schema().names()

        def nonempty(c):
            if c not in rnames:
                return pl.lit(None, dtype=pl.String)
            return pl.when(pl.col(c).is_not_null() & (pl.col(c) != "")).then(pl.col(c))
        # the name a rider sees, used to spot one departure published by two feeds
        routes = scan(files["routes"]).select(
            "route_id", pl.col("route_type").cast(pl.Int32, strict=False),
            pl.coalesce(nonempty("route_short_name"), nonempty("route_long_name"),
                        pl.col("route_id")).alias("label"))
        tcols = scan(files["trips"]).collect_schema().names()
        trips = (scan(files["trips"])
                 .select("trip_id", "route_id", "service_id",
                         pl.col("direction_id") if "direction_id" in tcols
                         else pl.lit("0").alias("direction_id"))
                 .with_columns(pl.col("direction_id").fill_null("0"))
                 .join(wpl.lazy(), on="service_id", how="inner"))
        st = (scan(files["stop_times"])
              .select("trip_id", "stop_id", "arrival_time", "departure_time",
                      pl.col("stop_sequence").cast(pl.Int32, strict=False))
              .join(trips.select("trip_id"), on="trip_id", how="semi")
              .with_columns(arr=seconds("arrival_time"), dep=seconds("departure_time"))
              .with_columns(arr=pl.coalesce("arr", "dep"), dep=pl.coalesce("dep", "arr"))
              .drop("arrival_time", "departure_time")
              .sort("trip_id", "stop_sequence")
              .with_columns(pl.col("arr", "dep").cast(pl.Float64).interpolate().over("trip_id"))
              .filter((pl.col("dep") >= s0) & (pl.col("dep") < s1))
              .join(stops.lazy().select("stop_id", "stop"), on="stop_id", how="inner")
              .join(trips.select("trip_id", "route_id", "direction_id",
                                 "w_weekday", "w_saturday", "w_sunday"), on="trip_id")
              .with_columns(rd_key=pl.col("route_id") + "|" + pl.col("direction_id")))
        try:
            ev = st.collect(engine="streaming")
        except TypeError:
            ev = st.collect(streaming=True)
        if ev.height == 0:
            return None, {"feed": feed_id, **info, "error": "no departures in the city in service hours"}
        ev = ev.with_columns(trip=pl.col("trip_id").rank("dense").cast(pl.Int64) - 1,
                             rd=pl.col("rd_key").rank("dense").cast(pl.Int64) - 1)
        rds = (ev.select("rd", "route_id").unique("rd")
               .join(routes.collect().unique("route_id"), on="route_id", how="left").sort("rd"))
        out = (to_pandas(ev.select("trip", "stop", "rd", "stop_sequence", "arr", "dep",
                                   "w_weekday", "w_saturday", "w_sunday")),
               to_pandas(stops.select("stop", "stop_id", "stop_lat", "stop_lon")),
               to_pandas(rds.select("rd", "route_type", "label")))
        out[0]["stop"] = out[0]["stop"].astype(np.int64)
        out[1]["stop"] = out[1]["stop"].astype(np.int64)
        info = {"feed": feed_id, **info, "trips": int(ev["trip"].max()) + 1,
                "stops": int(ev["stop"].n_unique()), "events": ev.height, "error": ""}
        return out, info
    except Exception as exc:
        return None, {"feed": feed_id, "error": f"{type(exc).__name__}: {exc}"[:200]}
    finally:
        shutil.rmtree(tmp / feed_id, ignore_errors=True)


# ---------------------------------------------------------------------------
# Indicators for one city
# ---------------------------------------------------------------------------
class Plane:
    """Local metres around the city centre (equirectangular; fine at city scale)."""

    def __init__(self, lat0, lon0):
        self.lat0, self.lon0 = lat0, lon0
        self.kx = 111_320 * np.cos(np.radians(lat0))

    def xy(self, lat, lon):
        return np.column_stack([(np.asarray(lon, float) - self.lon0) * self.kx,
                                (np.asarray(lat, float) - self.lat0) * 110_574])


def ring_index(dist_m, rings_km):
    """Ring number (0..len-2) of each distance; -1 outside the band."""
    edges = np.asarray(rings_km, float) * 1000
    r = np.searchsorted(edges, dist_m, side="right") - 1
    r[dist_m == edges[-1]] = len(edges) - 2          # the band's outer edge is inside
    r[(dist_m < edges[0]) | (dist_m > edges[-1])] = -1
    return r


def ring_weights(cfg, points, tracts):
    """Each ring's share of band residents, pooled over every sampled
    neighbourhood of every city: the fixed weights of standardised reach."""
    rings = cfg["transit"]["reach_rings_km"]
    tot = np.zeros(len(rings) - 1)
    for u, tr in tracts.groupby("uace"):
        plane = Plane(tr["lat"].mean(), tr["lon"].mean())
        txy, pop = plane.xy(tr["lat"], tr["lon"]), tr["population"].to_numpy(float)
        p = points[points["uace"] == u]
        for q in plane.xy(p["lat"], p["lon"]):
            r = ring_index(np.linalg.norm(txy - q, axis=1), rings)
            tot += np.bincount(r[r >= 0], weights=pop[r >= 0], minlength=len(tot))
    return tot / tot.sum()


def duplicate_copies(combo, feed, gap, threshold):
    """The same service published by two feeds. combo: each event's (place,
    route name, mode) code. Two feeds sharing at least `threshold` of the
    smaller one's combinations are copies; each shared combination is kept
    from the copy nearest the reference date (lowest gap, then the lower
    feed number). Returns (events to keep, the feed pairs found)."""
    cf = pd.DataFrame({"combo": combo, "feed": feed}).drop_duplicates()
    n_f = cf.groupby("feed").size()
    multi = cf[cf.duplicated("combo", keep=False)]
    none = pd.DataFrame(columns=["feed_a", "feed_b", "shared", "overlap"])
    if multi.empty:
        return np.ones(len(combo), bool), none
    pr = multi.merge(multi, on="combo", suffixes=("_a", "_b"))
    cnt = pr[pr["feed_a"] < pr["feed_b"]].groupby(["feed_a", "feed_b"]).size().rename("shared").reset_index()
    cnt["overlap"] = cnt["shared"] / np.minimum(n_f[cnt["feed_a"]].to_numpy(), n_f[cnt["feed_b"]].to_numpy())
    dup = cnt[cnt["overlap"] >= threshold].reset_index(drop=True)
    if dup.empty:
        return np.ones(len(combo), bool), none
    copies = set(zip(dup["feed_a"], dup["feed_b"])) | set(zip(dup["feed_b"], dup["feed_a"]))
    m = multi.assign(gap=gap[multi["feed"].to_numpy()]).sort_values(["combo", "gap", "feed"])
    m["pref"] = m["combo"].map(m.drop_duplicates("combo").set_index("combo")["feed"])
    drop = m[(m["feed"] != m["pref"]).to_numpy()
             & np.array([(f, p) in copies for f, p in zip(m["feed"], m["pref"])], bool)]
    nf = int(feed.max()) + 1
    keep = ~np.isin(combo.astype(np.int64) * nf + feed, drop["combo"].to_numpy(np.int64) * nf
                    + drop["feed"].to_numpy(np.int64))
    return keep, dup


def city_indicators(ev, stops, rds, points, tracts, cfg, ring_w, feed_gap, keep=None):
    """Per period and averaged over the week: B1 and B3 for each sampled
    neighbourhood, B2 for the city and each tract. feed_gap: days between
    each feed's weeks and the reference date (for choosing between copies).
    keep: a dict to receive, per period, what the measures were computed
    from (for drawing them, src/render.py); it never changes a result."""
    t = cfg["transit"]
    walk = lambda d: d * t["walk_detour"] / t["walk_speed_m_per_min"]
    plane = Plane(tracts["lat"].mean(), tracts["lon"].mean())
    half = cfg["network"]["half_width_m"]
    area_km2 = (2 * half / 1000) ** 2

    stops = stops.sort_values("stop").reset_index(drop=True)
    rds = rds.sort_values("rd").reset_index(drop=True)
    assert (stops["stop"].to_numpy() == np.arange(len(stops))).all(), "stop codes not contiguous"
    assert (rds["rd"].to_numpy() == np.arange(len(rds))).all(), "route codes not contiguous"
    S = len(stops)
    sxy = plane.xy(stops["stop_lat"], stops["stop_lon"])
    rail_rd = is_rail(rds["route_type"].fillna(3)).to_numpy()
    labels = rds["label"].astype(object).where(rds["label"].notna(), "rd:" + rds["rd"].astype(str))
    label_rd = pd.factorize(labels.astype(str))[0]            # comparable across feeds

    ev = ev.sort_values(["trip", "stop_sequence"], kind="stable").reset_index(drop=True)
    trip, stop, rd = ev["trip"].to_numpy(), ev["stop"].to_numpy(), ev["rd"].to_numpy()
    dep, arr, feed = ev["dep"].to_numpy(), ev["arr"].to_numpy(), ev["feed"].to_numpy()
    same = np.r_[trip[1:] == trip[:-1], False]                # the next event is the same trip's
    nxt = np.where(same, np.r_[stop[1:], -1], -1)
    nxt_arr = np.r_[arr[1:], np.nan]
    rail = rail_rd[rd]
    dsec, lab = np.round(dep), label_rd[rd]

    # stops of different feeds this close are one place; copies of one service
    # published by two feeds are kept from one feed only
    stree = cKDTree(sxy)
    near = stree.query_pairs(t["stop_match_m"], output_type="ndarray")
    adj = coo_matrix((np.ones(len(near)), (near[:, 0], near[:, 1])) if len(near) else ([], ([], [])),
                     shape=(S, S))
    place = connected_components(adj, directed=False)[1][stop]
    rtype = pd.factorize(rds["route_type"].fillna(3).to_numpy())[0][rd]
    combo = pd.factorize(pd.MultiIndex.from_arrays([place, lab, rtype]))[0]
    alive, dup = duplicate_copies(combo, feed, np.asarray(feed_gap, float), t["duplicate_feed_overlap"])

    # fixed for every period: geometry, walking links, distance rings
    txy, pop = plane.xy(tracts["lat"], tracts["lon"]), tracts["population"].to_numpy(float)
    pxy = plane.xy(points["lat"], points["lon"])
    O, T = len(pxy), len(txy)
    squares = [np.asarray(stree.query_ball_point(p, r=half, p=np.inf), int) for p in pxy]
    srows, scols, svals = [], [], []      # nodes: stops [0,S), origins [S,S+O), route-stops after
    tp = stree.query_pairs(t["transfer_max_m"], output_type="ndarray")
    if len(tp):
        d = np.linalg.norm(sxy[tp[:, 0]] - sxy[tp[:, 1]], axis=1)
        srows += [tp[:, 0], tp[:, 1]]; scols += [tp[:, 1], tp[:, 0]]; svals += [walk(d), walk(d)]
    access = t["catchment_m"]["rail"]
    for i, p in enumerate(pxy):
        near = np.asarray(stree.query_ball_point(p, access), int)
        if len(near):
            srows.append(np.full(len(near), S + i)); scols.append(near)
            svals.append(walk(np.linalg.norm(sxy[near] - p, axis=1)))
    eg = cKDTree(txy).sparse_distance_matrix(stree, access, output_type="coo_matrix")
    straight = np.linalg.norm(txy[None, :, :] - pxy[:, None, :], axis=2)      # O x T metres
    rings = np.vstack([ring_index(straight[i], t["reach_rings_km"]) for i in range(O)])
    cap = t["reach_cap_min"]
    stop_lat, stop_lon = stops["stop_lat"].to_numpy(), stops["stop_lon"].to_numpy()

    per = {}
    for pname, p in t["periods"].items():
        hours = p["hours"][1] - p["hours"][0]
        w_all = ev[f"w_{p['days']}"].to_numpy(np.float64)
        inwin = (w_all > 0) & (dep >= p["hours"][0] * 3600) & (dep < p["hours"][1] * 3600) & alive
        idx = np.flatnonzero(inwin)

        # one departure published by two feeds counts once: keep the lower feed's
        key = pd.DataFrame({"place": place[idx], "d": dsec[idx], "lab": lab[idx]})
        first = pd.Series(feed[idx]).groupby([key[c] for c in key], sort=False).transform("min")
        u = idx[feed[idx] == first.to_numpy()]
        wu = w_all[u]

        # B1: weighted departures from the stops in each square
        stop_dep = np.bincount(stop[u], weights=wu, minlength=S)
        b1 = np.array([stop_dep[s].sum() for s in squares]) / hours / area_km2

        # B2: departures an hour towards one next stop, all routes together
        hn = nxt[u] >= 0
        cor = (pd.DataFrame({"stop": stop[u][hn], "nxt": nxt[u][hn], "rail": rail[u][hn],
                             "w": wu[hn]})
               .groupby(["stop", "nxt", "rail"])["w"].sum() / hours)
        sf = cor.groupby(level=["stop", "rail"]).max().reset_index()
        covered = np.zeros(T, bool)
        n_frequent = 0
        for mode, radius in t["catchment_m"].items():
            sel = sf.loc[(sf["rail"] == (mode == "rail")) & (sf["w"] >= t["frequent_per_hour"]),
                         "stop"].unique()
            n_frequent += len(sel)
            if len(sel):
                dd, _ = cKDTree(sxy[sel]).query(txy, distance_upper_bound=radius)
                covered |= np.isfinite(dd)
        b2 = float((covered * pop).sum() / pop.sum())

        # B3: the frequency-based graph for this period
        pa = idx[same[idx] & (stop[idx] != nxt[idx])]
        rides = (pd.DataFrame({"rd": rd[pa], "a": stop[pa], "b": nxt[pa],
                               "time": (nxt_arr[pa] - dep[pa]) / 60})
                 .dropna().groupby(["rd", "a", "b"])["time"].median().clip(lower=0.25).reset_index())
        ka = rides["rd"].to_numpy() * S + rides["a"].to_numpy()
        kb = rides["rd"].to_numpy() * S + rides["b"].to_numpy()
        keys = np.unique(np.r_[ka, kb])
        node = lambda k: S + O + np.searchsorted(keys, k)
        freq = (pd.DataFrame({"stop": stop[idx], "rd": rd[idx], "w": w_all[idx]})
                .groupby(["stop", "rd"])["w"].sum() / hours).reset_index()
        kf = freq["rd"].to_numpy() * S + freq["stop"].to_numpy()
        m = np.isin(kf, keys)
        bs, bk, bw = freq["stop"].to_numpy()[m], kf[m], freq["w"].to_numpy()[m]
        rows = srows + [node(ka), bs, node(bk)]
        cols = scols + [node(kb), node(bk), bs]
        vals = svals + [rides["time"].to_numpy(float), 0.5 * 60 / bw, np.zeros(len(bk))]
        n = S + O + len(keys)
        graph = coo_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))),
                           shape=(n, n)).tocsr()
        dist = dijkstra(graph, directed=True, indices=S + np.arange(O), limit=cap)[:, :S]

        reach, reach_raw, speed = np.full(O, np.nan), np.full(O, np.nan), np.full(O, np.nan)
        minutes = np.full((O, T), np.nan) if keep is not None else None
        for i in range(O):
            tt = walk(straight[i])
            np.minimum.at(tt, eg.row, dist[i, eg.col] + walk(eg.data))
            if minutes is not None:
                minutes[i] = tt
            band = rings[i] >= 0
            if not band.any():
                continue
            ok = tt <= t["reach_minutes"]
            reach_raw[i] = pop[band & ok].sum() / pop[band].sum()
            ring_pop = np.bincount(rings[i][band], weights=pop[band], minlength=len(ring_w))
            ring_ok = np.bincount(rings[i][band & ok], weights=pop[band & ok], minlength=len(ring_w))
            have = ring_pop > 0
            reach[i] = (ring_w[have] * ring_ok[have] / ring_pop[have]).sum() / ring_w[have].sum()
            tb, wb = tt[band], pop[band]
            sp = np.where(tb < cap, (straight[i][band] / 1000) / (tb / 60), 0.0)
            order = np.argsort(sp)
            speed[i] = float(sp[order][np.searchsorted(np.cumsum(wb[order]) / wb.sum(), 0.5)])
        if keep is not None:   # door-to-door minutes to each tract; corridor frequencies
            keep[pname] = {"tract_minutes": minutes, "stop_minutes": dist, "corridors": cor.reset_index(),
                           "hours_per_week": period_hours_per_week(p)}
        per[pname] = {"hw": period_hours_per_week(p), "b1": b1, "b2": b2, "covered": covered,
                      "reach": reach, "reach_raw": reach_raw, "speed": speed,
                      "frequent_stops": n_frequent, "departures": float(wu.sum())}

    if keep is not None:
        keep["stops"] = stops[["stop_lat", "stop_lon"]].to_numpy()
        keep["stop_rail"] = np.bincount(stop[rail], minlength=S) > 0   # served by any rail route
    hw = np.array([v["hw"] for v in per.values()], float)
    avg = lambda k: np.average(np.vstack([v[k] for v in per.values()]), axis=0, weights=hw)
    week = {"b1": avg("b1"), "reach": avg("reach"), "reach_raw": avg("reach_raw"),
            "speed": avg("speed"), "b2": float(np.average([v["b2"] for v in per.values()], weights=hw))}

    base = points[["uace", "point", "tract_geoid"]].reset_index(drop=True)
    pts = [base.assign(period=pname, service_intensity=v["b1"], transit_reach=v["reach"],
                       transit_reach_raw=v["reach_raw"], transit_speed_kmh=v["speed"])
           for pname, v in per.items()]
    pts.append(base.assign(period="week", service_intensity=week["b1"], transit_reach=week["reach"],
                           transit_reach_raw=week["reach_raw"], transit_speed_kmh=week["speed"]))
    tracts_out = tracts[["uace", "tract_geoid"]].reset_index(drop=True).assign(
        frequent_share=avg("covered"))
    summary = {"stops": S, "frequent_coverage": week["b2"],
               "duplicate_feed_pairs": len(dup),
               "duplicate_events_dropped": float(1 - alive[(dep >= 6 * 3600) & (dep < 23 * 3600)].mean()),
               "service_intensity": float(np.mean(week["b1"])),
               "transit_reach": float(np.nanmean(week["reach"])),
               "transit_reach_raw": float(np.nanmean(week["reach_raw"])),
               "transit_speed_kmh": float(np.nanmean(week["speed"])),
               "weekly_departures": float(sum(v["departures"] * v["hw"] /
                                              (t["periods"][k]["hours"][1] - t["periods"][k]["hours"][0])
                                              for k, v in per.items()))}
    for pname, v in per.items():
        summary[f"service_intensity__{pname}"] = float(np.mean(v["b1"]))
        summary[f"frequent_coverage__{pname}"] = v["b2"]
        summary[f"transit_reach__{pname}"] = float(np.nanmean(v["reach"]))
    return pd.concat(pts, ignore_index=True), tracts_out, summary, dup


# ---------------------------------------------------------------------------
# One city, run in a worker process
# ---------------------------------------------------------------------------
def run_city(cfg, uace, name, feed_ids, pts, tr, ring_w, ref, fp, keep=None):
    t0 = time.time()
    raw, tmp = cfg["paths"]["raw"], cfg["paths"]["processed"] / "gtfs_tmp" / uace
    m = 0.05   # degrees of margin around the city's tracts for stops
    region = (tr["lon"].min() - m, tr["lat"].min() - m, tr["lon"].max() + m, tr["lat"].max() + m)
    evs, stopss, rdss, infos, used, gaps = [], [], [], [], [], []
    off_t = off_s = off_r = 0
    for fid in feed_ids:
        zp = raw / "gtfs" / f"{fid}.zip"
        if not zp.exists():
            infos.append({"feed": fid, "error": "not downloaded"})
            continue
        res, info = read_feed(fid, zp, tmp, region, cfg, ref)
        infos.append(info)
        if res is None:
            continue
        ev, st, rd = res
        ev["trip"] += off_t; ev["stop"] += off_s; ev["rd"] += off_r
        ev["feed"] = np.int32(len(evs))
        st["stop"] += off_s; rd["rd"] += off_r
        off_t = int(ev["trip"].max()) + 1; off_s += len(st); off_r += len(rd)
        evs.append(ev); stopss.append(st); rdss.append(rd)
        used.append(fid); gaps.append(info["ref_gap_days"])
    shutil.rmtree(tmp, ignore_errors=True)
    cols = ["feed", "error", "first_week", "last_week", "weeks", "ref_gap_days", "trips", "stops", "events"]
    info_df = pd.DataFrame(infos).reindex(columns=cols).assign(uace=uace, city=name)
    dup_cols = ["uace", "feed_kept_where_shared", "feed_a", "feed_b", "shared", "overlap"]
    dups = pd.DataFrame(columns=dup_cols)
    if evs:
        pts_out, tr_out, summary, dup = city_indicators(
            pd.concat(evs, ignore_index=True), pd.concat(stopss, ignore_index=True),
            pd.concat(rdss, ignore_index=True), pts, tr, cfg, ring_w, gaps, keep)
        if len(dup):
            a, b = dup["feed_a"].to_numpy(int), dup["feed_b"].to_numpy(int)
            fresher = np.where(np.asarray(gaps)[a] <= np.asarray(gaps)[b], a, b)
            dups = pd.DataFrame({"uace": uace, "feed_kept_where_shared": np.asarray(used)[fresher],
                                 "feed_a": np.asarray(used)[a], "feed_b": np.asarray(used)[b],
                                 "shared": dup["shared"].to_numpy(), "overlap": dup["overlap"].to_numpy()})
    else:   # no usable feed: no score, rather than an imputed zero
        base = pts[["uace", "point", "tract_geoid"]]
        pts_out = base.assign(period="week", service_intensity=np.nan, transit_reach=np.nan,
                              transit_reach_raw=np.nan, transit_speed_kmh=np.nan)
        tr_out = tr[["uace", "tract_geoid"]].assign(frequent_share=np.nan)
        summary = {k: np.nan for k in INDICATORS}
    row = {"uace": uace, "name": name, "feeds_used": len(evs),
           "feeds_failed": int((info_df["error"].fillna("") != "").sum()), **summary,
           "seconds": round(time.time() - t0)}
    row = {c: row.get(c, np.nan) for c in city_columns(cfg)}
    return info_df, pts_out, tr_out, dups, row


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", help="one city, by its exact name in cities.csv")
    ap.add_argument("--redo", action="store_true", help="recompute --only even if done")
    ap.add_argument("--workers", type=int, help="cities at once (default: config transit.workers)")
    args = ap.parse_args()
    cfg = load_config()
    t = cfg["transit"]
    proc = cfg["paths"]["processed"]
    fp = transit_fingerprint(cfg)
    ref = np.datetime64(str(t["reference_date"]), "D")
    cities = pd.read_csv(proc / "cities.csv", dtype={"uace": str})
    points = pd.read_csv(proc / "sample_points.csv", dtype={"uace": str, "tract_geoid": str})
    tracts = pd.read_csv(proc / "tracts.csv", dtype={"uace": str, "tract_geoid": str})
    feeds = pd.read_csv(proc / "gtfs_feeds.csv", dtype={"uace": str})

    ring_w = ring_weights(cfg, points, tracts)
    rings = t["reach_rings_km"]
    write_csv_atomic(pd.DataFrame({"ring_km": [f"{a}-{b}" for a, b in zip(rings[:-1], rings[1:])],
                                   "weight": ring_w}), proc / "transit_ring_weights.csv")
    print("ring weights (share of band residents, all neighbourhoods): "
          + ", ".join(f"{a}-{b} km {w:.3f}" for a, b, w in zip(rings[:-1], rings[1:], ring_w)))

    paths = {"city": proc / "transit_cities.csv", "points": proc / "transit_points.csv",
             "tracts": proc / "transit_tracts.csv", "weeks": proc / "gtfs_service_weeks.csv",
             "dups": proc / "gtfs_feed_copies.csv"}
    redo = set(cities.loc[cities["name"] == args.only, "uace"]) if (args.only and args.redo) else set()
    done_df = load_resumable(paths["city"], ["uace"], fp, dtype={"uace": str},
                             keep=lambda d: ~d["uace"].isin(redo))
    done = set(done_df["uace"]) if len(done_df) else set()
    # rows of cities that never finished (a crash after their points were written)
    for k, keys in [("points", ["uace", "point", "period"]), ("tracts", ["uace", "tract_geoid"]),
                    ("weeks", ["uace", "feed"]), ("dups", ["uace", "feed_a", "feed_b"])]:
        load_resumable(paths[k], keys, fp, dtype={"uace": str, "tract_geoid": str},
                       keep=lambda d: d["uace"].isin(done))

    todo = cities[~cities["uace"].isin(done)]
    if args.only:
        todo = todo[todo["name"] == args.only]
    # the biggest first, so the longest cities are not left to run alone at the end
    n_feeds = feeds.groupby("uace").size()
    todo = todo.assign(nf=todo["uace"].map(n_feeds).fillna(0)).sort_values("nf", ascending=False)
    workers = args.workers or t.get("workers", 1)
    print(f"{len(done)} cities done (method {fp}), {len(todo)} to go, {workers} worker(s); "
          f"feeds read over {t['weeks']} weeks nearest {t['reference_date']}", flush=True)

    failed = []
    with ProcessPoolExecutor(workers) as pool:
        futs = {}
        for c in todo.itertuples():
            fids = list(feeds.loc[feeds["uace"] == c.uace, "id"])
            futs[pool.submit(run_city, cfg, c.uace, c.name, fids,
                             points[points["uace"] == c.uace], tracts[tracts["uace"] == c.uace],
                             ring_w, ref, fp)] = c.name
        for fut in as_completed(futs):
            try:
                info_df, pts_out, tr_out, dups, row = fut.result()
            except Exception:
                print(f"{futs[fut]}: FAILED\n{traceback.format_exc()}", flush=True)
                failed.append(futs[fut])
                continue
            # the city row last: until it is written the city is not done
            append_csv(info_df.assign(fingerprint=fp), paths["weeks"])
            if len(dups):
                append_csv(dups.assign(fingerprint=fp), paths["dups"])
            append_csv(pts_out.assign(fingerprint=fp), paths["points"])
            append_csv(tr_out.assign(fingerprint=fp), paths["tracts"])
            append_csv(pd.DataFrame([row]).assign(fingerprint=fp), paths["city"])
            print(f"{row['name']}: {row['feeds_used']} feeds, B1 {row['service_intensity']:.1f}/h/km², "
                  f"B2 {row['frequent_coverage']:.0%}, B3 {row['transit_reach']:.1%} "
                  f"(plain share {row.get('transit_reach_raw', np.nan):.1%}) ({row['seconds']} s)",
                  flush=True)
    if failed:
        raise SystemExit(f"cities failed (rerun to retry): {failed}")


if __name__ == "__main__":
    main()
