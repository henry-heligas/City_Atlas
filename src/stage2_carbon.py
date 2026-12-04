"""Stage 2: do better-connected cities drive less, and so emit less travel
carbon per person? (docs/STUDY_DESIGN.md, stage 2.)

Outcome: daily vehicle-miles per person (FHWA HM-72, 2024), observed from
traffic counts; CO2 = VMT x grams per vehicle-mile (config `emissions`).
Models are log(VMT per person) on the index, or on both pillars together,
adding controls in steps. Every connectivity score is in standard
deviations, so a coefficient b means 100 x (exp(b) - 1) percent more VMT per
person for a city one standard deviation more connected.

Standard errors are clustered by metro region (CSA, else CBSA), with HC3
and CBSA-clustered errors beside them; the city-versus-suburbs tests (a
suburban-urban-area indicator, the share living in central cities, core
urban areas only, and their interactions with the index) are in
stage2_location.csv.

Reads   data/processed/index.csv              (src/index.py; metro columns from src/metro.py)
        data/raw/acsdt5y2023-b19013.dat       median household income (ACS 5-year)
        data/raw/acsdt5y2023-b08301.dat       means of transportation to work
Writes  data/processed/stage2_data.csv        one row per city, every variable used
        outputs/stage2_models.csv             every coefficient of every model, each error type
        outputs/stage2_location.csv           the city-versus-suburbs models
        outputs/stage2_vmt_vs_connectivity.png

    python src/stage2_carbon.py
"""
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy import stats
from statsmodels.stats.outliers_influence import variance_inflation_factor

from common import load_config
from stage1_scaling import ACCENT, AXIS, CONTEXT, GRID, INK, INK_2, short

# Controls are added in steps. Size and density first: big dense cities
# drive less for reasons beyond their layout. Then income and freeway supply.
# Freeway lane-miles is partly a consequence of the same planning that shapes
# connectivity (a mediator), so that step may over-control; both are shown.
# Last, the logistics pillar in place of freeways (it contains them): FHWA's
# VMT counts trucks, so a freight hub logs miles its residents never drive.
SPECS = {
    "no controls": [],
    "+ size, density": ["log_population", "log_density"],
    "+ income, freeways": ["log_population", "log_density", "log_income",
                           "freeway_lane_miles_per_1000"],
    "+ income, logistics": ["log_population", "log_density", "log_income",
                            "pillar_logistics"],
}
EXPOSURES = {
    "index": ["connectivity_index"],
    "pillars": ["pillar_streets", "pillar_transit"],   # both in one model
}
LABELS = {"connectivity_index": "Index", "pillar_streets": "Streets pillar",
          "pillar_transit": "Transit pillar"}


def read_acs(path, columns):
    """Urban-area rows (GEO_ID 400C200US<uace>) of an ACS table-based summary file."""
    d = pd.read_csv(path, sep="|", dtype=str, usecols=["GEO_ID"] + columns)
    d = d[d["GEO_ID"].str.startswith("400C200US")]
    d["uace"] = d["GEO_ID"].str[-5:]
    return d.drop(columns="GEO_ID").set_index("uace").apply(pd.to_numeric, errors="coerce")


def build_data(cfg):
    proc, raw = cfg["paths"]["processed"], cfg["paths"]["raw"]
    city = pd.read_csv(proc / "index.csv", dtype={"uace": str})
    city = city[city["connectivity_index"].notna()].set_index("uace")
    inc = read_acs(raw / "acsdt5y2023-b19013.dat", ["B19013_E001"])
    com = read_acs(raw / "acsdt5y2023-b08301.dat", ["B08301_E001", "B08301_E010",
                                                     "B08301_E018", "B08301_E019"])
    city = city.join(inc).join(com)
    g = cfg["emissions"]["car_g_co2_per_vehicle_mile"]
    city["co2_kg_per_person_day"] = city["dvmt_per_capita"] * g / 1000
    city["log_vmt"] = np.log(city["dvmt_per_capita"])
    city["log_population"] = np.log(city["population"])
    city["log_density"] = np.log(city["persons_per_sqmi"])
    city["log_income"] = np.log(city["B19013_E001"])
    city["freeway_lane_miles_per_1000"] = city["freeway_lane_miles"] / city["population"] * 1000
    # validation only, never a control: these are behaviour, like the outcome
    city["transit_commute_share"] = city["B08301_E010"] / city["B08301_E001"]
    city["walk_bike_commute_share"] = (city["B08301_E018"] + city["B08301_E019"]) / city["B08301_E001"]
    return city


# Standard errors. Urban areas in one metro region share a labour market and
# a transport system (McKinney--Frisco and Dallas), so their errors are not
# independent: errors clustered by metro region (CSA, else CBSA; 80 regions)
# are the headline, HC3 and clustering by CBSA are shown beside them.
SE_TYPES = {"cluster: metro region": "metro_region", "cluster: CBSA": "cbsa", "HC3": None}
HEADLINE_SE = "cluster: metro region"

