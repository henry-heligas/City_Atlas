"""Validation: checks on every step's inputs and outputs, so a result is only
reported once its data have been shown to be complete, current and sane.

Each check is PASS, WARN (worth reading, does not stop the run) or FAIL
(the outputs cannot be trusted as they are). Sections:

  inputs        raw files present; GTFS downloads are zip files
  sample        100 cities, 20 neighbourhoods each, unique keys, tracts
  streets       one current-method row per neighbourhood, no failures,
                values in range, city means equal their neighbourhoods',
                grid squares give circuity near the theoretical 4/pi
  transit       one current-method row per city, neighbourhood-period and
                tract; values in range; the week equals the hour-weighted
                periods; failed and stale feeds; copies of one service
  logistics     complete and positive
  metro         every city in a metro; shares in range; every tract placed
  index         mean 0 and sd 1, caps respected, no duplicated columns,
                redundancy, ranking robustness; transit pillar against how
                people commute (ACS); the largest transit systems on top
  stage2        every model fitted on every city
  recompute     (with --recompute N) N random neighbourhoods and one city's
                transit recomputed from scratch must equal the stored values

Writes  outputs/validation.csv, outputs/validation.md
Exit status 1 if any check fails.

    python src/validate.py                      # all sections
    python src/validate.py --recompute 5        # plus the reproducibility test
    python src/validate.py --sections streets transit
"""
import argparse
import math
import sys
import zipfile

import numpy as np
import pandas as pd
from scipy import stats

from common import load_config

RESULTS = []


def check(section, name, ok, detail="", warn_only=False):
    status = "PASS" if ok else ("WARN" if warn_only else "FAIL")
    RESULTS.append({"section": section, "check": name, "status": status, "detail": str(detail)})
    return ok


def info(section, name, detail):
    RESULTS.append({"section": section, "check": name, "status": "INFO", "detail": str(detail)})


def read(proc, name, **kw):
    p = proc / name
    return pd.read_csv(p, dtype={"uace": str, "tract_geoid": str, "fingerprint": str}, **kw) if p.exists() else None


def in_range(s, lo, hi, tol=1e-9):
    s = s.dropna()
    return bool(((s >= lo - tol) & (s <= hi + tol)).all()), f"range {s.min():.4g} to {s.max():.4g}"


# ---------------------------------------------------------------------------
def v_inputs(cfg, proc):
    raw = cfg["paths"]["raw"]
    missing = []
    for key, src in cfg["sources"].items():
        name = src["file"] if isinstance(src, dict) else src.rsplit("/", 1)[-1]
        if not (raw / name).exists() or (raw / name).stat().st_size == 0:
            missing.append(name)
    check("inputs", "every configured source downloaded", not missing, missing or "all present")
    feeds = read(proc, "gtfs_feeds.csv")
    if feeds is not None:
        ids = feeds["id"].unique()
        present = [i for i in ids if (raw / "gtfs" / f"{i}.zip").exists()]
        bad = [i for i in present if not zipfile.is_zipfile(raw / "gtfs" / f"{i}.zip")]
        check("inputs", "GTFS feeds downloaded", len(present) >= 0.95 * len(ids),
              f"{len(present)} of {len(ids)}", warn_only=True)
        info("inputs", "GTFS downloads that are not zip files", ", ".join(bad) or "none")


def v_sample(cfg, proc):
    s = cfg["sample"]
    cities, pts, tr = read(proc, "cities.csv"), read(proc, "sample_points.csv"), read(proc, "tracts.csv")
    n_exp = s["n_largest"] if s["method"] == "largest" else sum(b["n"] for b in s["bands"])
    check("sample", "number of cities", len(cities) >= n_exp, f"{len(cities)} (expected {n_exp}+)")
    check("sample", "city keys unique", cities["uace"].is_unique)
    check("sample", "always_include cities present",
          set(s.get("always_include", [])) <= set(cities["name"]))
    per = pts.groupby("uace").size()
    check("sample", f"{s['points_per_city']} neighbourhoods in every city",
          (per == s["points_per_city"]).all() and per.size == len(cities),
          f"min {per.min()}, cities {per.size}")
    check("sample", "neighbourhood keys unique", not pts.duplicated(["uace", "point"]).any())
    check("sample", "no tract drawn twice in a city", not pts.duplicated(["uace", "tract_geoid"]).any())
    check("sample", "every city has tracts", set(cities["uace"]) <= set(tr["uace"]),
          f"{len(tr):,} tracts")
    check("sample", "tract populations positive", (tr["population"] > 0).all())


