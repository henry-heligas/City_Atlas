"""Pictures of connectivity, drawn from the graphs the index was measured on
(docs/METHODOLOGY.md, section 12).

Streets (pillar A). Each sampled neighbourhood's drive network, from the
same extract src/connectivity.py measured: a 2 km square, its 500 m margin
drawn faintly.
  - Intersections by how many streets meet there: dead ends (A3), 3-way,
    4-way or more (A2). How many there are is A1.
  - Streets by detour (A4): for each intersection, the network distance to
    the intersections 400-1,200 m away over the straight line, each capped at
    4x and an unreachable one counted at 4x, as A4 is. A4 itself is the same
    ratio over random pairs in the square's inner part, so the colours show
    where a square's circuity comes from rather than reproduce its value.
Transit (pillar B). The city's frequency-based graph, rebuilt exactly as
src/transit.py builds it (its outputs are checked against transit_points.csv).
  - Corridors: departures an hour from a stop towards the next, all routes
    together, averaged over the service week; 4 an hour or more is
    "frequent" (B2).
  - From a typical central and a typical suburban neighbourhood: for every
    tract, the share of the service week it is within 45 minutes door to door
    (walk, wait, ride, transfer). B3 counts this for residents 3-15 km away.

Writes  outputs/report/atlas/<slug>-streets.png     the city's 20 neighbourhoods
        outputs/report/atlas/<slug>-transit.png     its network, from two origins
        outputs/report/atlas/streets-spectrum.png   the scale: from the best to the worst neighbourhoods
        outputs/report/atlas/transit-spectrum.png   the scale: six neighbourhoods, best to worst served

    python src/render.py                          # everything (~10 min)
    python src/render.py --only "Chicago, IL--IN" # one city
    python src/render.py --streets --workers 8    # one part only (--transit, --spectrum)
"""
import argparse
import json
import math
import time
from concurrent.futures import ProcessPoolExecutor, as_completed

import matplotlib

matplotlib.use("Agg")
import geopandas as gpd
import matplotlib.pyplot as plt
import networkx as nx
import numpy as np
import osmnx as ox
import pandas as pd
from matplotlib.collections import LineCollection
from matplotlib.lines import Line2D
from matplotlib.patches import Circle, Patch, Rectangle
from scipy.sparse.csgraph import dijkstra
from shapely.geometry import Point

from common import load_config
from connectivity import graph_local, simple_weighted
from metro import title_cities
from osm_extract import MARGIN_M, box_id
from stage1_scaling import AXIS, INK, INK_2
from transit import Plane, run_city, transit_fingerprint

# Polarity, as the index orients it: blue more connected, orange less, grey between.
BLUE_D, BLUE, BLUE_L = "#0d4f9e", "#257de0", "#9cc4f2"
GREY = "#b9b9b9"
ORANGE_L, ORANGE, ORANGE_D = "#f6b48c", "#e8743b", "#b5481a"
FAINT, MINOR = "#d9d9d9", "#b3b3b3"
UA_FILL, CENTRAL_FILL = "#f3f3f3", "#e3ecf8"

DEGREE = [("Dead end (A3)", ORANGE, 1, 1), ("3-way", GREY, 3, 3), ("4-way or more (A2)", BLUE_D, 4, 99)]
DETOUR_BINS = [1.0, 1.2, 1.4, 1.8, 2.5, math.inf]
DETOUR_COLOURS = [BLUE_D, BLUE_L, GREY, ORANGE_L, ORANGE_D]
DETOUR_LABELS = ["under 1.2x", "1.2-1.4x", "1.4-1.8x", "1.8-2.5x", "2.5x or more"]
REACH_BINS = [0.0, 1e-9, 0.5, 0.999, 1.0 + 1e-9]   # share of the week within 45 min
REACH_COLOURS = ["#dedede", BLUE_L, BLUE, BLUE_D]
REACH_LABELS = ["never", "under half the week", "half the week or more", "all week"]

plt.rcParams.update({"font.family": "DejaVu Sans", "axes.titlesize": 9, "font.size": 8})


def slugify(name):
    from profiles import slugify as s
    return s(name)


# ---------------------------------------------------------------------------
# Streets
# ---------------------------------------------------------------------------
def street_graph(cfg, r):
    """The square plus its margin, projected and undirected, with the
    square's centre in the same coordinates."""
    net = cfg["network"]
    box_dir = cfg["paths"]["processed"] / "osm_boxes"
    _, G_buff = graph_local(r["lat"], r["lon"], net, box_dir, box_id(r["uace"], r["point"], r["tract_geoid"]))
    Gp = ox.project_graph(G_buff)
    c, _ = ox.projection.project_geometry(Point(r["lon"], r["lat"]), to_crs=Gp.graph["crs"])
    return ox.convert.to_undirected(Gp), (c.x, c.y)


