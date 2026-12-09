# City connectivity

A simple, graph-theory study of the 100 largest US urban areas. It covers
two questions:

1. how connected they are, by street network and by transit (one index,
   [docs/INDEX.md](docs/INDEX.md)), and whether that depends on their size;
2. whether better-connected cities emit less travel carbon per person, and
   how central cities and their suburbs differ.

**Results:** [outputs/report/REPORT.md](outputs/report/REPORT.md), generated
from the current outputs by `src/report.py`.
**Methods:** [docs/METHODOLOGY.md](docs/METHODOLOGY.md). The reasoning behind
every choice is in [docs/STUDY_DESIGN.md](docs/STUDY_DESIGN.md), and each
assumption is in [docs/ASSUMPTIONS.md](docs/ASSUMPTIONS.md).
**Literature:** [docs/LITERATURE.md](docs/LITERATURE.md) reviews similar
tools and what research has found about each part of the study.
**Validation:** `src/validate.py` runs about 70 checks on every step
([outputs/validation.md](outputs/validation.md)); see Run below.

## Status

| Stage | State |
|---|---|
| 1. Connectivity index vs population | Done for all 100 cities; revised 26 November 2026 after an audit (METHODOLOGY.md, section 10) |
| 1c. Logistics pillar | Built: scored beside the index, used as a stage 2 control |
| 2. Connectivity vs carbon per person | Done, with metro-clustered errors and the logistics control (`src/stage2_carbon.py`) |
| 2b. Central cities vs suburbs | Done: within cities (`src/location.py`) and between urban areas (stage 2) |

## Setup (WSL / Linux)

```bash
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -r requirements.txt
```

## Run

```bash
.venv/bin/python src/fetch_inputs.py     # Census, FHWA HM-72, ACS, CBP, intermodal terminals, OMB metros (~235 MB)
.venv/bin/python src/city_sample.py      # the 100 cities, 2,000 neighbourhoods, 43,190 tracts
.venv/bin/python src/osm_extract.py      # state OSM files (~11 GB, 1-2 h), cut to the neighbourhoods
.venv/bin/python src/connectivity.py     # streets pillar: graph metrics per neighbourhood (~5 min on 8 workers)
.venv/bin/python src/gtfs_fetch.py       # transit feeds serving each city (~600 feeds)
.venv/bin/python src/transit.py          # transit pillar over a service week (~5 min on 3 workers)
.venv/bin/python src/logistics.py        # logistics pillar (beside the index)
.venv/bin/python src/metro.py            # metros, central cities and suburbs
.venv/bin/python src/index.py            # the index, its robustness checks
.venv/bin/python src/stage1_scaling.py   # chart and table in outputs/
.venv/bin/python src/stage2_carbon.py    # stage 2: VMT per person against the index
.venv/bin/python src/location.py         # central cities against suburbs
.venv/bin/python src/validate.py --recompute 5   # ~70 checks; recomputes 5 squares and a city
.venv/bin/python src/profiles.py         # a profile per urban area: outputs/report/cities/, and the profiles page's data
.venv/bin/python src/render.py           # pictures of the street and transit graphs: outputs/report/atlas/ (~10 min)
.venv/bin/python src/export_gpkg.py      # the same street graphs as GIS layers: outputs/gis/city_connectivity_atlas.gpkg (~7 min)
.venv/bin/python src/tiles.py            # the website's pictures, one per square and transit origin: outputs/tiles/
.venv/bin/python src/report.py           # outputs/report/REPORT.md
```

or all of it, from the state extracts on, retrying failed downloads and
stopping if validation fails:

```bash
./run_stage1.sh                          # log: data/processed/run_stage1.log
```

**Resuming.** `connectivity.py` and `transit.py` write each square or city as
it finishes, tagged with a fingerprint of the settings and method version.
A rerun keeps rows with the current fingerprint and recomputes everything
else (an interrupted city, a failed square, rows from an older method or a
changed config). Both take `--only "Chicago, IL--IN"` for one city
(`transit.py --only ... --redo` recomputes it) and `--workers N`.
`osm_extract.py --states IL IN` does a few states only.

**Validation.** `src/validate.py` checks every step's outputs (completeness,
keys, ranges, internal consistency, known benchmarks, the current method) and
with `--recompute N` remeasures random squares and a city from scratch. It
writes `outputs/validation.md` and exits non-zero on a failure.

