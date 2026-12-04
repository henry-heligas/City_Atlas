# Validation

Checks: 70. PASS 63, WARN 1, FAIL 0, INFO 6

## inputs

| Status | Check | Detail |
|---|---|---|
| PASS | every configured source downloaded | all present |
| PASS | GTFS feeds downloaded | 607 of 607 |
| INFO | GTFS downloads that are not zip files | mdb-165, mdb-499, mdb-474 |

## sample

| Status | Check | Detail |
|---|---|---|
| PASS | number of cities | 100 (expected 100+) |
| PASS | city keys unique |  |
| PASS | always_include cities present |  |
| PASS | 20 neighbourhoods in every city | min 20, cities 100 |
| PASS | neighbourhood keys unique |  |
| PASS | no tract drawn twice in a city |  |
| PASS | every city has tracts | 43,190 tracts |
| PASS | tract populations positive |  |

## streets

| Status | Check | Detail |
|---|---|---|
| PASS | every row from the current method and config | fingerprints ['02bd239524'], current 02bd239524 |
| PASS | one row per neighbourhood | 2000 rows |
| PASS | no failed neighbourhoods | 0 failed |
| PASS | share_4way in [0, 1] | range 0 to 0.8533 |
| PASS | share_dead_end in [0, 1] | range 0 to 0.7 |
| PASS | share_pairs_unreachable in [0, 1] | range 0 to 1 |
| PASS | share_pairs_capped in [0, 1] | range 0 to 1 |
| PASS | intersection_density in [0, 10000.0] | range 0.75 to 163.2 |
| PASS | route_circuity in [0.98, 4] | range 1.083 to 4 |
| PASS | route_circuity_connected in [0.98, 50] | range 1.083 to 7.07 |
| PASS | circuity measured in nearly every square | 12 squares without pairs in the inner square |
| PASS | grid squares: circuity near 4/pi = 1.27 | median 1.267 over 19 squares with 60%+ 4-way intersections |
| PASS | city values equal the mean of their neighbourhoods | geometric mean for circuity |
| PASS | every city aggregated | 100 cities |
| INFO | squares with pairs that have no route (share of squares) | 8.2%; capped detours in 61.7% |

## transit

| Status | Check | Detail |
|---|---|---|
| PASS | cities: every row from the current method and config | current 447508ae9f |
| PASS | neighbourhood-periods: every row from the current method and config | current 447508ae9f |
| PASS | tracts: every row from the current method and config | current 447508ae9f |
| PASS | feed weeks: every row from the current method and config | current 447508ae9f |
| PASS | one row per city | 100 rows |
| PASS | one row per neighbourhood and period (+ week) | 18000 rows, expected 18000 |
| PASS | one row per tract | 43190 rows |
| PASS | every city scored | all 100 |
| PASS | frequent_coverage in [0, 1] | range 0 to 0.5166 |
| PASS | transit_reach in [0, 1] | range 0 to 0.1087 |
| PASS | transit_reach_raw in [0, 1] | range 0 to 0.1364 |
| PASS | service_intensity in [0, 100000.0] | range 0 to 95.57 |
| PASS | tract frequent_share in [0, 1] | range 0 to 1 |
| PASS | week value = hour-weighted average of the periods (B2) | 117 hours a week |
| PASS | week value = hour-weighted average of the periods (B1, each square) |  |
| PASS | city B2 = population-weighted mean of its tracts |  |
| INFO | feed-city pairs failed | 206 of 834: timetable more than 1095 days from the refere 92; no departures in the city in service hours 48; no stops in the city 48; NoDataError: empty CSV 6; no service in the weeks searched 4; not a zip file 4; no calendar dates 2; calendar covers no full week 2 |
| WARN | no feed lost to a broken download or file (known: docs/ASSUMPTIONS.md) | Akron, OH: tld-4466; Albuquerque, NM: mdb-165; Baltimore, MD: mdb-499; Cleveland, OH: tld-4466; Columbus, OH: tld-4466; Harrisburg, PA: mdb-499; Los Angeles--Long Beach--Anaheim, CA: tld-4454; Mission Viejo--Lake Forest--Laguna Niguel, CA: tld-4454; New York--Jersey City--Newark, NY--NJ: tld-4456; Virginia Beach--Norfolk, VA: mdb-474 |
| PASS | every city has at least one usable feed | all |
| INFO | timetables read more than 180 days from the reference date | 92 of 628 feed-city pairs (inactive feeds' last weeks) |
| INFO | copies of one service found (kept once) | 42 feed pairs in 22 cities |

## logistics

| Status | Check | Detail |
|---|---|---|
| PASS | one row per city | 100 rows |
| PASS | freight_jobs_per_1000 positive (log-safe) | min 4.42 |
| PASS | intermodal_km positive (log-safe) | min 8.05 |
| PASS | freeway_lane_miles_per_1000 positive (log-safe) | min 0.24 |

## metro

| Status | Check | Detail |
|---|---|---|
| PASS | every city in a CBSA and metro region | 93 CBSAs, 80 regions |
| PASS | central_share in [0, 1] | range 0 to 0.8062 |
| PASS | every tract placed central or suburb |  |
| PASS | one core urban area per CBSA |  |
| INFO | suburban urban areas | Mission Viejo--Lake Forest--Laguna Niguel, CA; Concord--Walnut Creek, CA; Temecula--Murrieta--Menifee, CA; McKinney--Frisco, TX; Denton--Lewisville, TX; Phoenix West--Goodyear--Avondale, AZ; Kissimmee--St. Cloud, FL |

## index

| Status | Check | Detail |
|---|---|---|
| PASS | every city has an index | 100 of 100 |
| PASS | index has mean 0 and sd 1 | mean 1.55e-17, sd 1.000000 |
| PASS | pillars have sd 1 | pillar_streets, pillar_transit, pillar_logistics |
| PASS | indicator z-scores within +/-3 |  |
| PASS | ranks 1..n |  |
| PASS | no duplicated merge columns | none |
| PASS | every indicator pair with |r| > 0.9 averaged into one (step 5) | highest frequent_coverage / transit_reach: 0.93; 1 pair(s) above, 1 averaged |
| PASS | ranking robust to each choice (Spearman >= 0.9; single pillars aside) | lowest: without log_service_intensity 0.983 |
| PASS | transit pillar tracks transit commuting (ACS; Spearman >= 0.6) | Spearman 0.86 |
| PASS | New York among the top 3 on transit | top 5: New York--Jersey City--Newark, NY--NJ; San Francisco--Oakland, CA; Philadelphia, PA--NJ--DE--MD; Chicago, IL--IN; Washington--Arlington, DC--VA--MD |

## stage2

| Status | Check | Detail |
|---|---|---|
| PASS | every exposure x specification x error type fitted | 24 models |
| PASS | every model on every city | n = 100 |

## recompute

| Status | Check | Detail |
|---|---|---|
| PASS | 5 random neighbourhoods remeasured: identical | 78499/5, 52695/1, 75664/5, 75664/13, 63217/14 |
| PASS | transit recomputed for Las Vegas--Henderson--Paradise, NV: identical | service_intensity 10.8568 -> 10.8568; frequent_coverage 0.021575 -> 0.021575; transit_reach 0.0248467 -> 0.0248467 |