def detour_field(Gu, centre, net):
    """Each intersection in the square: network / straight-line distance to
    the intersections 400-1,200 m away in the square, capped as A4 is."""
    c, hw = net["circuity"], net["half_width_m"]
    lo, hi, cap = c["min_m"], c["max_m"], c["detour_cap"]
    nodes = list(Gu.nodes)
    xy = np.array([(Gu.nodes[n]["x"], Gu.nodes[n]["y"]) for n in nodes])
    A = nx.to_scipy_sparse_array(simple_weighted(Gu), nodelist=nodes, weight="length", format="csr")
    inside = np.flatnonzero((np.abs(xy[:, 0] - centre[0]) <= hw) & (np.abs(xy[:, 1] - centre[1]) <= hw))
    if len(inside) < 2:
        return {}
    D = dijkstra(A, directed=False, indices=inside, limit=cap * hi)[:, inside]
    S = np.linalg.norm(xy[inside][:, None, :] - xy[inside][None, :, :], axis=2)
    band = (S >= lo) & (S <= hi)
    capped = np.where(np.isfinite(D), np.minimum(D, cap * S), cap * S)
    den = (S * band).sum(1)
    val = np.where(den > 0, (capped * band).sum(1) / np.where(den > 0, den, 1), np.nan)
    return dict(zip([nodes[i] for i in inside], val))


def edge_lines(Gu):
    segs, ends = [], []
    for u, v, d in Gu.edges(data=True):
        g = d.get("geometry")
        pts = np.asarray(g.coords) if g is not None else np.array(
            [(Gu.nodes[u]["x"], Gu.nodes[u]["y"]), (Gu.nodes[v]["x"], Gu.nodes[v]["y"])])
        segs.append(pts)
        ends.append((u, v))
    return segs, ends


def inside_square(pts, centre, hw):
    return (np.abs(pts[:, 0] - centre[0]) <= hw).all() and (np.abs(pts[:, 1] - centre[1]) <= hw).all()


def draw_streets(ax, Gu, centre, hw, mode, field=None, node_size=7):
    """mode 'degree': intersections by street count; 'detour': streets by the
    mean detour of their two ends."""
    segs, ends = edge_lines(Gu)
    inner = [inside_square(s, centre, hw) for s in segs]
    ax.add_collection(LineCollection([s for s, i in zip(segs, inner) if not i], colors=FAINT,
                                     linewidths=0.6, zorder=1))
    if mode == "degree":
        ax.add_collection(LineCollection([s for s, i in zip(segs, inner) if i], colors=INK,
                                         linewidths=0.7, zorder=2))
        sc = dict(Gu.nodes(data="street_count"))
        for _, colour, lo, hi in DEGREE:
            ns = [n for n, k in sc.items() if k is not None and lo <= k <= hi
                  and abs(Gu.nodes[n]["x"] - centre[0]) <= hw and abs(Gu.nodes[n]["y"] - centre[1]) <= hw]
            if ns:
                ax.scatter([Gu.nodes[n]["x"] for n in ns], [Gu.nodes[n]["y"] for n in ns], s=node_size,
                           color=colour, edgecolor="white", linewidth=0.4, zorder=3)
    else:
        lines, colours = [], []
        for s, (u, v), i in zip(segs, ends, inner):
            if not i:
                continue
            vals = [field.get(u, np.nan), field.get(v, np.nan)]
            x = np.nanmean(vals) if not np.isnan(vals).all() else np.nan
            lines.append(s)
            colours.append(GREY if np.isnan(x) else DETOUR_COLOURS[np.searchsorted(DETOUR_BINS, x, "right") - 1])
        ax.add_collection(LineCollection(lines, colors=colours, linewidths=1.3, zorder=2,
                                         capstyle="round"))
    ax.add_patch(Rectangle((centre[0] - hw, centre[1] - hw), 2 * hw, 2 * hw, fill=False,
                           edgecolor=AXIS, linewidth=0.8, zorder=0))
    pad = hw + MARGIN_M * 0.35
    ax.set_xlim(centre[0] - pad, centre[0] + pad)
    ax.set_ylim(centre[1] - pad, centre[1] + pad)
    ax.set_aspect("equal")
    ax.set_xticks([]); ax.set_yticks([])
    for s in ax.spines.values():
        s.set_visible(False)


SQ_MI_PER_KM2 = 2.589988        # square miles to square kilometres: the paper reports US units
MI_PER_KM = 0.621371


