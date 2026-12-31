# Commons Connect form changes for the CoRE Stack team

31 December 2026. The list for the CoRE Stack team, kept in step with the shared doc [Commons Connect form changes for the CoRE Stack team](https://claude.ai/artifact/HgoaJvQgGg8uVt12NZ6Gb8). The working version, with status, what SEFT does meanwhile and how each projection input is inferred from the existing questions, is [commons_connect_requests.md](commons_connect_requests.md).

Twenty changes to the Commons Connect forms: 14 to the ODK templates, 5 to the forest Word drafts and one new form. Every dimension field should hold a number in feet, not free text.

## ODK forms (.xlsx)

| # | Form | Change | Why |
| --- | --- | --- | --- |
| 1 | NRM\_form\_propose\_new\_recharge\_structure\_V1.0.0.xlsx; NRM\_form\_Agri\_Screen\_V1.0.0.xlsx (new irrigation work) | Add soil at the proposed site (select one: Black, Red, Laterite, Alluvial, Sandy, Clay, Rocky, as the desilting and plantation questions already use) | Infiltration and site suitability |
| 2 | All planning forms, new and maintenance works | Add number of beneficiary households (optional, integer) | Households reached; today only existing structures, wells and the forest planning draft ask it |
| 3 | NRM\_form\_NRM\_form\_Waterbody\_Screen\_V1.0.0.xlsx; PM\_Remote\_Sensed\_Surface\_Water\_structure\_V1.0.0.xlsx; Propose\_Maintenance\_on\_Existing\_Water\_Recharge\_Structures\_V1.1.1.xlsx; Propose\_Maintenance\_on\_Existing\_Irrigation\_Structures\_V1.1.1.xlsx; also Add\_Waterbodies\_Form\_V1.0.3.xlsx and Add\_well\_form\_V1.0.1.xlsx (all the Select\_one\_silt\_\* questions, “Amount of Silt”) | Replace the Low / Moderate / High choice with the volume of silt to be removed (cubic metres, integer); where volume is hard to judge, ask the average silt depth over the bed (feet) instead, which with the structure’s area gives the volume | Storage restored by desilting |
| 4 | NRM\_form\_propose\_new\_recharge\_structure\_V1.0.0.xlsx | Add length for drainage/soakage channels, diversion drains and rock-fill dams (only width and depth, or width and height, are asked) | Size of the work |
| 5 | NRM\_form\_Agri\_Screen\_V1.0.0.xlsx, new irrigation work | Add length for canals | Size of the work |
| 6 | NRM\_form\_Agri\_Screen\_V1.0.0.xlsx | Community pond: ask depth, not height, as Propose New Irrigation Work.docx does | Storage of the pond |
| 7 | NRM\_form\_propose\_new\_recharge\_structure\_V1.0.0.xlsx | Contour/graded bunds: fields named Width\_17 / Depth\_17 are labelled length / width; align names and labels | Size of the work |
| 8 | NRM\_form\_propose\_new\_recharge\_structure\_V1.0.0.xlsx (bunds, CCT, SCT, WAT, trench-cum-bund, stone bunding); NRM\_form\_Agri\_Screen\_V1.0.0.xlsx (farm bund) | Add spacing between rows (feet) or area treated (acres) | Area treated |
| 9 | NRM\_form\_propose\_new\_recharge\_structure\_V1.0.0.xlsx | Add underground dyke (length, width, depth), recharge shaft (diameter, depth) and injection well (diameter, depth), as Propose New Recharge Structure.docx lists | Missing structure types |
| 10 | Propose\_Maintenance\_on\_Existing\_Water\_Recharge\_Structures\_V1.1.1.xlsx | Add the same three structure types with their repair lists from Add Water Structures Form.docx (dyke: cracks, seepage, associated structures, groundwater-level monitoring; shaft: silt removal, filter media, lining, inlet pipes; injection well: clogging, filter, casing, pipes) | Missing structure types |
| 11 | Add\_Waterbodies\_Form\_V1.0.3.xlsx | Add the recharge shaft’s repair question, and a question that uses the injection-well repair list | Repair list defined but never asked |
| 12 | NRM Livelihood Form.xlsx, fisheries demand (demands\_promoting\_fisheries) | When the demand is for promoting fisheries, add: fish expected a year (kg, integer), e.g. fish\_kg\_year\_fisheries | Income from the new fishery |
| 13 | Add\_Waterbodies\_Form\_V1.0.3.xlsx | When the waterbody is fished now (wbx\_wbq\_fishing: fished by a group or cooperative, or Aquaculture among its uses), add: fish produced a year (kg, integer), e.g. wbx\_wbq\_fish\_kg | Income from existing fisheries, for the equity of existing works |
| 14 | Propose\_Maintenance\_on\_Existing\_Water\_Recharge\_Structures\_V1.1.1.xlsx; Propose\_Maintenance\_on\_Existing\_Irrigation\_Structures\_V1.1.1.xlsx; NRM\_form\_NRM\_form\_Waterbody\_Screen\_V1.0.0.xlsx; PM\_Remote\_Sensed\_Surface\_Water\_structure\_V1.0.0.xlsx (desilting demands: De\_sitling among the repairs) | When desilting is proposed, add: will the silt be spread on farm fields? (yes / no; if yes, optionally the share of it), e.g. silt\_to\_fields | Nutrients returned to fields in the silt (N, P, K at fertiliser value) |

## Forest Word drafts (.docx)

| # | Form, question | Change | Why |
| --- | --- | --- | --- |
| 15 | Resource ForestQuestionnaire.docx, approximate area of the patch | Allow a number in hectares beside the area class, or split 10-50 ha into 10-25 and 25-50 | Area scales every forest output |
| 16 | Resource ForestQuestionnaire.docx, three most important NTFPs | Add Sal seed beside Sal leaves; Mahua flower and Mahua seed in place of Mahua | Different products, quantities and prices |
| 17 | Resource ForestQuestionnaire.docx, what the community rules cover | Split grazing into rotational grazing and closure / cut-and-carry | The grazing system |
| 18 | Resource ForestQuestionnaire.docx, main problems | Add Fire every year beside Forest fire, or a follow-up on how often | Fire frequency at the patch |
| 19 | Planning ForestQuestionnaire.docx | Add a question: is produce sold through a group (SHG, VDVK, FPO, cooperative)? yes / no | Collective marketing |

## New form: demand-side works

| # | Form | Fields | Why |
| --- | --- | --- | --- |
| 20 | A new demand-side work form (none exists) | Type of change (crop switch, drip or sprinkler, AWD or SRI, mulching, natural farming, shared borewell rules); area affected per season (acres); crop before and after per season; water source; irrigations per season (or pump hours) before and after; adopting households and settlement; women-led or not; year started and scheme | Water saved by reduced demand, reported apart from recharge |
