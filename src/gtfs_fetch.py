"""Transit layer, step 1: find and download the GTFS schedule feeds that serve
each sampled city, from the Mobility Database catalogue.

A feed serves a city when it is active or inactive (not replaced), can be
downloaded without a key, and its bounding box overlaps the urban area. Feeds whose box is far larger than the city's
(Amtrak, intercity coaches, statewide aggregators) are left out: they add
few local trips and duplicate the local operators' own feeds.

Writes
    data/processed/gtfs_feeds.csv   one row per (city, feed)
    data/raw/gtfs/<feed id>.zip

    python src/gtfs_fetch.py
"""
import zipfile
from concurrent.futures import ThreadPoolExecutor

import warnings

import geopandas as gpd
import numpy as np
import pandas as pd
from shapely.geometry import box

from common import load_config
from fetch_inputs import download

BB = "location.bounding_box."


STATES = {
    "AL": "Alabama", "AK": "Alaska", "AZ": "Arizona", "AR": "Arkansas", "CA": "California",
    "CO": "Colorado", "CT": "Connecticut", "DE": "Delaware", "DC": "District of Columbia",
    "FL": "Florida", "GA": "Georgia", "HI": "Hawaii", "ID": "Idaho", "IL": "Illinois",
    "IN": "Indiana", "IA": "Iowa", "KS": "Kansas", "KY": "Kentucky", "LA": "Louisiana",
    "ME": "Maine", "MD": "Maryland", "MA": "Massachusetts", "MI": "Michigan", "MN": "Minnesota",
    "MS": "Mississippi", "MO": "Missouri", "MT": "Montana", "NE": "Nebraska", "NV": "Nevada",
    "NH": "New Hampshire", "NJ": "New Jersey", "NM": "New Mexico", "NY": "New York",
    "NC": "North Carolina", "ND": "North Dakota", "OH": "Ohio", "OK": "Oklahoma",
    "OR": "Oregon", "PA": "Pennsylvania", "RI": "Rhode Island", "SC": "South Carolina",
    "SD": "South Dakota", "TN": "Tennessee", "TX": "Texas", "UT": "Utah", "VT": "Vermont",
    "VA": "Virginia", "WA": "Washington", "WV": "West Virginia", "WI": "Wisconsin",
    "WY": "Wyoming",
}


def stops_bbox(zip_path):
    """(min lon, min lat, max lon, max lat) of a feed's stops."""
    with zipfile.ZipFile(zip_path) as z:
        member = next(m for m in z.namelist() if m.rsplit("/", 1)[-1] == "stops.txt")
        with z.open(member) as f:
            st = pd.read_csv(f, usecols=lambda c: c.strip("\ufeff ") in ("stop_lat", "stop_lon"),
                             encoding="utf-8-sig")
    st.columns = [c.strip("\ufeff ") for c in st.columns]
    st = st.apply(pd.to_numeric, errors="coerce").dropna()
    st = st[(st["stop_lat"] != 0) & (st["stop_lon"] != 0)]
    return st["stop_lon"].min(), st["stop_lat"].min(), st["stop_lon"].max(), st["stop_lat"].max()


