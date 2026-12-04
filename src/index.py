"""The connectivity index: indicators -> pillars -> index (docs/INDEX.md).

Reads   data/processed/city_metrics.csv     street indicators (connectivity.py)
        data/processed/transit_cities.csv   transit indicators (transit.py)
        data/processed/logistics_cities.csv logistics indicators (logistics.py), scored
                                            as a side pillar: beside the index, not in it
Writes  data/processed/index.csv            indicators, z-scores, pillars, index, rank
        data/processed/index_reference.csv  the mean and sd each indicator was scaled by
                                            (so a single neighbourhood can be scored on the same scale)
        outputs/index_robustness.csv        how the ranking moves under other choices
        outputs/index_correlations.csv      indicator correlation matrix

    python src/index.py
"""
import numpy as np
import pandas as pd
from scipy import stats

from common import load_config

# indicators measured raw, and the transform applied before scaling
TRANSFORMS = {
    "log_intersection_density": ("intersection_density", np.log),
    "log_service_intensity": ("service_intensity", np.log1p),
    "log_freight_jobs_per_1000": ("freight_jobs_per_1000", np.log),
    "log_intermodal_km": ("intermodal_km", np.log),
}


def standardise(x, mean=None, sd=None, cap=None):
    mean = x.mean() if mean is None else mean
    sd = x.std() if sd is None else sd
    z = (x - mean) / sd
    return z.clip(-cap, cap) if cap else z


def redundant_groups(city, pillars, r):
    """Step 5: indicators of one pillar correlated above r across the cities
    measure one thing twice, so they are averaged into one before the pillar
    mean (joined transitively if there are more than two)."""
    groups = []
    for p in pillars.values():
        inds = list(p["indicators"])
        c = city[inds].corr().abs()
        root = {i: i for i in inds}
        find = lambda i: i if root[i] == i else find(root[i])
        for a_i, a in enumerate(inds):
            for b in inds[a_i + 1:]:
                if c.at[a, b] > r:
                    root[find(b)] = find(a)
        sets = {}
        for i in inds:
            sets.setdefault(find(i), []).append(i)
        groups += [tuple(g) for g in sets.values() if len(g) > 1]
    return groups


def build(city, pillars, cap, how="z", combine="arithmetic", merge=None):
    """Indicator z-scores -> pillar scores -> index. `how` and `combine`
    switch on the alternatives the robustness check compares; `merge` lists
    redundant indicator groups averaged into one before the pillar mean."""
    z, ref = {}, []
    for pname, p in pillars.items():
        for ind, sign in p["indicators"].items():
            x = sign * city[ind]
            if how == "minmax":
                z[ind] = (x - x.min()) / (x.max() - x.min())
            elif how == "rank":
                z[ind] = x.rank(pct=True)
            else:
                z[ind] = standardise(x, cap=cap)
            partners = [i for g in (merge or []) if ind in g for i in g if i != ind]
            ref.append({"indicator": ind, "pillar": pname, "sign": sign,
                        "mean": city[ind].mean(), "sd": city[ind].std(),
                        "averaged_with": "; ".join(partners)})
    z = pd.DataFrame(z, index=city.index)
    pil = {}
    for pname, p in pillars.items():
        inds = list(p["indicators"])
        units, seen = [], set()
        for i in inds:     # an indicator, or the average of its redundant group
            g = next((g for g in (merge or []) if i in g and set(g) <= set(inds)), None)
            if g is None:
                units.append(z[i])
            elif g not in seen:
                seen.add(g)
                units.append(z[list(g)].mean(axis=1, skipna=False))
        raw = pd.concat(units, axis=1).mean(axis=1, skipna=False)
        # re-scaled so each pillar has the same spread: equal weights stay equal
        pil[pname] = standardise(raw) if how == "z" else raw
    pil = pd.DataFrame(pil, index=city.index)
    w = pd.Series({k: v["weight"] for k, v in pillars.items()})
    if combine == "geometric":
        # needs positive scores: shift each pillar to 1..11
        pos = pil.apply(lambda s: 1 + 10 * (s - s.min()) / (s.max() - s.min()))
        index = np.exp((np.log(pos) * w).sum(axis=1, min_count=len(w)) / w.sum())
    else:
        index = (pil * w).sum(axis=1, min_count=len(w)) / w.sum()
        if how == "z":   # back to unit spread: +1 = one standard deviation
            index = standardise(index)
    return z, pil, index, pd.DataFrame(ref)


