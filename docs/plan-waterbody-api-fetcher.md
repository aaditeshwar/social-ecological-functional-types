# Plan: fetch waterbodies from the CoRE Stack Waterbody APIs v2

Status: to implement (written 6 December 2026). Background and the comparison that justifies the switch are in
`docs/plan-apis-storage-speed.md`, part 1.

## Goal

Replace the GeoServer WFS download of the waterbody and zone-of-influence (ZoI) layers (`seft/wb/layers.py`,
port 8443) with the CoRE Stack Waterbody APIs v2. The rest of the waterbody pipeline (`seft/wb/build.py`,
`seft/wb/run.py`, impact, census, library) must keep working unchanged, so the new fetcher writes the **same
cache file** the layer fetcher writes today: `data/raw/<state>/<district>/<tehsil>/swb_layers.json.gz`.

Success means: for the example tehsils, `wb-run` and the library give the same waterbodies, the same ZoI
links and the same scores (within the API's 2-decimal rounding) as with the layer cache, with no
location-based ZoI matching.

## What the APIs return (checked 2 December 2026)

Base URL and key: as for the other datasets (`seft/fetch.py`: `API_BASE`, `API_VERSION = 'v2'`, header
`X-API-Key` from `CORE_STACK_API_KEY`). Never log, print or write the key.

| Endpoint | Parameters | Returns |
|---|---|---|
| `/api/v2/get_waterbodies_data_by_admin/` | state, district, tehsil (optional `regenerate`) | `{status, error_message, location, data: [record]}`; each record is `{metadata, metadata_units, annual, annual_units}` |
| `/api/v2/get_waterbody_data/` | state, district, tehsil, uid | one record, same shape |
| `/api/v2/get_waterbody_geometries/` | state, district, tehsil, optional uid, `layer=waterbody` (default) or `layer=zoi` | `{status, error_message, data: FeatureCollection}` |

- `metadata` (139 fields) holds:
  - Identity: `UID`, `wb_id`, `mws_uid_list` (pipe-separated).
  - Size and type: `area_ored`, `total_area`, `waterbody_type`.
  - Drainage: `on_drainage_line`, `max_stream_order`, `max_catchment_area`.
  - Villages: `covering_village_names`, `intersecting_villages`, `village_name`.
  - Basin: `basin`, `basin_id_list`, `ba_id`.
  - ZoI: `zoi_radius` (m), `zoi_area` (ha), `total_cropable_area_ever_hydroyear` (ha).
  - Water Body Census fields (`census_id`, `filled_up_storage_name`, …), most of them `"NA"`.
- `annual` holds:
  - `time`: `["2017", …, "2025"]`.
  - Waterbody water: `area`, `k`, `kr`, `krz`.
  - ZoI cropping: `cropping_intensity`, `single_cropped_area`, `single_kharif_cropped_area`, `single_non_kharif_cropped_area`, `doubly_cropped_area`, `triply_cropped_area`.
- Geometry features:
  - Waterbody: `UID`, `mws_uid_list`, `area_ored`; Polygon or MultiPolygon.
  - ZoI: `UID`, `zoi_radius`, `zoi_area`; a filled circle.
- Join key: `UID`. It is the same id as the layer's `UID` and the ZoI layer's `wb_id`. Check that
  `metadata.wb_id == UID` on fetch, and log any that differ.
- Speed: the data call takes 15–70 s per tehsil, server-side; the geometry calls 2.5–6 s. Responses are
  3–17 MB, and gzip cuts them about 20 times. `requests` sends `Accept-Encoding: gzip` by default; keep it.
- The OpenAPI example shows a `zoi_properties` object. The real response is flat in `metadata`, so code against
  the real response.

## Steps

### 1. New module `seft/wb/api.py`

```python
def fetch_tehsil_api(state, district, tehsil, force=False, log=print) -> Path
def fetch_all_api(cfg, force=False, log=print, api=True, workers=4) -> (done, failed)
```

- `fetch_tehsil_api`:
  - Make three calls: data, waterbody geometry and ZoI geometry.
  - Reuse `seft.fetch._get` for the key, retries and backoff. Extend it if needed to retry 5xx and timeouts
    3 times with 5/15/45 s waits, with a 300 s timeout per call.
  - Treat `status != "success"` or an empty `data` as a failure with the server's `error_message`.
- `fetch_all_api` mirrors `fetch_all_layers`:
  - First the API datasets, via `seft.fetch.fetch_all`, as now.
  - Then the waterbody calls, in a thread pool of `workers` tehsils, because the calls wait on the server.
  - Keep going on failures and report them at the end.
- Use `seft.fetch._strip_secrets` on anything stored, as for the other responses.
- Save the raw data response (gzipped) as `swb_response.json.gz` next to the cache file, like `_response.json.gz`.
  This is for audit and for rebuilding without a new call.

### 2. Write the same compact document as the layer fetcher

`swb_layers.json.gz` keeps its name and shape:

```json
{"fetched": "...", "source": "api-v2", "api_version": "v2",
 "layers": ["get_waterbodies_data_by_admin", "get_waterbody_geometries:waterbody", "get_waterbody_geometries:zoi"],
 "zoi_has_wb_id": true, "waterbodies": [...], "zoi": [...]}
```

**Waterbody record**, one per API record, matching what `compact_waterbodies` produces from the layer:

- Every `metadata` field whose value is not `"NA"`, `None` or `""`, under the same field names.
- `years`: `annual.time` as strings.
- `area`, `k`, `kr`, `krz`: the `annual` lists, in `years` order.
- `centroid`, `bbox`, `geom`: from the waterbody geometry feature with the same `UID`, through the existing
  `layers._compact_geom` and `layers._bbox`, giving a polygon simplified to about 5 m and 6 decimals.
- A record with no geometry keeps `geom: null` and gets `bbox` from the ZoI centre ± radius, so `build`
  still keeps it. Log the count.

**ZoI record**, one per API record with `zoi_radius`, matching what `compact_zoi` produces:

- `UID` and `wb_id` (= `UID`).
- `zoi`: `metadata.zoi_radius`. The build code reads the radius as `zoi`.
- `zoi_area`, and `total_cropable_area_ever_hydroyear` (already read by `layers.cropable_ever`).
- `years`.
- `cropping_intensity`, `single_cropped_area`, `single_kharif_cropped_area`, `single_non_kharif_cropped_area`,
  `doubly_cropped_area`, `triply_cropped_area`: the `annual` lists.
- `bbox` and `centre`: from the ZoI geometry feature. Without one, use the waterbody centroid and the radius.
- Keep the census fields on the ZoI record too, because the layer's ZoI carried them and the census comparison
  reads from either.

### 3. Build: use the given links

In `seft/wb/build.py`:

- `build_tehsil` already calls `match_zoi(bodies, doc['zoi'], doc.get('zoi_has_wb_id'))`. With
  `zoi_has_wb_id: true` it links by id, and the location match is not used. No change is needed beyond checking
  that `fragment_ids` (from `_wid`, i.e. `UID`) match the ZoI `wb_id` strings.
- Keep `merge_fragments` as is. The layer had the same UIDs as the API, so fragments behave the same.
  Confirm the counts in step 6 before changing anything here.
- Leave the tehsil-boundary rule in `seft/wb/run.py` (a waterbody belongs to the tehsil holding its centre)
  unchanged. Some waterbodies appear in two tehsils' API responses (4 between Basantrai and Boarijor).
- Add `stats['source']` from the document, and log `ZoI by wb_id N` as now.

### 4. Commands and library

- `seft/cli.py`:
  - `wb-fetch` and `wb-all` get `--source api|layers` (default `api`) and `--workers N` (default 4).
  - `layers` calls the existing `fetch_all_layers`.
  - Update the module docstring and the help texts.
- `core_seft/session.py`:
  - `fetch_tehsils(..., include='waterbody')` and `fetch_district` use `fetch_tehsil_api`.
  - Add `Session(waterbody_source='api')`, accepting `'layers'` for one release.
- `seft/wb/layers.py`: keep it, with a module note that it is the fallback, to be removed in the release after
  next.
- `tehsil_mtime` in `seft/computed.py` already treats `swb_layers.json.gz` as a waterbody input. Make sure the
  new `swb_response.json.gz` is also excluded from the MWS stamp, like `LAYERS_FILE`. Otherwise a waterbody
  re-fetch makes the watershed results stale.

### 5. Tests and checks

- **Fixtures:**
  - `tests/fixtures/wb_api/basantrai_data.json.gz` and the two geometry files, cut down to 20 waterbodies.
  - `tests/test_wb_api.py`: the compact document has the expected fields, every waterbody has a ZoI by
    `wb_id`, `cropable_ever` reads the new field, and "NA" fields are dropped.
- **`seft.cli wb-audit --compare-sources <state> <district> <tehsil>`:** fetch both sources (or read
  `swb_layers.json.gz` saved from the layer fetch) and report:
  - matching UIDs;
  - series agreement within 0.01;
  - ZoI linkage counts;
  - built-body counts.

  This automates the 2 December comparison (Basantrai 484 and Daund 2,137 waterbodies, all matching).
- **End to end:** for Godda and Pune:
  - fetch with `--source api`;
  - run `wb-run --force`;
  - compare `data/computed/<state>/<district>/waterbody.json.gz` with the layer-based run. Waterbody ids, types,
    roles and rule results should be identical; numbers should agree to 2 decimals.
  - Then run `impact-link` and `impact-run` (unchanged code) and check the linked and estimated counts against the last
    run, since they read the waterbody cache.
- **Census:** run `wb-census` and compare `docs/results/census/report.md` with the committed one.
- The 65 existing tests must pass.

### 6. Docs

- `README.md` "Data and commands": `wb-fetch` now uses the API, and port 8443 is no longer needed.
- `docs/core-seft.md`: the `include='waterbody'` fetch and the new `waterbody_source`.
- `docs/core_stack_waterbody_api_issues.md`: add the doc/response mismatch (`zoi_properties`) and any UID or
  `wb_id` differences found.
- `docs/plan-apis-storage-speed.md` part 1: mark done.

## Out of scope

- Using `get_waterbody_data` per waterbody in batch runs. It is for one-off lookups in the library.
- Removing the layer fetcher. That comes one release later.
- Impact registry linking (`seft/impact/registry.py`, `zoi_for`), to be done later. The registry layers use a
  different waterbody ID from the tehsil-wise layers and the API, so registry records cannot be matched on `UID`.
  `impact-link` keeps its current location-based matching against the registry's own ZoIs. A later change could:
  - speed that matching up with a `shapely.STRtree` built once per tehsil;
  - link a registry point to the waterbody polygon (from the geometry API) that contains it;
  - ask CoRE Stack for a mapping between registry IDs and `UID`.
- Geoparquet storage (`docs/plan-geoparquet-store.md`). The new fetcher writes the same JSON document; the
  parquet converter reads it.

## Release

Bump to 0.5.0 (cache source changes, though the format does not). Note in the changelog that a waterbody
re-fetch (`wb-fetch --force`) is needed to move a cache from layers to the API, and that results should match.
