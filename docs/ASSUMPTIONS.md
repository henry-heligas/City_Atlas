# Assumptions register

Every number and structural choice that is not estimated from data, where
it lives, why it has that value, and how much to trust it.

| Label | Meaning |
|---|---|
| **Data** | Computed from data we hold; reproducible with the scripts here |
| **Sourced** | Taken from a published source (cited) |
| **Judgement** | A reasoned choice with no direct source; the reasoning is given |
| **Placeholder** | A rough guess to be replaced; flagged `PLACEHOLDER` in `config/config.yaml` |

Unless a file is named, values live in `config/config.yaml`.

## Sample

| Assumption | Value | Status | Reasoning |
|---|---|---|---|
| Unit of analysis | 2020 Census urban area | Judgement | Delineated the same way everywhere, from housing density; city limits are not (STUDY_DESIGN.md, stage 1). |
| Frame | Urban areas of 50,000+ in the 50 states and DC with an FHWA HM-72 row: 444 of 498 | Data | 50,000 is the old urbanized-area threshold and FHWA's. The 54 without HM-72 rows are absent from that table, not misnamed: every HM-72 name matches a Census name exactly (checked). Territories excluded. |
| Sample | The 100 largest in the frame (415,000+ people) | Judgement | Chosen 25 November 2026 over a size-stratified draw: familiar cities with transit to measure. Seven are suburban fragments of bigger metros, kept (confirmed 25 November 2026; STUDY_DESIGN.md). |
| Neighbourhoods per city | 20 tracts, drawn in proportion to 2020 population, seed 20261125 | Judgement | The mean over a city's squares is then the population-weighted mean. |
| Neighbourhood size | 2 km x 2 km around the tract's population centre | Judgement | Big enough for circuity pairs up to 1.2 km, small enough to stay one neighbourhood. Areas are gross: water and parks in the square lower intersection density. |

## Network and metrics

| Assumption | Value | Status | Reasoning |
|---|---|---|---|
| Network | OSMnx `drive`: public drivable streets, no service roads | Judgement | The most evenly mapped layer (TIGER import). One-way streets are kept directed for the graph but treated as two-way for circuity, which measures layout, not traffic rules. |
| OSM data | Geofabrik state extracts, one snapshot each | Data | Dates in `data/processed/osm_snapshots.csv`. The live Overpass API took about 150 s a query and refused many when tested (25 November 2026); `network.source: overpass` still works. |
| State lines | Each square is read from every state named in its city's name, merged | Judgement | A square in a single-state city whose margin crosses into another state loses the streets beyond the line (Geofabrik extracts stop near it). Rare; not corrected. |
| Edge margin | 500 m around each square | Sourced (OSMnx) | The margin OSMnx's own `graph_from_polygon` uses, so nodes on the square's edge keep their true street count. Ways leaving the margin are cut at it. |
| Intersection consolidation | 10 m buffer: nodes up to 20 m apart merge | Judgement | Joins the two carriageways of a divided road and slip lanes into one intersection; Boeing's indicators use the same order of tolerance. (OSMnx buffers each node by the tolerance, so it is 20 m between nodes; corrected 26 November 2026.) |
| Circuity pairs | 40 origins from each square's own seed, destinations 400-1,200 m away, both within the inner 60% of the square; routes on the square plus its 500 m margin | Judgement | Keeps origins and destinations away from the cut edge and lets routes leave the square, so missing streets neither inflate nor hide detours. Ratio of sums, so longer pairs weigh more. Per-square seeds make a value independent of the order of work. |
| Circuity cap | Each pair's detour capped at 4x; a pair with no route counts at 4x | Judgement | Leaving the 3 km area and coming back is at least a 2.5x (1,200 m pair) to 5.5x (400 m pair) detour, so 4 sits inside that range. Without it the most fragmented squares scored as well connected (26 November 2026). Uncapped, connected-only circuity is a robustness variant. |
| Circuity across squares | Geometric mean | Judgement | Circuity is a ratio of at least 1 with a long right tail; a few extreme squares dominated the arithmetic mean. |
| Index | Seven indicators, two pillars, z-scores capped at ±3, equal weights; indicators of a pillar correlated above 0.9 averaged into one first (B2 and B3, r = 0.93) | Judgement | Every step and its reasoning in INDEX.md; the ranking's sensitivity to each choice in `outputs/index_robustness.csv`. |

