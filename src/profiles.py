"""City and metro profiles: everything the study measured for each of the 100
urban areas, in two forms built from the same rows.

  outputs/report/profiles/cities.json    one row per urban area (scores, ranks,
                                          indicators, driving, metro, central city)
  outputs/report/profiles/periods.json   one row per urban area and service period
  outputs/report/profiles/squares.json   one row per sampled neighbourhood
  outputs/report/cities/<slug>.md         a readable profile per urban area
  outputs/report/cities/README.md         the list, grouped by metro region

Each JSON file is {rows, meta}; meta carries this script's own text, so a
reader of the profiles page can see how every number was made. "Predicted
VMT" is the stage 2 headline model (log VMT on the index, log population,
log density, log income and the logistics pillar) refitted here by OLS, and
"vs predicted" is how far the city's observed VMT sits from it.

    python src/profiles.py
"""
import datetime as dt
import json
import re
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.api as sm

from common import load_config
from report import NICE
from stage2_carbon import FULL, build_data
from transit import period_hours_per_week

# index indicators: (column, label, unit, decimals, higher is more connected)
INDICATORS = [
    ("intersection_density", "A1 Intersection density", "per km²", 1, True),
    ("share_4way", "A2 Four-way intersections", "% of nodes", 1, True),
    ("share_dead_end", "A3 Dead ends", "% of nodes", 1, False),
    ("route_circuity", "A4 Route circuity", "x straight line", 2, False),
    ("service_intensity", "B1 Transit departures", "per hour per km²", 1, True),
    ("frequent_coverage", "B2 Near frequent transit", "% of residents", 1, True),
    ("transit_reach", "B3 Transit reach in 45 min", "% of residents 3-15 km away", 1, True),
]
PERCENT = {"share_4way", "share_dead_end", "frequent_coverage", "transit_reach"}


def slugify(name):
    return re.sub(r"-+", "-", re.sub(r"[^a-z0-9]+", "-", name.lower())).strip("-")


def clean(v):
    """JSON-safe: NaN and numpy types to plain Python."""
    if isinstance(v, (np.floating, float)):
        return None if np.isnan(v) else round(float(v), 6)
    if isinstance(v, (np.integer,)):
        return int(v)
    if isinstance(v, (np.bool_,)):
        return bool(v)
    return v


def records(df):
    return [{k: clean(v) for k, v in r.items()} for r in df.to_dict("records")]


def rank_desc(s, higher_better=True):
    """1 = most connected (or best), ties share the lower rank."""
    return (s if higher_better else -s).rank(ascending=False, method="min")


def fmt(v, col, d=None):
    if v is None or (isinstance(v, float) and np.isnan(v)):
        return "–"
    if col in PERCENT:
        return f"{100 * v:.1f}%"
    return f"{v:,.{d if d is not None else 2}f}"


