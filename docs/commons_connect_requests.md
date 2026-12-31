# Commons Connect form requests

Changes to the Commons Connect forms that SEFT would like the CoRE Stack team to make, kept in one place. Each entry says
which form it touches, why SEFT needs it, and what SEFT does in the meantime. Form names are those of the ODK templates
(`.xlsx`) and their Word specifications (`.docx`) as of December 2026. Updated 30 December 2026: the forest, commons, livelihood and existing-works information that the impact projection needs is inferred from questions the forms already ask, so no new forest questions are requested (see below).

The shorter list for the CoRE Stack team, 19 numbered changes, is [commons_connect_form_changes.md](commons_connect_form_changes.md).

Status: **open** (not yet raised), **raised**, **done**, **dropped**.

## New questions

| # | Form(s) | Request | Why | Until then | Status |
|---|---|---|---|---|---|
| Q1 | `NRM_form_propose_new_recharge_structure_V1.0.0.xlsx`, Agri screen new irrigation work (`NRM_form_Agri_Screen_V1.0.0.xlsx`) | **Soil at the proposed site** (select one: Black, Red, Laterite, Alluvial, Sandy, Clay, Rocky: the classes the desilting and plantation questions already use) | Infiltration and site suitability of recharge and irrigation works | SEFT reads soil from the MWS (hydrologic soil group) | open |
| Q2 | All planning forms (new and maintenance works) | **Number of beneficiary households** (optional, integer) | Households reached; today only existing water structures, wells and the forest planning draft ask it | One household per hectare of drought-protected area (KPI calculator: 2.5 acres per household) | open |
| Q3 | All the Select_one_silt_* questions ("Amount of Silt", Low / Moderate / High): NRM_form_NRM_form_Waterbody_Screen_V1.0.0.xlsx, PM_Remote_Sensed_Surface_Water_structure_V1.0.0.xlsx, Propose_Maintenance_on_Existing_Water_Recharge_Structures_V1.1.1.xlsx, Propose_Maintenance_on_Existing_Irrigation_Structures_V1.1.1.xlsx; also Add_Waterbodies_Form_V1.0.3.xlsx and Add_well_form_V1.0.1.xlsx | **Replace the category with the volume of silt to be removed** (cubic metres, integer); where volume is hard to judge, the average silt depth over the bed (feet) | Storage restored by desilting | Waterbody area from CoRE Stack × a depth for each silt class | open |
| Q4 | A new demand-side work form (none exists) | Type of change (crop switch, drip or sprinkler, AWD or SRI, mulching, natural farming, shared borewell rules); area affected per season (acres); crop before and after per season; water source; irrigations per season (or pump hours) before and after; adopting households and settlement; women-led or not; year started and scheme | Water savings from reduced demand, reported apart from recharge | Not projected | open |

## Forests, commons and livelihoods: inferred from the existing questions

