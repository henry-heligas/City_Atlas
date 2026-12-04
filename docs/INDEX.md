# The connectivity index

**What it measures:** how directly a resident can reach other places without
a car-dependent detour. That means the street network they walk and drive
on, and the transit service they can use. It is one number per city, built
from seven indicators in two pillars. A third pillar, logistics, is
scored the same way but kept separate (see the end of this document).

| Pillar | Indicator | Measured on | More connected when |
|---|---|---|---|
| **A. Streets** | A1 Intersection density | 20 neighbourhood squares | higher |
| | A2 Share of 4-way intersections | 20 neighbourhood squares | higher |
| | A3 Share of dead ends | 20 neighbourhood squares | lower |
| | A4 Route circuity | 20 neighbourhood squares | lower |
| **B. Transit** | B1 Service intensity | 20 neighbourhood squares | higher |
| | B2 Frequent-transit coverage | every tract in the city | higher |
| | B3 Transit reach | from the 20 squares to every tract | higher |

The construction follows the steps of the OECD/JRC *Handbook on
Constructing Composite Indicators* (2008): framework, selection,
normalisation, weighting, aggregation, robustness. Settings are in
`config/config.yaml` under `index` and `transit`; the code is
`src/index.py`.

---

## Where the numbers come from

**Neighbourhoods.** In each of the 100 cities (the largest 2020 urban
areas), 20 census tracts are drawn with probability proportional to
population. Each gets a 2 km x 2 km square centred on its population
centre. A plain average over a city's 20 squares is therefore a
population-weighted average: the city as its typical resident experiences
it, not as its average acre looks.

**Tracts.** B2 and B3 use every tract in the city (43,190 across the 100),
weighted by population. A tract's population centre stands in for where its
residents live.

---

## Pillar A: Streets

From OpenStreetMap's public drivable streets (the OSMnx `drive` network),
one dated snapshot per state. Each square is built with a 500 m margin, so
an intersection on the square's edge keeps its true number of streets.

### A1. Intersection density

*Consolidated intersections per km² of the square.* An intersection is a
node where three or more streets meet. Each node is buffered by 10 m and
nodes whose buffers overlap (up to 20 m apart) are merged, so a divided road
crossing a street counts once, not four times.

- **Why:** more intersections mean shorter blocks and more choice of route.
  It is the street-form variable most consistently tied to less driving in
  the literature (Ewing & Cervero 2010).
- **Transform:** natural log. Densities are skewed: Manhattan is several
  times the median.
- **Weakness:** the area is gross, so water and large parks inside a square
  lower its density. Footpaths are not counted.

### A2. Share of 4-way intersections

*Nodes with four or more streets, as a share of all nodes (dead ends
included).*

- **Why:** the signature of a grid. A 4-way junction connects in every
  direction; a T-junction makes some trips turn and backtrack.
- **Weakness:** it overlaps with A3. Both describe how many streets each node
  has. If they correlate above 0.9 across the 100 cities, they will be
  merged into one (step 5 below).

### A3. Share of dead ends (sign reversed)

*Nodes with one street, as a share of all nodes.*

- **Why:** the signature of cul-de-sac subdivisions, where a house 200 m
  from a shop can be 2 km away by road.
- **Weakness:** some dead ends have a footpath link onward that the drive
  network does not show.

### A4. Route circuity (sign reversed)

