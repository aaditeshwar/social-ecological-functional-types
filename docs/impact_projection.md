# Impact projection of Commons Connect works

`seft` projects what planned Commons Connect works should deliver: increased recharge, drought-protected area, households, income and carbon from plantations, forests and commons, year by year. It sums them by village, checks the runoff each micro-watershed's structures capture, and scores how evenly the benefits reach caste groups. It is ex-ante (the outcome layer of stewardship reporting), not a measured result. The method, every rule and every constant with its source are in the addendum report, [`docs/report/SEFT-impact-projection.md`](report/SEFT-impact-projection.md), and on the atlas's Commons Connect view (Impact projection tab).

- Knowledge: `knowledge/impact/projection.json` (rules, variables, constants with basis and sources), references in `knowledge/impact/references.json`.
- Code: `seft/impact/projection.py` (pure: works, settlements and contexts in, results out); `core_seft.Session.project` resolves each work's micro-watershed and, for maintenance, its CoRE Stack waterbody.
- Form changes the projection would use are listed in [`docs/commons_connect_requests.md`](commons_connect_requests.md).

## Running it

```bash
python -m seft.cli project --works examples/projection/godda_plan.json --csv works.csv          # writes projection.json
python -m seft.cli project --works plan.json --settlements settlements.json --state Jharkhand --district Godda \
    --horizon 15 --weights sc=1.5,st=1.5 --out result.json
python tools/project_impact.py --works plan.json --data-dir <core-seft data folder>                # without the CLI
```

```python
import core_seft
r = core_seft.project(works, settlements, state="Jharkhand", district="Godda", horizon=10, weights={"st": 1.5})
r["village"]["first_year"], r["runoff_cap"], r["equity"]["index_benefits"]
```

The plan file is a list of works, or `{"works": [...], "settlements": [...], "state": ..., "district": ...}`. `--no-fetch` uses cached data only. A work outside the cached micro-watersheds is projected with the default landscape context and flagged.

## A work

One dict per Commons Connect form submission. Field names follow the forms; dimensions in feet, areas in acres.

| Field | Meaning |
|---|---|
| `id` | Any identifier |
| `work_type` | The form's name for the work (`Check dam`, `Farm pond`, `Continuous contour trenches (CCT)`, `Bunding:Contour bunds/ graded bunds`, `Community Pond`, `Well`, `Plantation`, ...) or a SEFT type id |
| `length_ft`, `width_ft`, `height_ft`, `depth_ft`, `diameter_ft` | Dimensions on the form; a missing one takes the type's default and the work is flagged |
| `spacing_ft`, `area_acres` | Spacing of bund or trench lines, or area treated (requested form fields) |
| `count` | Number of identical structures (default 1) |
| `lat`, `lon` | Location of the work: places it in its micro-watershed |
| `state`, `district` | When not given for the whole plan |
| `year` | Completion year (planting year for plantations): the series start here |
| `demand_type` | `Community_demand`, `Individual_demand`, ... |
| `gender` | Of an individual beneficiary (reported, not used in the index) |
| `settlement` | The typed beneficiary settlement; matched by name, else to the nearest settlement within 2 km |
| `beneficiary_hh` | Number of beneficiary households, when known (requested form field) |
| `repairs` | Maintenance: the form's repair names (`De_sitling`, `Breach_in_embankments`, ...); makes the work a maintenance work |
| `silt` | Maintenance: `Low`, `Moderate` or `High` (the form's amount of silt) |
| `silt_volume_m3` | Maintenance: volume to be desilted, when known (requested form field) |
| `wb_area_ha` | Maintenance: water-spread area; found from the CoRE Stack waterbody at the location when missing |
| `species`, `saplings`, `model` | Plantations: species list, total saplings, `Orchard_development`, `Block_plantation`, `Boundary_plantation`, `Silvi_pasture` or `Homestead_plantation` |
| `mws` | Micro-watershed id, in place of `lat`/`lon` (the atlas's scoring tab writes it); maintenance works then need `wb_area_ha` |
| `activities` | Forest patch (`work_type: "Forest"`): a list of `{"activity": <the form's label, e.g. "Assisted Natural Regeneration (ANR)">, "area_ha": ...}`; or one activity as the `work_type` with `area_ha` |
| `area_ha` | Forest activity area (hectares, as the forest form asks) |
| `total_cluster` | Livelihood works (`Livestock`, `Kitchen garden`, `Fisheries`): members of the cluster; kitchen gardens also take `area_acres` |

## A settlement

From the settlement form: `name`, `lat`, `lon`, `number_households`, `count_sc`, `count_st`, `count_obc`, `count_general`, `landless_farmers` (taken as landless households), `marginal_farmers`.

## The result

| Key | Contents |
|---|---|
| `works[]` | Per work: type, family, new or maintenance, micro-watershed, storage, `first_year` (recharge m³, drought-protected ha, income ₹, carbon t CO₂), `series` (one row per year), households, flags (defaults used, missing context, not quantified) |
| `village` | `first_year`, `over_horizon` and `by_year` totals (sums, no union), households, trees alive, plantation, forest and kitchen-garden area |
| `runoff_cap[]` | Per micro-watershed: annual runoff, storage of existing structures, runoff the works capture, share, cap, warning and message |
| `equity` | Per caste group: household, demand and benefit shares and representation; `index_demands`, `index_benefits`, weights; landless representation; landless-plus-marginal share of benefits; settlement matches |
| `women` | Share of individual demands with a woman beneficiary |
| `statements` | The ex-ante caveat, demand-side note and, when wells or canals are planned, the irrigation-efficiency statement |

The atlas's Commons Connect view has a **Score a plan** tab that runs the same rules in the browser (a JavaScript copy checked against this module by `tests/test_projection_js.py`): choose a micro-watershed, start from a template in `knowledge/impact/projection.json` (`templates`: watershed development, agroforestry and livelihoods, forest and commons restoration, waterbody rejuvenation), switch works on or off, edit them, and add settlements for the equity index. Its plan JSON runs unchanged through `python -m seft.cli project --works plan.json`.

An example notebook with several plans is `notebooks/07_impact_projection.ipynb`. Reduced withdrawal (demand-side works) is not projected: Commons Connect does not yet record such works.