def v_streets(cfg, proc):
    from connectivity import GEOMETRIC, METRICS, connectivity_fingerprint
    fp = connectivity_fingerprint(cfg)
    pm, cm, pts = read(proc, "point_metrics.csv"), read(proc, "city_metrics.csv"), read(proc, "sample_points.csv")
    if pm is None:
        return check("streets", "point_metrics.csv exists", False)
    check("streets", "every row from the current method and config", (pm["fingerprint"] == fp).all(),
          f"fingerprints {sorted(pm['fingerprint'].unique())}, current {fp}")
    check("streets", "one row per neighbourhood",
          len(pm) == len(pts) and not pm.duplicated(["uace", "point"]).any(), f"{len(pm)} rows")
    err = pm["error"].fillna("").astype(str).ne("")
    check("streets", "no failed neighbourhoods", not err.any(), f"{err.sum()} failed", warn_only=err.mean() < 0.01)
    for col, lo, hi in [("share_4way", 0, 1), ("share_dead_end", 0, 1), ("share_pairs_unreachable", 0, 1),
                        ("share_pairs_capped", 0, 1), ("intersection_density", 0, 1e4),
                        ("route_circuity", 0.98, cfg["network"]["circuity"]["detour_cap"]),
                        ("route_circuity_connected", 0.98, 50)]:
        ok, d = in_range(pm[col], lo, hi)
        check("streets", f"{col} in [{lo}, {hi}]", ok, d)
    nan_c = pm["route_circuity"].isna().sum()
    check("streets", "circuity measured in nearly every square", nan_c <= 0.01 * len(pm),
          f"{nan_c} squares without pairs in the inner square", warn_only=True)
    grid = pm[(pm["share_4way"] >= 0.6) & (pm["share_pairs_capped"] == 0)]
    med = grid["route_circuity"].median()
    check("streets", "grid squares: circuity near 4/pi = 1.27", 1.2 <= med <= 1.4,
          f"median {med:.3f} over {len(grid)} squares with 60%+ 4-way intersections", warn_only=True)
    ok = pm[~err]
    exp = ok.groupby("uace")[[m for m in METRICS if m not in GEOMETRIC]].mean()
    for m in GEOMETRIC:
        exp[m] = np.exp(np.log(ok[m]).groupby(ok["uace"]).mean())
    got = cm.set_index("uace")[exp.columns].loc[exp.index]
    same = np.isclose(got.to_numpy(float), exp.to_numpy(float), rtol=1e-9, equal_nan=True).all()
    check("streets", "city values equal the mean of their neighbourhoods", same,
          "geometric mean for circuity")
    check("streets", "every city aggregated", len(cm) == pts["uace"].nunique(), f"{len(cm)} cities")
    info("streets", "squares with pairs that have no route (share of squares)",
         f"{(pm['share_pairs_unreachable'] > 0).mean():.1%}; capped detours in "
         f"{(pm['share_pairs_capped'] > 0).mean():.1%}")