def square_caption(m, us=False):
    dens = (f"{m['intersection_density'] * SQ_MI_PER_KM2:.0f} intersections/sq mi" if us
            else f"{m['intersection_density']:.0f} intersections/km²")
    return (f"{dens}  ·  4-way {m['share_4way']:.0%}\n"
            f"dead ends {m['share_dead_end']:.0%}  ·  circuity {m['route_circuity']:.2f}x")


def degree_legend(fig, y, x=0.012):
    h = [Line2D([], [], marker="o", linestyle="", markersize=6, markerfacecolor=c, markeredgecolor="white",
                label=l) for l, c, _, _ in DEGREE]
    h.append(Line2D([], [], color=FAINT, linewidth=2, label="margin used for routing"))
    fig.legend(handles=h, loc="upper left", bbox_to_anchor=(x, y), ncol=len(h), frameon=False,
               fontsize=8.5, handletextpad=0.4, columnspacing=1.6)


def detour_legend(fig, y, x=0.012, us=False):
    h = [Line2D([], [], color=c, linewidth=3, label=l) for c, l in zip(DETOUR_COLOURS, DETOUR_LABELS)]
    span = "0.25 to 0.75 miles (400-1,200 m)" if us else "400-1,200 m"
    fig.legend(handles=h, loc="upper left", bbox_to_anchor=(x, y), ncol=len(h), frameon=False,
               fontsize=8.5, handletextpad=0.4, columnspacing=1.6,
               title=f"Detour to places {span} away (A4, capped at 4x)", title_fontsize=8.5,
               alignment="left")


def render_streets_city(cfg, city, rows, out):
    """All 20 neighbourhoods of one city, best streets score first."""
    net = cfg["network"]
    hw = net["half_width_m"]
    rows = sorted(rows, key=lambda r: -(r["streets_score"] if r["streets_score"] == r["streets_score"] else -99))
    ncol = 5
    nrow = math.ceil(len(rows) / ncol)
    fig, axes = plt.subplots(nrow, ncol, figsize=(14, 3.35 * nrow + 1.3))
    for ax in axes.flat:
        ax.axis("off")
    for ax, r in zip(axes.flat, rows):
        ax.axis("on")
        try:
            Gu, centre = street_graph(cfg, r)
            draw_streets(ax, Gu, centre, hw, "degree", node_size=6)
        except Exception as exc:
            ax.text(0.5, 0.5, f"no street graph\n{type(exc).__name__}", ha="center", va="center",
                    transform=ax.transAxes, color=INK_2)
            ax.set_xticks([]); ax.set_yticks([])
        score = r["streets_score"]
        ax.set_title(f"{r['location'].capitalize()}  ·  streets {score:+.1f}" if score == score
                     else r["location"].capitalize(), loc="left", color=INK, fontsize=9.5, pad=3)
        if score == score:
            ax.text(0, -0.005, square_caption(r), transform=ax.transAxes, fontsize=7.5, color=INK_2,
                    va="top", linespacing=1.35)
    top = 1 - 0.3 / fig.get_figheight()
    fig.text(0.012, top, f"{city['name']}: street networks of the 20 sampled neighbourhoods",
             fontsize=13, color=INK, va="top", weight="bold")
    fig.text(0.012, top - 0.3 / fig.get_figheight(),
             f"Each square is 2 km across, best streets score first (index units; 0 is the average city). "
             f"City streets pillar {city['pillar_streets']:+.2f}, rank {city['rank_streets']} of 100.",
             fontsize=9, color=INK_2, va="top")
    degree_legend(fig, top - 0.52 / fig.get_figheight())
    fig.subplots_adjust(left=0.012, right=0.988, bottom=0.45 / fig.get_figheight(),
                        top=1 - 1.3 / fig.get_figheight(), wspace=0.06, hspace=0.3)
    fig.savefig(out, dpi=110, facecolor="white")
    plt.close(fig)


