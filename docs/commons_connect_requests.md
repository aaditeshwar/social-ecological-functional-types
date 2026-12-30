# Commons Connect form requests

Changes to the Commons Connect forms that SEFT would like the CoRE Stack team to make, kept in one place. Each entry says
which form it touches, why SEFT needs it, and what SEFT does in the meantime. Form names are those of the ODK templates
(`.xlsx`) and their Word specifications (`.docx`) as of December 2026. Updated 30 December 2026 with the forest, commons, livelihood and existing-works requests that the impact projection's forest and commons framework needs.

Status: **open** (not yet raised), **raised**, **done**, **dropped**.

## New questions

| # | Form(s) | Request | Why | Until then | Status |
|---|---|---|---|---|---|
| Q1 | `NRM_form_propose_new_recharge_structure_V1.0.0.xlsx`, Agri screen new irrigation work (`NRM_form_Agri_Screen_V1.0.0.xlsx`) | **Soil at the proposed site** (select one: Black, Red, Laterite, Alluvial, Sandy, Clay, Rocky: the classes the desilting and plantation questions already use) | Infiltration and site suitability of recharge and irrigation works | SEFT reads soil from the MWS (hydrologic soil group) | open |
| Q2 | All planning forms (new and maintenance works) | **Number of beneficiary households** (optional, integer) | Households reached; today only existing water structures, wells and the forest planning draft ask it | One household per hectare of drought-protected area (KPI calculator: 2.5 acres per household) | open |
| Q3 | Maintenance forms for surface-water, recharge and irrigation structures, where desilting is selected | **Depth or volume of silt to be removed** (feet, or cubic metres), beside the existing Low / Moderate / High | Storage restored by desilting | Waterbody area from CoRE Stack × a depth for each silt class | open |
| Q4 | A new demand-side work form (none exists) | Type of change (crop switch, drip or sprinkler, AWD or SRI, mulching, natural farming, shared borewell rules); area affected per season (acres); crop before and after per season; water source; irrigations per season (or pump hours) before and after; adopting households and settlement; women-led or not; year started and scheme | Water savings from reduced demand, reported apart from recharge | Not projected | open |

## New questions: forests, commons and livelihoods

The Forest Patch planning form is still a Word draft (`Planning ForestQuestionnaire.docx`); these requests are for its ODK version.

| # | Form(s) | Request | Why | Until then | Status |
|---|---|---|---|---|---|
| Q5 | Forest Patch planning form | **Location of the patch** (GPS point, or a polygon traced on the map) | Puts the patch in its micro-watershed and, with a polygon, lets SEFT read the patch's own land cover, canopy density and canopy height from the CoRE Stack | The whole micro-watershed's land-cover and canopy mix stands for the patch | open |
| Q6 | Forest Patch planning form | **Current condition of the patch** (select one: dense, moderately dense, open, scrub, barren), and optionally the **forest type** (thorn, dry deciduous, moist deciduous, semi-evergreen) | Starting woody stock, which sets how much carbon, soil and water benefit restoration can add | Condition from the CoRE Stack land cover with canopy density and height (agro-climatic zone thresholds); forest type from rainfall | open |
| Q7 | Forest Patch planning form, NTFP management activity | **NTFP products collected** (multi-select from the MSP list: mahua flower, mahua seed, tamarind, sal seed, sal leaves, tendu, karanj, honey, lac, chironji, other), **quantity collected a year** for each (kg; standard bags for tendu), **number of collecting households**, and **whether sold through a collective** (VDVK, SHG, FPO) with the price received | Values NTFP income product by product and the gain from collective marketing | Quantities from default trees per hectare and per-tree yields (mahua, tamarind only); other products are not valued; no collective marketing unless stated | open |
| Q8 | Forest Patch planning form, grazing management activity | **Grazing system planned** (rotational or deferred, closure with cut-and-carry, seasonal closure), **number of animals grazing the patch** (cattle, buffalo, goats, sheep) and **current grass cover** (poor, fair, good) | Forage gain, soil carbon, soil loss and runoff from the commons | Rotational grazing; starting cover from the CoRE Stack shrub and barren shares | open |
| Q9 | Forest Patch planning form, fire activity | **Years with fire in the last five years** and **area burnt in the last fire** (ha) | Expected burning, and so the emissions fire management avoids | CoRE Stack fire detections × 25 ha per detection | open |
| Q10 | NRM Livelihood form | Livestock: **number and kind of animals** supported; fisheries: **pond or waterbody** (CoRE Stack UID by location) and **water-spread area**; kitchen gardens: keep the area | Livelihood outputs beyond households counted | Livelihood works are counted as activities (households, kitchen-garden area) only | open |
| Q11 | Existing water structures and wells (`Add_Waterbodies_Form`, well and existing-structure forms) | **Beneficiary settlement** (typed as on the planning forms) and **number of beneficiary households** (with Q2) | Equity of existing works, so that a plan can be compared with what is already there | Not available: the atlas's Score a plan tab uses dummy existing works to show the comparison | open |

