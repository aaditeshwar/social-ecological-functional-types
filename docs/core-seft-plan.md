# core-seft: library plan

Python library for on-demand social-ecological analysis of CoRE Stack entities.
This is a plan only; the atlas CLI, `web/` and `knowledge/` in this repo stay as they are.

**PyPI / pip name:** `core-seft`  
**Import:** `from core_seft import Session, analyse`

An app (Commons Connect, a notebook, a state dashboard) creates a session with a CoRE Stack API key and a data folder, then calls `analyse`. Missing districts are fetched and cached. New signals and thresholds arrive as a **knowledge pack**, not a rewrite of the caller.

## Goals

* One function to analyse a **district**, **tehsil**, **micro-watershed (MWS)** or **waterbody**.
* Return public notes, the data and signals used, system mix, context, schemes, **intervention suggestions** (suited / possible, with landscape fit), and (for MWS/waterbody) community questions.
* Accept partial community answers and return a richer assessment (same rules as the atlas).
* Fetch-on-miss **at tehsil grain** (all tehsils of the district when `kind="district"`). Never pull a whole state or India from `analyse`.
* Keep knowledge (rules, thresholds, notes, questions, published pools) versioned independently of library code.
* Reuse this repo’s scorer. Do not fork the rule engine.

## Non-goals (v1)

* Serving `web/index.html` or writing atlas bundles. A `report` call that returns a briefing spec / HTML for one MWS or waterbody is in scope (see Report below); it does not serve the atlas.
* Ground-truth / census comparison / sheet rules.
* `analyse` resolving an entity with only a uid (callers pass **state and district**; tehsil when the kind is tehsil; uid when the kind is mws or waterbody).
* Bulk `fetch_india`. `fetch_state` may exist later as an explicit helper, never as a side effect of `analyse`.
* Fetching STAC / QML per tehsil. Layer legends live in `knowledge/report/` and are updated by hand.

## Public API

```python
from core_seft import Session

s = Session(data_dir="~/core-seft-data", api_key=None)  # api_key default: CORE_STACK_API_KEY
s.refresh_knowledge()                                   # optional; ships a default pack

r = s.analyse("district", state="Odisha", district="Koraput")
r = s.analyse("tehsil", state="Odisha", district="Koraput", tehsil="Jaypur")
r = s.analyse("mws", state="Odisha", district="Koraput", tehsil="Jaypur", uid="...")
r = s.analyse("waterbody", state="Odisha", district="Koraput", tehsil="Jaypur", uid="...")
r = s.analyse("mws", state="...", district="...", tehsil="...", uid="...",
              answers={"sys_irrigated_share": "less_than_model"})
```

Module-level `analyse(...)` is the same after `core_seft.configure(data_dir=..., api_key=...)`.

| Argument | Role |
|---|---|
| `kind` | `district` \| `tehsil` \| `mws` \| `waterbody` |
| `state`, `district` | CoRE Stack names, exact spelling |
| `tehsil` | required for `kind="tehsil"`; pass with `uid` for `mws` / `waterbody` so a miss downloads that tehsil |
| `uid` | required for `mws` and `waterbody` |
| `answers` | `{question_id: option_id}`; ignored for district/tehsil |
| `fetch` | default `True`: if the needed tehsil(s) are incomplete, fetch and cache them then score. `False`: raise with a clear miss |

Helpers (not used by `analyse` except on a cache miss):

* `s.fetch_tehsils(state, district, tehsils)` — named tehsils (API + geometry; waterbody layers when `include="waterbody"`).
* `s.fetch_district(state, district)` — all tehsils of that district.
* `s.refresh_knowledge(version="latest")` — install a knowledge pack into `data_dir/knowledge/`.
* `s.knowledge_version`, `s.library_version`.

### Fetch-on-miss