def render_streets_spectrum(cfg, rows, cities, out):
    """Six neighbourhoods from the best to the worst streets score in the
    whole sample: intersections above, detours below."""
    net = cfg["network"]
    hw = net["half_width_m"]
    d = pd.DataFrame(rows).dropna(subset=["streets_score"]).sort_values("streets_score", ascending=False)
    picks = [d.iloc[int(round(q * (len(d) - 1)))] for q in (0.01, 0.1, 0.3, 0.7, 0.9, 0.99)]
    names = cities.set_index("slug")["short_name"]
    fig, axes = plt.subplots(2, len(picks), figsize=(16, 8.4))
    for j, r in enumerate(picks):
        Gu, centre = street_graph(cfg, r)
        draw_streets(axes[0, j], Gu, centre, hw, "degree", node_size=7)
        draw_streets(axes[1, j], Gu, centre, hw, "detour", field=detour_field(Gu, centre, net))
        pct = (d["streets_score"] < r["streets_score"]).mean()
        axes[0, j].set_title(f"{names[r['slug']]} ({r['location']})\nstreets {r['streets_score']:+.1f}: "
                             f"better than {pct:.0%}", loc="left", color=INK, fontsize=9.5, pad=4)
        axes[0, j].text(0, -0.005, square_caption(r), transform=axes[0, j].transAxes, fontsize=7.5,
                        color=INK_2, va="top", linespacing=1.35)
    fig.text(0.008, 0.985, "What the streets scores look like: six of the 2,000 neighbourhoods, best to worst",
             fontsize=13, color=INK, va="top", weight="bold")
    fig.text(0.008, 0.952, "Chosen at the 99th, 90th, 70th, 30th, 10th and 1st percentile of the neighbourhood "
             "streets score. Each square is 2 km across; the drive network from OpenStreetMap.",
             fontsize=9, color=INK_2, va="top")
    fig.subplots_adjust(left=0.008, right=0.992, bottom=0.01, top=0.82, wspace=0.05, hspace=0.5)
    degree_legend(fig, 0.928, x=0.004)
    detour_legend(fig, axes[1, 0].get_position().y1 + 0.075, x=0.004)
    fig.savefig(out, dpi=120, facecolor="white")
    plt.close(fig)


# ---------------------------------------------------------------------------
# Transit
# ---------------------------------------------------------------------------
def city_shapes(cfg, uaces):
    """Urban-area outlines and title-city polygons, in lon/lat."""
    raw = cfg["paths"]["raw"]
    ua = gpd.read_file(raw / "tl_2023_us_uac20.zip", columns=["UACE20"])
    ua = ua[ua["UACE20"].isin(uaces)].to_crs("EPSG:4326").set_index("UACE20")
    metro = pd.read_csv(cfg["paths"]["processed"] / "metro.csv", dtype={"uace": str, "cbsa": str})
    l2 = pd.read_excel(raw / "list2_2023.xlsx", header=2, dtype=str).dropna(subset=["FIPS Place Code"])
    l2["geoid"] = l2["FIPS State Code"].str.zfill(2) + l2["FIPS Place Code"].str.zfill(5)
    named = {r.uace: [g for g, _ in title_cities(r.cbsa_title, l2[l2["CBSA Code"] == r.cbsa])]
             for r in metro[metro["uace"].isin(uaces)].itertuples()}
    places = gpd.read_file(raw / "cb_2023_us_place_500k.zip", columns=["GEOID"])
    places = places[places["GEOID"].isin({g for v in named.values() for g in v})].to_crs("EPSG:4326")
    central = {u: places[places["GEOID"].isin(g)] for u, g in named.items()}
    return ua, central


def project_geom(geom, plane):
    """Shapely polygon(s) to the plane's metres, as a list of exterior rings."""
    polys = getattr(geom, "geoms", [geom])
    out = []
    for p in polys:
        for ring in [p.exterior, *p.interiors]:
            lon, lat = np.asarray(ring.coords).T
            out.append(plane.xy(lat, lon))
    return out


def pick_origins(sq):
    """A typical central and a typical suburban neighbourhood: the one nearest
    the median transit score on each side. Falls back to the best and the
    median neighbourhood when one side has none."""
    picks = []
    for side in ("central", "suburb"):
        s = sq[sq["location"] == side].dropna(subset=["transit_score"])
        if len(s):
            med = s["transit_score"].median()
            picks.append((f"Typical {'central-city' if side == 'central' else 'suburban'} neighbourhood",
                          s.iloc[(s["transit_score"] - med).abs().argsort().iloc[0]]))
    if len(picks) < 2:
        s = sq.dropna(subset=["transit_score"]).sort_values("transit_score", ascending=False)
        picks = [("Best-served neighbourhood", s.iloc[0]),
                 ("Typical neighbourhood", s.iloc[(s["transit_score"] - s["transit_score"].median())
                                                  .abs().argsort().iloc[0]])]
    return picks


def transit_city(cfg, city, feeds, points, tracts, ring_w, ref, fp):
    keep = {}
    _, pts_out, _, _, row = run_city(cfg, city["uace"], city["name"], feeds, points, tracts, ring_w,
                                     ref, fp, keep=keep)
    return keep, pts_out, row


