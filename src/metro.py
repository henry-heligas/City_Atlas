"""Metro areas, central cities and suburbs, for clustering errors by metro and
for the city-versus-suburbs tests (docs/METHODOLOGY.md, section 6).

Each urban area is placed in the metropolitan area (CBSA) and combined area
(CSA) where most of its residents live, from OMB's July 2023 delineation.
Every tract is then "central" when its population centre lies inside one of
the cities named in that CBSA's title (Chicago, Naperville and Elgin for
Chicago-Naperville-Elgin; Dallas, Fort Worth and Arlington), else "suburb".
The first-named city is the metro's anchor (Chicago; Dallas). Of the sampled
urban areas in one CBSA, the one with the most central-city residents is
the metro's core; any other is "suburban": McKinney--Frisco and
Denton--Lewisville (Dallas), Mission Viejo (Los Angeles), and so on.

Reads   data/processed/cities.csv, tracts.csv; data/raw (config `sources`)
Writes  data/processed/metro.csv            one row per urban area
        data/processed/tract_location.csv   one row per tract in the sampled cities

    python src/metro.py
"""
import re

import geopandas as gpd
import numpy as np
import pandas as pd

from common import load_config, write_csv_atomic
from logistics import county_of, ct_regions

# Principal-city names carry the Census place type; titles do not.
SUFFIX = re.compile(r"\s+(city|town|village|borough|municipality|metropolitan government|"
                    r"metro government|unified government|consolidated government|"
                    r"urban county)?\s*\(balance\)$|\s+(city|town|village|borough|CDP)$")


def plain(name):
    return SUFFIX.sub("", str(name)).strip()


def title_cities(title, principal):
    """The principal cities named in a CBSA title, in title order. A name
    counts where it fills a whole segment between the title's separators
    ("-", or "--" when a name has its own hyphen), so Winston-Salem matches
    whole and Nashville-Davidson--Murfreesboro--Franklin gives three."""
    part = title.rsplit(", ", 1)[0]
    found = []
    for _, r in principal.iterrows():
        n = plain(r["Principal City Name"])
        m = re.search(rf"(?:^|-){re.escape(n)}(?:-|$)", part)
        if m:
            found.append((m.start(), r["geoid"], n))
    return [(g, n) for _, g, n in sorted(found)]