def ordinal(n):
    n = int(n)
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def main():
    cfg = load_config()
    P, O = cfg["paths"]["processed"], cfg["paths"]["outputs"]
    rd = lambda n: pd.read_csv(P / n, dtype={"uace": str, "tract_geoid": str, "cbsa": str, "csa": str})
    ix, metro, tc = rd("index.csv"), rd("metro.csv"), rd("transit_cities.csv")
    byc = pd.read_csv(O / "location_by_city.csv", dtype={"uace": str})
    copies = rd("gtfs_feed_copies.csv")
    ref = pd.read_csv(P / "index_reference.csv").set_index("indicator")

    # --- driving: observed against the stage 2 headline model
    s2 = build_data(cfg)
    cols = ["connectivity_index"] + FULL
    d = s2[["log_vmt"] + cols].dropna()
    fit = sm.OLS(d["log_vmt"], sm.add_constant(d[cols])).fit()
    s2["pred_vmt"] = np.exp(fit.predict(sm.add_constant(s2[cols])))
    s2["vmt_vs_predicted_pct"] = 100 * (s2["dvmt_per_capita"] / s2["pred_vmt"] - 1)

    c = ix.merge(metro[["uace", "cbsa", "cbsa_title", "csa_title", "metro_region", "ua_role",
                        "central_share", "title_cities", "anchor_city"]], on="uace", how="left",
                 suffixes=("", "_m"))
    for k in ["cbsa", "metro_region", "ua_role", "central_share", "title_cities", "anchor_city",
              "cbsa_title", "csa_title"]:
        if f"{k}_m" in c:
            c[k] = c[f"{k}_m"]
    c = c.merge(s2[["pred_vmt", "vmt_vs_predicted_pct", "co2_kg_per_person_day", "transit_commute_share",
                    "walk_bike_commute_share", "B19013_E001"]].rename(columns={"B19013_E001": "median_income"}),
                left_on="uace", right_index=True, how="left")
    c = c.merge(byc[["uace", "n_central", "n_suburb", "streets_score_gap", "transit_score_gap"]],
                on="uace", how="left")
    c["feed_copies"] = c["uace"].map(copies.groupby("uace").size()).fillna(0).astype(int)
    c["slug"] = c["name"].map(slugify)
    c["short_name"] = c["name"].str.split(",").str[0]
    c["region_title"] = c["csa_title"].fillna(c["cbsa_title"])
    c["region_size"] = c["metro_region"].map(c.groupby("metro_region").size())
    c["rank"] = c["rank"].astype(int)
    for p in ["streets", "transit", "logistics"]:
        c[f"rank_{p}"] = rank_desc(c[f"pillar_{p}"]).astype(int)
    for col, *_, up in INDICATORS:
        c[f"rank_{col}"] = rank_desc(c[col], up).astype(int)
    c["rank_vmt"] = c["dvmt_per_capita"].rank(method="min").astype(int)        # 1 = drives least
    c["rank_population"] = c["population"].rank(ascending=False, method="min").astype(int)
    keep = ["slug", "name", "short_name", "uace", "population", "rank_population", "cbsa_title",
            "region_title", "metro_region", "region_size", "ua_role", "title_cities", "central_share",
            "rank", "connectivity_index", "pillar_streets", "pillar_transit", "pillar_logistics",
            "rank_streets", "rank_transit", "rank_logistics",
            *[x for col, *_ in INDICATORS for x in (col, f"rank_{col}")], "transit_speed_kmh",
            "dvmt_per_capita", "rank_vmt", "co2_kg_per_person_day", "pred_vmt", "vmt_vs_predicted_pct",
            "median_income", "transit_commute_share", "walk_bike_commute_share",
            "freight_jobs_per_1000", "freeway_lane_miles_per_1000", "intermodal_km",
            "feeds_used", "feeds_failed", "feed_copies",
            "n_central", "n_suburb", "streets_score_gap", "transit_score_gap"]
    cities = c[keep].sort_values("rank").reset_index(drop=True)

    # --- transit by period
    hw = {p: period_hours_per_week(v) for p, v in cfg["transit"]["periods"].items()}
    per = []
    for order, p in enumerate(cfg["transit"]["periods"]):
        per.append(pd.DataFrame({
            "slug": c["slug"], "period": p, "label": NICE.get(p, p), "order": order,
            "days": cfg["transit"]["periods"][p]["days"], "hours_per_week": hw[p],
            "service_intensity": c[f"service_intensity__{p}"],
            "frequent_coverage": c[f"frequent_coverage__{p}"],
            "transit_reach": c[f"transit_reach__{p}"]}))
    periods = pd.concat(per, ignore_index=True)

    # --- neighbourhoods, scored in index units (as src/location.py)
    pm, tp = rd("point_metrics.csv"), rd("transit_points.csv")
    tt, tl = rd("transit_tracts.csv"), rd("tract_location.csv")
    sq = (pm.merge(tp[tp["period"] == "week"][["uace", "point", "service_intensity", "transit_reach"]],
                   on=["uace", "point"])
          .merge(tt[["uace", "tract_geoid", "frequent_share"]], on=["uace", "tract_geoid"], how="left")
          .merge(tl[["uace", "tract_geoid", "location"]], on=["uace", "tract_geoid"], how="left"))
    src = {"log_intersection_density": np.log(sq["intersection_density"]), "share_4way": sq["share_4way"],
           "share_dead_end": sq["share_dead_end"], "route_circuity": sq["route_circuity"],
           "log_service_intensity": np.log1p(sq["service_intensity"]),
           "frequent_coverage": sq["frequent_share"], "transit_reach": sq["transit_reach"]}
    z = {k: ref.at[k, "sign"] * (v - ref.at[k, "mean"]) / ref.at[k, "sd"] for k, v in src.items()}
    sq["streets_score"] = pd.concat([z[k] for k in list(src)[:4]], axis=1).mean(axis=1, skipna=False)
    sq["transit_score"] = pd.concat([z[k] for k in list(src)[4:]], axis=1).mean(axis=1, skipna=False)
    sq["slug"] = sq["uace"].map(c.set_index("uace")["slug"])
    squares = sq[["slug", "point", "tract_geoid", "location", "streets_score", "transit_score",
                  "intersection_density", "share_4way", "share_dead_end", "route_circuity",
                  "service_intensity", "frequent_share", "transit_reach"]].rename(
        columns={"tract_geoid": "tract"})

    # --- the JSON datasets, each carrying this script's text
    out = O / "report" / "profiles"
    out.mkdir(parents=True, exist_ok=True)
    code = Path(__file__).read_text()
    built = dt.date.today().isoformat()
    meta = [{"label": "profiles.py", "value": code, "type": "code", "lang": "python"},
            {"label": "Inputs", "value": "data/processed/index.csv, metro.csv, transit_cities.csv, "
             "point_metrics.csv, transit_points.csv, transit_tracts.csv, tract_location.csv, "
             "gtfs_feed_copies.csv; outputs/location_by_city.csv (city connectivity pipeline)"},
            {"label": "Built", "value": built},
            {"label": "Predicted VMT model",
             "value": "OLS of log VMT per person on " + ", ".join(cols) + f"; n = {int(fit.nobs)}, "
             f"R² = {fit.rsquared:.2f}; coefficients: " + "; ".join(f"{k} {v:+.4f}" for k, v in fit.params.items())}]
    for name, df in [("cities", cities), ("periods", periods), ("squares", squares)]:
        (out / f"{name}.json").write_text(json.dumps({"rows": records(df), "meta": meta}, ensure_ascii=False))

    # --- a readable profile per urban area
    md_dir = O / "report" / "cities"
    md_dir.mkdir(parents=True, exist_ok=True)
    med = {col: cities[col].median() for col, *_ in INDICATORS}
    for r in cities.itertuples():
        L = [f"# {r.name}", ""]
        role = ("the core urban area" if r.ua_role == "core" else "a suburban urban area") + f" of the {r.cbsa_title} metro"
        L.append(f"{r.population:,} people (2020), {ordinal(r.rank_population)} largest of the 100; {role}"
                 + (f", in the {r.region_title} region" if r.region_size > 1 else "") + ".")
        L.append("")
        side = lambda v: "above" if v > 0 else "below"
        L.append(f"**{ordinal(r.rank)} of 100 on connectivity** (index {r.connectivity_index:+.2f}): "
                 f"{side(r.pillar_streets)} average on streets ({r.pillar_streets:+.2f}, {ordinal(r.rank_streets)}) "
                 f"and {side(r.pillar_transit)} average on transit ({r.pillar_transit:+.2f}, {ordinal(r.rank_transit)}). "
                 f"Residents drive {r.dvmt_per_capita:.1f} vehicle-miles a day, "
                 f"{abs(r.vmt_vs_predicted_pct):.0f}% {'more' if r.vmt_vs_predicted_pct > 0 else 'less'} than the "
                 f"stage 2 model predicts for its connectivity, size, density, income and freight.")
        L += ["", "## Scores", "", "Standard deviations from the average of the 100 urban areas.", "",
              "| Score | Value | Rank of 100 |", "|---|---|---|",
              f"| Connectivity index | {r.connectivity_index:+.2f} | {r.rank} |",
              f"| Streets pillar | {r.pillar_streets:+.2f} | {r.rank_streets} |",
              f"| Transit pillar | {r.pillar_transit:+.2f} | {r.rank_transit} |",
              f"| Logistics (not in the index; higher = more freight) | {r.pillar_logistics:+.2f} | {r.rank_logistics} |",
              "", "## Indicators", "",
              "| Indicator | Unit | Value | Median of the 100 | Rank (1 = most connected) |", "|---|---|---|---|---|"]
        for col, label, unit, dd, _ in INDICATORS:
            L.append(f"| {label} | {unit} | {fmt(getattr(r, col), col, dd)} | {fmt(med[col], col, dd)} | "
                     f"{getattr(r, f'rank_{col}')} |")
        L += ["", "## Driving", "",
              f"- Vehicle-miles per person per day: {r.dvmt_per_capita:.1f} ({ordinal(r.rank_vmt)} lowest of 100)",
              f"- Predicted from connectivity and controls: {r.pred_vmt:.1f} ({r.vmt_vs_predicted_pct:+.0f}%)",
              f"- Tailpipe CO2 at 400 g a mile: {r.co2_kg_per_person_day:.1f} kg per person per day",
              f"- Commuting by transit: {100 * r.transit_commute_share:.1f}%; on foot or by bicycle: "
              f"{100 * r.walk_bike_commute_share:.1f}% (ACS 2019-23)",
              "", "## Transit through the week", "",
              "| Period | Hours a week | Departures per hour per km² | Near frequent transit | Reach in 45 min |",
              "|---|---|---|---|---|"]
        for q in periods[periods["slug"] == r.slug].itertuples():
            L.append(f"| {q.label} | {q.hours_per_week} | {q.service_intensity:.1f} | "
                     f"{100 * q.frequent_coverage:.1f}% | {100 * q.transit_reach:.1f}% |")
        L += ["", f"{r.feeds_used:.0f} transit feeds used, {r.feeds_failed:.0f} not usable"
              + (f", {r.feed_copies} pairs of copies of one service counted once" if r.feed_copies else "") + ".",
              "", "## Central city and suburbs", "",
              f"Central cities ({r.title_cities}) hold {100 * r.central_share:.0f}% of the residents."]
        if pd.notna(r.streets_score_gap):
            L.append(f"Of the 20 sampled neighbourhoods, {r.n_central:.0f} are central and {r.n_suburb:.0f} suburban. "
                     f"Central ones score {r.streets_score_gap:+.2f} on streets and {r.transit_score_gap:+.2f} on "
                     "transit against the suburban ones (index units; few squares a side, so indicative).")
        else:
            L.append("Too few sampled neighbourhoods on one side (under 3) to compare central city and suburbs.")
        L += ["", "## Pictures", "",
              f"![Street networks of the 20 sampled neighbourhoods](../atlas/{r.slug}-streets.png)", "",
              "Each sampled neighbourhood's drive network, 2 km across, best streets score first: dead ends "
              "orange, 4-way intersections blue.", "",
              f"![Where transit gets you in 45 minutes](../atlas/{r.slug}-transit.png)", "",
              "The transit graph the index is measured on, from a typical central-city and a typical "
              "suburban neighbourhood: each tract by how much of the service week it is within 45 minutes "
              "door to door. Drawn by `src/render.py`."]
        peers = cities[(cities["metro_region"] == r.metro_region) & (cities["slug"] != r.slug)]
        if len(peers):
            L += ["", "## Same metro region", "", "| Urban area | Role | Index | Rank | VMT per person |",
                  "|---|---|---|---|---|"]
            for q in peers.itertuples():
                L.append(f"| [{q.name}]({q.slug}.md) | {q.ua_role} | {q.connectivity_index:+.2f} | {q.rank} | "
                         f"{q.dvmt_per_capita:.1f} |")
        L += ["", f"Built {built} by `src/profiles.py`. Methods: docs/METHODOLOGY.md."]
        (md_dir / f"{r.slug}.md").write_text("\n".join(L) + "\n")
    lines = ["# City and metro profiles", "", "The 100 urban areas, grouped by metro region "
             "(the CSA, else the CBSA), ranked by the connectivity index.", ""]
    for region, g in cities.groupby("region_title", sort=False):
        g = g.sort_values("rank")
        lines.append(f"- **{region}**: " + ", ".join(f"[{q.short_name}]({q.slug}.md) ({q.rank})"
                                                     for q in g.itertuples()))
    (md_dir / "README.md").write_text("\n".join(lines) + "\n")
    print(f"{len(cities)} profiles, {len(periods)} period rows, {len(squares)} neighbourhoods -> {out}, {md_dir}")


if __name__ == "__main__":
    main()
