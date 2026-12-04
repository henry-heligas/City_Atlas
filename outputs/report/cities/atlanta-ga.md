# Atlanta, GA

5,100,112 people (2020), 9th largest of the 100; the core urban area of the Atlanta-Sandy Springs-Roswell, GA metro.

**88th of 100 on connectivity** (index -1.09): below average on streets (-1.93, 97th) and below average on transit (-0.01, 43rd). Residents drive 23.5 vehicle-miles a day, 15% less than the stage 2 model predicts for its connectivity, size, density, income and freight.

## Scores

Standard deviations from the average of the 100 urban areas.

| Score | Value | Rank of 100 |
|---|---|---|
| Connectivity index | -1.09 | 88 |
| Streets pillar | -1.93 | 97 |
| Transit pillar | -0.01 | 43 |
| Logistics (not in the index; higher = more freight) | +0.56 | 26 |

## Indicators

| Indicator | Unit | Value | Median of the 100 | Rank (1 = most connected) |
|---|---|---|---|---|
| A1 Intersection density | per km² | 25.3 | 35.2 | 92 |
| A2 Four-way intersections | % of nodes | 8.8% | 19.3% | 100 |
| A3 Dead ends | % of nodes | 28.2% | 18.9% | 93 |
| A4 Route circuity | x straight line | 2.01 | 1.68 | 95 |
| B1 Transit departures | per hour per km² | 8.0 | 6.7 | 43 |
| B2 Near frequent transit | % of residents | 4.9% | 3.0% | 36 |
| B3 Transit reach in 45 min | % of residents 3-15 km away | 1.5% | 0.9% | 40 |

## Driving

- Vehicle-miles per person per day: 23.5 (66th lowest of 100)
- Predicted from connectivity and controls: 27.7 (-15%)
- Tailpipe CO2 at 400 g a mile: 9.4 kg per person per day
- Commuting by transit: 2.0%; on foot or by bicycle: 1.4% (ACS 2019-23)

## Transit through the week

| Period | Hours a week | Departures per hour per km² | Near frequent transit | Reach in 45 min |
|---|---|---|---|---|
| Weekday 06-09 | 15 | 8.2 | 5.4% | 1.9% |
| Weekday 09-15 | 30 | 8.3 | 5.4% | 1.6% |
| Weekday 15-19 | 20 | 8.3 | 5.6% | 1.6% |
| Weekday 19-23 | 20 | 7.6 | 3.3% | 1.4% |
| Saturday 07-19 | 12 | 8.1 | 5.5% | 1.3% |
| Saturday 19-23 | 4 | 7.7 | 3.0% | 1.4% |
| Sunday 07-19 | 12 | 7.7 | 5.4% | 1.3% |
| Sunday 19-23 | 4 | 7.5 | 3.0% | 1.4% |

5 transit feeds used, 8 not usable.

## Central city and suburbs

Central cities (Atlanta; Sandy Springs; Roswell) hold 14% of the residents.
Of the 20 sampled neighbourhoods, 4 are central and 16 suburban. Central ones score +2.24 on streets and +2.30 on transit against the suburban ones (index units; few squares a side, so indicative).

## Pictures

![Street networks of the 20 sampled neighbourhoods](../atlas/atlanta-ga-streets.png)

Each sampled neighbourhood's drive network, 2 km across, best streets score first: dead ends orange, 4-way intersections blue.

![Where transit gets you in 45 minutes](../atlas/atlanta-ga-transit.png)

The transit graph the index is measured on, from a typical central-city and a typical suburban neighbourhood: each tract by how much of the service week it is within 45 minutes door to door. Drawn by `src/render.py`.

Built 2026-11-29 by `src/profiles.py`. Methods: docs/METHODOLOGY.md.
