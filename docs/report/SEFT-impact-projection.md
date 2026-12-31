# SEFT addendum: impact projection of Commons Connect works

December 30, 2026 (revised: forests and commons, inferred from the forms) · addendum to *SEFT: Social-Ecological Functional Types for Watershed Diagnosis — Technical Report* (section 7)

## Abstract

Stewardship institutions and their funders need a number before works are built: how much water a village plan should recharge, how much farmland it should protect in a dry spell, how many households it should reach, and whether the benefits reach the groups that most need them. This addendum describes the impact projection module of SEFT. It turns the works a village plans in Commons Connect (water structures, maintenance, plantations, forest patches and livelihood works) into crude, per-site estimates of increased recharge, drought-protected area, households, income and carbon from plantations, forests and commons, and, for forests and commons, soil loss avoided, silt kept out of waterbodies, storm runoff reduced, fire emissions avoided, forage and NTFP income; soil kept in place by trenches, bunds and maturing plantations, nutrients returned to fields in desilted silt, the wetland habitat of new ponds, and the protein of fish, year by year over a horizon, with a separate money range for these ecosystem services, broken down by service. It then adds the estimates up for the village, checks that the structures in each micro-watershed do not capture too much of its runoff, and computes a caste-based equity index on demands and on benefits.

The projection reads only what the Commons Connect forms record (work type, dimensions, location, demand type, beneficiary settlement, repairs and silt class, plantation species and saplings, the forest forms' answers on the patch, its products, problems and management, settlement livestock and how ponds are fished) and the landscape context SEFT already holds for each micro-watershed from the CoRE Stack (rainfall, runoff, aquifer, terrain, surface water, land cover, canopy density, canopy height and fire detections). Its recharge rules follow the official norms of India's groundwater assessment (GEC-2015); the use of water follows the stewardship KPI calculator; plantations follow a Chapman-Richards growth curve fitted to per-tree rates from Indian agroforestry studies; forests follow IPCC Tier 1 stocks and growth rates from a starting condition read from the CoRE Stack land cover, with grazing, NTFP, soil and water services from Indian field studies, support prices and TR-55 curve numbers. Every number the rules use is a named constant with its basis (official norm, literature, SEFT's own data, programme choice, definition, or SEFT assumption) and its sources, editable in one knowledge file.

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
| Trenches | CCT, SCT, WAT, Trench cum bund network, Drainage/soakage channels | New recharge; recharge maintenance |
| Field bunds | Contour / graded bunds, Stone bunding, Farm bund | New recharge and irrigation; maintenance |
| Pits and shafts | Recharge pits, Soakage pits, Recharge shaft*, Injection well* | New recharge; recharge maintenance |
| Sub-surface dykes | Underground dyke* | — |
| Wells | Well | New irrigation; irrigation maintenance |
| Canals | Canal (taken as unlined) | New irrigation; surface-water and irrigation maintenance |
| Not quantified | Diversion drains | No method yet for the area they protect |
| Plantations | Species, saplings, area, model | Agrohorticulture |
| Forests and commons | ANR, fire prevention, protection from cutting, grazing management, fencing, habitat, invasive species, sacred groves, native planting, NTFP, patrolling, bamboo | Forest Patch – Planning Form (Word draft) |
| Livelihoods | Livestock, kitchen gardens, fisheries | NRM Livelihood form |

\* In `Propose New Recharge Structure.docx` but not in the XLSForm (request F6).

Maintenance forms record the repairs chosen and, where desilting is chosen, the amount of silt as Low, Moderate or High, but no volume. Plantations (agrohorticulture form) record species (multi-select), total saplings, area in acres and the planting model. The two forest forms (still Word drafts) are filled for each forest patch the community marks, as settlements, waterbodies and wells are. The mapping form records the patch's area as a class (less than 10, 10-50, 50-100, more than 100 ha), the households that depend on it, its uses and three most important NTFPs, its biodiversity, the main problems and whether parts of it are degraded and why, who manages it, the rights over it and whether the community has rules. The planning form records the activities demanded, who raises the demand, the schemes and an estimated number of beneficiary households; it gives no area for each activity. The livelihood form records the kind of support asked for livestock, kitchen gardens and fisheries, the beneficiary or cluster and, for kitchen gardens only, an area. The settlement form records households by caste (SC, ST, OBC, General), the number of farmers with no land, farmers by landholding class and livestock (cattle, oxen, goats, sheep, pigs, poultry); the waterbody form records the uses of the water (aquaculture among them) and whether it is fished now and by whom, but not how much fish. Works record the beneficiary settlement as typed text and, for individual demands only, the beneficiary's gender. Works carry no caste field and no household count.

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
- a 5% pit serves a field 20 times its area; each 30x40 structure serves one 30 × 40 ft plot (PRADAN, n.d.);
- a canal of length *L* has a wetted area of (*W* + 2*D*) · *L* and commands a strip of 100 m on each side, *C* = 2 · 100 · *L*. Channels, drains and canals have no length on the forms, so 50 m is used; a canal is 5 m wide and 3 ft deep unless given.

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
| Canals | 0.175 m/day × (*W* + 2*D*) · *L* × 60 days (× 0.2 in hard rock) | *C* / 10⁴, also irrigated in rabi |
| Not quantified | 0 | 0 |

The recharge of stream barriers follows GEC-2015: annual recharge from percolation tanks, check dams and nala bunds is the gross storage (capacity × fillings) times 0.4 (Central Ground Water Board, 2017; n.d.). Ponds and tanks recharge at GEC-2015's 1.4 mm per day over 0.6 of their design water spread, for the days water stands. Pits, shafts and injection wells pass water to the sub-soil with little evaporation, so 0.8 of each filling recharges (an assumption; the CGWB manual describes these structures but gives no factor; Central Ground Water Board, 2007).

An unlined canal seeps at GEC-2015's 17.5 ham a day per million m² of wetted area (15-20 in normal soils with some clay and sand; 27.5 in sandy soil), and at a fifth of that in hard rock, as GEC prescribes for lined canals and canals in hard-rock areas (Central Ground Water Board, 2017). It is taken to run 60 days, getting water in turns through part of the rabi season, and to irrigate a 100 m strip on each side in rabi and protect it in kharif; that strip earns the rabi income of irrigated land on top of the drought-protection gain. A 50 m canal so irrigates 1 ha. Both figures are kept low because a short field canal depends on a source the forms do not describe. Drainage and soakage channels hold runoff and let it soak in, and follow the trench rule. Diversion drains lead runoff away and are not quantified.

Drought-protected area is the area that can get two protective irrigations of 50 mm in a kharif dry spell. Small supplemental irrigations at critical stages are the standard practice for rainfed crops (Oweis & Hachum, 2006), and farm ponds are built for one or two such irrigations (Rao et al., 2010). Pond water is lifted directly, after losing 40% of its storage to evaporation and seepage; recharge from stream barriers and dykes reaches fields through downstream wells, which pump back 70% of it. Field bunds and in-field pits keep moisture in the field they treat, so that field counts as protected.

### 3.3 Maintenance

A maintenance work restores storage or treated area that silting and wear have taken. Desilting a pond, tank or stream barrier restores the silt depth over the water-spread area; the water-spread area is that of the CoRE Stack waterbody whose bounds hold the work's location, or the type's footprint when none does. The silt depth for each class on the form comes from SEFT's own data: in the ATECF desilting registry used for the desilting impact assessment (Singh et al., 2026), the volume desilted divided by the water-spread area has a 25th percentile of 0.05 m, a median of 0.18 m and a 75th percentile of 0.72 m over 1,093 records; Low, Moderate and High are set to 0.05, 0.2 and 0.7 m. Desilting a trench, pit or bund restores 25%, 50% or 75% of its design volume. Any other repair (breach, cracks, spillway, inlet or outlet, lining, erosion) restores 25% of the design storage or treated area; for comparison, manual desilting of a Rajasthan check dam raised its recharge by 84% over the year before, against 13% at untreated ones (Dashora et al., 2019). The restored part follows the family rules as a share of the design and decays like a new work.

### 3.4 Over time

Structures lose function to silting and wear. Each family has a half-life: 10 years for stream barriers and ponds, 5 for trenches and bunds, 4 for pits and shafts, 20 for dykes and 15 for wells; a structure's outputs in year *t* after completion are its first-year outputs × 0.5^(*t*/half-life). The half-lives are SEFT assumptions: field studies report that rainwater-harvesting structures silt up and lose function when maintenance stops after projects end (Glendenning et al., 2012; Alam et al., 2022), but none gives a rate that fits every structure.

### 3.5 Plantations

Saplings are split evenly across the species selected; the form gives no count per species, and the typical wadi model plants two or three fruit species together (BAIF Development Research Foundation, n.d.). A share of 0.6 survives; tree-planting programmes in India often establish far fewer trees (Coleman et al., 2021). Each species has a planting density, a mean sequestration rate per tree over its first *t*ₘ years, and *t*ₘ. The carbon held by a surviving tree *t* years after planting follows a Chapman-Richards curve (Richards, 1959; Pienaar & Turnbull, 1973):

stock(*t*) = *S*ₘₐₓ (1 − e^(−*kt*))^*c*, with *c* = 3, *k* = −ln(1 − 0.9^(1/*c*)) / *t*ₘ and *S*ₘₐₓ = rate × *t*ₘ / 0.9,

so that the stock reaches 90% of its asymptote at *t*ₘ, and sequestration in year *t* is stock(*t*+1) − stock(*t*). The soil, water and habitat services of a plantation as its canopy closes are described in Section 3.11. The rates for mango and guava come from fruit-based systems in the semi-arid Vindhyan region: a twelve-year-old mango agri-horticulture system at 10 × 10 m held 13.0 t C/ha in its vegetation, about 130 kg C per tree (11 kg C per tree per year); a seven-year-old guava orchard at 6 × 6 m sequestered 2.11 t C/ha/yr, about 7.5 kg C per tree (Singh et al., 2024). With these, the curve reproduces the mango stock at twelve years (132 kg C per tree). For the other species the per-hectare rate is a SEFT pick within the range reported for the tree component of Indian agroforestry (0.25–19 t C/ha/yr; Dhyani et al., 2016), divided by its planting density. Carbon is converted to CO₂ by 44/12 (IPCC, 2006). No fruit or timber income is projected yet.

### 3.6 Forests and commons

A forest patch carries the activities its community plans, each with an area. The activities overlap on the same land: the patch area is the largest of them, and each part of the patch is credited once, at the strongest activity that covers it. Active restoration (ANR, native planting, bamboo management, habitat improvement, invasive removal) recovers at the full growth rate, protection alone (fire, cutting, patrolling, fencing, sacred groves) at half and managed use (NTFP and grazing management inside a forest) at a quarter; these recovery factors are SEFT assumptions. A patch whose only area-based activity is grazing management is a grazing commons, treated in its own way below.

**Forest type, reference stock and growth.** The forest type comes from the micro-watershed's rainfall, unless the form names one: thorn below 750 mm, dry deciduous to 1,300 mm, moist deciduous to 2,500 mm, semi-evergreen above (bands after Champion & Seth, 1968, simplified). Each type takes its reference above-ground biomass and Tier 1 net growth from the IPCC guidelines for continental Asia (IPCC, 2006, Vol. 4, Tables 4.7 and 4.12): 60 and 1.0 t dry matter per hectare (per year for growth) for thorn forest (tropical shrubland), 130 and 2.4 for dry deciduous, 180 and 5.0 for moist deciduous and 280 and 7.0 for semi-evergreen and evergreen forest (tropical rain forest). Below-ground biomass follows with the root-to-shoot ratios of Table 4.4 (0.56 below 20 t/ha and 0.28 above for dry forest; 0.37 below 125 t/ha and 0.24 above for moist forest), and carbon is 0.47 of dry matter. India's own inventory gives lower stocks: very dense dry deciduous forest holds 35.8 t C/ha above ground (ISFR 2023, Table 6.4), about half the IPCC figure, so the reference stocks are upper bounds and a degraded landscape will stay below them for decades.

**Starting condition from the CoRE Stack land cover.** The starting stock is a share of the reference stock: the patch's condition. The form can give it (dense 0.90, moderately dense 0.56, open 0.25, scrub 0.10, barren 0.02). The moderately dense and open shares come from the Forest Survey of India's strata, where moderately dense and open forest hold 0.56 and 0.25 of the above-ground carbon per hectare of very dense forest of the same type (ISFR 2019, tropical moist deciduous forest of the Andaman and Nicobar Islands). Where the form says nothing, the condition comes from the CoRE Stack land cover of the micro-watershed: its shares of tree/forest, shrub/scrub and barren land weight the conditions 0.40 (the CoRE Stack tree/forest class spans open to dense canopy, so the midpoint of open and moderately dense), 0.10 and 0.02. A grazing commons is weighted over shrub/scrub and barren only. The patch's own location is not yet intersected with the land cover; the micro-watershed's mix stands for it.

Where the CoRE Stack canopy layers cover the micro-watershed, the condition of its tree/forest land comes from them instead of the fixed 0.40. These layers classify each 25 m tree pixel each year as low or high canopy cover density, and its trees as short, medium or tall, against the medians of GEDI samples in its agro-climatic zone (Goyal et al., 2024, Figure 3: in the Eastern Plateau and Hills, for example, 60% canopy density and 12, 17 and 24 m for the median, 75th-percentile and maximum heights). SEFT takes the low class at the middle of 10% (the lowest canopy of forest cover) and the zone's median, and the high class at the middle of the median and 100%, and maps cover to condition through the ISFR density classes (open forest at 25% cover, 0.25; moderately dense at 55%, 0.56; very dense at 85%, 0.90). Height adjusts it around a typical stand: short trees count as the zone's median-height threshold over its 75th-percentile threshold (12/17 = 0.71 in the Eastern Plateau), medium-height trees as 1 and tall trees as the maximum over the 75th-percentile threshold (24/17 = 1.41). The condition is the cover condition weighted by the high-density share, times the height factor weighted by the shares of short, medium and tall trees, at most 1, in the latest year. In Godda's micro-watershed 12_318701 almost all tree pixels are low-density and short, so its tree/forest land starts at 0.25 rather than 0.40. Zones 12-15 (West Coast, Gujarat, Western Dry, Islands) have no canopy models, and the fixed value is used there. The micro-watershed's zone is its district's, or else its state's, after the Planning Commission's agro-climatic regions (a SEFT assignment, approximate where districts straddle two zones).

**Carbon.** Each part of the patch grows at the type's rate times its recovery factor until it reaches the reference stock; the sequestration of a year is the change in above-ground stock × (1 + root-to-shoot) × 0.47 × 44/12. Restoring open dry deciduous forest sequesters about 5.3 t CO₂ per hectare per year and protecting it about 2.6 (the KPI calculator's flat rate was 4); restoring scrub starts at 6.5 while the stock is below 20 t/ha. A field study of assisted natural regeneration in dry forest found 5.6 t C/ha stored, 20.7 t CO₂ (Trees, Forests and People, 2024). Soil carbon under restored forest, the largest pool in India's forests (56%, ISFR 2021), is not projected.

**Fire.** The CoRE Stack fire layer gives active-fire detections per year; each is taken to stand for 25 ha burnt (between a VIIRS and a MODIS pixel), so the burnt share of the patch is detections per 100 km² × 25 ÷ 10,000. Fire management on the area the form gives avoids half of the expected burning, at 17.56 t of biomass burnt per hectare (Kumaun, 2024). The avoided emissions are gross, because litter that burns also regrows, and are reported apart from sequestration.

**Grazing commons.** Improved grazing raises soil carbon by 0.28 t C/ha per year (Conant et al., 2017; 0.2–0.5 at moderate use, FAO, 2021). Forage under open grazing depends on rainfall: 0.63 t dry matter/ha below 500 mm (0.36–0.9 in arid Rajasthan), 2.37 between 500 and 1,000 mm (continuous grazing at IGFRI Jhansi, Mahanta et al., 2012) and 3.3 above (the low end of Western Ghats grasslands, Lele & Hegde, 1997). Rotational or deferred grazing multiplies it by 1.23 (2,910 against 2,365 kg/ha at IGFRI), and closure with cut-and-carry by 2.5 (2–3 times in arid Rajasthan). The extra forage is valued at ₹5 per kg of dry matter, the low end of 2024 mandi prices for dry fodder (₹4.2–9.6).

**NTFP.** NTFP management is valued product by product at the Ministry of Tribal Affairs' minimum support prices (mahua seed ₹29, tamarind ₹36, sal seed ₹20, sal leaves ₹35, karanj ₹22, honey ₹225 per kg) and state collection rates for tendu (₹4,000–5,500 per standard bag). Quantities come from the form or, for products with a per-tree yield, from trees per hectare × yield × the NTFP area: mahua flowers 77.5 kg and seed 12.5 kg per tree (Kumar et al., 2018), tamarind 75 kg (50–100). Mahua flowers are priced at ₹35, the state support price in the World Bank case where collectives obtained ₹55–60, 64% more; since that was organised collectives with one product in a good year, collective marketing adds about half of it, 30%, to every product. The income gain is the starting value × ((1 + premium) × the growth of the patch's stock, at most twofold) − the starting value. Without products, the KPI calculator's ₹15,000 per hectare is used. Women make up 60–80% of NTFP collectors (Mongabay, 2026), so 70% of NTFP income is credited to women; the report states this as an attribution.

**Soil, silt and storm runoff.** Soil loss falls with condition, linearly from barren land (16.35 t/ha per year, the national average of Dhruvanarayana & Ram Babu, 1983, taken as a floor) through scrub (3.37) to forest (1.07; Malaprabha sub-basin). Rotational grazing avoids 30% of a commons' soil loss and closure 60% (SEFT assumptions). Thirty percent of the soil kept in place would have reached drains and ponds, at 1.4 t per m³: the silt kept out of waterbodies, which links forests to the desilting works of Section 3.3. Storm runoff uses TR-55 curve numbers for soil group B (USDA, 1986): woods fall from 66 (poor) through 60 (fair) to 55 (good) as condition rises, from brush (67) and bare soil (86) below; a commons moves from poor pasture (79) to fair (69) under rotation or good (61) under closure. Daily rain on a wet day is taken as exponential with the micro-watershed's mean, and runoff is summed over the wet days. The runoff reduced is not counted as recharge: forest soils take in water about three times faster than cropland (20 against 7 mm/h in the Central Indian Highlands), but trees also use more water, and evidence that forests raise dry-season flows is rare.

**Condition-weighted hectares.** The patch area × the rise in condition is a habitat and biodiversity proxy.

**Money value of ecosystem services.** A separate range, never added to income: carbon (sequestered and fire emissions avoided, plantations included) at the $7–24 per tonne of nature-based carbon credits in 2025; silt kept out at ₹50–150 per m³ of desilting (SEFT assumption until MGNREGA or ATECF costs are used); forage at ₹4.2–9.6 per kg; and other regulating and cultural services by benefit transfer at $204–2,296 per condition-weighted hectare per year (Ninan & Kontoleon, 2016), at ₹88 per dollar. The range overlaps with the income figures by design and is for comparison only.

Households are the form's estimated number of beneficiary households, otherwise 5 per hectare (KPI calculator). Forest works are common-pool benefits.

**From the forms' answers.** The forest forms give no condition, forest type, product quantities or grazing system, and an area only as a class, so SEFT infers them from what the forms do ask (Table 2a). Each inferred input is listed with the patch's results, and anything the community states directly takes precedence. The quantities a household collects come from 200 collectors in three districts of Chhattisgarh (Churpal et al., 2021). What a hectare yields comes from a three-year survey of Jharkhand's forests (Jharkhand Biodiversity Board), and for sal leaves from Odisha's limit of two quintals a hectare of well-stocked forest (ODI, 2003). The smaller of the two counts, so a fixed patch shared by a larger settlement gives each household less. The survey measured forests in ordinary condition, so the per-hectare yield is scaled by the patch's starting condition over the moderate class (0.56): a degraded patch at 0.2 yields about 36% of it, and the yield rises as the patch recovers, like its carbon. The survey's forests are Jharkhand's sal-mahua belt, so outside dry and moist deciduous forest the yields are halved, and where the forest type is not one a species grows in there is no per-hectare limit at all. The survey's "mahua" is applied to the flowers; mahua seed is taken at the household survey's seed-to-flower ratio (101 to 278 kg), 249 kg a hectare. The 200 kg of sal leaves is Odisha's harvest limit, not a measured yield, and is treated as an upper bound in the same way. Honey, lac, kusum, mushrooms and medicinal plants have neither figure and are valued only when a quantity is given. The fodder need caps the extra forage, so that a large commons beside a small herd is not credited with fodder nobody uses.

*Table 2a. Forest inputs inferred from the Commons Connect forms.*

| Input | From | Rule |
|---|---|---|
| Area | Area class | 5, 30, 75 or 150 ha; 30 ha when not known |
| Activities and areas | Activities demanded; degraded areas | Each activity covers the whole patch; restoration activities half of it where degraded areas are reported |
| Forest type | Rainfall, agro-climatic zone, NTFPs named | The rainfall band (thorn forest in the Western Dry zone), moved to the nearest type in which every NTFP named grows: tamarind thorn or dry deciduous; sal dry or moist deciduous or semi-evergreen; mahua, harra, baheda, amla, chironji and kusum dry or moist deciduous |
| Condition | Degraded areas, problems, reasons for degradation, land use, rules | The micro-watershed's estimate × 0.8 if degraded, less 0.05 for each distinct driver named (at most 0.2), × 1.1 if protected, conserved or sacred, × 1.05 with community rules |
| Fire | Problems, reasons for degradation, the landscape form's fire frequency | The CoRE Stack burnt share, at least 5% a year where fire is named or frequent |
| Grazing | Land use; settlement livestock | Closure with cut-and-carry on a protected or sacred patch, else rotation; extra forage at most half the fodder need of the settlements' livestock (tropical livestock units × 2.28 t dry matter a year) |
| NTFP | Three most important NTFPs; households depending on the patch, else the matched settlement's households | Households × the quantity a household collects a year (mahua flower 278 kg, sal seed 262, tamarind 114, mahua seed 101, tendu leaves 101, baheda 64, harra 44, amla 25, chironji 22), at most the patch's area × what a hectare yields (sal seed 532 kg, mahua flower 685, mahua seed 249, tamarind 388, karanj 77, chironji 22; sal leaves 200) × the patch's condition ÷ 0.56, halved outside dry and moist deciduous forest, at support prices |
| Collective marketing | Who raises the demand; rights; management | An FPC, SHG, forest user group or CFR committee raises the demand, CFR rights are recognised, or a CFR Management Committee manages the patch |
| Households | Estimated beneficiaries; households depending on the patch; the matched settlement | The first given |

The weights on condition are SEFT assumptions, set so that a patch reported degraded by fire, cutting and grazing starts about 30% below the micro-watershed's estimate.

### 3.7 Livelihoods

The livelihood form records no herd sizes, yields or pond areas. A livestock demand is for supporting works such as cattle, goat and poultry shelters, for one household if individual and 4.5 households (a group of 4-5) if a community demand with no cluster size. An agricultural household earns ₹1,582 a month, ₹18,984 a year, net from farming of animals (NSS 77th round, 2019). Shelters cut the deaths of young animals: up to 40% of goat kids and 20% of adult goats die each year, and goat-rearing projects with MGNREGA sheds report kid mortality under 5% (GIZ toolkit). SEFT credits a shelter with a tenth of the household's livestock income, ₹1,898 a year; the tenth is an assumption.

Kitchen gardens (Didi Badi, Poshan Vatika) are for the household's own table, so they are measured in vegetables and in the share of the household's need they meet, not in rupees. The gardens grow seasonal vegetables (leafy greens, tomato, brinjal, okra, chilli, beans, gourds, root crops) and a few fruit trees such as papaya, drumstick, guava and lemon. KVK households in Karnataka produced 465-575 kg of vegetables a year over three seasons, and an ICAR-IIFSR year-round model gave 569 kg from 62 m²; Those gardens are irrigated through three seasons; rainfed gardens grow one or two, so SEFT takes 300 kg a household garden, less where the area given is smaller (9.2 kg a m²). The need is 400 g of vegetables a person a day (ICMR-NIN, 2024) for a household of five, 730 kg a year, so one garden meets about 41% of it. The fruit is not counted.

Fish is valued from the volume the community gives, not from pond area and yields. The livelihood form's fisheries demand is either "promotion of fisheries in seasonal water bodies on public land" or "storage facilities"; for promotion, SEFT has asked for a field with the fish expected a year (kg). The waterbody form already asks whether a waterbody is fished now and by whom; for one that is fished, SEFT has asked for a field with the fish it gives a year. Until these are answered, a group of 4-5 households on a village pond is taken to raise 1,000 kg a year: a women's self-help group in Mayurbhanj, Odisha harvested about 10 quintals from its village pond, and self-help groups in Chhattisgarh's village ponds produce about 23 quintals a hectare. An individual demand gets one household's share, 222 kg. Income is the kilograms a year × ₹120 per kg × 0.6, the share left after seed, feed, nets and the pond lease (the Mayurbhanj group made ₹75,000 net from about 10 quintals). The demand's fish is a new benefit of the plan. A waterbody's fish is a benefit that is already there: it counts towards the equity index of the existing works and is never credited to a new work on that waterbody. A demand for storage facilities is counted as an activity. The fish is also set against the households' protein need, as if eaten at home: carp is 61% edible (dressing yield of rohu; IJAR B-5806) and its flesh 17.9% protein (Shingadia et al., 2020), against about 46 g of protein a person a day (ICMR-NIN 2020: 0.83 g per kg of body weight, 54 g for the reference man and 45.7 g for the reference woman) for a household of five. A group's 1,000 kg gives 109 kg of protein, 29% of the need of 4.5 households.

### 3.8 Households and income

A work's households are the form's number of beneficiary households where given (a requested field), otherwise 1 for an individual demand, otherwise drought-protected hectares × 1 household per hectare (the KPI calculator's 2.5 acres per household). Income follows the KPI calculator: recharge ÷ 0.4 m brings that many hectares under a rabi crop at a base income of ₹10,000 per acre, and drought-protected area earns 25% of the base income, with 2.5 acres to the hectare (CoRE Stack / ACT4D, 2026). The calculator credits both the water and the protected area; the same water may serve both, so the income figure is an upper reading.

### 3.9 Village totals and the runoff cap

Village totals are the sums of the works' outputs, for the first year, each year and the horizon (10 years by default), with each work's series starting in its own completion year.

Rainwater harvesting can raise recharge locally at the expense of users and streams downstream (Glendenning et al., 2012), and recharge plans in India are built on surplus runoff only (Central Ground Water Board, 2020). For each micro-watershed, the module adds the storage of existing structures (surface-water share × MWS area × 1 m × fillings) to the runoff the planned works capture (storage × fillings for barriers and ponds, storage × events for pits, recharge for trenches, bunds and dykes) and compares the total with the MWS's annual runoff. Above 50% in hard-rock aquifers or 70% in alluvium, a programme choice made with the CoRE Stack team, it reports a warning. It never scales the results.

### 3.10 Equity

Households by caste come from the settlement form. A work's benefits are split across caste groups by the household shares of its settlement; a work whose typed settlement matches no settlement by name (case and punctuation ignored, similarity 0.8 or more) and lies within 2 km of none is split equally over all settlements of the plan. For each group *g*,

*R*_g = (share of benefits to *g*) ÷ (share of households in *g*),

over all settlements of the plan, so that a plan serving only some hamlets is not read as fair. The **equity index** is Σ *w*_g · min(*R*_g, 1) / Σ *w*_g, from 0 to 1: 1 when every group gets at least its share. Capping each ratio at 1 stops a group that gets more than its share from hiding one that gets less. The priority weights *w*_g are 1 by default and adjustable in the call. The index is computed twice: on **demands**, each work counting once (the share of demands over the share of households), and on **benefits**, each work counting by its projected income over the horizon.

Landless households cannot benefit from protective irrigation on land they do not farm. The module therefore splits benefits by kind. Land-based benefits (stream barriers, farm ponds, bunds, in-field pits, wells, canals, plantations, and individual demands for these) go to the landed households of the settlement; common-pool benefits (trenches, pits and shafts, dykes, community ponds, large waterbodies and forest patches) and livelihood demands (livestock, fisheries and kitchen gardens, individual or community) go to all households. Livelihood demands need no farmland, and livestock and fishing are among the main livelihoods of landless households, so they are not treated as land-based. The settlement form's number of farmers with no land is taken as the number of landless households, and the landless are assumed to be spread across castes like their settlement, so the caste split is the same for both kinds while the landless share differs. Studies of community check dams find their benefits uneven across farmers (Alam et al., 2022). The module reports the landless representation and the landless-plus-marginal share of benefits beside the index, and the share of individual demands whose beneficiary is a woman.

### 3.11 Ecosystem services of water, soil and plantation works

Forests and commons are not the only works with ecosystem services. Four more are projected, each in its own units, with money values joining the ecosystem-services range (Table 2b). Three rules hold throughout. A benefit is counted once: recharge already becomes income, so it gets no second money value as a groundwater service, and the storm runoff a check dam holds is the water it recharges, reported in no other way. Money is put only on what has a defensible price: desilting cost for silt, fertiliser prices for nutrients, credit prices for carbon. And the costs of new open water are stated.

**Trenches and bunds.** Besides the water they hold, they cut soil loss on the land they treat. Soil loss avoided in a year = area treated × the soil loss before × (1 − *P*) × the half-life decay of the in-situ family, where *P* is the USLE support-practice factor, the ratio of soil loss with the practice to soil loss with up-and-down tillage. Bunds treat sloping farmland, taken at India's average soil loss of 16.35 t/ha a year (Dhruvanarayana & Ram Babu, 1983), with *P* = 0.28, measured for maize on plots bunded 67 m apart (Agnihotri et al.). Trenches are dug on uplands: the soil loss before is the micro-watershed's scrub and barren land, weighted by their shares in the CoRE Stack land cover (3.37 and 16.35 t/ha), with *P* = 0.30, the factor of hillside ditches over ten years of plots on 30% slopes (Tangtham & Korporn, 1998). Land treatment in the Eastern Ghats cut soil loss by 82% (Sudhishri & Dass, 2012), a *P* of about 0.2, so these factors are conservative. As for forests, 30% of the soil kept in place would have reached drains and ponds, at 1.4 t per m³, and that silt is valued at ₹50–150 per m³, what desilting it later would cost. Drainage channels are drains, not treatment, and get none of this.

**Desilting.** Farmers cart tank silt to their fields as manure. Silt from 21 tanks in Medak district held on average 720 mg N, 320 mg P and 310 mg K per kg (Padmaja et al., ICRISAT), and the benefit-cost ratio of desilting with the silt applied to fields was 0.65–5.38. Most of the phosphorus is not available to crops: available P was 5–35 mg per kg in the tanks CRIDA studied, while available N (328–748) and K (271–522) were close to the totals. SEFT takes 80% of the silt removed to reach fields (an assumption: some goes into bunds and roads), at 1.4 t per m³, and values each nutrient at the fertiliser it replaces, once, in the year of desilting. Low: urea at its farm price (₹242 a 45 kg bag, ₹11.7 a kg N), DAP at ₹1,350 a 50 kg bag less its nitrogen (₹124 a kg P) and MOP at ₹1,711 a 50 kg bag (₹68.7 a kg K), on plant-available phosphorus (20 mg per kg). High: the farm prices plus the nutrient-based subsidy of rabi 2025-26 (N ₹43.02, P₂O₅ ₹47.96, K₂O ₹2.38 a kg), closer to the cost to the economy, on total phosphorus. A cubic metre of silt is then worth ₹36–153, about what removing it costs. SEFT has asked for a question on the maintenance forms' desilting demands: will the silt be spread on farm fields, and what share of it; the answer replaces the 80%, and a no credits no nutrients.

**New ponds and tanks.** They add open water that birds, amphibians and aquatic life use. Their water-spread area (length × width) is weighted by the share of the year it holds water, 0.38 (monitored farm ponds held water about 140 days a season; CGIAR), and fades with the storage half-life: a wetland habitat proxy in hectares, with no money value, since benefit-transfer values for wetlands span orders of magnitude. New open water also has costs that are not quantified: water lost to evaporation, often comparable to what a pond recharges in the hot months, and methane, which small ponds emit out of proportion to their area (Holgerson & Raymond, 2016). The atlas states them beside every plan with new ponds, check dams or percolation tanks.

**Plantations.** As the canopy closes, a plantation also cuts soil loss and storm runoff and adds habitat, by the forest rules of Section 3.6: its condition rises from that of the land it is planted on (the scrub and barren mix of the micro-watershed) to 0.40, the forest point of the soil-loss curve (a SEFT assumption), in step with each species' maturity (the share of *t*ₘ elapsed). Soil kept in place is valued at desilting cost; habitat is reported in condition-weighted hectares only, since the benefit transfer used for forests does not fit an orchard.

*Table 2b. The money range of ecosystem services, by part.*

| Part | Works | Low | High |
|---|---|---|---|
| Carbon | Plantations, forests, commons (sequestration and fire emissions avoided) | US$7 a t CO₂ | US$24 a t CO₂ |
| Silt kept out of waterbodies | Forests, commons, plantations, trenches, bunds | ₹50 a m³ | ₹150 a m³ |
| Nutrients in desilted silt | Desilting | farm prices, available P | farm prices plus subsidy, total P |
| Extra forage | Grazing commons | ₹4.2 a kg dry matter | ₹9.6 a kg dry matter |
| Other forest services | Forests (condition-weighted hectares) | US$204 a ha a year | US$2,296 a ha a year |

The atlas shows the parts separately, each with a short explanation on hover of how it is computed, and so the plan's headline numbers (recharge, drought-protected area, households, income, carbon, vegetables, fish protein, trees). The explanations are kept with the rules, in `knowledge/impact/projection.json` (`explain`).

## 4 Worked example

`examples/projection/godda_plan.json` places 18 illustrative works in micro-watershed 12_318701 (Basantrai, Godda, Jharkhand): new check dam, contour trenches, contour bunds, recharge pits, two farm ponds, a well and six 5% pits; desilting of two village ponds and a spillway repair on a check dam; two plantations; a diversion drain; a forest patch with ANR, fire protection and NTFP management and a grazing-land patch; a kitchen-garden cluster and a fisheries demand. Three settlements are given. The MWS has a mean rainfall of 998 mm (1.5 fillings a year), runoff of 165 mm, an alluvial aquifer and plain terrain. `notebooks/07_impact_projection.ipynb` runs this plan and several others.

*Table 3. First-year outputs of the example works (ten-year carbon for plantations and forests).*

| Work | Type | Storage (m³) | Recharge (m³/yr) | Protected (ha) | Households | Income (₹/yr) | Carbon (t CO₂, 10 yr) |
|---|---|---|---|---|---|---|---|
| NR-1 | Check dam (40 × 3 × 5 ft) | 1,888 | 1,133 | 0.79 | 0.8 | 12,035 | – |
| NR-2 | CCT (1,500 ft): keeps 1.2 t of soil a year in place on 0.46 ha of upland | 170 | 612 | – | – | 3,823 | – |
| NR-3 | Contour bunds (2,500 ft): keeps 26.9 t of soil a year in place on 2.29 ha of farmland | – | 1,882 | 2.29 | 2.3 | 26,049 | – |
| NR-4 | Recharge pits (10) | 61 | 196 | – | – | 1,223 | – |
| NI-1, NI-2 | Farm ponds | 153, 272 | 8, 15 | 0.09, 0.16 | 1, 1 | 626, 1,113 | – |
| NI-3 | Well | – | 0 | 1.00 | 1 | 6,250 | – |
| NI-4 | 5% pits (6) | 191 | 612 | 0.25 | 1 | 5,391 | – |
| M-1 | Desilting, village pond 2.15 ha, High silt: 12,040 m³ of silt to fields, 12.1 t N, 5.4 t P, 5.2 t K | 15,050 restored | 1,037 | 9.03 | 9.0 | 62,918 | – |
| M-2 | Desilting and embankment repair, 1.53 ha, Moderate: 2,448 m³ of silt to fields | 3,060 restored | 211 | 1.84 | 1.8 | 12,793 | – |
| M-3 | Check dam spillway repair | 25% of 2,360 | 354 | 0.25 | 0.3 | 3,761 | – |
| P-1 | Mango and guava orchard (120 saplings) | – | – | – | 1 | – | 24.5 |
| P-2 | Teak, bamboo and neem block (600 saplings) | – | – | – | – | – | 60.7 |
| X-1 | Diversion drain | not quantified | | | | | |
| F-1 | Forest patch: ANR 18 ha, fire protection 25 ha, NTFP 10 ha (mahua flowers, 300 kg sal seed, collective marketing) | 25 ha, dry deciduous, condition 0.22 → 0.38 | – | – | 70 (form) | 45,231 | 1,138 |
| F-2 | Grazing management, 8 ha, rotational (from 2027) | 8 ha commons, condition 0.10 | – | – | 40 | 21,804 (4.4 t forage) | 82 |
| L-1 | Kitchen-garden cluster (0.5 acre, 15 members): 4,500 kg of vegetables a year, 41% of the 15 households' vegetable need | – | – | – | 15 | – | – |
| L-2 | Fisheries demand, individual (Dumaria), no fish a year given: one household's share of a group's 1,000 kg, 222 kg, net of costs; 24 kg of protein, 29% of the household's need | – | – | – | 1 | 16,000 | – |

The village plan projects 5,637 m³ of increased recharge and 13.7 ha of drought protection in its first year (39,432 m³ over ten years), 33 ha of forest and commons under protection, 145 households, and ₹1.8 lakh of income in the first year (₹22.5 lakh over ten years, ₹9.4 lakh of it NTFP, ₹2.0 lakh fodder and ₹1.6 lakh fish), and 4,500 kg of kitchen-garden vegetables a year. Carbon reaches 1,295 t CO₂ over the ten calendar years 2026–2035, most of it from the forest patch; the village totals count only the years of works that start in 2027 that fall inside that window. The forest patch starts at a condition of 0.22 (the micro-watershed is 10% tree/forest and 2% shrub/scrub in the CoRE Stack land cover, and its tree pixels are almost all low-density and short, so its tree/forest land counts at 0.25) and reaches 0.38 after ten years; the grazing commons starts at 0.10. Together they keep 248 t of soil in place (53 m³ of silt out of waterbodies) and reduce storm runoff by 20,857 m³ over ten years, most of it on the commons; there are no fire detections in this micro-watershed, so no fire emissions are avoided. With the bunds, trenches and the two plantations as their canopies close, the plan keeps 435 t of soil in place (93 m³ of silt) and reduces storm runoff by 21,068 m³. The two desiltings return 27.4 t of nitrogen, phosphorus and potassium to fields. The money value of the ecosystem services is ₹20.1 lakh to ₹1.03 crore over ten years, a separate range: carbon ₹8.0–27.3 lakh, nutrients in desilted silt ₹6.5–27.7 lakh, other forest services ₹3.9–44.1 lakh, forage ₹1.6–3.8 lakh and silt kept out of waterbodies ₹4,700–14,000. The two farm ponds add 0.009 ha of wetland habitat. Women are credited with ₹6.6 lakh of the NTFP income (70%). The existing structures of the MWS already hold about 8% of its annual runoff and the plan adds 2%, well below the 70% cap for alluvium. On demands the equity index is 0.86: ST households (41% of households) raise 51% of the demands, while SC, OBC and General households are below their shares (0.91, 0.82 and 0.72). On benefits it is 0.78: the forest patch, whose income goes to Pahartola, an ST settlement, lifts the ST share of benefits to 58% and lowers the others' (SC 0.82, OBC 0.72, General 0.60). The landless (24% of households) receive 24% of the benefits (representation 1.01), the fish income counting towards them as a livelihood demand; landless and marginal households receive 70%. Four of the six individual demands are from women.

## 5 Constants

Every constant is in `knowledge/impact/projection.json` with its value, unit, basis, explanation and sources, and the atlas shows them on the Commons Connect view's Impact projection tab. The tables below give each one's basis (an official norm, a programme choice, a literature value, a figure from data, or a SEFT assumption), why it has that value, and the sources. Assumptions are the values to replace first with field evidence.

**Units**

| Constant | Value | Basis | Why | Source |
|---|---|---|---|---|
| Feet to metres (`ft_m`) | 0.3048 m per ft | Definition | Commons Connect asks dimensions in feet; every rule works in metres. | – |
| Acres to hectares (`acre_ha`) | 0.4047 ha per acre | Definition | Areas on the forms (acres) are converted with the exact factor. | – |
| Acres in a hectare (KPI calculator) (`acres_per_ha`) | 2.5 acres per ha | Programme choice | The stewardship KPI calculator rounds 1 ha to 2.5 acres (exactly 2.471). Kept so that income figures match the calculator. | KPI calculator |

**Recharge**

| Constant | Value | Basis | Why | Source |
|---|---|---|---|---|
| Recharge factor of water conservation structures (`wcs_recharge_factor`) | 0.4 share of gross storage | Official norm | GEC-2015: annual recharge from percolation tanks, check dams and nala bunds is gross storage (capacity × number of fillings) × 0.4, split equally between the monsoon and non-monsoon seasons. | GEC-2015; CGWB GEC-2015 guidelines |
| Seepage from tanks and ponds (`tank_seepage_m_day`) | 0.0014 m per day | Official norm | GEC-2015: recharge from tanks and ponds is 0.0014 m (1.4 mm) per day over the average water-spread area, for the days the water stands, where field studies are not available. | GEC-2015; CGWB GEC-2015 guidelines |
| Average water spread of a tank (`tank_spread_factor`) | 0.6 share of design water spread | Official norm | GEC-2015: the average water-spread area can be taken as 0.6 times the designed water-spread area. | CGWB GEC-2015 guidelines |
| Days with water in a pond: under 750 mm rainfall (`wet_days_arid`) | 90 days | SEFT assumption | Days a pond or tank holds water in a year, used with the GEC-2015 seepage rate. GEC-2015 says the days are to be obtained locally; these bands are a SEFT assumption. | CGWB GEC-2015 guidelines |
| Days with water in a pond: 750-1200 mm rainfall (`wet_days_semiarid`) | 120 days | SEFT assumption | As above. | CGWB GEC-2015 guidelines |
| Days with water in a pond: over 1200 mm rainfall (`wet_days_humid`) | 150 days | SEFT assumption | As above. | CGWB GEC-2015 guidelines |
| Fillings per year: under 750 mm rainfall (`fillings_arid`) | 1 fillings per year | SEFT assumption | How many times a structure fills in a year. GEC-2015 leaves the number to local data (it can be a fraction, or more than one). Farmer measurements at four check dams in hard-rock Rajasthan put recharge at 1.0 times their capacity in a dry year and 2.0 times in an average year; the bands are a SEFT assumption informed by that study. | CGWB GEC-2015 guidelines; Dashora et al. 2018 |
| Fillings per year: 750-1200 mm rainfall (`fillings_semiarid`) | 1.5 fillings per year | SEFT assumption | As above. | Dashora et al. 2018 |
| Fillings per year: over 1200 mm rainfall (`fillings_humid`) | 2 fillings per year | SEFT assumption | As above. | Dashora et al. 2018 |
| Recharge per filling of pits, shafts and injection wells (`subsurface_recharge_factor`) | 0.8 share of volume per event | SEFT assumption | Pits, soakage pits, recharge shafts and injection wells pass water straight to the sub-soil with little evaporation, so a higher share of each filling recharges than the 0.4 of open structures. SEFT assumption; the CGWB manual describes these structures but gives no factor. | CGWB 2007 |
| Runoff events that fill a trench or pit (`runoff_events`) | 4 events per year | SEFT assumption | Number of runoff events in a year that fill in-situ structures (trenches, pits, 5% and 30x40 pits). SEFT assumption. | – |
| Share of trench water that infiltrates (`trench_infiltration`) | 0.9 share | SEFT assumption | Trenches lose little to evaporation between events. SEFT assumption. | – |
| Share of field runoff that bunds hold back (`bund_runoff_capture`) | 0.5 share of runoff | SEFT assumption | Contour, graded, stone and farm bunds hold back part of the runoff from the treated field so that it soaks in. SEFT assumption. | – |
| Stream reach held by a sub-surface dyke (`dyke_reach_m`) | 200 m | SEFT assumption | Length of stream bed upstream of a sub-surface dyke whose sand and gravel hold the extra groundwater. SEFT assumption. | CGWB 2007 |
| Specific yield of stream-bed sand and gravel (`dyke_specific_yield`) | 0.15 share | SEFT assumption | Drainable porosity of the stream-bed sediments behind a dyke. SEFT assumption within the range the CGWB manual gives for sands and gravels. | CGWB 2007 |
| Seepage from an unlined canal (`canal_seepage_m_day`) | 0.175 m per day | Official norm | GEC-2015: 17.5 ham a day per million m2 of wetted area for unlined canals in normal soils with some clay and sand (15-20); 27.5 in sandy soils. | GEC-2015 |
| Canal seepage in hard rock (`canal_hardrock_share`) | 0.2 share of the unlined rate | Official norm | GEC: lined canals and canals in hard-rock areas seep 20% of the unlined rate. | GEC-2015 |
| Days a canal runs (`canal_days`) | 60 days a year | SEFT assumption | A village field canal gets water in turns through part of the rabi season: 60 days. SEFT assumption, kept low because a short field canal depends on its source. | – |
| Strip a canal irrigates (`canal_buffer_m`) | 100 m on each side | SEFT assumption | Fields within 100 m of the canal on either side are irrigated in rabi and protected in kharif. SEFT assumption, kept narrow because the form records neither the canal's source nor its discharge. | – |

**Geometry**

| Constant | Value | Basis | Why | Source |
|---|---|---|---|---|
| Water held behind a stream barrier (`wedge_factor`) | 0.3333 share | Definition | A barrier of height H on a bed of slope s holds a wedge about H/s long; the water is taken as length × H × (H/s) / 3. Geometry. | – |
| Storage of porous barriers (`porous_factor`) | 0.5 share | SEFT assumption | Loose boulder, rock-fill and gabion structures leak through; they are taken to hold half of a solid barrier of the same size. SEFT assumption. | – |
| Volume of a dug pond or tank (`pond_shape_factor`) | 0.6 share of L × W × D | SEFT assumption | Side slopes reduce the volume of a dug pond below length × width × depth. SEFT assumption (a pond with 1.5:1 side slopes and these proportions holds about 0.6 of the box). | – |
| Stream-bed slope: plains (`bed_slope_plain`) | 0.005 m per m | SEFT assumption | Used for the backwater of check dams, gully plugs and boulder structures, from the MWS terrain class. SEFT assumption. | – |
| Stream-bed slope: undulating (`bed_slope_undulating`) | 0.015 m per m | SEFT assumption | As above. | – |
| Stream-bed slope: hilly (`bed_slope_hilly`) | 0.03 m per m | SEFT assumption | As above. | – |
| Spacing of field bunds (`bund_spacing_m`) | 30 m | SEFT assumption | Distance between contour, graded, stone and farm bunds where the form gives no spacing or area treated. SEFT assumption; manuals set the vertical interval from slope and rainfall. | GSWMA 2011 |
| Spacing of trench lines (`trench_spacing_m`) | 10 m | SEFT assumption | Distance between lines of CCT, SCT, WAT and trench-cum-bund where the form gives none. SEFT assumption. | GSWMA 2011 |
| Area of a 30x40 plot (`plot_30_40_ha`) | 0.01115 ha | Definition | A 30 × 40 ft plot (111.5 m²), each with its own pit. | PRADAN INRM |
| Field served by a 5% pit (`five_pct_field_factor`) | 20 field area per pit area | Definition | The 5% model pit takes about 5% of the field it serves, so the field is 20 times the pit area. | PRADAN INRM |

**Use of water**

| Constant | Value | Basis | Why | Source |
|---|---|---|---|---|
| Water for protective irrigation (`protective_depth_m`) | 0.1 m | Literature | Two protective irrigations of 50 mm each in a kharif dry spell. Supplemental irrigation of 30-50 mm per application at critical stages is the usual practice for rainfed crops. | Oweis and Hachum 2006; Rao et al. 2010 |
| Pond water left for irrigation (`pond_usable_fraction`) | 0.6 share of storage | SEFT assumption | Share of a pond's storage still there for irrigation after evaporation and seepage. SEFT assumption. | Rao et al. 2010 |
| Recharge pumped for protective irrigation (`gw_use_fraction`) | 0.7 share of recharge | SEFT assumption | Share of the extra recharge that downstream wells pump back for protective irrigation. SEFT assumption. | – |
| Area a new well protects (`well_protect_ha`) | 1 ha | SEFT assumption | Area a new dug well gives protective irrigation to. SEFT assumption; the well's water benefit itself is not counted (see the statement on new wells and canals). | – |

**Maintenance**

| Constant | Value | Basis | Why | Source |
|---|---|---|---|---|
| Silt removed: Low (`silt_depth_low`) | 0.05 m | From data | Depth of silt removed over the water-spread area when the form says the silt is Low. 25th percentile of desilted volume ÷ water-spread area in the ATECF desilting registry (1,093 records over 0.05 ha). | Singh et al. 2026 |
| Silt removed: Moderate (`silt_depth_moderate`) | 0.2 m | From data | Median of the same ratio (0.18 m), rounded. | Singh et al. 2026 |
| Silt removed: High (`silt_depth_high`) | 0.7 m | From data | 75th percentile of the same ratio (0.72 m), rounded. | Singh et al. 2026 |
| Trench or pit volume restored: Low silt (`silt_fill_low`) | 0.25 share of design volume | SEFT assumption | Share of the design volume of a trench, pit or bund that desilting restores, by the silt class on the form. SEFT assumption. | – |
| Trench or pit volume restored: Moderate silt (`silt_fill_moderate`) | 0.5 share of design volume | SEFT assumption | As above. | – |
| Trench or pit volume restored: High silt (`silt_fill_high`) | 0.75 share of design volume | SEFT assumption | As above. | – |
| Function restored by a repair (`repair_fraction`) | 0.25 share of design function | SEFT assumption | A repair other than desilting (breach, cracks, spillway, inlet or outlet, lining, erosion) restores this share of the structure's design storage or treated area. SEFT assumption; manual desilting of a Rajasthan check dam raised its recharge by 84% over the year before, against 13% at untreated ones. | Dashora et al. 2019 |

**Timing**

| Constant | Value | Basis | Why | Source |
|---|---|---|---|---|
| Half-life: storage structures (`half_life_storage`) | 10 years | SEFT assumption | Years for a check dam, tank, pond or boulder structure to lose half its function to silting and wear without maintenance. SEFT assumption; field studies report rapid silting and neglect of maintenance once projects end. | Glendenning et al. 2012; Alam et al. 2022; Dashora et al. 2019 |
| Half-life: trenches and bunds (`half_life_insitu`) | 5 years | SEFT assumption | Trenches fill and bunds erode faster. SEFT assumption. | Glendenning et al. 2012 |
| Half-life: pits, shafts and injection wells (`half_life_subsurface`) | 4 years | SEFT assumption | Filters and pits clog with fine silt. SEFT assumption. | CGWB 2007 |
| Half-life: sub-surface dykes (`half_life_dyke`) | 20 years | SEFT assumption | A buried wall changes slowly. SEFT assumption. | – |
| Half-life: unlined canals (`half_life_canal`) | 10 years | SEFT assumption | An unlined field canal silts and breaches like a storage structure. SEFT assumption. | – |
| Half-life: wells (`half_life_access`) | 15 years | SEFT assumption | Wells keep giving access to water unless they dry or collapse. SEFT assumption. | – |
| Projection horizon (`horizon_years`) | 10 years | Programme choice | Years projected from the completion year when the call does not give one. | – |
| Shape of the growth curve (`growth_shape`) | 3 — | Literature | Exponent c of the Chapman-Richards curve (1 − e^(−k t))^c; c = 3 gives the usual sigmoid of tree growth. | Richards 1959; Pienaar and Turnbull 1973 |

**Runoff cap**

| Constant | Value | Basis | Why | Source |
|---|---|---|---|---|
| Runoff that structures may capture: hard rock (`runoff_cap_hard_rock`) | 0.5 share of MWS runoff | Programme choice | Above this share of a micro-watershed's annual runoff, the structures in it (existing and new) are flagged: downstream users and streams depend on the rest, and hard-rock aquifers have little room. Programme choice, set with the CoRE Stack team; reported as a warning, never used to scale results. | Glendenning et al. 2012; CGWB 2020 |
| Runoff that structures may capture: alluvium (`runoff_cap_alluvium`) | 0.7 share of MWS runoff | Programme choice | As above, for alluvial aquifers. | Glendenning et al. 2012; CGWB 2020 |
| Depth of existing water bodies (`existing_depth_m`) | 1 m | SEFT assumption | Mean depth used to turn the surface-water share of an MWS (CoRE Stack) into the storage of existing structures for the runoff cap. SEFT assumption. | CoRE Stack |

**Income and households**

| Constant | Value | Basis | Why | Source |
|---|---|---|---|---|
| Water for a rabi crop (`rabi_water_m`) | 0.4 m | Programme choice | KPI calculator: 400 mm of water per hectare for rabi cultivation; water saved or recharged brings this much area under a second crop. | KPI calculator |
| Base farm income (`income_per_acre`) | 10000 ₹ per acre per year | Programme choice | KPI calculator: base income of ₹10,000 per acre. | KPI calculator |
| Income gain from drought protection (`drought_income_gain`) | 0.25 share of base income | Programme choice | KPI calculator: drought protection raises beneficiary income by 25%. | KPI calculator |
| Households per protected hectare (`hh_per_protected_ha`) | 1 households per ha | Programme choice | KPI calculator: 2.5 acres (1 ha) per household. Used when the form gives no number of beneficiary households. | KPI calculator |

**Plantations**

| Constant | Value | Basis | Why | Source |
|---|---|---|---|---|
| Carbon to CO₂ (`c_to_co2`) | 3.667 t CO₂ per t C | Definition | Ratio of molecular weights. | IPCC 2006 |
| Sapling survival (`sapling_survival`) | 0.6 share | SEFT assumption | Share of planted saplings alive at maturity. SEFT assumption; large planting programmes in India often report far lower survival. | Coleman et al. 2021 |
| Spacing of boundary trees (`boundary_spacing_m`) | 3 m | SEFT assumption | One row of trees 3 m apart along a field boundary, used only to turn saplings into an area when the form gives none. SEFT assumption. | – |

**Forests and commons**

| Constant | Value | Basis | Why | Source |
|---|---|---|---|---|
| Carbon fraction of biomass (`c_fraction`) | 0.47 t C per t dry matter | Official norm | IPCC 2006 default carbon fraction of dry matter (Vol. 4, Table 4.3, used in its worked examples); tropical wood is 0.47-0.49. | IPCC 2006 |
| Starting stock: dense forest (`cond_dense`) | 0.9 share of reference stock | SEFT assumption | Above-ground stock of dense, closed forest as a share of the forest type's mature (reference) stock. SEFT assumption: near the reference. | – |
| Starting stock: moderately dense forest (`cond_moderate`) | 0.56 share of reference stock | From data | ISFR strata: moderately dense forest holds about 0.56 of the above-ground carbon per hectare of very dense forest of the same type (ISFR 2019, tropical moist deciduous, Andaman and Nicobar: 28.0 against 50.1 t C/ha). | ISFR 2019 strata (Andaman) |
| Starting stock: open forest (`cond_open`) | 0.25 share of reference stock | From data | ISFR strata: open forest (10-40% canopy) holds about 0.25 of the above-ground carbon per hectare of very dense forest of the same type (12.3 against 50.1 t C/ha). | ISFR 2019 strata (Andaman) |
| Starting stock: CoRE Stack tree/forest land cover (`cond_tree`) | 0.4 share of reference stock | SEFT assumption | The CoRE Stack land-cover class "tree/forest" spans open to dense canopy; the starting stock takes the midpoint of open and moderately dense forest. SEFT assumption until canopy density is read from the CoRE Stack canopy layers or the form. | – |
| Lowest canopy of a tree plot (`canopy_min_cover`) | 10 % canopy | Definition | Forest cover in India begins at 10% canopy density (ISFR definition); the low canopy-density class of an agro-climatic zone spans 10% to the zone's median. | ISFR 2021 |
| Starting stock: shrub/scrub land cover (`cond_scrub`) | 0.1 share of reference stock | SEFT assumption | Scrub (canopy below 10%, ISFR definition) holds little woody biomass. SEFT assumption. | – |
| Starting stock: barren land cover (`cond_barren`) | 0.02 share of reference stock | SEFT assumption | Barren land: almost no woody biomass. SEFT assumption. | – |
| Starting stock without land cover (`cond_default`) | 0.25 share of reference stock | SEFT assumption | Used when neither the form nor the CoRE Stack land cover of the micro-watershed gives the patch's condition: open forest. | – |
| Recovery under active restoration (`rec_restoration`) | 1 share of the growth rate | SEFT assumption | ANR, native planting, bamboo management, habitat improvement and invasive removal: the forest type's full Tier 1 growth rate. | IPCC 2006 |
| Recovery under protection only (`rec_protection`) | 0.5 share of the growth rate | SEFT assumption | Protection from fire, cutting and grazing, patrolling, fencing and sacred groves let the forest regenerate on its own: half the full growth rate. SEFT assumption. | – |
| Recovery under managed use (`rec_use`) | 0.25 share of the growth rate | SEFT assumption | Sustainable NTFP management and grazing management inside a forest patch: a quarter of the growth rate. SEFT assumption. | – |
| Area burnt per fire detection (`fire_ha_per_detection`) | 25 ha per detection | SEFT assumption | Converts the CoRE Stack fire layer (active-fire detections per year) into a burnt share of the micro-watershed. SEFT assumption between a VIIRS pixel (about 14 ha) and a MODIS pixel (about 100 ha). | – |
| Biomass burnt per hectare of fire (`fire_fuel_t_ha`) | 17.56 t dry matter per ha | Literature | Biomass burnt per hectare estimated for forest fires in Kumaun (2024). | Kumaun fire biomass (2024) |
| Fires avoided by fire management (`fire_prevention_effect`) | 0.5 share | SEFT assumption | Share of the expected burning that fire lines, watchers and community rules prevent. SEFT assumption. | – |
| Soil carbon gain under improved grazing (`grass_soc_tc_ha`) | 0.28 t C per ha per year | Literature | Improved grassland management could raise soil carbon by up to 0.28 Mg C per hectare per year (Conant et al. 2017); a wider review gives 0.2-0.5 t C at moderate use. | Conant et al. 2017; FAO RECSOIL compendium |
| Forage under open grazing, arid (<500 mm) (`forage_arid`) | 0.63 t dry matter per ha per year | Literature | Open grazing in arid Rajasthan: 0.36-0.9 t/ha; the mean of the two ends. | Arid pasture productivity (Indian Farming) |
| Forage under open grazing, semi-arid (500-1000 mm) (`forage_semiarid`) | 2.37 t dry matter per ha per year | Literature | Herbage mass under continuous grazing on semi-arid rangeland at IGFRI Jhansi: 2,365 kg DM/ha. | Mahanta et al. 2012 |
| Forage under open grazing, humid (>1000 mm) (`forage_humid`) | 3.3 t dry matter per ha per year | Literature | Peak herb-layer biomass of 3.3-5.9 t/ha on favourable sites of Western Ghats savanna-grasslands; the low end, for grazed commons. | Lele and Hegde 1997 |
| Forage under rotational or deferred grazing (`graze_rotational`) | 1.23 times open grazing | Literature | IGFRI: herbage mass of 2,910 kg DM/ha under deferred rotational grazing against 2,365 under continuous grazing. | Mahanta et al. 2012 |
| Forage under protection with cut-and-carry (`graze_protected`) | 2.5 times open grazing | Literature | Arid Rajasthan: protected pastures under cut-and-carry yielded 1.4-2.9 t/ha against 0.36-0.9 under open grazing; improved pastures 2-3 times natural grazing land. The middle of 2-3. | Arid pasture productivity (Indian Farming) |
| Value of dry fodder (`fodder_price`) | 5 ₹ per kg dry matter | SEFT assumption | Dry fodder in mandis: about ₹4.2-9.6 per kg in 2024, by season; SEFT takes ₹5 for village commons (low end, farm-gate). Range in valuation: fodder_price_low to fodder_price_high. | Dry fodder mandi prices 2024 |
| Price gain from collective marketing of NTFP (`ntfp_premium_collective`) | 0.3 share of the base price | SEFT assumption | Collectives of mahua collectors negotiated ₹55-60 per kg against the state's ₹35 support price (World Bank, 2022), 64% more; that was organised collectives with one product in a good year, so SEFT credits about half, 30%, to every product. SEFT assumption. | World Bank 2022, mahua |
| Most NTFP yield can grow with recovery (`ntfp_stock_cap`) | 2 times the starting yield | SEFT assumption | NTFP yield grows with the patch's woody stock, up to this multiple of the starting yield. SEFT assumption. | – |
| Women's share of NTFP benefits (`women_ntfp_share`) | 0.7 share of NTFP income | Literature | Women make up 60-80% of the NTFP collection and primary-processing workforce; SEFT credits 70% of NTFP income to women. | Mongabay 2026, NTFP |
| Soil loss under forest (`eros_forest`) | 1.07 t per ha per year | Literature | Malaprabha sub-basin: 0.86 and 1.27 t/ha/yr under forest by two methods; their mean. | Malaprabha soil loss |
| Soil loss under shrubs (`eros_scrub`) | 3.37 t per ha per year | Literature | Malaprabha sub-basin: 3.37 t/ha/yr under shrubs. | Malaprabha soil loss |
| Soil loss on barren land (`eros_barren`) | 16.35 t per ha per year | SEFT assumption | National average soil loss of 16.35 t/ha/yr (Dhruvanarayana and Ram Babu 1983), taken as a floor for barren and degraded land. SEFT assumption. | Dhruvanarayana and Ram Babu 1983 |
| Soil loss avoided by rotational grazing (`eros_graze_rotational`) | 0.3 share of soil loss avoided | SEFT assumption | SEFT assumption: better grass cover under rotation. | – |
| Soil loss avoided by protection with cut-and-carry (`eros_graze_protected`) | 0.6 share of soil loss avoided | SEFT assumption | SEFT assumption: closed to grazing, grass cover recovers. | – |
| Sediment delivery ratio (`sediment_delivery`) | 0.3 share of soil loss | SEFT assumption | Share of the soil eroded on the patch that reaches drains and waterbodies downstream. SEFT assumption for small catchments. | – |
| Bulk density of deposited silt (`sediment_density`) | 1.4 t per m³ | SEFT assumption | Converts tonnes of sediment into the volume it fills in a pond. SEFT assumption. | – |
| Soil group for curve numbers (`hsg_b`) | B hydrologic soil group | SEFT assumption | TR-55 curve numbers are taken for hydrologic soil group B (moderate infiltration) until the CoRE Stack soil layer is used. | USDA TR-55 |
| Patch area: less than 10 ha (`fp_area_lt10`) | 5 ha | SEFT assumption | Forest patch form, area class "Less than 10 ha": SEFT takes 5 ha. | – |
| Patch area: 10-50 ha (`fp_area_10_50`) | 30 ha | Definition | Area class "10-50 ha": its middle. | – |
| Patch area: 50-100 ha (`fp_area_50_100`) | 75 ha | Definition | Area class "50-100 ha": its middle. | – |
| Patch area: more than 100 ha (`fp_area_gt100`) | 150 ha | SEFT assumption | Area class "More than 100 ha": SEFT takes 150 ha. | – |
| Patch area when not known (`fp_area_default`) | 30 ha | SEFT assumption | Area class "Don't know" or not answered: the 10-50 ha class. | – |
| Share of the patch restored (`degraded_share`) | 0.5 share of the patch | SEFT assumption | Where the community says parts of the patch are degraded, restoration activities (ANR, native planting, invasive removal, habitat, bamboo) cover this share of it and protection the rest. SEFT assumption. | – |
| Patch reported degraded (`cond_degraded_factor`) | 0.8 times the starting condition | SEFT assumption | Starting condition × this when the community says parts of the patch are degraded. SEFT assumption. | – |
| Each reported driver of degradation (`cond_driver_step`) | 0.05 per driver | SEFT assumption | Starting condition falls by this share for each distinct driver named among the problems and reasons for degradation (fire, cutting, overgrazing, encroachment, mining, invasive species, erosion, unsustainable harvesting, poor regeneration, habitat degradation). SEFT assumption. | – |
| Most that drivers can lower the condition (`cond_driver_max`) | 0.2 share | SEFT assumption | SEFT assumption. | – |
| Patch protected, conserved or a sacred grove (`cond_protected_factor`) | 1.1 times the starting condition | SEFT assumption | Primary land use protected or conserved, or a sacred grove. SEFT assumption. | – |
| Community rules for the forest (`cond_rules_factor`) | 1.05 times the starting condition | SEFT assumption | The community has rules for managing the forest. SEFT assumption. | – |
| Burnt share when the community reports fire (`fire_reported_floor`) | 0.05 share burnt a year | SEFT assumption | Where fire is named as a problem or a reason for degradation but the CoRE Stack fire layer shows less burning, the burnt share is at least this. SEFT assumption. | – |
| NTFP yields a hectare outside the sal-mahua belt (`ntfp_offbelt_share`) | 0.5 share of the Jharkhand yields | SEFT assumption | The per-hectare yields come from Jharkhand's dry and moist deciduous forests; in thorn and semi-evergreen forest SEFT takes half of them. SEFT assumption. | Jharkhand Biodiversity Board |
| Weight of a standard bag of tendu leaves (`tendu_kg_per_bag`) | 50 kg per standard bag | SEFT assumption | Converts tendu leaves collected (kg) into standard bags (1,000 bundles of 50 leaves). SEFT assumption. | – |
| Fodder need of a livestock unit (`tlu_intake_t`) | 2.28 t dry matter per TLU per year | SEFT assumption | A tropical livestock unit (250 kg) eats about 2.5% of its weight in dry matter a day: 6.25 kg, 2.28 t a year. SEFT assumption. | – |
| Share of fodder taken from the commons (`commons_fodder_share`) | 0.5 share of fodder need | SEFT assumption | Share of the settlements' livestock fodder need met by grazing the patch. SEFT assumption. | – |
| Households per hectare of forest (`hh_per_forest_ha`) | 5 households per ha | Programme choice | KPI calculator: 5 households benefit per hectare of forest or commons restored. Used when the form gives no estimated number of beneficiary households. | KPI calculator |
| NTFP income without product details (`ntfp_income_ha`) | 15000 ₹ per ha per year | Programme choice | KPI calculator: NTFP in Odisha, ₹15,000 per hectare per year. Used only when an NTFP activity names no products. | KPI calculator |

**Livelihoods: fisheries, livestock, kitchen gardens**

| Constant | Value | Basis | Why | Source |
|---|---|---|---|---|
| Net income from animals of an agricultural household (`livestock_income_hh`) | 18984 ₹ per household per year | From data | NSS 77th round (SAS 2019): net receipt from farming of animals ₹1,582 a month per agricultural household (paid-out expenses), ₹18,984 a year. | NSS SAS 2019 |
| Gain from a cattle, goat or poultry shelter (`shelter_gain`) | 0.1 share of livestock income | SEFT assumption | Shelters cut deaths of young animals (goat kids die at up to 40% a year without them, under 5% with sheds in MGNREGA goat-rearing projects) and disease; SEFT credits a tenth of the household's livestock income. SEFT assumption. | GIZ goat-shed toolkit |
| Net income share of fish sold (`fish_net_share`) | 0.6 share of the sale value | Literature | Seed, feed, nets and the pond lease take part of the sale value: a women's SHG in Mayurbhanj made ₹75,000 net from about 10 quintals, about 60% of ₹120 a kg. SEFT takes 0.6. | Village Square |
| Fish a group raises on a village pond (`fish_kg_group`) | 1000 kg per year | Literature | Default when the form gives no fish a year: a group of 4-5 households fishing one village pond. A women's SHG in Mayurbhanj, Odisha harvested about 10 quintals in a year from its village pond; SHGs in Chhattisgarh village ponds produce about 23 quintals per hectare. | Village Square; Kumar et al. |
| Households in a community livelihood demand (`group_hh`) | 4.5 households | Programme choice | A community demand for livestock or fisheries with no cluster size: 4-5 households. An individual demand is one household; an individual fisheries demand gets fish_kg_group ÷ group_hh. Programme choice. | – |
| Vegetables from one household's kitchen garden (`kg_veg_garden`) | 300 kg per year | Literature | KVK households in Karnataka produced 465-575 kg of vegetables a year over three irrigated seasons, and an ICAR-IIFSR year-round model gave 569 kg from 62 m2; rainfed gardens grow one or two seasons, so SEFT takes 300 kg. | UAS Bangalore KVK; ICAR-IIFSR |
| Vegetables from a square metre of kitchen garden (`kg_veg_m2`) | 9.2 kg per m2 per year | Literature | ICAR-IIFSR year-round model: 568.7 kg from 62 m2. Caps a garden smaller than a household garden. | ICAR-IIFSR |
| Vegetables a person needs (`veg_g_person_day`) | 400 g per person per day | Official norm | ICMR-NIN: at least 400 g of vegetables a day (and 100 g of fruit). | ICMR-NIN 2024 |
| Persons in a household (`persons_hh`) | 5 persons | SEFT assumption | For the vegetable need of a kitchen-garden household (the ICAR-IIFSR model is sized for five). SEFT assumption. | ICAR-IIFSR |
| Farm-gate price of fish (`fish_price`) | 120 ₹ per kg | SEFT assumption | Values the fish a year that the forms record (carp sold locally). SEFT assumption. | – |
| Edible share of carp (`fish_edible_share`) | 0.61 share of the fish | Literature | Dressing yield of Indian major carp: 61% (2025 trial of genetically improved rohu). | IJAR B-5806, carp dressing yield |
| Protein in carp flesh (`fish_protein_share`) | 0.179 share of the flesh | Literature | Fresh rohu muscle: 17.9% protein. | Shingadia et al. 2020 |
| Protein a person needs (`protein_g_person_day`) | 46 g per person per day | Official norm | ICMR-NIN 2020: 0.83 g per kg of body weight a day, 54 g for the reference man and 45.7 g for the reference woman; a household with children averages less, so 46 g is taken. | ICMR-NIN 2020 RDA |

**Ecosystem services of water, soil and plantation works**

| Constant | Value | Basis | Why | Source |
|---|---|---|---|---|
| Soil loss of sloping cropland before bunding (`eros_cropland`) | 16.35 t per ha per year | Literature | The average rate of soil erosion in India, 16.35 t per ha per year (Dhruva Narayana and Ram Babu 1983), taken for the farmland that bunds treat. | Dhruvanarayana and Ram Babu 1983 |
| Conservation-practice factor of bunds (`swc_p_bund`) | 0.28 share of soil loss left | Literature | USLE P factor: soil loss with the practice ÷ soil loss with up-and-down tillage. Measured as 0.28 for maize on plots bunded 67 m apart (Agnihotri et al., CSWCRTI); used for contour, graded, stone and farm bunds. | Agnihotri et al., USLE C and P |
| Conservation-practice factor of trenches (`swc_p_trench`) | 0.3 share of soil loss left | Literature | USLE P factor of hillside ditches, 0.30 over ten years of plots on 30% slopes (Tangtham and Korporn 1998); used for continuous and staggered contour trenches, water absorption trenches and trench-cum-bunds. Land treatment in the Eastern Ghats (contour and stone bunds, trench-cum-bunds) cut soil loss by 82% (Sudhishri and Dass 2012), a P of about 0.2, so 0.3 is conservative. | Tangtham and Korporn 1998; Sudhishri and Dass 2012 |
| Desilted silt spread on fields (`silt_field_share`) | 0.8 share of the silt removed | SEFT assumption | Farmers cart tank silt to their fields as manure (the usual practice under desilting programmes); some goes into bunds and roads or is left on the bank. Used until the maintenance forms say whether the silt goes to fields (requested: silt_to_fields, and optionally the share, silt_fields_share). SEFT assumption. | Padmaja et al., ICRISAT tank silt |
| Nitrogen in tank silt (`silt_n_g_kg`) | 0.72 g per kg of silt | Literature | Silt from 21 tanks in Medak district held on average 720 mg N, 320 mg P and 310 mg K per kg (Padmaja et al., ICRISAT). | Padmaja et al., ICRISAT tank silt |
| Phosphorus in tank silt (`silt_p_g_kg`) | 0.32 g per kg of silt | Literature | As above: 320 mg P per kg. | Padmaja et al., ICRISAT tank silt |
| Plant-available phosphorus in tank silt (`silt_p_avail_g_kg`) | 0.02 g per kg of silt | Literature | Most of the phosphorus in silt is not available to crops: available P was 5-35 mg per kg in the tanks CRIDA studied (available N 328-748 and K 271-522 mg per kg, close to the totals above). The low value uses 20 mg; the high value the total. | ICAR-CRIDA, tank silt |
| Potassium in tank silt (`silt_k_g_kg`) | 0.31 g per kg of silt | Literature | As above: 310 mg K per kg. | Padmaja et al., ICRISAT tank silt |
| Fertiliser value of nitrogen, low (`n_price_low`) | 11.7 ₹ per kg N | Official norm | Urea at its farm price, ₹242 a 45 kg bag (₹5.38 a kg), 46% N. | PIB 2026, fertilizer prices |
| Fertiliser value of nitrogen, high (`n_price_high`) | 54.7 ₹ per kg N | Official norm | The farm price plus the nutrient-based subsidy on N, ₹43.02 a kg in rabi 2025-26: closer to what the nitrogen costs the economy. | PIB 2026, fertilizer prices; PIB 2026, NBS rates |
| Fertiliser value of phosphorus, low (`p_price_low`) | 124 ₹ per kg P | Official norm | DAP at ₹1,350 a 50 kg bag, less the value of its 18% N, over its 46% P₂O₅: ₹54 a kg P₂O₅, × 2.29 for elemental P. | PIB 2026, fertilizer prices |
| Fertiliser value of phosphorus, high (`p_price_high`) | 234 ₹ per kg P | Official norm | As above plus the subsidy on P₂O₅, ₹47.96 a kg in rabi 2025-26. | PIB 2026, fertilizer prices; PIB 2026, NBS rates |
| Fertiliser value of potassium, low (`k_price_low`) | 68.7 ₹ per kg K | Official norm | MOP at its 2025-26 average price, ₹1,711 a 50 kg bag, 60% K₂O: ₹57 a kg K₂O, × 1.205 for elemental K. | MOP price 2025-26 |
| Fertiliser value of potassium, high (`k_price_high`) | 71.6 ₹ per kg K | Official norm | As above plus the subsidy on K₂O, ₹2.38 a kg in rabi 2025-26. | MOP price 2025-26; PIB 2026, NBS rates |
| Share of the year a new pond holds water (`pond_water_share`) | 0.38 share of the year | Literature | Monitored farm ponds held water about 140 days a season on average (CGIAR); 140 ÷ 365. Weights the water-spread area for the wetland habitat proxy. | CGIAR pond monitoring |
| Condition of a mature plantation (`plantation_condition`) | 0.4 condition (stock ÷ reference stock) | SEFT assumption | A closed orchard or woodlot is taken to reach the forest point of the soil-loss curve (condition 0.40), from the scrub or barren condition of the land it is planted on. SEFT assumption. | – |

**Money ranges of ecosystem services**

| Constant | Value | Basis | Why | Source |
|---|---|---|---|---|
| Exchange rate (`usd_inr`) | 88 ₹ per US$ | SEFT assumption | Converts the dollar ranges below. SEFT assumption for 2026. | – |
| Carbon value, low (`carbon_price_low`) | 7 US$ per t CO₂ | Literature | Nature-based carbon credits typically traded at \$7-24 per tonne in 2025. | Carbon credit prices 2025 |
| Carbon value, high (`carbon_price_high`) | 24 US$ per t CO₂ | Literature | Nature-based carbon credits: \$7-24 per tonne; high-quality ARR credits about \$24-26 in late 2025. | Carbon credit prices 2025 |
| Cost of removing silt, low (`silt_cost_low`) | 50 ₹ per m³ | SEFT assumption | Replacement cost of silt kept out of ponds: what desilting it later would cost. SEFT assumption until desilting costs are taken from MGNREGA or ATECF records. | – |
| Cost of removing silt, high (`silt_cost_high`) | 150 ₹ per m³ | SEFT assumption | As above, with machine hire and haulage. | – |
| Fodder value, low (`fodder_price_low`) | 4.2 ₹ per kg dry matter | From data | Lowest 2024 mandi price of dry fodder in the series used. | Dry fodder mandi prices 2024 |
| Fodder value, high (`fodder_price_high`) | 9.6 ₹ per kg dry matter | From data | Highest 2024 mandi price of dry fodder in the series used. | Dry fodder mandi prices 2024 |
| Other forest services, low (`es_other_low`) | 204 US$ per condition-weighted ha per year | Literature | Benefit transfer for regulating and cultural services not counted elsewhere: the net value of a protected forest in the Western Ghats was US\$204-2,296 per ha per year (Ninan and Kontoleon 2016). Applied to the condition-weighted hectares gained, so a patch earns it as it recovers. | Ninan and Kontoleon 2016 |
| Other forest services, high (`es_other_high`) | 2296 US$ per condition-weighted ha per year | Literature | As above, high end. | Ninan and Kontoleon 2016 |

## 6 Limitations and next steps

- **Assumptions to replace with field evidence.** Seventy-eight of the 150 constants are SEFT assumptions; for water the half-lives, the share of recharge pumped back, the usable share of pond water and the fillings bands matter most, and for forests the recovery factors, the starting condition of the CoRE Stack tree/forest class, the condition weights of the forms' answers, the area per fire detection and the sediment delivery ratio; for the other services the share of desilted silt that reaches fields and the condition of a mature plantation. The ex-post methodology, with primary data collection, should calibrate them.
- **Missing inputs.** Several dimensions are missing from the forms (lengths of channels, drains, rock-fill dams and canals, for which 50 m and type defaults are used; spacing or area of bunds and trenches), the desilting volume is not recorded, and three recharge structures are missing from the XLSForm. The requests are in `docs/commons_connect_requests.md`.
- **No demand side.** Reduced withdrawal needs a demand-side work form: type of change, area per season, crop before and after, water source, irrigations before and after, adopters (request Q4).
- **Additivity.** Areas, households and income are summed. Two works serving the same field are counted twice; zones of influence of new structures would allow a union.
- **Income.** The KPI calculator's conversion credits both water and protected area and has no fruit or timber income; plantation income is not projected. Forest income is NTFP and fodder only; pure protection earns no income, only services in the money range.
- **Forests and commons.** The starting condition comes from the micro-watershed's land-cover and canopy mix, adjusted by the problems the forms report, not from the patch's own pixels, and the mapping from canopy classes to stock is a SEFT assumption; the patch area is the middle of its class. The IPCC reference stocks are above India's inventory values; avoided degradation (the tree-cover loss the CoRE Stack records) is flagged but not credited; forest soil carbon and fuelwood are not projected; NTFP quantities per household come from one study in Chhattisgarh and the per-hectare yields from one Jharkhand survey, moderated by the patch's condition and forest type (none for honey or lac); the money range relies on benefit transfer from one protected area. The forest forms are still Word drafts. Livestock shelters are credited with a tenth of average livestock income; kitchen gardens are measured in vegetables from typical rainfed yields, and fish income uses a default until the requested fish-a-year fields are answered.
- **Other ecosystem services.** The soil loss before treatment is a national average for farmland and the land-cover mix for uplands, not the slope and soil of the site; the practice factors come from single plot studies; the nutrient values assume the silt replaces fertiliser one for one; the wetland proxy has no money value, and the evaporation and methane of new open water are stated, not quantified.
- **Equity.** Caste shares of beneficiaries are inferred from their settlement; individual demands are attributed to their settlement's composition, not to the beneficiary's household.

## References

Agnihotri, Y., Gupta, R. K., Sud, A. D., & Mishra, P. R. Determination of crop management factor and conservation factor of the Universal Soil Loss Equation. ICAR-CSWCRTI. https://krishi.icar.gov.in/jspui/handle/123456789/38595

Alam, M. F., McClain, M. E., Sikka, A., Daniel, D., & Pande, S. (2022). Benefits, equity, and sustainability of community rainwater harvesting structures: An assessment based on farm scale social survey. *Frontiers in Environmental Science, 10*, 1043896. https://doi.org/10.3389/fenvs.2022.1043896

BAIF Development Research Foundation. (n.d.). *Wadi (agri-horti-forestry) model*. Described in LEISA India and the MoEFCC SLEM best-practice flyer on the wadi system. https://www.leisaindia.org/?p=4985

Calder, I., et al. (2005). *Forest and water policies: The need to reconcile public and science perceptions* (Final technical report R8171, DFID Forestry Research Programme). https://assets.publishing.service.gov.uk/media/57a08c31ed915d622c0011ad/R8171_FTR.pdf

Central Ground Water Board. (2007). *Manual on artificial recharge of ground water*. Ministry of Water Resources, Government of India.

Central Ground Water Board. (2017). *Report of the Ground Water Resource Estimation Committee (GEC-2015)*. Ministry of Water Resources, River Development and Ganga Rejuvenation, Government of India. https://www.cgwb.gov.in/cgwbpnm/download/340

Central Ground Water Board. (2020). *Master plan for artificial recharge to groundwater in India*. Ministry of Jal Shakti, Government of India.

Central Ground Water Board. (n.d.). *Detailed guidelines for implementing the Ground Water Resource Estimation Methodology 2015*. Ministry of Water Resources, Government of India. https://cgwb.gov.in/cgwbpnm/public/uploads/documents/16871635141564318654file.pdf

CGIAR (2025). Monitoring report on farm ponds: water availability in the ponds. https://cgspace.cgiar.org/server/api/core/bitstreams/d3ca4c69-2787-4578-bd55-6586edf5906a/content

Champion, H. G., & Seth, S. K. (1968). *A revised survey of the forest types of India*. Manager of Publications.

Churpal, D., Gauraha, A. K., Pathak, H., & Seth, M. K. (2021). An economic evaluation of cost and return on non-timber forest products (NTFPs) in Chhattisgarh. *Journal of Pharmacognosy and Phytochemistry, 10*(1S), 55–58. https://www.phytojournal.com/archives/2021/vol10issue1S/PartE/S-10-1-55-143.pdf

Coleman, E. A., Schultz, B., Ramprasad, V., Fischer, H., Rana, P., Filippi, A. M., Güneralp, B., Ma, A., Rodriguez Solorzano, C., Guleria, V., Rana, R., & Fleischman, F. (2021). Limited effects of tree planting on forest canopy cover and rural livelihoods in Northern India. *Nature Sustainability, 4*(11). https://doi.org/10.1038/s41893-021-00761-z

Conant, R. T., Cerri, C. E. P., Osborne, B. B., & Paustian, K. (2017). Grassland management impacts on soil carbon stocks: A new synthesis. *Ecological Applications, 27*(2), 662–668. https://doi.org/10.1002/eap.1473

CoRE Stack / ACT4D. (2026). *Stewardship sustainability: KPIs and milestones (KPI calculator)* [Unpublished worksheet].

Dashora, Y., Dillon, P., Maheshwari, B., et al. (2018). A simple method using farmers' measurements applied to estimate check dam recharge in Rajasthan, India. *Sustainable Water Resources Management, 4*, 301–316. https://doi.org/10.1007/s40899-017-0185-5

Dashora, Y., Dillon, P., Maheshwari, B., et al. (2019). Hydrologic and cost benefit analysis at local scale of streambed recharge structures in Rajasthan (India) and their value for securing irrigation water supplies. *Hydrogeology Journal, 27*, 1889–1909. https://doi.org/10.1007/s10040-019-01951-y

Dhruvanarayana, V. V. N., & Ram Babu. (1983). Estimation of soil erosion in India. *Journal of Irrigation and Drainage Engineering, 109*(4), 419–434.

Dhyani, S. K., Ram, A., & Dev, I. (2016). Potential of agroforestry systems in carbon sequestration in India. *Indian Journal of Agricultural Sciences, 86*(9), 1103–1112.

FAO. (2021). *Recarbonizing global soils: A technical manual of recommended management practices, Vol. 3* (Practice 34: improved pasture management). https://www.infoteca.cnptia.embrapa.br/infoteca/bitstream/doc/1137235/1/v3-cap34.pdf

Forest Survey of India. (2019, 2021, 2023). *India state of forest report*. FSI.

GIZ. *Goat-based livelihoods with MGNREGA assets: Toolkit* (ERADA project). https://www.passinggifts.in/wp-content/uploads/2025/05/goat-based_compressed.pdf

Glendenning, C. J., van Ogtrop, F. F., Mishra, A. K., & Vervoort, R. W. (2012). Balancing watershed and local scale impacts of rain water harvesting in India: A review. *Agricultural Water Management, 107*, 1–13.

Goyal et al. (2024). Scalable monitoring of tree canopy density and height in India at high spatial resolutions. In *ICTD 2024*, Nairobi, Kenya, 9-11 December 2024.

Grafton, R. Q., Williams, J., Perry, C. J., Molle, F., Ringler, C., Steduto, P., Udall, B., Wheeler, S. A., Wang, Y., Garrick, D., & Allen, R. G. (2018). The paradox of irrigation efficiency. *Science, 361*(6404), 748–750. https://doi.org/10.1126/science.aat9314

Gujarat State Watershed Management Agency. (2011). *Technical manual for the Integrated Watershed Management Programme* (Annexure II).

Holgerson, M. A., & Raymond, P. A. (2016). Large contribution to inland water CO2 and CH4 emissions from very small ponds. *Nature Geoscience, 9*, 222–226. https://doi.org/10.1038/ngeo2654

ICAR-CRIDA. Quantification of nutrients recycled by tank silt and its impact on soil and crop: a pilot study. https://krishi.icar.gov.in/jspui/handle/123456789/33144

ICAR-Indian Institute of Farming System Research. Year-round vegetable production in a kitchen garden model. *Indian Journal of Agricultural Sciences*. https://epubs.icar.org.in/index.php/IJAgS/article/download/120804/46285/336719

ICMR-National Institute of Nutrition (2020). A brief note on nutrient requirements for Indians, the Recommended Dietary Allowances and the Estimated Average Requirements. https://www.nin.res.in/rdabook/brief_note.pdf

ICMR-National Institute of Nutrition. (2024). *Dietary guidelines for Indians*. https://www.nin.res.in/dietaryguidelines/pdfjs/locale/DGI24thJune2024fin.pdf

Indian Journal of Animal Research, B-5806. Growth and carcass traits of genetically improved rohu in freshwater and low-salinity ponds. https://arccjournals.com/journal/indian-journal-of-animal-research/B-5806

IPCC. (2006). *2006 IPCC guidelines for national greenhouse gas inventories, Volume 4: Agriculture, forestry and other land use* (2019 Refinement). https://www.ipcc-nggip.iges.or.jp/public/2019rf/vol4.html

Jharkhand Biodiversity Board. *Survey of important non-timber forest produces and estimation of productivity and production in Jharkhand* (2015-16 to 2017-18). https://jbb.jharkhand.gov.in/wp-content/uploads/2024/12/96.-Survey-of-Important-Non-Timber-Forest-Produces-and-Estimation-of-Productivity-and-Production-in-Jharkhand.pdf

Kaur, R., Bansal, K., Garg, D., Sardana, R., Vishnubhatla, S., Agrawal, S., Kumari, S., Singla, P., & Seth, A. (2024). Assessing the impact of farm ponds on agricultural productivity in Northern India. In *Proceedings of the ACM SIGCAS/SIGCHI Conference on Computing and Sustainable Societies (COMPASS '24)*. https://doi.org/10.1145/3674829.3675085

Kumar, N., Choudhary, V. K., & Khaparde, M. Economics of village pond fish culture under different management regimes. *Journal of Plant Development Sciences*. https://jpds.co.in/wp-content/uploads/2025/11/33.-Narrotam-Kumar-V.K.-Choudhary-and-Manisha-Khaparde.pdf

Kumar, R., Kumar, J., & Siddiqui, M. H. (2018). Studies on production and collection aspects of Mahua (*Madhuca latifolia*) in Jharkhand. *Journal of Pharmacognosy and Phytochemistry, 7*(1S). https://phytojournal.com/archives/2018/vol7issue1S/PartAF/SP-7-1-634-816.pdf

Lele, S., & Hegde, G. T. (1997). Potential herblayer production and grazing effects in anthropogenic savanna-grasslands in the moist tropical forests of the Western Ghats of India. *Tropical Grasslands, 31*(6), 574–587.

Mahanta, S. K., Pailan, G. H., & Verma, N. C. (2012). Nutritional status of herbage and goats under different grazing management practices on semi-arid rangeland vegetation. *Indian Journal of Animal Sciences, 82*(9). https://doi.org/10.56093/ijans.v82i9.23664

Ministry of Chemicals and Fertilizers (2026). Average retail price of muriate of potash, 2025-26, as reported. https://www.angelone.in/news/stocks/government-maintains-fertilizer-price-stability-dap-rs-1350-npk-mop-stocks-adequate

Ministry of Tribal Affairs. (2024). *List of minor forest produce with notified minimum support price under PMJVM* (Lok Sabha unstarred question 1701, Annexure 1). https://static.pib.gov.in/WriteReadData/specificdocs/documents/2024/aug/doc202481362301.pdf

Mongabay. (2026, October). How Indian communities earn a living from more than forest timber. https://news.mongabay.com/2026/10/how-indian-communities-earn-a-living-from-more-than-forest-timber/

NABARD. (n.d.). *Model profile for 1.0 ha cashew cultivation*. https://agritech.tnau.ac.in/banking/nabard_pdf/Plantation%20and%20Horticulture/2.%20Cashewnut_Cultivation.pdf

National Statistical Office. (2021). *Situation assessment of agricultural households and land and livestock holdings of households in rural India, 2019* (NSS 77th round, Report 587). Press release: https://pib.gov.in/PressReleasePage.aspx?PRID=1753856

Ninan, K. N., & Kontoleon, A. (2016). Valuing forest ecosystem services and disservices: Case study of a protected area in India. *Ecosystem Services, 20*, 1–14.

Overseas Development Institute. (2003). *Livelihood diversification and non-timber forest products in Orissa: Wider lessons on the scope for policy change?* (ODI Working Paper 223). http://cdn-odi-production.s3.amazonaws.com/media/documents/2460.pdf

Oweis, T., & Hachum, A. (2006). Water harvesting and supplemental irrigation for improved water productivity of dry farming systems in West Asia and North Africa. *Agricultural Water Management, 80*(1–3), 57–73. https://doi.org/10.1016/j.agwat.2005.07.004

Padmaja, K. V., Wani, S. P., Agarwal, L., & Sahrawat, K. L. Economic assessment of desilted sediment in terms of plant nutrients equivalent: a case study in the Medak district of Andhra Pradesh. ICRISAT. http://oar.icrisat.org/1971/

Pienaar, L. V., & Turnbull, K. J. (1973). The Chapman-Richards generalization of Von Bertalanffy's growth model for basal area growth and yield in even-aged stands. *Forest Science, 19*(1), 2–22.

PRADAN. (n.d.). *Integrated natural resource management: A handbook for land and water based livelihoods*. https://www.pradan.net

Press Information Bureau (2026). Availability of fertilizers during FY 2025-26 (urea and DAP prices). https://www.pib.gov.in/PressReleasePage.aspx?PRID=2290436

Press Information Bureau (2026). Nutrient Based Subsidy rates for rabi 2025-26. https://static.pib.gov.in/WriteReadData/specificdocs/documents/2026/jan/doc202615751901.pdf

Rao, K. V., Venkateswarlu, B., Sahrawat, K. L., Wani, S. P., Mishra, P. K., Dixit, S., Reddy, K. S., Kumar, M., & Saikia, U. S. (Eds.). (2010). *Rainwater harvesting and reuse through farm ponds: Experiences, issues and strategies*. CRIDA and ICRISAT. https://core.ac.uk/download/288308398.pdf

Richards, F. J. (1959). A flexible growth function for empirical use. *Journal of Experimental Botany, 10*(2), 290–300. https://doi.org/10.1093/jxb/10.2.290

Shingadia, H. U., Korna, M., & Prakash, V. (2020). Proximate composition and bacterial quality of fresh and preserved Indian major carp *Labeo rohita*. Indian Fisheries Association. https://agris.fao.org/search/en/records/66743e7eeb5a381a3380e923

Singh, M. K., Yadav, S. K., Rajput, B. S., & Sharma, P. (2024). Carbon storage and economic efficiency of fruit-based systems in semi-arid region: A symbiotic approach for sustainable agriculture and climate resilience. *Carbon Research, 3*, 33. https://doi.org/10.1007/s44246-024-00114-3

Singh, T., Gujar, S., Kaur, R., & Seth, A. (2026). *Use of satellite data for impact assessment of desilting interventions in waterbodies* [Manuscript]. IIT Delhi and Plaksha University.

Sudhishri, S., & Dass, A. (2012). Study on the impact and adoption of soil and water conservation technologies in Eastern Ghats of India. https://agris.fao.org/search/en/records/65df4a4863b8185d9cac204e

Sylvera. (2026). *State of carbon credits 2025* (reported by Carbon Herald, January 2026). https://carbonherald.com/carbon-credit-market-tilts-toward-quality-as-prices-rise-despite-lower-volumes-sylvera-says/

Tangtham, N., & Korporn, A. (1998). P-factors in the Universal Soil Loss Equation of various conservation practices on hillslope at Mae Sa watershed, Chiang Mai. Kasetsart University. https://agris.fao.org/search/en/records/6472418253aa8c8963037784

USDA Soil Conservation Service. (1986). *Urban hydrology for small watersheds* (Technical Release 55, 2nd ed.).

Village Square. *Fish on their plate, money in their wallet for women fish farmers*. https://www.villagesquare.in/women-groups-rear-fish-successfully-in-village-ponds-for-financial-and-nutritional-benefits/

World Bank. (2022, December 7). *Preventing forest fires: One flower at a time*. https://www.worldbank.org/en/news/feature/2022/12/07/preventing-forest-fires-one-flower-at-a-time

Yamuna, N., et al. (2025). Nutrition gardens of KVK households. *Mysore Journal of Agricultural Sciences*. https://uasbangalore.edu.in/images/2025-1st-Issue/14.pdf
