# Impact projection of Commons Connect works

`seft` projects what planned Commons Connect works should deliver: increased recharge, drought-protected area, households, income and carbon from plantations, forests and commons, year by year. It sums them by village, checks the runoff each micro-watershed's structures capture, and scores how evenly the benefits reach caste groups. It is ex-ante (the outcome layer of stewardship reporting), not a measured result. The method, every rule and every constant with its source are in the addendum report, [`docs/report/SEFT-impact-projection.md`](report/SEFT-impact-projection.md), and on the atlas's Commons Connect view (Impact projection tab).

- Knowledge: `knowledge/impact/projection.json` (rules, variables, constants with basis and sources), references in `knowledge/impact/references.json`.
- Code: `seft/impact/projection.py` (pure: works, settlements and contexts in, results out); `core_seft.Session.crude_projection` resolves each work's micro-watershed (rainfall, runoff, aquifer, terrain, surface-water share, land cover, canopy density and height classes, and fire detections from the CoRE Stack; the agro-climatic zone from the district) and, for maintenance, its CoRE Stack waterbody.
- Form changes the projection would use are listed in [`docs/commons_connect_requests.md`](commons_connect_requests.md).

## Running it

```bash
python -m seft.cli crude_projection --works examples/projection/godda_plan.json --csv works.csv          # writes projection.json
python -m seft.cli crude_projection --works plan.json --settlements settlements.json --state Jharkhand --district Godda \
    --horizon 15 --weights sc=1.5,st=1.5 --out result.json
python tools/project_impact.py --works plan.json --data-dir <core-seft data folder>                # without the CLI
```

```python
import core_seft
r = core_seft.crude_projection(works, settlements, state="Jharkhand", district="Godda", horizon=10, weights={"st": 1.5})
r["village"]["first_year"], r["runoff_cap"], r["equity"]["index_benefits"]
```

