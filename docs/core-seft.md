# core-seft

`core-seft` scores **districts**, **tehsils**, **micro-watersheds (MWS)**, **waterbodies** and **villages** from CoRE Stack data. It returns the same public summary the Explore pages show: notes, mix, landscape context, villages, matched schemes, **intervention suggestions** (suited / possible), evidence, and (for an MWS or waterbody) **atlas and Commons Connect questions ranked by must-ask score**. The payload is meant to sit inside field apps such as Commons Connect (planning a visit) or Know Your Landscape (an entity briefing).

Two clocks:

* **Library** (`core-seft` on PyPI / this repo) — fetch, cache, `analyse` contract.
* **Knowledge pack** (`knowledge/*.json`) — signals, thresholds, notes, questions, published percentile pools.

The atlas CLI in this repository stays as the maintainer product. Apps import `core_seft`.

## Install

From this repository (editable):

```bash
python -m pip install -e .
```

Set a CoRE Stack API key (needed only when the queried tehsil or district is not already cached):

```bash
export CORE_STACK_API_KEY=...                 # bash
$env:CORE_STACK_API_KEY = "..."               # PowerShell
```

Choose a cache folder. The default is `~/core-seft-data`. Against the example tehsils kept in this repository (README, "Data and commands"), point at the repo `data/` folder:

```python
from core_seft import Session
s = Session(data_dir="data")                  # repo cache
# s = Session(data_dir="~/core-seft-data")    # library default
```

On Windows use `python -m pip` rather than `pip` if Application Control blocks `pip.exe`.

## Analyse

```python
from core_seft import Session

s = Session()                                 # cache: ~/core-seft-data
# s = Session(data_dir="/path/to/repo/data")  # the repo's example tehsils (Godda, Pune); a relative "data"
#                                             # is a new folder next to your script, filled by fresh fetches
# s = Session(store='json')                   # read data/raw JSON instead of data/store parquet (the default)
# s = Session(waterbody_source='api')         # Waterbody APIs v2; default is GeoServer layers
# s.refresh_knowledge()                       # copy the pack bundled with this install (0.4.0)
# s.refresh_knowledge("0.4.0")                # or pin the GitHub Release zip

# Tehsil (or, for kind="district", every tehsil) is downloaded on first miss, then reused.
# Needs CORE_STACK_API_KEY only on a miss. fetch=False raises CacheMiss instead.

r = s.analyse("mws", state="Jharkhand", district="Godda", tehsil="Basantrai", uid="12_313813")
print(r.library_version, r.knowledge_version)
print(r.intro_note)
print(r.mix["dominant"], r.mix.get("dominant_label"))
print(r.context)
print([n["label"] for n in r.notes[:5]])
print([x["name"] for x in r.schemes[:5]])
print([(x["fit"], x["name"]) for x in r.interventions[:5]])
print("must-ask atlas", (r.must_ask_summary or {}).get("atlas"))
if r.questions:
    print(r.questions[0]["id"], r.questions[0].get("must_ask"))
if r.commons_connect:
    print(r.commons_connect[0]["form"], r.commons_connect[0]["id"], r.commons_connect[0].get("must_ask"))

# community answers rebuild mix / stresses / works (not a patch)
r2 = s.analyse("mws", state="Jharkhand", district="Godda", tehsil="Basantrai", uid="12_313813",
               answers={"sys_irrigated_share": "low"})
print("after answers", r2.mix["dominant"], r2.answers_applied)

# Waterbody ids are those of the CoRE Stack layers (renumbered in November 2026; the repository's example tehsils and
# a fresh fetch both carry the new ids). 4264443 is a 0.7 ha village pond at Athpahara in this MWS.
print(s.waterbodies(state="Jharkhand", district="Godda", tehsil="Basantrai")[:3])  # largest first (core-seft 0.4.4+)
wb_uid = "4264443"
w = s.analyse("waterbody", state="Jharkhand", district="Godda", tehsil="Basantrai", uid=wb_uid)
print(w.intro_note)
print(w.identity.get("type_label"), w.status, w.tehsil)

t = s.analyse("tehsil", state="Jharkhand", district="Godda", tehsil="Basantrai")
print(t.identity, t.mix["dominant"])

d = s.analyse("district", state="Jharkhand", district="Godda")
print(d.identity, d.mix["dominant"])

# scoring columns (variable names used in rules and signals, including computed shares and context)
row = s.data("mws", state="Jharkhand", district="Godda", tehsil="Basantrai", id="12_313813")
print(row["f_crop"], row["rain_norm"], row["share_groundwater_irrigated"], row["ctx_aquifer"])
full = s.data("mws", state="Jharkhand", district="Godda", tehsil="Basantrai", id="12_313813", detail=True)
print(full["years"], full["crop_ts"])
wb_row = s.data("wb", state="Jharkhand", district="Godda", tehsil="Basantrai", id=wb_uid)
print(wb_row["k_fill"], wb_row.get("mws_f_crop"))
wb_full = s.data("wb", state="Jharkhand", district="Godda", tehsil="Basantrai", id=wb_uid, detail=True)
print(wb_full["years"], wb_full["k"])

# village: census code; the micro-watersheds it falls in
v = s.analyse("village", state="Jharkhand", district="Godda", uid=357120)
print(v.intro_note)
for m in v.mws:
    print(m["uid"], m.get("share"), m.get("observed_stresses"))
dev = v.villages[0]["development"]
print("gaps", dev.get("gaps"), "far", dev.get("far"))

# HTML briefings only (not the cache). Cache stays at ~/core-seft-data. embed=False keeps files small.
page = s.report("mws", state="Jharkhand", district="Godda", tehsil="Basantrai",
                uid="12_313813", persona="facilitator")
page.save("reports/mws_12_313813.html", embed=False)
wb_page = s.report("waterbody", state="Jharkhand", district="Godda", uid=wb_uid)
wb_page.save(f"reports/wb_{wb_uid}.html", embed=False)
bundle = s.report("village", state="Jharkhand", district="Godda", uid=357120, persona="officer")
bundle.save("reports/village_357120_officer/", embed=False)  # index.html + one HTML per overlapping MWS

# Pune / Daund is a second fetch. 3229891 is the 8.3 ha tank at Bhandgaon desilted in 2024 (30,736 m3), a work in
# data/registries/atecf_desilting.json. The first impact call downloads the registries from the repository on
# GitHub into <data_dir>/registries/ (s.fetch_registries() to check for updates). Without them, pass the work:
# intervention={"type": "desilting", "year": 2024, "volume_m3": 30736}.
imp = s.analyse("waterbody-impact", state="Maharashtra", district="Pune", tehsil="Daund", uid="3229891")
print(imp.get("source"), imp.get("message"))
for rec in imp.get("records") or []:
    print(rec.get("verdict"), rec.get("note"))
avg = s.analyse("waterbody-impact", state="Maharashtra", district="Pune", tehsil="Daund")
print(avg.get("average"), len(avg.get("records") or []), "records")   # the registered works of the cached tehsils

# predicted effect of a proposed pond, and which structures suit a site
p = s.predict_impact("new_pond", state="Maharashtra", district="Pune", tehsil="Daund", mws="18_63286",
                     type="farm_pond", area_ha=0.3, lined=True)
print(p.get("note"), p.get("predicted"))
suit = s.site_suitability({"slope_pct": 3, "stream_order": 2, "catchment_ha": 4,
                           "drainage_distance_m": 100, "land_use": "single kharif", "soil_group": "C"},
                          state="Maharashtra", district="Pune", tehsil="Daund", mws="18_63286", area_ha=0.3)
print(suit.note)
print([(x["structure"], x["verdict"]) for x in suit])
```