def connected_mean_circuity(proc):
    """Circuity as the index used it before 26 November 2026: connected
    pairs only, arithmetic mean over a city's squares (for the robustness
    check; routes now also use the square's margin)."""
    pts = pd.read_csv(proc / "point_metrics.csv", dtype={"uace": str})
    return (pts.groupby("uace")["route_circuity_connected"].mean()
            .rename("route_circuity_connected_mean").reset_index())


def prepare(city):
    """Apply the transforms (log, log1p) to the raw indicators."""
    city = city.copy()
    for new, (src, f) in TRANSFORMS.items():
        if src in city:
            city[new] = f(city[src])
    return city


# Measurement alternatives: an indicator's source column swapped for another
# version of it, then the index rebuilt the same way.
MEASUREMENT_VARIANTS = {
    "circuity: connected pairs only, mean (before 26 Nov 2026)":
        {"route_circuity": "route_circuity_connected_mean"},
    "transit: weekday midday only (09-15)":
        {"service_intensity": "service_intensity__weekday_midday",
         "frequent_coverage": "frequent_coverage__weekday_midday",
         "transit_reach": "transit_reach__weekday_midday"},
    "transit reach: plain share, not distance-standardised":
        {"transit_reach": "transit_reach_raw"},
}


def robustness(city, pillars, cap, headline, merge):
    variants = {
        "min-max scaling": build(city, pillars, cap, how="minmax", merge=merge)[2],
        "rank scaling": build(city, pillars, cap, how="rank", merge=merge)[2],
        "geometric mean of pillars": build(city, pillars, cap, combine="geometric", merge=merge)[2],
        "no outlier cap": build(city, pillars, None, merge=merge)[2],
    }
    if merge:
        variants["redundant indicators kept separate"] = build(city, pillars, cap)[2]
    for pname in pillars:
        others = {k: v for k, v in pillars.items() if k != pname}
        if others:
            variants[f"{pname} pillar only"] = build(city, {pname: pillars[pname]}, cap, merge=merge)[2]
        for ind in pillars[pname]["indicators"]:
            if len(pillars[pname]["indicators"]) > 1:
                trimmed = {k: dict(v, indicators=dict(v["indicators"])) for k, v in pillars.items()}
                del trimmed[pname]["indicators"][ind]
                variants[f"without {ind}"] = build(city, trimmed, cap, merge=merge)[2]
    for name, swap in MEASUREMENT_VARIANTS.items():
        if all(v in city for v in swap.values()):
            alt = prepare(city.assign(**{k: city[v] for k, v in swap.items()}))
            variants[name] = build(alt, pillars, cap, merge=merge)[2]
    # first principal component of all indicators, as data-driven weights
    inds = [i for p in pillars.values() for i in p["indicators"]]
    signs = {i: s for p in pillars.values() for i, s in p["indicators"].items()}
    zall = pd.DataFrame({i: standardise(signs[i] * city[i]) for i in inds}).dropna()
    if len(zall) > len(inds):
        u, s, vt = np.linalg.svd(zall.to_numpy(), full_matrices=False)
        load = vt[0] * np.sign(vt[0].sum())
        variants["first principal component"] = pd.Series(zall.to_numpy() @ load, index=zall.index)

    head_rank = headline.rank(ascending=False)
    rows = []
    for name, v in variants.items():
        ok = headline.notna() & v.notna()
        shift = (v[ok].rank(ascending=False) - head_rank[ok]).abs()
        rows.append({"variant": name, "n": int(ok.sum()),
                     "spearman_with_headline": stats.spearmanr(headline[ok], v[ok])[0],
                     "median_rank_shift": shift.median(), "max_rank_shift": shift.max(),
                     "city_moving_most": city.loc[shift.idxmax(), "name"] if len(shift) else ""})
    return pd.DataFrame(rows)