def week_share_within(keep, periods, i, minutes):
    """Share of the service week (hours) each tract is within `minutes` of origin i."""
    hw = np.array([keep[p]["hours_per_week"] for p in periods], float)
    ok = np.vstack([keep[p]["tract_minutes"][i] <= minutes for p in periods])
    return (ok * hw[:, None]).sum(0) / hw.sum()


def week_corridors(keep, periods):
    """Departures an hour on each stop-to-next-stop corridor, week average."""
    hw = {p: keep[p]["hours_per_week"] for p in periods}
    tot = sum(hw.values())
    parts = [keep[p]["corridors"].assign(w=lambda d, p=p: d["w"] * hw[p] / tot) for p in periods]
    return pd.concat(parts).groupby(["stop", "nxt"], as_index=False)["w"].sum()


def draw_transit(ax, plane, keep, periods, origin_i, origin_xy, tracts_xy, cor, ua_rings,
                 central_rings, extent, cfg, us=False):
    t = cfg["transit"]
    for ring in ua_rings:
        ax.fill(ring[:, 0], ring[:, 1], color=UA_FILL, zorder=0, linewidth=0)
    for ring in central_rings:
        ax.fill(ring[:, 0], ring[:, 1], color=CENTRAL_FILL, zorder=0.5, linewidth=0)
    share = week_share_within(keep, periods, origin_i, t["reach_minutes"])
    k = np.searchsorted(REACH_BINS, share, "right") - 1
    for b in range(len(REACH_COLOURS)):
        m = k == b
        ax.scatter(tracts_xy[m, 0], tracts_xy[m, 1], s=13 if b else 5, color=REACH_COLOURS[b],
                   edgecolor="white" if b else "none", linewidth=0.3, zorder=4.5 + b * 0.01 if b else 2)
    sxy = plane.xy(keep["stops"][:, 0], keep["stops"][:, 1])
    a, b = sxy[cor["stop"].to_numpy()], sxy[cor["nxt"].to_numpy()]
    freq = cor["w"].to_numpy() >= t["frequent_per_hour"]
    ax.add_collection(LineCollection(np.stack([a[~freq], b[~freq]], 1), colors=MINOR,
                                     linewidths=0.4, zorder=3))
    ax.add_collection(LineCollection(np.stack([a[freq], b[freq]], 1), colors=INK, linewidths=1.0,
                                     zorder=4, capstyle="round"))
    lo, hi = t["reach_band_km"]
    for r_km in (lo, hi):
        ax.add_patch(Circle(origin_xy, r_km * 1000, fill=False, linestyle=(0, (4, 3)), edgecolor=ORANGE_D,
                            linewidth=1.0, zorder=5))
    ax.scatter([origin_xy[0]], [origin_xy[1]], s=90, marker="*", color=ORANGE_D, edgecolor="white",
               linewidth=1.2, zorder=6)
    ax.set_xlim(extent[0], extent[1]); ax.set_ylim(extent[2], extent[3])
    ax.set_aspect("equal")
    ax.set_xticks([]); ax.set_yticks([])
    for s in ax.spines.values():
        s.set_visible(False)
    if us:
        n, unit, metres = 5, "miles", 5 / MI_PER_KM * 1000
    else:
        n = 10 if extent[1] - extent[0] > 30_000 else 5
        unit, metres = "km", n * 1000
    x0, y0 = extent[0] + 0.03 * (extent[1] - extent[0]), extent[2] + 0.03 * (extent[3] - extent[2])
    ax.plot([x0, x0 + metres], [y0, y0], color=INK, linewidth=2, zorder=7, solid_capstyle="butt")
    ax.text(x0 + metres / 2, y0 + 0.012 * (extent[3] - extent[2]), f"{n} {unit}", ha="center", va="bottom",
            fontsize=7.5, color=INK, zorder=7)
    return share


def transit_legend(fig, y, cfg, us=False):
    t = cfg["transit"]
    lo, hi = t["reach_band_km"]
    band = (f"{lo * MI_PER_KM:.1f} and {hi * MI_PER_KM:.1f} miles ({lo} and {hi} km)" if us
            else f"{lo} and {hi} km")
    h = [Line2D([], [], marker="o", linestyle="", markersize=6, markerfacecolor=c, markeredgecolor="none",
                label=l) for c, l in zip(REACH_COLOURS, REACH_LABELS)]
    fig.legend(handles=h, loc="upper left", bbox_to_anchor=(0.012, y), ncol=len(h), frameon=False,
               fontsize=8.5, handletextpad=0.3, columnspacing=1.4,
               title=f"Each tract: how much of the service week it is within {t['reach_minutes']} min door to door",
               title_fontsize=8.5, alignment="left")
    h2 = [Line2D([], [], color=INK, linewidth=1.6, label=f"frequent: {t['frequent_per_hour']}+ departures an hour (week average)"),
          Line2D([], [], color=MINOR, linewidth=0.8, label="less frequent"),
          Line2D([], [], marker="*", linestyle="", markersize=10, markerfacecolor=ORANGE_D,
                 markeredgecolor="white", label="origin"),
          Line2D([], [], color=ORANGE_D, linestyle=(0, (4, 3)), linewidth=1,
                 label=f"{band}: the band B3 counts"),
          Patch(facecolor=CENTRAL_FILL, edgecolor="none", label="central cities"),
          Patch(facecolor=UA_FILL, edgecolor="none", label="rest of the urban area")]
    fig.legend(handles=h2, loc="upper left", bbox_to_anchor=(0.012, y - 0.62 / fig.get_figheight()), ncol=len(h2), frameon=False,
               fontsize=8.5, handletextpad=0.4, columnspacing=1.4)