## Transit

| Assumption | Value | Status | Reasoning |
|---|---|---|---|
| Broken feeds | Three catalogue copies are not GTFS (an empty file or a web page): Rio Metro (Albuquerque's Rail Runner), Rabbit Transit (York and Harrisburg), Williamsburg Area Transit. Three have an empty table: Miller Transportation (intercity coaches, Ohio), Chapman University and Columbia University shuttles. NCTD (north San Diego County) could not be downloaded | Data | Logged as failed and skipped, and listed by validation; all are minor in their cities except the Rail Runner and NCTD. |
| Feeds | Mobility Database, active and inactive (not deprecated), bounding box overlapping the urban area and at most 100x its size | Judgement | "Inactive" keeps MARTA, Milwaukee and Memphis, which the catalogue stopped tracking. 100x drops national carriers (Amtrak, Flixbus, Megabus at 150-400x) and keeps regional ones (Denver RTD is 20x). The selection and the dropped pairs are in `data/processed/gtfs_feeds*.csv`. |
| Reference date | 25 November 2026 (the download date), fixed in the config | Judgement | A rerun on another day reads the same timetables (before 26 November 2026 the date was the day the script ran). |
| Service weeks | Each feed over its 8 full-service weeks nearest the reference date; a full-service week has 75%+ of the trips of the feed's busiest week; trips weighted by the days they run | Judgement | A typical stretch of service, holidays and day-specific trips in proportion. Chosen from the trips a feed actually runs, since some exports claim wide date ranges with no service in them. Weeks per feed: `data/processed/gtfs_service_weeks.csv`. |
| Feed age | A feed whose nearest weeks are over 1,095 days from the reference date is not used | Judgement | Old copies of discontinued services; 92 small feed-city pairs (shuttles, circulators). Old copies of inactive feeds within 3 years may still describe an older timetable. |
| Periods | Weekdays 06-09, 09-15, 15-19, 19-23; Saturdays and Sundays 07-19, 19-23 (117 hours); averaged by hours a week | Judgement | The whole service day and week, not one window: evening and weekend service differ more between cities than midday. Weekday midday alone is a robustness variant. |
| Copies of one service | Stops within 15 m are one place; two feeds sharing 20%+ of the smaller one's (place, route name, mode) combinations are copies, each shared combination kept from the copy nearest the reference date | Judgement | Aggregators republish operators, and the catalogue holds stale copies (IndyGo twice). 42 feed pairs in 22 cities: `data/processed/gtfs_feed_copies.csv`. |
| Frequent | 4+ departures an hour, on average over a period, from a stop towards one next stop, all routes combined | Sourced (threshold) / Judgement (counting) | The usual "frequent network" threshold of every 15 minutes. Counted per shared stretch, not per route: per route left Pittsburgh's branch network at 2% coverage (changed 25 November 2026 after a check of implausible transit scores. The first stage 2 run, with the per-route count, had already been seen: index -5.9% VMT per standard deviation with all controls, 95% CI -8.6 to -3.0). |
| Schedules not read | `frequencies.txt` (trips given as "every N minutes") is ignored | Judgement | Among the selected feeds only shuttles, ferries and airport people movers use it (checked). |
| Sampling noise | 20 squares a city | Data | The draw matches each city's population distribution overall (KS tests on latitude, longitude and distance from centre, p 0.08-0.93), but a single city can be unlucky. Dallas's 20 include 7 in the Garland-Wylie corner and none in central Dallas. |
| Catchments | 400 m bus, 800 m rail and ferry, straight line | Judgement | The common planning rule of thumb. |
| Walking | 80 m/min on the straight line x 1.3 | Judgement | About 4.8 km/h with a typical detour factor. |
| Waiting | Half the route's headway at the stop | Judgement | Random arrival, the standard frequency-based assumption. It misses timed transfers and overstates waits on infrequent routes people time their arrival for. |
| Reach | Residents 3-15 km away reached within 45 min | Judgement | From 3 km walking alone takes 49 min, so only transit counts. Residents rather than jobs as destinations. |
| Reach standardisation | Share reached in rings 3-5, 5-7, 7-10, 10-15 km, averaged with fixed weights (each ring's share of band residents over all 2,000 neighbourhoods: 0.12, 0.15, 0.26, 0.48) | Judgement | The band alone did not make reach independent of size: big cities have more band residents far out (rho 0.69 with population). Direct standardisation, as for age in mortality rates. The plain share is a robustness variant. |

## Carbon

| Assumption | Value | Status | Reasoning |
|---|---|---|---|
| Tailpipe CO2 per vehicle-mile | 400 g | Sourced | EPA, "Greenhouse Gas Emissions from a Typical Passenger Vehicle": "about 400 grams" a mile (epa.gov/greenvehicles/greenhouse-gas-emissions-typical-passenger-vehicle, checked 29 November 2026). Excludes upstream fuel and vehicle manufacture. |
| VMT per person | FHWA HM-72, 2024 | Sourced | Observed (HPMS counts), on 2020 urban areas. All vehicles, including trucks: a known overstatement of personal travel, roughly uniform across cities. |
| Controls | Log population, log density (HM-72), log median household income (ACS 2019-23 5-year, urban-area rows), freeway lane-miles per 1,000 residents (HM-72) | Judgement | Size and density first, as the obvious confounders. Freeway supply may partly be a mediator, so models are shown with and without it. |
| Standard errors | Clustered by metro region (CSA, else CBSA; 80 regions); HC3 and CBSA clusters beside them | Judgement | Urban areas in one metro share a labour market and roads (McKinney--Frisco and Dallas), so their errors are not independent. |
| Commute shares | ACS B08301 transit, walk and bicycle shares | Data | A check on the transit pillar only, never a control: they are behaviour, like the outcome. |

## Logistics (pillar C)

| Assumption | Value | Status | Reasoning |
|---|---|---|---|
| Freight industries | NAICS 484 truck transportation, 492 couriers and messengers, 493 warehousing and storage | Judgement | The core of goods movement by road. Couriers added to the proposal so that FedEx (Memphis) and UPS (Louisville) hubs count. CBP leaves out railroads and the self-employed. |
| Freight jobs | County Business Patterns 2023, county totals; counties with no listed establishment count as zero | Data | Employment is published for every county (with noise flags, not suppressed). |
| County to city | A county's jobs shared among urban areas by the share of its 2020 population living in each (tract population centres) | Judgement | Standard apportionment. Places fringe warehouses in the city in proportion to residents, not by location. |
| Connecticut | 2020 tracts placed in the 2023 planning regions CBP reports by, by where each tract's population centre falls | Data | CBP switched from Connecticut's counties to its planning regions in 2022. |
| Intermodal terminals | BTS NTAD Intermodal Freight Facilities Rail TOFC/COFC, downloaded 25 November 2026 (241 terminals) | Sourced | The federal list of rail-truck transfer terminals. It records location, not size. |
| Intermodal access | Population-weighted straight-line km to the nearest terminal, logged | Judgement | Most cities have no terminal, so a count is mostly zeros. The log and the ±3 cap contain Honolulu (3,900 km). |
| Freeway share of VMT | Diagnostic only, not in the pillar | Judgement | A share of the stage 2 outcome itself, so a bad control. |

## Metros, central cities and suburbs

| Assumption | Value | Status | Reasoning |
|---|---|---|---|
| Metro | The OMB 2023 CBSA holding most of the urban area's residents; its CSA where there is one (the metro region) | Data | OMB's delineation is the standard definition of a metro's commuting extent. |
| Central city | A tract whose population centre lies in a city named in its CBSA's title (up to three, e.g. Chicago, Naperville, Elgin) | Judgement | OMB's own choice of the metro's main centres; treats twin cores alike. Includes some big suburbs (Naperville) and leaves out some old inner suburbs (Cambridge is in, Somerville is not). |
| Core and suburban urban areas | Of the sampled urban areas in one CBSA, the one with the most central-city residents is the core; the others are suburban | Judgement | Picks out the seven known fragments from the data. A rule based on the first-named city failed where OMB names a newer city first (North Port before Sarasota). |
| Minimum squares a side | 3 central and 3 suburban squares for a city's own gap and for the pooled within-city estimate | Judgement | 89 cities qualify; below 3 a city's gap is mostly noise. |
