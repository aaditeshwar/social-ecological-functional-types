# Plan: waterbody APIs, local storage at scale, faster runs

Written 2 December 2026. Part 1 (waterbody APIs) and part 3 steps 1–4 (faster runs) are done; parts 2 and the rest of 3 are not. Each part below gives what was tested, what was found, and the steps to take. The measurements are from Claude's workspace, with the example tehsils and the 250-tehsil raw cache it holds; timings on a laptop will differ, but the proportions should hold.

## Summary

| Question | Finding | Decision |
|---|---|---|
| Can the Waterbody APIs v2 replace the GeoServer layers? | Yes. For Basantrai (484) and Daund (2,137) every waterbody, every yearly series and every ZoI value matches the layers (to the API's two decimals). Each record already carries its ZoI under the same UID, and the geometry API returns waterbody and ZoI polygons keyed by that UID. | Switch, in the steps of part 1. Keep the layer fetch as a fallback for one release. |
| Should the local cache move to geoparquet with cs-geodata and core-lens? | cs-geodata is a server-side converter (Docker, Redis, S3, GeoServer WFS), not something core-seft can run on a laptop. core-lens works for querying geoparquet and is fast, but is pre-alpha, needs Python 3.12 and Polars 2, and has one bug that bites on the layout cs-geodata writes. | Store in geoparquet in the cs-geodata layout so core-lens can read it; write it with our own small converter for now; adopt core-lens for reads behind a flag; ask the CoRE Stack team to publish cs-geodata output so the converter can go. Steps in part 2. |
| What makes the runs slow? | Writing results (pure-Python JSON into a gzip stream) is about a third to half of a recompute; the rule-expression interpreter is most of the rest; the impact registry matches ZoIs by brute force; the waterbody API calls take 15–70 s each on the server. | Quick fixes first (part 3, steps 1–4); geoparquet and API links remove the rest. |

## 1. Waterbody APIs v2

Implementation plan: `docs/plan-waterbody-api-fetcher.md` (6 December 2026).

### What CoRE Stack now offers

From the OpenAPI spec behind api-doc.core-stack.org (tag "Waterbody APIs v2"); all need the `X-API-Key` header.

| Endpoint | Parameters | Returns |
|---|---|---|
| `/api/v2/get_waterbodies_data_by_admin/` | state, district, tehsil, optional `regenerate` | Every waterbody in the tehsil: `metadata` (139 fields: UID, `wb_id`, `mws_uid_list`, area, type, stream order, catchment, drainage flag, villages, census fields, `zoi_radius`, `zoi_area`, `total_cropable_area_ever_hydroyear`), `annual` (2017–2025: water `area`, `k`, `kr`, `krz`, and the ZoI's cropping intensity and single/double/triple cropped areas), and units for both. |
| `/api/v2/get_waterbody_data/` | state, district, tehsil, uid | The same for one waterbody. |
| `/api/v2/get_waterbody_geometries/` | state, district, tehsil, optional uid, `layer=waterbody` (default) or `layer=zoi` | GeoJSON polygons. Waterbody features carry UID, `mws_uid_list`, `area_ored`; ZoI features carry UID, `zoi_radius`, `zoi_area`. |

### What was tested (2 December 2026)

Basantrai and Boarijor (Godda) and Daund (Pune), all three endpoints, compared with the cached GeoServer layers (`swb_layers.json.gz`, fetched 1 December).

- **Same waterbodies.** Basantrai 484 and Daund 2,137 UIDs, identical sets in the API and the layers. Boarijor 1,461.
- **Same numbers.** For every waterbody: `k`, `kr`, `krz` and water `area` for all nine years; the ZoI's cropping intensity, single, double and triple cropped areas; `zoi_area`, cropland ever cropped, and `mws_uid_list`. All agree to the API's rounding (0.01).
- **Linked without matching.** Every record has its ZoI fields, and the ZoI geometry layer has exactly the waterbody UIDs. No centroid or radius matching is needed. The November layers already carry `wb_id` on the ZoI, so today's location match is only a fallback; the API makes the link explicit.
- **Geometry.** Waterbody polygons match the layer copies (median area ratio 1.00); 404 of Daund's 2,137 are multipolygons. ZoI features are filled circles (one ring).
- **Shared waterbodies.** 4 waterbodies appear in both Basantrai and Boarijor. The tehsil-boundary rule (the tehsil holding the centre) still applies.
- **Speed and size.** The data call takes 15–70 s, almost all of it server time, and is not faster when repeated. Responses: 3.9 MB (Basantrai) to 17 MB (Daund). 81% of the metadata values are "NA" (empty census fields); without them Daund is 3.2 MB. The server gzips when asked: Basantrai drops from 3.9 MB to 0.17 MB with `Accept-Encoding: gzip`. Geometry calls take 2.5–6 s.
- **Docs and the local MCP server.** The spec's example shows a `zoi_properties` object; the real response puts those fields flat in `metadata`. The local core-stack-public-api MCP server lists the data endpoints but not `get_waterbody_geometries`.

### Steps to switch (done 6 December 2026, 0.5.0)

`seft/wb/api.py` is implemented; the default `wb-fetch` / `Session` source stays GeoServer layers until the API path is checked end to end. `--source api` and `Session(waterbody_source='api')` use the APIs. A cache built from layers needs `wb-fetch --source api --force` to move to the API; results should match to 2 decimals. Step 5 (impact registry linking by UID) is still later: see `docs/plan-waterbody-api-fetcher.md` out of scope.

1. **Fetcher.** Add `seft/wb/api.py` with `fetch_tehsil_api(state, district, tehsil)`:
   - Call `get_waterbodies_data_by_admin` and both geometry layers.
   - Send `Accept-Encoding: gzip`, retry on 5xx, time out at 300 s.
   - Run up to 4 tehsils in parallel (the calls wait on the server).
2. **One stored record per waterbody.** Write the same compact document `swb_layers.json.gz` holds today, so `build.py` and everything after it is unchanged:
   - Drop "NA"/null metadata.
   - Turn `annual` into the per-year lists the code already uses.
   - Keep the waterbody polygon (simplified to about 5 m as now) and the ZoI as centre plus radius.
   - Set `zoi_has_wb_id: true` and `source: "api-v2"`.
3. **Use the given links.**
   - In `build.match_zoi`, take the ZoI from the same record when `source` is `api-v2`; keep the location match only for old caches.
   - In `merge_fragments`, skip merging (one record per UID).
   - `cropable_ever` reads `total_cropable_area_ever_hydroyear` first. The name now has no year span, so it no longer breaks each year.
4. **CLI and library.** `wb-fetch --source api|layers` (default layers) and `Session(waterbody_source=...)`. `--source api` does not need port 8443.
5. **Impact registry.**
   - Where a registry work has a waterbody UID (or its point falls in a waterbody polygon from the geometry API), take the ZoI series from `get_waterbody_data` or the tehsil cache instead of `registry.zoi_for`.
   - Ask CoRE Stack for the registry's `wb_id` so the point lookup can go.
6. **Tests and audit.**
   - Add a fixture from the Basantrai API response.
   - Extend `wb-audit` to compare the API and layer caches for a tehsil (the comparison above, as a command).
   - Refetch the example tehsils with the API and confirm the atlas and the impact numbers are unchanged.
7. **Later.** When CoRE Stack publishes waterbody geoparquet (part 2), read that instead of the per-tehsil API.

## 2. Local storage at scale

Implementation plan for steps 2–4, with our own writer and reader instead of core-lens and cs-geodata: `docs/plan-geoparquet-store.md` (6 December 2026).

### Where the space goes now

The raw cache in Claude's workspace (250 tehsils) is 565 MB:

| Part | Size | Notes |
|---|---|---|
| API datasets as JSON (`<dataset>.json`, about 15 per tehsil) | 459 MB | `antyodaya` alone is 235 MB and `facilities_proximity` 77 MB, village tables with ~160 columns, of which the library reads a handful. |
| Waterbody layers (73 tehsils) | 72 MB gzipped | about 1 MB per tehsil |
| API responses (`_response.json.gz`) | 30 MB | the raw API answer, kept for audit |
| Geometry (`data/geo`) | 13 MB | MWS, village and tehsil outlines in our delta encoding |
| Computed results (2 districts) | 46 MB | `mws.json.gz` is 17 MB for Pune |

At this rate 5,000 tehsils would be about 9 GB of JSON plus 5 GB of waterbody data, before computed results. The JSON files gzip about 9 to 1.

A trial conversion of the 250-tehsil cache:
- **Annual MWS tables:** hydrology and cropping intensity as one long table (68,422 rows) went from 15 MB of JSON to 2.6 MB of zstd parquet.
- **MWS outlines:** 17,431 of them went to 4.0 MB of WKB geoparquet, against 8.9 MB in our delta encoding.
- **Reading:** Godda's 270 JSON files take 5.5 s to load. The parquet version answers a bounding-box query around Godda (219 watersheds) in 0.03 s and the annual rows in 0.01 s.

### cs-geodata

[github.com/ApoorvaKashyap/cs-geodata](https://github.com/ApoorvaKashyap/cs-geodata), 70 commits, last on 13 October 2026.

- **What it is.** A FastAPI service with Redis/RQ workers in Docker. Its input is a TOML descriptor, kept in the separate cs-geodata-descriptors repo. It reads a pan-India base layer from S3, downloads one GeoServer WFS slice per tehsil and layer, joins them and writes three outputs:
  - `static/`: GeoParquet 1.1 with bbox and Hilbert-sorted geometry.
  - `annual/`: long tables, one row per entity and year.
  - `sub-annual/`: long tables, one row per entity and date.
- **Output layout.** Partitioned by basin (and year), with Bloom filters on the key and on string columns. Admin names are lists, so a watershed spanning tehsils lists them all.
- **Entities covered.** MWS, waterbodies, tehsils, districts, basins and sub-basins.
- **Fit for core-seft.** It is built to run where CoRE Stack's data live, not inside a user's install:
  - It needs Docker, Redis and AWS credentials.
  - Its sources are a private bucket (`geo-benchmark-data`) and, for waterbodies, a local path on the author's machine.
  - The MWS descriptor joins 7 attribute layers; core-seft uses about 33 datasets, including villages, NREGA, soil and Antyodaya.
  - The waterbody descriptor has no ZoI layer.
  - It reads GeoServer WFS on port 8443, which the workspace cannot reach.
  - Not usable out of the box here. It is the right producer of the files, but run by CoRE Stack.

### core-lens

[github.com/ApoorvaKashyap/core-lens](https://github.com/ApoorvaKashyap/core-lens), 203 commits, last on 16 October 2026, on PyPI as `core-lens` 0.1.dev203 ("Pre-Alpha"), GPL-3.0 (compatible with core-seft's AGPL-3.0).

- **Model.** `AoI` (a bbox, a geometry or a named tehsil) → lazy `View` (`where`, `between`, seasons, `spatial_join`) → `Result` (Polars LazyFrame; `.df()`, `.gdf()`, stats, plots, export).
- **Entities.** MWS, waterbody (`wb_id`), tehsil and farms, read from `<root>/<entity>/static|annual|sub-annual`. Local paths and S3/GCS/Azure both work.
- **Install.** Python ≥ 3.12, Polars 2, PyArrow, DuckDB and GeoPandas. core-seft today needs Python ≥ 3.10 and only numpy, scipy, shapely and requests.
- **Tests.** 330 of 333 unit tests pass here. Two of the failures are the optional `lonboard` plot package; the third needs DuckDB's spatial extension, which is downloaded on first use and is blocked in this workspace.
- **Trial on our data.** MWS static and annual written in its layout; bbox and annual queries for Godda as above (0.16 s the first time, while it builds its bbox index).
- **Problems found:**
  - **Bug:** with `static/` as a folder (what cs-geodata writes), core-lens writes its bbox index into that folder and then fails reading it back as part of the dataset ("extra column … minx"). It works when `static` is a single file. Report upstream.
  - Every declared table must exist: MWS without a `sub-annual/` folder fails validation.
  - `View.where` takes keyword filters, not Polars expressions.

### Recommendation

Use geoparquet in the cs-geodata layout, so one format serves us now and the CoRE Stack-published data later, and read it with core-lens once the bug is fixed and it reaches a release. Until CoRE Stack publishes the files, write them ourselves from the API.

### Steps

1. **Agree the layout** with the cs-geodata author: entity folders `mws`, `waterbody`, `village`, `tehsil`, each with `static`, `annual` and `sub-annual`, and the same column names and admin lists. Partition by state and district rather than basin for the local cache, since we fetch and refresh by tehsil.
2. **Converter** `seft/store.py`:
   - API JSON → parquet per entity and table (zstd, Bloom filter on the key), appended per tehsil and deduplicated on the key.
   - Only the columns the knowledge pack uses go into the hot tables; full API responses stay as gzipped JSON in an `_raw/` folder, or are dropped behind a flag.
   - `seft.cli store-migrate` converts an existing cache.
3. **Reader behind one interface.** `seft/load.py` gets a `Store` with `mws(district)`, `villages(district)`, `waterbodies(district)` and `geometry(district)`. There are two backends, the JSON cache and parquet; the parquet one uses Polars directly and core-lens when installed (`pip install core-seft[lens]`). Pipeline code does not change.
4. **Computed results** go to parquet too: one row per entity with the stress, pathway and signal columns, and nested lists as JSON strings. The stamps stay in a small JSON sidecar. Atlas bundles stay JSON for the browser.
5. **Bump `requires-python` to 3.12** only when core-lens becomes a hard dependency; keep it optional until then.
6. **Ask CoRE Stack** to run cs-geodata for all active tehsils and publish the output (S3 or HTTPS), including the waterbody ZoI fields and the datasets in the list above. core-seft can then read remote geoparquet by district and drop most of the local cache.
7. **Measure.** Repeat the Godda and Pune timings and the cache size after the switch; target under 2 GB for 1,000 tehsils.

## 3. Speed

### Profile

`Session.recompute("Maharashtra", "Pune")`, 10 tehsils, 1,239 watersheds, 11,633 waterbodies, timed stage by stage without the profiler:

| Stage | Time |
|---|---|
| Watershed scoring (`pipeline.run`) | 24 s |
| Writing the results files (4 writes) | 30 s |
| Reading results back for status checks | 14 s |
| Waterbody scoring (`wb.run.score_all`) | 13 s |
| Whole recompute (watersheds, waterbodies, impact) | 58 s |

Under cProfile (slower overall, but the shares are what matter):
- **Writing results** is 56% of the watershed recompute. `json.dump` into a gzip stream runs Python's pure-Python encoder and makes 16 million small writes. `json.dumps` followed by one gzip write takes 2.1 s against 6.5 s for the 90 MB Pune result.
- **The rule-expression interpreter** (`expr.evaluate`, `names_in`) runs 0.5–0.9 million times per district and re-walks the syntax tree each time.
- **Waterbody recompute redoes the watershed step first.** `recompute(parts=('waterbody',))` calls `_district_mws` again.
- **`impact-link` matches registry works by brute force.** `registry.zoi_for` compares every registry point with every ZoI of the registry layer, and locations are resolved by fuzzy name matching against `get_active_locations`.
- **Downloads.** The waterbody API takes 15–70 s per tehsil on the server; `get_tehsil_data` about 4 s.

### Steps, in order of payoff

Steps 1–4 were done on 6 December 2026 (0.4.7). On Pune, with identical results: a full `Session.recompute` went from 78 s to 36 s, `status()` in a new session from 8 s to under 0.1 s, and a waterbody-only recompute from 56 s to 19 s. Watershed scoring alone went from 33 s to 9 s. Writing results is now an encode in one go plus a level-3 gzip, and reading parses with an `object_hook`; each expression is compiled once into closures, and `names_in` is cached.

1. **Faster writes** in `seft/computed.py`: `json.dumps` and one gzip write at level 1–3 (or orjson when installed). This saves about a third of every recompute.
2. **Compile rule expressions once.** Cache `names_in` and compile each expression to a Python code object, or a closure tree, when the knowledge pack loads.
3. **Status without loading results.** Read the stamp from a small sidecar (or the first bytes of the file) instead of decompressing the whole result; this saves 14–15 s per `status()` on Pune.
4. **Do not recompute watersheds for a waterbody-only recompute** when the saved watershed result is current.
5. **Parallel districts.** `run`, `wb-run` and `impact-run` over many districts with a process pool (one district per worker; they share nothing but the pools, which are read-only).
6. **Spatial index for the remaining matches.** Use a grid index (as `match_zoi` already does) or `shapely.STRtree` in `registry.zoi_for` until the API links replace it. Do the same for village–waterbody and tehsil-boundary lookups.
7. **Downloads in parallel and compressed:**
   - gzip on every API call.
   - 4–8 tehsils at a time.
   - Skip tehsils whose `get_active_locations` version has not changed since the last fetch.
   - Ask CoRE Stack whether `get_waterbodies_data_by_admin` can cache its merged answer, since 15 s per call repeated every time looks like work redone on the server.
8. **Geoparquet (part 2)** removes most of the JSON parse time: Godda's raw files take 5.5 s to load as JSON against tens of milliseconds as parquet.
9. **Incremental refresh.** Recompute only the tehsils whose raw files changed, then rebuild the district's pools and atlas bundle from the saved per-tehsil results.

## Order of work

1. Speed steps 1–4 (small, independent of the rest; release as 0.4.7).
2. Waterbody API fetcher and the use of its links (part 1, steps 1–6; release as 0.5.0 with `--source layers` kept).
3. Geoparquet store and reader (part 2, steps 2–4), with core-lens optional.
4. Parallel runs and incremental refresh (speed steps 5–9).
5. Switch to CoRE Stack-published geoparquet when it exists (part 2, step 6).

## Questions for the CoRE Stack team

- **Waterbody data API:**
  - Can it cache its merged answer? It takes 15 s or more per call, every time.
  - Can it leave out "NA" fields?
  - Should the docs show the real (flat) layout?
- **Registry of works:** can it carry the `wb_id` of each work, so its ZoI is a lookup?
- **Published geoparquet:** can cs-geodata output be published for all active tehsils, and which datasets and ZoI fields would it include?
- **core-lens:**
  - The bbox-index sidecar inside a partitioned `static/` folder (report as an issue).
  - Optional `annual` and `sub-annual` tables.
  - A release on PyPI.