*Network distance divided by straight-line distance, over pairs of
intersections 400-1,200 m apart.* 40 origins per square (drawn from the
square's own seed), every destination in that distance band, both ends in
the inner 60% of the square. Routes run on the square **plus its 500 m
margin**, so a path is not cut off at the square's edge. Each pair's network
distance is **capped at 4 x its straight line**, and a pair with **no route**
inside that area counts at the cap (leaving a 3 km area and coming back is
at least a 2.5x to 5.5x detour). Summed over pairs, then divided: total
network metres over total straight-line metres. A perfect grid gives about
1.27, a straight road 1.0, and cul-de-sac suburbs 1.6 to 2.5. City value:
the **geometric mean** of the 20 squares, since a few extreme squares
dominated the arithmetic mean. One-way restrictions are ignored, so this
measures layout, not traffic rules.

*Changed 26 November 2026:* pairs with no route used to be dropped, so the
most fragmented squares scored as well connected (one scored 1.12 on the 2
of its 10 pairs that connected), and routes were confined to the square.
The old version is a robustness variant.

*Squares with no pairs:* in 12 of the 2,000 squares, no origin has a
destination in the 400-1,200 m band. So circuity is not measured there, and
the city's value averages its other squares. Those squares get no streets
score of their own, rather than an imputed value.

- **Why:** the only street indicator that sees *barriers*. A1-A3 look at
  each node on its own; a freeway, river or rail yard that cuts the grid
  leaves them unchanged but forces long detours, which A4 picks up.
- **Weakness:** a 2 km square cannot see barriers larger than itself.

**Measured but not in the index:** streets per node, link-node ratio and
meshedness repeat the degree information in A2 and A3. Orientation entropy
measures *order*, not connectivity: a perfect grid has *low* entropy, and
an organic, well-connected old town has high entropy.

---

## Pillar B: Transit

From the published schedules (GTFS) of every feed serving the city, over a
**service week**. Feeds are matched from the Mobility Database catalogue
(`src/gtfs_fetch.py`). Each feed is read over the **8 full-service weeks** of
its own calendar nearest the fixed reference date (25 November 2026), and
each trip is weighted by how often it runs on weekdays, Saturdays and
Sundays in those weeks; feeds no longer updated are read for their last
such weeks, unless those are over 3 years old. Every indicator is measured
in **eight periods** (weekdays 06-09, 09-15, 15-19, 19-23; Saturdays and
Sundays 07-19, 19-23; 117 hours) and averaged, weighted by the hours each
covers in a week. A service published by two feeds (an operator and an
aggregator, or a current and a stale copy) is counted once
([METHODOLOGY.md](METHODOLOGY.md), 4.2).

*Changed 26 November 2026:* before, one Wednesday at 10:00-14:00, chosen
relative to the day the script ran. Weekday midday alone is a robustness
variant.

### B1. Service intensity

*Scheduled departures per hour per km² from stops inside the square.* A
departure at the same place (stops within 15 m), at the same time, on the
same route name, is counted once even if two feeds publish it (regional
aggregators repeat local operators).

- **Why:** how much transit runs where people live.
- **Transform:** log(1 + x). Many suburban squares have zero, and the dense
  cores have thousands.
- **Weakness:** a bus and a 10-car train count the same. Capacity is not
  measured.

### B2. Frequent-transit coverage

*Share of the city's residents whose tract is within 400 m of a bus stop, or
800 m of a rail or ferry stop, with a departure at least every 15 minutes
(4+ an hour, on average over the period) towards the same next stop.*
Averaged over the periods, it is the share of resident-hours with frequent
service within walking distance.

- **Why:** frequency is what makes transit usable without a timetable.
  Fifteen minutes is the usual threshold for a "frequent network".
- **Shared stretches count together.** Frequency is counted per stop and
  next stop, all routes combined, so branches that share a street add up.
  Counting per route instead left Pittsburgh at 2%: its 61A-D and 71A-D
  each run every 16-18 minutes but together give 14 buses an hour on Forbes
  Avenue. Bus and rail are counted apart, since they have different
  catchments.
- **Weakness:** a downtown stop where many hourly routes share one block
  counts as frequent, though each destination beyond it is not. A tract's
  population centre is a coarse proxy for where people live in large
  suburban tracts.

### B3. Transit reach

*Of the residents living 3-15 km (straight line) from a neighbourhood, the
share it can reach door to door by transit within 45 minutes.* Averaged over
the city's 20 neighbourhoods. The trip is:

- walk up to 800 m to a stop, at 80 m/min with a 1.3 detour factor on the
  straight line;
- wait half the route's headway at that stop;
- ride the scheduled times;
- transfer by walking up to 400 m and waiting again;
- walk from the last stop.

This runs on a frequency-based graph:

- **Nodes:** stops, plus one node per route at each stop.
- **Board edges** (stop to route): weighted by half the headway.
- **Ride edges** (route-stop to the next): the median scheduled minutes.
- **Alight edges** (route to stop): free.
- **Walk edges:** between stops.

Shortest paths come from Dijkstra's algorithm on the sparse graph.

- **Why:** the network-level transit indicator, the transit counterpart of
  A4. B1 and B2 say whether service is nearby. B3 says whether it goes
  anywhere useful quickly, which takes transfers, speed and network shape
  into account.
- **Why 3-15 km and a share:** a count of people reachable would grow with
  the city, and a share of the whole city would shrink with it. From 3 km,
  walking alone takes 49 minutes, so only transit can qualify.
- **Standardised for distance.** A fixed band is not enough on its own: in
  big cities more of the band's residents live far out (the mean distance
  rises with population, rho 0.69), and far destinations are harder to
  reach, so a plain share penalised big cities for their shape. The share
  reached is therefore taken in four rings (3-5, 5-7, 7-10, 10-15 km) and
  the rings are averaged with fixed weights: each ring's share of band
  residents pooled over all 2,000 neighbourhoods. The plain share is kept as
  `transit_reach_raw` (added 26 November 2026).