* Cache key is **tehsil** (`data_dir/raw/<state>/<district>/<tehsil>/...`). `kind="district"` fetches every tehsil of that district.
* `kind=tehsil|mws|waterbody` fetches only the tehsil in scope (pass `tehsil=` for an uncached uid).
* Waterbody analysis needs watershed datasets **and** `swb_layers.json.gz`. A waterbody miss may fetch layers for that tehsil even if MWS data are already cached.
* Incomplete tehsils: try GeoServer back-fill as `seft.cli fetch` does; still-incomplete datasets are scored as unknown, not a hard fail, unless `lulc_vector` is missing (cannot build MWS records).

## Result envelope (every kind)

```text
kind, state, district, tehsil?, uid?
library_version, knowledge_version
identity          # names, counts, area where known
notes             # list of {id, label, public_note, type} for stresses/opportunities that are present
evidence          # indicators / signals actually used (see below)
questions         # atlas questions with must-ask scores (MWS/waterbody), or []
commons_connect   # Commons Connect questions with must-ask scores (MWS/waterbody)
answers_applied   # echo of answers, or {}
interventions     # suited/possible suggestions (entity) or frequency counts (district/tehsil)
```

### `kind="mws"`

Built from `pipeline.score` (and mix/context already on the record).

* **identity:** uid, home tehsil, all tehsils the MWS straddles, area_ha, area_km2, n_villages, canal project names.
* **context:** one class per dimension (rainfall regime, aquifer, terrain, groundwater category, canal access) with labels, plus `rain_norm` / `rain_factor`.
* **mix:** `shares`, `labels`, `present`, `dominant` / `dominant_label`, `raw_total` (same as `archetypes.finish`). If answers include system questions, this is the **updated** mix; include `mix_before` when it changed.
* **production_systems:** taxonomy systems the signals find present (same chips as Explore).
* **villages:** cluster assigned by largest overlap: name, population, ST/SC, literacy, livestock, overlap share.
* **observed_stresses:** production system → observed stress → status, intensity, severity, posterior, band, public note, triggered pathway ids.
* **pathways:** each causal-pathway rule that applies: status, intensity, public note, `signals_on`, `signals_unknown`, data values for those signals.
* **signals:** id, kind, grade, on/unknown, threshold used (absolute or pooled).
* **indicators:** values for variables that appear in those signals or in the mix helpers (not the entire variables.json dump unless asked via `detail="full"`).
* **schemes:** matched schemes (`id`, name, level, relevant_components, because, archetypes, caution/status from knowledge).
* **interventions:** from `seft.interventions.suggest` (catalogue `knowledge/interventions.json`). Each entry: id, name, side (supply/demand), category, fit (`suited` / `possible` / omit `not suited` by default), stresses it addresses (`because`), short `what`, `where`, `landscape`, caution, linked scheme ids. Ranked suited first. Recomputed after answers so suggestions follow the updated mix and posteriors.
* **questions:** atlas questions with `show_if` true, ranked by must-ask score (0–100, band must/useful/skip, why), options, which stresses/systems they affect. Same scoring as Explore (`seft.priority`). After `answers`, posteriors and mix update; return a short **diff**.
* **commons_connect:** Commons Connect inform questions (landscape, resource mapping except the per-waterbody form, planning) with the same must-ask scores as the field-visit tab. Planning work-type questions use intervention landscape fit. `detail="summary"` drops skip-band items.
* **must_ask_summary:** counts of must / useful / skip for atlas and Commons Connect.

### `kind="waterbody"`

Built from `seft.wb.score` / assess.

