# Methodology

How every number in the results report (`outputs/report/REPORT.md`) is
produced, in enough detail to reproduce or criticise it. The reasons behind
the study's design are in [STUDY_DESIGN.md](STUDY_DESIGN.md); each indicator
is defined in [INDEX.md](INDEX.md); every assumed value, with its status, is in
[ASSUMPTIONS.md](ASSUMPTIONS.md). How the method compares with published
tools and research is in [LITERATURE.md](LITERATURE.md). Settings live in
`config/config.yaml`.

Contents: 1 questions · 2 sample · 3 data · 4 measures · 5 the index ·
6 central cities and suburbs · 7 models · 8 validation and reproducibility ·
9 limitations · 10 changes of 26 November 2026 · 11 files · 12 pictures

---

## 1. Questions

1. How connected are the 100 largest US urban areas, by street network and
   by transit, and does that depend on their size? (Stage 1)
2. Do better-connected urban areas drive less, and so emit less travel CO2,
   per person? (Stage 2)
3. Within and between metros, are central cities better connected than
   suburbs, and does the relationship with driving differ between them?
   (Section 6; added 26 November 2026)

## 2. Sample

**Unit.** The 2020 Census urban area: delineated from housing density the
same way everywhere, unlike city limits.

**Frame.** Urban areas of 50,000+ people in the 50 states and DC that have a
row in FHWA's Highway Statistics table HM-72 (444 of 498), so every sampled
area has an observed VMT figure.

**Cities.** The 100 largest in the frame (415,000 to 19.4 million people).
Seven are suburban fragments of larger metros (section 6) and are kept.

**Neighbourhoods.** In each city, 20 census tracts are drawn without
replacement with probability proportional to their 2020 population (seed
20261125). Each neighbourhood is the 2 km x 2 km square centred on its
tract's population centre. Because tracts are drawn by population, a plain
mean over a city's 20 squares estimates the population-weighted mean: the
city as its typical resident lives in it. (Tracts are designed to hold
similar populations, so the slight departure of sequential
without-replacement draws from exact proportionality is negligible.)

**Tracts.** Every tract whose population centre lies in the urban area
(43,190 in all) serves as a transit destination (B3), for frequent coverage
(B2), for the logistics apportionment and for the central-city split.

## 3. Data

| Source | Vintage | Used for |
|---|---|---|
| Census urban-area list and polygons | 2020 delineation (TIGER 2023) | frame, sample, tract assignment |
| Census tract population centres | 2020 | neighbourhoods, weights, destinations |
| OpenStreetMap, Geofabrik state extracts | one dated snapshot per state (`osm_snapshots.csv`) | pillar A |
| GTFS feeds from the Mobility Database catalogue | downloaded 25 November 2026 | pillar B |
| FHWA Highway Statistics HM-72 | 2024 | VMT per person (outcome), density, freeway lane-miles |
| ACS 5-year, B19013 and B08301 | 2019-2023 | income (control); commute shares (validation only) |
| County Business Patterns | 2023 | freight jobs (pillar C) |
| BTS NTAD rail intermodal terminals | downloaded 25 November 2026 | pillar C |
| OMB metro delineation and principal cities | July 2023 | metros, metro regions, central cities |
| Census place boundaries (cartographic, 1:500k) | 2023 | central cities |

## 4. Measures

### 4.1 Streets (pillar A)

Each square's streets are OSMnx's `drive` network (public drivable streets),
read from a local extract of the square plus a 500 m margin. The graph is
simplified on the square plus margin, each node's street count is taken
there, and the square is then cut out, as OSMnx's `graph_from_polygon` does,
so a node on the square's edge keeps its true number of streets.

- **A1 intersection density:** intersections per km² after consolidation
  (nodes buffered by 10 m and merged where buffers overlap, so nodes up to
  20 m apart become one: a divided road crossing a street counts once).
- **A2 share of 4-way intersections, A3 share of dead ends:** among all nodes
  of the simplified square, from their street counts.