def main():
    cfg = load_config()
    raw, proc = cfg["paths"]["raw"], cfg["paths"]["processed"]
    cities = pd.read_csv(proc / "cities.csv", dtype={"uace": str})
    tracts = pd.read_csv(proc / "tracts.csv", dtype={"uace": str, "tract_geoid": str})

    l1 = pd.read_excel(raw / "list1_2023.xlsx", header=2, dtype=str).dropna(subset=["FIPS County Code"])
    l1["county"] = l1["FIPS State Code"].str.zfill(2) + l1["FIPS County Code"].str.zfill(3)
    l2 = pd.read_excel(raw / "list2_2023.xlsx", header=2, dtype=str).dropna(subset=["FIPS Place Code"])
    l2["geoid"] = l2["FIPS State Code"].str.zfill(2) + l2["FIPS Place Code"].str.zfill(5)

    # every 2020 tract, for the anchor cities' total residents and CT's regions
    cen = pd.read_csv(raw / "CenPop2020_Mean_TR.txt", dtype=str, encoding="utf-8-sig")
    cen["tract_geoid"] = cen["STATEFP"] + cen["COUNTYFP"] + cen["TRACTCE"]
    cen["population"] = cen["POPULATION"].astype(int)
    ct_map = ct_regions(raw, cen)

    # urban area -> the CBSA (and CSA) holding most of its residents
    t = tracts.assign(county=county_of(tracts["tract_geoid"], ct_map))
    t = t.merge(l1[["county", "CBSA Code", "CBSA Title", "CSA Code", "CSA Title"]], on="county", how="left")
    by = (t.groupby(["uace", "CBSA Code", "CBSA Title"], dropna=False)["population"].sum()
          .reset_index().sort_values("population", ascending=False).drop_duplicates("uace"))
    metro = cities[["uace", "name", "population"]].merge(
        by[["uace", "CBSA Code", "CBSA Title"]], on="uace", how="left")
    csa = l1.drop_duplicates("CBSA Code").set_index("CBSA Code")[["CSA Code", "CSA Title"]]
    metro = metro.join(csa, on="CBSA Code")
    metro.columns = ["uace", "name", "population", "cbsa", "cbsa_title", "csa", "csa_title"]
    if metro["cbsa"].isna().any():
        raise SystemExit(f"no CBSA for: {list(metro.loc[metro['cbsa'].isna(), 'name'])}")
    # metro region for clustered errors: the CSA where there is one, else the CBSA
    metro["metro_region"] = metro["csa"].fillna("cbsa" + metro["cbsa"])

    # each CBSA's title cities, and the place polygons they occupy
    named = {}
    for cbsa, title in metro.drop_duplicates("cbsa")[["cbsa", "cbsa_title"]].itertuples(index=False):
        named[cbsa] = title_cities(title, l2[l2["CBSA Code"] == cbsa])
        if not named[cbsa]:
            raise SystemExit(f"no principal city matched in title {title!r}")
    metro["title_cities"] = metro["cbsa"].map(lambda c: "; ".join(n for _, n in named[c]))
    metro["anchor_city"] = metro["cbsa"].map(lambda c: named[c][0][1])
    geoids = sorted({g for v in named.values() for g, _ in v})
    places = gpd.read_file(raw / "cb_2023_us_place_500k.zip", columns=["GEOID"])
    places = places[places["GEOID"].isin(geoids)].to_crs("EPSG:4269")
    missing = set(geoids) - set(places["GEOID"])
    if missing:
        raise SystemExit(f"title cities without a boundary: {sorted(missing)}")

    def in_place(df):
        pts = gpd.GeoDataFrame(df[["tract_geoid"]], crs="EPSG:4269",
                               geometry=gpd.points_from_xy(df["lon"].astype(float), df["lat"].astype(float)))
        j = gpd.sjoin(pts, places, predicate="within")
        return j.groupby("tract_geoid")["GEOID"].first()

    tracts["place"] = tracts["tract_geoid"].map(in_place(tracts))
    cbsa_of = metro.set_index("uace")["cbsa"]
    own = tracts["uace"].map(cbsa_of)
    tracts["central"] = [p in {g for g, _ in named[c]} for p, c in zip(tracts["place"], own)]
    tracts["anchor"] = [p == named[c][0][0] for p, c in zip(tracts["place"], own)]
    tracts["location"] = tracts["central"].map({True: "central", False: "suburb"})

    pop = tracts.groupby("uace")["population"].sum()
    metro["central_share"] = metro["uace"].map(
        tracts[tracts["central"]].groupby("uace")["population"].sum().reindex(pop.index, fill_value=0) / pop)
    metro["anchor_share"] = metro["uace"].map(
        tracts[tracts["anchor"]].groupby("uace")["population"].sum().reindex(pop.index, fill_value=0) / pop)

    # share of the anchor city's own residents living in this urban area
    anchors = {named[c][0][0] for c in metro["cbsa"]}
    cen_pts = cen.rename(columns={"LATITUDE": "lat", "LONGITUDE": "lon"})
    near = cen_pts[cen_pts["STATEFP"].isin({g[:2] for g in anchors})]
    near_place = near["tract_geoid"].map(in_place(near))
    anchor_pop = near.assign(place=near_place).groupby("place")["population"].sum()
    in_ua = (tracts[tracts["anchor"]].assign(place=tracts["place"])
             .groupby(["uace", "place"])["population"].sum())
    metro["anchor_in_ua_share"] = [
        in_ua.get((u, named[c][0][0]), 0) / anchor_pop.get(named[c][0][0], float("nan"))
        for u, c in zip(metro["uace"], metro["cbsa"])]
    # the metro's core urban area holds the most central-city residents; the
    # others in the same CBSA are suburban (the core is always large enough
    # to be in the sample when a fragment of it is)
    metro["central_residents"] = metro["uace"].map(pop) * metro["central_share"]
    top = metro.sort_values("central_residents", ascending=False).drop_duplicates("cbsa")["uace"]
    metro["ua_role"] = np.where(metro["uace"].isin(top), "core", "suburban")

    write_csv_atomic(metro, proc / "metro.csv")
    write_csv_atomic(tracts[["uace", "tract_geoid", "population", "location", "central", "anchor"]],
                     proc / "tract_location.csv")
    sub = metro[metro["ua_role"] == "suburban"]
    print(f"{len(metro)} urban areas in {metro['cbsa'].nunique()} CBSAs and "
          f"{metro['metro_region'].nunique()} metro regions (CSA, else CBSA)")
    print(f"suburban urban areas ({len(sub)}): " + "; ".join(
        f"{n} ({a})" for n, a in zip(sub["name"], sub["anchor_city"])))
    print(f"central-city share of residents: median {metro['central_share'].median():.0%}, "
          f"range {metro['central_share'].min():.0%}-{metro['central_share'].max():.0%}")
    print(metro[["name", "anchor_city", "title_cities", "central_share", "anchor_in_ua_share", "ua_role"]]
          .to_string(index=False, float_format=lambda v: f"{v:.2f}"))


if __name__ == "__main__":
    main()
