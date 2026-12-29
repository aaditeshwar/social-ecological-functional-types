# SEFT addendum: impact projection of Commons Connect works

December 30, 2026 · addendum to *SEFT: Social-Ecological Functional Types for Watershed Diagnosis — Technical Report* (section 7)

## Abstract

Stewardship institutions and their funders need a number before works are built: how much water a village plan should recharge, how much farmland it should protect in a dry spell, how many households it should reach, and whether the benefits reach the groups that most need them. This addendum describes the impact projection module of SEFT. It turns the works a village plans in Commons Connect (water structures, maintenance, plantations, forest patches and livelihood works) into crude, per-site estimates of increased recharge, drought-protected area, households, income and carbon from plantations, forests and commons, year by year over a horizon. It then adds the estimates up for the village, checks that the structures in each micro-watershed do not capture too much of its runoff, and computes a caste-based equity index on demands and on benefits.

The projection reads only what the Commons Connect forms record (work type, dimensions, location, demand type, beneficiary settlement, repairs and silt class, plantation species and saplings) and the landscape context SEFT already holds for each micro-watershed (rainfall, runoff, aquifer, terrain, surface water). Its recharge rules follow the official norms of India's groundwater assessment (GEC-2015); the use of water follows the stewardship KPI calculator; plantations follow a Chapman-Richards growth curve fitted to per-tree rates from Indian agroforestry studies. Every number the rules use is a named constant with its basis (official norm, literature, SEFT's own data, programme choice, definition, or SEFT assumption) and its sources, editable in one knowledge file.

These are ex-ante projections, the outcome layer of stewardship reporting. They are not measured changes and finance should not be pegged to them; SEFT's impact assessment of desilting and new farm ponds (technical report, section 7) measures additionality after the fact.

## 1 Purpose and scope

The stewardship financing work tracks three layers: the **activities** a local institution carries out, the **outcomes** they should deliver (cubic metres recharged, hectares protected, biomass), and **additionality** against what would have happened anyway (Kaur et al., 2024; Singh et al., 2026). The KPI calculator used to plan stewardship budgets works with averages: 3,000 m³ of water and 3 ha of drought protection per structure, 4 t CO₂ per hectare of protected forest each year (CoRE Stack / ACT4D, 2026). This module replaces those averages, for each planned work, with estimates from its own dimensions and its own landscape, while keeping the calculator's conversions to income and households so that the two can be compared.

Decisions taken with the CoRE Stack team shape the module:

- Recharge and reduced withdrawal (demand-side savings) are reported as separate lines, as water-benefit accounting requires; reduced withdrawal is not projected because Commons Connect does not yet record demand-side works.
- Drought-protected area, households, income and carbon are summed across works. New structures have no zone of influence yet, so a union of areas is not possible; bundled works add up.
- The runoff cap is applied per micro-watershed, counts existing structures, and is reported as a warning; results are never scaled down.
- New wells and canals carry a statement on the irrigation-efficiency paradox (Grafton et al., 2018), with no number attached to their water.
- Caste-based equity uses the settlement form's household counts; works are attributed to settlements by their typed name, then by location, and unmatched works are spread equally over all settlements. There is no equity index on gender; the share of individual demands from women is reported.
- The planting year and the completion year are inputs to the call, not form fields.

## 2 What the forms provide

We read all 27 Commons Connect form files (12 ODK XLSForms and 15 Word specifications). The planning forms cover 26 work types, grouped here into nine families (Table 1). Dimensions are asked in feet; some types lack a dimension the projection needs, and three types exist only in the Word specifications. These gaps, and the fields that would improve the projection, are listed as requests to the CoRE Stack team in `docs/commons_connect_requests.md`.

*Table 1. Work types by family.*

| Family | Work types (form names) | Forms |
|---|---|---|
| Stream barriers | Check dam, Percolation tank, Rock fill dam, Loose boulder structure, Earthen gully plug | New recharge; surface-water and recharge maintenance |
| Ponds and tanks | Farm pond, Community Pond, Large water body | New irrigation; surface-water and irrigation maintenance |
| In-field pits | 5% model structure, 30-40 model structure | New recharge; surface-water maintenance |
| Trenches | CCT, SCT, WAT, Trench cum bund network | New recharge; recharge maintenance |
| Field bunds | Contour / graded bunds, Stone bunding, Farm bund | New recharge and irrigation; maintenance |
| Pits and shafts | Recharge pits, Soakage pits, Recharge shaft*, Injection well* | New recharge; recharge maintenance |
| Sub-surface dykes | Underground dyke* | — |
| Wells | Well | New irrigation; irrigation maintenance |
| Not quantified | Drainage/soakage channels, Diversion drains, Canal | No length on the forms |
| Plantations | Species, saplings, area, model | Agrohorticulture |
| Forests and commons | ANR, fire prevention, protection from cutting, grazing management, fencing, habitat, invasive species, sacred groves, native planting, NTFP, patrolling, bamboo | Forest Patch – Planning Form (Word draft) |
| Livelihoods | Livestock, kitchen gardens, fisheries | NRM Livelihood form |

