# City connectivity: results report

Built 29 November 2026 by `src/report.py` from the current outputs; every number below is computed, not typed. Methods: [docs/METHODOLOGY.md](../../docs/METHODOLOGY.md). Indicator definitions: [docs/INDEX.md](../../docs/INDEX.md).

**Validation:** 70 checks: 63 pass, 1 warn, 0 fail ([validation.md](../validation.md)).

## Main findings

1. **Connectivity rises with city size, mostly through transit.** Per tenfold population, the index rises +1.38 standard deviations (95% CI +0.84 to +1.91), the transit pillar +1.64 (+1.14 to +2.14) and the streets pillar +0.82 (+0.27 to +1.36; rank correlation only 0.21).
2. **Better-connected cities drive less.** One standard deviation on the index goes with -10.8% vehicle-miles per person uncontrolled, and -6.5% (95% CI -9.3 to -3.5) after size, density, income and logistics, with errors clustered by metro region. At the median 21.3 miles a day and 400 g/mile, that is 0.55 kg CO2 per person per day.
3. **Transit carries it; street layout does not, once size and density are held.** Fitted together with every control, the transit pillar: -6.2% (-9.7 to -2.5); the streets pillar: -1.5% (-4.8 to +2.0).
4. **Central cities are better connected than their suburbs, on every indicator.** Within the same urban area, central-city neighbourhoods score +1.40 (streets) and +1.38 (transit) between-city standard deviations higher (89 cities). 13 cities have suburbs with better streets than their central cities.
5. **Suburban urban areas show no detectable difference once connectivity is known.** The 7 suburban fragments of larger metros drive +5.5% (-9.0 to +22.2) relative to otherwise similar cities, and among core urban areas alone the index effect is -7.1% (-10.0 to -4.2).

## What the scores look like

Both pillars are measured on graphs, and `src/render.py` draws them. Street networks: intersections by how many streets meet there (dead ends orange, 4-way blue), and each street by the detour from its ends to places 400-1,200 m away. Transit: the city's frequency-based graph, with every tract coloured by how much of the service week it is within 45 minutes door to door of the neighbourhood.