def v_transit(cfg, proc):
    from transit import INDICATORS, period_hours_per_week, transit_fingerprint
    t = cfg["transit"]
    fp = transit_fingerprint(cfg)
    tc, tp, tt = read(proc, "transit_cities.csv"), read(proc, "transit_points.csv"), read(proc, "transit_tracts.csv")
    pts, tr, wk = read(proc, "sample_points.csv"), read(proc, "tracts.csv"), read(proc, "gtfs_service_weeks.csv")
    if tc is None:
        return check("transit", "transit_cities.csv exists", False)
    for name, df in [("cities", tc), ("neighbourhood-periods", tp), ("tracts", tt), ("feed weeks", wk)]:
        check("transit", f"{name}: every row from the current method and config",
              (df["fingerprint"] == fp).all(), f"current {fp}")
    check("transit", "one row per city", tc["uace"].is_unique and set(tc["uace"]) == set(pts["uace"]),
          f"{len(tc)} rows")
    n_per = len(t["periods"]) + 1
    check("transit", "one row per neighbourhood and period (+ week)",
          len(tp) == len(pts) * n_per and not tp.duplicated(["uace", "point", "period"]).any(),
          f"{len(tp)} rows, expected {len(pts) * n_per}")
    check("transit", "one row per tract", len(tt) == len(tr) and not tt.duplicated(["uace", "tract_geoid"]).any(),
          f"{len(tt)} rows")
    missing = tc.loc[tc[INDICATORS].isna().any(axis=1), "name"].tolist()
    check("transit", "every city scored", not missing, missing or "all 100", warn_only=True)
    for col, lo, hi in [("frequent_coverage", 0, 1), ("transit_reach", 0, 1), ("transit_reach_raw", 0, 1),
                        ("service_intensity", 0, 1e5)]:
        ok, d = in_range(tc[col], lo, hi)
        check("transit", f"{col} in [{lo}, {hi}]", ok, d)
    ok, d = in_range(tt["frequent_share"], 0, 1)
    check("transit", "tract frequent_share in [0, 1]", ok, d)
    hw = np.array([period_hours_per_week(p) for p in t["periods"].values()], float)
    per = tc[[f"frequent_coverage__{p}" for p in t["periods"]]].to_numpy(float)
    week = (per * hw).sum(axis=1) / hw.sum()
    check("transit", "week value = hour-weighted average of the periods (B2)",
          np.allclose(week, tc["frequent_coverage"], equal_nan=True), f"{hw.sum():.0f} hours a week")
    wkp = tp[tp["period"] == "week"].set_index(["uace", "point"])["service_intensity"]
    perp = (tp[tp["period"] != "week"].assign(hw=lambda x: x["period"].map(
        {k: period_hours_per_week(v) for k, v in t["periods"].items()}))
        .assign(v=lambda x: x["service_intensity"] * x["hw"]).groupby(["uace", "point"])[["v", "hw"]].sum())
    check("transit", "week value = hour-weighted average of the periods (B1, each square)",
          np.allclose((perp["v"] / perp["hw"]).loc[wkp.index], wkp, equal_nan=True))
    tw = tt.merge(tr[["uace", "tract_geoid", "population"]], on=["uace", "tract_geoid"])
    b2 = tw.groupby("uace").apply(lambda x: np.average(x["frequent_share"], weights=x["population"]),
                                  include_groups=False)
    check("transit", "city B2 = population-weighted mean of its tracts",
          np.allclose(b2.loc[tc["uace"]].to_numpy(), tc["frequent_coverage"].to_numpy(), equal_nan=True))
    failed = wk["error"].fillna("").astype(str).ne("")
    info("transit", "feed-city pairs failed", f"{failed.sum()} of {len(wk)}: " + "; ".join(
        f"{k} {v}" for k, v in wk.loc[failed, "error"].str.slice(0, 45).value_counts().items()))
    # expected exclusions: a feed outside the city, or a timetable past the age limit
    expected = wk["error"].fillna("").str.match(
        r"timetable more|no stops in the city|no departures in the city|no service in the weeks"
        r"|calendar covers no full week|no calendar dates")
    real = failed & ~expected
    lost = wk[real].groupby("city")["feed"].apply(lambda s: ", ".join(s))
    check("transit", "no feed lost to a broken download or file (known: docs/ASSUMPTIONS.md)", lost.empty,
          "; ".join(f"{k}: {v}" for k, v in lost.items()) or "none", warn_only=True)
    no_feed = tc.loc[tc["feeds_used"] == 0, "name"].tolist()
    check("transit", "every city has at least one usable feed", not no_feed, no_feed or "all")
    ok = wk[~failed]
    info("transit", "timetables read more than 180 days from the reference date",
         f"{(ok['ref_gap_days'] > 180).sum()} of {len(ok)} feed-city pairs (inactive feeds' last weeks)")
    cp = read(proc, "gtfs_feed_copies.csv")
    if cp is not None:
        info("transit", "copies of one service found (kept once)",
             f"{len(cp)} feed pairs in {cp['uace'].nunique()} cities")
    if (proc / "gtfs_service_days.csv").exists():
        check("transit", "no output left from an older method", False,
              "gtfs_service_days.csv (single-Wednesday method): delete it", warn_only=True)


def v_logistics(cfg, proc):
    lc = read(proc, "logistics_cities.csv")
    if lc is None:
        return check("logistics", "logistics_cities.csv exists", False)
    check("logistics", "one row per city", len(lc) == lc["uace"].nunique() == 100, f"{len(lc)} rows")
    for col in ["freight_jobs_per_1000", "intermodal_km", "freeway_lane_miles_per_1000"]:
        check("logistics", f"{col} positive (log-safe)", (lc[col] > 0).all(), f"min {lc[col].min():.3g}")