- **Weakness:** the frequency-based graph assumes random arrival, so it
  misses timed transfers. It also waits for one route at a time: where
  several routes run to the same place, the real wait is for whichever
  comes first (the "common lines" problem). Branch-heavy systems such as
  Pittsburgh's are therefore understated. The destinations are residents,
  not jobs (jobs, from LEHD, are the conventional choice and a later
  upgrade).

**Diagnostic, not in the index:** `transit_speed_kmh`, the
population-weighted median door-to-door speed (straight-line km/h) to the
same tracts, with unreachable ones counted as zero.

---

## How the seven become one number

1. **City value.** Average each indicator over the city's 20 squares, which
   is population-weighted because the squares were drawn by population
   (circuity: the geometric mean). B2 is already a population-weighted share
   of all tracts.

2. **Transform** the two skewed counts: log(A1), log(1 + B1).

3. **Orient.** Multiply by the sign, +1 or -1, so that higher always means
   more connected. A3 and A4 are reversed.

4. **Standardise and cap.** Convert each indicator to a z-score across the
   100 cities: subtract the mean, divide by the standard deviation. Cap at
   ±3, so New York cannot stretch the scale for everyone else.
   z = clip( sign x (x - mean) / sd, -3, +3 )

5. **Check for redundancy.** If two indicators of a pillar correlate above
   0.9 across the cities, they measure one thing twice, which would double
   its weight, so `src/index.py` averages them into one before step 6
   (`index.merge_redundant`). A2 and A3 were the expected pair (they
   correlate at about -0.66); since 26 November 2026 **B2 and B3 (0.93)** are
   the pair, so the transit pillar is B1 (half) and the average of B2 and B3
   (half). Keeping them separate is a robustness variant.

6. **Pillar scores.** Within each pillar, take the plain mean of its
   indicators' z-scores (equal weights). Then re-standardise each pillar to a
   standard deviation of 1. Averaging correlated indicators shrinks the
   spread by different amounts in each pillar, and without this step "equal
   weights" between pillars would not be equal in effect.

7. **Index.** Average the two pillars with equal weight, and re-scale the
   result to a standard deviation of 1 (two pillars that are not perfectly
   correlated average to a narrower spread):
   Index = z( 0.5 x Streets + 0.5 x Transit ).
   0 is the average of the 100 cities, +1 is one standard deviation above
   it, and each city also gets a rank from 1 to 100.

8. **Freeze the yardstick.** The mean and standard deviation used for each
   indicator are saved (`data/processed/index_reference.csv`). Any other
   neighbourhood, such as a proposed development site, can be scored
   against them without re-standardising, so it sits on the same scale as
   the cities. Its percentile among all 2,000 neighbourhoods is the fairer
   comparison, since a single neighbourhood varies more than a city average
   does.

**Missing data.** A city is only scored if every indicator is present. One
with no usable transit feed gets no index rather than an imputed zero,
because a gap in the catalogue is not the same as having no transit.

### Why equal weights

There is no defensible basis for weighting streets over transit, or one
street measure over another. Equal weights are the transparent default.
One thing must **not** be done: choosing weights to best predict stage 2's
VMT, then testing the index against VMT. That builds the result into the
measure.

### Robustness: does the ranking depend on these choices?

`outputs/index_robustness.csv` recomputes the index under each alternative
and reports the Spearman correlation with the headline ranking, the median
and largest rank change, and the city that moves most:

