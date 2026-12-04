# Raleigh, NC

1,106,646 people (2020), 42nd largest of the 100; the core urban area of the Raleigh-Cary, NC metro.

**85th of 100 on connectivity** (index -0.98): below average on streets (-1.34, 89th) and below average on transit (-0.40, 62nd). Residents drive 21.7 vehicle-miles a day, 9% less than the stage 2 model predicts for its connectivity, size, density, income and freight.

## Scores

Standard deviations from the average of the 100 urban areas.

| Score | Value | Rank of 100 |
|---|---|---|
| Connectivity index | -0.98 | 85 |
| Streets pillar | -1.34 | 89 |
| Transit pillar | -0.40 | 62 |
| Logistics (not in the index; higher = more freight) | -1.10 | 88 |

## Indicators

| Indicator | Unit | Value | Median of the 100 | Rank (1 = most connected) |
|---|---|---|---|---|
| A1 Intersection density | per km² | 31.0 | 35.2 | 71 |
| A2 Four-way intersections | % of nodes | 13.4% | 19.3% | 84 |
| A3 Dead ends | % of nodes | 28.0% | 18.9% | 92 |
| A4 Route circuity | x straight line | 1.95 | 1.68 | 92 |
| B1 Transit departures | per hour per km² | 4.9 | 6.7 | 59 |
| B2 Near frequent transit | % of residents | 3.8% | 3.0% | 44 |
| B3 Transit reach in 45 min | % of residents 3-15 km away | 0.5% | 0.9% | 67 |

## Driving

- Vehicle-miles per person per day: 21.7 (54th lowest of 100)
- Predicted from connectivity and controls: 23.9 (-9%)
- Tailpipe CO2 at 400 g a mile: 8.7 kg per person per day
- Commuting by transit: 0.7%; on foot or by bicycle: 1.5% (ACS 2019-23)

## Transit through the week

| Period | Hours a week | Departures per hour per km² | Near frequent transit | Reach in 45 min |
|---|---|---|---|---|
| Weekday 06-09 | 15 | 5.6 | 3.6% | 0.7% |
| Weekday 09-15 | 30 | 5.6 | 5.1% | 0.7% |
| Weekday 15-19 | 20 | 5.7 | 5.1% | 0.7% |
| Weekday 19-23 | 20 | 3.3 | 2.0% | 0.3% |
| Saturday 07-19 | 12 | 5.2 | 3.5% | 0.5% |
| Saturday 19-23 | 4 | 3.2 | 2.0% | 0.3% |
| Sunday 07-19 | 12 | 4.7 | 2.9% | 0.4% |
| Sunday 19-23 | 4 | 2.8 | 2.0% | 0.3% |

6 transit feeds used, 0 not usable, 1 pairs of copies of one service counted once.

## Central city and suburbs

Central cities (Raleigh; Cary) hold 57% of the residents.
Of the 20 sampled neighbourhoods, 13 are central and 7 suburban. Central ones score +1.65 on streets and +0.73 on transit against the suburban ones (index units; few squares a side, so indicative).

## Pictures

![Street networks of the 20 sampled neighbourhoods](../atlas/raleigh-nc-streets.png)

Each sampled neighbourhood's drive network, 2 km across, best streets score first: dead ends orange, 4-way intersections blue.

![Where transit gets you in 45 minutes](../atlas/raleigh-nc-transit.png)

The transit graph the index is measured on, from a typical central-city and a typical suburban neighbourhood: each tract by how much of the service week it is within 45 minutes door to door. Drawn by `src/render.py`.

Built 2026-11-29 by `src/profiles.py`. Methods: docs/METHODOLOGY.md.