# City versus suburbs (docs/METHODOLOGY.md, section 6), all on the fullest
# specification. suburban_ua: the urban area is a suburban fragment of a
# bigger metro's core (src/metro.py); central_share: share of its residents
# living in the cities named in its metro's title. Interactions use the
# central share centred on its mean, so the index's own coefficient stays
# the effect at an average share.
FULL = SPECS["+ income, logistics"]
LOCATION_SPECS = {
    "+ suburban urban area": (FULL + ["suburban_ua"], None),
    "+ central-city share": (FULL + ["central_share"], None),
    "core urban areas only": (FULL, "core"),
    "x suburban urban area": (FULL + ["suburban_ua", "x_suburban"], None),
    "x central-city share": (FULL + ["central_share_c", "x_central"], None),
}


def fit_one(city, cols, se):
    d = city[["log_vmt"] + cols + ["metro_region", "cbsa"]].dropna(subset=["log_vmt"] + cols)
    X = sm.add_constant(d[cols])
    if SE_TYPES[se] is None:
        fit = sm.OLS(d["log_vmt"], X).fit(cov_type="HC3")
    else:
        groups = pd.factorize(d[SE_TYPES[se]])[0]
        fit = sm.OLS(d["log_vmt"], X).fit(cov_type="cluster", cov_kwds={"groups": groups})
    return fit, d


def coef_rows(fit, cols, median_vmt, g_per_mile, **labels):
    ci = fit.conf_int()
    rows = []
    for var in cols:
        b, lo, hi = fit.params[var], ci.loc[var, 0], ci.loc[var, 1]
        rows.append({
            **labels, "variable": var, "n": int(fit.nobs),
            "coef": b, "std_err": fit.bse[var], "ci_low": lo, "ci_high": hi, "p": fit.pvalues[var],
            "pct_vmt_per_unit": 100 * (np.exp(b) - 1),
            "pct_ci_low": 100 * (np.exp(lo) - 1), "pct_ci_high": 100 * (np.exp(hi) - 1),
            "kg_co2_per_person_day_per_unit": median_vmt * g_per_mile / 1000 * (np.exp(b) - 1),
            "r2": fit.rsquared, "adj_r2": fit.rsquared_adj})
    return rows


def fit_models(city, median_vmt, g_per_mile):
    rows, fits = [], {}
    for ename, exposure in EXPOSURES.items():
        for sname, controls in SPECS.items():
            cols = exposure + controls
            for se in SE_TYPES:
                fit, d = fit_one(city, cols, se)
                if se == HEADLINE_SE:
                    fits[(ename, sname)] = (fit, d)
                rows += coef_rows(fit, cols, median_vmt, g_per_mile,
                                  exposure=ename, spec=sname, se_type=se)
    return pd.DataFrame(rows), fits


def fit_location(city, median_vmt, g_per_mile):
    """Do the results hold, and differ, between central cities and suburbs?"""
    c = city.copy()
    c["suburban_ua"] = (c["ua_role"] == "suburban").astype(float)
    c["central_share_c"] = c["central_share"] - c["central_share"].mean()
    rows = []
    for ename, exposure in EXPOSURES.items():
        for sname, (controls, subset) in LOCATION_SPECS.items():
            if sname.startswith("x ") and ename != "index":
                continue        # interactions with the index only: too few suburban areas for more
            d = c if subset is None else c[c["ua_role"] == subset]
            d = d.assign(x_suburban=d["connectivity_index"] * d["suburban_ua"],
                         x_central=d["connectivity_index"] * d["central_share_c"])
            for se in (HEADLINE_SE, "HC3"):
                fit, _ = fit_one(d, exposure + controls, se)
                rows += coef_rows(fit, exposure + controls, median_vmt, g_per_mile,
                                  exposure=ename, spec=sname, se_type=se)
    return pd.DataFrame(rows)


def vif(d, cols):
    x = sm.add_constant(d[cols]).to_numpy()
    return {c: variance_inflation_factor(x, i + 1) for i, c in enumerate(cols)}


def style(ax):
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(AXIS)
    ax.tick_params(colors=INK_2, labelsize=8.5)
    ax.grid(True, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)