- **A4 route circuity:** network distance over straight-line distance
  between node pairs 400-1,200 m apart, both inside the inner 60% of the
  square, from 40 origins per square (drawn from the square's own seed).
  Routes run on the square plus its margin, so a path is not cut off at the
  square's edge. Each pair's network distance is capped at 4 x its straight
  line, and a pair with no route at all inside that area counts at the cap:
  to leave a 3 km area and come back takes at least a 2.5x (1,200 m pair) to
  5.5x (400 m pair) detour. Ratio of sums over pairs, so longer pairs weigh
  more. City value: the geometric mean over the 20 squares (circuity is a
  ratio of at least 1 with a long right tail). One-way restrictions are
  ignored: the measure is layout, not traffic rules.

A grid gives about 4/pi = 1.27; validation checks that squares with 60%+
four-way intersections and no capped pair have a median near that.

### 4.2 Transit (pillar B)

**Feeds.** Every GTFS feed in the Mobility Database catalogue whose bounding
box overlaps the urban area and is at most 100 times the area's own box
(dropping national carriers), active or inactive (not replaced).

**Time covered: a service week.** Each feed is read over the 8 full-service
weeks (Monday to Sunday) of its own calendar nearest the reference date,
25 November 2026, fixed in the config so a rerun reads the same timetables.
A full-service week carries at least 75% of the trips of the feed's busiest
week. Weeks are chosen from the service a feed actually runs, not the dates
its calendar claims: some exports give every service a wide date range and
switch it on with exceptions from the publication date, so weeks inside the
claimed range can be empty. Every trip is weighted by the average number of
times it runs on a weekday, a Saturday and a Sunday in those weeks, so
holidays, Friday-only and school-day trips count in proportion. A feed
whose nearest weeks are more than 1,095 days (3 years) from the reference
date is not used.

The week is split into eight periods: weekdays 06-09, 09-15, 15-19 and
19-23; Saturdays and Sundays 07-19 and 19-23, 117 hours in all. Each
indicator is computed in each period and averaged, weighted by the hours
the period covers in a week (a weekday period counts five times).

**One service published twice.** Regional aggregators republish local
operators, and the catalogue sometimes holds a current and a stale copy of
one operator. Stops of different feeds within 15 m are treated as one
place. Two feeds sharing at least 20% of the smaller one's (place, route
name, mode) combinations are copies, and each shared combination is kept
from the copy read nearest the reference date (then the lower feed number).
Separately, a departure at the same place, second and route name in two
feeds counts once. Departures within one feed are never merged.

- **B1 service intensity:** departures an hour per km² from stops in each
  square, then log(1 + x) at city level.
- **B2 frequent coverage:** the share of the city's residents (all tracts,
  population-weighted) whose tract centre is within 400 m of a bus stop, or
  800 m of a rail or ferry stop, with at least 4 departures an hour on
  average over the period towards one next stop, all routes on that shared
  stretch combined. Averaged over the periods, it is the share of
  resident-hours with frequent service within walking distance.
- **B3 transit reach:** from each square's centre, the residents 3-15 km
  away (straight line) reached door to door within 45 minutes: walk up to
  800 m to a stop at 80 m/min x 1.3, wait half the route's headway, ride the
  scheduled median time, transfer by walking up to 400 m and waiting again,
  walk from the last stop. Shortest paths come from Dijkstra's algorithm on a
  frequency-based graph (stops, route-stops, origins; boarding costs half the
  headway). **Standardised for distance:** the share reached is taken in four
  rings (3-5, 5-7, 7-10, 10-15 km) and the rings are averaged with fixed
  weights, each ring's share of band residents pooled over all 2,000
  neighbourhoods (`transit_ring_weights.csv`). Big cities have more of their
  band residents far out, so a plain share would penalise them for their
  shape rather than their service. The plain share is kept as
  `transit_reach_raw` and used as a robustness variant.

### 4.3 Logistics (pillar C, beside the index)

Freight jobs per 1,000 residents (CBP NAICS 484, 492, 493, apportioned from
counties by population), freeway lane-miles per 1,000 residents (HM-72), and
population-weighted straight-line distance to the nearest rail intermodal
terminal (logged, sign reversed). Scored like A and B; used only as a
stage 2 control.

## 5. The index

As in INDEX.md (steps 1-8), following the OECD/JRC handbook:

1. City value: mean over the 20 squares (circuity: geometric mean); B2 over
   all tracts.
2. Transform: log(A1), log(1 + B1).
3. Orient: A3 and A4 reversed so higher always means more connected.
4. Standardise across the 100 cities and cap at +/-3.
5. **Redundancy:** indicators of one pillar correlated above 0.9 across the
   cities are averaged into one before the pillar mean, so a construct is not
   counted twice. Frequent coverage and transit reach correlate at 0.93
   and are averaged; the transit pillar is then B1 (half) and B2/B3 (half).
