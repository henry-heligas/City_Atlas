"""Stage 1, step 3: does connectivity rise or fall with city size? The index
and each pillar, against population (they are expected to differ: street
layout follows era, transit follows size).

Reads data/processed/index.csv (src/index.py). Writes
    outputs/stage1_score_vs_population.png
    outputs/stage1_scaling.csv     slope of each metric against log10(population),
                                   with robust (HC3) 95% intervals

    python src/stage1_scaling.py
"""
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker
import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy import stats

from common import load_config

# Reference palette (dataviz skill): one accent hue, the rest de-emphasised
INK, INK_2, GRID, AXIS = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
ACCENT, CONTEXT = "#257de0", "#8f8f8f"

PANELS = [("connectivity_index", "Connectivity index"),
          ("pillar_streets", "Streets pillar"),
          ("pillar_transit", "Transit pillar")]
METRICS = [p for p, _ in PANELS] + [
    "intersection_density", "share_4way", "share_dead_end", "route_circuity",
    "service_intensity", "frequent_coverage", "transit_reach", "transit_speed_kmh",
    "streets_per_node", "meshedness", "orientation_entropy",
    # beside the index, not in it (docs/INDEX.md, pillar C)
    "pillar_logistics", "freight_jobs_per_1000", "freeway_lane_miles_per_1000", "intermodal_km"]


def short(name):
    """'Chicago, IL--IN' -> 'Chicago'; 'Dallas--Fort Worth--Arlington, TX' -> 'Dallas'."""
    return name.split(",")[0].split("--")[0]


def scaling_table(city):
    x = sm.add_constant(np.log10(city["population"]))
    rows = []
    for m in METRICS:
        if m not in city:
            continue
        y = city[m]
        ok = y.notna()
        fit = sm.OLS(y[ok], x[ok]).fit(cov_type="HC3")   # robust: a few big cities have leverage
        rho, p_rho = stats.spearmanr(city.loc[ok, "population"], y[ok])
        rows.append({"metric": m, "n": int(ok.sum()),
                     "slope_per_10x_population": fit.params.iloc[1],
                     "slope_ci_low": fit.conf_int().iloc[1, 0],
                     "slope_ci_high": fit.conf_int().iloc[1, 1],
                     "r2": fit.rsquared, "spearman_rho": rho, "spearman_p": p_rho})
    return pd.DataFrame(rows)


def panel(ax, city, col, title, row, highlight):
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(AXIS)
    ax.tick_params(colors=INK_2, labelsize=8.5)
    ax.grid(True, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    d = city[city[col].notna()]
    hi = d["name"].isin(highlight)
    ax.scatter(d.loc[~hi, "population"], d.loc[~hi, col], s=30, color=CONTEXT,
               edgecolor="white", linewidth=1.5, zorder=2)
    ax.scatter(d.loc[hi, "population"], d.loc[hi, col], s=56, color=ACCENT,
               edgecolor="white", linewidth=1.5, zorder=3)
    fit = sm.OLS(d[col], sm.add_constant(np.log10(d["population"]))).fit()
    xs = np.logspace(np.log10(d["population"].min()), np.log10(d["population"].max()), 50)
    ax.plot(xs, fit.params.iloc[0] + fit.params.iloc[1] * np.log10(xs),
            color=INK_2, linewidth=2, zorder=1)
    ranked = d.sort_values(col)
    label = pd.concat([d[hi], ranked.head(2), ranked.tail(2)]).drop_duplicates("name")
    lowest = ranked["name"].iloc[0]
    for r in label.itertuples():
        # the lowest city's label goes below its dot, clear of the second lowest
        below = r.name == lowest and r.name not in set(d.loc[hi, "name"])
        ax.annotate(short(r.name), (r.population, getattr(r, col)),
                    xytext=(5, -11) if below else (5, 3),
                    textcoords="offset points", fontsize=8, color=INK)
    ax.set_xscale("log")
    ax.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(
        lambda v, _: f"{v / 1e6:g}M" if v >= 1e6 else f"{v / 1e3:g}k"))
    slope, lo, hi_ci = row["slope_per_10x_population"], row["slope_ci_low"], row["slope_ci_high"]
    verdict = ("no clear trend" if lo <= 0 <= hi_ci   # robust (HC3) interval
               else ("rises" if slope > 0 else "falls") + " with size")
    ax.set_title(f"{title}: {verdict}", loc="left", color=INK, fontsize=11, pad=16)
    ax.text(0, 1.015, f"{slope:+.2f} per tenfold population (95% CI {lo:+.2f} to {hi_ci:+.2f}), "
            f"robust; ρ {row['spearman_rho']:.2f}, n={int(row['n'])}",
            transform=ax.transAxes, color=INK_2, fontsize=8)


def plot(city, table, path, highlight):
    panels = [(c, t) for c, t in PANELS if c in city and city[c].notna().sum() >= 3]
    fig, axes = plt.subplots(1, len(panels), figsize=(5.2 * len(panels), 5.4), dpi=150,
                             sharey=True, squeeze=False)
    rows = table.set_index("metric")
    for ax, (col, title) in zip(axes[0], panels):
        panel(ax, city, col, title, rows.loc[col], highlight)
    axes[0][0].set_ylabel("Score (z units; 0 = average of the cities)", color=INK_2, fontsize=9.5)
    for ax in axes[0]:
        ax.set_xlabel("Urban-area population, 2020", color=INK_2, fontsize=9.5)
    fig.text(0.01, 0.01, "Each dot is one of the 100 largest US urban areas. Streets: OpenStreetMap "
             "drive network in 20 population-weighted neighbourhoods. Transit: GTFS schedules over "
             "a service week (06:00-23:00 weekdays, 07:00-23:00 weekends). docs/INDEX.md.", color=INK_2, fontsize=7.5)
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(path)
    plt.close(fig)


def main():
    cfg = load_config()
    out = cfg["paths"]["outputs"]
    out.mkdir(parents=True, exist_ok=True)
    city = pd.read_csv(cfg["paths"]["processed"] / "index.csv", dtype={"uace": str})
    if city["connectivity_index"].notna().sum() < 3:
        raise SystemExit("fewer than 3 cities have an index: run connectivity.py, "
                         "transit.py and index.py first")
    table = scaling_table(city)
    table.to_csv(out / "stage1_scaling.csv", index=False)
    print(table.to_string(index=False, float_format=lambda v: f"{v:.3f}"))
    plot(city, table, out / "stage1_score_vs_population.png",
         highlight=cfg["sample"].get("always_include", []))
    print(f"-> {out}")


if __name__ == "__main__":
    main()
