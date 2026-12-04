# Reno, NV--CA

446,529 people (2020), 90th largest of the 100; the core urban area of the Reno, NV metro.

**50th of 100 on connectivity** (index -0.16): below average on streets (-0.14, 58th) and below average on transit (-0.15, 47th). Residents drive 17.8 vehicle-miles a day, 17% less than the stage 2 model predicts for its connectivity, size, density, income and freight.

## Scores

Standard deviations from the average of the 100 urban areas.

| Score | Value | Rank of 100 |
|---|---|---|
| Connectivity index | -0.16 | 50 |
| Streets pillar | -0.14 | 58 |
| Transit pillar | -0.15 | 47 |
| Logistics (not in the index; higher = more freight) | +1.03 | 19 |

## Indicators

| Indicator | Unit | Value | Median of the 100 | Rank (1 = most connected) |
|---|---|---|---|---|
| A1 Intersection density | per km² | 34.1 | 35.2 | 56 |
| A2 Four-way intersections | % of nodes | 19.6% | 19.3% | 46 |
| A3 Dead ends | % of nodes | 20.2% | 18.9% | 62 |
| A4 Route circuity | x straight line | 1.75 | 1.68 | 58 |
| B1 Transit departures | per hour per km² | 7.3 | 6.7 | 47 |
| B2 Near frequent transit | % of residents | 3.8% | 3.0% | 46 |
| B3 Transit reach in 45 min | % of residents 3-15 km away | 1.0% | 0.9% | 49 |

## Driving

- Vehicle-miles per person per day: 17.8 (16th lowest of 100)
- Predicted from connectivity and controls: 21.4 (-17%)
- Tailpipe CO2 at 400 g a mile: 7.1 kg per person per day
- Commuting by transit: 2.0%; on foot or by bicycle: 2.8% (ACS 2019-23)

## Transit through the week

| Period | Hours a week | Departures per hour per km² | Near frequent transit | Reach in 45 min |
|---|---|---|---|---|
| Weekday 06-09 | 15 | 8.1 | 4.5% | 1.2% |
| Weekday 09-15 | 30 | 8.8 | 4.5% | 1.4% |
| Weekday 15-19 | 20 | 8.5 | 4.5% | 1.3% |
| Weekday 19-23 | 20 | 5.8 | 2.1% | 0.5% |
| Saturday 07-19 | 12 | 6.5 | 4.5% | 0.9% |
| Saturday 19-23 | 4 | 4.9 | 0.0% | 0.1% |
| Sunday 07-19 | 12 | 6.1 | 4.5% | 0.7% |
| Sunday 19-23 | 4 | 4.2 | 0.0% | 0.2% |

5 transit feeds used, 0 not usable.

## Central city and suburbs

Central cities (Reno) hold 61% of the residents.
Of the 20 sampled neighbourhoods, 14 are central and 6 suburban. Central ones score +0.62 on streets and +0.79 on transit against the suburban ones (index units; few squares a side, so indicative).

## Pictures

![Street networks of the 20 sampled neighbourhoods](../atlas/reno-nv-ca-streets.png)

Each sampled neighbourhood's drive network, 2 km across, best streets score first: dead ends orange, 4-way intersections blue.

![Where transit gets you in 45 minutes](../atlas/reno-nv-ca-transit.png)

The transit graph the index is measured on, from a typical central-city and a typical suburban neighbourhood: each tract by how much of the service week it is within 45 minutes door to door. Drawn by `src/render.py`.

Built 2026-11-29 by `src/profiles.py`. Methods: docs/METHODOLOGY.md.
