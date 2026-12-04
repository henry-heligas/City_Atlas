"""Pillar C, logistics: how much freight activity a city carries. Scored like
the other pillars but kept out of the connectivity index; reported beside it
and used as a stage 2 control (docs/INDEX.md, pillar C).

C1  freight jobs per 1,000 residents: truck transportation, couriers and
    messengers, warehousing (NAICS in config `logistics`), County Business
    Patterns 2023. A county's jobs are shared among urban areas by the share
    of its 2020 population living in each.
C2  freeway lane-miles per 1,000 residents (FHWA HM-72).
C3  intermodal access: population-weighted straight-line km from the city's
    tracts to the nearest rail-truck intermodal terminal (BTS NTAD).
    (diagnostic) pct_dvmt_freeway, the share of vehicle-miles on freeways.
    Not in the pillar: it is a share of the stage 2 outcome itself.

Reads   data/processed/cities.csv, tracts.csv, and data/raw (config `sources`)
Writes  data/processed/logistics_cities.csv

    python src/logistics.py
"""
import zipfile

import geopandas as gpd
import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

from common import load_config

EARTH_KM = 6371.0


def unit_xyz(lat, lon):
    """Points on the unit sphere: chord distances then give great-circle km."""
    la, lo = np.radians(np.asarray(lat, float)), np.radians(np.asarray(lon, float))
    return np.column_stack([np.cos(la) * np.cos(lo), np.cos(la) * np.sin(lo), np.sin(la)])


def chord_to_km(c):
    return 2 * EARTH_KM * np.arcsin(np.clip(c / 2, 0, 1))


def ct_regions(raw, cen):
    """2020 Connecticut tract -> 2023 county-equivalent (planning region), by
    where the tract's population centre falls. CBP reports CT by planning
    region from 2022; the 2020 tracts carry the old counties."""
    ct = cen[cen["STATEFP"] == "09"]
    pts = gpd.GeoDataFrame(ct[["tract_geoid"]], crs="EPSG:4269",
                           geometry=gpd.points_from_xy(ct["LONGITUDE"].astype(float),
                                                       ct["LATITUDE"].astype(float)))
    polys = gpd.read_file(raw / "tl_2023_09_tract.zip", columns=["COUNTYFP"])
    j = gpd.sjoin_nearest(pts.to_crs(5070), polys.to_crs(5070), how="left")
    j = j[~j.index.duplicated()]
    return dict(zip(j["tract_geoid"], "09" + j["COUNTYFP"]))


def county_of(geoid, ct_map):
    return geoid.map(ct_map).fillna(geoid.str[:5])


def freight_jobs(cfg, cities, tracts):
    raw = cfg["paths"]["raw"]
    cen = pd.read_csv(raw / "CenPop2020_Mean_TR.txt", dtype=str, encoding="utf-8-sig")
    cen["tract_geoid"] = cen["STATEFP"] + cen["COUNTYFP"] + cen["TRACTCE"]
    cen["population"] = cen["POPULATION"].astype(int)
    ct_map = ct_regions(raw, cen)
    cen["county"] = county_of(cen["tract_geoid"], ct_map)
    county_pop = cen.groupby("county")["population"].sum()

    with zipfile.ZipFile(raw / "cbp23co.zip") as z:
        cbp = pd.read_csv(z.open(z.namelist()[0]), dtype=str,
                          usecols=["fipstate", "fipscty", "naics", "emp"])
    codes = [f"{n}///" for n in cfg["logistics"]["naics"]]
    cbp = cbp[cbp["naics"].isin(codes) & (cbp["fipscty"] != "999")]   # 999: no fixed county
    cbp["county"] = cbp["fipstate"] + cbp["fipscty"]
    emp = cbp.assign(emp=cbp["emp"].astype(int)).groupby("county")["emp"].sum()
    missing = set(county_pop.index) - set(cbp["county"])

    t = tracts.assign(county=county_of(tracts["tract_geoid"], ct_map))
    by = t.groupby(["uace", "county"])["population"].sum().reset_index()
    by["share"] = by["population"] / by["county"].map(county_pop)
    by["jobs"] = by["share"] * by["county"].map(emp).fillna(0)   # no CBP row: no such jobs
    out = by.groupby("uace").agg(freight_jobs=("jobs", "sum"), tract_pop=("population", "sum"))
    out["freight_jobs_per_1000"] = out["freight_jobs"] / out["tract_pop"] * 1000
    unmatched = set(by["county"]) - set(county_pop.index)
    if unmatched:
        print(f"warning: counties not in the tract file: {sorted(unmatched)}")
    print(f"CBP 2023: {int(emp.sum()):,} freight jobs in {emp.size} counties "
          f"({len(missing)} counties have none listed)")
    return out


def intermodal_access(cfg, tracts):
    terms = gpd.read_file(cfg["paths"]["raw"] / "ntad_intermodal_rail.geojson")
    tree = cKDTree(unit_xyz(terms.geometry.y, terms.geometry.x))
    d, _ = tree.query(unit_xyz(tracts["lat"], tracts["lon"]))
    km = chord_to_km(d)
    t = tracts.assign(km=km, w=tracts["population"] * km)
    g = t.groupby("uace")
    return pd.DataFrame({"intermodal_km": g["w"].sum() / g["population"].sum(),
                         "intermodal_within_10km": g.apply(
                             lambda x: x.loc[x["km"] <= 10, "population"].sum() / x["population"].sum(),
                             include_groups=False)}), len(terms)


def main():
    cfg = load_config()
    proc = cfg["paths"]["processed"]
    cities = pd.read_csv(proc / "cities.csv", dtype={"uace": str})
    tracts = pd.read_csv(proc / "tracts.csv", dtype={"uace": str, "tract_geoid": str})

    jobs = freight_jobs(cfg, cities, tracts)
    inter, n_terms = intermodal_access(cfg, tracts)
    out = cities[["uace", "name", "population", "freeway_lane_miles", "pct_dvmt_freeway"]] \
        .set_index("uace").join(jobs).join(inter)
    out["freeway_lane_miles_per_1000"] = out["freeway_lane_miles"] / out["population"] * 1000
    cols = ["name", "freight_jobs_per_1000", "freeway_lane_miles_per_1000", "intermodal_km",
            "intermodal_within_10km", "pct_dvmt_freeway", "freight_jobs"]
    out[cols].reset_index().to_csv(proc / "logistics_cities.csv", index=False)
    print(f"{len(out)} cities, {n_terms} intermodal terminals -> {proc / 'logistics_cities.csv'}")
    show = out[cols[:5]].assign(name=out["name"].str.split(",").str[0].str.split("--").str[0])
    fmt = lambda v: f"{v:.2f}"
    print(show.sort_values("freight_jobs_per_1000", ascending=False).head(10)
          .to_string(index=False, float_format=fmt))
    print("...")
    print(show.sort_values("freight_jobs_per_1000").head(5).to_string(index=False, float_format=fmt))
    print(out[cols[1:6]].describe().round(2).to_string())


if __name__ == "__main__":
    main()