* **identity:** uid, type, type_label, type_description, status (`regular` / `rarely_wet` / `new`), area, home MWS uid, tehsil, stream order, lon/lat, covering villages.
* **type:** assigned type, type fields (`inflow`, `ownership` if answered), why (which type rule).
* **roles:** irrigation, drought protection, fishery, livestock, recharge, domestic (0–1); labels on `evidence.role_labels`.
* **context / mix:** copied from the **home MWS** (landscape setting, not a waterbody mix).
* **observed_stresses / rules:** waterbody rules with public notes, intensities, signals used; `not applicable` omitted from `notes` but listed in `pathways` if `detail="full"`.
* **schemes:** from `knowledge/waterbody/schemes.json`.
* **interventions:** same catalogue, keyed by `addresses_wb` and `wb_types`; landscape fit is evaluated on the **home MWS** (`seft.wb.score.iv_env`). Suited and possible only, unless `detail="full"`.
* **questions:** type and stress questions ranked by must-ask score (type: would an answer change the type; stress: same as MWS), same protocol as `wb-assess` / Explore.
* **commons_connect:** the waterbody form questions with must-ask scores (atlas matches weighted in).
* **must_ask_summary:** counts of must / useful / skip.
* **indicators:** waterbody variables plus the home-MWS fields the rules read (`mws_*`, `share_*`, `ctx_*`).

### `kind="district"` and `kind="tehsil"`

No community answers. Aggregate entity scores in that unit (tehsil = MWS whose **home** tehsil matches).

* **identity:** name, tehsil list (district), n_mws, n_villages, n_waterbodies (if layers cached; else omit or fetch layers only if already present).
* **mix:** area-weighted mean shares; dominant system of the unit.
* **context:** distribution of classes (counts or area shares) per dimension.
* **observed_stresses:** for each stress, share of MWS where present, mean intensity among those, public note (the taxonomy note, not a new district-specific note).
* **schemes:** schemes that match often (count / share of MWS), with names.
* **interventions:** interventions that are suited in many MWS of the unit (count / share), with names and side.
* **waterbodies (optional section):** counts by type and status, recent ponds, firing rates of waterbody rules — only if waterbody layers are in the cache; do not fetch layers for a district query unless `include="waterbody"`.
* **tehsils:** for `kind=district`, a compact per-tehsil row so a UI can call `kind=tehsil` next.
* **questions:** `[]`.
* **evidence:** the pooled thresholds used and n scored; not every MWS’s signal vector.

## Cache (`data_dir`)

Layout mirrors this repo so `seft.fetch` / `seft.load` can be pointed at a different root:

```text
data_dir/
  raw/<state>/<district>/<tehsil>/*.json
  raw/<state>/<district>/<tehsil>/swb_layers.json.gz
  geo/geometry_raw.json          # or per-district geo files if we split later
  knowledge/                     # installed pack (manifest + json)
  index.json                     # which districts are complete, tehsil lists, uid→tehsil maps
```

v1 can keep one `geometry_raw.json` (as now). Splitting geo by district is an optimisation, not required for the API.

`Session` sets the cache root the way today’s code uses `seft.util.ROOT / 'data'`. Implementation: pass `data_dir` into fetch/load (small plumbing), do not require the git repo.

## Knowledge packs

**Problem today:** each JSON has its own `"version"` (`signals` 0.1, `taxonomy` 0.4, …). Apps cannot pin that.

**Pack** = one versioned bundle:

* `knowledge/*.json`
* `knowledge/waterbody/*.json`
* `pools.json` — published percentile thresholds from the reference sample, with their provenance (written by `run --update-pools` / `wb-run --update-pools`)
* `manifest.json` — `version`, `date`, `min_library`, `datasets_required`

**Maintainer workflow**

Do this in the git repo. Source of truth is the `knowledge/` folder on `main`. The zip is only a snapshot for apps that pin a pack; **do not commit the zip**.

### Where versions live (two clocks)

