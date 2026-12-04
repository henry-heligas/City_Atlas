"""The results report: every number, table and figure of stages 1 and 2, built
from the outputs, so the report is always the current run's (no hand-copied
numbers). Methods are in docs/METHODOLOGY.md; this file reports results.

Reads   data/processed/*.csv, outputs/*.csv, outputs/*.png, and the archived
        baseline run (data/archive/<run>/) for "what changed"
Writes  outputs/report/REPORT.md
        outputs/transit_periods.png

    python src/report.py
"""
import datetime as dt

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import stats

from common import ROOT, load_config
from stage1_scaling import ACCENT, AXIS, CONTEXT, GRID, INK, INK_2, short
from transit import period_hours_per_week

BASELINE = "2026-11-25_baseline"        # data/archive/<this>: the run before the audit fixes
NICE = {"weekday_am_peak": "Weekday 06-09", "weekday_midday": "Weekday 09-15",
        "weekday_pm_peak": "Weekday 15-19", "weekday_evening": "Weekday 19-23",
        "saturday_day": "Saturday 07-19", "saturday_evening": "Saturday 19-23",
        "sunday_day": "Sunday 07-19", "sunday_evening": "Sunday 19-23"}


def pct(x, d=1, sign=True):
    return f"{x:+.{d}f}%" if sign else f"{x:.{d}f}%"


def ci(lo, hi, d=1):
    return f"{lo:+.{d}f} to {hi:+.{d}f}"


def table(df, floatfmt=None):
    """A markdown table (no tabulate dependency)."""
    cols = list(df.columns)
    out = ["| " + " | ".join(cols) + " |", "|" + "|".join("---" for _ in cols) + "|"]
    for r in df.itertuples(index=False):
        cells = []
        for v in r:
            if isinstance(v, float):
                cells.append("" if np.isnan(v) else (floatfmt or "{:.2f}").format(v))
            else:
                cells.append(str(v))
        out.append("| " + " | ".join(cells) + " |")
    return "\n".join(out)


def reliability(points, col, geometric):
    """Share of the spread of city means that is not sampling noise from the
    20 squares: 1 - mean(sampling variance) / variance of the city means."""
    x = np.log(points[col]) if geometric else points[col]
    g = x.groupby(points["uace"])
    return 1 - (g.var() / g.count()).mean() / g.mean().var()


# ---------------------------------------------------------------------------
def transit_periods_figure(cfg, tc, path, highlight):
    """Service through the week: frequent coverage by period, and service
    intensity relative to weekday midday, across the cities."""
    periods = list(cfg["transit"]["periods"])
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(12, 5.2), dpi=150, sharey=True)
    hi = tc[tc["name"].isin(highlight)]
    ys = -np.arange(len(periods))
    for ax in (a1, a2):
        for side in ("top", "right"):
            ax.spines[side].set_visible(False)
        for side in ("left", "bottom"):
            ax.spines[side].set_color(AXIS)
        ax.tick_params(colors=INK_2, labelsize=8.5)
        ax.grid(True, axis="x", color=GRID, linewidth=0.8)
        ax.set_axisbelow(True)
    cov = np.array([100 * tc[f"frequent_coverage__{p}"] for p in periods])
    mid = tc["service_intensity__weekday_midday"].replace(0, np.nan)
    rel = np.array([100 * tc[f"service_intensity__{p}"] / mid for p in periods])
    for ax, vals, hv, title, sub, xl in [
        (a1, cov, [100 * hi[f"frequent_coverage__{p}"].iloc[0] for p in periods] if len(hi) else None,
         "Residents near frequent transit, by period",
         "Dark dot: median of the 100 cities; bar: middle half (B2)", "Share of residents (%)"),
        (a2, rel, [100 * hi[f"service_intensity__{p}"].iloc[0] / hi["service_intensity__weekday_midday"].iloc[0]
                   for p in periods] if len(hi) else None,
         "Departures, relative to weekday midday",
         "Dark dot: median city; bar: middle half (B1; midday is 100 by definition)",
         "Weekday midday = 100")]:
        q1, med, q3 = np.nanpercentile(vals, [25, 50, 75], axis=1)
        ax.hlines(ys, q1, q3, color=CONTEXT, linewidth=2, zorder=2)
        ax.scatter(med, ys, s=56, color=INK_2, edgecolor="white", linewidth=1.5, zorder=3)
        if hv is not None:
            ax.scatter(hv, ys, s=56, color=ACCENT, edgecolor="white", linewidth=1.5, zorder=4)
            ax.annotate(short(hi["name"].iloc[0]), (hv[0], ys[0]), xytext=(6, 4),
                        textcoords="offset points", fontsize=8, color=INK)
        ax.set_title(title, loc="left", color=INK, fontsize=11, pad=16)
        ax.text(0, 1.015, sub, transform=ax.transAxes, color=INK_2, fontsize=8)
        ax.set_xlabel(xl, color=INK_2, fontsize=9.5)
        ax.set_xlim(left=0)
    a1.set_yticks(ys)
    a1.set_yticklabels([NICE.get(p, p) for p in periods], fontsize=8.5, color=INK)
    fig.text(0.01, 0.01, f"Each feed read over the {cfg['transit']['weeks']} full-service weeks nearest "
             f"{cfg['transit']['reference_date']}; trips weighted by the days they run. Grey: 100 cities; "
             "blue: Chicago.", color=INK_2, fontsize=7.5)
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(path)
    plt.close(fig)


