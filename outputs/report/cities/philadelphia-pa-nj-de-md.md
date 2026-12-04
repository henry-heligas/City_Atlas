# Philadelphia, PA--NJ--DE--MD

5,696,125 people (2020), 7th largest of the 100; the core urban area of the Philadelphia-Camden-Wilmington, PA-NJ-DE-MD metro.

**1st of 100 on connectivity** (index +3.12): above average on streets (+2.83, 1st) and above average on transit (+2.74, 3rd). Residents drive 16.9 vehicle-miles a day, 6% less than the stage 2 model predicts for its connectivity, size, density, income and freight.

## Scores

Standard deviations from the average of the 100 urban areas.

| Score | Value | Rank of 100 |
|---|---|---|
| Connectivity index | +3.12 | 1 |
| Streets pillar | +2.83 | 1 |
| Transit pillar | +2.74 | 3 |
| Logistics (not in the index; higher = more freight) | -0.09 | 51 |

## Indicators

| Indicator | Unit | Value | Median of the 100 | Rank (1 = most connected) |
|---|---|---|---|---|
| A1 Intersection density | per km² | 75.2 | 35.2 | 1 |
| A2 Four-way intersections | % of nodes | 35.3% | 19.3% | 3 |
| A3 Dead ends | % of nodes | 8.1% | 18.9% | 1 |
| A4 Route circuity | x straight line | 1.41 | 1.68 | 1 |
| B1 Transit departures | per hour per km² | 95.6 | 6.7 | 1 |
| B2 Near frequent transit | % of residents | 23.2% | 3.0% | 9 |
| B3 Transit reach in 45 min | % of residents 3-15 km away | 9.9% | 0.9% | 2 |

## Driving

- Vehicle-miles per person per day: 16.9 (12th lowest of 100)
- Predicted from connectivity and controls: 18.1 (-6%)
- Tailpipe CO2 at 400 g a mile: 6.8 kg per person per day
- Commuting by transit: 7.0%; on foot or by bicycle: 4.0% (ACS 2019-23)

## Transit through the week

| Period | Hours a week | Departures per hour per km² | Near frequent transit | Reach in 45 min |
|---|---|---|---|---|
| Weekday 06-09 | 15 | 121.8 | 28.2% | 13.6% |
| Weekday 09-15 | 30 | 104.6 | 25.8% | 11.1% |
| Weekday 15-19 | 20 | 125.1 | 29.0% | 11.9% |
| Weekday 19-23 | 20 | 72.2 | 18.6% | 8.0% |
| Saturday 07-19 | 12 | 81.2 | 21.3% | 7.6% |
| Saturday 19-23 | 4 | 61.7 | 15.2% | 6.6% |
| Sunday 07-19 | 12 | 69.8 | 16.6% | 6.8% |
| Sunday 19-23 | 4 | 53.2 | 13.1% | 5.9% |

17 transit feeds used, 2 not usable.

## Central city and suburbs

Central cities (Philadelphia; Camden; Wilmington) hold 31% of the residents.
Of the 20 sampled neighbourhoods, 10 are central and 10 suburban. Central ones score +3.44 on streets and +6.71 on transit against the suburban ones (index units; few squares a side, so indicative).

## Pictures

![Street networks of the 20 sampled neighbourhoods](../atlas/philadelphia-pa-nj-de-md-streets.png)

Each sampled neighbourhood's drive network, 2 km across, best streets score first: dead ends orange, 4-way intersections blue.

![Where transit gets you in 45 minutes](../atlas/philadelphia-pa-nj-de-md-transit.png)

The transit graph the index is measured on, from a typical central-city and a typical suburban neighbourhood: each tract by how much of the service week it is within 45 minutes door to door. Drawn by `src/render.py`.

Built 2026-11-29 by `src/profiles.py`. Methods: docs/METHODOLOGY.md.