\* In `Propose New Recharge Structure.docx` but not in the XLSForm (request F6).

Maintenance forms record the repairs chosen and, where desilting is chosen, the amount of silt as Low, Moderate or High, but no volume. Plantations (agrohorticulture form) record species (multi-select), total saplings, area in acres and the planting model. The forest planning form (still a Word draft) records, for one forest patch, the activities planned, each with its own area in hectares (fire lines and fencing in metres), and an estimated number of beneficiary households. The livelihood form records the kind of support asked for livestock, kitchen gardens and fisheries, the beneficiary or cluster and, for kitchen gardens only, an area. The settlement form records households by caste (SC, ST, OBC, General), the number of farmers with no land, and farmers by landholding class. Works record the beneficiary settlement as typed text and, for individual demands only, the beneficiary's gender. Works carry no caste field and no household count.

## 3 Method

### 3.1 Work type, dimensions and landscape context

Each submission is matched to a work type by the form's name for it. Dimensions are converted from feet to metres (L, W, H, D, DIA); a missing dimension takes the type's default (Table 1 in the atlas tab) and the work is flagged. The work's location is placed in the micro-watershed (MWS) of the SEFT cache that holds it; the MWS gives:

- mean annual rainfall *P*, which sets the fillings per year *n* (1.0 below 750 mm, 1.5 up to 1,200 mm, 2.0 above) and the days a pond holds water (90, 120, 150);
- runoff *Q* = runoff coefficient × *P*;
- the aquifer (alluvium or hard rock), for the runoff cap;
- the terrain (plain, undulating, hilly), which sets the stream-bed slope *s* (0.5%, 1.5%, 3%) behind stream barriers;
- the surface-water share, for the storage of existing structures.

Farmer measurements at four check dams in hard-rock Rajasthan put their recharge at 2.0 times their combined capacity in an average year and 1.0 times in a dry year (Dashora et al., 2018); GEC-2015 leaves the number of fillings to local data (Central Ground Water Board, n.d.). The rainfall bands are a SEFT assumption informed by those figures.

### 3.2 Storage and the family rules

Each type gives a storage *S* (m³), and where relevant a footprint *A* (m²) or a treated area *T* (m²):

- stream barriers hold a wedge of water behind a barrier of length *L* and height *H*: *S* = *L* · *H* · (*H*/*s*) / 3, halved for porous loose-boulder and rock-fill structures;
- dug ponds and tanks: *S* = 0.6 · *L* · *W* · *D* (side slopes), *A* = *L* · *W*;
- trenches and pits: *S* = *L* · *W* · *D* (shafts and injection wells: π/4 · DIA² · *D*);
- bunds and trenches treat *T* = *L* × spacing (30 m for bunds, 10 m for trench lines when no spacing or area is given);
- a 5% pit serves a field 20 times its area; each 30x40 structure serves one 30 × 40 ft plot (PRADAN, n.d.).

The family rules then give the first-year outputs (Table 2).

*Table 2. Family rules. n fillings per year; Q runoff (mm); constants in Section 5.*

| Family | Increased recharge (m³/yr) | Drought-protected area (ha) |
|---|---|---|
| Stream barriers | 0.4 · *S* · *n* | recharge × 0.7 / 0.1 m / 10⁴ |
| Ponds and tanks | 0.0014 m/day × 0.6 *A* × wet days | 0.6 *S* / 0.1 m / 10⁴ |
| Trenches | min(*S* × 4 events × 0.9, *Q*/1000 × *T*) | 0 |
| Field bunds | *T* × *Q*/1000 × 0.5 | *T* / 10⁴ |
| Pits and shafts | *S* × 4 events × 0.8 | 0 |
| In-field pits | *S* × 4 events × 0.8 | *T* / 10⁴ |
| Sub-surface dykes | *L* · *D* · 200 m × 0.15 | recharge × 0.7 / 0.1 m / 10⁴ |
| Wells | 0 (see statement) | 1 ha |
| Not quantified | 0 | 0 |

The recharge of stream barriers follows GEC-2015: annual recharge from percolation tanks, check dams and nala bunds is the gross storage (capacity × fillings) times 0.4 (Central Ground Water Board, 2017; n.d.). Ponds and tanks recharge at GEC-2015's 1.4 mm per day over 0.6 of their design water spread, for the days water stands. Pits, shafts and injection wells pass water to the sub-soil with little evaporation, so 0.8 of each filling recharges (an assumption; the CGWB manual describes these structures but gives no factor; Central Ground Water Board, 2007).