6. Pillar score: equal-weight mean, re-standardised to sd 1.
7. Index: equal-weight mean of the streets and transit pillars,
   re-standardised to sd 1.
8. Reference values (`index_reference.csv`) saved, so a single
   neighbourhood can be scored on the same scale (INDEX.md, step 8).

**Robustness:** the ranking is rebuilt under min-max and rank scaling, a
geometric mean of pillars, no cap, no redundancy merge, each indicator
dropped, each pillar alone, the first principal component, and three
measurement alternatives (circuity on connected pairs only, transit at
weekday midday only, reach not standardised), and compared with the
headline by Spearman correlation and rank shifts.

## 6. Central cities and suburbs

**Metros.** Each urban area is assigned to the OMB metropolitan area (CBSA)
holding most of its residents, and to that CBSA's combined area (CSA) where
there is one. The CSA (else the CBSA) is its *metro region*: 80 regions for
the 100 urban areas.

**Central city versus suburb, per tract.** A tract is *central* when its
population centre lies inside one of the cities named in its CBSA's title
(Chicago, Naperville and Elgin for Chicago-Naperville-Elgin; New York,
Newark and Jersey City), else *suburb*. Title cities are OMB's own choice of
the metro's main centres; using them treats twin cores (Minneapolis-St.
Paul, Dallas-Fort Worth) alike. The first-named city is recorded as the
*anchor*.

**Core versus suburban urban areas.** Of the sampled urban areas in one
CBSA, the one with the most central-city residents is the core; any other is
*suburban*. This picks out exactly the seven fragments (Mission Viejo,
Concord--Walnut Creek, Temecula, McKinney--Frisco, Denton--Lewisville,
Phoenix West, Kissimmee) from the data. Each area's *central-city share* is
the share of its residents in central-city tracts.

**Within cities** (`src/location.py`). For each indicator, at the level of
the sampled squares:

    indicator ~ central + city fixed effects,   errors clustered by city

on the 89 cities with at least 3 squares on each side. Gaps are reported raw
and in *index units* (the indicator's between-city standard deviation,
oriented so positive means more connected). Because the between-city
spread of city averages is much narrower than the spread between
neighbourhoods, gaps in these units are large: they say how far apart the
two halves of a city are on the scale that separates whole cities. B2 is
also estimated on every tract, each tract weighted by its share of its
city's residents so every city weighs the same, as with the 20 squares;
agreement of the two estimates checks the sampling.

**Between urban areas** (stage 2). With the fullest controls: adding the
suburban indicator; adding the central-city share; core urban areas only;
and the index interacted with each. The urban-area outcome cannot separate
residents of central cities from suburbanites: no observed VMT exists below
the urban area (modelled tract-level VMT would build in the connectivity it
is regressed on).

## 7. Models (stage 2)

    log(VMT per person) = a + b x connectivity + controls + e

with connectivity either the index or both pillars together, and controls
added in steps: none; log population and log density; plus log median
household income and freeway lane-miles per 1,000; or plus income and the
logistics pillar (which contains freeway lane-miles). A coefficient b means
100 x (exp(b) - 1) percent more VMT per person per standard deviation of
connectivity. CO2 = VMT x 400 g per vehicle-mile (a placeholder value).

**Standard errors.** Urban areas in one metro region share a labour market
and a road system, so their errors are not independent. Errors clustered by
metro region are the headline; HC3 (heteroskedasticity-robust) and errors
clustered by CBSA are reported beside them. Stage 1 slopes against
population use HC3.

## 8. Validation and reproducibility

**Fixed inputs.** One OSM snapshot per state, GTFS feeds downloaded on one
date and read against a fixed reference date, a fixed sampling seed, and a
per-square seed for circuity origins (seed, urban area, square), so a
square's value does not depend on the order of work, on resumes or on
`--only`.

**Resumable steps.** `connectivity.py` and `transit.py` append one row per
square or city as they go. Every row carries a *fingerprint*, a hash of the
config sections the step depends on and the step's method version. On a
rerun, rows with another fingerprint (the method or config changed),
duplicates, failed squares and half-written lines are dropped and
recomputed, so an output never mixes methods. A city's transit rows are
written before its summary row, so a city cut off half-way is redone.
Files are replaced atomically. Changing only the number of workers does
not change the fingerprint.

