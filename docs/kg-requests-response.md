# core-seft 0.5.4: response to CORE_SEFT_REQUESTS.md

This answers `examples/llm/CORE_SEFT_REQUESTS.md` in grounded-knowledge-graphs (branch `live-chat`). Everything is in core-seft 0.5.4 on the `waterbody-atlas` branch. The full reference is the "Tables across places" section of `docs/core-seft.md`.

## Summary

| Request | Status | Where |
|---|---|---|
| C1 one table call keyed by place | Done | `Session.table(kind, places, grain=...)` |
| C2 typed yearly series | Done, including a bug fix in `data(detail=True)` | `table(grain="year" \| "season")`, `data(detail=True)` |
| C3 machine-readable schema | Done, except `kg_indicator` | `Session.schema(kind, grain, places)` |
| C4 condition outcomes as columns | Done | `table(..., conditions=True)` |
| C5 places and helpful errors | Done, except basin | `Session.places()`, `CacheMiss`, `UnknownColumn` |
| C6 speed | Done | tables saved per district and reused |

`coredata.py` no longer needs `_district_mws`, `_activate`, `_knowledge` or `_versions`.

## C1. One table call, keyed by place

```python
from core_seft import Session
s = Session(data_dir=...)
df = s.table("mws", ["Pune", ("Jharkhand", "Godda")], grain="entity", as_="polars")
```

- **kind**: `"mws"` or `"waterbody"` (`"wb"`).
- **places**:
  - `None` means every cached place.
  - Otherwise, one place or a list of places. A place is a district, tehsil or state name, a `(state, district)` tuple or a `(state, district, tehsil)` tuple.
  - Names are matched against what is cached, ignoring case, spaces and underscores.
  - A district name that exists in two states raises `UnknownEntity` and lists both, so pass `(state, district)` there.
- **grain**:
  - `entity`: one row per micro-watershed, with the same columns as `data()`. The id is `mws_id` (`wb_id` for waterbodies).
  - `year`: one row per micro-watershed and agricultural year. Every yearly series is a float column named as in SEFT expressions: `hydro.precipitation`, `hydro.delta_g`, `drought.moderate`, `ci.cropping_intensity`, `lulc.tree_forest_area`, `nrega.plantations`, `hseas.et_kharif`, ….
  - `season` (micro-watersheds only): one row per micro-watershed, year and season (`kharif`, `rabi`, `zaid`), with `hseas.precipitation`, `hseas.et`, `hseas.runoff`, `hseas.delta_g`, `hseas.g` and `swb.area`.
  - For waterbodies, the `year` grain has `water_area`, `k`, `kr` and `krz`. There is no season grain: k, kr and krz already are the seasonal shares.
- **Columns on every grain**: `state`, `district`, `tehsil`, `tehsils`, every `ctx_*`, every `share_*` and `dominant_system`. Yearly code never needs a join back to the snapshot.
- **Duplicates**: a micro-watershed that crosses a tehsil boundary is one row per district.
  - `tehsil` is its main tehsil.
  - `tehsils` lists every tehsil it touches.
  - Asking for a tehsil matches on `tehsils`, so border micro-watersheds are kept.
  - Asking for a district and one of its tehsils returns the whole district once.
- **Output**: `as_="arrow"` (the default, a `pyarrow.Table`), `"polars"`, `"pandas"` or `"rows"` (a list of dicts). Polars is not a core-seft dependency; install it on your side.
- **Metadata**: the Arrow table's metadata has `kind`, `grain`, `year_note`, `library_version` and `knowledge_version`.
- **Fetching**: `fetch=False` is the default. `fetch=True` fetches an exact `(state, district[, tehsil])` that is not cached yet. That needs `CORE_STACK_API_KEY`.

Replacements in `coredata.py`:

| Today | 0.5.4 |
|---|---|
| `mws_table(places)` | `s.table("mws", places, as_="polars")` |
| `mws_year_table(places)` | `s.table("mws", places, grain="year", as_="polars")` |
| `year_panel(detail_row)` | not needed (use the year grain) |
| `mws_ids(state, district, tehsil)` | `s.table("mws", (state, district, tehsil), columns=["tehsils"], as_="rows")` |