Drought-protected area is the area that can get two protective irrigations of 50 mm in a kharif dry spell. Small supplemental irrigations at critical stages are the standard practice for rainfed crops (Oweis & Hachum, 2006), and farm ponds are built for one or two such irrigations (Rao et al., 2010). Pond water is lifted directly, after losing 40% of its storage to evaporation and seepage; recharge from stream barriers and dykes reaches fields through downstream wells, which pump back 70% of it. Field bunds and in-field pits keep moisture in the field they treat, so that field counts as protected.

### 3.3 Maintenance

A maintenance work restores storage or treated area that silting and wear have taken. Desilting a pond, tank or stream barrier restores the silt depth over the water-spread area; the water-spread area is that of the CoRE Stack waterbody whose bounds hold the work's location, or the type's footprint when none does. The silt depth for each class on the form comes from SEFT's own data: in the ATECF desilting registry used for the desilting impact assessment (Singh et al., 2026), the volume desilted divided by the water-spread area has a 25th percentile of 0.05 m, a median of 0.18 m and a 75th percentile of 0.72 m over 1,093 records; Low, Moderate and High are set to 0.05, 0.2 and 0.7 m. Desilting a trench, pit or bund restores 25%, 50% or 75% of its design volume. Any other repair (breach, cracks, spillway, inlet or outlet, lining, erosion) restores 25% of the design storage or treated area; for comparison, manual desilting of a Rajasthan check dam raised its recharge by 84% over the year before, against 13% at untreated ones (Dashora et al., 2019). The restored part follows the family rules as a share of the design and decays like a new work.

### 3.4 Over time

Structures lose function to silting and wear. Each family has a half-life: 10 years for stream barriers and ponds, 5 for trenches and bunds, 4 for pits and shafts, 20 for dykes and 15 for wells; a structure's outputs in year *t* after completion are its first-year outputs × 0.5^(*t*/half-life). The half-lives are SEFT assumptions: field studies report that rainwater-harvesting structures silt up and lose function when maintenance stops after projects end (Glendenning et al., 2012; Alam et al., 2022), but none gives a rate that fits every structure.

### 3.5 Plantations

Saplings are split evenly across the species selected; the form gives no count per species, and the typical wadi model plants two or three fruit species together (BAIF Development Research Foundation, n.d.). A share of 0.6 survives; tree-planting programmes in India often establish far fewer trees (Coleman et al., 2021). Each species has a planting density, a mean sequestration rate per tree over its first *t*ₘ years, and *t*ₘ. The carbon held by a surviving tree *t* years after planting follows a Chapman-Richards curve (Richards, 1959; Pienaar & Turnbull, 1973):

