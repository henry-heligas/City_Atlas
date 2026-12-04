# Portland, OR--WA

2,104,238 people (2020), 23rd largest of the 100; the core urban area of the Portland-Vancouver-Hillsboro, OR-WA metro.

**19th of 100 on connectivity** (index +0.79): above average on streets (+0.26, 41st) and above average on transit (+1.16, 11th). Residents drive 16.2 vehicle-miles a day, 12% less than the stage 2 model predicts for its connectivity, size, density, income and freight.

## Scores

Standard deviations from the average of the 100 urban areas.

| Score | Value | Rank of 100 |
|---|---|---|
| Connectivity index | +0.79 | 19 |
| Streets pillar | +0.26 | 41 |
| Transit pillar | +1.16 | 11 |
| Logistics (not in the index; higher = more freight) | +0.09 | 44 |

## Indicators

| Indicator | Unit | Value | Median of the 100 | Rank (1 = most connected) |
|---|---|---|---|---|
| A1 Intersection density | per km² | 51.0 | 35.2 | 6 |
| A2 Four-way intersections | % of nodes | 20.7% | 19.3% | 36 |
| A3 Dead ends | % of nodes | 23.6% | 18.9% | 80 |
| A4 Route circuity | x straight line | 1.73 | 1.68 | 54 |
| B1 Transit departures | per hour per km² | 19.2 | 6.7 | 11 |
| B2 Near frequent transit | % of residents | 17.3% | 3.0% | 12 |
| B3 Transit reach in 45 min | % of residents 3-15 km away | 4.6% | 0.9% | 13 |

## Driving

- Vehicle-miles per person per day: 16.2 (8th lowest of 100)
- Predicted from connectivity and controls: 18.5 (-12%)
- Tailpipe CO2 at 400 g a mile: 6.5 kg per person per day
- Commuting by transit: 4.2%; on foot or by bicycle: 4.5% (ACS 2019-23)

## Transit through the week

| Period | Hours a week | Departures per hour per km² | Near frequent transit | Reach in 45 min |
|---|---|---|---|---|
| Weekday 06-09 | 15 | 20.6 | 20.6% | 5.5% |
| Weekday 09-15 | 30 | 22.5 | 20.3% | 5.6% |
| Weekday 15-19 | 20 | 23.0 | 21.6% | 4.7% |
| Weekday 19-23 | 20 | 13.9 | 10.3% | 3.2% |
| Saturday 07-19 | 12 | 18.1 | 16.1% | 4.6% |
| Saturday 19-23 | 4 | 11.1 | 10.0% | 2.4% |
| Sunday 07-19 | 12 | 17.9 | 15.9% | 4.6% |
| Sunday 19-23 | 4 | 10.9 | 10.5% | 2.5% |

25 transit feeds used, 12 not usable, 4 pairs of copies of one service counted once.

## Central city and suburbs

Central cities (Portland; Vancouver; Hillsboro) hold 45% of the residents.
Of the 20 sampled neighbourhoods, 7 are central and 13 suburban. Central ones score +1.77 on streets and +1.02 on transit against the suburban ones (index units; few squares a side, so indicative).

## Pictures

![Street networks of the 20 sampled neighbourhoods](../atlas/portland-or-wa-streets.png)

Each sampled neighbourhood's drive network, 2 km across, best streets score first: dead ends orange, 4-way intersections blue.

![Where transit gets you in 45 minutes](../atlas/portland-or-wa-transit.png)

The transit graph the index is measured on, from a typical central-city and a typical suburban neighbourhood: each tract by how much of the service week it is within 45 minutes door to door. Drawn by `src/render.py`.

Built 2026-11-29 by `src/profiles.py`. Methods: docs/METHODOLOGY.md.
