# SEFT: social-ecological systems of micro-watersheds from CoRE Stack data

This repository turns CoRE Stack micro-watershed (MWS) and village data into:

1. **Indicators** per MWS: means, trends, variability and co-incident changes.
2. **Context classes**: rainfall regime, aquifer, terrain, groundwater category and canal access.
3. **A mixture of system archetypes** per MWS: rainfed dryland, rainfed sub-humid, groundwater-, canal- and tank-irrigated, forest fringe, tree crops, pastoral, peri-urban.
4. **Observed stresses and opportunities** per production system (agriculture, livestock and commons, forest, peri-urban, and the cross-cutting socio-economic system of households). Each observed stress is made of causal pathways: rules written over a library of system, stress and context signals, nested where they share a mechanism (`groundwater.over_extraction`), with an intensity from 0 to 100, a plain-language public note, and re-assessment with community answers.
5. **Matching central and state schemes**, and village clusters (each village goes to the MWS it overlaps most).

All logic and metadata sit in `knowledge/*.json`, so domain experts can review and edit them without touching code.
The repository keeps code, knowledge and configuration, plus the raw data of seven example tehsils, so a fresh
clone builds a working atlas in about half a minute without an API key (`python -m seft.cli examples`). The data of
every other tehsil, and every output, is built locally (see [Data and commands](#data-and-commands)).

## Documentation in this repo

* [knowledge/README.md](knowledge/README.md) — how to edit watershed indicators, contexts, archetypes, signals, rules, schemes and community questions.
* [knowledge/waterbody/README.md](knowledge/waterbody/README.md) — the same for the waterbody atlas (types, variables, signals, roles, rules).
* [config/README.md](config/README.md) — `locations.json` and the other locations files, `examples.json`, `datasets.json` and `counts.json`.
* [config/groundtruth/](config/groundtruth/) — labelled MWS (`final_ground_truth.json`), pathway map (`pathways.json`), [changes made](config/groundtruth/changes.md) and [pathway-by-pathway notes](config/groundtruth/suggestions.md).
* [docs/groundtruth.md](docs/groundtruth.md) — the ground-truth label file, how its pathways map to rules, and the `groundtruth` command.
* [docs/impact_projection.md](docs/impact_projection.md) — ex-ante impact projection of Commons Connect works (`python -m seft.cli crude_projection`, `core_seft.crude_projection`): recharge, drought-protected area, households, income and plantation carbon per work and village, the runoff-cap warning and the caste-based equity index; method and citations in [docs/report/SEFT-impact-projection.md](docs/report/SEFT-impact-projection.md); form changes it would use in [docs/commons_connect_requests.md](docs/commons_connect_requests.md), summarised for the CoRE Stack team in [docs/commons_connect_form_changes.md](docs/commons_connect_form_changes.md).
* [docs/validation.md](docs/validation.md) — questions that test the diagnosis in the field (`knowledge/validation.json`, `knowledge/waterbody/validation.json`), printable A4 field sheets (`python -m seft.cli fieldsheet`), and the format for returning their answers.
* [docs/core_stack_api_issues.md](docs/core_stack_api_issues.md) — CoRE Stack API caveats (CS-01 …) that affect watershed results.
* [docs/core_stack_waterbody_api_issues.md](docs/core_stack_waterbody_api_issues.md) — waterbody GeoServer layers (WB-01 …).
* [docs/waterbody_census_comparison.md](docs/waterbody_census_comparison.md) — how the Water Body Census fields were compared with the rules (they are never inputs).
* [docs/results/](docs/results/) — evaluation reports kept in git: ground truth (`groundtruth/`), the Water Body Census comparison (`census/`) and the impact reviews of the full sample (desilting, new farm ponds).
* [docs/core-seft-plan.md](docs/core-seft-plan.md) — plan for the `core-seft` library (analyse district / tehsil / MWS / waterbody).
* [docs/core-seft.md](docs/core-seft.md) — user README for the `core-seft` library (install, `analyse`, knowledge packs, notebooks).

## Data and commands

This section is the one place that explains what data the repository holds, where computed results are saved,
which command builds what, and what each option does. The per-command sections further down list the files each
command reads and writes.

### What is in git, and what is built locally

| Kept in git (inputs) | Built locally, gitignored |
|---|---|
| Code (`seft/`, `core_seft/`, `web/index.html`, `tools/`, `tests/`, `notebooks/`) | `data/raw/` for every tehsil except the examples (see [Space and time per tehsil](#space-and-time-per-tehsil-library-empty-cache)) |
| `knowledge/`, including the published pools `knowledge/pools.json` | `data/geo/geometry_raw.json` (geometry cache written by `fetch`) |
| `config/`: the locations files with their roles, `examples.json`, `datasets.json` | `data/computed/`: everything computed (below) |
| `data/registries/` (intervention registries), `core_seft/models/` (prediction models) | |
| `data/geo/`: `india_states.json`, `geoserver_backfill.json`, `geometry_examples.json` | |
| `data/raw/` and `data/store/` of the **example tehsils** (JSON plus GeoParquet) | `data/store/` for every other tehsil |
| Evaluation reports in `docs/results/`: `groundtruth/`, `census/`, the full-sample impact reviews | |

Everything in the right-hand column is rebuilt from the left-hand column, so git carries no copy of the CoRE Stack
data beyond the examples, and no results. The atlas page is an example of what the library computes; it is not a
data download, and the published atlas page is shared outside git.

### Where computed results are saved: `data/computed/`

Everything the commands and the `core_seft` library compute goes to `data/computed/` (for the library, the
`computed/` folder of its `data_dir`):

```
data/computed/
  <state>/<district>/mws.parquet        scored micro-watersheds (typed columns + record blob);
                                        villages, clusters and meta in mws_meta.json.gz
  <state>/<district>/waterbody.parquet  built and scored waterbodies (waterbody_meta.json.gz)
  <state>/<district>/impact.json.gz     impact estimates of the district's registered works (library)
  <state>/<district>/<part>.stamp.json what each file was computed from, read by status checks
  atlas/                                the atlas page's bundles (JSON): index, d_, v_ and waterbody/ (index, w_, impact, imp_, fp, fp_)
  impact/                               impact-run: records.json, averages.json, review.md; farmpond/ from impact-farmpond
  priority/, waterbody_answers/, ...    other command outputs (priority, wb-assess, rules-xlsx)
```

The per-district files are the results the library works from. `run` and `wb-run` write them for every district
whose locations match its cached tehsils; the library writes them the first time a district is asked about, and
both read them afterwards, so a second request takes about a second instead of minutes. Results are computed per
district over every tehsil of it in the cache, because a district's rainfall normal, village aggregates and
waterbody year reference are taken over its loaded tehsils.

Each file carries a **stamp** of what it was computed from: the tehsils and the modification time of their raw
files, a hash of the knowledge pack (so a change of rules or of the pools counts), a hash of the `seft` code and,
for impact, of the registries. A file whose stamp no longer matches is recomputed when it is next needed, so
re-fetching a tehsil, editing `knowledge/` or recomputing the pools never leaves stale results behind. The
library's `status()`, `recompute()`, `refresh()` and `clear_memory()` show and control this
([docs/core-seft.md](docs/core-seft.md)); on the command line, `run` and `wb-run` recompute a district's files.

**After a knowledge-pack, code or cache change, run `python -m seft.cli update`.** It brings every cached district's
saved results (and the district tables `Session.table` reads) up to date, computing only what is stale, so programs
built on `core_seft` (the KG server's `coredata`, notebooks) read results instead of computing them on first use.
`update --check` lists what is stale and why; `update Pune Godda` limits it to those districts or states;
`--force` recomputes everything; `--data-dir` (default `CORE_SEFT_DATA`, else `data/`) picks the cache. Any change
to `knowledge/*.json` or to `seft/*.py` makes every district stale. The library call is `Session.update()`.

### Space and time per tehsil (library, empty cache)

For a clean `data_dir` (parquet store, no leftover dataset JSON), one tehsil of about **100 MWS** and a few hundred
to ~2,000 waterbodies. First call is `Session.analyse(..., fetch=True)`.

| Step | What the library does | First time | Disk added | After a knowledge-pack update |
|---|---|---|---|---|
| **MWS fetch** | `get_tehsil_data` + GeoServer outlines + village geometries → `store/` parquet + `_response.json.gz` | **5–15 s** (~4 s data, rest geometry) | **0.8–1.5 MB** (parquet 0.5–1.2 + gzip 0.1–0.5) | none (cache reused) |
| **MWS score** | first `analyse("mws"\|"tehsil"\|"village")` writes `computed/.../mws.parquet` | **1–3 s** | **0.2–0.9 MB** | **1–3 s** (no download) |
| **Waterbody fetch** | layers (default) or APIs v2 → waterbody parquet; API also keeps `swb_response.json.gz` | **20–80 s** (15–70 s server + 5–12 s geometry) | **0.3–1.5 MB** typical; plains **2–3 MB** | none |
| **Waterbody score** | first `analyse("waterbody")` writes `waterbody.parquet` (MWS results must exist) | **1–3 s** | **0.3–1.0 MB** typical; village-heavy plains **~2 MB** | **1–3 s** |
| **Impact (registered works)** | first `analyse("waterbody-impact")`; GitHub registries once | **1–5 s** after waterbodies are scored | under **0.05 MB** (`impact.json.gz`) | **1–5 s** |
| **All of the above** | one tehsil, empty cache | **~30–100 s** (download is ~90% of it) | **~3–6 MB** typical | **~3–8 s** |

**Typical all-in: about 4 MB and about one minute on first use; a few seconds to rescore after a pack change.**

**How to read the numbers**

- **First `analyse("mws", tehsil=..., uid=..., fetch=True)`** is the MWS fetch + score row: **~10–20 s**, **~1–2 MB**.
- **First `analyse("waterbody", ...)`** also fetches MWS if they are missing, so from a clean slate it is the **30–100 s** total, not 20–80 s on top of a second full MWS download.
- **`analyse("waterbody-impact")`** is the registry/desilting estimator. Farmpond models are already in the package; `impact-farmpond` is a CLI rebuild, not part of `analyse`.
- Saved results are **one file per district**. A second tehsil in the same district grows those files; a pack update **rescores every cached tehsil of that district** (Pune’s ten tehsils: **~36 s** full `Session.recompute`, **~9 s** MWS-only, **~19 s** waterbody-only).
- `Session.table()` (or `s.update(..., tables=True)`) adds roughly **1–3 MB/tehsil** of `table_*.parquet`. Atlas JSON (`d_`, `w_`, `fp_`) is **not** written by the library.

**Spread in this cache** (parquet only): Bhor (115 MWS) **1.3 MB** store; Baramati (154) **1.9 MB**; Indapur (waterbody-heavy) **3.8 MB**; Basantrai (16 MWS) **0.6 MB**. Godda’s nine tehsils of saved results: **~1.5 MB/tehsil** including tables; Pune: **~3.8 MB/tehsil**.

**Clones from before December 2026** have the atlas in `web/data/` (with `.js` copies and CSV tables) and outputs in
`out/`; neither folder is used any more. Copy the atlas's JSON files (PowerShell; in bash use `mkdir -p` and `cp`):

```powershell
New-Item -ItemType Directory -Force data\computed\atlas\waterbody | Out-Null
Copy-Item web\data\*.json data\computed\atlas\
Copy-Item web\data\waterbody\*.json data\computed\atlas\waterbody\
```

or rebuild it with `run`, `wb-run`, `impact-run` and `impact-farmpond`. Once `python -m seft.cli atlas` shows both
atlases, delete `web/data/` and `out/`.

### The example tehsils

`config/examples.json` lists them, and `.gitignore` whitelists their raw cache (keep the two in step):

| District | Tehsil | Why it is there |
|---|---|---|
| Pune (Maharashtra) | Bhor | Western Ghats forest fringe |
| | Baramati | rainfed dryland with groundwater and canal irrigation; 11 assessed desilting works |
| | Daund | groundwater- and canal-irrigated; desilting works with likely gains; used by the `core_seft` impact and prediction examples |
| Godda (Jharkhand) | Basantrai, Mahagama, Pathargama | rainfed rice on the sub-humid eastern plateau (kharif drought, rabi shortfall); the tests and most notebooks use Basantrai |
| | Sundarpahari | forest (Paharia uplands) |

The two districts overlap the three samples the method draws on: both are in the **watershed pools** and the
**waterbody pools** (`pools` role in `config/locations.json` and `config/waterbody/locations.json`), and Pune is in
the **impact** sample (`config/impact/locations.json`, role `test`, with ATECF desilting works). Together they
show forest and farm systems, groundwater, canal and tank irrigation, desilting and new farm ponds, and stresses
from groundwater over-extraction to forest degradation. To ship another example (Amaravati would add Melghat forest
and the cotton belt), add its tehsils to `config/examples.json` and to the whitelist in `.gitignore`, and add
their geometry to `data/geo/geometry_examples.json`.

Results built from the examples alone differ from the full atlas wherever they depend on tehsils that are not
there: district summaries and `analyse("district", ...)` (which needs every tehsil of the district), the
district's rainfall normal, and impact estimates, whose controls are untreated waterbodies within 20 km among the
cached tehsils. Thresholds are the same, because every run uses the published pools.

### First steps after cloning

```bash
python -m pip install -r requirements.txt
python -m seft.cli examples        # about a minute, no API key: data/computed/ for the example tehsils
python -m seft.cli atlas           # serves the repository and opens the atlas page in a browser
python -m pytest -q                # the tests read the example tehsils
```

`examples` is `run`, `wb-run`, `impact-run` and `impact-farmpond`, each with `--examples`; it replaces the atlas in
`data/computed/atlas/` and saves the two districts' results. The atlas page reads its bundles over http, so open it
with `atlas` (or any static server at the repository root, then `/web/index.html`): browsers do not let a page
opened from disk read other files. The notebooks in `notebooks/` also run on the example tehsils.

On a web server (Apache, nginx), the page fetches `../data/computed/atlas/` relative to itself, so serve the
repository root and open `/web/index.html` under it. If the server maps a URL straight to `web/` (say
`Alias /seft /srv/seft/web`), `../` leaves that URL and the data 404; map the atlas folder as the page's `data/`
instead, before the `/seft` alias:

```apache
Alias /seft/data /srv/seft/data/computed/atlas
Alias /seft      /srv/seft/web
<Directory /srv/seft/data/computed/atlas>
    Require all granted
</Directory>
```

(or `ln -s ../data/computed/atlas web/data`, with `Options FollowSymLinks`).

On Windows, use `python -m pip` rather than `pip`. Windows Application Control often blocks `.venv\Scripts\pip.exe`. After `py -m venv .venv` and `.\.venv\Scripts\Activate.ps1`, run `python -m pip install -r requirements.txt`. If `python` is not on PATH in that shell, use `.\.venv\Scripts\python.exe -m pip install -r requirements.txt`. Set the API key in PowerShell with `$env:CORE_STACK_API_KEY = "..."` and, if needed, `$env:CORE_STACK_API_VERSION = "v2"`. These last only for that session.

### Modules, locations files and commands

There are three modules. Each has its own locations file (the worklist of districts and tehsils, with roles), a
command that downloads data and commands that compute results. Every command is `python -m seft.cli <name>`.

| Module | Locations file | Download | Compute | Writes (in `data/computed/`) |
|---|---|---|---|---|
| Watersheds and villages | `config/locations.json` | `fetch` | `run` | `<state>/<district>/mws.parquet`; `atlas/index`, `d_<district>`, `v_<district>` |
| Waterbodies | `config/waterbody/locations.json` | `wb-fetch` | `wb-run` | `<state>/<district>/waterbody.parquet`; `atlas/waterbody/index`, `w_<district>` |
| Impact (desilting, new farm ponds) | `config/impact/locations.json` and `data/registries/` | `wb-fetch` | `impact-link`, `impact-run`, `impact-farmpond` | `impact/`; `atlas/waterbody/impact`, `imp_<district>`, `fp`, `fp_<district>` |

The modules build on each other: a waterbody needs its home MWS's context (`wb-run` reads the saved MWS results,
and scores the MWS itself when they are missing), and the impact module needs the waterbody cache. So for any
district the order is `fetch`, `run`, `wb-fetch`, `wb-run`, then `impact-run` and `impact-farmpond`. Adding a
location to a module also adds it, as `coverage`, to the modules it depends on (`config/README.md`).

* **`fetch` / `wb-fetch`** download into `data/raw/<state>/<district>/<tehsil>/` (and geometry into
  `data/geo/geometry_raw.json`) and write the same tehsil as GeoParquet under `data/store/`. They need
  `CORE_STACK_API_KEY`; `wb-fetch` and `impact-build-registry` also need GeoServer on port 8443. `--source api`
  fetches waterbodies from the Waterbody APIs v2 instead (no port 8443). Cached files are skipped, so re-running
  only fills gaps; `--force` downloads again (the saved results of those tehsils then count as out of date).
  `audit` / `wb-audit` list what is missing; they read the cache and write nothing. A layers-based waterbody cache
  needs `wb-fetch --source api --force` to rebuild from the API (0.5.0); scores should match to two decimals.
  Fetch writes GeoParquet only by default (keeps `_response.json.gz` and `swb_response.json.gz`). `--json` also writes per-dataset JSON.
* **`run` / `wb-run` / `impact-run` / `impact-farmpond`** read only the cache, `knowledge/` and `config/`, never the
  network. They always recompute (they are how saved results are rebuilt from the command line). `run` refuses to
  start if a tehsil of its locations file is not cached, and names the command to fix it. `all` is `fetch`,
  `validate` and `run`; `wb-all` is `wb-fetch`, `wb-validate` and `wb-run`.
* **`update`** brings the saved results of every cached district (whatever locations file it came from) up to date
  with the current knowledge pack, code and cache, computing only the stale parts and rebuilding the district tables
  `Session.table` reads. Run it after pulling a new pack or library, after `--update-pools` or `--update-model`, or
  after fetching new tehsils; `update --check` lists what is stale and why (see "Where computed results are saved").
* **`add` / `wb-add`** write a district and its tehsils, with `--role`, into a locations file (names exactly as
  CoRE Stack's `get_active_locations` spells them). `--from FILE` adds every district of another locations file.
  Coverage tehsils added to a pools or ground-truth district go under `coverage_tehsils`, so its sample is unchanged.
* **`examples`** computes every module from the example tehsils (above); **`atlas`** serves the repository and
  opens the atlas page.

### Options

| Option | Commands | What it does |
|---|---|---|
| `--locations FILE` | `add`, `fetch`, `audit`, `run`, `all`, and the `wb-` equivalents | The worklist to use instead of the module's default locations file. Use a small file of your own to fetch and compute only some districts. |
| `--examples` | `fetch`, `audit`, `run`, `all`, `wb-fetch`, `wb-audit`, `wb-run`, `wb-all`, `impact-link`, `impact-run`, `impact-farmpond` | Only the example tehsils of `config/examples.json` (every locations file is cut down to them). `impact-farmpond --examples` does not replace the published prediction model. |
| `--merge` | `run`, `all`, `wb-run`, `wb-all` | Keep the atlas districts that this run does not cover. **Without it, the run's districts replace the atlas**: bundles of any other district are deleted from `data/computed/atlas/`. Use it whenever the locations file is smaller than the atlas you have, e.g. when adding a district from its own file. Saved per-district results are never deleted. |
| `--update-pools` | `run`, `all`, `wb-run`, `wb-all` | Recompute the percentile pools over the `pools` districts of the locations file (all must be cached), write them with their provenance to `knowledge/pools.json`, and score the run with them. Without it (the default) every run scores with the published pools, whatever districts it covers. Refused with `--examples`. Saved results of other districts become out of date (the knowledge pack changed) and are recomputed when next needed. |
| `--force` | `fetch`, `wb-fetch`, `all`, `wb-all`, `groundtruth` | Download again what is already cached. |
| `--source api\|layers` | `wb-fetch`, `wb-all` | Waterbodies from GeoServer layers (default) or the Waterbody APIs v2. |
| `--workers N` | `wb-fetch`, `wb-all` | Parallel tehsil waterbody API fetches (default 4). |
| `--only NAMES` | `fetch` | Only these datasets (comma-separated names from `config/datasets.json`; village outlines only if `village_geometries` is named). |
| `--answers FILE` | `run`, `all`; `wb-assess` | Re-assess with community answers saved from the atlas (results with answers are not saved as the district's results). |
| `--no-web` | `run`, `wb-run`, `impact-run`, `impact-farmpond` | Save the per-district results (and impact records) only, not the atlas bundles. |
| `--knowledge DIR` | `run`, `all` | Another knowledge folder (default `knowledge/`). |
| `--registry IDS`, `--no-link`, `--finalize-only` | `impact-run` | Only these registries; use the links already in the registries; rebuild verdicts, notes and averages from `data/computed/impact/records.json` without re-estimating. |
| `--partial` | `impact-model` | Fit the desilting model even if some impact districts have no bundle (otherwise refused, so a partial build never replaces the published model). |
| `--port`, `--no-browser` | `atlas` | Port of the local server (default 8000); do not open a browser. |
| `--store json\|parquet` | all commands | Raw cache backend. Default is parquet (`SEFT_STORE` overrides). `json` reads `data/raw/` only. |
| `--json` | `fetch`, `wb-fetch`, `all`, `wb-all` | Also write per-dataset JSON (default is parquet only; `_response.json.gz` is always kept). |
| `--no-json` | `store-migrate` | Drop per-dataset JSON after converting (keep `_response.json.gz`). |
| `--keep-json` | `store-migrate` | Keep the JSON files (the default on migrate). |

### Recipes

**Add a district of your own** (scored with the published pools, like any `coverage` district). Keep it in its own
locations file, so that `fetch` does not try to download the whole atlas:

```bash
export CORE_STACK_API_KEY=...       # never commit it
python -m seft.cli add   --locations config/yavatmal.json --state Maharashtra --district Yavatmal --tehsils "Darwha,Pusad,Arni,Digras"
python -m seft.cli fetch --locations config/yavatmal.json
python -m seft.cli run   --locations config/yavatmal.json --merge      # --merge keeps the districts already in the atlas
# its waterbodies too:
python -m seft.cli wb-fetch --locations config/yavatmal.json
python -m seft.cli wb-run   --locations config/yavatmal.json --merge
```

With the library alone, `analyse(..., fetch=True)` downloads the tehsils it needs and saves the results.

**Build the full atlas** (every district of the default locations files; hours, and GeoServer on port 8443):

```bash
python -m seft.cli fetch && python -m seft.cli run
python -m seft.cli wb-fetch && python -m seft.cli wb-run
python -m seft.cli impact-link && python -m seft.cli impact-run && python -m seft.cli impact-farmpond
python -m seft.cli impact-model     # desilting prediction model, after impact-run
```

**Change the pools sample** (thresholds change for every district):

```bash
python -m seft.cli add --state ... --district ... --tehsils "..." --role pools   # or remove a district's pools role
python -m seft.cli fetch
python -m seft.cli run --update-pools        # the default locations file, no --merge, so no district keeps old thresholds
python -m seft.cli wb-run --update-pools     # the waterbody pools are separate
```

Bump `knowledge/manifest.json` before releasing a knowledge pack with new pools.

**Refresh data that CoRE Stack has updated**: `fetch --force` (or `wb-fetch --force`) for the locations concerned,
then `run` / `wb-run`; in the library, `Session.refresh(state, district)`.

**After editing `knowledge/`**: `validate` (and `wb-validate`), then `run` / `wb-run` with the locations you have
(`--examples` in a fresh clone). Saved results stamped with the old knowledge are recomputed when next needed.
Text-only changes to interventions: `refresh-knowledge`. Without any raw cache, `python -m seft.rescore` re-scores
the atlas in `data/computed/atlas/` from the indicators stored in its bundles.

### Location roles and the pools

Every district in a locations file carries `roles`, which say what it is for:

| Role | Meaning | Districts now |
|---|---|---|
| `pools` | The sample for the percentile pools: the thresholds of every pooled signal are percentiles over these MWS (watersheds) or waterbodies (waterbodies). | The eight original districts (Pune, Amaravati, Ananthapur, Srikakulam, Godda, Koraput, Udaipur, Ballia), in both `config/locations.json` and `config/waterbody/locations.json`. |
| `groundtruth` | Compared with independent labels. Watersheds: the tehsils of `final_ground_truth.json`, in `config/groundtruth/locations.json` (rebuilt by `groundtruth`). Waterbodies: the Water Body Census fields matched by CoRE Stack (`wb-census`). | 29 ground-truth districts (watersheds); the eight original districts for the census comparison (run on 22 Nov 2026). |
| `coverage` | Extra districts fetched to extend the atlas, or cached on demand by `core_seft` (listed in `data/index.json`). Scored with the published pools; never used to compute them. | The other 32 districts. |

`config/impact/locations.json` has its own roles (`reference`, `test`, `coverage`; `config/README.md`).

```bash
python -m seft.cli add --state ... --district ... --tehsils "..." --role coverage      # default
python -m seft.cli add --state ... --district ... --tehsils "..." --role pools          # joins the pools sample
python -m seft.cli add --state ... --district ... --tehsils "..." --role groundtruth    # -> config/groundtruth/locations.json
python -m seft.cli wb-add --state ... --district ... --tehsils "..." --role pools,groundtruth
```

Adding a role to a district already listed keeps its other roles (a `coverage` district given `pools` becomes
`pools` only). Tehsils added as `coverage` to a pools or ground-truth district, by `add`/`wb-add` or by another
module, are listed under `coverage_tehsils` and left out of its sample (Velhe in Pune's watershed entry); the
district keeps its roles. Naming such a tehsil again with `--role pools` takes it into the sample.

```bash
python -m seft.cli wb-add --from my_extra_tehsils.json      # every district of another locations file, as coverage
```

The pools are computed separately for the three samples:

* **Watershed pools** (`run --update-pools`) and **waterbody pools** (`wb-run --update-pools`) are percentile
  thresholds over the `pools` districts of each locations file, published in `knowledge/pools.json`.
* **Impact** has no percentile pools. Each desilting work is compared with untreated waterbodies of the same type
  within 20 km among the cached tehsils, and averages are taken over the works the run covers. The full-sample
  results are the prediction models in `core_seft/models/` (built from every impact district; `impact-model`
  refuses a partial sample) and the reviews in `docs/results/`.

Because the pools are published, nobody needs the pools districts' data to score a district: a fresh clone, a
`coverage` district and the example tehsils all use `knowledge/pools.json`. Its `provenance` records, for each
of `mws` and `waterbody`, what went into the pools: the `districts`, the exact `tehsils` of each, the number of
MWS or waterbodies, when they were computed, and `fetched`, the dates the CoRE Stack data behind them was
downloaded (CoRE Stack regenerates layers; the waterbodies were renumbered in late November 2026, for example).
The published pools were computed on 25 Nov 2026 over the eight `pools` districts: 4,598 MWS in 73 tehsils
(fetched 21 Nov) and 66,052 waterbodies in 74 tehsils (fetched 22 Nov; Velhe is in the waterbody sample only).
To reproduce them, fetch those tehsils (`fetch`, `wb-fetch` on the default locations files) and run with
`--update-pools`; the example tehsils are part of both samples.

The flow, with the files each step writes:

```mermaid
flowchart LR
  ex["config/examples.json"] -.-> loc
  add["add / wb-add"] --> loc["config/*locations.json"]
  loc --> fetch["fetch / wb-fetch"]
  fetch --> raw["data/raw/ + data/geo/geometry_raw.json"]
  fetch --> store["data/store parquet"]
  loc --> run["run / wb-run / impact-*"]
  raw --> run
  store --> run
  raw --> lib["core_seft library"]
  store --> lib
  kn["knowledge/*.json + pools.json"] --> run
  kn --> lib
  run --> comp["data/computed/&lt;state&gt;/&lt;district&gt;/"]
  lib <--> comp
  run --> atlasd["data/computed/atlas/"]
  atlasd --> page["web/index.html (python -m seft.cli atlas)"]
  run -. "--update-pools" .-> kn
```


## What the commands do

Every command is `python -m seft.cli <name>`. `--locations FILE` (default `config/locations.json`) is the worklist of districts and tehsils; `--knowledge` defaults to `knowledge/`. Options are explained in [Data and commands](#data-and-commands).

### `add`

Creates or updates a locations file so later commands know where to work.

* **Reads:** `--locations` if it already exists (`{"districts": [...]}`).
* **Writes:** the same file. Adds a district if it is new, otherwise appends tehsils that are not already listed. Names must match the CoRE Stack API (`get_active_locations`), including hyphens (`Mulshi-Paud`).
* **Used by:** `fetch`, `audit`, `run` and `all` as the list of places to download and analyse. The atlas district list is not updated until `run` writes `data/computed/atlas/index.json`.

```bash
python -m seft.cli add --state Maharashtra --district Yavatmal --tehsils "Darwha,Pusad,Arni,Digras"
# or a separate file:  --locations config/yavatmal.json
```

### `fetch`

Downloads CoRE Stack data for every tehsil in the locations file. Cached complete files are skipped unless `--force`. `--only lulc_vector` fetches a single dataset.

* **Reads:** `config/locations.json` (or `--locations`), `config/datasets.json` (which datasets, MWS vs village), any existing `data/geo/geometry_raw.json` and `data/raw/...` caches, and `data/geo/geoserver_backfill.json` (stored GeoServer rows for the test districts).
* **Writes:**
  * `data/geo/geometry_raw.json` — MWS polygons, village points and tehsil outlines, keyed `district_slug/tehsil_slug`. The MWS count is the expected row count for MWS-level datasets. `run` later copies these polygons into the atlas bundles.
  * `data/raw/<state>/<district>/<tehsil>/_response.json.gz` — the tehsil's full API response (presigned S3 links stripped). A dataset added to `config/datasets.json` later is extracted from this file with no new API call.
  * `data/raw/<state>/<district>/<tehsil>/<dataset>.json` — optional per-dataset JSON (`fetch --json` or `--store json`). The default fetch is parquet only.
  * `data/store/<entity>/<table>/state=<s>/district=<d>/<tehsil>.parquet` — GeoParquet raw cache (the default backend). Hive folders for `mws`, `waterbody`, `village`, `tehsil` and `links`.
* **Used by:** `load.py` during `run` and `groundtruth`; `audit` to list gaps. Only the example tehsils' cache is in git (see Data and commands); without a cache, `python -m seft.rescore` re-scores the atlas already in `data/computed/atlas/`.

What it does, in order:

* **Geometry first.** For each tehsil it downloads MWS polygons and village points from GeoServer (`crop_intensity:{district}_{tehsil}_intensity` and `panchayat_boundaries:{district}_{tehsil}`) into `data/geo/geometry_raw.json`.
* **Village outlines.** After the datasets, `fetch` caches each tehsil's village polygons from the API (`get_village_geometries`) as `data/raw/<state>/<district>/<tehsil>/village_geometries.json.gz` (simplified to about 10 m; parcels without a census code are kept but not listed). Skipped when cached; `--force` refetches; `--only` skips them unless it names `village_geometries`. They feed the Village Atlas and `core_seft`'s `analyse`/`report` with `kind="village"`.
* **One request per tehsil.** It calls `/api/v2/get_tehsil_data/` once, without a `data` filter, and splits the response into the datasets in `config/datasets.json`. The filter is not used because it rejects `forest_fire`, `forest_fringes`, `tree_in_grassland` and `ndvi`, which the unfiltered response includes (CS-83). Failed requests are retried. Presigned S3 links in `green_credit` are stripped (CS-62).
* **Back-fill.** A dataset that comes back cut off, or with fewer MWS than the geometry, is marked `complete: false`. Incomplete `lulc_vector` and `croppingintensity_annual` are back-filled from the GeoServer layers behind the API (CS-59). Set `SEFT_NO_GEOSERVER=1` to skip that. Stored rows in `data/geo/geoserver_backfill.json` fill other truncated test-district datasets.
* **Audit.** `python -m seft.cli audit` only reads the cache and prints what is still missing or incomplete. It writes nothing.

The default endpoints can be changed with `CORE_STACK_API_BASE` and `CORE_STACK_GEOSERVER`.

### `store-migrate` / `store-verify` / `store-info`

The raw cache default is GeoParquet under `data/store/` (`SEFT_STORE=json` or `--store json` reads `data/raw/` instead). `fetch` and `wb-fetch` write parquet only unless `--json`.

```bash
python -m seft.cli store-migrate --examples          # JSON -> parquet for the example tehsils
python -m seft.cli store-migrate                     # every tehsil already in data/raw/
python -m seft.cli store-verify --examples           # JsonStore vs ParquetStore documents
python -m seft.cli store-info                        # sizes by entity/table
```

`--keep-json` is the default on migrate. `--no-json` drops per-dataset JSON after converting (not `_response.json.gz`). Unmigrated tehsils still load from JSON.

### `run`

Turns the cache and the knowledge files into scored micro-watersheds and villages, saved per district, and the atlas. `python -m seft.cli all` is `fetch`, then `validate`, then `run`. `validate` only reads `knowledge/*.json` and checks that every expression parses and every id resolves; it writes nothing.

* **Reads:**
  * `--locations` and every `knowledge/*.json`
  * `data/store/` GeoParquet (refuses to start if a tehsil has no MWS cache) and any leftover `data/raw/` JSON
  * `data/geo/geometry_raw.json` and `data/geo/india_states.json` (map outlines)
  * optional `--answers FILE` (`community_answers.json` saved from the atlas)
* **Writes** (all in `data/computed/`):
  * `<state>/<district>/mws.parquet` — the district's scored MWS (one row per watershed: typed stress/pathway/signal columns and a `record` blob with the full object), with villages, clusters and pipeline meta in `mws_meta.json.gz`, and a stamp of what they were computed from. Written for every district whose locations match its cached tehsils, and not with `--answers`. `wb-run` and the `core_seft` library read them. Atlas bundles stay JSON.
  * `atlas/index.json` — district summaries, India state outlines, a copy of the knowledge files, and the pooled percentile thresholds used in this run.
  * `atlas/d_<slug>.json` — one bundle per district: encoded MWS polygons, tehsil outlines, compact MWS records (indicators, mix, stresses, signals, schemes, village ids) and village rows with coordinates.
  * `atlas/v_<district>.json` — the Village Atlas bundles (each village with a census code: outline, the micro-watersheds holding at least 10% of it and always the largest, Mission Antyodaya theme ratings, household figures and distances to services; rule and limits in `knowledge/villages.json`), and `atlas/commons_connect.json` (the Commons Connect forms).

  `--no-web` saves the per-district results only. `--merge` keeps district bundles already in the atlas that this run did not produce.

Thresholds are the published pools in `knowledge/pools.json` unless `--update-pools` recomputes them over the `pools` districts (see Location roles). After `run`, `python -m seft.cli atlas` shows the atlas; new districts appear on the India map with no HTML changes.

### Community answers

The atlas lets a field team answer the questions in `knowledge/questions.json` for an MWS and re-assess the stresses in the browser. Save them from the Explore or Data tab as `community_answers.json`. Running `python -m seft.cli run --answers community_answers.json` writes the same posteriors and schemes into the atlas bundles (not into the saved per-district results, which stay without answers); in the library, pass `answers=` to `analyse`.

### Commons Connect and must-ask scores

The atlas has a third section, **Commons Connect**, that walks through a field visit for one micro-watershed (state and
district, tehsil, MWS): the landscape, then resource mapping (settlements, waterbodies, wells, crops, forest patches),
then planning of new works and maintenance (groundwater recharge, surface waterbodies, irrigation on farms,
agroforestry and orchards, livelihoods, forests). The micro-watershed is picked on the same map and pickers as
the Watersheds atlas. It shows what the atlas infers first and ranks every question by a
**must-ask score** (0–100): how likely the answer is to change the inference, because a rule is near its threshold,
the data are missing or uncertain, the rule is held with low confidence, or an answer could move a system across its
presence line. Must-ask (60+) and useful (30–59) questions are shown; the rest are collapsed. Answers that match an
atlas question are passed to the atlas at once, so the mix, the stresses, the scores and the ranked work types update
as the visit goes on. The same scores rank the community questions in both atlases' Explore panes.

```bash
python -m seft.cli cc-build --forms <folder with the Commons Connect .xlsx templates>   # -> knowledge/commons_connect.json
python -m seft.cli refresh-knowledge                                                   # -> data/computed/atlas/commons_connect.json
python -m seft.cli priority [--district pune]                                          # -> data/computed/priority/<district>.csv
```

* `knowledge/commons_connect.json` is the structured local version of the forms: the 12 ODK templates (English labels,
  options, relevance converted to the atlas expression language, required flags) and the Word drafts that have no
  template yet (the landscape form and the two forest forms). Each question has a `role` (`inform`, scored; `record`,
  such as names, beneficiary details, dimensions and photos), `atlas_match` (the atlas questions it covers: `same`,
  `derived` through a mapping or bands, or `overlap`), `must_ask` (base score and conditions), `prefill` (the answer
  the atlas expects, for the field worker to confirm) and, in planning forms, `work_map` (work types to interventions).
  Every atlas question is asked in some form; the landscape form gets the ones its Word draft lacks.
* `seft/priority.py` computes the scores; the page computes the same in the browser (all 577,296 scores of the
  watershed and landscape questions agree, data alone). `priority` writes one row per MWS and question.

### `rules-xlsx`

`python -m seft.cli rules-xlsx --v1 WaterStructure_Suitability_Rules.xlsx` writes the site rules of
`knowledge/interventions.json` back into the layout of the CoRE Stack suitability-rules workbook
(`data/computed/WaterStructure_Suitability_Rules_v2.xlsx`): the workbook's structures and parameters with the current
values, each row's basis (source, proposed, not sourced, not reviewed), sources and notes; SOURCES; ABOUT. Site layers only (slope, stream order raster, catchment, distance to drainage
line, land use, soil); landscape rules stay in the interventions file.

### `groundtruth`

Scores atlas rules and Signal_Verification sheet rules against labelled micro-watersheds.

```bash
python -m seft.cli groundtruth --truth path/to/final_ground_truth.json
```

The input lists MWS known to have a pathway (`positive`) or not (`negative`), by `block_name` (tehsil) and `uid`. `config/groundtruth/pathways.json` maps each ground-truth pathway to atlas rule ids and a sheet pattern. The file format is described in [docs/groundtruth.md](docs/groundtruth.md); field answers to the validation questions can be added as labels ([docs/validation.md](docs/validation.md)).

* **Reads:** the truth file; `config/groundtruth/pathways.json`; `knowledge/*.json` and `knowledge/sheet_rules.json`; `knowledge/pools.json` (the published pooled thresholds, unless `--pools run`); `config/locations.json` when computing sample firing rates; `config/groundtruth/changes.md` and `suggestions.md` (copied into the report).
* **Writes:**
  * `config/groundtruth/active_locations.json` — cache of `get_active_locations` (`--refresh-locations` downloads it again).
  * `config/groundtruth/locations.json` — resolved `{state, district, tehsils}` for the labelled blocks.
  * `config/groundtruth/resolution.json` — how each block name was matched (including ambiguous names settled by uid).
  * `config/groundtruth/final_ground_truth.json` — copy of `--truth` when a different path is passed.
  * `data/raw/...` for those tehsils, through the normal fetcher (`--no-fetch` uses only the cache; `--force` re-downloads).
  * `docs/results/groundtruth/report.md` — confusion tables, combination tables, changes and suggestions (kept in git).
  * `docs/results/groundtruth/confusion.csv`, `detail.csv` (one row per label with rule results and signals), `combinations.csv`, `results.json`.
  * `docs/results/groundtruth/sample_rates.json` — firing rates over the atlas sample, cached per knowledge version (`--no-sample` skips this).

Steps:

1. **Resolve locations.** Each block name is matched against `get_active_locations` without case. `"Keonjhar (Kendujhar)"` also matches `keonjhar` and `kendujhar`. A name found in more than one district is settled by which tehsil's `lulc_vector.json` contains the listed uid.
2. **Fetch** those tehsils into `data/raw/` like any other location.
3. **Score both rule sets.** Atlas rules use the published pooled thresholds (`knowledge/pools.json`) so they match the atlas (`--pools run` pools over the ground-truth MWS instead). Sheet rules (`knowledge/sheet_rules.json`, built by `tools/build_sheet_rules.py`, evaluated by `seft/sheet.py`) treat signals as 0/1, `or` as a sum and `and` as a product. An atlas pathway is present when any of its rules is triggered; unknown predictions are left out of accuracy.
4. **Report.** Metrics (balanced accuracy, F1), sample firing rates, atlas OR/AND sheet combinations, and a confidence-tier table (how often the label is positive when both, one or neither rule set fires). `python tools/groundtruth_whatif.py` scores candidate rule changes without applying them.

## Waterbody atlas

The waterbody atlas uses the same operations as the watershed atlas, on its own locations file
(`config/waterbody/locations.json`; the same 40 districts as the watershed atlas). Options and the order of commands are in [Data and commands](#data-and-commands). Each waterbody is
the unit; its landscape context comes from the watershed pipeline through the MWS it lies in, and its villages
are the villages intersecting that MWS.

```bash
python -m seft.cli wb-add --state Maharashtra --district Yavatmal --tehsils "Darwha,Pusad"
python -m seft.cli wb-fetch            # API datasets (as fetch) + GeoServer waterbody layers (--source api for APIs v2)
python -m seft.cli wb-audit            # what is missing per tehsil
python -m seft.cli wb-validate         # check knowledge/waterbody/*.json
python -m seft.cli wb-run [--merge]    # build and score -> data/computed/<state>/<district>/waterbody.parquet, atlas/waterbody/
python -m seft.cli wb-all              # wb-fetch, wb-validate, wb-run
python -m seft.cli wb-census           # compare with the Water Body Census fields -> docs/results/census/
```

* **`wb-add`** writes to `config/waterbody/locations.json` (or `--locations`), exactly like `add`, with `--role`
  (`pools`, `groundtruth` for the census comparison, `coverage`).
* **`wb-run`** scores with the published waterbody pools; `--update-pools` recomputes them over the `pools`
  districts and writes `knowledge/pools.json`.
* **`wb-fetch`** runs `fetch` for the same tehsils (cached datasets are skipped), then downloads
  `swb:surface_waterbodies_{district}_{tehsil}` and `swb:waterbodies_zoi_{district}_{tehsil}` from
  `CORE_STACK_GEOSERVER` into `data/raw/<state>/<district>/<tehsil>/swb_layers.json.gz` (attributes, yearly
  series, centroid, bounding box and a simplified polygon per waterbody; centre, radius and yearly cropping per
  zone of influence). GeoServer is on port 8443. `--source api` uses the Waterbody APIs v2 instead
  (`get_waterbodies_data_by_admin` and `get_waterbody_geometries`), with `--workers N` (default 4) tehsils in
  parallel, and keeps the raw data response as `swb_response.json.gz`.
* **`wb-audit`** lists, per tehsil, the cached waterbodies, source (`api-v2` or layers), waterbody and zone
  counts, whether zones carry `wb_id` (WB-02) or must be matched by location, old layers without drainage
  fields (WB-10), and missing API datasets. `--compare-sources STATE DISTRICT TEHSIL` fetches both sources
  (without overwriting the cache) and reports matching UIDs, series agreement to 0.01, ZoI links and built counts.
* **`wb-run`** (`seft/wb/run.py`):
  1. merges fragments of one waterbody (same `area_ored` and yearly series, polygons within about 30 m; WB-01),
     drops waterbodies under 0.05 ha, joins each zone of influence on `wb_id` or, where the zone layer lacks
     it, by location (centre distance and radius for size), and assigns a type (`knowledge/waterbody/types.json`).
     Tehsil layers overlap at borders, so each waterbody is kept once, in the tehsil whose boundary holds its
     centre; one whose centre lies in a tehsil outside the run is kept for lookups by id only (`outside_run`) and
     left out of the bundles, the year reference and the pools;
  2. takes the scored MWS of each district from `data/computed/<state>/<district>/mws.parquet` (scoring and
     saving them first when they are missing or out of date; the watershed pipeline with the published pools),
     and gives each waterbody its home MWS's context dimensions, archetype shares and variables;
  3. adds village fishery and irrigation-source shares (Mission Antyodaya) and MWS drought years from the cached
     API files, computes the waterbody variables, and scores signals, roles and rules (`knowledge/waterbody/`);
  4. saves each district's scored waterbodies in `data/computed/<state>/<district>/waterbody.parquet` (read by the
     library), and writes the atlas bundles `data/computed/atlas/waterbody/index.json` (knowledge, districts,
     firing rates, pooled thresholds) and `w_<district>.json` (`--merge` keeps districts this run does not cover;
     `--no-web` skips the bundles).
     Each waterbody also gets a **status**: `regular` (wet in 3 or more of the 8 years and not new), `rarely_wet`
     (wet in 1 or 2 years; rules needing several wet years do not apply) or `new` (first wet in 2022 or later and
     wet every year since, mostly recently dug farm ponds). New waterbodies are counted per home MWS as **recent
     ponds** (`recent_ponds` in the bundle's MWS table), a positive sign of where
     pond-building schemes have reached. Schemes are linked to the triggered rules
     (`knowledge/waterbody/schemes.json`, filtered by state and type).
* **`wb-assess --answers waterbody_answers.json`** (`seft/wb/assess.py`) applies community answers saved from the
  page: type answers (ownership, inflow) reassign the type and re-score every rule; stress answers multiply each
  rule's odds by their likelihood ratios. Writes `data/computed/waterbody_answers/assessed.csv`.
* **`wb-census`** (`seft/wb/census.py`) scores the `groundtruth` districts of the waterbody locations file (`--all`
  for every district) with the published pools and compares them with the Water Body Census fields that CoRE
  Stack matched to them, as `groundtruth` does for watersheds. The comparison of 22 Nov 2026 covered the eight
  original districts. It writes
  `docs/results/census/report.md`, `detail.csv` and `comparison.json` (kept in git). The census fields are never inputs.
  Decisions taken from it are in `docs/waterbody_census_comparison.md`.

## Waterbody impact

`waterbody-impact` estimates the effect of an intervention (desilting first) on how long a waterbody holds water,
from intervention registries in `data/registries/`, the waterbody atlas's layers and its MWS context. Settings
are in `knowledge/impact/settings.json`, public-note rules in `knowledge/impact/notes.json` (see
`knowledge/impact/README.md`); districts in `config/impact/locations.json` with roles `reference`, `test` and
`coverage`. The design note is in the project docs ("Waterbody impact module: design note").

The registries in `data/registries/` on the `main` branch are the authoritative copy until CoRE Stack serves them
through its API: the `core_seft` library downloads them from GitHub into `<data_dir>/registries/` on its first
impact call (`Session.fetch_registries()` for updates). So after `impact-link` re-links them (for example after
CoRE Stack renumbers its waterbodies), commit `data/registries/*.json` and merge to `main` for library users to
get the new links.

```bash
python -m seft.cli impact-build-registry --id atecf_desilting --layers swb_layers.csv --zoi zoi_layers.csv \
       [--name "..."] [--role test|reference|coverage] [--scope tehsil|district] [--refresh-locations]
python -m seft.cli wb-fetch            # the tehsils the builder added (API data and waterbodies)
python -m seft.cli wb-run --merge      # waterbody atlas bundles for them (MWS context for the averages)
python -m seft.cli run --merge         # watershed atlas bundles for them (the waterbody pages need these too)
python -m seft.cli impact-link         # link registry records to atlas waterbodies
python -m seft.cli impact-run          # -> data/computed/impact/{records,averages}.json, review.md; atlas/waterbody/impact*.json
python -m seft.cli impact-validate
```

* **`impact-build-registry`** (`seft/impact/registry.py`) reads CSV lists of GeoServer layers (columns `layer`
  and `wfs_geojson_url`; rows whose layer ends in a dot are skipped; a `series` column, if present, keeps only
  `waterbodies_atecf` rows), fetches each layer (port 8443: run where it is reachable), makes one record per
  desilting row (year from `intervention_year`, volume from `slit_excavated`, point at the waterbody polygon,
  the desilting point kept beside it), drops records repeated across layers (same desilting point, year and
  volume), resolves state, district and tehsil names against `get_active_locations` (exact, prefix, then close
  spelling; `config/impact/aliases.json` for renamed districts such as Beed → Bid) and adds the tehsils to
  `config/impact/locations.json` (`--role`) and, as coverage, to the waterbody and watershed locations
  (`config/README.md`, "Modules depend on each other's locations"). With
  `--zoi`, each record's zone of influence (cropping and fortnightly NDVI, for later outcomes) goes to
  `data/registries/<id>.zoi.json.gz`.
* **`impact-link`** links each record to an atlas waterbody by geometry, over every tehsil of the waterbody
  locations with cached waterbodies, whatever the record's names say: the record's point inside a cached waterbody
  fragment, else the nearest fragment within 100 m. Only tehsils whose bounding box (kept in
  `data/computed/impact/tehsil_bounds.json`, refreshed when a tehsil is re-fetched) is near a record are read. A link
  outside the named district is noted in `link_note`; records whose names were not resolved link too. A record is
  marked `unlinked` only when its own tehsil is cached; one near no cached tehsil keeps its earlier link. Records get
  quality flags (`match_far`, `volume_missing`, `volume_implausible`, `type_out_of_scope`, `below_min_area`,
  `unlinked`); flagged records are assessed but left out of averages.
* **`impact-run`** (`seft/impact/run.py`, `estimate.py`) assesses every linked work in a cached tehsil. Its pool is
  every cached tehsil of the districts with such works, plus cached tehsils of other districts within the control
  radius. **Training sample:** the impact districts with the role `reference` or `test` (`config/impact/locations.json`);
  averages across places (by type, context, system), comparison groups beyond a district, `review.md` and the
  desilting prediction model (`impact-model`, refused unless the training districts are cached in full) use only
  their works. Other works (`"sample": "coverage"`) are assessed the same way, averaged within their district, tehsil
  and MWS, and listed at the end of `review.md`. For each linked waterbody: up to 10 untreated controls of the same atlas type within 20 km
  (outside its MWS, away from waterbodies treated in the same years; waterbodies treated later count until their
  own work), matched on size, catchment, stream order, rainfall, drought, rabi retention and the weeks of water in
  each pre year; four estimators (DiD over all pre years as headline, rainfall-matched DiD, rainfall-matched post
  minus pre without controls, a counterfactual model); placebo starts two and three years earlier; a percentile
  among untreated waterbodies of the district and type run through the same steps; and a verdict (likely gain at
  the 90th percentile or above, likely loss at the 10th or below, if placebos and the counterfactual agree;
  otherwise inconclusive; no detectable change in between; with only one year of data after the work a gain or loss is shown as an early sign). Several works on one waterbody are assessed until
  the next work, then together. Averages by state, district, tehsil, MWS, type and context use the assessable,
  unflagged works. `review.md` summarises verdicts, estimator agreement and averages for decisions;
  a unit whose placebo estimates average a week or more, or exclude zero, is marked and its note says so.
  Waterbody notes compare with the district and type when it has 15 works, else the rainfall regime and type,
  and say when a silt volume implies more than 2 m of depth (the record was probably matched to the wrong
  waterbody). `impact-run --finalize-only` rebuilds verdicts, notes and averages from `data/computed/impact/records.json`
  after changes to the notes or verdict rules, without re-estimating.
* In the atlas, a desilted waterbody shows its result, chart and public note; districts, tehsils and MWS show the
  average and the list of works. `core_seft` answers `analyse("waterbody-impact", ...)` with the same code.

### New farm ponds

`impact-farmpond` (`seft/impact/farmpond.py`, settings in `knowledge/impact/farmponds.json`, references in
`knowledge/impact/references.json`) assesses new farm ponds and headwater ponds without a registry: a pond that
first holds water from 2019 and keeps holding water in most years since is taken as built in its first wet year,
if one of its earlier years was a normal year in which most waterbodies of its micro-watershed held water (so it
was not simply dry). The outcome is cropping in its zone of influence: cropping intensity (headline), rabi and
summer cropping, multi-cropped and cropped shares, corrected after construction for the cropland the pond takes,
against a background of its micro-watershed's cropping without the fields of other new ponds.

```bash
python -m seft.cli wb-fetch            # waterbodies, cropping intensity and kharif drought of every tehsil
python -m seft.cli wb-run --merge      # waterbody atlas bundles (MWS context for the heterogeneity tests)
python -m seft.cli impact-farmpond     # -> data/computed/impact/farmpond/{records,summary}.json, review.md; atlas/waterbody/fp*.json
python -m seft.cli impact-validate
```

* **Headline: imputation** (Borusyak, Jaravel and Spiess 2024): pond baseline + district-year effect + MWS
  background + drought weeks, fitted on pond-years before each pond was built; a built pond's effect is observed
  minus predicted, averaged over its years up to 2022-23. Years from 2023-24 have few ponds left unbuilt, rest on
  the background and are reported as early signs.
* **Checks:** same-district DiD against ponds not yet built (simple, and doubly robust with pond and MWS
  covariates; Callaway and Sant'Anna 2021, Sant'Anna and Zhao 2020); a placebo on the year before each pond
  appeared; the change against the MWS background.
* **Lined and unlined:** the class is read from the pond's water after it first fills (summer water in most years
  and over much of its area, with a drought-proof or late-season fill, looks lined; little summer water looks
  unlined). It is used only for the impact results and the waterbody's note, not as a type or role.
* **Per pond:** a verdict (the effect placed among the same differences for ponds before they were built, with
  the placebo and background checks), a chart and a public note (`fp_waterbody` in `knowledge/impact/notes.json`).
  Averages by district, tehsil and MWS (`fp_unit`), also by class. Which ponds gain most: a cross-fitted forest
  with BLP, GATES and CLAN (Chernozhukov et al.).
* **Older structures** (wet since 2017, any type): the ZoI-minus-MWS cropping gap minus the same gap at sites where
  structures of that type were built later, before they were built (`fp_old`): a cross-sectional measure.
* **Other ponds and tanks:** on-stream tanks and village ponds are assessed the same way as exploratory results (their
  benefit can lie downstream or in uses other than crops); river reaches, small on-stream ponds and canal-fed
  waterbodies are not assessed. Every waterbody's panel says why when there is no result (`fp_none`).
* **Pools sample and coverage:** every pond of every cached tehsil in `config/waterbody/locations.json` is assessed.
  The estimator's shared coefficients (MWS background, drought weeks, and the pooled year effects used for thin
  district-years) come from the waterbody pools sample (pools districts, without their `coverage_tehsils`), published
  in `knowledge/impact/farmpond_fit.json` and held fixed, so a district's estimates do not change when coverage
  districts are added. The summary in `review.md` is over the pools sample; coverage ponds are summarised apart.
* **Prediction model:** `impact-farmpond --update-model` refits the shared coefficients and
  `core_seft/models/farmpond.json.gz` (for `core_seft.predict_impact`) on the pools sample, which must be cached in
  full; without it the published ones are used (with no published fit yet, the shared coefficients are fitted on the
  cached pools ponds and nothing is written). `impact-model` writes the desilting model (see docs/core-seft.md).
* `--data-root DIR` reads `raw/` and `geo/` from another folder; `SEFT_FP_CACHE=<file.pkl>` keeps the loaded panel
  between runs. The atlas's Impact assessment tab describes both intervention types in detail.

The pilot registry (a browser extract of the Pune and Amravati layers) was removed once the full registry
could be built locally. The impact reviews of the full sample are kept in `docs/results/`; a local `impact-run`
writes its own to `data/computed/impact/`.

## How the frontend works

The page has two atlases, switched at the top: **Watersheds** (described below) and **Waterbodies**. The waterbody
atlas loads `waterbody/index.json` and `w_<district>.json` from the atlas folder and draws each district's MWS and tehsil outlines from the watershed bundle `d_<district>`. Its tabs: Explore
(map coloured by type, status, recent ponds, any rule or role; district, MWS and waterbody records with the fill
series, how the type was assigned, roles, rules with their signals, community questions that re-compute the type and
re-assess the stresses, and schemes), Knowledge graph, Waterbody types, Observed stresses (with the signal library,
roles and each rule's questions and likelihood ratios), Community questions, Schemes, Methodology and Data. The page
scores a waterbody again after a type answer with a JavaScript mirror of `seft/wb/build.py` and `seft/wb/score.py`;
for that the bundles carry each waterbody's variables (`e`, index `env_ids`) and type fields (`tf`), and the MWS table
the home-MWS values the rules read (`mws_ids`). Add `?atlas=wb` to open it directly.

`web/index.html` is a single-page atlas, an example of what the library computes. It does not read `knowledge/` or `data/raw/` itself. Everything it needs is written as JSON into `data/computed/atlas/` by `run`, `wb-run`, `impact-run` and `impact-farmpond` (via `seft/webdata.py`).

**Boot.** On load it calls `loadData("index")`, which fetches `../data/computed/atlas/index.json` (then `data/` and the page's own folder, for a page published with its bundles beside it). The page has to be served over http: `python -m seft.cli atlas` serves the repository on http://127.0.0.1:8000 and opens `/web/index.html` (any static server at the repository root works too). Browsers block a page opened from disk (`file://`) from reading other files, so the page then shows how to start the server instead.

`index.json` holds:

* `districts` — name, slug, state, tehsil list, outline, bounds, area-weighted system mix, stress rates, top schemes (drives the India map and the district picker);
* `states` — India state outlines, copied from `data/geo/india_states.json`;
* `knowledge` — a snapshot of all nine `knowledge/*.json` files (tabs, labels, questions, scheme text, methodology);
* `pools` and `signal_thresholds` — the percentile cut-offs used when this atlas was built.

**District data.** Choosing a district calls `loadBundle(slug)`, which loads `d_<slug>.json`. That bundle has encoded MWS polygons (`m.g`), tehsil outlines, compact MWS records (indicators `i`, context `c`, mix `m`, stresses `s`, signal grades `sg`, schemes `sc`, village ids `v`) and village rows with lon/lat. Geometry uses the same delta encoding as `seft/geo.py` (`decode()` in the page). Bundles stay in memory (`BUNDLES`) so switching tehsils does not reload.

**Tabs.** Explore (map + reading pane), Data (the knowledge files and community answers to save), Knowledge graph, System archetypes, Stress rules, Community questions, Schemes, Methodology. The last five render only from `IDX.knowledge`; they do not hit the network again.

**In-browser scoring.** The block between `/*CORE-START*/` and `/*CORE-END*/` mirrors `seft/expr.py`, `archetypes.py`, `signals.py` / `stresses.py`, `assess.py` and `schemes.py`. Community answers therefore re-score mix, stresses and schemes in the page without Python. Keep that block in step when changing those modules. Answers stay in the browser until saved as `community_answers.json` and passed to `run --answers`.

**Without a rebuild.** Editing `knowledge/*.json` does not change the page until `run` (or `python -m seft.rescore`) rewrites `data/computed/atlas/index.json`. `rescore` reuses indicators, contexts and mix already stored in the bundles, so it does not need `data/raw/`.

## Layout

```
config/
  locations.json      districts and tehsils to analyse, with roles (edit, or use `seft.cli add`)
  examples.json       the example tehsils whose raw data are kept in git (--examples)
  waterbody/, impact/ the locations files of the waterbody and impact modules
  datasets.json       get_tehsil_data datasets and whether they are MWS- or village-level
  counts.json         MWS and village counts of the test tehsils (reference)
  groundtruth/        labelled MWS, pathway map, location resolution (see groundtruth command)
knowledge/            all logic and metadata, editable by experts (see knowledge/README.md)
seft/                 Python package (walkthrough below)
tools/                sheet-rule compiler and ground-truth what-if
data/
  geo/                India state outlines, GeoServer back-fill of the test districts, geometry of the example
                      tehsils (geometry_examples.json); geometry_raw.json is the local cache written by fetch
  raw/                API data per tehsil: the example tehsils in git, the rest created by fetch (gitignored)
  registries/         intervention registries (impact module)
  computed/           everything computed, built locally (gitignored; seft/computed.py):
    <state>/<district>/   saved results of the district: mws.parquet, waterbody.parquet, impact.json.gz
    atlas/                the atlas page's JSON bundles: index, d_, v_, waterbody/ (index, w_, impact, imp_, fp, fp_)
    impact/               impact-run and impact-farmpond records, averages and reviews
    priority/, ...        must-ask scores (priority), wb-assess answers, rules-xlsx workbook
web/
  index.html          the atlas page (reads ../data/computed/atlas/; python -m seft.cli atlas serves it)
docs/                 CoRE Stack API issues logs, core-seft docs, and results/ (evaluation reports kept in git:
                      groundtruth/, census/, the full-sample impact reviews)
tests/                pytest suite (reads the example tehsils); test_offline.py runs add -> fetch -> audit -> validate -> run
                      against a mock CoRE Stack server
```

## Code walkthrough

Read the files in this order. It is the path a new location takes from a tehsil name to a pixel on the map.

### 1. Config and knowledge (what you edit)

Nothing in `seft/` hard-codes a district, an indicator or a rule. Locations live in `config/locations.json`. Which API datasets to cache is `config/datasets.json`. Every formula, threshold, system share, stress rule, scheme and community question is a JSON file in `knowledge/` (`knowledge/README.md` is the editing guide). `config/counts.json` is a reference table of test-tehsil MWS counts; the pipeline does not read it.

### 2. Entry point — `seft/cli.py`

`python -m seft.cli` is the only command you need day to day. It parses subcommands and calls the modules below. `add` writes the locations file itself. `fetch` / `audit` / `validate` / `run` / `groundtruth` import the matching module. `all` is fetch, then validate, then run.

### 3. Shared helpers — `seft/util.py`

Repository root, JSON load/save, `slug` (cache path names) and `gs_slug` (GeoServer layer names, which keep hyphens). `raw_dir(state, district, tehsil)` is `data/raw/<slug>/<slug>/<slug>/`. `iter_locations` walks the locations file. `set_store('json'|'parquet')` selects the raw cache backend (see `seft/store/`).

### 4. Download — `seft/fetch.py`, `geo.py`, `ingest.py`, `schema.py`, `backfill.py`

`fetch.py` is the driver described under `fetch` above: GeoServer geometry, one unfiltered API request per tehsil, split into dataset files, completeness checks, live GeoServer back-fill of truncated LULC and cropping intensity.

* `geo.py` encodes Shapely polygons as compact integer delta-rings. The same encoding is stored in `geometry_raw.json`, copied into atlas bundles, and decoded in `web/index.html`.
* `ingest.py` turns a `get_tehsil_data` JSON (or a string cut off at the MCP size limit) into `{dataset: (rows, units, complete)}`. `python -m seft.ingest` can parse a saved MCP response by hand.
* `schema.py` maps the documented API column names (unit suffixes, `DeltaG_in_mm_2017-2018`) onto the internal names the knowledge files use (`hydro.delta_g`). It accepts both the nested v1-style rows and the flat v2 rows.
* `backfill.py` applies `data/geo/geoserver_backfill.json` to incomplete test-district caches (hydrology, livestock, and similar) after the live fetch.

### 5. Coverage check — `seft/audit.py`

Reads each required dataset file in `data/raw/` and prints `missing` / `incomplete:n/expected` / `ok`. Use it after `fetch` and before `run`.

### 6. Cache → one record per MWS — `seft/load.py`

This is the join step. For each tehsil it reads through `seft.store` (GeoParquet under `data/store/` by default, or JSON under `data/raw/`), aliases datasets (`lulc_vector` → `lulc`, `hydrological_annual` → `hydro`, …), turns yearly columns into numpy series on 2017–2024, and builds village tables. An MWS that straddles tehsils appears in several responses, sometimes with different values (CS-63); `load_district` keeps the copy from the home tehsil (largest village-area overlap) and records the others in `tehsils`. Village census and livestock values are apportioned to MWS by intersection area for indicators, and each village is assigned to the MWS it overlaps most for the cluster list.

### 7. Expression language — `seft/expr.py`

Every `expr` / `share` / `trigger` / `condition` in the knowledge files is evaluated here. Only arithmetic, comparisons, `and`/`or`/`not`, attribute access (`lulc.tree_forest_area`), `in`, and a whitelist of functions (`mean`, `slope`, `div`, `ramp`, …) are allowed, so a JSON file cannot run arbitrary code. Series are numpy arrays; missing values are NaN and propagate as unknown.

### 8. Analysis pipeline — `seft/pipeline.py` and the stage modules

`pipeline.run` is three passes over every MWS in the locations file:

1. **Indicators** (`indicators.py` + `knowledge/variables.json`). Expressions over the loaded datasets, in dependency order. Village-based values are blanked when villages with data cover less than 20% of the MWS. District rainfall is then rescaled to the normals in `contexts.json` (`rain_norm`); Pune is left unscaled.
2. **Contexts and system mix** (`context.py`, `archetypes.py`). Each MWS gets one class per dimension (rainfall regime, aquifer, terrain, groundwater category, canal access). Helpers and share rules split the MWS area among archetypes and close the shares to 100%. Community answers can override helpers or shift share (`assess.system_overrides`).
3. **Signals, stresses, schemes** (`signals.py`, `stresses.py`, `assess.py`, `schemes.py`). Pooled percentiles are computed once over the whole run. Each signal grades 0–1; rules in `causal_graph.json` combine them (`systems` gate, `trigger`, `intensity` 0–100) and `taxonomy.json` rolls them up to observed stresses inside production systems. `assess.py` turns status + intensity + confidence into a prior and updates it with answer likelihood ratios. `schemes.py` matches central and state schemes to triggered stresses, state, eligibility condition and archetype share.

`pipeline.score` is the per-MWS last step; `rescore.py` and `groundtruth.py` call it on records that already have indicators.

### 9. Saved results and outputs — `seft/computed.py`, `seft/export.py` and `seft/webdata.py`

`computed.py` is the store under `data/computed/`: per-district results (`mws`, `waterbody`, `impact`) as gzipped JSON
(numpy arrays, tuples and the dataset namespaces are tagged and restored exactly), each with a stamp (tehsils and the
modification time of their raw files, hashes of the knowledge pack, the `seft` code and the registries) that says
whether it is still up to date. `run` and `wb-run` write it; the library reads and writes it through `Session`.
`export.write_web` builds `index.json` and `d_<slug>.json`, packing knowledge, geometry and results, into a staging
folder; `webdata.build` moves them into `data/computed/atlas/`. `--merge` is implemented here: existing `d_*.json`
whose district is not in the new index are kept. `webdata.serve` is the `atlas` command.

### 10. Atlas — `web/index.html`

See [How the frontend works](#how-the-frontend-works). After `run`, `python -m seft.cli atlas` opens it.

### 10b. Commons Connect — `seft/odk.py`, `seft/commons_connect.py`, `seft/priority.py`

`odk.py` reads an ODK XLSForm. `commons_connect.py` holds the form list, the landscape and forest forms written out
from the Word drafts, and the annotations (roles, atlas matches, must-ask rules, prefills, work types) that `cc-build`
adds to the parsed templates. `priority.py` scores atlas and Commons Connect questions (see Commons Connect above).

### 11. Knowledge checks and rescore — `seft/validate.py`, `seft/rescore.py`

`validate.py` walks every expression and id in `knowledge/` (variables, context classes, helpers, shares, signals, graph edges, scheme conditions, question targets, source ids). Run it after editing JSON, before `run`.

`rescore.py` rebuilds stresses and schemes from the indicators already stored in the atlas bundles (`data/computed/atlas/`), with the published pools, without `data/raw/`. Use it after changing `signals.json`, `causal_graph.json`, `taxonomy.json`, `questions.json` or `schemes.json`. Variables added since the bundles were built stay missing until the locations are fetched and `run` again.

### 12. Ground truth — `seft/groundtruth.py`, `seft/sheet.py`, `tools/`

`groundtruth.py` is the `groundtruth` command: resolve blocks, fetch, score atlas + sheet, write `docs/results/groundtruth/`. `sheet.py` evaluates `knowledge/sheet_rules.json` (0/1 signals; unknown signals make the trigger `insufficient data` unless every fill-in agrees). `tools/build_sheet_rules.py` regenerates that JSON from the Signal_Verification conventions. `tools/groundtruth_whatif.py` scores candidate atlas expressions against the last ground-truth cache without changing the live rules; results feed `config/groundtruth/suggestions.md`.

### 13. Tests — `tests/test_offline.py`

Starts a mock API and GeoServer serving a synthetic district built on Basantrai (Godda) geometry, copies the repo to a temp directory, and runs `add` → `fetch` → `audit` → `validate` → `run --merge`, checking the atlas bundle and the saved MWS results. The mock truncates `lulc_vector` so the GeoServer back-fill is exercised. No API key or network is needed.

`seft/__init__.py` only holds the package version. `docs/core_stack_api_issues.md` is the numbered log (CS-01 …) of API quirks that the modules above work around.

## Data access

`fetch` calls the CoRE Stack API directly (`https://geoserver.core-stack.org/api/<version>/get_tehsil_data/`)
with the key in the `X-API-Key` header, read from `CORE_STACK_API_KEY`. Both versions work; the loader reads
either response format (`seft/schema.py`). Direct calls return complete data. The MCP server cuts responses at
180,000 characters (CS-84), so use it only for small checks; `python -m seft.ingest` can parse saved MCP
responses if needed. Without network access, `python -m seft.cli examples` builds the atlas from the example tehsils, and `python -m seft.rescore` re-scores an atlas already in `data/computed/atlas/`.

## Editing the knowledge

See `knowledge/README.md`. Run `python -m seft.cli validate` after every edit, then `run`. Interventions for both
atlases are in `knowledge/interventions.json` (supply and demand side, with site rules, landscape fit, schemes,
civil-society practice and sources); after editing only their text, `python -m seft.cli refresh-knowledge` updates the
page without re-scoring.
Without the raw API cache, `python -m seft.rescore` re-scores the atlas in `data/computed/atlas/` from its stored
indicators. A variable added after the bundles were built stays missing until the locations are run again.

## Testing

`python -m pytest -q` runs the test suite on the example tehsils kept in git (no key or network).
`python tests/test_offline.py` starts a mock API and GeoServer serving a synthetic district. It runs the
full new-location workflow on a temporary copy of the repository, including a cut-off `lulc_vector`
response that must be back-filled, and checks that the district is merged into the atlas. No key or
network is needed.

## Method decisions and data caveats

The atlas Methodology tab and `docs/core_stack_api_issues.md` (CS-01 to CS-73) give the full account.
The decisions that most affect results are:

* **Watersheds on tehsil borders.** 972 of the 4,598 test MWS straddle tehsils, and the API returns each copy,
  sometimes with different values (CS-63). Each is counted once, using the copy from its home tehsil
  (the tehsil holding most of its village area).
* **Irrigation.** Non-kharif greenness overstates irrigation in sub-humid districts (CS-70). Groundwater
  irrigation is therefore scaled by the block stage of groundwater extraction, and the remainder counts
  as rainfed second cropping on residual moisture.
* **Rainfall.** CoRE precipitation is smoothed and departs from district normals (CS-68). Rainfall regimes
  use it rescaled to the normals in `knowledge/contexts.json`. Pune is left unscaled.
* **Groundwater change.** Modelled groundwater change (`delta_g`, `welldepth`) is biased strongly negative
  (CS-67). Absolute CGWB water-level thresholds are therefore switched off (`use_absolute: false`) and
  pooled percentiles are used. The block stage of extraction keeps its published 70/90/100% cut-offs.
* **Literacy.** CoRE literacy divides by total population including children aged 0–6 (CS-69), so the
  literacy threshold is lowered to match.
* **System shares.** The shares partition the MWS area. Raw shares below 100% leave the remainder as
  unclassified land in "other"; this happens in 18% of MWS, mostly in hilly tehsils (CS-73). Raw shares
  above 100% are scaled down. Systems at 1% or more are shown. A system is "present" at its own
  threshold (15%; 10% for tank and pastoral; 8% for peri-urban). Rule confidence never scales a share.
* **Community re-assessment.** The data result sets a prior that rises with intensity: triggered 0.60
  to 0.90, not triggered 0.15 to 0.35 (partial evidence), missing data 0.40. Rule confidence pulls the prior toward 0.5
  (high ×1, medium ×0.8, low ×0.6). Answers multiply the odds by likelihood ratios, and a stress counts
  as present at 0.5. The likelihood ratios are expert judgement and should be calibrated against field
  answers.
* **Other API caveats.** `green_credit` rows carry presigned S3 URLs, which are stripped on fetch (CS-62).
  Some responses are truncated; `audit` flags them (CS-59).

The JavaScript in `web/index.html` between `/*CORE-START*/` and `/*CORE-END*/` mirrors `seft/expr.py`,
`archetypes.py`, `signals.py`/`stresses.py` (applicability and pathways), `assess.py` and `schemes.py`. Keep them in step when changing that logic.