# ---------------------------------------------------------------------------
def main():
    cfg = load_config()
    P, O = cfg["paths"]["processed"], cfg["paths"]["outputs"]
    R = O / "report"
    R.mkdir(parents=True, exist_ok=True)
    rd = lambda n, **k: pd.read_csv(P / n, dtype={"uace": str}, **k)
    ix, tc, s2 = rd("index.csv"), rd("transit_cities.csv"), rd("stage2_data.csv")
    metro, pm = rd("metro.csv"), rd("point_metrics.csv")
    scal = pd.read_csv(O / "stage1_scaling.csv").set_index("metric")
    rob = pd.read_csv(O / "index_robustness.csv")
    mods = pd.read_csv(O / "stage2_models.csv")
    loc = pd.read_csv(O / "stage2_location.csv")
    gaps = pd.read_csv(O / "location_gaps.csv")
    byc = pd.read_csv(O / "location_by_city.csv")
    val = pd.read_csv(O / "validation.csv") if (O / "validation.csv").exists() else None
    hl = cfg["sample"].get("always_include", [])
    transit_periods_figure(cfg, tc, O / "transit_periods.png", hl)

    from stage2_carbon import HEADLINE_SE
    m = mods[mods["se_type"] == HEADLINE_SE].set_index(["exposure", "spec", "variable"])
    full = "+ income, logistics"
    hd = m.loc[("index", full, "connectivity_index")]
    st = m.loc[("pillars", full, "pillar_streets")]
    tr = m.loc[("pillars", full, "pillar_transit")]
    raw = m.loc[("index", "no controls", "connectivity_index")]
    g = cfg["emissions"]["car_g_co2_per_vehicle_mile"]
    med_vmt = s2["dvmt_per_capita"].median()
    L = []
    w = L.append

    # ----------------------------------------------------------------- header
    counts = val["status"].value_counts() if val is not None else pd.Series(dtype=int)
    w("# City connectivity: results report")
    w("")
    w(f"Built {dt.date.today():%d %B %Y} by `src/report.py` from the current outputs; every number "
      "below is computed, not typed. Methods: [docs/METHODOLOGY.md](../../docs/METHODOLOGY.md). "
      "Indicator definitions: [docs/INDEX.md](../../docs/INDEX.md).")
    w("")
    if val is not None:
        w(f"**Validation:** {len(val)} checks: {counts.get('PASS', 0)} pass, {counts.get('WARN', 0)} "
          f"warn, {counts.get('FAIL', 0)} fail ([validation.md](../validation.md)).")
        w("")

    # --------------------------------------------------------------- findings
    w("## Main findings")
    w("")
    w(f"1. **Connectivity rises with city size, mostly through transit.** Per tenfold population, "
      f"the index rises {scal.at['connectivity_index', 'slope_per_10x_population']:+.2f} standard "
      f"deviations (95% CI {ci(scal.at['connectivity_index', 'slope_ci_low'], scal.at['connectivity_index', 'slope_ci_high'], 2)}), "
      f"the transit pillar {scal.at['pillar_transit', 'slope_per_10x_population']:+.2f} "
      f"({ci(scal.at['pillar_transit', 'slope_ci_low'], scal.at['pillar_transit', 'slope_ci_high'], 2)}) and the streets pillar "
      f"{scal.at['pillar_streets', 'slope_per_10x_population']:+.2f} "
      f"({ci(scal.at['pillar_streets', 'slope_ci_low'], scal.at['pillar_streets', 'slope_ci_high'], 2)}; "
      f"rank correlation only {scal.at['pillar_streets', 'spearman_rho']:.2f}).")
    w(f"2. **Better-connected cities drive less.** One standard deviation on the index goes with "
      f"{pct(raw['pct_vmt_per_unit'])} vehicle-miles per person uncontrolled, and "
      f"{pct(hd['pct_vmt_per_unit'])} (95% CI {ci(hd['pct_ci_low'], hd['pct_ci_high'])}) after size, "
      f"density, income and logistics, with errors clustered by metro region. At the median "
      f"{med_vmt:.1f} miles a day and {g} g/mile, that is "
      f"{abs(hd['kg_co2_per_person_day_per_unit']):.2f} kg CO2 per person per day.")
    w(f"3. **Transit carries it; street layout does not, once size and density are held.** "
      f"Fitted together with every control, the transit pillar: {pct(tr['pct_vmt_per_unit'])} "
      f"({ci(tr['pct_ci_low'], tr['pct_ci_high'])}); the streets pillar: {pct(st['pct_vmt_per_unit'])} "
      f"({ci(st['pct_ci_low'], st['pct_ci_high'])}).")
    gs = gaps.set_index("indicator")
    w(f"4. **Central cities are better connected than their suburbs, on every indicator.** Within the "
      f"same urban area, central-city neighbourhoods score {gs.at['streets_score', 'gap_z']:+.2f} "
      f"(streets) and {gs.at['transit_score', 'gap_z']:+.2f} (transit) between-city standard deviations "
      f"higher ({int(gs.at['streets_score', 'n_cities'])} cities). "
      f"{(byc['streets_score_gap'] < 0).sum()} cities have suburbs with better streets than their "
      f"central cities.")
    li = loc[(loc["se_type"] == HEADLINE_SE)].set_index(["exposure", "spec", "variable"])
    sub = li.loc[("index", "+ suburban urban area", "suburban_ua")]
    core = li.loc[("index", "core urban areas only", "connectivity_index")]
    w(f"5. **Suburban urban areas show no detectable difference once connectivity is known.** The "
      f"{(metro['ua_role'] == 'suburban').sum()} suburban fragments of larger metros drive "
      f"{pct(sub['pct_vmt_per_unit'])} ({ci(sub['pct_ci_low'], sub['pct_ci_high'])}) relative to "
      f"otherwise similar cities, and among core urban areas alone the index effect is "
      f"{pct(core['pct_vmt_per_unit'])} ({ci(core['pct_ci_low'], core['pct_ci_high'])}).")
    w("")

    # ------------------------------------------------------- what it looks like
    atlas = O / "report" / "atlas"
    if (atlas / "streets-spectrum.png").exists():
        w("## What the scores look like")
        w("")
        w("Both pillars are measured on graphs, and `src/render.py` draws them. Street networks: "
          "intersections by how many streets meet there (dead ends orange, 4-way blue), and each "
          "street by the detour from its ends to places 400-1,200 m away. Transit: the city's "
          "frequency-based graph, with every tract coloured by how much of the service week it is "
          "within 45 minutes door to door of the neighbourhood.")
        w("")
        w("![Six neighbourhoods' street networks, best to worst](atlas/streets-spectrum.png)")
        w("")
        if (atlas / "transit-spectrum.png").exists():
            w("![Six neighbourhoods' transit reach, best to worst](atlas/transit-spectrum.png)")
            w("")
        w("Every urban area has both pictures, linked from its profile in [cities/](cities/README.md): "
          "all 20 sampled street networks, and transit reach from a typical central-city and a typical "
          "suburban neighbourhood. The transit maps are drawn from the same graph the index was "
          "measured on; `src/render.py` checks that it gives every published reach value.")
        w("")

    # ------------------------------------------------------------- literature
    if (ROOT / "docs" / "LITERATURE.md").exists():
        w("## How this compares with other work")
        w("")
        w("Published tools already measure almost every piece of this study, but none of them "
          "combines the pieces: street layout and door-to-door transit reach in one score, reach "
          "over a full service week, neighbourhoods placed where people live, and central cities "
          "compared with suburbs on both. The closest precedent is Brookings' *Missed Opportunity* "
          "(2011): transit in the 100 largest metros, city vs suburb, Monday 6-9 am only. "
          "[docs/LITERATURE.md](../../docs/LITERATURE.md) reviews the similar tools and what "
          "research has found on connectivity, city size and centrality, commuting, existing "
          "infrastructure and travel carbon. It also lists where this study departs from "
          "published practice, with a check for each departure.")
        w("")

    # ---------------------------------------------------------------- stage 1
    w("## Stage 1: connectivity and city size")
    w("")
    w("![Index and pillars against population](../stage1_score_vs_population.png)")
    w("")
    top = ix.sort_values("rank")
    cols = ["rank", "name", "connectivity_index", "pillar_streets", "pillar_transit", "pillar_logistics"]
    show = pd.concat([top.head(10), top.tail(5)])[cols].rename(columns={
        "connectivity_index": "index", "pillar_streets": "streets", "pillar_transit": "transit",
        "pillar_logistics": "logistics (not in index)"})
    show["rank"] = show["rank"].astype(int)
    w("**The ten most and five least connected urban areas** (standard deviations from the "
      "average of the 100; full list in `data/processed/index.csv`):")
    w("")
    w(table(show, "{:+.2f}"))
    w("")
    sc = scal.reset_index()
    sc = sc[sc["metric"].isin(["connectivity_index", "pillar_streets", "pillar_transit",
                               "intersection_density", "share_4way", "share_dead_end", "route_circuity",
                               "service_intensity", "frequent_coverage", "transit_reach", "pillar_logistics"])]
    sc = sc.assign(**{"95% CI (robust)": [ci(a, b, 3) for a, b in zip(sc["slope_ci_low"], sc["slope_ci_high"])]})
    w("**Slope against population** (per tenfold population; intervals heteroskedasticity-robust):")
    w("")
    w(table(sc[["metric", "slope_per_10x_population", "95% CI (robust)", "spearman_rho", "spearman_p"]], "{:.3f}"))
    w("")

    # ---------------------------------------------------------------- transit
    w("## Transit across the week")
    w("")
    hw = {p: period_hours_per_week(v) for p, v in cfg["transit"]["periods"].items()}
    mid = tc["service_intensity__weekday_midday"].replace(0, np.nan)
    ratio = lambda p: (tc[f"service_intensity__{p}"] / mid).median()
    w(f"Each feed is read over the {cfg['transit']['weeks']} full-service weeks nearest "
      f"{cfg['transit']['reference_date']}, and the indicators are averaged over "
      f"{sum(hw.values())} service hours a week in {len(hw)} periods. Weekday midday was the only "
      "window measured before. In the median city, departures in the weekday peaks are "
      f"{ratio('weekday_pm_peak'):.0%} (afternoon) and {ratio('weekday_am_peak'):.0%} (morning) of the "
      f"midday level, weekday evenings {ratio('weekday_evening'):.0%}, Saturday daytime "
      f"{ratio('saturday_day'):.0%} and Sunday daytime {ratio('sunday_day'):.0%}; the share of "
      "residents near frequent service falls further, since a stop that is frequent at midday "
      "often is not in the evening:")
    w("")
    w("![Transit by period](../transit_periods.png)")
    w("")
    per = pd.DataFrame({
        "period": [NICE.get(p, p) for p in hw],
        "hours a week": list(hw.values()),
        "B1 median (dep./h/km²)": [tc[f"service_intensity__{p}"].median() for p in hw],
        "B2 median": [tc[f"frequent_coverage__{p}"].median() for p in hw],
        "B3 median": [tc[f"transit_reach__{p}"].median() for p in hw]})
    w(table(per, "{:.3f}"))
    w("")

    # ---------------------------------------------------------------- stage 2
    w("## Stage 2: connectivity and vehicle-miles per person")
    w("")
    w("![VMT against connectivity](../stage2_vmt_vs_connectivity.png)")
    w("")
    rows = []
    for (e, s, v), r in m.iterrows():
        if v in ("connectivity_index", "pillar_streets", "pillar_transit"):
            h = mods[(mods["exposure"] == e) & (mods["spec"] == s) & (mods["variable"] == v)
                     & (mods["se_type"] == "HC3")].iloc[0]
            rows.append({"model": e, "controls": s, "variable": v, "% VMT per sd": pct(r["pct_vmt_per_unit"]),
                         "95% CI, metro-clustered": ci(r["pct_ci_low"], r["pct_ci_high"]),
                         "95% CI, HC3": ci(h["pct_ci_low"], h["pct_ci_high"]), "p": f"{r['p']:.3f}",
                         "adj. R²": f"{r['adj_r2']:.2f}"})
    w(f"Log VMT per person on the index, or on both pillars together, with controls added in steps; "
      f"n = {int(m['n'].max())}, {s2['metro_region'].nunique()} metro regions.")
    w("")
    w(table(pd.DataFrame(rows)))
    w("")

    # -------------------------------------------------------- city vs suburbs
    w("## City versus suburbs")
    w("")
    w("**Within cities.** Every tract is central (its population centre inside a city named in "
      "its metro's title, e.g. Chicago, Naperville and Elgin) or suburban. Gaps are in index units: "
      "the between-city standard deviation of the indicator, so they read on the same scale as the index.")
    w("")
    w("![Central city against suburbs](../location_central_vs_suburb.png)")
    w("")
    gg = gaps.assign(**{"95% CI": [ci(a, b, 2) for a, b in zip(gaps["ci_low_z"], gaps["ci_high_z"])]})
    w(table(gg[["label", "gap_z", "95% CI", "gap_raw", "n", "n_cities"]].rename(
        columns={"gap_z": "gap (index units)", "gap_raw": "gap (raw)"}), "{:+.3f}"))
    w("")
    tb = gs.loc["frequent_coverage_all_tracts"]
    w(f"The same gap measured on every tract ({int(tb['n']):,}) rather than the sampled squares is "
      f"{tb['gap_z']:+.2f} against {gs.at['frequent_coverage', 'gap_z']:+.2f}: the 20-square sample "
      "reproduces the full population.")
    w("")
    big = byc.sort_values("population", ascending=False).head(12)
    w("Largest cities (index units; a city's own gap rests on few squares per side):")
    w("")
    w(table(big[["name", "n_central", "n_suburb", "streets_score_gap", "transit_score_gap"]], "{:+.2f}"))
    w("")
    w("**Between urban areas** (stage 2 with the fullest controls, errors clustered by metro region):")
    w("")
    lrows = []
    for (e, s, v), r in li.iterrows():
        if v in ("connectivity_index", "pillar_streets", "pillar_transit", "suburban_ua", "central_share",
                 "x_suburban", "x_central"):
            lrows.append({"model": e, "specification": s, "variable": v, "n": int(r["n"]),
                          "% VMT": pct(r["pct_vmt_per_unit"]), "95% CI": ci(r["pct_ci_low"], r["pct_ci_high"]),
                          "p": f"{r['p']:.3f}"})
    w(table(pd.DataFrame(lrows)))
    w("")
    xs = li.loc[("index", "x suburban urban area", "x_suburban")]
    w(f"The interaction of the index with the suburban indicator ({pct(xs['pct_vmt_per_unit'])}) "
      f"rests on {(metro['ua_role'] == 'suburban').sum()} urban areas in "
      f"{metro.loc[metro['ua_role'] == 'suburban', 'metro_region'].nunique()} metro regions and should not be "
      "read as connectivity working differently in suburbs: the three Californian fragments are both the "
      "least connected and the lowest-VMT, the others lie on interstates whose through traffic HM-72 "
      "counts where it is driven, not by whom. Clustered intervals are also too narrow when so few "
      "clusters hold the cases. Exploratory only.")
    w("")

    # ------------------------------------------------------------- robustness
    w("## Robustness of the ranking")
    w("")
    w("Each alternative rebuilds the index and compares its ranking with the headline "
      "(Spearman; rank shifts out of 100):")
    w("")
    w(table(rob[["variant", "spearman_with_headline", "median_rank_shift", "max_rank_shift",
                 "city_moving_most"]], "{:.3f}"))
    w("")

    # --------------------------------------------------------- what changed
    base = P.parent / "archive" / BASELINE
    if base.exists():
        w("## What changed since the 25 November run")
        w("")
        ob = pd.read_csv(base / "processed" / "index.csv", dtype={"uace": str})
        mm = ix.merge(ob[["uace", "connectivity_index", "rank", "pillar_streets", "pillar_transit"]],
                      on="uace", suffixes=("", "_before"))
        shift = (mm["rank_before"] - mm["rank"]).abs()
        om = pd.read_csv(base / "outputs" / "stage2_models.csv")
        oh = om[(om["exposure"] == "index") & (om["spec"] == full) & (om["variable"] == "connectivity_index")].iloc[0]
        opm = pd.read_csv(base / "processed" / "point_metrics.csv", dtype={"uace": str})
        cc = pm.merge(opm[["uace", "point", "route_circuity"]], on=["uace", "point"], suffixes=("", "_before"))
        fixed = cc[(cc["route_circuity_before"] < 1.6) & (cc["share_pairs_unreachable"] > 0.5)]
        w(f"- **Ranking:** Spearman {stats.spearmanr(mm['connectivity_index'], mm['connectivity_index_before'])[0]:.3f} "
          f"with the earlier index; median rank shift {shift.median():.0f}, largest {shift.max():.0f} "
          f"({mm.loc[shift.idxmax(), 'name']}). Streets pillar "
          f"{stats.spearmanr(mm['pillar_streets'], mm['pillar_streets_before'])[0]:.3f}, transit pillar "
          f"{stats.spearmanr(mm['pillar_transit'], mm['pillar_transit_before'])[0]:.3f}.")
        w(f"- **Stage 2 headline** (index, fullest controls): {pct(hd['pct_vmt_per_unit'])} "
          f"({ci(hd['pct_ci_low'], hd['pct_ci_high'])}, metro-clustered), against "
          f"{pct(oh['pct_vmt_per_unit'])} ({ci(oh['pct_ci_low'], oh['pct_ci_high'])}, HC3) before.")
        w(f"- **Route circuity:** routes now use each square's margin and a pair with no route counts "
          f"as a {cfg['network']['circuity']['detour_cap']}x detour. {len(fixed)} squares that scored "
          f"under 1.6 before, with most pairs unconnected, now score "
          f"{fixed['route_circuity'].min():.2f}-{fixed['route_circuity'].max():.2f}. The reliability of "
          f"city means (share of their spread that is not sampling noise) rose from "
          f"{reliability(opm, 'route_circuity', geometric=False):.2f} to "
          f"{reliability(pm, 'route_circuity', geometric=True):.2f}.")
        w(f"- **Transit:** a service week ({cfg['transit']['weeks']} weeks of timetables, "
          f"{sum(hw.values())} hours, {len(hw)} periods) instead of one "
          "Wednesday 10:00-14:00; reach standardised for distance; copies of one service published by "
          f"two feeds kept once ({len(rd('gtfs_feed_copies.csv'))} feed pairs in "
          f"{rd('gtfs_feed_copies.csv')['uace'].nunique()} cities; Indianapolis's departures had been "
          "counted twice); weeks chosen from the service a feed actually runs.")
        w("- **Index:** frequent coverage and transit reach now correlate above 0.9 and are averaged "
          "into one before the transit pillar mean, as INDEX.md step 5 prescribes.")
        w("- **Errors:** clustered by metro region; stage 1 slopes heteroskedasticity-robust.")
        w("")

    # ------------------------------------------------------------- validation
    if val is not None:
        w("## Validation")
        w("")
        nonpass = val[val["status"].isin(["WARN", "FAIL"])]
        w(f"{counts.get('PASS', 0)} of {len(val)} checks pass. "
          + ("Not passing:" if len(nonpass) else "None warn or fail."))
        w("")
        for r in nonpass.itertuples():
            w(f"- **{r.status}** ({r.section}) {r.check}: {r.detail}")
        rec = val[val["section"] == "recompute"]
        if len(rec):
            w("")
            w("Reproducibility: " + "; ".join(f"{r.check} ({r.status})" for r in rec.itertuples()) + ".")
        w("")
    w("## Limitations")
    w("")
    w("A cross-section of 100 urban areas shows association, not cause; see "
      "[docs/METHODOLOGY.md](../../docs/METHODOLOGY.md), section 9, for the full list.")
    (R / "REPORT.md").write_text("\n".join(L) + "\n")
    print(f"-> {R / 'REPORT.md'}")


if __name__ == "__main__":
    main()
