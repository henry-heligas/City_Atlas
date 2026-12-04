"""Stage 1, step 1: choose the cities and the neighbourhoods to measure in each.

Writes
    data/processed/frame.csv          every eligible urban area (with HM-72 data)
    data/processed/cities.csv         the sampled cities
    data/processed/sample_points.csv  the sampled tracts in each city
    data/processed/tracts.csv         every tract in each sampled city (transit destinations)

    python src/city_sample.py
"""
import geopandas as gpd
import numpy as np
import pandas as pd

from common import load_config, normalise_name

# HM-72 columns, in sheet order (the sheet has four header rows, not names)
HM72_COLUMNS = [
    "fhwa_name", "roadway_miles", "dvmt_thousands", "fhwa_population",
    "land_sqmi", "persons_per_sqmi", "roadway_miles_per_1000",
    "dvmt_per_capita", "freeway_miles", "freeway_dvmt_thousands",
    "pct_miles_freeway", "pct_dvmt_freeway", "freeway_aadt",
    "freeway_lane_miles", "adt_per_freeway_lane",
]


def read_hm72(path):
    sheets = pd.read_excel(path, sheet_name=None, header=None)
    rows = []
    for name, df in sheets.items():
        if len(name) != 1:          # data sheets are A-G; skip the rest
            continue
        df = df.iloc[:, : len(HM72_COLUMNS)]
        df.columns = HM72_COLUMNS
        pop = pd.to_numeric(df["fhwa_population"], errors="coerce")
        rows.append(df[pop.notna() & df["fhwa_name"].astype(str).str.contains(",")])
    out = pd.concat(rows, ignore_index=True)
    for c in HM72_COLUMNS[1:]:
        out[c] = pd.to_numeric(out[c], errors="coerce")
    out["fhwa_name"] = out["fhwa_name"].map(normalise_name)
    return out


def build_frame(cfg):
    raw = cfg["paths"]["raw"]
    ua = pd.read_excel(raw / "2020_Census_ua_list_all.xlsx", sheet_name=0)
    ua["uace"] = ua["UACE"].astype(int).astype(str).str.zfill(5)
    ua["name"] = ua["NAME"].map(normalise_name)
    ua = ua.rename(columns={"POP": "population", "POPDEN": "census_pop_density_sqmi",
                            "AREALANDSQMI": "census_land_sqmi"})
    ua = ua[ua["population"] >= cfg["sample"]["min_population"]]
    states = ua["name"].str.rsplit(", ", n=1).str[-1].str.split("--")
    excluded = set(cfg["sample"].get("exclude_states", []))
    ua = ua[~states.map(lambda s: bool(excluded & set(s)))]

    hm72 = read_hm72(raw / "hm72.xlsx")
    frame = ua.merge(hm72, left_on="name", right_on="fhwa_name", how="left")
    unmatched = frame[frame["dvmt_per_capita"].isna()]
    print(f"{len(ua)} urban areas of {cfg['sample']['min_population']:,}+ people; "
          f"{len(unmatched)} have no HM-72 row and are left out")
    if len(unmatched):
        print("  e.g. " + "; ".join(unmatched["name"].head(8)))
    frame = frame[frame["dvmt_per_capita"].notna()].copy()
    frame["log10_population"] = np.log10(frame["population"])
    cols = ["uace", "name", "population", "log10_population", "census_land_sqmi",
            "census_pop_density_sqmi", "dvmt_per_capita", "persons_per_sqmi",
            "roadway_miles_per_1000", "freeway_lane_miles", "pct_dvmt_freeway"]
    return frame[cols].sort_values("population", ascending=False).reset_index(drop=True)