No new questions. The forest patch mapping form (`Resource ForestQuestionnaire.docx`), the forest planning form (`Planning ForestQuestionnaire.docx`), the settlement, waterbody and landscape forms and the CoRE Stack already hold what the projection needs, or enough to infer it. SEFT infers each input as below (knowledge/impact/projection.json, `forest.cc_*`; the atlas's Impact projection tab shows the rules). Earlier requests Q5 to Q11, F9 and F10 are dropped.

| Earlier request | Inferred from | Rule in SEFT |
|---|---|---|
| Q5 Patch location or polygon | — | The micro-watershed's land-cover mix and CoRE Stack canopy density and height stand for the patch |
| Q6 Forest type | Rainfall, agro-climatic zone, `fp_ntfp` | The rainfall band (thorn forest in the Western Dry zone), moved to the nearest type in which every NTFP named grows (sal, mahua, tendu, harra, char … each with the types it grows in) |
| Q6 Condition | `fp_degraded`, `fp_problems`, `fp_degraded_why`, `fp_land_use`, `fp_rules`; CoRE Stack land cover and canopy | The micro-watershed's estimate × 0.8 where degraded areas are reported, less 0.05 for each distinct driver named (fire, cutting, overgrazing, encroachment, mining, invasive species, erosion, harvesting, poor regeneration, habitat loss; at most 0.2), × 1.1 for a protected, conserved or sacred patch, × 1.05 with community rules |
| Q7 NTFP products, quantities, households, collective marketing, price | `fp_ntfp`, `fp_households`; `fpl_who`, `fp_rights`, `fp_managed_by` | Each NTFP named × households depending on the patch × the quantity a household collects a year (Churpal et al. 2021, 200 collectors in Chhattisgarh: mahua flower 278 kg, sal seed 262, tamarind 114, mahua seed 101, tendu 101, baheda 64, harra 44, amla 25, chironji 22), valued at MSP. Collective marketing where an FPC, SHG, forest user group or CFR committee raises the demand, CFR rights are recognised or a CFR Management Committee manages the patch |
| Q8 Grazing system, animals, grass cover | `fp_land_use`; settlement form livestock (Cattle, Bail, Goats, Sheep, Piggery, Poultry); CoRE Stack shrub and barren shares | Closure with cut-and-carry where the patch is protected, conserved or sacred, else rotation. Extra forage counted at most up to half the fodder need of the settlements' livestock (tropical livestock units × 2.28 t a year) |
| Q9 Fire history | `fp_problems`, `fp_degraded_why`, landscape `ls_4_5`; CoRE Stack fire detections | Burnt share from the fire layer, at least 5% a year where fire is named or reported frequent |
| Q10 Livestock and fisheries | Settlement form livestock; fish from the requested fish-a-year fields (S5, S7) | Livestock as above. Fish income = kg a year × ₹120: a promotion demand's expected fish is a new benefit; a fished waterbody's fish is an existing benefit (equity of existing works). No pond area, yield or seasonal water is used |
| Q11 Beneficiary settlement and households of existing structures | Waterbody and well forms (`beneficiary_settlement`, `households_benefited`) | Already asked: no request |
| F9 Forest areas in hectares | `fp_area` (area class) | Less than 10 ha: 5 ha; 10-50: 30; 50-100: 75; more than 100: 150. Each planned activity covers the whole patch; restoration activities half of it where degraded areas are reported |
| F10 More than one patch per plan | — | Already possible: the forms mark several patches, as they do settlements, waterbodies and wells |

### Suggested changes to existing options (optional)

These would sharpen the inference; none is needed for it to work.

| # | Form, question | Suggestion | What it improves |
|---|---|---|---|
| S1 | Forest patch, `fp_area` | Allow a number (ha) beside the area class, or add a 10-25 / 25-50 split | Area, which scales every forest output; 10-50 ha is now taken as 30 |
| S2 | Forest patch, `fp_ntfp` | Add **Sal seed** (beside Sal leaves), and **Mahua flower** and **Mahua seed** in place of Mahua | Sal seed is the second-largest product by weight in the household data; mahua flower and seed are now both assumed |
| S3 | Forest patch, `fp_rules_cover` | Split **grazing** into **rotational grazing** and **closure / cut-and-carry** | The grazing system, now inferred from the primary land use |
| S4 | Forest planning, a new option under `fpl_who` or a yes/no question | **Produce sold through a group** (SHG, VDVK, FPO, cooperative) | Collective marketing, now inferred from who raises the demand and the rights arrangement |
| S5 | NRM Livelihood Form.xlsx, fisheries demand (`demands_promoting_fisheries` = promotion in seasonal water bodies) | **Add: fish expected a year** (kg, integer), e.g. `fish_kg_year_fisheries` | Income from the new fishery |
| S7 | Add_Waterbodies_Form_V1.0.3.xlsx, when fished now (`wbx_wbq_fishing` = group/cooperative, or Aquaculture in `select_multiple_uses_structure`) | **Add: fish produced a year** (kg, integer), e.g. `wbx_wbq_fish_kg` | Income from existing fisheries, for the equity of existing works |
| S8 | Maintenance forms with desilting (`De_sitling` among the repairs): Propose_Maintenance_on_Existing_Water_Recharge_Structures_V1.1.1.xlsx, Propose_Maintenance_on_Existing_Irrigation_Structures_V1.1.1.xlsx, NRM_form_NRM_form_Waterbody_Screen_V1.0.0.xlsx, PM_Remote_Sensed_Surface_Water_structure_V1.0.0.xlsx | **Add: will the silt be spread on farm fields?** (yes / no), e.g. `silt_to_fields`, and optionally the share of it (`silt_fields_share`, %) | Nutrients returned to fields in the silt; until answered, `silt_field_share` (80%) of the silt is taken to reach fields |
| S6 | Forest patch, `fp_problems` | Add **Fire every year** beside Forest fire, or a follow-up on how often | Fire frequency at the patch, now from the village-level landscape question |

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
| Canopy density and tree height of a forest patch | Read from the CoRE Stack canopy layers (agro-climatic zone thresholds of Goyal et al., ICTD 2024) for the micro-watershed |
| Women's share of NTFP benefits | Not asked. SEFT credits 70% of NTFP income to women (60-80% of collectors are women) and states this as an attribution |
| Forest reference stocks, growth rates and prices | Knowledge constants (IPCC Tier 1, MSP), not form questions |