def city_frame(uace, tracts, shapes):
    """The city's plane (as src/transit.py sets it), tract positions, outlines."""
    plane = Plane(tracts["lat"].mean(), tracts["lon"].mean())
    ua, central = shapes
    ua_rings = project_geom(ua.loc[uace, "geometry"], plane) if uace in ua.index else []
    cp = central.get(uace)
    c_rings = [] if cp is None else [r for g in cp.geometry for r in project_geom(g, plane)]
    return plane, plane.xy(tracts["lat"], tracts["lon"]), ua_rings, c_rings


def render_transit_city(cfg, city, keep, pts_out, points, tracts, sq, shapes, out):
    t = cfg["transit"]
    periods = list(t["periods"])
    plane, txy, ua_rings, c_rings = city_frame(city["uace"], tracts, shapes)
    cor = week_corridors(keep, periods)
    pts = points.reset_index(drop=True)
    wk = pts_out[pts_out["period"] == "week"].set_index("point")
    picks = pick_origins(sq)
    oxy = [plane.xy([pts.loc[pts["point"] == p["point"], "lat"].iloc[0]],
                    [pts.loc[pts["point"] == p["point"], "lon"].iloc[0]])[0] for _, p in picks]
    r = t["reach_band_km"][1] * 1000 * 1.12
    xs, ys = [o[0] for o in oxy], [o[1] for o in oxy]
    cx, cy, half = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, max(max(xs) - min(xs), max(ys) - min(ys)) / 2 + r
    extent = (cx - half, cx + half, cy - half, cy + half)

    fig, axes = plt.subplots(1, 2, figsize=(14, 8.8))
    for ax, (label, p), o in zip(axes, picks, oxy):
        i = int(np.flatnonzero(pts["point"].to_numpy() == p["point"])[0])
        draw_transit(ax, plane, keep, periods, i, o, txy, cor, ua_rings, c_rings, extent, cfg)
        reach = wk.loc[p["point"], "transit_reach"]
        ax.set_title(f"{label}: transit score {p['transit_score']:+.1f}\n"
                     f"B3 reach {reach:.0%}: residents 3-15 km away within {t['reach_minutes']} min",
                     loc="left", color=INK, fontsize=9.5, pad=8, linespacing=1.5)
    n_freq = int((cor["w"] >= t["frequent_per_hour"]).sum())
    fig.text(0.012, 0.975, f"{city['name']}: where transit gets you in {t['reach_minutes']} minutes",
             fontsize=13, color=INK, va="top", weight="bold")
    fig.text(0.012, 0.947,
             f"The frequency-based transit graph the index is measured on: {len(keep['stops']):,} stops, "
             f"{n_freq:,} frequent stop-to-stop links. Transit pillar {city['pillar_transit']:+.2f}, "
             f"rank {city['rank_transit']} of 100.\nB3 is averaged over the week's periods (06:00-23:00 "
             f"weekdays, 07:00-23:00 weekends) and standardised for distance.",
             fontsize=9, color=INK_2, va="top", linespacing=1.5)
    transit_legend(fig, 0.9, cfg)
    fig.subplots_adjust(left=0.012, right=0.988, bottom=0.01, top=0.715, wspace=0.04)
    fig.savefig(out, dpi=110, facecolor="white")
    plt.close(fig)


