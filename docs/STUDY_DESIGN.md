# Study design

A deliberately simple study with two questions:

1. **How connected are American cities, and does that depend on their size?**
2. **Do better-connected cities emit less carbon from travel per person?**

Both stages are cross-sectional (100 cities).

---

## Prior work this leans on

Stage 2 is close to published work, so treat it as a replication with a new
sample. Stage 1's test of street layout against city size is not. No
published study was found that relates the 4-way share, the dead-end share
or route circuity to population. The published methods also give the study
its credibility.
The full literature review, covering similar tools and the evidence behind
each step, is [LITERATURE.md](LITERATURE.md). The four sources below were
checked against the papers on 29 November 2026, and three claims were
corrected. The original list had been written from memory.

- **Street-network measures for US cities:** G. Boeing, *A multi-scale
  analysis of 27,000 urban street networks: Every US city, town, urbanized
  area, and Zillow neighborhood*, Environment and Planning B 47(4):590-608
  (2020), doi:10.1177/2399808318784595. Also *Street network models and
  indicators for every urban area in the world*, Geographical Analysis
  54(3):519-535 (2022), doi:10.1111/gean.12281. OSMnx, used here, is his
  library. Intersection density, the 4-way share, the dead-end share and the
  10 m merge radius follow his definitions. Route circuity does not: his
  published circuity is measured street by street, while A4 measures whole
  routes, and here intersections are merged by distance rather than along
  the network. The 2022 paper finds that
  an urban area's intersection count scales with population at an exponent
  of 0.95 and its street length at 0.90.
- **Connectivity and car use:** C. Barrington-Leigh and A. Millard-Ball,
  *More connected urban roads reduce US GHG emissions*, Environmental
  Research Letters 12(4):044008 (2017), doi:10.1088/1748-9326/aa59ba. This
  is stage 2's question, asked with a stronger design. It uses census block
  groups, with terrain slope as an instrument for connectivity, and its
  outcome is vehicles per household, a proxy for driving. The elasticity is
  -0.15 with respect to the share of intersections with four or more ways.
  *(Corrected: the earlier note said street age was the instrument.)* Their
  *Global trends toward urban street-network sprawl*, PNAS 117(4):1941-1950
  (2020), dates streets by age and describes trends. It estimates no effect
  on driving.
- **Size of the effect:** R. Ewing and R. Cervero, *Travel and the built
  environment: a meta-analysis*, JAPA 76(3):265-294 (2010),
  doi:10.1080/01944361003766766. VMT elasticities with respect to
  intersection density and to the share of 4-way intersections are each
  -0.12 *(corrected from "around -0.1")*. Job access by car (-0.20) and
  distance to downtown (-0.22) matter more. The paper reports no
  significance tests. It also left out city- and metro-level studies, which
  is stage 2's design; such studies find larger effects.
- **Infrastructure and city size:** Bettencourt et al., *Growth, innovation,
  scaling, and the pace of life in cities*, PNAS 104(17):7301-7306 (2007),
  doi:10.1073/pnas.0610172104. Road surface falls per person as cities grow.
  The exponent is 0.83 *(corrected from "about 0.85")*, estimated on 29
  German cities. For US metros, Bettencourt (Science, 2013) gives 0.85 for
  lane-miles. This scaling is why stage 1 uses only per-area and per-node
  measures (below).

**Closest precedents:** these are compared in LITERATURE.md, section 1.
- Brookings' *Missed Opportunity* (2011): transit in the 100 largest metros, city vs suburb, Monday rush hour only.
- EPA's Smart Location Database and National Walkability Index: 2018 streets and 2020 timetables.
- The University of Minnesota's Access Across America: weekday 7-9 am.
- ITDP's Atlas of Sustainable City Transport.
- Barrington-Leigh & Millard-Ball's street-network disconnectedness index (SNDi).

**What this study adds:** the review in LITERATURE.md found no published
tool that does all of the following:
1. one score joining street layout with door-to-door transit reach;
2. transit reach over a full service week, not a rush-hour window;
3. reach between residents, standardised by distance ring;
4. neighbourhood squares placed where people live;
5. central cities compared with suburbs on both pillars, on current open
   data.

---

## Stage 1: connectivity and city size

**Unit: the 2020 Census urban area, not the city.** City limits are
political and wildly inconsistent. Jacksonville's include farmland, while
Boston's stop at the first ring of suburbs. Urban areas are drawn the same
way everywhere, from housing density, so a 60,000-person area and New
York are measured on the same terms. "Chicago" here means Chicago, IL--IN:
the 8.7 million people in the continuous built-up area.

**Sample: the 100 largest urban areas** in the 50 states and DC, from New
York (19.4 million) to Stockton (415,000). Familiar names, and the cities
with enough transit for the transit pillar to vary. The 2020 delineation
split some suburbs into their own urban areas, so seven of the 100 are
suburban fragments of bigger metros (Mission Viejo, Concord--Walnut Creek,
Temecula, McKinney--Frisco, Denton--Lewisville, Phoenix West, Kissimmee).
They are kept (confirmed 25 November 2026): they are real urban areas, and
they bring the newer suburban form the study needs. The population range is narrower than a
size-stratified sample (one and a half orders of magnitude, against
two and a half), which weakens stage 1's test of size. A stratified sample
is still available (`sample.method: stratified`).

**Where in each city: up to 20 neighbourhoods, drawn in proportion to
population.** Each is a 2 km x 2 km square centred on a 2020 census tract's
population centre. Because tracts are drawn in proportion to population, a
plain mean over a city's squares is a population-weighted mean: the street
network the typical resident lives on. An area average would be dominated
by the thinly settled fringe. Fixed-size squares also keep the measures
comparable between a small city and a large one.