**Validation** (`src/validate.py`, `outputs/validation.md`): about 70 checks
in nine sections:

- **Inputs and sample:** inputs present; 100 cities with 20 unique
  neighbourhoods each.
- **Streets and transit outputs:** one current-method row per unit; values in
  range; city values equal to the mean of their squares; week values equal
  to the hour-weighted periods; B2 equal to its tracts' weighted mean.
- **Known answers:** grid squares near 4/pi; New York top on transit; the
  transit pillar tracking ACS transit commuting (rank correlation of at
  least 0.6).
- **Index properties:** mean 0 and sd 1; caps respected; every redundant pair
  merged; ranking robust to each choice.
- **Recomputation:** with `--recompute N`, N random squares and one city are
  recomputed from scratch and must match the stored values exactly.

The run stops on a FAIL; WARN lines are listed in the report.

## 9. Limitations

- **Association, not cause.** A cross-section of 100 urban areas cannot
  separate connectivity from what produces it (era of growth, region,
  transit investment following demand). Barrington-Leigh and Millard-Ball
  (2017) use terrain slope as an instrument for street connectivity, and
  vehicle ownership by block group as the outcome; this study has no
  instrument ([LITERATURE.md](LITERATURE.md)).
- **The outcome counts every vehicle where it drives.** HM-72 VMT includes
  trucks and through traffic, so freight hubs and areas astride interstates
  log miles their residents never drive. The logistics control absorbs part
  of it; the suburban-fragment comparison is the most exposed.
- **Seven suburban areas** cannot carry an interaction; those results are
  exploratory.
- **Transit is modelled from schedules.** The frequency-based graph assumes
  random arrival (missing timed transfers) and waits for one route at a time
  (the common-lines problem), so branch-heavy systems are understated.
  Destinations are residents, not jobs. Straight-line catchments ignore
  barriers. A feed missing from the catalogue, broken, or older than three
  years is lost (listed in validation).
- **Streets are the drive network.** Footpaths, which make some cul-de-sacs
  permeable on foot, are not counted; a 2 km square cannot see barriers
  larger than itself.
- **Sampling.** Twenty squares per city leave real noise in a single city's
  street values (about a quarter of the spread of circuity across cities is
  sampling noise; less for the others) and more in a single city's
  central-suburban gap, which rests on as few as 3 squares a side.
- **Central city** follows OMB's title cities, which include some large
  suburbs (Naperville, Elgin) and leave out some old inner suburbs.
- **Emissions** use one placeholder grams-per-mile figure for every city.

## 10. Changes of 26 November 2026 (after an audit of the first run)

The first run (25 November) is archived in `data/archive/2026-11-25_baseline/`;
the report's "What changed" section compares the two.

| Change | Why |
|---|---|
| Circuity routed on the square plus margin; detours capped at 4x; unconnected pairs counted at the cap; geometric mean across squares | Pairs with no route were dropped, so the most fragmented squares scored as well connected (1.12 from 2 of 10 pairs); routes forced inside the square were distorted both ways |
| Circuity origins from a per-square seed | Values depended on the order of work and on resumes |
| Transit over a service week (8 weeks, 117 hours, 8 periods) at a fixed reference date | One Wednesday 10-14 at `date.today()`: a rerun on another day read other timetables, and evenings and weekends were invisible |
| Weeks chosen from actual service (75% of the busiest week) | Some exports claim wide date ranges; their copies were read for weeks with no service |
| Copies of one service published by two feeds kept once | IndyGo was counted twice in Indianapolis (current and stale copy); aggregators repeat operators |
| Feeds over 3 years from the reference date excluded, explicitly | The old code did this implicitly from the run date |
| Route name for de-duplication falls back to the long name, then the route id | A missing short name read as "None" and merged different routes |
| Transit reach standardised for distance | A plain share penalised big cities for having more residents far out (mean band distance rose with population, rho 0.69) |
| B2 and B3 averaged into one before the pillar mean | They now correlate above 0.9: INDEX.md step 5 |
| Errors clustered by metro region; stage 1 slopes robust | Urban areas in one metro are not independent; a few big cities have leverage |
| Central cities and suburbs, metro regions (new) | To test city-versus-suburb differences |
| Resumable outputs with fingerprints, atomic writes, retried failures; validation and recomputation; HTTP retries on 5xx | Interrupted or changed runs could mix methods or leave duplicates; nothing checked outputs |
| `index.csv` no longer duplicates columns from merges | `pct_dvmt_freeway_x/_y` |

