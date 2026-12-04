"""City versus suburbs, within each urban area: are central-city neighbourhoods
better connected than suburban ones, by how much, and in which cities?
(docs/METHODOLOGY.md, section 6; the urban-area-level tests are in stage 2.)

Each sampled neighbourhood (and, for B2, every tract) is "central" when its
population centre lies in a city named in its metro's title, else "suburb"
(src/metro.py). For each indicator, the gap is estimated within cities:

    indicator ~ central + city fixed effects        (errors clustered by city)

on the neighbourhoods of cities with at least `location.min_points_each_side`
on each side. Gaps are reported raw and in the index's units: divided by the
indicator's standard deviation across the 100 cities and oriented so that
positive means more connected (index_reference.csv). A neighbourhood-level
score per pillar (the mean of its indicators in those units) gives each
city's own central-suburb gap.

Reads   point_metrics.csv, transit_points.csv, transit_tracts.csv,
        tract_location.csv, metro.csv, index_reference.csv
Writes  outputs/location_gaps.csv       pooled within-city gap per indicator
        outputs/location_by_city.csv    each city's central and suburban means
        outputs/location_central_vs_suburb.png

    python src/location.py
"""
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import statsmodels.formula.api as smf

from common import load_config
from stage1_scaling import ACCENT, AXIS, CONTEXT, GRID, INK, INK_2, short

# neighbourhood value -> the index indicator it is a version of
POINT_INDICATORS = {
    "log_intersection_density": ("intersection_density", np.log),
    "share_4way": ("share_4way", None),
    "share_dead_end": ("share_dead_end", None),
    "route_circuity": ("route_circuity", None),
    "log_service_intensity": ("service_intensity", np.log1p),
    "frequent_coverage": ("frequent_share", None),        # the sampled tract's own share
    "transit_reach": ("transit_reach", None),
}
LABELS = {
    "log_intersection_density": "A1 Intersection density (log)",
    "share_4way": "A2 Share of 4-way intersections",
    "share_dead_end": "A3 Share of dead ends (reversed)",
    "route_circuity": "A4 Route circuity (reversed)",
    "log_service_intensity": "B1 Service intensity (log)",
    "frequent_coverage": "B2 Frequent-transit coverage",
    "transit_reach": "B3 Transit reach",
    "streets_score": "Streets: mean of A1-A4",
    "transit_score": "Transit: mean of B1-B3",
}


def load(cfg):
    proc = cfg["paths"]["processed"]
    s = {"dtype": {"uace": str, "tract_geoid": str}}
    pts = pd.read_csv(proc / "point_metrics.csv", **s)
    tp = pd.read_csv(proc / "transit_points.csv", **s)
    tp = tp[tp["period"] == "week"]
    tt = pd.read_csv(proc / "transit_tracts.csv", **s)
    loc = pd.read_csv(proc / "tract_location.csv", **s)
    metro = pd.read_csv(proc / "metro.csv", dtype={"uace": str})
    ref = pd.read_csv(proc / "index_reference.csv").set_index("indicator")
    d = (pts.merge(tp[["uace", "point", "service_intensity", "transit_reach"]], on=["uace", "point"])
         .merge(tt[["uace", "tract_geoid", "frequent_share"]], on=["uace", "tract_geoid"], how="left")
         .merge(loc[["uace", "tract_geoid", "location"]], on=["uace", "tract_geoid"], how="left")
         .merge(metro[["uace", "name", "population", "metro_region", "ua_role"]], on="uace"))
    d["central"] = (d["location"] == "central").astype(int)
    # each indicator in the index's units: oriented, over the between-city sd
    for ind, (src, f) in POINT_INDICATORS.items():
        x = d[src] if f is None else f(d[src])
        d[ind] = x
        d[f"z_{ind}"] = ref.at[ind, "sign"] * (x - ref.at[ind, "mean"]) / ref.at[ind, "sd"]
    streets = [i for i in POINT_INDICATORS if ref.at[i, "pillar"] == "streets"]
    transit = [i for i in POINT_INDICATORS if ref.at[i, "pillar"] == "transit"]
    d["z_streets_score"] = d[[f"z_{i}" for i in streets]].mean(axis=1, skipna=False)
    d["z_transit_score"] = d[[f"z_{i}" for i in transit]].mean(axis=1, skipna=False)
    tracts = (tt.merge(loc[["uace", "tract_geoid", "location", "population"]], on=["uace", "tract_geoid"])
              .assign(central=lambda x: (x["location"] == "central").astype(int)))
    return d, tracts, ref