The plan file is a list of works, or `{"works": [...], "settlements": [...], "existing_works": [...], "state": ..., "district": ...}`. `existing_works` (same fields, optional) are works already built: with settlements, the result also gives `equity_existing` (them alone) and `equity_with_existing` (them and the plan), so a plan can be judged by how it changes who benefits. `--no-fetch` uses cached data only. A work outside the cached micro-watersheds is projected with the default landscape context and flagged.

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
| `silt_to_fields`, `silt_fields_share` | Desilting: whether the silt is spread on fields (`false` or `no`: no nutrients credited) and the share spread (0-1 or %); also read from `cc` (requested on the maintenance forms, S8). Default: `silt_field_share` (80%) of it is |
| `wb_area_ha` | Maintenance: water-spread area; found from the CoRE Stack waterbody at the location when missing |
| `species`, `saplings`, `model` | Plantations: species list, total saplings, `Orchard_development`, `Block_plantation`, `Boundary_plantation`, `Silvi_pasture` or `Homestead_plantation` |
| `mws` | Micro-watershed id, in place of `lat`/`lon` (the atlas's scoring tab writes it); maintenance works then need `wb_area_ha` |
| `activities` | Forest patch (`work_type: "Forest"`): a list of `{"activity": <the form's label, e.g. "Assisted Natural Regeneration (ANR)">, "area_ha": ...}`; or one activity as the `work_type` with `area_ha` |
| `area_ha` | Forest activity area (hectares, as the forest form asks) |
| `forest_type` | Optional: `thorn`, `dry_deciduous`, `moist_deciduous` or `semi_evergreen` (else from the micro-watershed's rainfall) |
| `condition` | Optional: `dense`, `moderate`, `open`, `scrub` or `barren` (else from the CoRE Stack land cover of the micro-watershed) |
| `grazing_mode` | Grazing management: `rotational` (default) or `protected` (closed, cut-and-carry) |
| `ntfp_products` | NTFP management: a list of products (`mahua_flower`, `mahua_seed`, `tamarind`, `sal_seed`, `sal_leaves`, `tendu`, `chironji`, `amla`, `harra`, `baheda`, `lac`, `kusum_seed`, `karanj_seed`, `honey`, `mushroom`, `other`), each a name or `{"product": ..., "quantity": ..., "trees_per_ha": ...}`; quantity in kg a year (standard bags for tendu, ₹ for other) |
| `collective_marketing` | `true` if the NTFP is sold through a collective (adds the price premium) |
| `length_ft`, `width_ft`, `depth_ft` of a canal | A canal (taken as unlined; default 50 m × 5 m × 3 ft) seeps `canal_seepage_m_day` (GEC-2015) × wetted area × `canal_days` (× `canal_hardrock_share` in hard rock) and irrigates a strip of `canal_buffer_m` on each side in rabi and protects it in kharif (`works[].irrigated_ha`). Drainage/soakage channels (default 50 m) follow the trench rule; diversion drains are not quantified |
| `cc` | Forest patch given as the Commons Connect forest forms' answers, by question name and option id (ODK's space-separated multiple choice or a list): `fp_area`, `fp_households`, `fp_land_use`, `fp_ntfp`, `fp_problems`, `fp_degraded`, `fp_degraded_why`, `fp_managed_by`, `fp_rights`, `fp_rules`, `fpl_activities`, `fpl_who`, `fpl_households`, and the landscape form's `ls_4_5`. SEFT infers the area, activities and their areas, forest type, condition, fire, grazing mode, NTFP products and quantities (households × the quantity a household collects, at most the patch's area × what a hectare yields × its condition ÷ the moderate class, halved outside the sal-mahua belt; the households of the matched settlement when the form gives none), collective marketing and households (rules in `forest.cc_about`), filling only what the work does not give; `works[].forest.inferred` lists what it inferred. A work with `fp_`/`fpl_` answers is a forest patch whatever its `work_type`. For an existing waterbody, `cc` takes the waterbody form's `select_multiple_uses_structure`, `wbx_wbq_fishing` and the requested `wbx_wbq_fish_kg`; for a fisheries demand, the requested `fish_kg_year_fisheries` |
| `settlement` | Forest patch: the settlement whose livestock graze it (else all the plan's settlements) |
| `total_cluster` | Livelihood works (`Livestock`, `Kitchen garden`, `Fisheries`): members of the cluster; else 1 household for an individual demand and `group_hh` (4.5) for a community one. Kitchen gardens also take `area_acres` and are measured in vegetables a year (`kg_veg_garden` a household, at most `kg_veg_m2` × area) and the share of the households' vegetable need (`persons_hh` × `veg_g_person_day`); a livestock demand (shelters) adds `shelter_gain` (10%) × `livestock_income_hh` (₹18,984, NSS 2019) a household a year |
| `fish_kg_year` | Fisheries demand: the fish expected a year (kg), valued at `fish_price`; also read from `cc.fish_kg_year_fisheries` (requested on the NRM Livelihood form). Without it: `fish_kg_group` (1,000 kg, a group of 4-5 households on a village pond) for a community demand, `fish_kg_group` ÷ `group_hh` for an individual one. A storage-facilities demand (`support`) is counted as an activity. An existing waterbody the waterbody form says is fished now (`cc.wbx_wbq_fishing` "group", or Aquaculture in `cc.select_multiple_uses_structure`) adds its fish a year (`fish_kg_year` or `cc.wbx_wbq_fish_kg`, requested; else `fish_kg_group`) to the existing works' benefits, never to a new work |

## A settlement

From the settlement form: `name`, `lat`, `lon`, `number_households`, `count_sc`, `count_st`, `count_obc`, `count_general`, `landless_farmers` (taken as landless households), `marginal_farmers`, and the livestock counts `Cattle`, `Bail` (ox), `Goats`, `Sheep`, `Piggery`, `Poultry` (tropical livestock units for the grazing need of forest patches).

## The result

| Key | Contents |
|---|---|
| `works[]` | Per work: type, family, new or maintenance, micro-watershed, storage, `first_year` (recharge m³, drought-protected ha, income ₹, carbon t CO₂), `series` (one row per year), households, flags (defaults used, missing context, not quantified) |
| `village` | `first_year`, `over_horizon` and `by_year` totals (sums, no union) of recharge, protected area, income, carbon, fire emissions avoided, soil loss avoided, silt kept out of waterbodies, storm runoff reduced, forage, condition-weighted hectares, NTFP and fodder income, wetland habitat (ha), nutrients returned in desilted silt (kg), and the low and high money value of ecosystem services, in total (`es_low_inr`, `es_high_inr`) and by part (`es_carbon_*`, `es_silt_*`, `es_nutrient_*`, `es_forage_*`, `es_other_*`, each `_low_inr` and `_high_inr`); households, trees alive, plantation, forest and kitchen-garden area ; `by_mws`: for each micro-watershed the plan reaches, the same totals for its works alone (works, households, trees, plantation, forest and kitchen-garden area, `first_year`, `over_horizon` and `by_year`); the atlas's score tab shows them as one tab per micro-watershed, beside a tab for the whole plan |
| `works[].forest` | Forest patches: forest type and its source, starting and end condition and the condition's source (form, CoRE Stack land cover or default), the layers credited, burnt share (and whether the forms report fire), grazing mode and forage base, livestock units and fodder need, NTFP products and their starting value, and `inferred` (what was inferred from the forms' answers) |
| `works[].fisheries` | Fish a year (kg) and where it came from (a form, or the default); for a fisheries demand also its protein (kg), the households and their protein need (kg; `protein_g_person_day` × `persons_hh`) and the share met |
| `works[].soil` | Trenches and bunds: soil loss before treatment (t/ha a year) and where it came from (farmland for bunds; the CoRE Stack scrub and barren land for trenches), the practice factor and the area treated; `series` rows carry `erosion_avoided_t` and `sediment_m3` |
| `works[].silt_nutrients` | Desilting: silt spread on fields (m³), N, P and K (kg) and their low and high fertiliser value, credited in the first year |
| `works[].canopy` | Plantations: the starting condition of the land and the condition at maturity; `series` rows carry soil loss avoided, silt, storm runoff reduced and condition-weighted hectares |
| `works[].kitchen_garden` | Vegetables a year (kg), households, their vegetable need (kg), share of the need met and person-days of the 400 g a day; `village` totals carry `vegetables_kg` |
| `runoff_cap[]` | Per micro-watershed: annual runoff, storage of existing structures, runoff the works capture, share, cap, warning and message |
| `equity` | Per caste group: household, demand and benefit shares and representation; `index_demands`, `index_benefits`, weights; landless representation; landless-plus-marginal share of benefits; settlement matches. Land-based benefits (stream barriers, ponds, bunds, in-field pits, wells, canals, and individual demands for these) count only for landed households; common-pool works, forests and livelihood demands (livestock, fisheries, kitchen gardens) count for all households, landless included |
| `women` | Share of individual demands with a woman beneficiary, and the NTFP income credited to women (70%, stated as an attribution) |
| `statements` | The ex-ante caveat, demand-side note and, as the works call for them, the irrigation-efficiency statement and the notes on forests, ecosystem-service values, soil kept by trenches and bunds, nutrients in desilted silt, wetland habitat, the unquantified costs of new open water (evaporation, methane) and plantation canopy services |
| `explain` (in `knowledge/impact/projection.json`) | Short explanations of how each headline number and each part of the money range is computed; the atlas shows them on hover |