def v_metro(cfg, proc):
    m, tl, tr = read(proc, "metro.csv"), read(proc, "tract_location.csv"), read(proc, "tracts.csv")
    if m is None:
        return check("metro", "metro.csv exists", False)
    check("metro", "every city in a CBSA and metro region",
          m["cbsa"].notna().all() and m["metro_region"].notna().all(),
          f"{m['cbsa'].nunique()} CBSAs, {m['metro_region'].nunique()} regions")
    ok, d = in_range(m["central_share"], 0, 1)
    check("metro", "central_share in [0, 1]", ok, d)
    check("metro", "every tract placed central or suburb",
          len(tl) == len(tr) and tl["location"].isin(["central", "suburb"]).all())
    check("metro", "one core urban area per CBSA",
          (m[m["ua_role"] == "core"].groupby("cbsa").size() == 1).all())
    info("metro", "suburban urban areas", "; ".join(m.loc[m["ua_role"] == "suburban", "name"]))


def v_index(cfg, proc, out):
    ix = read(proc, "index.csv")
    if ix is None:
        return check("index", "index.csv exists", False)
    idx = ix["connectivity_index"]
    check("index", "every city has an index", idx.notna().all(), f"{idx.notna().sum()} of {len(ix)}",
          warn_only=True)
    check("index", "index has mean 0 and sd 1", abs(idx.mean()) < 1e-9 and abs(idx.std() - 1) < 1e-9,
          f"mean {idx.mean():.2e}, sd {idx.std():.6f}")
    pil = [c for c in ix.columns if c.startswith("pillar_")]
    check("index", "pillars have sd 1", all(abs(ix[p].std() - 1) < 1e-9 for p in pil), ", ".join(pil))
    cap = cfg["index"]["outlier_cap_z"]
    z = ix[[c for c in ix.columns if c.startswith("z_")]]
    check("index", f"indicator z-scores within +/-{cap}", bool((z.abs() <= cap + 1e-9).all().all()))
    check("index", "ranks 1..n", ix["rank"].min() == 1 and ix["rank"].max() <= len(ix))
    dup = [c for c in ix.columns if c.endswith("_x") or c.endswith("_y")]
    check("index", "no duplicated merge columns", not dup, dup or "none")
    corr = pd.read_csv(out / "index_correlations.csv", index_col=0)
    off = corr.where(~np.eye(len(corr), dtype=bool)).abs()
    r = cfg["index"]["redundancy_r"]
    ref = pd.read_csv(proc / "index_reference.csv").set_index("indicator")
    pairs = [(a, b) for (a, b), v in off.stack().items() if v > r and a < b]
    merged = [(a, b) for a, b in pairs if b in str(ref.at[a, "averaged_with"]).split("; ")]
    a, b = off.stack().idxmax()
    check("index", f"every indicator pair with |r| > {r} averaged into one (step 5)",
          len(merged) == len(pairs), f"highest {a} / {b}: {off.max().max():.2f}; "
          f"{len(pairs)} pair(s) above, {len(merged)} averaged")
    rob = pd.read_csv(out / "index_robustness.csv")
    core = rob[~rob["variant"].str.contains("pillar only")]
    worst = core.loc[core["spearman_with_headline"].idxmin()]
    check("index", "ranking robust to each choice (Spearman >= 0.9; single pillars aside)",
          worst["spearman_with_headline"] >= 0.9,
          f"lowest: {worst['variant']} {worst['spearman_with_headline']:.3f}", warn_only=True)
    s2 = read(proc, "stage2_data.csv")
    if s2 is not None:
        rho = stats.spearmanr(s2["pillar_transit"], s2["transit_commute_share"], nan_policy="omit")[0]
        check("index", "transit pillar tracks transit commuting (ACS; Spearman >= 0.6)", rho >= 0.6,
              f"Spearman {rho:.2f}", warn_only=True)
    top = ix.sort_values("pillar_transit", ascending=False)["name"].head(5).tolist()
    check("index", "New York among the top 3 on transit", any(n.startswith("New York") for n in top[:3]),
          "top 5: " + "; ".join(top), warn_only=True)


def v_stage2(cfg, proc, out):
    p = out / "stage2_models.csv"
    if not p.exists():
        return check("stage2", "stage2_models.csv exists", False)
    m = pd.read_csv(p)
    from stage2_carbon import EXPOSURES, SE_TYPES, SPECS
    combos = m.groupby(["exposure", "spec", "se_type"]).size()
    check("stage2", "every exposure x specification x error type fitted",
          len(combos) == len(EXPOSURES) * len(SPECS) * len(SE_TYPES), f"{len(combos)} models")
    check("stage2", "every model on every city", (m["n"] == m["n"].max()).all(), f"n = {m['n'].max()}")


