# San Diego, CA

3,070,300 people (2020), 15th largest of the 100; the core urban area of the San Diego-Chula Vista-Carlsbad, CA metro.

**31st of 100 on connectivity** (index +0.38): below average on streets (-0.08, 56th) and above average on transit (+0.76, 17th). Residents drive 21.4 vehicle-miles a day, 21% more than the stage 2 model predicts for its connectivity, size, density, income and freight.

## Scores

Standard deviations from the average of the 100 urban areas.

| Score | Value | Rank of 100 |
|---|---|---|
| Connectivity index | +0.38 | 31 |
| Streets pillar | -0.08 | 56 |
| Transit pillar | +0.76 | 17 |
| Logistics (not in the index; higher = more freight) | -1.24 | 90 |

## Indicators

| Indicator | Unit | Value | Median of the 100 | Rank (1 = most connected) |
|---|---|---|---|---|
| A1 Intersection density | per km² | 36.3 | 35.2 | 45 |
| A2 Four-way intersections | % of nodes | 22.7% | 19.3% | 29 |
| A3 Dead ends | % of nodes | 23.2% | 18.9% | 78 |
| A4 Route circuity | x straight line | 1.74 | 1.68 | 57 |
| B1 Transit departures | per hour per km² | 14.6 | 6.7 | 23 |
| B2 Near frequent transit | % of residents | 12.9% | 3.0% | 16 |
| B3 Transit reach in 45 min | % of residents 3-15 km away | 3.5% | 0.9% | 17 |

## Driving

- Vehicle-miles per person per day: 21.4 (51st lowest of 100)
- Predicted from connectivity and controls: 17.7 (+21%)
- Tailpipe CO2 at 400 g a mile: 8.5 kg per person per day
- Commuting by transit: 2.3%; on foot or by bicycle: 3.2% (ACS 2019-23)

## Transit through the week

| Period | Hours a week | Departures per hour per km² | Near frequent transit | Reach in 45 min |
|---|---|---|---|---|
| Weekday 06-09 | 15 | 18.0 | 14.9% | 5.2% |
| Weekday 09-15 | 30 | 18.6 | 15.4% | 5.0% |
| Weekday 15-19 | 20 | 19.4 | 16.0% | 4.4% |
| Weekday 19-23 | 20 | 9.9 | 7.9% | 2.0% |
| Saturday 07-19 | 12 | 10.9 | 13.0% | 2.2% |
| Saturday 19-23 | 4 | 7.5 | 7.4% | 1.5% |
| Sunday 07-19 | 12 | 9.1 | 11.0% | 1.5% |
| Sunday 19-23 | 4 | 4.7 | 6.8% | 1.0% |

3 transit feeds used, 0 not usable.

## Central city and suburbs

Central cities (San Diego; Chula Vista; Carlsbad) hold 57% of the residents.
Of the 20 sampled neighbourhoods, 11 are central and 9 suburban. Central ones score -0.00 on streets and +1.02 on transit against the suburban ones (index units; few squares a side, so indicative).

## Pictures

![Street networks of the 20 sampled neighbourhoods](../atlas/san-diego-ca-streets.png)

Each sampled neighbourhood's drive network, 2 km across, best streets score first: dead ends orange, 4-way intersections blue.

![Where transit gets you in 45 minutes](../atlas/san-diego-ca-transit.png)

The transit graph the index is measured on, from a typical central-city and a typical suburban neighbourhood: each tract by how much of the service week it is within 45 minutes door to door. Drawn by `src/render.py`.

Built 2026-11-29 by `src/profiles.py`. Methods: docs/METHODOLOGY.md.