def within_gap(d, col, weights=None):
    """Central minus suburb, within cities, errors clustered by city."""
    x = d[[col, "central", "uace"] + ([weights] if weights else [])].dropna()
    if x["central"].nunique() < 2:
        return None
    model = smf.wls if weights else smf.ols
    kw = {"weights": x[weights]} if weights else {}
    fit = model(f"{col} ~ central + C(uace)", data=x, **kw).fit(
        cov_type="cluster", cov_kwds={"groups": pd.factorize(x["uace"])[0]})
    lo, hi = fit.conf_int().loc["central"]
    return {"gap": fit.params["central"], "ci_low": lo, "ci_high": hi, "p": fit.pvalues["central"],
            "n": int(fit.nobs), "n_cities": x["uace"].nunique()}


def main():
    cfg = load_config()
    out = cfg["paths"]["outputs"]
    out.mkdir(parents=True, exist_ok=True)
    k = cfg["location"]["min_points_each_side"]
    d, tracts, ref = load(cfg)
    sides = d.groupby("uace")["central"].agg(["sum", "count"])
    both = sides[(sides["sum"] >= k) & (sides["count"] - sides["sum"] >= k)].index
    db = d[d["uace"].isin(both)]
    print(f"{d['central'].sum()} of {len(d)} neighbourhoods are in central cities; "
          f"{len(both)} cities have at least {k} on each side")

    rows = []
    for ind in list(POINT_INDICATORS) + ["streets_score", "transit_score"]:
        z = within_gap(db, f"z_{ind}")
        raw = within_gap(db, ind) if ind in POINT_INDICATORS else None
        rows.append({"indicator": ind, "label": LABELS[ind], "level": "neighbourhood",
                     **{f"{k}_z": v for k, v in z.items() if k not in ("n", "n_cities")},
                     "gap_raw": raw["gap"] if raw else np.nan, "n": z["n"], "n_cities": z["n_cities"]})
    # B2 on every tract (not only the sampled ones), weighted by each tract's
    # share of its city's residents: every city weighs the same, as with the
    # 20 sampled squares, so the two estimates are comparable (with raw
    # population weights, New York's 4,700 tracts would dominate)
    tb = tracts[tracts["uace"].isin(both)].copy()
    tb["w"] = tb["population"] / tb.groupby("uace")["population"].transform("sum")
    r = ref.loc["frequent_coverage"]
    tb["z_frequent_coverage"] = r["sign"] * (tb["frequent_share"] - r["mean"]) / r["sd"]
    z = within_gap(tb, "z_frequent_coverage", weights="w")
    raw = within_gap(tb, "frequent_share", weights="w")
    rows.append({"indicator": "frequent_coverage_all_tracts",
                 "label": "B2 Frequent-transit coverage, every tract", "level": "tract",
                 **{f"{k}_z": v for k, v in z.items() if k not in ("n", "n_cities")},
                 "gap_raw": raw["gap"], "n": z["n"], "n_cities": z["n_cities"]})
    gaps = pd.DataFrame(rows)
    gaps.to_csv(out / "location_gaps.csv", index=False)
    print(gaps[["label", "gap_z", "ci_low_z", "ci_high_z", "p_z", "gap_raw", "n", "n_cities"]]
          .to_string(index=False, float_format=lambda v: f"{v:+.3f}"))

    # each city's central and suburban means (index units), where both sides exist
    by = (db.groupby(["uace", "name", "population", "location"])
          [["z_streets_score", "z_transit_score"]].mean().unstack("location"))
    by.columns = [f"{a.replace('z_', '')}_{b}" for a, b in by.columns]
    by = by.reset_index()
    n = db.groupby("uace")["central"].agg(n_central="sum", n_points="count")
    by = by.merge(n, on="uace")
    by["n_suburb"] = by["n_points"] - by["n_central"]
    for s in ("streets_score", "transit_score"):
        by[f"{s}_gap"] = by[f"{s}_central"] - by[f"{s}_suburb"]
    by = by.sort_values("population", ascending=False)
    by.to_csv(out / "location_by_city.csv", index=False)
    plot(gaps, by, out / "location_central_vs_suburb.png", cfg["sample"].get("always_include", []))
    print(f"-> {out}")


