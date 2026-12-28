# Ground truth for the watershed rules

The thresholds and trigger expressions of the stress rules are checked against micro-watersheds whose stresses were labelled in the field. This page describes the label file, how its pathways map to the atlas's rules, and the command that scores the rules. The questions that test a single diagnosis in the field, and the format for their answers, are in [validation.md](validation.md).

## The label file

`config/groundtruth/final_ground_truth.json` lists, for each sector and pathway, the micro-watersheds where the stress was found (`positive`) and where it was looked for and not found (`negative`):

```json
{
  "agriculture": {
    "drought":     {"positive": [{"block_name": "jawhar", "uid": "25_19554"}],
                    "negative": [{"block_name": "aruppukkottai", "uid": "2_14342"}]},
    "groundwater": {"positive": [], "negative": []}
  },
  "ntfp":          {"forest_degradation": {"positive": [], "negative": []}},
  "waterbodies":   {"siltation": {"positive": [], "negative": []}},
  "livelihood":    {"livestock_water": {"positive": [], "negative": []}},
  "socio-economic": {"caste": {"positive": [], "negative": []}}
}
```

| Field | Meaning |
|---|---|
| sector (top level) | `agriculture`, `ntfp`, `waterbodies`, `livelihood`, `socio-economic` |
| pathway (second level) | the labelled stress, e.g. `drought`, `low_yield`, `forest_degradation` |
| `positive` / `negative` | micro-watersheds where it was found / looked for and not found |
| `block_name` | the tehsil (block), any case; `"Keonjhar (Kendujhar)"` also matches either name |
| `uid` | the CoRE Stack micro-watershed id |

A micro-watershed can carry labels for several pathways. A pathway with empty lists is kept but not scored.

## Mapping pathways to rules

`config/groundtruth/pathways.json` maps each labelled pathway (`sector.pathway`) to atlas rules (ids in `knowledge/causal_graph.json`) and to a Signal_Verification pattern (`knowledge/sheet_rules.json`):

```json
"agriculture.drought": {
  "label": "Drought",
  "atlas_rules": ["drought.kharif_drought", "drought.unstable_sowing"],
  "sheet": "high_drought_risk"
}
```

The atlas predicts a pathway present when any of its rules is triggered, absent when none is triggered and at least one is not triggered or not applicable (production-system gate), and unknown otherwise. Opportunities are left out of stress pathways. Edit this file to change the mapping.

## Running the check

```
python -m seft.cli groundtruth --truth config/groundtruth/final_ground_truth.json
```

1. Each block name is resolved to (state, district, tehsil) with the CoRE Stack `get_active_locations` list, cached in `config/groundtruth/active_locations.json` (`--refresh-locations` downloads it again). The resolution is written to `config/groundtruth/resolution.json` and the tehsils to `config/groundtruth/locations.json`.
2. The tehsils are fetched like any other location (`--no-fetch` uses the cache only; `--force` downloads again).
3. The rules run with the atlas's own percentile pools (`--pools run` pools over the ground-truth micro-watersheds instead). Sheet rules run on the same indicators.
4. Confusion matrices, accuracy, balanced accuracy, F1, precision and recall per pathway go to `docs/results/groundtruth/report.md` (with `results.json` and a per-MWS detail table). "Sample" is how often the rule fires over the atlas sample (`--no-sample` skips it).

Unknown predictions are counted separately and left out of the metrics. The ground-truth tehsils are earmarked for this check: they are not used to set the pools.

## Adding labels

Add entries to `final_ground_truth.json` (or a copy passed with `--truth`), and a mapping in `pathways.json` for any new pathway. Field answers collected with the validation questions can be turned into labels: a "yes, a serious problem" or "no, not a problem here" to a stress question on a micro-watershed is a positive or negative label for the pathway that the stress maps to (see [validation.md](validation.md#from-answers-to-ground-truth)).