![Six neighbourhoods' street networks, best to worst](atlas/streets-spectrum.png)

![Six neighbourhoods' transit reach, best to worst](atlas/transit-spectrum.png)

Every urban area has both pictures, linked from its profile in [cities/](cities/README.md): all 20 sampled street networks, and transit reach from a typical central-city and a typical suburban neighbourhood. The transit maps are drawn from the same graph the index was measured on; `src/render.py` checks that it gives every published reach value.

## How this compares with other work

Published tools already measure almost every piece of this study, but none of them combines the pieces: street layout and door-to-door transit reach in one score, reach over a full service week, neighbourhoods placed where people live, and central cities compared with suburbs on both. The closest precedent is Brookings' *Missed Opportunity* (2011): transit in the 100 largest metros, city vs suburb, Monday 6-9 am only. [docs/LITERATURE.md](../../docs/LITERATURE.md) reviews the similar tools and what research has found on connectivity, city size and centrality, commuting, existing infrastructure and travel carbon. It also lists where this study departs from published practice, with a check for each departure.

## Stage 1: connectivity and city size

![Index and pillars against population](../stage1_score_vs_population.png)

**The ten most and five least connected urban areas** (standard deviations from the average of the 100; full list in `data/processed/index.csv`):

| rank | name | index | streets | transit | logistics (not in index) |
|---|---|---|---|---|---|
| 1 | Philadelphia, PA--NJ--DE--MD | +3.12 | +2.83 | +2.74 | -0.09 |
| 2 | New York--Jersey City--Newark, NY--NJ | +2.78 | +1.94 | +3.02 | -0.67 |
| 3 | Chicago, IL--IN | +2.57 | +2.01 | +2.57 | +0.10 |
| 4 | San Francisco--Oakland, CA | +2.52 | +1.70 | +2.80 | -0.28 |
| 5 | Los Angeles--Long Beach--Anaheim, CA | +2.09 | +1.79 | +1.94 | -0.23 |
| 6 | Boston, MA--NH | +1.67 | +1.03 | +1.96 | -0.77 |
| 7 | Washington--Arlington, DC--VA--MD | +1.67 | +0.53 | +2.46 | -1.29 |
| 8 | Honolulu, HI | +1.66 | +0.52 | +2.45 | -2.87 |
| 9 | Milwaukee, WI | +1.56 | +1.46 | +1.34 | -0.80 |
| 10 | New Orleans, LA | +1.45 | +2.15 | +0.44 | -0.33 |
| 96 | Knoxville, TN | -1.38 | -1.66 | -0.81 | -0.20 |
| 97 | Winston-Salem, NC | -1.41 | -1.77 | -0.75 | +1.09 |
| 98 | Temecula--Murrieta--Menifee, CA | -1.59 | -1.57 | -1.27 | -0.10 |
| 99 | Jacksonville, FL | -1.68 | -2.24 | -0.77 | +1.40 |
| 100 | Augusta-Richmond County, GA--SC | -1.95 | -1.97 | -1.51 | -1.25 |

**Slope against population** (per tenfold population; intervals heteroskedasticity-robust):

| metric | slope_per_10x_population | 95% CI (robust) | spearman_rho | spearman_p |
|---|---|---|---|---|
| connectivity_index | 1.375 | +0.843 to +1.907 | 0.386 | 0.000 |
| pillar_streets | 0.815 | +0.274 to +1.357 | 0.207 | 0.039 |
| pillar_transit | 1.641 | +1.139 to +2.144 | 0.527 | 0.000 |
| intersection_density | 10.090 | +4.948 to +15.232 | 0.317 | 0.001 |
| share_4way | 0.053 | +0.013 to +0.092 | 0.164 | 0.103 |
| share_dead_end | -0.022 | -0.050 to +0.005 | -0.068 | 0.505 |
| route_circuity | -0.077 | -0.171 to +0.017 | -0.112 | 0.269 |
| service_intensity | 25.021 | +12.340 to +37.703 | 0.507 | 0.000 |
| frequent_coverage | 0.156 | +0.091 to +0.222 | 0.565 | 0.000 |
| transit_reach | 0.039 | +0.024 to +0.053 | 0.549 | 0.000 |
| pillar_logistics | -0.036 | -0.475 to +0.403 | 0.003 | 0.973 |

## Transit across the week

Each feed is read over the 8 full-service weeks nearest 2026-11-25, and the indicators are averaged over 117 service hours a week in 8 periods. Weekday midday was the only window measured before. In the median city, departures in the weekday peaks are 102% (afternoon) and 99% (morning) of the midday level, weekday evenings 60%, Saturday daytime 77% and Sunday daytime 60%; the share of residents near frequent service falls further, since a stop that is frequent at midday often is not in the evening:

![Transit by period](../transit_periods.png)

| period | hours a week | B1 median (dep./h/km²) | B2 median | B3 median |
|---|---|---|---|---|
| Weekday 06-09 | 15 | 8.020 | 0.036 | 0.013 |
| Weekday 09-15 | 30 | 7.822 | 0.044 | 0.012 |
| Weekday 15-19 | 20 | 8.329 | 0.045 | 0.013 |
| Weekday 19-23 | 20 | 4.780 | 0.013 | 0.004 |
| Saturday 07-19 | 12 | 6.278 | 0.024 | 0.007 |
| Saturday 19-23 | 4 | 3.444 | 0.012 | 0.002 |
| Sunday 07-19 | 12 | 4.664 | 0.014 | 0.005 |
| Sunday 19-23 | 4 | 1.903 | 0.002 | 0.001 |

## Stage 2: connectivity and vehicle-miles per person

![VMT against connectivity](../stage2_vmt_vs_connectivity.png)

Log VMT per person on the index, or on both pillars together, with controls added in steps; n = 100, 80 metro regions.

| model | controls | variable | % VMT per sd | 95% CI, metro-clustered | 95% CI, HC3 | p | adj. R² |
|---|---|---|---|---|---|---|---|
| index | no controls | connectivity_index | -10.8% | -14.0 to -7.5 | -13.8 to -7.7 | 0.000 | 0.34 |
| index | + size, density | connectivity_index | -6.5% | -9.2 to -3.7 | -9.4 to -3.4 | 0.000 | 0.58 |
| index | + income, freeways | connectivity_index | -6.7% | -9.1 to -4.2 | -9.3 to -4.0 | 0.000 | 0.65 |
| index | + income, logistics | connectivity_index | -6.5% | -9.3 to -3.5 | -9.4 to -3.4 | 0.000 | 0.61 |
| pillars | no controls | pillar_streets | -5.5% | -9.2 to -1.6 | -9.4 to -1.3 | 0.006 | 0.33 |
| pillars | no controls | pillar_transit | -6.9% | -10.7 to -3.0 | -11.2 to -2.5 | 0.001 | 0.33 |
| pillars | + size, density | pillar_streets | -1.2% | -4.4 to +2.2 | -4.6 to +2.4 | 0.479 | 0.59 |
| pillars | + size, density | pillar_transit | -6.6% | -10.2 to -2.9 | -10.7 to -2.4 | 0.001 | 0.59 |
| pillars | + income, freeways | pillar_streets | -0.5% | -3.6 to +2.6 | -3.9 to +3.0 | 0.750 | 0.66 |
| pillars | + income, freeways | pillar_transit | -7.5% | -10.8 to -4.0 | -11.2 to -3.6 | 0.000 | 0.66 |
| pillars | + income, logistics | pillar_streets | -1.5% | -4.8 to +2.0 | -5.3 to +2.5 | 0.403 | 0.61 |
| pillars | + income, logistics | pillar_transit | -6.2% | -9.7 to -2.5 | -10.3 to -1.9 | 0.001 | 0.61 |

## City versus suburbs

**Within cities.** Every tract is central (its population centre inside a city named in its metro's title, e.g. Chicago, Naperville and Elgin) or suburban. Gaps are in index units: the between-city standard deviation of the indicator, so they read on the same scale as the index.

![Central city against suburbs](../location_central_vs_suburb.png)

| label | gap (index units) | 95% CI | gap (raw) | n | n_cities |
|---|---|---|---|---|---|
| A1 Intersection density (log) | +1.584 | +1.27 to +1.90 | +0.388 | 1780 | 89 |
| A2 Share of 4-way intersections | +1.582 | +1.25 to +1.91 | +0.101 | 1780 | 89 |
| A3 Share of dead ends (reversed) | +1.258 | +1.01 to +1.51 | -0.067 | 1780 | 89 |
| A4 Route circuity (reversed) | +1.231 | +0.93 to +1.54 | -0.221 | 1769 | 89 |
| B1 Service intensity (log) | +1.491 | +1.27 to +1.71 | +1.411 | 1780 | 89 |
| B2 Frequent-transit coverage | +1.385 | +0.84 to +1.93 | +0.130 | 1780 | 89 |
| B3 Transit reach | +1.251 | +0.81 to +1.69 | +0.030 | 1780 | 89 |
| Streets: mean of A1-A4 | +1.401 | +1.16 to +1.65 |  | 1769 | 89 |
| Transit: mean of B1-B3 | +1.376 | +1.00 to +1.75 |  | 1780 | 89 |
| B2 Frequent-transit coverage, every tract | +1.405 | +1.00 to +1.81 | +0.132 | 40960 | 89 |

The same gap measured on every tract (40,960) rather than the sampled squares is +1.41 against +1.39: the 20-square sample reproduces the full population.

Largest cities (index units; a city's own gap rests on few squares per side):

| name | n_central | n_suburb | streets_score_gap | transit_score_gap |
|---|---|---|---|---|
| New York--Jersey City--Newark, NY--NJ | 7 | 13 | +2.69 | +8.83 |
| Los Angeles--Long Beach--Anaheim, CA | 9 | 11 | +1.54 | +2.58 |
| Chicago, IL--IN | 7 | 13 | +2.42 | +6.76 |
| Miami--Fort Lauderdale, FL | 3 | 17 | +2.84 | +3.42 |
| Houston, TX | 9 | 11 | +1.68 | +2.04 |
| Dallas--Fort Worth--Arlington, TX | 4 | 16 | -0.31 | +0.02 |
| Philadelphia, PA--NJ--DE--MD | 10 | 10 | +3.44 | +6.71 |
| Washington--Arlington, DC--VA--MD | 5 | 15 | +3.07 | +5.87 |
| Atlanta, GA | 4 | 16 | +2.24 | +2.30 |
| Boston, MA--NH | 6 | 14 | +1.61 | +4.35 |
| Phoenix--Mesa--Scottsdale, AZ | 13 | 7 | -0.33 | +0.53 |
| Detroit, MI | 5 | 15 | +3.44 | +1.17 |

**Between urban areas** (stage 2 with the fullest controls, errors clustered by metro region):

| model | specification | variable | n | % VMT | 95% CI | p |
|---|---|---|---|---|---|---|
| index | + suburban urban area | connectivity_index | 100 | -6.1% | -8.9 to -3.2 | 0.000 |
| index | + suburban urban area | suburban_ua | 100 | +5.5% | -9.0 to +22.2 | 0.479 |
| index | + central-city share | connectivity_index | 100 | -6.5% | -9.3 to -3.6 | 0.000 |
| index | + central-city share | central_share | 100 | +1.4% | -12.7 to +17.8 | 0.856 |
| index | core urban areas only | connectivity_index | 93 | -7.1% | -10.0 to -4.2 | 0.000 |
| index | x suburban urban area | connectivity_index | 100 | -6.9% | -9.8 to -4.0 | 0.000 |
| index | x suburban urban area | suburban_ua | 100 | +28.0% | +15.0 to +42.3 | 0.000 |
| index | x suburban urban area | x_suburban | 100 | +29.7% | +20.3 to +39.8 | 0.000 |
| index | x central-city share | connectivity_index | 100 | -6.5% | -9.4 to -3.6 | 0.000 |
| index | x central-city share | x_central | 100 | -2.6% | -18.1 to +15.8 | 0.764 |
| pillars | + suburban urban area | pillar_streets | 100 | -1.5% | -5.0 to +2.1 | 0.401 |
| pillars | + suburban urban area | pillar_transit | 100 | -5.8% | -9.6 to -1.9 | 0.004 |
| pillars | + suburban urban area | suburban_ua | 100 | +3.6% | -10.8 to +20.3 | 0.646 |
| pillars | + central-city share | pillar_streets | 100 | -1.4% | -4.8 to +2.0 | 0.412 |
| pillars | + central-city share | pillar_transit | 100 | -6.3% | -9.7 to -2.7 | 0.001 |
| pillars | + central-city share | central_share | 100 | +2.5% | -11.7 to +18.8 | 0.749 |
| pillars | core urban areas only | pillar_streets | 93 | -1.6% | -5.3 to +2.2 | 0.404 |
| pillars | core urban areas only | pillar_transit | 93 | -6.9% | -11.0 to -2.7 | 0.002 |

The interaction of the index with the suburban indicator (+29.7%) rests on 7 urban areas in 5 metro regions and should not be read as connectivity working differently in suburbs: the three Californian fragments are both the least connected and the lowest-VMT, the others lie on interstates whose through traffic HM-72 counts where it is driven, not by whom. Clustered intervals are also too narrow when so few clusters hold the cases. Exploratory only.

## Robustness of the ranking

Each alternative rebuilds the index and compares its ranking with the headline (Spearman; rank shifts out of 100):

| variant | spearman_with_headline | median_rank_shift | max_rank_shift | city_moving_most |
|---|---|---|---|---|
| min-max scaling | 0.999 | 1.000 | 4.000 | New Haven, CT |
| rank scaling | 0.986 | 3.000 | 14.000 | Atlanta, GA |
| geometric mean of pillars | 0.990 | 1.000 | 25.000 | McKinney--Frisco, TX |
| no outlier cap | 1.000 | 0.000 | 2.000 | Toledo, OH--MI |
| redundant indicators kept separate | 0.998 | 1.000 | 8.000 | Columbia, SC |
| streets pillar only | 0.895 | 7.000 | 43.000 | McKinney--Frisco, TX |
| without log_intersection_density | 0.987 | 3.000 | 16.000 | New Haven, CT |
| without share_4way | 0.991 | 2.000 | 13.000 | Bridgeport--Stamford, CT--NY |
| without share_dead_end | 0.989 | 3.000 | 12.000 | Concord--Walnut Creek, CA |
| without route_circuity | 0.990 | 2.000 | 18.000 | Cape Coral, FL |
| transit pillar only | 0.849 | 7.500 | 45.000 | Atlanta, GA |
| without log_service_intensity | 0.983 | 2.000 | 26.000 | McKinney--Frisco, TX |
| without frequent_coverage | 0.999 | 1.000 | 6.000 | Baltimore, MD |
| without transit_reach | 0.998 | 1.000 | 7.000 | New Haven, CT |
| circuity: connected pairs only, mean (before 26 Nov 2026) | 0.998 | 1.000 | 7.000 | Bonita Springs--Estero, FL |
| transit: weekday midday only (09-15) | 0.998 | 1.000 | 6.000 | Denton--Lewisville, TX |
| transit reach: plain share, not distance-standardised | 1.000 | 0.000 | 3.000 | Houston, TX |
| first principal component | 0.997 | 1.000 | 9.000 | Columbia, SC |

## What changed since the 25 November run

- **Ranking:** Spearman 0.993 with the earlier index; median rank shift 3, largest 9 (Bonita Springs--Estero, FL). Streets pillar 0.986, transit pillar 0.982.
- **Stage 2 headline** (index, fullest controls): -6.5% (-9.3 to -3.5, metro-clustered), against -5.9% (-9.0 to -2.6, HC3) before.
- **Route circuity:** routes now use each square's margin and a pair with no route counts as a 4x detour. 14 squares that scored under 1.6 before, with most pairs unconnected, now score 2.89-3.80. The reliability of city means (share of their spread that is not sampling noise) rose from 0.64 to 0.74.
- **Transit:** a service week (8 weeks of timetables, 117 hours, 8 periods) instead of one Wednesday 10:00-14:00; reach standardised for distance; copies of one service published by two feeds kept once (42 feed pairs in 22 cities; Indianapolis's departures had been counted twice); weeks chosen from the service a feed actually runs.
- **Index:** frequent coverage and transit reach now correlate above 0.9 and are averaged into one before the transit pillar mean, as INDEX.md step 5 prescribes.
- **Errors:** clustered by metro region; stage 1 slopes heteroskedasticity-robust.

## Validation

63 of 70 checks pass. Not passing:

- **WARN** (transit) no feed lost to a broken download or file (known: docs/ASSUMPTIONS.md): Akron, OH: tld-4466; Albuquerque, NM: mdb-165; Baltimore, MD: mdb-499; Cleveland, OH: tld-4466; Columbus, OH: tld-4466; Harrisburg, PA: mdb-499; Los Angeles--Long Beach--Anaheim, CA: tld-4454; Mission Viejo--Lake Forest--Laguna Niguel, CA: tld-4454; New York--Jersey City--Newark, NY--NJ: tld-4456; Virginia Beach--Norfolk, VA: mdb-474

Reproducibility: 5 random neighbourhoods remeasured: identical (PASS); transit recomputed for Las Vegas--Henderson--Paradise, NV: identical (PASS).

## Limitations

A cross-section of 100 urban areas shows association, not cause; see [docs/METHODOLOGY.md](../../docs/METHODOLOGY.md), section 9, for the full list.
