# Validating the diagnosis

The atlas asks two kinds of questions in the field.

- **Community questions** (`knowledge/questions.json`, `knowledge/waterbody/questions.json`) confirm or correct what the data suggest. Their answers are applied: they move the system mix, the waterbody type and the probability of each stress.
- **Validation questions** (`knowledge/validation.json` for micro-watersheds and villages, `knowledge/waterbody/validation.json` for waterbodies) test the diagnosis itself. Their answers are **recorded, never applied**. Collected across many places they measure how often each part of the diagnosis is right, and feed the ground truth used to set thresholds and trigger expressions ([groundtruth.md](groundtruth.md)).

This page describes the validation questions and the format in which their answers should be returned.

## Where the questions appear

- **Atlas.** Each micro-watershed, waterbody and village panel ends with a *Validate the diagnosis* block: the questions filled in for what that panel shows, each with its id, item id and answer options. The Community questions tabs (watershed and waterbody atlases) and the village Methodology tab list the templates.
- **core-seft.** `analyse('mws' | 'waterbody' | 'village', ...)` returns them in `result.validation`, filled the same way:

```json
{"id": "val_stress_real", "layer": "stress", "item": "agriculture.water_security",
 "text": "The atlas finds Agriculture › Water security issues likely here (about 90% likely). Is this a real problem here?",
 "options": [{"id": "serious", "label": "Yes, a serious problem", "score": 1},
             {"id": "minor", "label": "Yes, but minor", "score": 0.5},
             {"id": "no", "label": "No, not a problem here", "score": 0},
             {"id": "unsure", "label": "Don't know", "score": null}],
 "note": false, "grades": "stress:agriculture.water_security"}
```

Each entry also has `rank` (its position within its layer, from 1) and `band` (`ask`, or `optional` for lower-priority items, which the atlas folds). Neither saves answers: collect them with any form tool and return them in the format below.

## Priority within a layer

Layers keep their order (data, system, context, stress, explanation, intervention, overall; waterbody and village likewise). Within a layer each question has a `rank` rule, and a repeated question may have a `top`: that many of its items, by score, are in the `ask` band and the rest are `optional`.

| Rule | Order | Used by |
|---|---|---|
| `first` / `last` | always first / always last in the layer | the largest system, the waterbody type; every "anything missing?" and the overall question |
| `claim` | intensity / 100 × probability: the biggest claims first | stresses and opportunities (MWS and waterbody), explanations (top 3) |
| `share` | the system's share, plus 0.05 when its rule has low confidence (inferred, not measured) | other present systems |
| `uses_var` | how many of the shown stresses' rules read the variable | data checks |
| `uses_ctx` | how many of the shown stresses' rules read the context dimension, plus up to 1 when the value is within 10% of a class threshold; a context no shown rule reads is optional | contexts (top 3) |
| `addresses` | how many shown stresses (or waterbody rules) the intervention responds to | interventions (top 5) |
| `list` | the atlas's own order (schemes by match score) | schemes (top 5) |
| `weight` | the role's weight | waterbody uses |
| `first_if_new` | first when the waterbody is a new pond | waterbody status |
| `village_area` | share of the village in the micro-watersheds where the stress is flagged | village relevance |
| `theme` | water, land and livelihood themes first (`priority_themes`), then the survey's order | Mission Antyodaya gaps (top 5) |
| `far_ratio` | distance / limit | distant services (top 3) |
| `order` | file order | waterbody data and impact questions |

Within a layer, entries sort by tier (`first`, the rest, `last`), then the `ask` band before `optional`, then by group: questions of a layer with the same rule are sorted together by score (stresses and opportunities by claim, for example), and different rules keep their file order (interventions before schemes).

## The questions

Questions are shown only for what the atlas shows. A question with `repeat` is asked once for each listed item (each stress shown as likely, each suggested intervention, ...). One list serves every respondent: community members and field staff answer the same questions.