## C2. Yearly data as typed series

- **Bug fixed in `data(detail=True)`.** Yearly lists came out as text (`'[ 77.38 -98.77 …]'`). The cause was that the dataset objects (`hydro`, `hseas`, …) answer any attribute name, so the output code took them for numpy arrays and printed them. They are now lists of numbers aligned with `years`, which is a list of integers 2017–2024. You can delete `_as_year_list`'s string parsing.
- **Year label.** `year` is an integer: the agricultural year keyed by its first calendar year, so 2017 is 2017-18.
  - CoRE Stack datasets labelled by agricultural year (`_2017-2018`: cropping intensity, water balance, surface water) are placed on their first year.
  - Datasets labelled by calendar year (`_2017`: land use, kharif drought, NREGA works) are placed on the agricultural year that starts in that calendar year.
  - This text is in the table metadata (`year_note`) and in the schema's description of `year`.
  - Season months are not stated beyond kharif (monsoon), rabi (winter) and zaid (summer).
- **Seasonal values in long form.** Use `grain="season"`. The seasonal layer is a separate CoRE Stack product, so seasons add up to the year only roughly (within a few per cent).

## C3. A machine-readable schema

```python
s.schema("mws", grain="entity" | "year" | "season", places=None, conditions=False) -> list[dict]
# {name, dtype, unit, label, description, group, values, expr, source}
```

- **Built from the data, not a hand list.** The schema is built from the table itself plus `variables.json`, `contexts.json`, `archetypes.json` and the waterbody `variables.json`, so it cannot drift from the data.
- **`values`** lists the categories present in the places asked for. For example, `ctx_aquifer` gives `["alluvium", "hard_rock"]` and `ctx_canal` gives `["canal_present", "no_canal"]`.
- **`group`** is one of: `identity`, `time`, `context`, `system share`, `condition`, the `variables.json` group, or the dataset namespace (`hydro`, `drought`, …) for yearly columns.
- **`unit`** comes from `variables.json`. For yearly series it is mm for water balance, ha for areas, weeks for drought, works for NREGA, and % for waterbody k/kr/krz. It is null where it is not known: cropping intensity, and `drought.kharif_cropped`.
- **`expr`** is the SEFT expression for computed indicators, contexts and shares.
- **`kg_indicator` is not in core-seft.** The mapping from KG indicator ids to columns belongs to the KG. Map your ids onto `name` on your side. `expr` and `label` are there to help with that. If you would rather keep the mapping in one place, we can add an optional `kg` field to `variables.json`. Ask, and say which ids.
- **Code-generation prompt.** You can generate the prompt's column list from `schema()`. Pass the same `places`, `grain` and `conditions` as the table the script will use, so `values` match.

## C4. Condition outcomes as columns

`s.table(..., conditions=True)` adds, for every SEFT rule and pathway of the entity:

- `<id>__holds`: true when triggered, false when not, null when it cannot be judged.
- `<id>__status`: `triggered`, `not triggered`, `not applicable` or `unknown`.
- `<id>__intensity`: 0–100.
- For micro-watersheds only: `<id>__severity` (`moderate` or `severe`) and `<id>__posterior`.
- `signals_on`: a list of `{id, kind, grade}` for the signals that fired. Grade is 0.5 at the threshold and 1 at the severe value.

Rule ids look like `groundwater.over_extraction`, `drought.kharif_drought` and `irrigation.rabi_water_shortfall`. Pathway ids look like `agriculture.water_security`. Waterbody rules look like `wb.siltation`.

These are the same results that `analyse()` and the atlas report; nothing is scored again. The columns are on every grain, so yearly questions can filter by them too. Questions such as O2, O3, O4, P5 and E2 can filter on `__holds` and rank on `__intensity`.

## C5. Places and errors

