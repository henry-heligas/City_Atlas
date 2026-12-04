# Seattle--Tacoma, WA

3,544,011 people (2020), 13th largest of the 100; the core urban area of the Seattle-Tacoma-Bellevue, WA metro.

**16th of 100 on connectivity** (index +0.90): above average on streets (+0.08, 48th) and above average on transit (+1.53, 9th). Residents drive 16.7 vehicle-miles a day, 13% less than the stage 2 model predicts for its connectivity, size, density, income and freight.

## Scores

Standard deviations from the average of the 100 urban areas.

| Score | Value | Rank of 100 |
|---|---|---|
| Connectivity index | +0.90 | 16 |
| Streets pillar | +0.08 | 48 |
| Transit pillar | +1.53 | 9 |
| Logistics (not in the index; higher = more freight) | -0.12 | 53 |

## Indicators

| Indicator | Unit | Value | Median of the 100 | Rank (1 = most connected) |
|---|---|---|---|---|
| A1 Intersection density | per km² | 47.4 | 35.2 | 12 |
| A2 Four-way intersections | % of nodes | 16.4% | 19.3% | 70 |
| A3 Dead ends | % of nodes | 23.7% | 18.9% | 83 |
| A4 Route circuity | x straight line | 1.65 | 1.68 | 43 |
| B1 Transit departures | per hour per km² | 19.8 | 6.7 | 10 |
| B2 Near frequent transit | % of residents | 25.0% | 3.0% | 8 |
| B3 Transit reach in 45 min | % of residents 3-15 km away | 5.7% | 0.9% | 9 |

## Driving

- Vehicle-miles per person per day: 16.7 (11th lowest of 100)
- Predicted from connectivity and controls: 19.3 (-13%)
- Tailpipe CO2 at 400 g a mile: 6.7 kg per person per day
- Commuting by transit: 6.4%; on foot or by bicycle: 4.4% (ACS 2019-23)

## Transit through the week

| Period | Hours a week | Departures per hour per km² | Near frequent transit | Reach in 45 min |
|---|---|---|---|---|
| Weekday 06-09 | 15 | 23.5 | 26.9% | 8.0% |
| Weekday 09-15 | 30 | 21.8 | 28.4% | 6.1% |
| Weekday 15-19 | 20 | 24.1 | 29.1% | 6.5% |
| Weekday 19-23 | 20 | 16.1 | 19.3% | 4.5% |
| Saturday 07-19 | 12 | 17.5 | 24.2% | 4.7% |
| Saturday 19-23 | 4 | 12.4 | 18.6% | 4.0% |
| Sunday 07-19 | 12 | 16.9 | 22.7% | 4.9% |
| Sunday 19-23 | 4 | 11.6 | 17.4% | 4.2% |

25 transit feeds used, 4 not usable, 11 pairs of copies of one service counted once.

## Central city and suburbs

Central cities (Seattle; Tacoma; Bellevue) hold 31% of the residents.
Of the 20 sampled neighbourhoods, 7 are central and 13 suburban. Central ones score +2.22 on streets and +2.29 on transit against the suburban ones (index units; few squares a side, so indicative).

## Pictures

![Street networks of the 20 sampled neighbourhoods](../atlas/seattle-tacoma-wa-streets.png)

Each sampled neighbourhood's drive network, 2 km across, best streets score first: dead ends orange, 4-way intersections blue.

![Where transit gets you in 45 minutes](../atlas/seattle-tacoma-wa-transit.png)

The transit graph the index is measured on, from a typical central-city and a typical suburban neighbourhood: each tract by how much of the service week it is within 45 minutes door to door. Drawn by `src/render.py`.

Built 2026-11-29 by `src/profiles.py`. Methods: docs/METHODOLOGY.md.