| Entity | Layer | What it tests | Questions |
|---|---|---|---|
| Micro-watershed | data | the CoRE Stack layers: drought, second crop, cropping trend, tanks into rabi, groundwater, tree loss, building | `val_data_*` (each shown when its value is notable) |
| | system | the system mix: the largest, each other present system, any missing | `val_sys_dominant`, `val_sys_present`, `val_sys_missing` |
| | context | each context class (rainfall, aquifer, terrain, groundwater category, canal, cropping) | `val_context` |
| | stress | each observed stress and opportunity shown as likely; any missing | `val_stress_real`, `val_opp_real`, `val_stress_missing` |
| | explanation | the causal pathway given for each stress | `val_stress_cause` |
| | intervention | each suggested (suited) intervention and each matched scheme | `val_intervention`, `val_scheme` |
| | overall | the description as a whole, 1 to 5 | `val_overall` |
| Waterbody | data | years with water, status, size | `val_wb_held`, `val_wb_status`, `val_wb_size` |
| | type | the type and each main use (role weighted 0.4 or more); any missing use | `val_wb_type`, `val_wb_use`, `val_wb_use_missing` |
| | stress | each rule shown as likely; any missing problem | `val_wb_stress_real`, `val_wb_opp_real`, `val_wb_missing` |
| | intervention | each suggested intervention | `val_wb_intervention` |
| | impact | desilting in the works registry: was it done that year, and did the water last longer; a new farm pond: was it made then, and did more land get a second crop | `val_wb_desilted`, `val_wb_desilt_effect`, `val_fp_built`, `val_fp_effect` |
| | overall | the description as a whole | `val_wb_overall` |
| Village | profile | each Mission Antyodaya (2020) theme rated low, and each service beyond its distance limit: still true? | `val_vl_gap`, `val_vl_far` |
| | relevance | each stress flagged in the village's micro-watersheds: does it affect this village? any missing? | `val_vl_relevance`, `val_vl_missing` |

Village boundaries and village–waterbody links are not questioned.

### Fields of a question

| Field | Meaning |
|---|---|
| `id` | unique question id |
| `layer` | the part of the diagnosis it tests |
| `text` | the question; braces are filled from the entity (below) |
| `repeat` | ask once per item of this list, or `null` |
| `show_if` | expression over the entity's variables and fields (the rules' language); shown only when true |
| `options` | a key of `answer_sets`, or a list of `{id, label, score}` |
| `rank`, `top` | how it is ordered within its layer, and how many items of a repeated question are in the `ask` band (below) |
| `note` | `true`: ask for a short note too (which year, what it is instead, ...) |
| `grades` | what the answer grades, as `kind:id`, e.g. `stress:agriculture.drought`, `var:dr_modsev_max`, `intervention:farm_pond` |
| `rationale` | why it is asked |

Placeholders: `{var.<id>}` is a variable formatted in its unit, `{<field>}` an entity field (listed under `entity_fields` in each file), `{item.<field>}` a field of the repeated item (listed under `repeats`). A question, or one item of it, is left out when a placeholder has no value.

### Scores

