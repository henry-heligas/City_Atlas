# Charlotte, NC--SC

1,379,873 people (2020), 36th largest of the 100; the core urban area of the Charlotte-Concord-Gastonia, NC-SC metro.

**93rd of 100 on connectivity** (index -1.19): below average on streets (-1.88, 96th) and below average on transit (-0.25, 52nd). Residents drive 21.7 vehicle-miles a day, 16% less than the stage 2 model predicts for its connectivity, size, density, income and freight.

## Scores

Standard deviations from the average of the 100 urban areas.

| Score | Value | Rank of 100 |
|---|---|---|
| Connectivity index | -1.19 | 93 |
| Streets pillar | -1.88 | 96 |
| Transit pillar | -0.25 | 52 |
| Logistics (not in the index; higher = more freight) | +0.53 | 28 |

## Indicators

| Indicator | Unit | Value | Median of the 100 | Rank (1 = most connected) |
|---|---|---|---|---|
| A1 Intersection density | per km² | 26.7 | 35.2 | 84 |
| A2 Four-way intersections | % of nodes | 12.5% | 19.3% | 88 |
| A3 Dead ends | % of nodes | 31.2% | 18.9% | 98 |
| A4 Route circuity | x straight line | 2.03 | 1.68 | 96 |
| B1 Transit departures | per hour per km² | 6.8 | 6.7 | 50 |
| B2 Near frequent transit | % of residents | 2.1% | 3.0% | 60 |
| B3 Transit reach in 45 min | % of residents 3-15 km away | 1.0% | 0.9% | 50 |

## Driving

- Vehicle-miles per person per day: 21.7 (55th lowest of 100)
- Predicted from connectivity and controls: 25.7 (-16%)
- Tailpipe CO2 at 400 g a mile: 8.7 kg per person per day
- Commuting by transit: 1.6%; on foot or by bicycle: 1.6% (ACS 2019-23)

## Transit through the week

| Period | Hours a week | Departures per hour per km² | Near frequent transit | Reach in 45 min |
|---|---|---|---|---|
| Weekday 06-09 | 15 | 6.7 | 1.8% | 1.0% |
| Weekday 09-15 | 30 | 7.4 | 2.3% | 1.0% |
| Weekday 15-19 | 20 | 7.8 | 2.5% | 1.0% |
| Weekday 19-23 | 20 | 5.8 | 2.0% | 0.9% |
| Saturday 07-19 | 12 | 7.4 | 2.8% | 1.1% |
| Saturday 19-23 | 4 | 5.8 | 2.1% | 0.9% |
| Sunday 07-19 | 12 | 5.5 | 1.5% | 0.7% |
| Sunday 19-23 | 4 | 4.2 | 0.6% | 0.7% |

2 transit feeds used, 1 not usable.

## Central city and suburbs

Central cities (Charlotte; Concord; Gastonia) hold 65% of the residents.
Of the 20 sampled neighbourhoods, 15 are central and 5 suburban. Central ones score +1.74 on streets and +1.02 on transit against the suburban ones (index units; few squares a side, so indicative).

## Pictures

![Street networks of the 20 sampled neighbourhoods](../atlas/charlotte-nc-sc-streets.png)

Each sampled neighbourhood's drive network, 2 km across, best streets score first: dead ends orange, 4-way intersections blue.

![Where transit gets you in 45 minutes](../atlas/charlotte-nc-sc-transit.png)

The transit graph the index is measured on, from a typical central-city and a typical suburban neighbourhood: each tract by how much of the service week it is within 45 minutes door to door. Drawn by `src/render.py`.

Built 2026-11-29 by `src/profiles.py`. Methods: docs/METHODOLOGY.md.