`kind="waterbody-impact"` returns a plain dict. For a waterbody: `waterbody` (id, type, area, MWS, location),
`records` (one per window: `single`, or `first` and `combined` when there are several works; each with
`pre_years`, `post_years`, `controls`, `effects` for W, RR and SR with the four estimators, placebos and
percentile, `verdict`, `reason`, `flags`, `quality_flags`, `note` and the `group` mean for the district and
type), `source` (`registry` or `supplied`), `screened` (whether a registry covers the district, so treated
waterbodies are kept out of the controls; without one every other waterbody is assumed untreated) and
`registries`. For a district or tehsil: `average` (n, mean, 95% range, likely gains and losses, the note) and
`records`. Registries are read from `<data_dir>/registries/` and, when running from a clone, the repository's
`data/registries/` (a file with the same id in `data_dir` wins). They are not in the wheel or the knowledge pack:
until CoRE Stack serves them through its API, the repository on GitHub
([`data/registries`](https://github.com/aaditeshwar/social-ecological-functional-types/tree/main/data/registries),
branch `main`) is the authoritative copy. When neither folder has a registry, the first `waterbody-impact` (or
waterbody) call with `fetch=True` downloads them; `s.fetch_registries()` checks for updates and downloads only files
whose content changed (`force=True` for all; `ref=` for another branch, tag or commit; `GITHUB_TOKEN` is used if
set). Where each file came from is in `<data_dir>/registries/source.meta`. A changed registry changes the impact
stamp, so the district's estimates are recomputed on the next call. Controls
come from every cached tehsil of the district plus the waterbody's own tehsil; fetch neighbouring tehsils first
for waterbodies near a tehsil edge. The first call in a district estimates every registered work there and saves
the estimates (see below); later calls, in this or a later session, read them. A district with no registered work
needs no estimation.

## Data dump

`s.fieldsheet(kind, state=, district=, uid=, out=None, optional=False)` (0.5.9+; or `core_seft.fieldsheet(...)`) writes an A4 PDF of one micro-watershed, waterbody or village for a field team: what the atlas shows beside its validation questions, with tick boxes and note lines, and a QR code to the atlas. Must-ask community questions are added where they fit without a new page (`community=False` leaves them out). `atlas_url=` sets the deployment the QR code opens and `extra=` adds custom fields (a dict, pairs or JSON text) in a box under the facts. It returns `{'path', 'pages', 'questions', 'left_out', 'scale', 'community', 'community_must_ask', 'bytes'}`. See [validation.md](validation.md#field-sheets-pdf). Needs the `print` extra (reportlab, matplotlib).

`s.data(kind, state=, district=, id=)` returns a JSON-serializable dict of one entity's scoring columns: the same names rules and signals read, including computed indicators, `ctx_*` classes and `share_*` mix shares. It uses the same locate/fetch path as `analyse` (`tehsil=`, `fetch=`, `answers=`, `recompute=`). `uid=` is an alias of `id=`. `kind="wb"` is `waterbody`. `detail=False` (the default) is that scalar dump; `detail=True` also returns annual and seasonal series and leftover record fields (dataset namespaces, yearly fill, zone of influence). It is still not the `analyse` envelope: no notes, questions or schemes.

```python
row = s.data("mws", state="Jharkhand", district="Godda", tehsil="Basantrai", id="12_313813")
print(row["f_crop"], row["rain_norm"], row["share_groundwater_irrigated"], row["ctx_aquifer"])
full = s.data("mws", state="Jharkhand", district="Godda", tehsil="Basantrai", id="12_313813", detail=True)
print(full["years"], full["crop_ts"], full["lulc"]["cropland_area"], full["hseas"]["et_kharif"])
wb = s.data("wb", state="Jharkhand", district="Godda", tehsil="Basantrai", id="4264443")
print(wb["k_fill"], wb["retention_kr"], wb.get("mws_f_crop"), wb.get("share_groundwater_irrigated"))
wb_full = s.data("wb", state="Jharkhand", district="Godda", tehsil="Basantrai", id="4264443", detail=True)
print(wb_full["years"], wb_full["k"], wb_full["zoi"]["cropping_intensity"])
```

An MWS dump has identity (`kind`, `id`/`uid`, state, district, tehsil, area), every non-series id from `knowledge/variables.json` (plus `rain_factor` and any other scalar in `ind`), `ctx_<dimension>` and `share_<system>`. With `detail=True` it also has `years`, series helpers (`crop_ts`, …), and the dataset aliases used in expressions (`lulc`, `ci`, `hydro`, `hseas`, `swb`, `drought`, `nrega`, …) as nested objects whose yearly columns are lists. A waterbody dump has the ids in `knowledge/waterbody/variables.json` (from `vars` and type fields) plus the home MWS columns (`mws_*`, `share_*`, `ctx_*`). With `detail=True` it also has `years`, `k` / `kr` / `krz` / `water_area`, `zoi`, centroid, villages and the other record fields.

With `detail=True`, yearly series are lists of numbers aligned with `years` (before 0.5.4 they came out as text).

## Tables across places

`s.table(...)` returns one flat table of micro-watersheds or waterbodies over several places, built from the same saved results as `data()` and `analyse()`. `s.places()` lists what is cached, and `s.schema(...)` describes the table's columns.

```python
s.places()                                   # [{state, district, tehsil, mws, waterbody}, ...] of every cached tehsil
T = s.table("mws", ["Godda", ("Maharashtra", "Pune", "Baramati")])          # pyarrow.Table, one row per MWS
Y = s.table("mws", "Godda", grain="year", as_="polars")                     # one row per MWS and year
S = s.table("mws", "Basantrai", grain="season", as_="pandas")              # one row per MWS, year and season
C = s.table("mws", "Pune", conditions=True, columns=["dg_share", "groundwater.over_extraction__holds"])
W = s.table("waterbody", "Godda", grain="year")                            # water_area, k, kr, krz by year
cols = s.schema("mws", "year", "Godda")      # [{name, dtype, unit, label, description, group, values, expr, source}]
```

- **places**: `None` (everything cached), or one or a list of a district, tehsil or state name, `(state, district)` or `(state, district, tehsil)`. Names are matched without regard to case, spaces or underscores. A name that is a district in two states (Aurangabad) needs `(state, district)`. A miss raises `CacheMiss` naming the closest cached places (`('Pune', 'Pune')` → `('Maharashtra', 'Pune')`). `fetch=True` fetches an exact `(state, district[, tehsil])` that is not cached yet.
- **grain**: `entity` has the `data()` columns, with the id as `mws_id` (or `wb_id`). `year` has one row per entity and agricultural year, with each yearly series as a number column named as in SEFT expressions (`hydro.precipitation`, `drought.moderate`, `ci.cropping_intensity`, `hseas.et_kharif`). It also has every series variable of `variables.json` under its id: `crop_ts` (net cropped area), `irr_ts` (area cropped outside kharif, not irrigated area) and `dbl_ts` (double and triple cropped area), each the sum of its `ci.*` parts. `nrega_present`, a 0/1 flag marked as a series, is one value per micro-watershed and stays off the year grain. `season` (MWS only) has one row per entity, year and season (`kharif`, `rabi`, `zaid`), with `hseas.precipitation`, `hseas.et`, `hseas.runoff`, `hseas.delta_g`, `hseas.g` and `swb.area`. Every grain carries `state`, `district`, `tehsil`, `tehsils`, `ctx_*`, `share_*` and `dominant_system`, so yearly work needs no join back. Waterbody years run to 2025, MWS years to 2024.
- **year** is the agricultural year keyed by its first calendar year: 2017 is 2017-18. Datasets with calendar-year labels (land use, kharif drought, NREGA works) are placed on the agricultural year that starts in that calendar year. The table metadata (`year_note`) says the same.
- **A micro-watershed that crosses tehsils** is one row per district: `tehsil` is its main tehsil and `tehsils` lists all of them. Asking for a tehsil matches on `tehsils`, so border micro-watersheds are kept.
- **conditions=True** adds the SEFT outcome of every rule and pathway: `<id>__holds` (true when triggered, null when it cannot be judged), `__status`, `__intensity`, and for MWS `__severity` and `__posterior`. `signals_on` lists the signals that fired as `{id, kind, grade}`. These are the results `analyse()` reports, not a new scoring.
- **columns=[...]** keeps those columns plus the keys. An unknown name raises `UnknownColumn` with the nearest names by spelling. The error also says when the name is a column of another grain (`hydro.precipitation` on the entity grain), or a category value rather than a column (`canal_present` → `ctx_canal == 'canal_present'`).
- **as_**: `arrow` (default), `polars`, `pandas` or `rows`.
- **Speed**: each district's table is saved under `computed/<state>/<district>/table_*.parquet`. It is used again while the district's saved results and the library version are unchanged, so a new process loads Godda and Pune (1,493 micro-watersheds) in under a second.

`schema()` builds its rows from `variables.json`, `contexts.json`, `archetypes.json` and the table itself, so it matches the data. `values` lists the categories present in those places (for example `ctx_aquifer`: `alluvium`, `hard_rock`).

Module-level `analyse(...)` is the same after `core_seft.configure(data_dir=..., api_key=...)`.

Every call needs **state and district** (CoRE Stack spelling). Tehsil is required for `kind="tehsil"`. For MWS and waterbody, pass **both** `tehsil=` and `uid=` — that is the call that downloads one tehsil on a miss. Omitting `tehsil=` still works if that uid is already in `data_dir`. `analyse` never searches India for a uid. CoRE Stack tehsil layers overlap: a waterbody fetched under `tehsil="Basantrai"` may be assigned to a neighbour (the polygon that holds its centre). Lookup is by `uid` across the district, so that still returns the waterbody; `r.tehsil` is the assigned tehsil. When that tehsil's layers are not cached, the waterbody is kept for such lookups only (marked `outside_run`, its tehsil spelled as in the locations files) and left out of tehsil and district summaries, the year reference, the pools and the atlas bundles; it is counted once its own tehsil is fetched.

`fetch=True` (default): download **and cache** any missing tehsils, then score. The grain is **tehsil** for `kind="tehsil"|"mws"|"waterbody"`, and **all tehsils of the district** for `kind="district"`. `fetch=False` raises `CacheMiss` instead of hitting the network. A waterbody query may also fetch GeoServer layers for that tehsil (`Session(waterbody_source='api')` uses Waterbody APIs v2 instead). District queries do not fetch waterbodies unless `include="waterbody"`.

The raw cache default is GeoParquet under `<data_dir>/store/` (`Session(store='parquet')`, also the environment variable `SEFT_STORE`). `Session(store='json')` reads the per-dataset JSON under `<data_dir>/raw/` instead. Fetch writes parquet only unless `store='json'`; tehsils that have not been migrated keep loading from JSON.

## Where results are kept, and refreshing them

The library computes a district's results once and keeps them in two layers:

| Layer | Where | Lives | Holds |
|---|---|---|---|
| Saved results | `<data_dir>/computed/<state>/<district>/mws.parquet`, `waterbody.parquet`, `impact.json.gz` (each with a small `<part>.stamp.json`, so checking whether a result is current does not open it) | on disk, across sessions | the district's scored MWS (with villages and clusters), its built and scored waterbodies, and the estimates for its registered works |
| Memory | the `Session` object (`s._mws`, `s._wb`, `s._imp`: Python dictionaries keyed by state and district) | until the object is discarded or the kernel restarts | the same results once read or computed, so repeat calls take milliseconds |

On a request the library looks in memory, then in the saved files, and computes only when neither is up to date.
Results are computed per district over **every cached tehsil of it**, whatever the request asks about: a district's
rainfall normal, village aggregates and waterbody year reference depend on the tehsils loaded, so this gives the same
numbers as the atlas for the same cache. A request for one MWS or tehsil returns the part of the district result it
needs. The atlas commands (`run`, `wb-run`) write the same files, so a cache built with them is ready for the
library. With `data_dir="data"` in this repository, both use `data/computed/`.

Each saved file carries a stamp of what it was computed from: the tehsils and the modification time of their raw
files, a hash of the knowledge pack (its rules and its pools), a hash of the `seft` code and, for impact, of the
registries. When any of these changes (a re-fetched tehsil, a new tehsil in the cache, an edited or refreshed
knowledge pack, recomputed pools, a newer library) the file is out of date and is recomputed when next needed;
nothing has to be cleared by hand. Saved results never include community answers: `answers=` re-scores a copy.

| Method | What it does | Command-line counterpart |
|---|---|---|
| `s.waterbodies(state, district, tehsil=None)` (0.4.4+) | the waterbodies in the cache (largest first: `uid`, tehsil, type, area, status, home MWS), the ids to pass to `analyse` and `predict_impact` | |
| `s.fetch_registries(force=False, ref=None)` | download the intervention registries from GitHub into `data_dir/registries` (only changed files) | |
| `s.status(state, district)` | for each part (`mws`, `waterbody`, `impact`): the cached tehsils, `up to date` or why not, when and by what it was computed, whether it is in memory | `audit` (for the raw cache) |
| `s.update(places=None, parts=..., tables=True, force=False, check=False)` (0.5.7+) | bring every cached district (or the districts and states named) up to date: compute only the stale parts and rebuild the saved district tables; `check=True` only reports. Returns one row per district with the state of each part before and after | `update` |
| `s.recompute(state, district, parts=...)` | recompute and save from the raw cache and the current knowledge pack, whatever the stamps say | `run`, `wb-run`, `impact-run` |
| `s.refresh(state, district, tehsils=None)` | download the district's tehsils again (waterbodies too when cached), then `recompute` | `fetch --force` + `run` |
| `s.fetch_tehsils(..., force=True)`, `s.fetch_district(..., force=True)` | download again; the saved results become out of date | `fetch --force` |
| `s.analyse(..., recompute=True)`, `s.report(..., recompute=True)` | ignore the saved results of that district for this call | |
| `s.clear_memory(state=None, district=None)` | forget the in-memory layer (all, or one district); files stay | |
| `s.refresh_knowledge()` | install the bundled knowledge pack in `data_dir/knowledge`; saved results stamped with the old pack are recomputed when next needed | |

Recomputing the pools themselves (`run --update-pools`) needs every pools district and stays a command; the
library sees the new pools through the knowledge stamp.

```python
s = Session(data_dir="data")
s.status("Maharashtra", "Pune")       # {'mws': {'tehsils': [...], 'state': 'up to date', ...}, 'waterbody': ..., 'impact': ...}
s.recompute("Maharashtra", "Pune")    # after editing knowledge/ (or just let the next call do it)
s.refresh("Maharashtra", "Pune")      # CoRE Stack regenerated its data: download again and recompute
s.update()                            # after a new knowledge pack or library: every cached district, stale parts only
```

On the command line, `python -m seft.cli update` does the same for the cache in `CORE_SEFT_DATA` (else `data/`):
`--check` lists what is stale and why, names after it limit it to those districts or states, `--force` recomputes
everything, `--parts` and `--no-tables` narrow it. Run it after pulling a new knowledge pack or library, or after
fetching new tehsils, so that programs using the library read saved results instead of computing on first use.

### Every unit of a tehsil in one call

For a map or a list that shows every micro-watershed, village or waterbody of a tehsil,
`s.tehsil_entities(kind, state=, district=, tehsil=)` returns them all at once from the district's saved results
(0.4.4+). Each row carries the same intro note as `analyse` for that unit, the fields the note was written from
(`note_fields`, the values its rules and placeholders read), and the stress or rule outputs with their intensities.
Questions, Commons Connect forms and intervention suggestions are left out; `analyse` one unit for those. It returns
`{'kind', 'state', 'district', 'tehsil', 'library_version', 'knowledge_version', 'n', 'entities': [...]}`, plain JSON.

| `kind` | One row per | Row fields |
|---|---|---|
| `"mws"` | MWS touching the tehsil: its home MWS first (`in_tehsil: "home"`, the ones `analyse("tehsil")` counts; `n_home` in the header), then those straddling in from a neighbouring home tehsil (`"shared"`) | `uid`, `in_tehsil`, `tehsil` (home), `tehsils`, `area_ha`, `n_villages`, `intro_note`, `note_fields`, `observed_stresses` (present ones: status, intensity, severity, posterior, band, positive pathways, public note), `pathways` (every applicable stress rule: status, intensity, severity, posterior, band, `signals_on`, `signals_unknown`), `signals` (those rules read: on, grade, value, threshold, severe threshold, basis), `notes`, `mix`, `context`, `production_systems`, `schemes`, `atlas` |
| `"village"` | village whose census tehsil is this one | `uid`, `name`, `tehsil`, `area_ha`, `intro_note`, `note_fields`, population (total, ST, SC), `literacy_rate`, `development` (`gaps`, `far`, `n_themes`), `mws` (each listed MWS: share, ha, largest, its intro note, its triggered stresses with intensity), `centroid`, `atlas` |
| `"waterbody"` (or `"wb"`) | waterbody whose centre lies in the tehsil, largest first | `uid`, `name`, `tehsil`, `type`, `type_label`, `status`, `area_ha`, `home_mws`, `stream_order`, `lon`, `lat`, `villages`, `recorded_works`, `intro_note`, `note_fields`, `rules` (every rule: status, `on`, intensity, posterior, band, severe, public note when on, and the signal and role values it reads), `roles`, `schemes` |

**Status, intensity, posterior and band.** `status` is what the data say: `triggered` (the rule's condition holds),
`not triggered`, `unknown` (an input is missing) or `not applicable` (the rule does not apply to this unit or
waterbody type). `intensity` (0-100) is how strongly the data show it. `posterior` is the probability that the
stress (or opportunity) is really present: the data result sets a prior, 0.60-0.90 when triggered rising with
intensity, 0.15-0.35 when not, 0.40 when unknown, pulled toward 0.5 for rules marked lower-confidence; community
answers (`answers=` in `analyse`) then multiply its odds by each answer's likelihood ratio. Without answers the
posterior is that prior. `band` names the posterior: `confirmed` (0.8 or more), `likely` (0.5), `uncertain`
(0.25), `unlikely` (below). A stress counts as present (in notes, scheme and intervention matching) at 0.5 or
more. For an MWS's observed stresses the posterior is that of its most probable rule. The settings are in
`knowledge/questions.json` and `knowledge/waterbody/questions.json` (`assessment`).

```python
M = s.tehsil_entities("mws", state="Jharkhand", district="Godda", tehsil="Basantrai")
for m in M["entities"]:
    print(m["uid"], [(o["label"], o["intensity"], o["band"]) for o in m["observed_stresses"]])
V = s.tehsil_entities("village", state="Jharkhand", district="Godda", tehsil="Basantrai")
W = s.tehsil_entities("waterbody", state="Jharkhand", district="Godda", tehsil="Basantrai")
print([(w["uid"], w["type"], [r["id"] for r in w["rules"] if r["on"]]) for w in W["entities"][:5]])
```

A village's micro-watersheds can lie in a neighbouring tehsil; those not in the cache are listed with an `error`
(fetch that tehsil for them). For Basantrai (14 MWS, 85 villages, 211 waterbodies) the three calls take about
0.3, 0.4 and 1 s (kinds mws, village, waterbody) once the district's results are saved.

How long a first request takes is mostly the district's size: about 5 to 20 seconds for a district of a few
tehsils, a minute or two for a large one (Pune's ten tehsils: 1,238 MWS and 11,000 waterbodies). Reading saved
results takes about a second for a small district.

## Result fields

Every kind includes `kind`, `state`, `district`, `library_version`, `knowledge_version`, `identity`, `notes`, `evidence`, `questions`, `answers_applied`, `interventions`.

| Field | MWS / waterbody | District / tehsil |
|---|---|---|
| `intro_note` | Short introductory note: for an MWS its system mix, contexts, likely stresses, opportunities and schemes; for a waterbody its type, size, water presence, trend, likely uses, stresses and recorded interventions | Size, system mix, common contexts, the most common stresses and opportunity, the scheme matched most often |
| `identity` | Area, canals, villages count; waterbody also has type label, description, coordinates, stream order | Counts and area |
| `context` | Classes with labels (rainfall, aquifer, terrain, …); waterbody copies the **home MWS** | Distribution of classes |
| `mix` | System shares, labels, dominant, present | Area-weighted mean shares |
| `production_systems` | Production systems the atlas finds present | — |
| `villages` | Census cluster (name, population, overlap), ranked like Explore | — |
| `schemes` | Matched schemes with names, level, components, because | Schemes that match often (count / share) |
| `interventions` | Suited then possible; stresses addressed, `what`, `where`, landscape, caution, schemes | Interventions suited in many MWS (count / share) |
| `questions` | Atlas questions with `show_if` true, ranked by **must-ask** (`score` 0–100, `band` must/useful/skip, `why`) | `[]` |
| `commons_connect` | Commons Connect inform questions (landscape + resource mapping + planning on an MWS; waterbody form on a waterbody), same must-ask scores as the field-visit tab | — |
| `validation` | Questions that test the diagnosis (`knowledge/validation.json`, `knowledge/waterbody/validation.json`), filled for what this result shows, as the atlas's *Validate the diagnosis* block: `id`, `layer`, `item` (the stress, intervention, theme or service a repeated question is about), `text`, `options` (`id`, `label`, `score`), `note`, `grades`, `rank` (position within the layer, by priority) and `band` (`ask` or `optional`; apps can fold optional ones as the atlas does). MWS, waterbody and village. Record-only: answers are not taken by `analyse`; return them in the format of [validation.md](validation.md) | `[]` |
| `must_ask_summary` | Counts of must / useful / skip for atlas and Commons Connect | — |
| `diff` | After `answers`: status / posterior / schemes / interventions that changed | — |
| `waterbodies` | MWS with `include="waterbody"`: `n_waterbodies` and `note` for the waterbodies whose home is this MWS | When waterbodies are cached (or `include="waterbody"`): counts, rule rates and `note` on the waterbodies of the district or tehsil |

Must-ask scores use the same rules as `seft.priority` and the Explore / Commons Connect tabs (`knowledge/commons_connect.json` → `priority`). Bands: **must** ≥ 60, **useful** ≥ 30, **skip** below that. `detail="summary"` omits Commons Connect questions in the skip band; `detail="full"` keeps them. Apps should treat skip-band atlas questions as collapsed, as the page does.

The notes come from the rules in `knowledge/notes.json` (MWS, tehsil, district) and `knowledge/waterbody/notes.json` (waterbody, and the waterbodies of an MWS, tehsil or district), rendered by `seft/intro_notes.py`, which mirrors the atlas page: the same data and answers give the same note. For farm and headwater ponds the waterbody note also says whether the pond's water looks lined or unlined and whether it is a new pond (first wet from 2019), from `seft.impact.farmpond.note_fields` and the thresholds in `knowledge/impact/farmponds.json`; the effect of new ponds on cropping is computed by `impact-farmpond` and shown in the atlas, not by `analyse`. A tehsil query fetches only that tehsil's waterbodies, so they are those whose centre lies inside the tehsil boundary (`seft/wb/run.py` `dedupe`); a waterbody listed only in a neighbouring tehsil's response is counted in the atlas but not here.

`r.to_dict()` is JSON-safe. `detail="full"` adds not-applicable rules and every indicator.

## Villages

A village lists every micro-watershed that holds at least 10% of its area, and always the one that holds the most (`knowledge/villages.json`: `min_share`). The village's area is the sum of its intersections with the district's micro-watersheds (CoRE Stack `mws_intersect_villages`); outlines come from the `get_village_geometries` API.

- `analyse("village", state, district, uid=<census code>)` returns `intro_note` (template `note` in `knowledge/villages.json`), `identity` (name, tehsil, area, atlas link, the rule), `villages` (the village's census, livestock, Mission Antyodaya and facilities profile, and `development`: the survey's own high/medium/low rating of each development theme by group, themes rated low as `gaps`, household figures, and road distances to services with those beyond their limit as `far`), `mws` (each listed micro-watershed with its share, hectares, whether it is the largest, its own intro note and flagged stresses, and its atlas link) and `outline`. Community questions and answers stay with each micro-watershed; `validation` holds the village's own questions (whether each Mission Antyodaya gap and far service still holds, and whether each flagged stress affects the village).
- `report("village", ...)` returns a `ReportBundle`: `index.html`, the village (its note, a map of the village over land use with its micro-watersheds, each clickable, who lives there, its development profile and distances to services), plus one report per micro-watershed (`mws_<uid>.html`) for the chosen persona. The pages link to one another; the village rows of each micro-watershed report link back to the village page or to the atlas. `bundle.save("kapeta/")` writes them (maps embedded unless `embed=False`).
- Village names in any micro-watershed report link to the village's page in the atlas.

```python
r = s.analyse("village", state="Jharkhand", district="Godda", uid=357120)
dev = r.villages[0]["development"]
print(dev["gaps"], dev["far"])           # themes rated low; services beyond their limit

bundle = s.report("village", state="Jharkhand", district="Godda", uid=357120, persona="officer")
bundle.save("kapeta_officer/")           # index.html + mws_<uid>.html, linked
```

The atlas carries the selection in its address: `?atlas=vl&district=Godda&tehsil=Basantrai&village=357120` (and `?atlas=ws&district=…&mws=…`, `?atlas=wb&district=…&wb=…`). In a claude.ai artifact, where only an anchor reaches the page, the same selection is written as `#v-godda-357120`, `#m-godda-12-313813` or `#w-godda-<waterbody>`.
- Data: the village datasets come with `python -m seft.cli fetch` as before (README, "Data and commands"); `fetch` now also caches the village outlines per tehsil (`data/raw/<state>/<district>/<tehsil>/village_geometries.json.gz`). Without them `analyse("village")` still works but returns no `outline`, and the report map has no village boundary. `run` writes the Village Atlas bundles (`data/computed/atlas/v_<district>.json`) next to the district bundles.
- Parcels without a census code (detached *kita*, *arazi*, *chak* parts) have no census or intersection data and are not listed.

## Report

A briefing for one micro-watershed or waterbody. It calls `analyse` (same scoring, same `answers=`) and returns a JSON spec a small JS renderer draws. Maps are GeoServer WMS **GetMap images** (plus an SVG outline), so a `file://` page works; OpenLayers canvas tiles do not, because browsers treat that origin as `null` and block CORS. If the image fails, the notes and stats remain.

```python
page = s.report("mws", state="Jharkhand", district="Godda", tehsil="Basantrai", uid="12_313813",
                persona="facilitator")   # or "expert" | "officer"
page.to_dict()    # spec: intro, chapters, maps, questions
open("bardez.html", "w", encoding="utf-8").write(page.to_html())
```

`kind` is `mws` or `waterbody`. Default persona is `facilitator` (first four stresses open; the rest stay on the page behind “See more…”). Pass the same `answers=` as `analyse` to get a **new** page, not a patch. Layer names and legends live in `knowledge/report/` (not fetched from STAC per tehsil). Water security is one observed stress with several causal pathways: groundwater change is one value per micro-watershed, so that map shows the **tehsil** with this unit outlined; recurrent kharif drought masks land use to single-kharif cropland; rabi irrigation shortfall masks to single non-kharif and double crop; drinking water and waterbody issues mask to seasonal water. A waterbody’s fill series is a chart, not a single-colour polygon; its working landscape is the LULC raster framed on the zone of influence. Village vulnerability is map-less; Census composition is shown as a table (ST/SC/other bars, literacy), in the style of the CoRE Stack village report. The HTML does not include the API key.

**Saving with the maps inside.** `report(..., embed_maps=True)` fetches every map image from GeoServer once and puts it in the page as a data URI, so the HTML shows its maps offline, when e-mailed, and in viewers that block outside images (file previews, claude.ai artifacts). Run it where `geoserver.core-stack.org:8443` is reachable; an image that fails keeps its live link, and `spec["embed_stats"]` counts both. `page.save(path)` writes the page (embedding then if the report was not made with `embed_maps`); `page.to_html()` without embedding gives a small page that loads the maps live.

**Personas** (`knowledge/report/personas.json` lists each persona's sections in order):

- `facilitator` — a landscape steward who knows the area but not the data, and uses the report to open a conversation with the community and then work in Commons Connect. Plain text on what people may be living with (the causal graph's *interpretation*, signal ids removed), one number per stress with the tehsil mean and no thresholds, *Ask the village* under each stress (questions that bear on it), works split into supply side and demand side, and **Next steps in Commons Connect**: geotag the water assets, mark the ones whose water record suggests maintenance (numbered on a map), find sites for new structures (siting rules of suited works, with the harvesting/recharge zone map), and the Commons Connect fields to fill first.
- `expert` — a hydrology or ecology expert preparing a visit and advising donors. **Hydrogeology at a glance** (setting, rainfall, runoff, ET/P, ΔG, well depth, stage of extraction, surface water against the tehsil; terrain with drainage, tehsil ΔG), each pathway with its rationale and the signals that fired with their thresholds, **Recce sites** (waterbodies whose record triggered a rule, with intensities, numbered on a map), **What to ask on the visit** (ranked questions with why they matter), strategies with the pathways they address, siting, cautions and where they have worked, and **Data gaps** (signals that could not be evaluated).
- `officer` — a block or district officer. Key stresses with their spread in the tehsil, works with the schemes that fund them, **NREGA works already done** (seven categories, 2017–24, per 1,000 ha against the tehsil mean, by year, and the geotagged Bhuvan assets on a map coloured by category), who lives here with Mission Antyodaya household figures (piped water, kuccha houses, SHGs, forest produce, FPOs, bank distance), and **Underserved areas in the tehsil** (micro-watersheds that share this unit's stresses, have fewer NREGA water works than the tehsil median, and lower literacy or an ST and SC share of 30% or more).

Waterbody reports follow the same personas: plain notes and Commons Connect steps (geotag, mark for maintenance, fields to fill) for the facilitator, the rule's rationale for the expert, schemes for the officer. The unit's intro note is shown once, at the top of the page.

**How the maps are chosen.** Each map shows the land a stress is likely to hit, not a whole layer:

- *Class masks.* `keep_values` keeps only the relevant classes of a raster (e.g. single-kharif cropland, rabi and double crop, tree loss to crops, fields that lost a season, new built-up). Classed rasters are always drawn with the legend's colours, because GeoServer's default styles do not match the class legends.
- *Intersections.* A layer with `intersect` is kept only where every mask layer has a kept class, e.g. single-kharif cropland ∩ uplands and slopes (`sk_upland`), cropland ∩ steep land (`crops_steep`), cropland and settlements ∩ valleys and flats with drainage lines (`exposed_lowland`), CLART recharge zones ∩ open land. The intersection is done per pixel in the browser (canvas `destination-in`; GeoServer at :8443 sends CORS headers), and the page states the mapped share of the unit (“Mapped: 18% of this unit”). If the images cannot be combined, the unclipped layer is shown with a note. A grey terrain `context` sits underneath; `overlays` (waterbody outlines, drainage, canals) are drawn on top, unclipped.
- *Signals choose the map.* `chapters.json` `pathway_maps` gives each pathway a list of rules `{slot, when, unless, maps, why}`; in each slot the first rule whose signals are on wins (slot 0: where in the unit; slot 1: a tehsil context map such as groundwater change or drought weeks). For example groundwater over-extraction shows rabi/summer cropping on valley floors in hard rock and all rabi/summer cropping elsewhere, plus the tehsil ΔG map when the block stage or the MWS storage signals fired; kharif drought shows single-kharif fields on uplands when runoff loss or slope fired (not on a flat MWS); tree-cover loss shows only trees-to-crops when forest-to-farm fired.
- *Signal stats.* Each pathway lists the signals that fired with their value, the threshold that flagged them (above/below, severe), whether the threshold is a pooled percentile, and the tehsil mean.
- *Systems.* “How the land works” shows up to three present production systems, each as a land-use × terrain combination (`system_maps`: rainfed dryland = single kharif on uplands; rainfed rice = single kharif in valleys and flats; tank-irrigated = rabi cropping in valleys under waterbodies; forest fringe = trees on uplands; tree crops = trees on flats; pastoral = commons on uplands; peri-urban = new built-up), with its share and indicators (`system_stats`).


## Predict impact and site suitability

```python
import core_seft as cs

# a proposed farm pond in a micro-watershed (or lat=/lon=, or waterbody= for an existing one)
p = cs.predict_impact("new_pond", state="Maharashtra", district="Pune", tehsil="Daund", mws="18_63286",
                      type="farm_pond", area_ha=0.3, lined=True)
p["predicted"]            # cropping intensity around the pond, percentage points
p["group"], p["similar"]  # the fifth of assessed ponds it falls in (mean, 95% range, p10-p90) and the most similar ponds

# desilting an existing waterbody
d = cs.predict_impact("desilting", state="Maharashtra", district="Pune", tehsil="Daund",
                      waterbody="3229891", volume_m3=5000)   # the Bhandgaon tank
d["predicted"], d["range95_single"]   # weeks of water a year

# which structures suit a site, with predicted impact where the model covers the structure
s = cs.site_suitability({"slope_pct": 3, "stream_order": 2, "catchment_ha": 4, "drainage_distance_m": 100,
                         "land_use": "single kharif", "soil_group": "C"},
                        state="Maharashtra", district="Pune", tehsil="Daund", mws="18_63286", area_ha=0.3)
[(x["structure"], x["verdict"]) for x in s]
```

* **`predict_impact("new_pond", ...)`**: types `farm_pond`, `headwater_pond`, `onstream_tank`,
  `village_pond` (the last two exploratory; river reaches, small on-stream ponds and canal-fed waterbodies are not assessed). Inputs: where (`waterbody=`, `mws=` or `lat=`/`lon=`,
  with `tehsil=` to fetch only that tehsil), `area_ha=`, and if known `zoi_area_ha=`, `catchment_ha=`, `stream_order=`,
  `lined=` (farm ponds). The micro-watershed's cropping intensity, kharif drought, context and farming-system shares
  are looked up. Unknown sizes are set to the median of assessed structures and listed in `notes`. The model is a
  random forest per type fitted to the effects the atlas measured (imputation estimates, years up to 2022-23); the
  result gives the predicted effect, the fifth of assessed structures it falls in with their observed range, and
  the most similar assessed structures (same district first). A single structure varies by about 20 points from
  year to year, so read the ranges rather than the point value.
* **`predict_impact("desilting", ...)`**: `waterbody=` and `volume_m3=`. A linear model of the headline effect on
  weeks of water (size, depth of silt removed, catchment, stream order, rainfall zone, type) on the assessable
  works; it explains little of the variation (R² is reported), so the prediction stays close to the average and
  `range95_single` is wide.
* **`site_suitability(values, ...)`**: runs `slope_pct`, `stream_order`, `catchment_ha`, `drainage_distance_m`,
* **Summary notes.** Both calls also return a template-driven note, like the entity summaries: `predict_impact(...)["note"]` (templates `predict_new_pond` and `predict_desilting` in `knowledge/impact/notes.json`), and `site_suitability(...)` returns the same list of structures as before, each with a one-line `note`, plus the whole-site summary as `.note` (`.to_dict()` gives `{"note", "structures"}`; template `site_suitability`).
  `land_use` (single kharif, single non-kharif, double, triple, croplands, barren, shrub/scrub, trees/forest,
  built-up, water) and `soil_group` (A-D) against the site rules of the 19 structures in
  `knowledge/interventions.json`. Each structure gets suitable / suitable on the values given / partly suitable /
  not suitable / unknown, the missing inputs and each rule with its basis and sources. With `waterbody=` its stream
  order and catchment fill missing values. All 19 structures, percolation tanks included, are judged by their rules; only farm ponds (and the 5% and 30x40 models), check dams and community ponds also get a predicted impact, because only those match a type the impact assessment covers (farm ponds, headwater ponds / check dams, village ponds; on-stream tanks have no structure of their own in the rules). Point layers (slope, drainage distance, soil) are not fetched yet: pass
  them in.

**Models.** `core_seft/models/farmpond.json.gz` (about 0.4 MB: 100 trees per type as plain arrays, the cut points
and observed effects of each fifth, and the table of assessed structures) and `core_seft/models/desilting.json.gz`
(about 10 kB). Predicting needs numpy only. Rebuild them with the impact commands (over every impact district;
`impact-farmpond --examples` and a partial `impact-model` never replace them):

```bash
python -m seft.cli impact-farmpond   # new ponds and tanks: estimates, atlas bundles and farmpond.json.gz
python -m seft.cli impact-run        # desilting estimates and bundles (from the registries)
python -m seft.cli impact-model      # desilting.json.gz from the atlas's desilting bundles
```

The forest settings (trees, leaf size, folds) are `heterogeneity` in `knowledge/impact/farmponds.json`.

## Impact projection of planned works

`crude_projection(works, settlements=None, *, state=None, district=None, horizon=None, weights=None, fetch=True)` (0.5.11+) projects Commons Connect works ex-ante: increased recharge, drought-protected area, households, income, carbon from plantations, forests and commons, and other forest and commons services, per work and year, with village totals, a runoff-cap warning per micro-watershed and a caste-based equity index on demands and benefits. Each work's location is placed in its micro-watershed (landscape context); a maintenance work also takes the area of the CoRE Stack waterbody whose bounds hold it.

```python
r = core_seft.crude_projection([{"work_type": "Check dam", "length_ft": 40, "height_ft": 5, "lat": 24.945, "lon": 87.184, "year": 2026}],
                      state="Jharkhand", district="Godda")
r["works"][0]["first_year"]      # {'recharge_m3': ..., 'protect_ha': ..., 'income_inr': ...}
```

Fields of works and settlements, and the result: [impact_projection.md](impact_projection.md). Rules and constants: `knowledge/impact/projection.json`; method and citations: [report/SEFT-impact-projection.md](report/SEFT-impact-projection.md).

## Knowledge packs

Tehsils fetched on demand are listed in `data_dir/index.json` under their district with the role `coverage`: they are scored with the published pools in the knowledge pack (`pools.json`, whose `provenance` names the districts and tehsils the pools were computed over and when their data were fetched) and never change them. The atlas's own location roles (`pools`, `groundtruth`, `coverage`), the example tehsils kept in git and the `fetch` / `run` commands and their options are described in one place in the README, "Data and commands".

`s.knowledge_version` and `s.library_version` are stamped on every result. `s.refresh_knowledge()` copies the bundled pack into `data_dir/knowledge/`. `s.refresh_knowledge("1.4.0")` tries the matching GitHub Release zip.

Pools (percentile thresholds) always come from the pack, never from the caller’s one district.

How notes and questions are authored: [knowledge/README.md](../knowledge/README.md) and [knowledge/waterbody/README.md](../knowledge/waterbody/README.md).

## Names

State, district and tehsil strings must match CoRE Stack `list_tehsils` (including hyphens such as `Mulshi-Paud`).
`get_active_locations` is only the Commons Connect field subset; the library does not require a tehsil to be on
that list. Pass `tehsil=` to fetch one tehsil; `analyse("district", ...)` / `fetch_district` use `list_tehsils`
for districts that are not in the atlas locations files.

## Sample notebooks

Under `notebooks/` (repo only, not required on `pip install`):

1. `01_analyse_mws.ipynb` — mix, **intro_note**, notes, answers/diff, **data** dump
2. `02_analyse_waterbody.ipynb` — type, roles, intro_note, **data** dump, **waterbody-impact**
3. `03_district_and_tehsil.ipynb`
4. `04_fetch_and_knowledge.ipynb`
5. `05_impact_and_predict.ipynb` — `predict_impact`, `site_suitability`
6. `06_report.ipynb` — `report()` HTML briefing

They use the example tehsils kept in git (`config/examples.json`): Basantrai, Mahagama, Pathargama and Sundarpahari in Godda; Bhor, Baramati and Daund in Pune for impact and prediction. `analyse("district", ...)` needs every tehsil of the district, so notebook 03 reports the miss unless `FETCH = True`. Keep `CORE_STACK_API_KEY` in the environment, never in the notebook file.

Use the same interpreter you installed into (the repo `.venv`). After `pip install -U core-seft` or `pip install -e .`, **restart the notebook kernel** — Python keeps the old `core_seft` in memory, and pack 0.3.0 will refuse library 0.1.x.

## Plan

The library contract and implementation phases: [core-seft-plan.md](core-seft-plan.md).