**Network: OpenStreetMap public drivable streets** (OSMnx `drive`), the most
evenly mapped layer across US cities. Footpaths, which would make a `walk`
network, are mapped far more completely in some cities than others. The
streets come from one dated Geofabrik snapshot per state
(`data/processed/osm_snapshots.csv`), so a rerun gives the same answer.

**Metrics: all per area, per node or shares (intensive), never totals.**
Totals such as edge count or mean path length grow with network size by
construction, and would correlate with population for no interesting
reason.

**The connectivity index** combines seven indicators in two pillars,
streets (A1-A4) and transit (B1-B3), with a logistics pillar proposed and
kept separate. Every indicator, and how they are combined, is in
[INDEX.md](INDEX.md).

**What to expect:** there is no strong reason for *street* connectivity
to rise with size. Street layout tracks the era a neighbourhood was built in (grids
before about 1950, cul-de-sacs after) and its region more than city size.
A flat line is still a useful finding: it means connectivity is a design
choice, not something cities get by growing. That is the premise of stage 2. Transit, by contrast, almost certainly
rises with size, so stage 1 reports the index and each pillar separately.

## Stage 2: connectivity and carbon per person

**Outcome: daily vehicle-miles per person (FHWA Highway Statistics 2024,
table HM-72), converted to CO2.** It is observed, from traffic counts on
the road system (HPMS), and published for every urban area in the frame on
the 2020 boundaries. CO2 per person per day = VMT per capita x grams per
vehicle-mile (`emissions` in the config).

**Why not per trip:** trip-level data (NHTS) identifies only the largest
metropolitan areas in its public file, so it cannot cover 100 cities of
all sizes. (To check: the 2017 public file is thought to name only metros
of a million or more.) Per-person daily VMT is the per-person metric that
covers them all. Per trip can come later for the large-city subsample.
"Induced trips" cannot be seen in a cross-section at all. They need a
before/after change in supply.

**Avoid modelled outcomes.** CNT's H+T index and the DOE's LATCH data give
household VMT and transport CO2 for every block group, but they are
*predicted* from built-environment variables that include street
connectivity. Regressing them on connectivity would recover the model's
own assumptions.

**Model** (`src/stage2_carbon.py`): log(VMT per person) on the index, and
separately on both pillars together, with controls added in steps:

1. none;
2. log population and log density (HM-72);
3. also log median household income (ACS 2019-23) and freeway lane-miles
   per 1,000 residents (HM-72);
4. as 3, with the logistics pillar (INDEX.md, pillar C) in place of freeway
   lane-miles, which it contains. FHWA's VMT counts trucks, so a freight hub
   logs miles its residents never drive.

Freeway supply is partly a product of the same planning that shapes
connectivity, so steps 3 and 4 may over-control; all are reported. Errors are
clustered by metro region (the CSA, else the CBSA: 80 regions), since urban
areas in one metro share a labour market and a road system and are not
independent; HC3 errors (for unequal variance across cities of very different
size) and CBSA clusters are reported beside them.

**City versus suburbs** (added 26 November 2026; [METHODOLOGY.md](METHODOLOGY.md),
section 6). Every tract is central (inside a city named in its metro's title)
or suburban, and each urban area is its metro's core or a suburban fragment.
Within cities, each indicator is compared between central-city and suburban
neighbourhoods with city fixed effects. Between urban areas, stage 2 adds the
suburban indicator, the share of residents in central cities, a core-only
sample, and their interactions with the index. VMT is observed only for whole
urban areas, so whether central-city residents themselves drive less cannot be
tested here; that would need trip data (NHTS) or a modelled outcome.

Transit supply was a planned control before transit joined the index. It is
now the transit pillar, so it is a variable of interest, not a control. The
ACS transit and walk/bike commute shares are used only to check that the
transit pillar tracks how people actually travel. They are behaviour, like
the outcome, so they are never controls.

The uncontrolled correlation is mostly "old dense northeastern cities versus
the Sun Belt". The partial effect is the number that matters. It is still a
cross-sectional association, not a causal effect. Barrington-Leigh &
Millard-Ball (2017) come closest to a causal estimate. They use terrain
slope as an instrument and car ownership as the outcome.

---

## Decisions taken (25 November 2026)

1. **Transit layer: yes** (pillar B). **Logistics: built as a separate
   pillar C**, reported beside the index and used as a stage 2 control,
   not folded into it (INDEX.md says why).
2. **Sample: the 100 largest urban areas.**
3. **An index**, built as documented in INDEX.md.
4. **The seven suburban fragments stay in the sample** (Mission Viejo,
   Concord--Walnut Creek, Temecula, McKinney--Frisco, Denton--Lewisville,
   Phoenix West, Kissimmee), as real urban areas with the newer suburban
   form the study needs.

## Decisions taken (26 November 2026, after an audit of the first run)

1. **Route circuity** counts pairs with no route as a capped detour and routes
   through each square's margin (the old version rewarded fragmented squares).
2. **Transit is measured over a service week** (8 weeks of timetables, 117
   hours in 8 periods) at a fixed reference date, not one Wednesday midday.
3. **Transit reach is standardised for distance**, so the city's shape does
   not penalise big cities.
4. **Errors are clustered by metro region**, and **central cities and
   suburbs** are compared within and between urban areas.
5. **Every step resumes safely and is validated**; a methodology write-up
   and a generated results report accompany the outputs.