def main():
    cfg = load_config()
    proc, out = cfg["paths"]["processed"], cfg["paths"]["outputs"]
    out.mkdir(parents=True, exist_ok=True)
    ix = cfg["index"]
    city = pd.read_csv(proc / "city_metrics.csv", dtype={"uace": str})
    for extra in ["transit_cities.csv", "logistics_cities.csv", "metro.csv"]:
        if (proc / extra).exists():
            more = pd.read_csv(proc / extra, dtype={"uace": str})
            # a column already present (name, population, pct_dvmt_freeway) is
            # kept from city_metrics.csv, not duplicated as _x and _y
            more = more.drop(columns=[c for c in more.columns
                                      if c != "uace" and (c in city.columns or c == "fingerprint")])
            city = city.merge(more, on="uace", how="left")
    city = city.merge(connected_mean_circuity(proc), on="uace", how="left")
    city = prepare(city)

    pillars = {k: v for k, v in ix["pillars"].items()
               if all(i in city for i in v["indicators"])}
    skipped = set(ix["pillars"]) - set(pillars)
    if skipped:
        print(f"pillars without data yet, left out: {sorted(skipped)}")
    city = city.set_index("uace", drop=False)
    merge = redundant_groups(city, pillars, ix["redundancy_r"]) if ix.get("merge_redundant", True) else []
    for g in merge:
        print(f"redundant (|r| > {ix['redundancy_r']}): {' and '.join(g)} averaged into one "
              f"before the pillar mean (docs/INDEX.md, step 5)")
    z, pil, index, ref = build(city, pillars, ix["outlier_cap_z"], merge=merge)
    missing = index.isna().sum()
    if missing:
        print(f"{missing} cities lack an indicator and get no index: "
              f"{list(city.loc[index.isna(), 'name'])}")

    # side pillars: same scaling, own score, no part in the index
    side = {k: dict(v, weight=1) for k, v in ix.get("side_pillars", {}).items()
            if all(i in city for i in v["indicators"])}
    for sname in set(ix.get("side_pillars", {})) - set(side):
        print(f"side pillar without data yet, left out: {sname}")
    if side:
        side_merge = redundant_groups(city, side, ix["redundancy_r"]) if ix.get("merge_redundant", True) else []
        zs, ps, _, refs = build(city, side, ix["outlier_cap_z"], merge=side_merge)
        z, pil = z.join(zs), pil.join(ps)
        ref = pd.concat([ref, refs.assign(side=True)], ignore_index=True)
        ref["side"] = ref["side"].fillna(False).astype(bool)

    res = city.join(z.add_prefix("z_")).join(pil.add_prefix("pillar_"))
    res["connectivity_index"] = index
    res["rank"] = index.rank(ascending=False, method="min")
    res.sort_values("rank").to_csv(proc / "index.csv", index=False)
    ref.to_csv(proc / "index_reference.csv", index=False)

    inds = [i for p in pillars.values() for i in p["indicators"]]
    corr = city[inds].corr()
    corr.to_csv(out / "index_correlations.csv")
    high = [(a, b, corr.at[a, b]) for i, a in enumerate(inds) for b in inds[i + 1:]
            if abs(corr.at[a, b]) > ix["redundancy_r"]]
    for a, b, r in high:
        print(f"redundant? {a} and {b} correlate at {r:.2f} (docs/INDEX.md, step 5)")

    rob = robustness(city, pillars, ix["outlier_cap_z"], index, merge)
    rob.to_csv(out / "index_robustness.csv", index=False)
    cols = ["rank", "name", "connectivity_index"] + [f"pillar_{p}" for p in [*pillars, *side]]
    print(res.sort_values("rank")[cols].to_string(index=False, float_format=lambda v: f"{v:.2f}"))
    print(rob.to_string(index=False, float_format=lambda v: f"{v:.2f}"))


if __name__ == "__main__":
    main()