## Outputs

- `outputs/report/REPORT.md`: the results report (findings, tables, figures, what changed, validation)
- `outputs/validation.md`: every check and its result
- `outputs/report/atlas/`: each city's 20 street networks and its transit reach maps, and two sheets showing the scale from best to worst (METHODOLOGY.md, section 12)
- `outputs/gis/city_connectivity_atlas.gpkg`: a GeoPackage for QGIS or ArcGIS, with the urban areas, the 2,000 squares, every street segment and intersection that was measured, and the tract centres, each with the published measures. A `layer_notes` table explains every layer and column. The script checks each square's counts against the published ones as it writes. The transit layers (`--transit`) wait until each agency's terms are checked
- `outputs/tiles/`: the website's pictures, without text: one per square (`<urban area>-sqNN.webp`, best streets score first) and per transit origin. `tiles.json` holds their captions and review flags, and each square's place: the Census place its centre lies in, else its county, and the nearest named OpenStreetMap district or neighbourhood point (a nearby name, not an official boundary)
- `outputs/report/cities/<urban area>.md`: one profile per urban area, listed by metro region in `README.md` there; `outputs/report/profiles/*.json` feed the profiles page (`src/profiles_page.html`)
- `data/processed/cities.csv`: the sample, with population, density and VMT per person
- `data/processed/point_metrics.csv`, `transit_points.csv`: one row per neighbourhood (and period)
- `data/processed/city_metrics.csv`, `transit_cities.csv`, `logistics_cities.csv`, `metro.csv`: per city
- `data/processed/transit_tracts.csv`, `tract_location.csv`: per tract
- `data/processed/gtfs_service_weeks.csv`, `gtfs_feed_copies.csv`: which timetables were read, and copies found
- `data/processed/index.csv`: indicators, z-scores, pillars (logistics included), index and rank
- `outputs/stage1_*`, `outputs/index_*`, `outputs/stage2_*`, `outputs/location_*`, `outputs/transit_periods.png`

## How to cite

Heligas, Henry. 2026. *City Connectivity: an atlas of the 100 largest US
urban areas.* Zenodo. https://doi.org/10.5281/zenodo.24813601

That DOI covers every version; each release also has its own, given on its
Zenodo page. `CITATION.cff` holds the same details.

## Code and data availability

The code is released under the MIT License (`LICENSE`). The repository also
holds the results: `outputs/` (except the pictures,
which `src/render.py` and `src/tiles.py` rebuild) and the processed tables in `data/processed/`.
The result tables, charts and documentation are under the Creative Commons
Attribution 4.0 licence (CC BY 4.0). The street measures come from
OpenStreetMap, so they also carry the credit "© OpenStreetMap contributors",
and as a database they stay under the ODbL.

The raw inputs are not redistributed. The scripts download each one from its
publisher. `config/config.yaml` lists the sources, and
`data/processed/osm_snapshots.csv`, `gtfs_feeds.csv` and
`gtfs_service_weeks.csv` record the versions used:

| Input | Publisher | Terms |
|---|---|---|
| Street network | OpenStreetMap, via Geofabrik | © OpenStreetMap contributors, Open Database License (ODbL). Results derived from it, including the street measures and maps here, carry the same attribution. |
| Transit timetables (GTFS) | Each transit agency, found through the Mobility Database | Each agency's own terms; the feeds used are listed in `data/processed/gtfs_feeds.csv` |
| Urban areas, tracts, population, commuting | US Census Bureau | Public domain |
| Vehicle-miles (HM-72), special-event planning | Federal Highway Administration | Public domain |
| Metro areas | Office of Management and Budget | Public domain |
| Rail intermodal terminals | Bureau of Transportation Statistics, National Transportation Atlas Database (Intermodal Freight Facilities, Rail TOFC/COFC) | Public domain: data.gov's two records for it give CC0 1.0 and the U.S. Public Domain Mark |

The GeoPackage is offered as a whole under the ODbL, © OpenStreetMap
contributors, because its street layers are a database derived from
OpenStreetMap. It is too large for git, so it is published as its own
Zenodo record: [doi.org/10.5281/zenodo.24814194](https://doi.org/10.5281/zenodo.24814194).

A full rerun needs about 15 GB of disk space and a few hours; see Run above.
`cache/` and the raw files in `data/` are not in git.