- min-max scaling (0-1) or rank scaling instead of z-scores;
- a geometric instead of arithmetic mean of the pillars. This is less
  forgiving: a city strong on streets but with almost no transit cannot
  fully compensate. It is arguably the better model for carbon, because
  transit needs walkable streets to work;
- no outlier cap;
- each indicator dropped in turn, and each pillar alone;
- weights from the first principal component of all seven (data-driven
  weights, for comparison only);
- the redundant pair kept separate;
- the measurement choices of 26 November 2026 undone: circuity on connected
  pairs only (arithmetic mean), transit at weekday midday only, transit
  reach as a plain share.

A ranking that holds (Spearman above about 0.9) under all of these is
robust. Where it does not, the doc should say which choice drives it.

### What we expected, and what we found

Expected: streets probably do not rise with city size, because layout
follows the era an area was built in; transit almost certainly does, so
the index would rise with population mostly through transit.

Found (26 November 2026; numbers in `outputs/report/REPORT.md`): the index
and the transit pillar rise clearly with size. The streets pillar rises too,
but weakly (rank correlation about 0.2): intersection density rises with
size (rank correlation about 0.3), the share of four-way intersections a
little (a robust slope, but a rank correlation that is not significant),
and dead ends and circuity show no clear trend. In stage 2 the transit
pillar carries the association with VMT once size and density are
controlled; the streets pillar does not.

---

## Pillar C: Logistics (beside the index, not in it)

**Built 25 November 2026** (`src/logistics.py`). It is scored exactly like
pillars A and B: oriented, z-scored across the 100 cities, capped at ±3,
averaged with equal weights and re-standardised. It is reported as its own
score, `pillar_logistics` in `index.csv`, and takes no part in the
connectivity index. Higher means more freight activity per resident.

Why it is kept separate:

1. **It measures goods movement, not resident access.** Freight
   infrastructure (freeways, rail yards, warehouse districts) is often what
   *breaks* the street grid. Folding it in would reward a city for the thing
   that lowers its Streets pillar.
2. **Stage 2 needs it as a control.** FHWA's VMT per person counts every
   vehicle, trucks included. A freight hub (Memphis, Louisville, the Inland
   Empire) logs truck miles that say nothing about how residents travel.

| Indicator | Definition | Source | Transform | Sign |
|---|---|---|---|---|
| C1 Freight jobs | Employees in truck transportation (NAICS 484), couriers and messengers (492), and warehousing and storage (493), per 1,000 residents | Census County Business Patterns 2023. A county's jobs are shared among urban areas by the share of its 2020 population living in each | log | + |
| C2 Freeway capacity | Freeway lane-miles per 1,000 residents | FHWA HM-72 (2024) | none | + |
| C3 Intermodal access | Population-weighted straight-line distance from the city's tracts to the nearest rail-truck intermodal terminal | BTS National Transportation Atlas Database, Intermodal Freight Facilities Rail TOFC/COFC (241 terminals) | log | - |

**Changed from the proposal:**

- **Couriers (NAICS 492) added to C1.** FedEx's Memphis hub and UPS's
  Louisville Worldport are courier operations; trucking and warehousing
  alone would miss the two largest air-freight hubs in the country.
- **Freeway share of VMT dropped from the pillar.** It is the share of the
  stage 2 outcome driven on freeways. As a control it would absorb part of
  any connectivity effect (fewer local-street miles raise the freeway
  share), so it is kept as a diagnostic (`pct_dvmt_freeway`) only.
- **Intermodal access as a distance, not a count.** Most cities have no
  terminal, so a count per resident is mostly zeros. A distance ranks every
  city, and the log keeps Honolulu (3,900 km from a rail terminal) from
  dominating; the ±3 cap does the rest.

**Weaknesses.** County Business Patterns counts jobs where they are, and
sharing a county's jobs by population puts warehouses on the urban fringe
into the city in proportion to its residents. CBP leaves out railroads and
the self-employed (many owner-operator truckers). A terminal's distance says
nothing about its size: Chicago's many terminals count the same as one.
Spread across 8.6 million people, Chicago's freight is only moderately
intense per resident (pillar score +0.10).

**What it shows.** Logistics does not rise or fall with city size (ρ 0.00
against population) and correlates only weakly with the index (-0.15). The
top five are Harrisburg, Nashville, Kansas City, Louisville and Memphis.