def style(ax):
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(AXIS)
    ax.tick_params(colors=INK_2, labelsize=8.5)
    ax.grid(True, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)


def plot(gaps, by, path, highlight):
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(13, 6.4), dpi=150,
                                 gridspec_kw={"width_ratios": [1.1, 1]})
    style(a1)
    a1.grid(False, axis="y")
    g = gaps.reset_index(drop=True)
    ys = -(g.index + (g.index >= 7) * 0.8 + (g.index >= 9) * 0.8)
    a1.axvline(0, color=AXIS, linewidth=1.2)
    for y, r in zip(ys, g.itertuples()):
        c = ACCENT if not (r.ci_low_z <= 0 <= r.ci_high_z) else CONTEXT
        a1.plot([r.ci_low_z, r.ci_high_z], [y, y], color=c, linewidth=2, solid_capstyle="round")
        a1.scatter([r.gap_z], [y], s=56, color=c, edgecolor="white", linewidth=1.5, zorder=3)
    a1.set_yticks(ys)
    a1.set_yticklabels(g["label"], fontsize=8.5, color=INK)
    a1.set_title("Central-city minus suburban neighbourhoods, same city", loc="left",
                 color=INK, fontsize=11, pad=30)
    a1.text(0, 1.015, "Index units: between-city standard deviations, + = more connected.\n"
            f"95% CI, compared within each city (fixed effects), {int(g['n_cities'].iloc[0])} cities.",
            transform=a1.transAxes, color=INK_2, fontsize=8, va="bottom", linespacing=1.4)
    a1.set_xlabel("Gap in index units", color=INK_2, fontsize=9.5)

    style(a2)
    hi = by["name"].isin(highlight)
    a2.axhline(0, color=AXIS, linewidth=1.2); a2.axvline(0, color=AXIS, linewidth=1.2)
    a2.scatter(by.loc[~hi, "streets_score_gap"], by.loc[~hi, "transit_score_gap"], s=30,
               color=CONTEXT, edgecolor="white", linewidth=1.5, zorder=2)
    a2.scatter(by.loc[hi, "streets_score_gap"], by.loc[hi, "transit_score_gap"], s=56,
               color=ACCENT, edgecolor="white", linewidth=1.5, zorder=3)
    lab = pd.concat([by[hi], by.nlargest(3, "transit_score_gap"), by.nlargest(2, "streets_score_gap"),
                     by.nsmallest(2, "streets_score_gap")]).drop_duplicates("uace")
    for r in lab.itertuples():
        a2.annotate(short(r.name), (r.streets_score_gap, r.transit_score_gap), xytext=(5, 3),
                    textcoords="offset points", fontsize=8, color=INK)
    a2.set_title("Each city's central-suburban gap", loc="left", color=INK, fontsize=11, pad=30)
    a2.text(0, 1.015, f"{len(by)} cities with 3+ sampled neighbourhoods on each side.\n"
            "Few squares per side, so a single city's gap is noisy.", transform=a2.transAxes,
            color=INK_2, fontsize=8, va="bottom", linespacing=1.4)
    a2.set_xlabel("Streets gap (index units)", color=INK_2, fontsize=9.5)
    a2.set_ylabel("Transit gap (index units)", color=INK_2, fontsize=9.5)
    fig.text(0.01, 0.01, "Central: tract population centre inside a city named in its metro's title "
             "(OMB 2023), e.g. Chicago, Naperville, Elgin. Neighbourhoods: the 20 sampled squares "
             "per city; B2 also on every tract, each city weighted equally.", color=INK_2, fontsize=7.5)
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(path)
    plt.close(fig)


if __name__ == "__main__":
    main()
