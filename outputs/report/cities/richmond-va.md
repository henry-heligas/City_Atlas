# Richmond, VA

1,059,150 people (2020), 43rd largest of the 100; the core urban area of the Richmond, VA metro.

**56th of 100 on connectivity** (index -0.22): below average on streets (-0.19, 60th) and below average on transit (-0.21, 50th). Residents drive 27.1 vehicle-miles a day, 10% more than the stage 2 model predicts for its connectivity, size, density, income and freight.

## Scores

Standard deviations from the average of the 100 urban areas.

| Score | Value | Rank of 100 |
|---|---|---|
| Connectivity index | -0.22 | 56 |
| Streets pillar | -0.19 | 60 |
| Transit pillar | -0.21 | 50 |
| Logistics (not in the index; higher = more freight) | +1.31 | 13 |

## Indicators

| Indicator | Unit | Value | Median of the 100 | Rank (1 = most connected) |
|---|---|---|---|---|
| A1 Intersection density | per km² | 33.4 | 35.2 | 60 |
| A2 Four-way intersections | % of nodes | 24.5% | 19.3% | 19 |
| A3 Dead ends | % of nodes | 23.6% | 18.9% | 81 |
| A4 Route circuity | x straight line | 1.79 | 1.68 | 66 |
| B1 Transit departures | per hour per km² | 7.0 | 6.7 | 48 |
| B2 Near frequent transit | % of residents | 4.5% | 3.0% | 41 |
| B3 Transit reach in 45 min | % of residents 3-15 km away | 0.5% | 0.9% | 68 |

## Driving

- Vehicle-miles per person per day: 27.1 (93rd lowest of 100)
- Predicted from connectivity and controls: 24.7 (+10%)
- Tailpipe CO2 at 400 g a mile: 10.8 kg per person per day
- Commuting by transit: 1.3%; on foot or by bicycle: 2.2% (ACS 2019-23)

## Transit through the week

| Period | Hours a week | Departures per hour per km² | Near frequent transit | Reach in 45 min |
|---|---|---|---|---|
| Weekday 06-09 | 15 | 8.4 | 5.2% | 0.6% |
| Weekday 09-15 | 30 | 8.4 | 5.5% | 0.6% |
| Weekday 15-19 | 20 | 8.4 | 5.4% | 0.6% |
| Weekday 19-23 | 20 | 5.2 | 2.2% | 0.4% |
| Saturday 07-19 | 12 | 6.8 | 6.8% | 0.4% |
| Saturday 19-23 | 4 | 4.3 | 2.5% | 0.3% |
| Sunday 07-19 | 12 | 4.7 | 3.2% | 0.3% |
| Sunday 19-23 | 4 | 3.7 | 1.0% | 0.2% |

5 transit feeds used, 0 not usable, 1 pairs of copies of one service counted once.

## Central city and suburbs

Central cities (Richmond) hold 22% of the residents.
Of the 20 sampled neighbourhoods, 6 are central and 14 suburban. Central ones score +2.70 on streets and +1.05 on transit against the suburban ones (index units; few squares a side, so indicative).

## Pictures

![Street networks of the 20 sampled neighbourhoods](../atlas/richmond-va-streets.png)

Each sampled neighbourhood's drive network, 2 km across, best streets score first: dead ends orange, 4-way intersections blue.

![Where transit gets you in 45 minutes](../atlas/richmond-va-transit.png)

The transit graph the index is measured on, from a typical central-city and a typical suburban neighbourhood: each tract by how much of the service week it is within 45 minutes door to door. Drawn by `src/render.py`.

Built 2026-11-29 by `src/profiles.py`. Methods: docs/METHODOLOGY.md.