Every option has a score: **1** the atlas was right, **0** wrong, **0.5** partly right, **null** no judgement (don't know, or a choice that says nothing about the atlas, such as "suitable, but people do not want it"). For a `missing` question, "nothing is missing" scores 1.

## Field sheets (PDF)

A field team can take the diagnosis and its validation questions on paper. A field sheet is an A4 PDF of one micro-watershed, waterbody or village: a map, the facts and the atlas's summary note, then each part of the diagnosis on the left with the questions that check it on the right, as tick boxes with lines for notes. Each question carries its number, id and item, so answers can be entered in the format below. A QR code opens the entity in the atlas.

```
python -m seft.cli fieldsheet --kind mws --state Jharkhand --district Godda --uid 12_333040
python tools/fieldsheet.py --kind village --state Jharkhand --district Godda --uid 357091 357120 --outdir sheets/
```

or `core_seft.fieldsheet(kind, state=, district=, uid=, out=)` (also `Session.fieldsheet`). Only questions in the `ask` band are printed; `--optional` (`optional=True`) adds the lower-priority ones. The must-ask community questions (those that update the diagnosis; for a village, those of its micro-watersheds) are then added, highest score first, as many as fit without adding a page; `--no-community` (`community=False`) leaves them out. They are numbered C1, C2, … and their answers are community answers (the atlas's answers JSON, or `analyse(answers=...)`), not validation answers. The QR code (and the address printed under it) opens the entity in the atlas: by default the published claude.ai atlas, or the deployment given with `--atlas-url` (`atlas_url=`) or the `SEFT_ATLAS_URL` environment variable, e.g. `--atlas-url https://act4d.iitd.ac.in/seft/web/index.html`, which links to `…/index.html?atlas=wb&district=Pune&tehsil=Bhor&wb=3229013`. Custom fields, such as the row, survey phase and local name from the list a team works from, go in a box under the facts with `--extra '{"row": 46, "phase": "Phase 2", "waterbody_name": "Balanpoor tank"}'` (or `--extra @fields.json`; `extra=` takes a dict or a list of pairs); keys become labels ("waterbody_name" is printed as "Waterbody name") and empty values are left out. The text is shrunk slightly (to 94%, then 90%) only when that keeps a waterbody or village to one side of A4 and a micro-watershed to two. On 90 sampled entities in Pune and Godda, with the `ask` band only: every micro-watershed fits two sides; 29 of 30 waterbodies and 27 of 30 villages fit one side. Needs `reportlab` and `matplotlib` (`pip install core-seft[print]`).

## Answer format

Return answers as one JSON file per collection round:

```json
{
  "format": "seft-validation-answers",
  "version": 1,
  "collected_by": "Team or organisation",
  "collected_on": "2027-01-15",
  "method": "village meeting",
  "records": [
    {
      "entity": "mws",
      "state": "Jharkhand", "district": "Godda", "tehsil": "Mahagama",
      "uid": "12_333040",
      "respondents": 12,
      "atlas": {"library_version": "0.5.9", "knowledge_version": "0.5.7", "seen_on": "2027-01-10"},
      "answers": [
        {"question": "val_stress_real", "item": "agriculture.water_security", "option": "serious"},
        {"question": "val_stress_cause", "item": "agriculture.water_security", "option": "partly",
         "note": "the canal from the reservoir stopped reaching the tail end in 2021"},
        {"question": "val_data_drought", "item": null, "option": "yes", "note": "2022"},
        {"question": "val_intervention", "item": "farm_pond", "option": "done_working"},
        {"question": "val_overall", "item": null, "option": "4"}
      ]
    },
    {
      "entity": "waterbody",
      "state": "Maharashtra", "district": "Pune", "tehsil": "Bhor",
      "uid": "3229013",
      "atlas": {"library_version": "0.5.9", "knowledge_version": "0.5.7"},
      "answers": [
        {"question": "val_wb_desilted", "item": null, "option": "yes"},
        {"question": "val_wb_desilt_effect", "item": null, "option": "little"}
      ]
    },
    {
      "entity": "village",
      "state": "Jharkhand", "district": "Godda", "tehsil": "Basantrai",
      "uid": "357091",
      "atlas": {"library_version": "0.5.9", "knowledge_version": "0.5.7"},
      "answers": [
        {"question": "val_vl_relevance", "item": "socio_economic.drinking_water", "option": "many"},
        {"question": "val_vl_gap", "item": "road_connectivity", "option": "improved"}
      ]
    }
  ]
}
```

| Field | Meaning |
|---|---|
| `format`, `version` | always `"seft-validation-answers"`, `1` |
| `collected_by`, `collected_on`, `method` | who, when (ISO date) and how (village meeting, household visit, field staff, ...) |
| `records[].entity` | `mws`, `waterbody` or `village` |
| `state`, `district`, `tehsil` | the location, as the atlas names it |
| `uid` | micro-watershed uid, waterbody id or village census code, as text |
| `respondents` | optional: how many people answered |
| `atlas` | the library and knowledge versions shown with the questions (atlas footer, or `result.library_version` / `knowledge_version`), and optionally the date seen. Answers grade the diagnosis of that version. |
| `answers[].question` | the question `id` |
| `answers[].item` | the item id shown with a repeated question (a stress, intervention, scheme, theme or service id); `null` otherwise |
| `answers[].option` | the option `id` chosen; leave a question out rather than guess |
| `answers[].note` | optional free text; asked for where the question has `note: true` |

Keep the question and item ids exactly as shown: they are what ties an answer to the rule, variable or intervention it grades.

## Using the answers

- **Accuracy by layer.** For each layer (and each `grades` target), the mean score over answers with a score, with the count. A layer whose mean stays low points at the rules, signals or data behind it.
- **Precision and misses.** Stress answers give the share of shown stresses that are real; `*_missing` notes list what the atlas did not show.
- **Data checks.** `var:` answers test the CoRE Stack layers directly (drought weeks, cropping intensity, water spread, groundwater balance, tree and built-up change); a mismatch there is a data issue rather than a rule issue.

### From answers to ground truth

A stress answer on a micro-watershed is a label for the ground-truth check ([groundtruth.md](groundtruth.md)): "Yes, a serious problem" is a positive, "No, not a problem here" a negative, for every ground-truth pathway in `config/groundtruth/pathways.json` whose `atlas_rules` belong to the observed stress (`knowledge/taxonomy.json`). Add them to `final_ground_truth.json` with the micro-watershed's tehsil as `block_name` and its uid, then run `python -m seft.cli groundtruth`. Because the questions are asked only for stresses the atlas shows, these labels are mostly about false positives; the `val_stress_missing` notes supply the false negatives.