## 11. Files

| Step | Script | Main outputs |
|---|---|---|
| Inputs | `fetch_inputs.py` | `data/raw/` |
| Sample | `city_sample.py` | `cities.csv`, `sample_points.csv`, `tracts.csv` |
| Streets | `osm_extract.py`, `connectivity.py` | `point_metrics.csv`, `city_metrics.csv` |
| Transit | `gtfs_fetch.py`, `transit.py` | `transit_cities.csv`, `transit_points.csv`, `transit_tracts.csv`, `gtfs_service_weeks.csv`, `gtfs_feed_copies.csv` |
| Logistics | `logistics.py` | `logistics_cities.csv` |
| Metros | `metro.py` | `metro.csv`, `tract_location.csv` |
| Index | `index.py` | `index.csv`, `index_reference.csv`, `outputs/index_*.csv` |
| Stage 1 | `stage1_scaling.py` | `outputs/stage1_*` |
| Stage 2 | `stage2_carbon.py` | `outputs/stage2_*`, `stage2_data.csv` |
| Central city vs suburbs | `location.py` | `outputs/location_*` |
| Validation | `validate.py` | `outputs/validation.md`, `validation.csv` |
| Profiles | `profiles.py` | `outputs/report/cities/*.md`, `outputs/report/profiles/*.json` |
| Pictures | `render.py` | `outputs/report/atlas/*.png` (section 12) |
| GIS export | `export_gpkg.py` | `outputs/gis/city_connectivity_atlas.gpkg`: the street graphs of section 12 as layers, with each square's node and intersection counts checked against `point_metrics.csv` |
| Website pictures | `tiles.py` | `outputs/tiles/*.webp` and `tiles.json`: the graphs of section 12 drawn without text on a dark ground; captions and place names are data, not drawn |
| Report | `report.py` | `outputs/report/REPORT.md`, `outputs/transit_periods.png` |

`./run_stage1.sh` runs all of it from the state extracts on, resuming and
validating as it goes.

## 12. Pictures of connectivity

`src/render.py` draws what each pillar measures, from the graphs it was
measured on. The pictures add no measure: they show where a score comes
from.

**Street networks.** For each sampled neighbourhood, the drive network of
its 2 km square, from the same extract `connectivity.py` measured (the
500 m margin used for routing is drawn faintly). Every node of the graph is
an intersection or a dead end, coloured by the number of streets meeting
there: dead ends (A3), 3-way, and 4-way or more (A2); how many there are
is A1. A second view colours each street by detour, the graph-distance
version of A4: from each intersection, the shortest-path distance to the
intersections 400-1,200 m away in the square divided by the straight-line
distance, capped at 4x, with an unreachable one counted at 4x, as A4 is.
A4 itself takes random pairs in the square's inner 60%, so the colours
locate a square's circuity rather than reproduce its value.

- `atlas/<slug>-streets.png`: a city's 20 neighbourhoods, best streets
  score first, with each one's A1-A4.
- `atlas/streets-spectrum.png`: six of the 2,000 neighbourhoods, at the
  99th to 1st percentile of the neighbourhood streets score, in both views.

**Transit.** The city's frequency-based graph (section 4.2), rebuilt by
calling `transit.py`'s own code with a hook that hands back what it
computed (the tract travel times and corridor frequencies of each period).
The hook changes no result, and `render.py` checks that the rebuilt graph
gives every published B3 value of the city before drawing. Drawn:

- corridors, from each stop to the next, by departures an hour averaged
  over the service week, with 4 an hour or more (B2's threshold) in black;
- from an origin neighbourhood, every tract by the share of the service
  week (hours, all eight periods) in which it is within 45 minutes door to
  door: walk, wait (half the headway), ride and transfer. B3 counts the
  residents 3-15 km away, the band drawn on the map, and standardises
  them for distance.

- `atlas/<slug>-transit.png`: from a typical central-city and a typical
  suburban neighbourhood (each side's neighbourhood nearest its median
  transit score; the best-served and a typical one where a city has too
  few on one side).
- `atlas/transit-spectrum.png`: six neighbourhoods from the 99th to the
  20th percentile of the neighbourhood transit score, each map 34 km
  across.

The urban-area outline is the 2020 Census urban area, and the central
cities are the title cities of section 6. Tracts are drawn at their
population centres.