## Fields that are missing or need fixing

All dimension fields are assumed to hold **numbers** (feet), not free text.

| # | Form(s) | Request | Status |
|---|---|---|---|
| F1 | `NRM_form_propose_new_recharge_structure_V1.0.0.xlsx` | Add **length** for drainage/soakage channels, diversion drains and rock fill dams (only width and depth, or width and height, are asked) | open |
| F2 | `NRM_form_Agri_Screen_V1.0.0.xlsx` (new irrigation work) | Add **length** for canals | open |
| F3 | `NRM_form_Agri_Screen_V1.0.0.xlsx` | Community pond: the form asks **height**, the Word spec (`Propose New Irrigation Work.docx`) asks **depth**; use depth | open |
| F4 | `NRM_form_propose_new_recharge_structure_V1.0.0.xlsx` | Contour/graded bunds: the fields are named `Width_17` / `Depth_17` but labelled length / width; align names and labels | open |
| F5 | `NRM_form_propose_new_recharge_structure_V1.0.0.xlsx` (bunds, CCT, SCT, WAT, trench-cum-bund, stone bunding), `NRM_form_Agri_Screen_V1.0.0.xlsx` (farm bund) | Add **spacing between rows** (feet) or **area treated** (acres) | open |
| F6 | `NRM_form_propose_new_recharge_structure_V1.0.0.xlsx` | Add **underground dyke** (length, width, depth), **recharge shaft** (diameter, depth) and **injection well** (diameter, depth). Listed with these dimensions in `Propose New Recharge Structure.docx` but not in the XLSForm | open |
| F7 | `Propose_Maintenance_on_Existing_Water_Recharge_Structures_V1.1.1.xlsx` | Add the same three structure types with their repair lists. Listed in `Propose Maintenance On Existing Water Recharge Structure.docx`, where the repair options are left blank; `Add Water Structures Form.docx` has them (dyke: cracks, seepage, associated structures, groundwater-level monitoring; shaft: silt removal, filter media, lining, inlet pipes; injection well: clogging, filter, casing, pipes) | open |
| F8 | `Add_Waterbodies_Form_V1.0.3.xlsx` | Recharge shaft and injection well are structure types, but the repair question for the recharge shaft is missing, and the injection-well repair list has no question using it (the underground dyke is complete) | open |
| F9 | Forest Patch planning form | Every activity area in **hectares, as a number** (some activities are asked only as a length: fire lines and fencing). For fencing, also ask the **area enclosed** (ha) | open |
| F10 | Forest Patch planning form | Allow **more than one patch per plan**, each with its own activities, areas and estimated beneficiary households (the draft describes one patch) | open |

## Not requested: handled in SEFT instead

| Item | How SEFT handles it |
|---|---|
| Beneficiary settlement picked from the mapped list | Stays typed. SEFT matches the typed name to the plan's settlements, and falls back to the nearest settlement point by the work's coordinates when the name does not match or is empty |
| Caste of a work's beneficiaries | Not asked. Caste-based equity uses the household counts by caste of the beneficiary settlement (settlement form) |
| Women-led households per settlement | Not asked. SEFT reports only the share of individual demands whose beneficiary is a woman (the `gender` field); no equity index on this dimension |
| Landless households per settlement | Not asked. SEFT takes "Number of farmers with no land" (settlement form) as the number of landless households |
| CoRE Stack waterbody UID on maintenance forms | Found by intersecting the work's location with the CoRE Stack waterbodies |
| Saplings per species in mixed plantations | Not asked. Saplings are split evenly across the species selected, or by a typical agroforestry model where one is documented |
| Planting year, completion date of a work | Not asked. Inputs to the impact projection call and script |
| Post-monsoon depth to water in open wells | Dropped here: kept with the community-question workstream |
| Canopy density and tree height of a forest patch | Read from the CoRE Stack canopy layers (agro-climatic zone thresholds of Goyal et al., ICTD 2024) for the micro-watershed; a patch polygon (Q5) would make it patch-specific |
| Women's share of NTFP benefits | Not asked. SEFT credits 70% of NTFP income to women (60-80% of collectors are women) and states this as an attribution |
| Forest reference stocks, growth rates and prices | Knowledge constants (IPCC Tier 1, MSP), not form questions |