| Clock | File | Field | Who reads it |
|---|---|---|---|
| **Knowledge pack** | `knowledge/manifest.json` | `"version"` e.g. `"1.4.0"` | `analyse` stamps this as `knowledge_version`. The GitHub tag and zip **file name** must match this string. |
| Pack vs library | `knowledge/manifest.json` | `"min_library"` e.g. `"0.1.0"` | Session refuses the pack if installed `core-seft` is older. |
| **Library** | `pyproject.toml` (`[project] version`) and `core_seft/__init__.py` (`__version__`) | e.g. `"0.1.0"` | `analyse` stamps this as `library_version`. Bump when fetch / `analyse` code changes; publish with [Publishing the library (PyPI)](#publishing-the-library-pypi). |
| Per-file changelog | `"version"` inside `signals.json`, `taxonomy.json`, … | e.g. `"0.4"` | Humans and `validate` only. **Not** what apps pin. Do not keep these in lockstep with the pack. |

Bump **only** `knowledge/manifest.json` `"version"` when you publish a pack. Use [semver](https://semver.org/) on that field:

* **patch** (`1.4.0` → `1.4.1`) — wording, `public_note`, sources, scheme text, intervention `what` / `caution`. Scoring of a cached district does not change.
* **minor** (`1.4.1` → `1.5.0`) — new or changed signals, thresholds, questions, rules, intervention `suits` / `avoid`, or regenerated `pools.json`, that still run on **existing** district caches.
* **major** (`1.5.0` → `2.0.0`) — new variables (callers must re-fetch the district), or a change to the `analyse` result shape. Also raise `"min_library"` if the new pack needs a newer `core-seft`.

Also set `"date"` (ISO date) in `manifest.json`. If the pack needs extra CoRE Stack datasets, add their names to `"datasets_required"` so `analyse` can tell the caller to re-fetch.

### 1. Edit knowledge JSON in this repo (including the manifest)

There is no separate pack-source tree. Author the rules in `knowledge/`.

**When the pack version changes, always edit** `knowledge/manifest.json`: `"version"`, `"date"`, and `"min_library"` / `"datasets_required"` if those apply.

**Also edit the files that actually changed**, under `knowledge/` (watershed) and/or `knowledge/waterbody/`. How to write notes and questions: `knowledge/README.md`, `knowledge/waterbody/README.md`. Typical files:

* Watershed: `variables.json`, `contexts.json`, `archetypes.json`, `signals.json`, `taxonomy.json`, `causal_graph.json`, `schemes.json`, `questions.json`, `interventions.json`, `sources.json`, `commons_connect.json`.
* Waterbody: `knowledge/waterbody/{types,variables,signals,roles,rules,schemes,questions,sources}.json`.
* `knowledge/pools.json` — **do not hand-edit**. `run --update-pools` and `wb-run --update-pools` (over the full default locations files, not `--examples`) write it with its provenance (districts, tehsils, counts, compute and fetch dates); see the README, "Data and commands". `core_seft.knowledge.dump_pools_from_atlas` (copies the pools from a full atlas's `web/data` indexes, keeping the provenance) is only for older builds. Skip this for a wording-only patch.

**Leave out of the pack** (do not zip): `knowledge/README.md`, `knowledge/waterbody/README.md`, `__init__.py`, `__pycache__`. `sheet_rules.json` is for the atlas ground-truth CLI, not `analyse`; including it in the zip is harmless because install copies every `*.json`.

Check expressions and ids, then (if scoring changed) rebuild atlas outputs so pools and the web atlas match the JSON:

```bash
python -m seft.cli validate
python -m seft.cli wb-validate
# if signals, rules or variables changed (over the full locations files; --examples in a clone without them):
python -m seft.cli run
python -m seft.cli wb-run
# if the pools sample changed: run --update-pools and wb-run --update-pools instead
```

Commands, options (`--merge`, `--update-pools`, `--examples`) and what is kept in git are explained in one place in the README, "Data and commands".

Commit the JSON (including `manifest.json` and `pools.json` if regenerated) on `main` as usual.

### 2. Build the zip and attach it to a GitHub Release

Build the zip locally, upload it as a **Release asset**, then delete the local file. It does not live in git.

**Contents of the zip** — JSON only, with a `knowledge/` prefix (preferred). `refresh_knowledge` also accepts the same files at the zip root. Example for pack `1.4.0`:

```text
core-seft-knowledge-1.4.0.zip
└── knowledge/
    ├── manifest.json          # "version" must be "1.4.0"
    ├── pools.json
    ├── variables.json
    ├── contexts.json
    ├── archetypes.json
    ├── signals.json
    ├── taxonomy.json
    ├── causal_graph.json
    ├── schemes.json
    ├── questions.json
    ├── interventions.json
    ├── sources.json
    ├── commons_connect.json
    └── waterbody/
        ├── types.json
        ├── variables.json
        ├── signals.json
        ├── roles.json
        ├── rules.json
        ├── schemes.json
        ├── questions.json
        └── sources.json
```

**Tag, zip name, and URL must match `manifest.json` `"version"`.** `Session.refresh_knowledge("1.4.0")` downloads this exact URL (`core_seft/knowledge.py`, `GITHUB_RELEASE`). A different tag or asset name 404s.

| Piece | Exact value for pack `1.4.0` |
|---|---|
| Git tag | `knowledge-1.4.0` |
| Zip **file name** (Release asset) | `core-seft-knowledge-1.4.0.zip` |
| Download URL | `https://github.com/aaditeshwar/social-ecological-functional-types/releases/download/knowledge-1.4.0/core-seft-knowledge-1.4.0.zip` |

Create the zip from the repo root (only `*.json`, keep the `knowledge/` prefix):

```bash
python -c "from pathlib import Path; import zipfile
ver='1.4.0'; root=Path('knowledge'); z=Path(f'core-seft-knowledge-{ver}.zip')
with zipfile.ZipFile(z,'w',zipfile.ZIP_DEFLATED) as zh:
    for p in root.rglob('*.json'):
        zh.write(p, Path('knowledge')/p.relative_to(root))
print(z.resolve())"
```

Create a GitHub Release on **this** repo (`aaditeshwar/social-ecological-functional-types`), on the commit that contains this `manifest.json` (usually `main`):

1. Releases → Draft a new release.
2. **Tag:** `knowledge-1.4.0` (create the tag on that commit). This is a pack tag, not a PyPI / library tag (`v0.2.0` would be separate).
3. Title e.g. `Knowledge pack 1.4.0`. Notes: patch / minor / major, and what changed.
4. Attach the file `core-seft-knowledge-1.4.0.zip` as a binary asset. Do not paste the zip into the release body.
5. Publish, then confirm the asset URL matches the table.

```bash
gh release create knowledge-1.4.0 core-seft-knowledge-1.4.0.zip \
  --title "Knowledge pack 1.4.0" \
  --notes "Minor: …"
```

v1 does not auto-publish packs from CI.

### 3. After publish

Apps already on that `core-seft` install pick up the pack with:

```python
s.refresh_knowledge("1.4.0")   # pin; downloads the Release zip into data_dir/knowledge/
s.refresh_knowledge()          # "latest": copy the pack bundled with this install (repo/wheel); no network
```

`analyse` then stamps `knowledge_version="1.4.0"`. Callers who do not refresh keep using JSON already in `data_dir/knowledge/` or the bundled pack.

**User workflow:** same two `refresh_knowledge` calls. The wheel / git checkout ships a default pack (`knowledge/` in this repo), so scoring works offline on an already-cached district without a Release download.

**Compatibility:** if pack `min_library` > installed library, refuse and ask to upgrade `core-seft`. If pack needs a dataset absent from the district cache, tell the caller to re-fetch that district.

**Pools** always come from the pack, never recomputed from the user’s one district.

## Publishing the library (PyPI)

Packs change rules. The library changes fetch, cache, and the `analyse` contract. Publish **`core-seft`** to PyPI when those change. A library release does **not** replace a knowledge GitHub Release; the two clocks stay independent.

The wheel always ships the `knowledge/` folder from the tagged commit (`[tool.setuptools.package-data]` in `pyproject.toml`). That bundled pack is what `s.refresh_knowledge()` (no version) copies. Pinning `s.refresh_knowledge("1.4.0")` still downloads the GitHub zip.

**Do not commit** `dist/`, `*.egg-info`, or the built wheel / sdist.

### When to bump

Use [semver](https://semver.org/) on the **library** version (this is not the pack version):

* **patch** (`0.1.0` → `0.1.1`) — fetch, cache, or scoring bugfix; `analyse` kwargs and result fields stay the same. Tehsil-grain fetch is this kind of change.
* **minor** (`0.1.1` → `0.2.0`) — additive API (new helper, new optional field, new `kind`). Existing calls keep working.
* **major** (`0.2.0` → `1.0.0`) — breaking `analyse` contract (removed or renamed fields, different miss/error behaviour that callers must handle).

If a knowledge pack needs this library, set that pack’s `"min_library"` to this version. **Publish the wheel first**, then the pack: `Session` refuses a pack whose `min_library` is newer than the installed library. Do not set `"min_library"` above a version that is not yet on PyPI if apps will refresh that pack.

### 1. Bump version strings and commit

Edit **both** of these to the same string (example `0.1.1`):

| File | Field |
|---|---|
| `pyproject.toml` | `[project] version` — this is what PyPI and `pip` show |
| `core_seft/__init__.py` | `__version__` — this is what `analyse` stamps as `library_version` |

Also bump `seft/__init__.py` `__version__` if you want the atlas CLI in the same wheel to report the same number. Tests that pass a versions dict into `present_*` can stay; tests that assert `r.library_version` against the live library must match the new string.

```bash
python -m unittest tests.test_core_seft
```

Commit on the branch you release from (usually `main`).

### 2. Build and upload the wheel

From the repo root, with a clean `dist/` (delete leftover `core-seft-0.1.0*` artifacts first):

```bash
python -m pip install --upgrade build twine
python -m build
python -m twine check dist/*
python -m twine upload dist/*
```

On Windows use `python -m pip` / `python -m build` / `python -m twine` if Application Control blocks `pip.exe`.

**Auth:** a PyPI API token for the `core-seft` project. Do not put the token in git or in this file.

```bash
export TWINE_USERNAME=__token__          # bash
export TWINE_PASSWORD=pypi-...           # the token, including the pypi- prefix
# PowerShell:
# $env:TWINE_USERNAME = "__token__"
# $env:TWINE_PASSWORD = "pypi-..."
```

PyPI versions cannot be reused. If the upload succeeds, that version is spent even if you then find a mistake — bump again.

Optional dry run: `python -m twine upload --repository testpypi dist/*` then `python -m pip install -i https://test.pypi.org/simple/ core-seft==0.1.1`.

v1 does not auto-publish wheels from CI.

### 3. Tag and after publish

This is a **library** tag, not a pack tag (`knowledge-1.4.0`).

| Piece | Exact value for library `0.1.1` |
|---|---|
| Git tag | `v0.1.1` |
| PyPI project | [`core-seft`](https://pypi.org/project/core-seft/) |
| pip pin | `python -m pip install core-seft==0.1.1` |

```bash
git tag v0.1.1
git push origin v0.1.1
```

Confirm https://pypi.org/project/core-seft/0.1.1/ exists, then:

```bash
python -m pip install --upgrade core-seft
python -c "import core_seft; print(core_seft.__version__)"
```

Apps already installed pick up the new fetch / `analyse` code only after they upgrade. They keep their `data_dir` cache. Knowledge still comes from the pack bundled in that wheel, or from `refresh_knowledge("…")`.

## What to reuse (no rule fork)

| Need | Existing |
|---|---|
| Download district | `seft.fetch.fetch_all` with a one-district locations dict |
| Waterbody layers | `seft.wb.layers.fetch_all_layers` |
| MWS records | `seft.load.load_district` |
| Indicators, mix, context | `seft.pipeline.run` on that district, **passing pack pools** (`pools=` already exists) |
| Score one MWS | `seft.pipeline.score` (includes `r['interventions']`) |
| Intervention suggestions | `seft.interventions.suggest` |
| Answers | `seft.assess` |
| Waterbody score | `seft.wb.build` + `seft.wb.score` + `seft.wb.assess` |
| District/tehsil roll-up | same aggregations as `export.write_web` district summaries, filtered by home tehsil |

New code should be a thin package `core_seft/` (or `seft/api.py` re-exported) that: locates the entity, ensures the district cache, runs the existing pipeline on **that district only**, picks the uid or aggregates.

Do not run the full `config/locations.json` sample inside `analyse`.

## Repo structure

Stay in this repository. Do not split a second git repo for v1.

Add:

* `pyproject.toml` — package name `core-seft`, package dir including `seft` + a small `core_seft` façade.
* `core_seft/` — `Session`, `analyse`, result dataclasses, knowledge-pack install. Calls into `seft.*`.
* `docs/core-seft-plan.md` — this file.
* Later: `docs/core-seft.md` user README (install, `analyse`, packs) — to be written as the first implementation step, from the “Target README” outline below.

Keep: `web/`, `seft/cli.py`, `knowledge/`, `tests/test_offline.py` (computed results and the atlas bundles live in `data/computed/`, shared by the commands and the library). Atlas remain the maintainer product; `core-seft` is how other software calls the same engine.

Plumbing change: `seft.util.ROOT` / `raw_dir` must honour a cache root for library use. CLI default remains the repo.

## Target README outline (write fully when implementing)

1. What `core-seft` is (four entity kinds; knowledge vs cache).
2. Install: `pip install core-seft`; `CORE_STACK_API_KEY`; choose `data_dir`.
3. `Session` + `analyse` examples for district, tehsil, mws, waterbody, and mws with answers.
4. Fetch-on-miss: district only; `fetch=False`.
5. Result fields: notes, mix, context, schemes, interventions, evidence, questions.
6. `refresh_knowledge` and pinning.
7. Names must match CoRE Stack (`get_active_locations`).
8. Pointers to `knowledge/README.md` and `knowledge/waterbody/README.md` for how notes and questions are authored.
9. Sample notebooks (see phase 8).

## Sample notebooks

After the library can score a cached district, add Jupyter notebooks under `notebooks/` (shipped with the repo, not required on `pip install`). Each notebook should run top to bottom against a **small cached district** (or the mock from `tests/test_offline.py`) so reviewers do not need a full India fetch.

Suggested set:

1. **`01_analyse_mws.ipynb`** — `Session`, `analyse("mws", ...)`, print mix, **intro_note**, context, notes, schemes, interventions, evidence; then pass partial `answers` and show the diff.
2. **`02_analyse_waterbody.ipynb`** — one waterbody: type, roles, intro_note, home-MWS context, rules, schemes, interventions; `kind="waterbody-impact"`.
3. **`03_district_and_tehsil.ipynb`** — `kind="district"` then drill into one tehsil; intro notes; no answers.
4. **`04_fetch_and_knowledge.ipynb`** — `fetch=False` miss vs fetch-on-miss for one district; `knowledge_version` on the result (refresh can be shown as a commented cell if it needs the network).
5. **`05_impact_and_predict.ipynb`** — `predict_impact` (new pond / desilting) and `site_suitability`.
6. **`06_report.ipynb`** — `report()` HTML briefing for an MWS and a waterbody.

Notebooks use the same public API as Commons Connect would. Keep secrets in the environment (`CORE_STACK_API_KEY`), never in the notebook file.

## Implementation phases

**0. Contract.** Result dataclasses (or TypedDicts) for the four kinds; tests with one frozen MWS/waterbody JSON (no network). This locks mix/context/schemes/interventions/notes before plumbing.

**1. Cache root.** Parameterise `raw_dir` / geo path. CLI behaviour unchanged.

**2. MWS `analyse`.** Load one cached district, score with pack pools, return full MWS result including mix, context, schemes, interventions, questions. Answers path.

**3. Fetch-on-miss.** If the needed tehsil(s) are incomplete and `fetch=True`, `fetch_all` for those tehsils (`kind="district"` uses `get_active_locations` for the tehsil list).

**4. District and tehsil.** Aggregate the district run; tehsil filters home tehsil.

**5. Waterbody.** Ensure layers; score; include home-MWS mix/context; type/roles/schemes/interventions/questions.

**6. Knowledge packs.** `manifest.json`, ship default pack in the wheel, `refresh_knowledge` from GitHub Releases. Stamp versions on results.

**7. Package.** `pyproject.toml`, `pip install core-seft`, a short user README. Offline test: mock district (extend `tests/test_offline.py` or a smaller `tests/test_core_seft.py`).

**8. Sample notebooks.** Write the notebooks above against a cached or mock district; link them from the user README. They are the worked examples of `analyse` for MWS, waterbody, district/tehsil, fetch-on-miss and knowledge version.

## Open choices (defaults if unspecified)

* **Tehsil list for a new district:** `list_tehsils` (every tehsil with CoRE Stack data). Do not use
  `get_active_locations` as a gate: that route is the Commons Connect field subset. The caller may pass
  `tehsil=` to fetch one tehsil without listing the district.
* **Uid not in district:** error, do not search other districts.
* **`detail="full"`:** include every indicator and every not-applicable rule; default is “present stresses + evidence that fed them + mix/context/schemes”.
* **Import path:** `core_seft` is the supported name; `seft.analyse` may alias it.

## Out of scope until asked

* `fetch_state`.
* Splitting `geometry_raw.json` per district.
* Publishing knowledge packs or PyPI wheels automatically from CI (manual tag / `twine upload` is enough for v1).
* A REST server; Commons Connect can import the library.
* `report(kind="tehsil"|"district")` (choropleth rollups). First slice is `mws` and `waterbody`.

## Report (HTML briefing)

A second library call on top of `analyse`. It does **not** change the `analyse` contract. Scoring stays one engine; `report` is presentation.

```python
page = s.report("mws", state="...", district="...", tehsil="...", uid="...",
                persona="facilitator")   # or expert | officer
page.to_dict()   # JSON spec the JS renderer draws
page.to_html()   # one-file HTML: inlined renderer + spec; WMS as GetMap images (file:// safe)
```

Same location arguments as `analyse`, plus `persona` and the same `answers=` (a new full spec, not a patch). `kind` is `mws` or `waterbody`. Default persona is `facilitator`.

### What `report` reuses vs what it computes

* Inner `analyse(...)` for the entity (and, for a waterbody, the home MWS; impact only if a registry has something to say).
* Inner `analyse("tehsil")` for **prevalence** (“this stress is flagged in X% of the tehsil”) — those records are already scored when one MWS of the tehsil is analysed.
* Optional sibling **indicator means** only where a chapter template names them.
* Mask GeoJSON from `geometry_raw.json` (MWS) or `swb_layers.json.gz` (waterbody).
* WMS URLs from `knowledge/report/layers.json` name templates (GeoServer `:8443`). No STAC fetch. No API key in the HTML.

Fetch-on-miss is the same as `analyse`. Map tiles are a browser concern: if WMS fails, the renderer keeps prose and stats.

### Spec spine (JS renderer is dumb)

`intro` (note + vector location map) → landscape (one layer by dominant mix) → one chapter per present stress/opportunity (public note, one map, a few stats) → actions → people → check (must-ask, phrased for the persona). Maps are evidence for a sentence; unused layers stay out.

Personas change depth and wording, not which stresses exist. Bindings (stress → layer, captions, which stats) live in the knowledge pack (`knowledge/report/`).

### Phases

1. Knowledge: `layers.json`, `chapters.json`, `personas.json` (legends transcribed once from GeoServer / IndiaSAT; update by hand).
2. `ReportResult` + `Session.report` building the spec from `analyse` (no `AnalyseResult` change).
3. JS renderer + HTML shell (WMS GetMap `<img>` + SVG outline so `file://` works; maps optional).
4. Tests against the Godda cache; document in `docs/core-seft.md`.
