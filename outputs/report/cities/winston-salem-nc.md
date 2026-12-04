# Winston-Salem, NC

420,924 people (2020), 97th largest of the 100; the core urban area of the Winston-Salem, NC metro.

**97th of 100 on connectivity** (index -1.41): below average on streets (-1.77, 95th) and below average on transit (-0.75, 78th). Residents drive 27.9 vehicle-miles a day, 3% less than the stage 2 model predicts for its connectivity, size, density, income and freight.

## Scores

Standard deviations from the average of the 100 urban areas.

| Score | Value | Rank of 100 |
|---|---|---|
| Connectivity index | -1.41 | 97 |
| Streets pillar | -1.77 | 95 |
| Transit pillar | -0.75 | 78 |
| Logistics (not in the index; higher = more freight) | +1.09 | 18 |

## Indicators

| Indicator | Unit | Value | Median of the 100 | Rank (1 = most connected) |
|---|---|---|---|---|
| A1 Intersection density | per km² | 22.7 | 35.2 | 96 |
| A2 Four-way intersections | % of nodes | 13.0% | 19.3% | 86 |
| A3 Dead ends | % of nodes | 29.7% | 18.9% | 96 |
| A4 Route circuity | x straight line | 1.91 | 1.68 | 84 |
| B1 Transit departures | per hour per km² | 2.6 | 6.7 | 83 |
| B2 Near frequent transit | % of residents | 3.1% | 3.0% | 49 |
| B3 Transit reach in 45 min | % of residents 3-15 km away | 0.2% | 0.9% | 85 |

## Driving

- Vehicle-miles per person per day: 27.9 (94th lowest of 100)
- Predicted from connectivity and controls: 28.8 (-3%)
- Tailpipe CO2 at 400 g a mile: 11.2 kg per person per day
- Commuting by transit: 0.8%; on foot or by bicycle: 1.6% (ACS 2019-23)

## Transit through the week

| Period | Hours a week | Departures per hour per km² | Near frequent transit | Reach in 45 min |
|---|---|---|---|---|
| Weekday 06-09 | 15 | 3.0 | 4.2% | 0.2% |
| Weekday 09-15 | 30 | 3.1 | 4.8% | 0.3% |
| Weekday 15-19 | 20 | 3.1 | 4.8% | 0.3% |
| Weekday 19-23 | 20 | 2.4 | 1.2% | 0.0% |
| Saturday 07-19 | 12 | 2.3 | 2.0% | 0.0% |
| Saturday 19-23 | 4 | 2.4 | 1.2% | 0.0% |
| Sunday 07-19 | 12 | 1.6 | 0.8% | 0.0% |
| Sunday 19-23 | 4 | 0.1 | 0.0% | 0.0% |

3 transit feeds used, 0 not usable.

## Central city and suburbs

Central cities (Winston-Salem) hold 63% of the residents.
Of the 20 sampled neighbourhoods, 13 are central and 7 suburban. Central ones score +1.11 on streets and +0.43 on transit against the suburban ones (index units; few squares a side, so indicative).

## Pictures

![Street networks of the 20 sampled neighbourhoods](../atlas/winston-salem-nc-streets.png)

Each sampled neighbourhood's drive network, 2 km across, best streets score first: dead ends orange, 4-way intersections blue.

![Where transit gets you in 45 minutes](../atlas/winston-salem-nc-transit.png)

The transit graph the index is measured on, from a typical central-city and a typical suburban neighbourhood: each tract by how much of the service week it is within 45 minutes door to door. Drawn by `src/render.py`.

Built 2026-11-29 by `src/profiles.py`. Methods: docs/METHODOLOGY.md.