def render_transit_spectrum(cfg, cities, sq, points, tracts, feeds, ring_w, ref, fp, shapes, out):
    """Six neighbourhoods from the best to the worst served in the sample,
    each with its city's network, on the same scale."""
    t = cfg["transit"]
    periods = list(t["periods"])
    d = sq.dropna(subset=["transit_score"]).sort_values("transit_score", ascending=False)
    qs = (0.01, 0.1, 0.25, 0.4, 0.55, 0.8)
    floor = d["transit_score"].min()
    at_floor = (d["transit_score"] <= floor + 1e-9).mean()
    no_reach = (d["transit_reach"] == 0).mean()
    picks = [d.iloc[int(round(q * (len(d) - 1)))] for q in qs]
    names = cities.set_index("slug")["short_name"]
    fig, axes = plt.subplots(2, 3, figsize=(15, 12))
    built = {}
    r = t["reach_band_km"][1] * 1000 * 1.12
    for ax, p in zip(axes.flat, picks):
        u = p["uace"]
        c = cities[cities["uace"] == u].iloc[0].to_dict()
        tr, po = tracts[tracts["uace"] == u], points[points["uace"] == u].reset_index(drop=True)
        if u not in built:
            built[u] = transit_city(cfg, c, list(feeds.loc[feeds["uace"] == u, "id"]), po, tr, ring_w, ref, fp)
        keep, pts_out, _ = built[u]
        plane, txy, ua_rings, c_rings = city_frame(u, tr, shapes)
        i = int(np.flatnonzero(po["point"].to_numpy() == p["point"])[0])
        o = plane.xy([po.loc[i, "lat"]], [po.loc[i, "lon"]])[0]
        draw_transit(ax, plane, keep, periods, i, o, txy, week_corridors(keep, periods), ua_rings,
                     c_rings, (o[0] - r, o[0] + r, o[1] - r, o[1] + r), cfg)
        reach = pts_out[(pts_out["period"] == "week") & (pts_out["point"] == p["point"])]["transit_reach"].iloc[0]
        better = (d["transit_score"] < p["transit_score"]).mean()
        rank = (f"no service in its square, as in {at_floor:.0%}"
                if p["transit_score"] <= floor + 1e-9 else f"better than {better:.0%}")
        ax.set_title(f"{names[p['slug']]} ({p['location']})\ntransit {p['transit_score']:+.1f}: {rank}  ·  "
                     f"B3 reach {reach:.0%}", loc="left", color=INK, fontsize=9.5, pad=6, linespacing=1.5)
    fig.text(0.012, 0.985, "What the transit scores look like: six of the 2,000 neighbourhoods, best to worst",
             fontsize=13, color=INK, va="top", weight="bold")
    fig.text(0.012, 0.965, "Chosen at the 99th, 90th, 75th, 60th, 45th and 20th percentile of the neighbourhood "
             f"transit score. Each map is 34 km across.\n{at_floor:.0%} of neighbourhoods have no departures in their square and share the "
             f"lowest score; {no_reach:.0%} reach no one 3-15 km away within 45 minutes.",
             fontsize=9, color=INK_2, va="top", linespacing=1.5)
    transit_legend(fig, 0.93, cfg)
    fig.subplots_adjust(left=0.012, right=0.988, bottom=0.01, top=0.81, wspace=0.04, hspace=0.12)
    fig.savefig(out, dpi=110, facecolor="white")
    plt.close(fig)


# ---------------------------------------------------------------------------
# Workers
# ---------------------------------------------------------------------------
def init_worker(cache_folder):
    ox.settings.use_cache = True
    ox.settings.cache_folder = cache_folder
    ox.settings.log_console = False


def streets_job(cfg, city, rows, out):
    t0 = time.time()
    render_streets_city(cfg, city, rows, out)
    return city["name"], time.time() - t0