def plot(city, models, path, highlight, g_per_mile):
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(12, 6.2), dpi=150,
                                 gridspec_kw={"width_ratios": [1, 1.05]})
    # left: the raw relationship
    style(a1)
    hi = city["name"].isin(highlight)
    a1.scatter(city.loc[~hi, "connectivity_index"], city.loc[~hi, "dvmt_per_capita"], s=30,
               color=CONTEXT, edgecolor="white", linewidth=1.5, zorder=2)
    a1.scatter(city.loc[hi, "connectivity_index"], city.loc[hi, "dvmt_per_capita"], s=56,
               color=ACCENT, edgecolor="white", linewidth=1.5, zorder=3)
    models = models[models.se_type == HEADLINE_SE]
    m = models[(models.exposure == "index") & (models.spec == "no controls")]
    fit = sm.OLS(city["log_vmt"], sm.add_constant(city["connectivity_index"])).fit()
    xs = np.linspace(city["connectivity_index"].min(), city["connectivity_index"].max(), 50)
    a1.plot(xs, np.exp(fit.params.iloc[0] + fit.params.iloc[1] * xs), color=INK_2,
            linewidth=2, zorder=1)
    ranked = city.sort_values("dvmt_per_capita")
    lab = pd.concat([city[hi], ranked.head(2), ranked.tail(2),
                     city.sort_values("connectivity_index").tail(1)]).drop_duplicates("name")
    for r in lab.itertuples():
        mine = r.name in set(highlight)     # the highlighted city's label sits below-left, clear of neighbours
        a1.annotate(short(r.name), (r.connectivity_index, r.dvmt_per_capita),
                    xytext=(-6, -12) if mine else (5, 3), ha="right" if mine else "left",
                    textcoords="offset points", fontsize=8, color=INK)
    r0 = m.iloc[0]
    a1.set_title("Vehicle-miles per person against connectivity", loc="left",
                 color=INK, fontsize=11, pad=30)
    a1.text(0, 1.015, f"{r0.pct_vmt_per_unit:+.1f}% per standard deviation "
            f"(95% CI {r0.pct_ci_low:+.1f} to {r0.pct_ci_high:+.1f}),\nno controls, "
            f"errors clustered by metro region, n={r0.n}",
            transform=a1.transAxes, color=INK_2, fontsize=8, va="bottom", linespacing=1.4)
    a1.set_xlabel("Connectivity index (standard deviations; 0 = average of the cities)",
                  color=INK_2, fontsize=9.5)
    a1.set_ylabel(f"Daily vehicle-miles per person (x {g_per_mile} g = CO2)",
                  color=INK_2, fontsize=9.5)

    # right: how the effect holds up as controls are added
    style(a2)
    a2.grid(False, axis="y")
    rows = []
    for var in ["connectivity_index", "pillar_streets", "pillar_transit"]:
        for sname in SPECS:
            rows.append(models[(models.variable == var) & (models.spec == sname)].iloc[0])
    rows = pd.DataFrame(rows).reset_index(drop=True)
    gap = (rows.index // len(SPECS)) * 0.8          # space between the three groups
    ys = -(rows.index + gap)
    a2.axvline(0, color=AXIS, linewidth=1.2, zorder=1)
    for y, r in zip(ys, rows.itertuples()):
        clear = not (r.pct_ci_low <= 0 <= r.pct_ci_high)
        c = ACCENT if clear else CONTEXT
        a2.plot([r.pct_ci_low, r.pct_ci_high], [y, y], color=c, linewidth=2,
                solid_capstyle="round", zorder=2)
        a2.scatter([r.pct_vmt_per_unit], [y], s=56, color=c, edgecolor="white",
                   linewidth=1.5, zorder=3)
    a2.set_yticks(ys)
    a2.set_yticklabels([f"{LABELS[r.variable]}, {r.spec}" for r in rows.itertuples()],
                       fontsize=8.5, color=INK)
    lo, hi_ = rows["pct_ci_low"].min(), rows["pct_ci_high"].max()
    pad = 0.08 * (hi_ - lo)
    a2.set_xlim(min(lo - pad, -pad), max(hi_ + pad, pad) + 0.45 * (hi_ - lo))
    for y, r in zip(ys, rows.itertuples()):
        a2.text(a2.get_xlim()[1], y, f"{r.pct_vmt_per_unit:+.1f}% "
                f"({r.pct_ci_low:+.1f} to {r.pct_ci_high:+.1f})",
                ha="right", va="center", fontsize=8, color=INK_2)
    a2.set_title("Change in VMT per person, per standard deviation", loc="left",
                 color=INK, fontsize=11, pad=30)
    a2.text(0, 1.015, "95% CI, errors clustered by metro region. Blue: excludes zero.\n"
            "Pillars fitted together.", transform=a2.transAxes, color=INK_2, fontsize=8,
            va="bottom", linespacing=1.4)
    a2.set_xlabel("Percent change in daily vehicle-miles per person", color=INK_2, fontsize=9.5)
    fig.text(0.01, 0.01, "VMT: FHWA Highway Statistics 2024, HM-72 (all vehicles, 2020 urban areas).\n"
             "Controls: log population, log density (HM-72), log median household income "
             "(ACS 2019-23), freeway lane-miles per 1,000 residents, logistics pillar "
             "(docs/INDEX.md, pillar C).", color=INK_2, fontsize=7.5, linespacing=1.5)
    fig.tight_layout(rect=(0, 0.05, 1, 1))
    fig.savefig(path)
    plt.close(fig)


def main():
    cfg = load_config()
    proc, out = cfg["paths"]["processed"], cfg["paths"]["outputs"]
    out.mkdir(parents=True, exist_ok=True)
    g = cfg["emissions"]["car_g_co2_per_vehicle_mile"]
    city = build_data(cfg)
    if len(city) < 10:
        raise SystemExit("fewer than 10 cities have an index: run stage 1 first")
    keep = ["name", "population", "dvmt_per_capita", "co2_kg_per_person_day",
            "connectivity_index", "pillar_streets", "pillar_transit", "pillar_logistics",
            "freight_jobs_per_1000", "intermodal_km", "log_population",
            "log_density", "log_income", "freeway_lane_miles_per_1000",
            "transit_commute_share", "walk_bike_commute_share",
            "cbsa", "metro_region", "ua_role", "central_share"]
    city[keep].to_csv(proc / "stage2_data.csv")
    median_vmt = city["dvmt_per_capita"].median()
    models, fits = fit_models(city, median_vmt, g)
    models.to_csv(out / "stage2_models.csv", index=False)
    loc = fit_location(city, median_vmt, g)
    loc.to_csv(out / "stage2_location.csv", index=False)

    print(f"{len(city)} cities; median {median_vmt:.1f} vehicle-miles per person per day "
          f"= {median_vmt * g / 1000:.1f} kg CO2 at {g} g/mile")
    for x in ["connectivity_index", "pillar_streets", "pillar_transit"]:
        r, p = stats.pearsonr(city[x], city["log_vmt"])
        rho = stats.spearmanr(city[x], city["dvmt_per_capita"])[0]
        print(f"  {x:<20} vs log VMT: r {r:+.2f} (p {p:.3f}), Spearman {rho:+.2f}")
    main_vars = list(LABELS)
    show = models[models.variable.isin(main_vars) & (models.se_type == HEADLINE_SE)]
    print(f"errors: {HEADLINE_SE} ({city['metro_region'].nunique()} regions)")
    print(show[["exposure", "spec", "variable", "pct_vmt_per_unit", "pct_ci_low", "pct_ci_high",
                "p", "kg_co2_per_person_day_per_unit", "adj_r2"]]
          .to_string(index=False, float_format=lambda v: f"{v:.3f}"))
    r, p = stats.pearsonr(city["pillar_logistics"], city["log_vmt"])
    print(f"  pillar_logistics     vs log VMT: r {r:+.2f} (p {p:.3f}); its own coefficient, "
          "last model: " + ", ".join(
              f"{e} {m.pct_vmt_per_unit:+.1f}% ({m.pct_ci_low:+.1f} to {m.pct_ci_high:+.1f})"
              for e, m in models[(models.variable == "pillar_logistics") & (models.se_type == HEADLINE_SE)]
              .set_index("exposure").iterrows()))
    # how much the error type matters for the headline coefficients
    hd = models[(models.variable.isin(main_vars)) & (models.spec == "+ income, logistics")]
    print(hd.pivot_table(index="variable", columns="se_type", values="se_pct", aggfunc="first")
          .to_string(float_format=lambda v: f"{v:.2f}") if "se_pct" in hd else
          hd[["variable", "se_type", "pct_ci_low", "pct_ci_high"]].to_string(index=False, float_format=lambda v: f"{v:+.1f}"))
    print("city versus suburbs (errors clustered by metro region):")
    lv = loc[(loc.se_type == HEADLINE_SE) & loc.variable.isin(main_vars + ["suburban_ua", "central_share",
                                                                      "x_suburban", "x_central"])]
    print(lv[["exposure", "spec", "variable", "n", "pct_vmt_per_unit", "pct_ci_low", "pct_ci_high", "p"]]
          .to_string(index=False, float_format=lambda v: f"{v:.3f}"))
    _, d = fits[("pillars", "+ income, logistics")]
    cols = EXPOSURES["pillars"] + SPECS["+ income, logistics"]
    print("variance inflation, full pillar model: " +
          ", ".join(f"{k} {v:.1f}" for k, v in vif(d, cols).items()))
    # does the transit pillar track how people actually commute?
    for x in ["pillar_transit", "pillar_streets"]:
        for y in ["transit_commute_share", "walk_bike_commute_share"]:
            print(f"  check: {x} vs {y}: Spearman "
                  f"{stats.spearmanr(city[x], city[y], nan_policy='omit')[0]:+.2f}")
    plot(city, models, out / "stage2_vmt_vs_connectivity.png",
         cfg["sample"].get("always_include", []), g)
    print(f"-> {out}")


if __name__ == "__main__":
    main()
