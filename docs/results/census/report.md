# Waterbody patterns against the Water Body Census

4441 in-scope waterbodies have census fields matched by CoRE Stack. The match is by proximity and by capacity against area, so it may be wrong for some waterbodies (WB-07 in docs/core_stack_waterbody_api_issues.md), and the census describes 2017-18: it can check the state at the start of the series and the uses, not changes after 2019. Census fields are not inputs to the atlas.

Cells give the share of waterbodies where the rule fires, among those it applies to (n in brackets).

## How full it gets (`filled_up_storage_name`)

| Census | n | Median kharif fill | Inflow shortfall |
|---|---|---|---|
| Full | 827 | 42% | 8% (633) |
| Upto 3/4 | 1110 | 46% | 8% (820) |
| Upto 1/2 | 752 | 39% | 11% (555) |
| Upto 1/4 | 250 | 36% | 4% (159) |
| Nil/Negligible filled up | 127 | 46% | 7% (87) |

## How often it fills (`filled_up_storage_space_name`)

| Census | n | Inflow shortfall | Fails in drought years |
|---|---|---|---|
| Filled up every year | 1250 | 9% (952) | 18% (943) |
| Usually filled up | 1079 | 7% (783) | 17% (778) |
| Rarely filled up | 639 | 10% (451) | 19% (452) |
| Never filled up | 98 | 3% (68) | 24% (68) |

## In use (`ref_water_body_in_use_id_name`)

| Census | n | Shrinking or silting | Inflow shortfall | Stopped holding water |
|---|---|---|---|---|
| in use | 3951 | 20% (2042) | 7% (2945) | 9% (2232) |
| not in use | 490 | 25% (211) | 7% (344) | 6% (264) |

## Encroached (`ref_selection_id_water_body_encroached_name`)

| Census | n | Shrinking or silting |
|---|---|---|
| encroached | 58 | 32% (31) |
| not encroached | 4383 | 20% (2222) |

## Under repair (`ref_water_body_under_repair_renovation_restoration_id_name`)

| Census | n | Stopped holding water |
|---|---|---|
| under repair | 95 | 18% (62) |
| not under repair | 4346 | 9% (2434) |

## Present storage against original (`storage present / original`)

| Census | n | Inflow shortfall | Shrinking or silting |
|---|---|---|---|
| below 80% | 1548 | 9% (1129) | 17% (615) |
| 80% or more | 1425 | 7% (1060) | 16% (710) |

## Water user association (`ref_selection_id_wua_exists_name`)

| Census | n | Water not reaching fields |
|---|---|---|
| Yes | 215 | 29% (78) |
| No | 2366 | 34% (824) |
| Not Known | 1364 | 35% (450) |

## Used for pisciculture (`use: Pisciculture`)

| Census | n | Fishery candidate |
|---|---|---|
| pisciculture | 1513 | 76% (156) |
| other uses | 2928 | 72% (250) |

## Census uses against atlas roles

Mean role weight where the census lists the use, against where it does not.

| Use | n | Irrigation | Kharif drought protection | Fishery | Livestock water | Recharge and domestic water |
|---|---|---|---|---|---|---|
| Irrigation | 1545 | 0.32 vs 0.21 | 0.55 vs 0.45 | 0.43 vs 0.35 | 0.03 vs 0.24 | 0.28 vs 0.39 |
| Pisciculture | 1513 | 0.28 vs 0.23 | 0.42 vs 0.51 | 0.5 vs 0.31 | 0.01 vs 0.25 | 0.32 vs 0.37 |
| Ground water recharge | 2632 | 0.22 vs 0.28 | 0.48 vs 0.49 | 0.33 vs 0.44 | 0.21 vs 0.1 | 0.37 vs 0.32 |
| Domestic/Drinking | 371 | 0.28 vs 0.24 | 0.51 vs 0.48 | 0.38 vs 0.38 | 0.1 vs 0.17 | 0.36 vs 0.35 |

## Census type against atlas type

| Census type | river_reach | canal_fed | onstream_tank | small_onstream_pond | headwater_pond | village_pond | farm_pond |
|---|---|---|---|---|---|---|---|
| Ponds (1874) | 4% | 7% | 3% | 3% | 10% | 16% | 58% |
| Water consv schemes/percolation tanks/check-dams (1352) | 12% | 5% | 17% | 15% | 28% | 4% | 19% |
| Tank (1159) | 5% | 10% | 13% | 4% | 25% | 12% | 32% |
| Others (23) | 9% | 9% | 9% | 9% | 17% | 4% | 43% |
| Lakes (17) | 6% | 6% | 0% | 0% | 18% | 18% | 53% |
| Reservoirs (16) | 19% | 12% | 6% | 0% | 19% | 19% | 25% |

Tuning decisions taken from this check are listed in docs/waterbody_census_comparison.md.