**A plan across micro-watersheds.** A Commons Connect plan is made for a village, whose settlements, resources and demands may fall in several micro-watersheds, and whose extent need not match the CoRE Stack village boundary. Score it in one call, not one call per micro-watershed: each work is placed in its own micro-watershed (by `lat`/`lon`, or `mws`), takes that landscape, and the runoff check is made for each micro-watershed; the settlements are the plan's, so equity, households and the fodder need are counted once over the whole plan. `village.by_mws` gives the totals per micro-watershed; filter `works` by `mws` for one micro-watershed's view. Scoring parts separately and adding them up would count households and herds more than once and cannot be turned back into one equity index. Runoff is local to each micro-watershed: water caught upstream is not taken off what reaches a micro-watershed downstream.

The atlas's Commons Connect view has a **Score a plan** tab that runs the same rules in the browser (a JavaScript copy checked against this module by `tests/test_projection_js.py`): browse to a micro-watershed, start from a template in `knowledge/impact/projection.json` (`templates`: watershed development, agroforestry and livelihoods, forest and commons restoration, waterbody rejuvenation), switch works on or off, edit them, and add settlements for the equity index. The plan is kept per district: new works go into the micro-watershed on the map, works elsewhere in the plan stay listed (and can be moved), and the report covers the whole plan with a line for the micro-watershed being browsed. A forest patch can be entered as the forest forms' answers (the default for a new patch) or as areas, condition and products, and the forest patches answered on the field-visit tab can be added in one step. Its plan JSON runs unchanged through `python -m seft.cli crude_projection --works plan.json`.

An example notebook with several plans is `notebooks/07_impact_projection.ipynb`. Reduced withdrawal (demand-side works) is not projected: Commons Connect does not yet record such works.