def draw_cities(frame, cfg, rng):
    s = cfg["sample"]
    forced = set(s.get("always_include", []))
    missing = forced - set(frame["name"])
    if missing:
        raise SystemExit(f"always_include names not in the frame: {sorted(missing)}")
    if s["method"] == "largest":
        top = frame.head(s["n_largest"])
        extra = frame[frame["name"].isin(forced) & ~frame["name"].isin(top["name"])]
        out = pd.concat([top, extra]).assign(band="largest")
        print(f"  the {len(top)} largest urban areas ({top['population'].min():,}+ people)"
              + (f", plus {len(extra)} forced" if len(extra) else ""))
        return out.reset_index(drop=True)
    picks = []
    for band in s["bands"]:
        hi = band["max"] if band["max"] is not None else np.inf
        pool = frame[(frame["population"] >= band["min"]) & (frame["population"] < hi)]
        must = pool[pool["name"].isin(forced)]
        rest = pool[~pool["name"].isin(forced)]
        k = max(0, min(band["n"] - len(must), len(rest)))
        drawn = rest.iloc[rng.choice(len(rest), size=k, replace=False)] if k else rest.iloc[:0]
        chosen = pd.concat([must, drawn]).assign(
            band=f"{band['min']:,}-{'' if band['max'] is None else f'{hi:,.0f}'}")
        print(f"  band {chosen['band'].iat[0]:>20}: {len(pool):3d} in frame, {len(chosen):3d} drawn")
        picks.append(chosen)
    return pd.concat(picks).sort_values("population", ascending=False).reset_index(drop=True)


def draw_points(cities, cfg, rng):
    raw = cfg["paths"]["raw"]
    tracts = pd.read_csv(raw / "CenPop2020_Mean_TR.txt", dtype=str, encoding="utf-8-sig")
    tracts["population"] = tracts["POPULATION"].astype(int)
    tracts = tracts[tracts["population"] > 0]
    tracts["tract_geoid"] = tracts["STATEFP"] + tracts["COUNTYFP"] + tracts["TRACTCE"]
    pts = gpd.GeoDataFrame(
        tracts[["tract_geoid", "population"]],
        geometry=gpd.points_from_xy(tracts["LONGITUDE"].astype(float),
                                    tracts["LATITUDE"].astype(float)),
        crs="EPSG:4269")

    polys = gpd.read_file(raw / "tl_2023_us_uac20.zip", columns=["UACE20"])
    polys = polys[polys["UACE20"].isin(cities["uace"])]
    joined = gpd.sjoin(pts, polys, predicate="within").rename(columns={"UACE20": "uace"})
    tracts_out = pd.DataFrame({
        "uace": joined["uace"].to_numpy(), "tract_geoid": joined["tract_geoid"].to_numpy(),
        "population": joined["population"].to_numpy(),
        "lat": joined.geometry.y.to_numpy(), "lon": joined.geometry.x.to_numpy()})

    n = cfg["sample"]["points_per_city"]
    out = []
    for uace, grp in joined.groupby("uace"):
        k = min(n, len(grp))
        p = grp["population"].to_numpy(float)
        idx = rng.choice(len(grp), size=k, replace=False, p=p / p.sum())
        g = grp.iloc[idx]
        out.append(pd.DataFrame({
            "uace": uace, "point": range(k), "tract_geoid": g["tract_geoid"].to_numpy(),
            "tract_population": g["population"].to_numpy(),
            "lat": g.geometry.y.to_numpy(), "lon": g.geometry.x.to_numpy()}))
    points = pd.concat(out, ignore_index=True)
    short = cities[~cities["uace"].isin(points["uace"])]
    if len(short):
        print(f"  no tract centres found in: {list(short['name'])}")
    return points, tracts_out


def main():
    cfg = load_config()
    proc = cfg["paths"]["processed"]
    proc.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(cfg["sample"]["seed"])

    frame = build_frame(cfg)
    frame.to_csv(proc / "frame.csv", index=False)
    cities = draw_cities(frame, cfg, rng)
    cities.to_csv(proc / "cities.csv", index=False)
    points, tracts = draw_points(cities, cfg, rng)
    points.to_csv(proc / "sample_points.csv", index=False)
    tracts.to_csv(proc / "tracts.csv", index=False)
    print(f"{len(cities)} cities, {len(points)} neighbourhoods -> {proc}")


if __name__ == "__main__":
    main()
