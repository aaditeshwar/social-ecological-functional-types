# Plan: a geoparquet backend for the local data cache

Status: done for the raw cache and for computed MWS/waterbody results (6 December 2026, 0.5.0). Atlas bundles
stay JSON. Background, measurements and the reasons for building our own writer are in
`docs/plan-apis-storage-speed.md`, part 2 (this plan covers its steps 2–4).

## Goal

Store the raw CoRE Stack data, and optionally the computed results, as GeoParquet instead of one JSON file per
dataset per tehsil. The aim is a cache of thousands of tehsils that is small and fast to read.

- **What it is not:** no use of `core-lens` or `cs-geodata`.
- **The layout:** the same as cs-geodata (`<entity>/static`, `<entity>/annual`, `<entity>/sub-annual`), for
  the entities `mws`, `waterbody`, `village` and `tehsil`. Files published later by CoRE Stack in that layout
  could then be read by the same reader.

**Measured on the 250-tehsil cache:**

- The raw JSON is 565 MB, with `antyodaya` alone at 235 MB.
- The annual MWS tables went from 15 MB of JSON to 2.6 MB of zstd parquet.
- MWS outlines went from 8.9 MB (our delta encoding) to 4.0 MB of WKB.
- Reading Godda's 270 JSON files takes 5.5 s; a parquet read of the same data takes tens of milliseconds.

**Success means:**

1. **Identical results:** with the parquet backend, `run`, `wb-run` and the library give results identical to the
   JSON backend (the same check as for the 0.4.7 speed work: every value of `computed/<state>/<district>/*.json.gz`
   equal).
2. **Size:** the cache for the same tehsils is at most a third of the JSON size.
3. **Load time:** loading a district's raw data is at least 5× faster.

## Layout

Under `<data_dir>/store/` (`data/store/` in the repository, gitignored apart from the example tehsils):

```
store/
  manifest.json                         format version, schema version, column catalogue with units and source dataset
  mws/
    static/state=<s>/district=<d>/<tehsil>.parquet       one row per MWS in the tehsil's API response; GeoParquet
    annual/state=<s>/district=<d>/<tehsil>.parquet       one row per MWS and year
    sub-annual/state=<s>/district=<d>/<tehsil>.parquet   one row per MWS, year and season (later: fortnight)
  waterbody/
    static/state=<s>/district=<d>/<tehsil>.parquet       one row per waterbody record; GeoParquet (waterbody polygon)
    annual/state=<s>/district=<d>/<tehsil>.parquet       one row per waterbody and year (water and ZoI cropping)
  village/
    static/state=<s>/district=<d>/<tehsil>.parquet       one row per village; GeoParquet (village outline)
    annual/state=<s>/district=<d>/<tehsil>.parquet       reserved (no annual village data yet); write no file
  tehsil/
    static/state=<s>/district=<d>/<tehsil>.parquet       one row: outline, fetch and completeness metadata
  links/
    mws_village/state=<s>/district=<d>/<tehsil>.parquet  mws_id, village_id, area_intersect_ha, share_of_village
```

Layout decisions:

- **Partitioning:**
  - Hive-style `state=` and `district=` folders, slugged with `seft.util.slug`.
  - One file per tehsil per table, so a tehsil re-fetch replaces exactly its own files.
  - The partition values are also written as columns.
  - cs-geodata partitions by basin; we partition by admin units because we fetch and refresh by tehsil.
- **Shared MWS:** an MWS that straddles tehsils appears in each tehsil's file, as it does in the API responses
  (values can differ, CS-63). The reader keeps applying the existing home-tehsil rule in `seft/load.py:load_district`.
  Do not deduplicate when writing.
- **Links table:** `links/` is an addition to the cs-geodata layout. The MWS–village intersection is a relation, not
  an attribute of either entity, and today it lives in `mws_intersect_villages.json`.

## Tables and columns

Keys and common columns:

| Table | Key | Common columns |
|---|---|---|
| mws/* | `mws_id` (string, e.g. `12_313813`) | `state`, `district`, `tehsil` (dictionary-encoded strings) |
| waterbody/* | `wb_id` (string: the API `UID`) | `state`, `district`, `tehsil`, `mws_ids` (list<string>) |
| village/* | `village_id` (int64) | `state`, `district`, `tehsil`, `village_name` |
| tehsil/static | (`state`, `district`, `tehsil`) | |
| */annual | key + `year` (int16, the hydrological year's first calendar year, e.g. 2017 for 2017-18) | |
| */sub-annual | key + `year` + `season` (`kharif`, `rabi`, `zaid`) + `date` (date32: season start, 1 Jun / 1 Oct / 1 Mar) | |

**Column names:** `<alias>__<field>`, using the aliases in `seft/load.py`:

- `ALIASES` for the hydrology and land-use datasets, `FLAT_MWS` and `FLAT_VILLAGE` for the flat ones.
- Examples: `lulc__cropland_area`, `drought__moderate`, `terrain__plain_area`, `anty__total_hhd`.
- The double underscore avoids clashes; the reader maps back to the alias Namespaces.
- `manifest.json` lists every column with its source dataset, field, unit (from the API's `units` and
  `annual_units`) and type.

Where each current file goes:

| Raw file (per tehsil) | Table |
|---|---|
| `lulc_vector`, `croppingintensity_annual`, `croppingdrought_kharif`, `hydrological_annual`, `surfacewaterbodies_annual`, `nrega_annual`, `soge_vector` (`annual` part) | `mws/annual` |
| the same files' `metadata` (e.g. `uid`, `area`) | `mws/static` (`area_ha` once; others as `<alias>__<field>`) |
| `hydrological_seasonal` (`delta_g_kharif`, `et_rabi`, …: split the suffix into `season`) | `mws/sub-annual` |
| `aquifer_vector`, `terrain`, `restoration_vector`, `change_detection_*` (4), `soil_health`, `forest_fringes`, `forest_fire`, `tree_in_grassland`, `ndvi`, `mining`, `river`, `canal`, `green_credit`, `mws_connectivity` | `mws/static` |
| MWS outlines (`data/geo/geometry_raw.json`, key `<district>/<tehsil>`, `mws`) | `mws/static.geometry` |
| `antyodaya`, `facilities_proximity`, `livestock`, `social_economic_indicator` | `village/static` |
| `village_geometries.json.gz` | `village/static.geometry` |
| `mws_intersect_villages` | `links/mws_village` |
| tehsil outline (`geometry_raw.json`), plus `fetched`, `complete`, `expected_mws`, `n_rows`, `api_version` of each dataset | `tehsil/static` (per-dataset fields as `<dataset>__fetched` etc.) |
| `swb_layers.json.gz`, waterbody records (attributes, `centroid`, `bbox`, `geom`) | `waterbody/static` |
| `swb_layers.json.gz`, waterbody series (`area`, `k`, `kr`, `krz`) and ZoI series (`zoi__cropping_intensity`, …) | `waterbody/annual` |
| `swb_layers.json.gz`, ZoI attributes (`zoi`, `zoi_area`, cropland ever cropped) | `waterbody/static` as `zoi__radius_m`, `zoi__area_ha`, `zoi__cropable_ever_ha`, `zoi__centre_x`, `zoi__centre_y` |

Column types:

- **Lists:** `aquifer_classes`, `aquifer_percentages` and similar become parquet list columns.
- **Text:** values that are text in the JSON stay strings; keep `"NA"` as null.
- **Monsoon onset:** `drought__monsoon_onset` is a date string; store it as a string, as `load.py` reads it.
- **Kept JSON files:** `_response.json.gz` (the raw API answer, for audit) stays as is. It is not converted.

## GeoParquet details

- **Writer:** `pyarrow` only (`pyarrow>=14`, as an optional extra `core-seft[parquet]`). No geopandas, polars,
  duckdb, core-lens or cs-geodata.
- **Encoding:** geometry column `geometry` as WKB (`shapely.to_wkb`, little-endian), in EPSG:4326 (`crs` omitted or
  OGC:CRS84).
- **File metadata:** a `geo` key in the schema metadata, per GeoParquet 1.1:
  ```json
  {"version": "1.1.0", "primary_column": "geometry",
   "columns": {"geometry": {"encoding": "WKB", "geometry_types": ["Polygon", "MultiPolygon"],
                            "bbox": [minx, miny, maxx, maxy],
                            "covering": {"bbox": {"xmin": ["bbox", "xmin"], "ymin": ["bbox", "ymin"],
                                                  "xmax": ["bbox", "xmax"], "ymax": ["bbox", "ymax"]}}}}}
  ```
  Add a `bbox` struct column (xmin, ymin, xmax, ymax float64) for the covering.
- **Row order:** sort static rows by a Hilbert or Z-order key of the bbox centre, as cs-geodata does, so bbox
  filters skip row groups.
- **Compression:** zstd level 3, dictionary encoding on admin columns and the key, row groups of about 64k rows.
  Write Bloom filters on the key columns if the installed pyarrow supports them, and skip them otherwise.
- **Validation:** the files must open in QGIS and GDAL (`ogrinfo`). Add a test that reads them back with plain
  pyarrow and checks the `geo` metadata.

## Code

A new package `seft/store/`:

| Module | What it does |
|---|---|
| `schema.py` | The mapping table above as data (dataset → entity/table/alias, field renames, units), and `manifest.json` read and write. |
| `write.py` | `write_tehsil(state, district, tehsil)`: read the tehsil's raw JSON (and geometry), write its parquet files atomically (temporary file, then `os.replace`), update the manifest. `write_waterbodies(...)` for `swb_layers.json.gz`. |
| `read.py` | The `Store` interface and its two backends (below). |
| `geo.py` | WKB and bbox helpers, the GeoParquet `geo` metadata, the Hilbert key. |

### The Store interface

The pipeline should not change in this step. `seft/load.py` reads through one interface:

```python
class Store:
    def dataset(self, state, district, tehsil, name) -> dict | None
        # the raw document shape load.py uses today: {'rows': [...], 'units': ..., 'fetched': ..., ...}
    def mws_geometry(self, state, district, tehsil) -> dict      # {uid: shapely geometry}
    def village_geometry(self, state, district, tehsil) -> dict
    def tehsil_geometry(self, state, district, tehsil)
    def waterbody_layers(self, state, district, tehsil) -> dict | None   # the swb_layers.json.gz document
    def tehsil_mtime(self, state, district, tehsil, part) -> int | None # for seft.computed stamps
    def tehsils(self, state, district, part) -> list[str]               # for seft.computed.cached_tehsils
```

There are two backends:

- `JsonStore`: today's files. Move the existing reads from `load.py` (`_read`), `seft/villages.py`,
  `seft/util.load_geometry`, `seft/wb/build.py` and `seft/computed.py` (`tehsil_mtime`, `cached_tehsils`) behind it.
  Behaviour must not change.
- `ParquetStore`: rebuilds the same document shapes from the parquet tables. That is enough for identical results.
  - Read only the tehsil's files.
  - Use `pyarrow.parquet.read_table(..., columns=...)` with the dataset's columns from the manifest.
  - Convert to rows with `to_pylist()`; null becomes None, as the JSON has it.

**Backend choice:** `seft.util.set_store('json' | 'parquet')`, with the environment variable `SEFT_STORE` and
`Session(store=...)`. The default stays `json` until step 6 passes; then switch the default to `parquet`.

### Writing at fetch time

- `seft/fetch.py` `_write`, `seft/villages.py` `fetch_tehsil` and the waterbody fetcher write through the store.
- Fetch writes parquet only (`_response.json.gz` / `swb_response.json.gz` kept). `--json` dual-writes per-dataset JSON.

### Stamps

- `seft/computed.py` stamps use `Store.tehsil_mtime`. For parquet, that is the latest mtime of the tehsil's files in
  the tables the part reads:
  - for `mws`: `mws/*`, `village/*`, `links/*`, `tehsil/*`;
  - for `waterbody`: also `waterbody/*`.
- Switching backend must not by itself make results stale when the data are the same. So stamps record the per-tehsil
  `fetched` times from `tehsil/static` (the same values in both backends) instead of file mtimes, and fall back to
  mtimes only when `fetched` is missing.

### Commands

- `python -m seft.cli store-migrate [--locations FILE] [--keep-json]`: convert the existing JSON cache, tehsil by
  tehsil, in parallel (process pool), and report sizes before and after.
- `python -m seft.cli store-verify [--locations FILE]`: for every tehsil, compare `JsonStore` and `ParquetStore`
  documents (same rows, same values, floats exact or within 1e-12) and list any differences.
- `python -m seft.cli store-info`: sizes by entity and table, number of tehsils, manifest version.

## Computed results in parquet (part 2, step 4)

Optional, after steps 1–6 below pass.

- `computed/<state>/<district>/mws.parquet` replaces `mws.json.gz`:
  - one row per MWS;
  - `uid`, `tehsil`, the stress, pathway and signal columns (status, intensity, posterior, band) as typed columns;
  - a `record` column holding the exact record encoded with `seft.computed._enc` and stored as zstd JSON.
  - `meta`, `villages` and `clusters` go in `mws_meta.json.gz`.
- `waterbody.parquet` likewise.
- The stamp side files stay as they are (`<part>.stamp.json`).
- Reading the whole result must give identical objects. Columnar reads let `tehsil_entities` and the atlas export
  read only the columns they need.
- Atlas bundles (`computed/atlas/*.json`) stay JSON for the browser.

## Steps and checks

1. **`JsonStore` refactor:** done. Existing tests pass (known pre-existing `test_farmpond.Suitability.test_rules` is unrelated).
2. **`schema.py` and `write.py`:** done. Example tehsils converted; GeoParquet 1.1 `geo` metadata checked with pyarrow (GDAL `ogrinfo` not on PATH).
3. **`ParquetStore`:** done. `store-verify --examples` and `store-verify` on the whole local cache (248 tehsils) are zero differences.
4. **End to end:** done. Godda and Pune `load_district` match JSON vs parquet (0 diffs). Library `analyse` of Basantrai MWS `12_313813` and a waterbody match. Godda (9 tehsils): JSON cache 29.1 MB in 1.2 s; parquet 13.3 MB (document reconstruction 4.0 s this release — the pipeline still rebuilds JSON document shapes). Pune (11 tehsils): JSON 54.4 MB in 2.1 s; parquet 26.2 MB.
5. **Fetch writes through the store;** `store-migrate`, `store-verify`, `store-info`, `--no-json`, `Session(store=...)`.
6. **Tests:** `tests/test_store.py` as listed.
7. **Computed results in parquet:** done. `mws.parquet` / `waterbody.parquet` plus `*_meta.json.gz`; stamps unchanged; atlas bundles stay JSON. Older `*.json.gz` results are still read.
8. **Docs:** done. Default backend is parquet; `pyarrow>=14` is required. Fetch is parquet-only (`--json` to dual-write). `load.py` reads MWS and village tables column-wise when parquet is present.

## Notes for the implementer

- **Years:** `seft/load.py` aligns MWS series on `YEARS = 2017–2024`. The store must keep every year the API returns
  (2025 included); restricting years stays the loader's job.
- **Example data in git:** the example tehsils' raw JSON is tracked in git (`data/raw/...` for Basantrai and Daund,
  among others). Keep tracking JSON for them until parquet is the default, then track the parquet files instead and
  update `.gitignore`.
- **Secrets:** never write API keys or `kml_url` values into any file (`seft.fetch._strip_secrets`).
- **Waterbody fetcher:** `docs/plan-waterbody-api-fetcher.md` is independent. Its fetcher writes
  `swb_layers.json.gz` in the current shape, which `write_waterbodies` converts, so the two can be done in either
  order.