- **`s.places()`** returns rows `{state, district, tehsil, mws, waterbody}` for every cached tehsil (`as_="polars"` also works).
- **Basin is not included.** Basin is not in the CoRE Stack data that core-seft reads, and we did not want to invent it. If the KG has a basin per district, keep it with the stand-in mapping on your side.
- **`CacheMiss`** says what was asked for, the closest cached matches, and what is cached:
  - `('Pune', 'Pune')` and `('Bihar', 'Godda')` suggest `('Maharashtra', 'Pune')` and `('Jharkhand', 'Godda')`.
  - `('Andhra Pradesh', 'Krishna')` lists the cached districts of Andhra Pradesh.
  - Spelling slips are matched to the nearest names.
- **`UnknownColumn`** (raised from `table(columns=[...])`) gives, for each unknown name, one of:
  - the nearest columns by spelling;
  - the grain where the column lives (for example, `hydro.precipitation` asked on the entity grain);
  - that it is a category value rather than a column (`canal_present` → filter on `ctx_canal == 'canal_present'`).

  It subclasses `KeyError`. Errors on a frame that the script has already built are Polars errors, so to get these hints, ask for columns through `table(columns=...)`. Your `need()` can call `s.table(..., columns=names)` or check names against `schema()`.

## C6. Speed

- **Where the 10 s came from.** It was the library computing results that were not saved for that data folder (`not computed`).
- **What 0.5.4 adds.** Each district's flattened table is saved as `computed/<state>/<district>/table_<kind>_<grain>[_conditions].parquet`. It is used again while the district's saved results, the knowledge pack and the library version are unchanged.
- **Timings:**

  | Call | Time |
  |---|---|
  | `table("mws", ["Godda", "Pune"])` (1,493 micro-watersheds), new process, after the first call | 0.8 s |
  | Repeat calls in the same session | about 0.5 s |
  | First call after results are recomputed | 3–4 s once |

- **Fixing the 10 s in your data folder.** Run `python -m seft.cli run --examples` (or one `s.table(...)`) once against it. After that, scripts start from the saved results.

## Follow-up: series variables on the year grain (CORE_SEFT_REQUESTS_2.md)

- **Done in 0.5.4.** Every `series: true` variable of `knowledge/variables.json` is a column of `table(..., grain="year")` under its id:
  - `crop_ts`: net cropped area;
  - `irr_ts`: area cropped outside kharif;
  - `dbl_ts`: double and triple cropped area.
- **Values.** They are the values SEFT already computes (the same as `data(detail=True)`), aligned with `year`, as float columns. Each equals the sum of its `ci.*` parts on the same row.
- **Schema.** `schema(..., grain="year")` gives each one:
  - its label (for `irr_ts`, "Area cropped outside kharif (series)", so it is not read as irrigation);
  - unit `ha`;
  - group `cropping`;
  - its `variables.json` expression;
  - source `knowledge/variables.json`.
- **`nrega_present` is kept off the year grain.** It is a 0/1 flag per micro-watershed, so it is not a series in the data. Its `series: true` mark in `variables.json` is unchanged, so the knowledge pack needs no change for this. The rule for consumers is therefore: every series variable except `nrega_present` is on the year grain.
- **Saved tables.** The saved-table format moved to 2, so year tables saved by the first 0.5.4 build are rebuilt on the next call.
- **Tests.** `tests/test_tables.py` checks that each series variable is a double column of the year grain and equals the sum of its `ci.*` parts, row by row, and that the schema has the right label, unit, group and source.

## Left in the experiment code

As the requests say:
- the stand-in mapping (Krishna → Pune, …);
- the static check and dry-run checks on generated code;
- the retry loop.

Basin, if you need it, also goes with the stand-in mapping.

## Tests

`tests/test_tables.py` covers:
- places;
- place errors and their suggestions;
- the three grains;
- border micro-watersheds;
- conditions;
- column hints;
- the schema;
- reuse of the saved table;
- typed `detail=True` series.

The full suite passes: 102 tests.