stock(*t*) = *S*ₘₐₓ (1 − e^(−*kt*))^*c*, with *c* = 3, *k* = −ln(1 − 0.9^(1/*c*)) / *t*ₘ and *S*ₘₐₓ = rate × *t*ₘ / 0.9,

so that the stock reaches 90% of its asymptote at *t*ₘ, and sequestration in year *t* is stock(*t*+1) − stock(*t*). The rates for mango and guava come from fruit-based systems in the semi-arid Vindhyan region: a twelve-year-old mango agri-horticulture system at 10 × 10 m held 13.0 t C/ha in its vegetation, about 130 kg C per tree (11 kg C per tree per year); a seven-year-old guava orchard at 6 × 6 m sequestered 2.11 t C/ha/yr, about 7.5 kg C per tree (Singh et al., 2024). With these, the curve reproduces the mango stock at twelve years (132 kg C per tree). For the other species the per-hectare rate is a SEFT pick within the range reported for the tree component of Indian agroforestry (0.25–19 t C/ha/yr; Dhyani et al., 2016), divided by its planting density. Carbon is converted to CO₂ by 44/12 (IPCC, 2006). No fruit or timber income is projected yet.

### 3.6 Forests and commons

A forest patch carries the activities its community plans, each with an area. The activities of one patch overlap on the same land, so the patch counts the largest of their areas, not their sum. Protected or restored forest sequesters 4 t CO₂ per hectare per year and earns ₹12,500 per hectare per year in NTFP and livestock benefits; the area under NTFP management earns ₹15,000. A patch whose only area-based activity is grazing management is taken as grassland or commons, at 1.5 t CO₂ and ₹10,000 per hectare per year. These are the stewardship KPI calculator's figures (CoRE Stack / ACT4D, 2026), which take 4 of the 4–5 t CO₂ that tropical forests sequester each year and 1.5 of the 1.5–2 t of grasslands, over 20 years of protection. The benefits hold over the horizon as long as protection continues and are not decayed. Households are the form's estimated number of beneficiary households, otherwise 5 per hectare (the calculator's figure). Fire lines and fencing have lengths but no area and are recorded, not quantified. Forest works are common-pool benefits.

### 3.7 Livelihoods

The livelihood form records no herd sizes, yields or pond areas, so livestock, kitchen-garden and fisheries works are counted as activities: households (the cluster's members, or 1 for an individual demand) and the kitchen-garden area. No water, carbon or income is projected for them.

### 3.8 Households and income

A work's households are the form's number of beneficiary households where given (a requested field), otherwise 1 for an individual demand, otherwise drought-protected hectares × 1 household per hectare (the KPI calculator's 2.5 acres per household). Income follows the KPI calculator: recharge ÷ 0.4 m brings that many hectares under a rabi crop at a base income of ₹10,000 per acre, and drought-protected area earns 25% of the base income, with 2.5 acres to the hectare (CoRE Stack / ACT4D, 2026). The calculator credits both the water and the protected area; the same water may serve both, so the income figure is an upper reading.

### 3.9 Village totals and the runoff cap

Village totals are the sums of the works' outputs, for the first year, each year and the horizon (10 years by default), with each work's series starting in its own completion year.

Rainwater harvesting can raise recharge locally at the expense of users and streams downstream (Glendenning et al., 2012), and recharge plans in India are built on surplus runoff only (Central Ground Water Board, 2020). For each micro-watershed, the module adds the storage of existing structures (surface-water share × MWS area × 1 m × fillings) to the runoff the planned works capture (storage × fillings for barriers and ponds, storage × events for pits, recharge for trenches, bunds and dykes) and compares the total with the MWS's annual runoff. Above 50% in hard-rock aquifers or 70% in alluvium, a programme choice made with the CoRE Stack team, it reports a warning. It never scales the results.

### 3.10 Equity

Households by caste come from the settlement form. A work's benefits are split across caste groups by the household shares of its settlement; a work whose typed settlement matches no settlement by name (case and punctuation ignored, similarity 0.8 or more) and lies within 2 km of none is split equally over all settlements of the plan. For each group *g*,

*R*_g = (share of benefits to *g*) ÷ (share of households in *g*),

over all settlements of the plan, so that a plan serving only some hamlets is not read as fair. The **equity index** is Σ *w*_g · min(*R*_g, 1) / Σ *w*_g, from 0 to 1: 1 when every group gets at least its share. Capping each ratio at 1 stops a group that gets more than its share from hiding one that gets less. The priority weights *w*_g are 1 by default and adjustable in the call. The index is computed twice: on **demands**, each work counting once (the share of demands over the share of households), and on **benefits**, each work counting by its projected income over the horizon.

Landless households cannot benefit from protective irrigation on land they do not farm. The module therefore splits benefits by kind. Land-based benefits (stream barriers, farm ponds, bunds, in-field pits, wells, plantations, livelihood works and every individual demand) go to the landed households of the settlement; common-pool benefits (trenches, pits and shafts, dykes, community ponds, large waterbodies and forest patches) go to all households. The settlement form's number of farmers with no land is taken as the number of landless households, and the landless are assumed to be spread across castes like their settlement, so the caste split is the same for both kinds while the landless share differs. Studies of community check dams find their benefits uneven across farmers (Alam et al., 2022). The module reports the landless representation and the landless-plus-marginal share of benefits beside the index, and the share of individual demands whose beneficiary is a woman.

## 4 Worked example

`examples/projection/godda_plan.json` places 18 illustrative works in micro-watershed 12_318701 (Basantrai, Godda, Jharkhand): new check dam, contour trenches, contour bunds, recharge pits, two farm ponds, a well and six 5% pits; desilting of two village ponds and a spillway repair on a check dam; two plantations; a diversion drain; a forest patch with ANR, fire protection and NTFP management and a grazing-land patch; a kitchen-garden cluster and a fisheries demand. Three settlements are given. The MWS has a mean rainfall of 998 mm (1.5 fillings a year), runoff of 165 mm, an alluvial aquifer and plain terrain. `notebooks/07_impact_projection.ipynb` runs this plan and several others.

*Table 3. First-year outputs of the example works (ten-year carbon for plantations and forests).*

| Work | Type | Storage (m³) | Recharge (m³/yr) | Protected (ha) | Households | Income (₹/yr) | Carbon (t CO₂, 10 yr) |
|---|---|---|---|---|---|---|---|
| NR-1 | Check dam (40 × 3 × 5 ft) | 1,888 | 1,133 | 0.79 | 0.8 | 12,035 | – |
| NR-2 | CCT (1,500 ft) | 170 | 612 | – | – | 3,823 | – |
| NR-3 | Contour bunds (2,500 ft) | – | 1,882 | 2.29 | 2.3 | 26,049 | – |
| NR-4 | Recharge pits (10) | 61 | 196 | – | – | 1,223 | – |
| NI-1, NI-2 | Farm ponds | 153, 272 | 8, 15 | 0.09, 0.16 | 1, 1 | 626, 1,113 | – |
| NI-3 | Well | – | 0 | 1.00 | 1 | 6,250 | – |
| NI-4 | 5% pits (6) | 191 | 612 | 0.25 | 1 | 5,391 | – |
| M-1 | Desilting, village pond 2.15 ha, High silt | 15,050 restored | 1,037 | 9.03 | 9.0 | 62,918 | – |
| M-2 | Desilting and embankment repair, 1.53 ha, Moderate | 3,060 restored | 211 | 1.84 | 1.8 | 12,793 | – |
| M-3 | Check dam spillway repair | 25% of 2,360 | 354 | 0.25 | 0.3 | 3,761 | – |
| P-1 | Mango and guava orchard (120 saplings) | – | – | – | 1 | – | 24.5 |
| P-2 | Teak, bamboo and neem block (600 saplings) | – | – | – | – | – | 60.7 |
| X-1 | Diversion drain | not quantified | | | | | |
| F-1 | Forest patch: ANR 18 ha, fire protection 25 ha, NTFP 10 ha | 25 ha | – | – | 70 (form) | 337,500 | 1,000 |
| F-2 | Grazing management, 8 ha (from 2027) | 8 ha | – | – | 40 | 80,000 | 120 |
| L-1, L-2 | Kitchen-garden cluster (0.5 acre, 15 members); fisheries demand | – | – | – | 15, 1 | – | – |

The village plan projects 5,637 m³ of increased recharge and 13.7 ha of drought protection in its first year (39,432 m³ over ten years), 33 ha of forest and commons under protection, 145 households, and ₹4.6 lakh of income in the first year (₹50 lakh over ten years). Carbon reaches 1,191 t CO₂ over the ten calendar years 2026–2035, most of it from the forest patch; the village totals count only the years of works that start in 2027 that fall inside that window, so they are less than the sum of the per-work ten-year figures. The existing structures of the MWS already hold about 8% of its annual runoff and the plan adds 2%, well below the 70% cap for alluvium. On demands the equity index is 0.86: ST households (41% of households) raise 51% of the demands, while SC, OBC and General households are below their shares (0.91, 0.82 and 0.72). On benefits it is 0.70: the forest patch, whose income goes to Pahartola, an ST settlement, lifts the ST share of benefits to 65% and lowers the others' (SC 0.61, OBC 0.60, General 0.58). The landless (24% of households) receive 27% of the benefits (representation 1.15), because forest and common-pool works reach them; landless and marginal households receive 72%. Four of the six individual demands are from women.

## 5 Constants

Every constant is in `knowledge/impact/projection.json` with its value, unit, basis, explanation and sources, and the atlas shows them on the Commons Connect view's Impact projection tab.

**Units**

| Constant | Value | Basis | Source |
|---|---|---|---|
| Feet to metres (`ft_m`) | 0.3048 m per ft | Definition | – |
| Acres to hectares (`acre_ha`) | 0.4047 ha per acre | Definition | – |
| Acres in a hectare (KPI calculator) (`acres_per_ha`) | 2.5 acres per ha | Programme choice | KPI calculator |

**Recharge**

| Constant | Value | Basis | Source |
|---|---|---|---|
| Recharge factor of water conservation structures (`wcs_recharge_factor`) | 0.4 share of gross storage | Official norm | GEC-2015; CGWB GEC-2015 guidelines |
| Seepage from tanks and ponds (`tank_seepage_m_day`) | 0.0014 m per day | Official norm | GEC-2015; CGWB GEC-2015 guidelines |
| Average water spread of a tank (`tank_spread_factor`) | 0.6 share of design water spread | Official norm | CGWB GEC-2015 guidelines |
| Days with water in a pond: under 750 mm rainfall (`wet_days_arid`) | 90 days | SEFT assumption | CGWB GEC-2015 guidelines |
| Days with water in a pond: 750-1200 mm rainfall (`wet_days_semiarid`) | 120 days | SEFT assumption | CGWB GEC-2015 guidelines |
| Days with water in a pond: over 1200 mm rainfall (`wet_days_humid`) | 150 days | SEFT assumption | CGWB GEC-2015 guidelines |
| Fillings per year: under 750 mm rainfall (`fillings_arid`) | 1 fillings per year | SEFT assumption | CGWB GEC-2015 guidelines; Dashora et al. 2018 |
| Fillings per year: 750-1200 mm rainfall (`fillings_semiarid`) | 1.5 fillings per year | SEFT assumption | Dashora et al. 2018 |
| Fillings per year: over 1200 mm rainfall (`fillings_humid`) | 2 fillings per year | SEFT assumption | Dashora et al. 2018 |
| Recharge per filling of pits, shafts and injection wells (`subsurface_recharge_factor`) | 0.8 share of volume per event | SEFT assumption | CGWB 2007 |
| Runoff events that fill a trench or pit (`runoff_events`) | 4 events per year | SEFT assumption | – |
| Share of trench water that infiltrates (`trench_infiltration`) | 0.9 share | SEFT assumption | – |
| Share of field runoff that bunds hold back (`bund_runoff_capture`) | 0.5 share of runoff | SEFT assumption | – |
| Stream reach held by a sub-surface dyke (`dyke_reach_m`) | 200 m | SEFT assumption | CGWB 2007 |
| Specific yield of stream-bed sand and gravel (`dyke_specific_yield`) | 0.15 share | SEFT assumption | CGWB 2007 |

**Geometry**

| Constant | Value | Basis | Source |
|---|---|---|---|
| Water held behind a stream barrier (`wedge_factor`) | 0.3333 share | Definition | – |
| Storage of porous barriers (`porous_factor`) | 0.5 share | SEFT assumption | – |
| Volume of a dug pond or tank (`pond_shape_factor`) | 0.6 share of L × W × D | SEFT assumption | – |
| Stream-bed slope: plains (`bed_slope_plain`) | 0.005 m per m | SEFT assumption | – |
| Stream-bed slope: undulating (`bed_slope_undulating`) | 0.015 m per m | SEFT assumption | – |
| Stream-bed slope: hilly (`bed_slope_hilly`) | 0.03 m per m | SEFT assumption | – |
| Spacing of field bunds (`bund_spacing_m`) | 30 m | SEFT assumption | GSWMA 2011 |
| Spacing of trench lines (`trench_spacing_m`) | 10 m | SEFT assumption | GSWMA 2011 |
| Area of a 30x40 plot (`plot_30_40_ha`) | 0.01115 ha | Definition | PRADAN INRM |
| Field served by a 5% pit (`five_pct_field_factor`) | 20 field area per pit area | Definition | PRADAN INRM |

**Use of water**

| Constant | Value | Basis | Source |
|---|---|---|---|
| Water for protective irrigation (`protective_depth_m`) | 0.1 m | Literature | Oweis and Hachum 2006; Rao et al. 2010 |
| Pond water left for irrigation (`pond_usable_fraction`) | 0.6 share of storage | SEFT assumption | Rao et al. 2010 |
| Recharge pumped for protective irrigation (`gw_use_fraction`) | 0.7 share of recharge | SEFT assumption | – |
| Area a new well protects (`well_protect_ha`) | 1 ha | SEFT assumption | – |

**Maintenance**

| Constant | Value | Basis | Source |
|---|---|---|---|
| Silt removed: Low (`silt_depth_low`) | 0.05 m | From data | Singh et al. 2026 |
| Silt removed: Moderate (`silt_depth_moderate`) | 0.2 m | From data | Singh et al. 2026 |
| Silt removed: High (`silt_depth_high`) | 0.7 m | From data | Singh et al. 2026 |
| Trench or pit volume restored: Low silt (`silt_fill_low`) | 0.25 share of design volume | SEFT assumption | – |
| Trench or pit volume restored: Moderate silt (`silt_fill_moderate`) | 0.5 share of design volume | SEFT assumption | – |
| Trench or pit volume restored: High silt (`silt_fill_high`) | 0.75 share of design volume | SEFT assumption | – |
| Function restored by a repair (`repair_fraction`) | 0.25 share of design function | SEFT assumption | Dashora et al. 2019 |

**Timing**

| Constant | Value | Basis | Source |
|---|---|---|---|
| Half-life: storage structures (`half_life_storage`) | 10 years | SEFT assumption | Glendenning et al. 2012; Alam et al. 2022; Dashora et al. 2019 |
| Half-life: trenches and bunds (`half_life_insitu`) | 5 years | SEFT assumption | Glendenning et al. 2012 |
| Half-life: pits, shafts and injection wells (`half_life_subsurface`) | 4 years | SEFT assumption | CGWB 2007 |
| Half-life: sub-surface dykes (`half_life_dyke`) | 20 years | SEFT assumption | – |
| Half-life: wells (`half_life_access`) | 15 years | SEFT assumption | – |
| Projection horizon (`horizon_years`) | 10 years | Programme choice | – |
| Shape of the growth curve (`growth_shape`) | 3 — | Literature | Richards 1959; Pienaar and Turnbull 1973 |

**Runoff cap**

| Constant | Value | Basis | Source |
|---|---|---|---|
| Runoff that structures may capture: hard rock (`runoff_cap_hard_rock`) | 0.5 share of MWS runoff | Programme choice | Glendenning et al. 2012; CGWB 2020 |
| Runoff that structures may capture: alluvium (`runoff_cap_alluvium`) | 0.7 share of MWS runoff | Programme choice | Glendenning et al. 2012; CGWB 2020 |
| Depth of existing water bodies (`existing_depth_m`) | 1 m | SEFT assumption | CoRE Stack |

**Income and households**

| Constant | Value | Basis | Source |
|---|---|---|---|
| Water for a rabi crop (`rabi_water_m`) | 0.4 m | Programme choice | KPI calculator |
| Base farm income (`income_per_acre`) | 10000 ₹ per acre per year | Programme choice | KPI calculator |
| Income gain from drought protection (`drought_income_gain`) | 0.25 share of base income | Programme choice | KPI calculator |
| Households per protected hectare (`hh_per_protected_ha`) | 1 households per ha | Programme choice | KPI calculator |

**Plantations**

| Constant | Value | Basis | Source |
|---|---|---|---|
| Carbon to CO₂ (`c_to_co2`) | 3.667 t CO₂ per t C | Definition | IPCC 2006 |
| Sapling survival (`sapling_survival`) | 0.6 share | SEFT assumption | Coleman et al. 2021 |
| Spacing of boundary trees (`boundary_spacing_m`) | 3 m | SEFT assumption | – |

**Forests and commons**

| Constant | Value | Basis | Source |
|---|---|---|---|
| Carbon in protected or restored forest (`forest_tco2_ha`) | 4 t CO₂ per ha per year | Programme choice | KPI calculator |
| Carbon in restored grassland (`grassland_tco2_ha`) | 1.5 t CO₂ per ha per year | Programme choice | KPI calculator |
| Income from protected forest or commons (`forest_income_ha`) | 12500 ₹ per ha per year | Programme choice | KPI calculator |
| Income from NTFP management (`ntfp_income_ha`) | 15000 ₹ per ha per year | Programme choice | KPI calculator |
| Income from grazing land (`grazing_income_ha`) | 10000 ₹ per ha per year | Programme choice | KPI calculator |
| Households per hectare of forest (`hh_per_forest_ha`) | 5 households per ha | Programme choice | KPI calculator |

*Table 4. Plantation species: planting density (trees/ha), mean kg C per tree per year to maturity, years to 90% of the stock.* Mango 100, 11, 12; Guava 278, 7.5, 8; Cashew 175, 10, 10; Tamarind 100, 12, 15; Mahua 100, 12, 15; Teak 1,100, 2.7, 12; Neem 400, 5, 12; Subabul 2,500, 1.6, 5; Bamboo 400 clumps, 8, 6; Moringa 1,100, 1.5, 4; Banana not counted (herbaceous); Other 400, 5, 12.

## 6 Limitations and next steps

- **Assumptions to replace with field evidence.** Thirty-four of the 62 constants are SEFT assumptions; the half-lives, the share of recharge pumped back, the usable share of pond water and the fillings bands matter most. The ex-post methodology, with primary data collection, should calibrate them.
- **Missing inputs.** Several dimensions are missing from the forms (lengths of channels, drains, rock-fill dams and canals; spacing or area of bunds and trenches), the desilting volume is not recorded, and three recharge structures are missing from the XLSForm. The requests are in `docs/commons_connect_requests.md`.
- **No demand side.** Reduced withdrawal needs a demand-side work form: type of change, area per season, crop before and after, water source, irrigations before and after, adopters (request Q4).
- **Additivity.** Areas, households and income are summed. Two works serving the same field are counted twice; zones of influence of new structures would allow a union.
- **Income.** The KPI calculator's conversion credits both water and protected area and has no fruit or timber income; plantation income is not projected. Forest income uses the calculator's per-hectare averages.
- **Forests and livelihoods.** Forest carbon and income are flat per-hectare rates with no growth or degradation curve, and the forest form is still a Word draft. Livelihood works are counted as activities only, because the form records no quantities.
- **Equity.** Caste shares of beneficiaries are inferred from their settlement; individual demands are attributed to their settlement's composition, not to the beneficiary's household.

## References

Alam, M. F., McClain, M. E., Sikka, A., Daniel, D., & Pande, S. (2022). Benefits, equity, and sustainability of community rainwater harvesting structures: An assessment based on farm scale social survey. *Frontiers in Environmental Science, 10*, 1043896. https://doi.org/10.3389/fenvs.2022.1043896

BAIF Development Research Foundation. (n.d.). *Wadi (agri-horti-forestry) model*. Described in LEISA India and the MoEFCC SLEM best-practice flyer on the wadi system. https://www.leisaindia.org/?p=4985

Central Ground Water Board. (2007). *Manual on artificial recharge of ground water*. Ministry of Water Resources, Government of India.

Central Ground Water Board. (2017). *Report of the Ground Water Resource Estimation Committee (GEC-2015)*. Ministry of Water Resources, River Development and Ganga Rejuvenation, Government of India. https://www.cgwb.gov.in/cgwbpnm/download/340

Central Ground Water Board. (2020). *Master plan for artificial recharge to groundwater in India*. Ministry of Jal Shakti, Government of India.

Central Ground Water Board. (n.d.). *Detailed guidelines for implementing the Ground Water Resource Estimation Methodology 2015*. Ministry of Water Resources, Government of India. https://cgwb.gov.in/cgwbpnm/public/uploads/documents/16871635141564318654file.pdf

Coleman, E. A., Schultz, B., Ramprasad, V., Fischer, H., Rana, P., Filippi, A. M., Güneralp, B., Ma, A., Rodriguez Solorzano, C., Guleria, V., Rana, R., & Fleischman, F. (2021). Limited effects of tree planting on forest canopy cover and rural livelihoods in Northern India. *Nature Sustainability, 4*(11). https://doi.org/10.1038/s41893-021-00761-z

CoRE Stack / ACT4D. (2026). *Stewardship sustainability: KPIs and milestones (KPI calculator)* [Unpublished worksheet].

Dashora, Y., Dillon, P., Maheshwari, B., et al. (2018). A simple method using farmers' measurements applied to estimate check dam recharge in Rajasthan, India. *Sustainable Water Resources Management, 4*, 301–316. https://doi.org/10.1007/s40899-017-0185-5

Dashora, Y., Dillon, P., Maheshwari, B., et al. (2019). Hydrologic and cost benefit analysis at local scale of streambed recharge structures in Rajasthan (India) and their value for securing irrigation water supplies. *Hydrogeology Journal, 27*, 1889–1909. https://doi.org/10.1007/s10040-019-01951-y

Dhyani, S. K., Ram, A., & Dev, I. (2016). Potential of agroforestry systems in carbon sequestration in India. *Indian Journal of Agricultural Sciences, 86*(9), 1103–1112.

Glendenning, C. J., van Ogtrop, F. F., Mishra, A. K., & Vervoort, R. W. (2012). Balancing watershed and local scale impacts of rain water harvesting in India: A review. *Agricultural Water Management, 107*, 1–13.

Grafton, R. Q., Williams, J., Perry, C. J., Molle, F., Ringler, C., Steduto, P., Udall, B., Wheeler, S. A., Wang, Y., Garrick, D., & Allen, R. G. (2018). The paradox of irrigation efficiency. *Science, 361*(6404), 748–750. https://doi.org/10.1126/science.aat9314

Gujarat State Watershed Management Agency. (2011). *Technical manual for the Integrated Watershed Management Programme* (Annexure II).

IPCC. (2006). *2006 IPCC guidelines for national greenhouse gas inventories, Volume 4: Agriculture, forestry and other land use* (2019 Refinement). https://www.ipcc-nggip.iges.or.jp/public/2019rf/vol4.html

Kaur, R., Bansal, K., Garg, D., Sardana, R., Vishnubhatla, S., Agrawal, S., Kumari, S., Singla, P., & Seth, A. (2024). Assessing the impact of farm ponds on agricultural productivity in Northern India. In *Proceedings of the ACM SIGCAS/SIGCHI Conference on Computing and Sustainable Societies (COMPASS '24)*. https://doi.org/10.1145/3674829.3675085

NABARD. (n.d.). *Model profile for 1.0 ha cashew cultivation*. https://agritech.tnau.ac.in/banking/nabard_pdf/Plantation%20and%20Horticulture/2.%20Cashewnut_Cultivation.pdf

Oweis, T., & Hachum, A. (2006). Water harvesting and supplemental irrigation for improved water productivity of dry farming systems in West Asia and North Africa. *Agricultural Water Management, 80*(1–3), 57–73. https://doi.org/10.1016/j.agwat.2005.07.004

Pienaar, L. V., & Turnbull, K. J. (1973). The Chapman-Richards generalization of Von Bertalanffy's growth model for basal area growth and yield in even-aged stands. *Forest Science, 19*(1), 2–22.

PRADAN. (n.d.). *Integrated natural resource management: A handbook for land and water based livelihoods*. https://www.pradan.net

Rao, K. V., Venkateswarlu, B., Sahrawat, K. L., Wani, S. P., Mishra, P. K., Dixit, S., Reddy, K. S., Kumar, M., & Saikia, U. S. (Eds.). (2010). *Rainwater harvesting and reuse through farm ponds: Experiences, issues and strategies*. CRIDA and ICRISAT. https://core.ac.uk/download/288308398.pdf

Richards, F. J. (1959). A flexible growth function for empirical use. *Journal of Experimental Botany, 10*(2), 290–300. https://doi.org/10.1093/jxb/10.2.290

Singh, M. K., Yadav, S. K., Rajput, B. S., & Sharma, P. (2024). Carbon storage and economic efficiency of fruit-based systems in semi-arid region: A symbiotic approach for sustainable agriculture and climate resilience. *Carbon Research, 3*, 33. https://doi.org/10.1007/s44246-024-00114-3

Singh, T., Gujar, S., Kaur, R., & Seth, A. (2026). *Use of satellite data for impact assessment of desilting interventions in waterbodies* [Manuscript]. IIT Delhi and Plaksha University.