def v_recompute(cfg, proc, n):
    """Recompute random neighbourhoods and one city from scratch: same numbers?"""
    from connectivity import METRICS, connectivity_fingerprint, init_worker, measure_square
    from transit import INDICATORS, ring_weights, run_city, transit_fingerprint
    init_worker(str(cfg["paths"]["osmnx_cache"]))
    pm = read(proc, "point_metrics.csv")
    pts = read(proc, "sample_points.csv")
    rng = np.random.default_rng()
    pick = pts.iloc[rng.choice(len(pts), size=n, replace=False)]
    bad = []
    for r in pick.to_dict("records"):
        rec = measure_square(cfg, r, connectivity_fingerprint(cfg))
        old = pm[(pm["uace"] == r["uace"]) & (pm["point"] == r["point"])].iloc[0]
        a = np.array([rec[m] for m in METRICS], float)
        b = old[METRICS].to_numpy(float)
        if not np.allclose(a, b, rtol=1e-9, atol=0, equal_nan=True):
            bad.append(f"{r['uace']}/{r['point']}")
    check("recompute", f"{n} random neighbourhoods remeasured: identical", not bad,
          ", ".join(bad) or ", ".join(f"{u}/{p}" for u, p in zip(pick["uace"], pick["point"])))
    tc, tr, feeds = read(proc, "transit_cities.csv"), read(proc, "tracts.csv"), read(proc, "gtfs_feeds.csv")
    cand = tc[(tc["feeds_used"] >= 1) & (tc["feeds_used"] <= 3)]
    c = cand.iloc[rng.integers(len(cand))]
    *_, row = run_city(cfg, c["uace"], c["name"], list(feeds.loc[feeds["uace"] == c["uace"], "id"]),
                       pts[pts["uace"] == c["uace"]], tr[tr["uace"] == c["uace"]],
                       ring_weights(cfg, pts, tr), np.datetime64(str(cfg["transit"]["reference_date"]), "D"),
                       transit_fingerprint(cfg))
    same = all(math.isclose(row[k], c[k], rel_tol=1e-9) or (pd.isna(row[k]) and pd.isna(c[k]))
               for k in INDICATORS)
    check("recompute", f"transit recomputed for {c['name']}: identical", same,
          "; ".join(f"{k} {c[k]:.6g} -> {row[k]:.6g}" for k in INDICATORS))


SECTIONS = ["inputs", "sample", "streets", "transit", "logistics", "metro", "index", "stage2"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sections", nargs="*", default=SECTIONS, choices=SECTIONS)
    ap.add_argument("--recompute", type=int, default=0, help="remeasure N random neighbourhoods and one city")
    args = ap.parse_args()
    cfg = load_config()
    proc, out = cfg["paths"]["processed"], cfg["paths"]["outputs"]
    out.mkdir(parents=True, exist_ok=True)
    fns = {"inputs": lambda: v_inputs(cfg, proc), "sample": lambda: v_sample(cfg, proc),
           "streets": lambda: v_streets(cfg, proc), "transit": lambda: v_transit(cfg, proc),
           "logistics": lambda: v_logistics(cfg, proc), "metro": lambda: v_metro(cfg, proc),
           "index": lambda: v_index(cfg, proc, out), "stage2": lambda: v_stage2(cfg, proc, out)}
    for s in args.sections:
        try:
            fns[s]()
        except Exception as exc:     # a check that cannot run is a failure, not a crash
            check(s, "section ran", False, f"{type(exc).__name__}: {exc}")
    if args.recompute:
        try:
            v_recompute(cfg, proc, args.recompute)
        except Exception as exc:
            check("recompute", "section ran", False, f"{type(exc).__name__}: {exc}")

    res = pd.DataFrame(RESULTS)
    res.to_csv(out / "validation.csv", index=False)
    counts = res["status"].value_counts()
    lines = ["# Validation", "", f"Checks: {len(res)}. " + ", ".join(
        f"{k} {counts.get(k, 0)}" for k in ["PASS", "WARN", "FAIL", "INFO"]), ""]
    for s, g in res.groupby("section", sort=False):
        lines += [f"## {s}", "", "| Status | Check | Detail |", "|---|---|---|"]
        lines += [f"| {r.status} | {r.check} | {str(r.detail).replace('|', '/')} |" for r in g.itertuples()]
        lines.append("")
    (out / "validation.md").write_text("\n".join(lines))
    for r in res.itertuples():
        if r.status != "PASS":
            print(f"{r.status:4}  {r.section:9}  {r.check}: {r.detail}")
    print(f"{len(res)} checks: " + ", ".join(f"{k} {v}" for k, v in counts.items())
          + f" -> {out / 'validation.md'}")
    sys.exit(1 if counts.get("FAIL", 0) else 0)


if __name__ == "__main__":
    main()