def transit_job(cfg, city, feeds, points, tracts, ring_w, ref, fp, sq, shapes, out):
    t0 = time.time()
    keep, pts_out, row = transit_city(cfg, city, feeds, points, tracts, ring_w, ref, fp)
    if not keep:
        return city["name"], time.time() - t0, "no usable feed"
    # the rebuilt graph must give the published numbers
    pub = pd.read_csv(cfg["paths"]["processed"] / "transit_points.csv", dtype={"uace": str})
    pub = pub[(pub["uace"] == city["uace"]) & (pub["period"] == "week")].set_index("point")["transit_reach"]
    mine = pts_out[pts_out["period"] == "week"].set_index("point")["transit_reach"]
    diff = (mine - pub.reindex(mine.index)).abs().max()
    if diff > 1e-9:
        return city["name"], time.time() - t0, f"rebuilt reach differs from transit_points.csv by {diff:.2g}"
    render_transit_city(cfg, city, keep, pts_out, points, tracts, sq, shapes, out)
    return city["name"], time.time() - t0, ""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", help="one city, by its exact name in cities.csv")
    ap.add_argument("--streets", action="store_true", help="the street atlases only")
    ap.add_argument("--transit", action="store_true", help="the transit maps only")
    ap.add_argument("--spectrum", action="store_true", help="the two comparison sheets only")
    ap.add_argument("--workers", type=int, default=6, help="street atlases at once")
    ap.add_argument("--transit-workers", type=int, help="transit cities at once (default: config transit.workers)")
    args = ap.parse_args()
    parts = {k for k in ("streets", "transit", "spectrum") if getattr(args, k)} or {"streets", "transit", "spectrum"}

    cfg = load_config()
    proc = cfg["paths"]["processed"]
    rep = cfg["paths"]["outputs"] / "report"
    out_dir = rep / "atlas"
    out_dir.mkdir(parents=True, exist_ok=True)
    cities = pd.DataFrame(json.loads((rep / "profiles" / "cities.json").read_text())["rows"])
    squares = pd.DataFrame(json.loads((rep / "profiles" / "squares.json").read_text())["rows"])
    pm = pd.read_csv(proc / "point_metrics.csv", dtype={"uace": str, "tract_geoid": str})
    pm = pm.drop_duplicates(["uace", "point"], keep="last")
    sq = squares.merge(cities[["slug", "uace"]], on="slug").merge(
        pm[["uace", "point", "lat", "lon"]], on=["uace", "point"])
    sq = sq.rename(columns={"tract": "tract_geoid"})
    todo = cities if not args.only else cities[cities["name"] == args.only]
    if todo.empty:
        raise SystemExit(f"no city named {args.only!r}")

    if "spectrum" in parts and not args.only:
        t0 = time.time()
        render_streets_spectrum(cfg, sq.to_dict("records"), cities, out_dir / "streets-spectrum.png")
        print(f"streets-spectrum.png ({time.time() - t0:.0f} s)", flush=True)

    if "streets" in parts:
        with ProcessPoolExecutor(args.workers, initializer=init_worker,
                                 initargs=(str(cfg["paths"]["osmnx_cache"]),)) as pool:
            futs = [pool.submit(streets_job, cfg, c, sq[sq["slug"] == c["slug"]].to_dict("records"),
                                out_dir / f"{c['slug']}-streets.png") for c in todo.to_dict("records")]
            for i, f in enumerate(as_completed(futs), 1):
                name, sec = f.result()
                print(f"  streets {i}/{len(futs)} {name} ({sec:.0f} s)", flush=True)

    if parts & {"transit", "spectrum"}:
        t = cfg["transit"]
        ref = np.datetime64(str(t["reference_date"]), "D")
        fp = transit_fingerprint(cfg)
        points = pd.read_csv(proc / "sample_points.csv", dtype={"uace": str, "tract_geoid": str})
        tracts = pd.read_csv(proc / "tracts.csv", dtype={"uace": str, "tract_geoid": str})
        feeds = pd.read_csv(proc / "gtfs_feeds.csv", dtype={"uace": str})
        ring_w = pd.read_csv(proc / "transit_ring_weights.csv")["weight"].to_numpy()
        shapes = city_shapes(cfg, set(todo["uace"]) | set(cities["uace"]) if "spectrum" in parts else set(todo["uace"]))
        if "spectrum" in parts and not args.only:
            t0 = time.time()
            render_transit_spectrum(cfg, cities, sq, points, tracts, feeds, ring_w, ref, fp, shapes,
                                    out_dir / "transit-spectrum.png")
            print(f"transit-spectrum.png ({time.time() - t0:.0f} s)", flush=True)
        if "transit" not in parts:
            return
        n_feeds = feeds.groupby("uace").size()
        todo = todo.assign(nf=todo["uace"].map(n_feeds).fillna(0)).sort_values("nf", ascending=False)
        problems = []
        with ProcessPoolExecutor(args.transit_workers or t.get("workers", 1)) as pool:
            futs = []
            for c in todo.to_dict("records"):
                u = c["uace"]
                futs.append(pool.submit(
                    transit_job, cfg, c, list(feeds.loc[feeds["uace"] == u, "id"]),
                    points[points["uace"] == u], tracts[tracts["uace"] == u], ring_w, ref, fp,
                    sq[sq["slug"] == c["slug"]], (shapes[0].loc[shapes[0].index == u], {u: shapes[1].get(u)}),
                    out_dir / f"{c['slug']}-transit.png"))
            for i, f in enumerate(as_completed(futs), 1):
                name, sec, err = f.result()
                print(f"  transit {i}/{len(futs)} {name} ({sec:.0f} s){'  ' + err if err else ''}", flush=True)
                if err:
                    problems.append(f"{name}: {err}")
        if problems:
            print("transit maps not drawn:\n  " + "\n  ".join(problems))


if __name__ == "__main__":
    main()