def select_feeds(cfg, cities):
    raw = cfg["paths"]["raw"]
    gdir = raw / "gtfs"
    cat_path = gdir / "mobility_database_feeds.csv"
    download(cfg["transit"]["catalogue"], cat_path)
    cat = pd.read_csv(cat_path, low_memory=False)
    # MobilityData's hosted copy when there is one (public even where the
    # operator's own URL needs a key); otherwise the operator's URL if keyless
    url = cat["urls.latest"].where(
        cat["urls.latest"].notna(),
        cat["urls.direct_download"].where(cat["urls.authentication_type"].fillna(0) == 0))
    # "inactive" feeds are kept: the catalogue lost track of updates for some
    # large systems (MARTA, Milwaukee, Memphis), and the busiest weekday in the
    # last copy still describes their service. "deprecated" feeds were replaced.
    ok = ((cat["data_type"] == "gtfs") & (cat["location.country_code"] == "US")
          & cat["status"].isin(cfg["transit"]["feed_statuses"]) & url.notna())
    feeds = cat[ok].assign(url=url[ok]).reset_index(drop=True)

    # Feeds the catalogue has no box for, in a sampled state: measure their stops
    states = {STATES[s] for n in cities["name"] for s in n.rsplit(", ", 1)[1].split("--")}
    nobox = feeds[BB + "minimum_latitude"].isna() & feeds["location.subdivision_name"].isin(states)
    for i in feeds.index[nobox]:
        zp = gdir / f"{feeds.at[i, 'id']}.zip"
        try:
            download(feeds.at[i, "url"], zp)
            b = stops_bbox(zp)
            for k, v in zip(("minimum_longitude", "minimum_latitude",
                             "maximum_longitude", "maximum_latitude"), b):
                feeds.at[i, BB + k] = v
        except Exception as exc:
            print(f"  no box for {feeds.at[i, 'id']} ({feeds.at[i, 'provider']}): "
                  f"{type(exc).__name__}")
    feeds = feeds[feeds[BB + "minimum_latitude"].notna()].reset_index(drop=True)
    print(f"{len(feeds)} US GTFS feeds ({', '.join(cfg['transit']['feed_statuses'])}) "
          f"with a download and a bounding box ({int(nobox.sum())} boxes measured from stops)")

    # Box areas in square degrees on purpose: only their ratio to the city's matters
    warnings.filterwarnings("ignore", message="Geometry is in a geographic CRS")
    polys = gpd.read_file(raw / "tl_2023_us_uac20.zip", columns=["UACE20"])
    polys = polys[polys["UACE20"].isin(cities["uace"])].to_crs("EPSG:4326")
    fbox = gpd.GeoDataFrame(
        feeds[["id", "provider", "name", "status", "url"]],
        geometry=[box(r[BB + "minimum_longitude"], r[BB + "minimum_latitude"],
                      r[BB + "maximum_longitude"], r[BB + "maximum_latitude"])
                  for _, r in feeds.iterrows()],
        crs="EPSG:4326")
    fbox["feed_area"] = fbox.geometry.area

    hits = gpd.sjoin(fbox, polys, predicate="intersects").rename(columns={"UACE20": "uace"})
    city_area = polys.set_index("UACE20").geometry.envelope.area
    hits["city_area"] = hits["uace"].map(city_area)
    limit = hits["city_area"].mul(cfg["transit"]["max_feed_box_ratio"]).clip(
        lower=cfg["transit"]["min_feed_box_deg2"])
    dropped = hits[hits["feed_area"] > limit]
    dropped.drop(columns="geometry").to_csv(cfg["paths"]["processed"] / "gtfs_feeds_dropped.csv",
                                            index=False)
    hits = hits[hits["feed_area"] <= limit]
    print(f"{len(dropped)} (city, feed) pairs dropped as too wide, e.g. "
          + "; ".join(dropped["provider"].astype(str).drop_duplicates().head(6)))
    # an inactive feed is dropped where the same operator has an active one
    active = set(zip(hits.loc[hits["status"] == "active", "uace"],
                     hits.loc[hits["status"] == "active", "provider"]))
    stale = (hits["status"] != "active").to_numpy() & np.array(
        [k in active for k in zip(hits["uace"], hits["provider"])], dtype=bool)
    hits = hits[~stale]

    out = hits.merge(cities[["uace", "name"]].rename(columns={"name": "city"}), on="uace")
    out = out[["uace", "city", "id", "provider", "name", "status", "url", "feed_area"]]
    none = cities[~cities["uace"].isin(out["uace"])]
    if len(none):
        print(f"no feed found for: {list(none['name'])}")
    return out.sort_values(["city", "provider"])


def main():
    cfg = load_config()
    proc = cfg["paths"]["processed"]
    gdir = cfg["paths"]["raw"] / "gtfs"
    gdir.mkdir(parents=True, exist_ok=True)
    cities = pd.read_csv(proc / "cities.csv", dtype={"uace": str})
    feeds = select_feeds(cfg, cities)
    feeds.to_csv(proc / "gtfs_feeds.csv", index=False)
    per_city = feeds.groupby("city").size()
    print(f"{feeds['id'].nunique()} feeds for {per_city.size} cities "
          f"(median {per_city.median():.0f} a city, most {per_city.max()}: {per_city.idxmax()})")

    unique = feeds.drop_duplicates("id")

    def fetch(row):
        try:
            zp = gdir / f"{row.id}.zip"
            download(row.url, zp)
            if not zipfile.is_zipfile(zp):
                # an empty reply or an error page saved under the feed's name
                return f"{row.id} ({row.provider}): not a zip file ({zp.stat().st_size} bytes)"
            return None
        except Exception as exc:
            return f"{row.id} ({row.provider}): {type(exc).__name__} {exc}"[:160]

    with ThreadPoolExecutor(cfg["transit"]["parallel_downloads"]) as pool:
        failures = [f for f in pool.map(fetch, unique.itertuples()) if f]
    print(f"downloaded {len(unique) - len(failures)} of {len(unique)}")
    for f in failures:
        print("  failed:", f)


if __name__ == "__main__":
    main()
