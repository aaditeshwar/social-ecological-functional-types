# The Watershed Systems Atlas and the core-seft library

Slide text of the presentation, one section per slide. The slides themselves, with their diagrams and screenshots, are in [SEFT-presentation.pdf](SEFT-presentation.pdf); the live deck is at https://claude.ai/artifact/2pgub4snUCHEAuVnauQ3MX.

## 1. The Watershed Systems Atlas and the core-seft library
- The Watershed Systems Atlas and the core-seft library
- Reading CoRE Stack data as social-ecological systems: what the atlas and library do, how they are built, and how to use them
- December 2026 · library 0.5.5 · knowledge pack 0.5.5
- A walk-through in four parts: the goal and where the atlas and library sit next to the CoRE Stack APIs; the data structure; the methodology for system archetypes and stresses on micro-watersheds, villages and waterbodies; and how to use the atlas, the commands and the library.

## 2. Turn CoRE Stack’s indicators into a reading of each landscape that people can act on
- The goal
- What lives here
- Each micro-watershed as a mix of farming and land-use systems: rainfed, irrigated, forest, pastoral, peri-urban.
- What the data show
- Stresses and opportunities, each with an intensity, a plain note and the evidence behind it.
- What to do next
- Suitable works, the schemes that pay for them, and the questions to ask the community.
- The idea follows social-ecological functional types (Vallejos et al. 2020), but with explicit, editable rules instead of clustering.
- CoRE Stack publishes many indicators per micro-watershed. A facilitator or officer can’t read 130 numbers. The atlas reads them through a knowledge pack: which systems are present, which stresses the data show, and what follows for action. Every rule is a JSON entry that can be read, argued with and changed.

## 3. Three readers, and the field apps they work in
- Who it is for
- Landscape steward
- Knows the area, not the data. Starts a conversation with the community, then works in Commons Connect: geotags assets, marks those needing repair, sites new structures.
- Hydrology or ecology expert
- Reads the evidence and thresholds, picks recce sites, checks hypotheses in the field, recommends strategies.
- Government officer
- Wants the key stresses, suitable works, NREGA works already done, and underserved areas in the block.
- The library returns the same reading as data, for apps such as Commons Connect (planning a field visit) and Know Your Landscape (a briefing on one place).
- These three are also the report personas in the library: report(..., persona="facilitator" | "expert" | "officer") picks the sections, how much number and how much plain text each reader gets.

## 4. A reading layer on top of the CoRE Stack APIs
- Positioning
- CoRE Stack APIs and GeoServer layers
- fetch: a local cache per tehsil
- knowledge pack: rules, pools, schemes
- scoring: saved results
- atlas page and library
- CoRE Stack provides
- Indicators per micro-watershed and village, waterbody and zone-of-influence layers, geometries. One API call per tehsil.
- The atlas and core-seft add
- Systems, contexts, stresses with intensity, notes, schemes, works, community questions, impact estimates. No new data collection.
- Everything starts from CoRE Stack: get_tehsil_data for the watershed and village datasets, and, for waterbodies, the GeoServer waterbody and zone-of-influence layers (the default) or the Waterbody APIs v2 (get_waterbodies_data_by_admin, get_waterbody_geometries; --source api). seft caches each tehsil once, as GeoParquet in data/store. The knowledge pack (knowledge/*.json) holds every rule; scoring writes saved results to data/computed. The atlas page and the core_seft library both read those results.

## 5. What comes from CoRE Stack, and what the atlas adds
- Positioning
- For each
- CoRE Stack gives
- The atlas and library add
- Watershed
- Land use, water balance, drought, groundwater
- System mix, contexts, 28 causal pathways
- Village
- Census and Antyodaya figures
- Its watersheds’ stresses with its development gaps
- Waterbody
- Water held each season, zone of influence
- Type, likely uses, 11 rules
- Interventions
- Desilting layers, new ponds
- Effect against untreated waterbodies
- Every unit also gets schemes, suitable works and community questions.
- The left column is all API or layer data (watershed datasets include cropping, water balance, groundwater, drought, terrain and NREGA works; waterbody layers carry the share of water held in kharif, rabi and summer for 2017–2025). The right column is computed from it by rules in the knowledge pack. Nothing on the right needs new data collection, but community answers can update it.

## 6. The published atlas
- Coverage today
- 40
- districts in 8 states
- 227
- tehsils
- 18,075
- micro-watersheds
- 180,450
- waterbodies
- 488
- desilting works assessable
- 9,605
- new farm ponds assessed
- 7
- example tehsils kept in git
- 58
- schemes matched to stresses
- Watershed and waterbody counts from the atlas published on claude.ai (version 75, 7 December 2026, data refreshed 6 December). Impact counts from the full-sample reviews in docs/results: 924 desilting records, 488 of them assessable windows; 20,257 farm ponds new since 2019, 9,605 assessed in 35 districts (plus 2,018 headwater ponds). The repository keeps the raw data of seven example tehsils (Godda: Basantrai, Mahagama, Pathargama, Sundarpahari; Pune: Baramati, Bhor, Daund), so a fresh clone builds a two-district atlas with no API key.

## 7. Browse the atlas, or compute on demand with the library
- Two ways in
- The atlas page
- One HTML page reading saved bundles: watersheds, waterbodies, villages and a Commons Connect field visit.
- Maps, notes, knowledge graph, rules, schemes and methodology, all browsable.
- Built by the commands: run, wb-run, impact-run.
- The core-seft library
- pip install core-seft. Ask for one unit, or every unit of a tehsil.
- Fetches what is missing, scores, saves results, returns JSON and HTML reports.
- For apps, notebooks and scripts.
- Both read the same knowledge pack and the same saved results in data/computed, so a unit looks the same in the atlas and in the library. The library adds community answers, reports for personas, impact predictions and site suitability.

## 8. District
- The entities and how they link
- Tehsil
- Watershed (MWS)
- Indicators by year
- Village
- Intervention
- Waterbody
- Zone of influence (ZoI)
- 1–N
- N–M
- 1–N
- 1–N
- N–M
- 1–N
- N–1
- 1–1
- A district has tehsils. A watershed (MWS) can straddle tehsils, and a village can span several watersheds, so both of those links are many-to-many. Each village belongs to one census tehsil. Indicators are per MWS and per year. A waterbody has one home MWS and belongs to the tehsil that holds its centre; its zone of influence is matched one-to-one by waterbody id. A recorded desilting work is linked to one waterbody by location. The next slide gives the rule for each link.

## 9. Link
- The rule behind each link
- Rule
- Watershed – tehsil
- Home tehsil: the one holding most of its village area. Others list it as shared.
- Village – watershed
- Every watershed holding 10% or more of the village, and always the largest.
- Waterbody – tehsil
- The tehsil holding its centre. A body listed in two layers is kept once.
- Waterbody – ZoI
- Matched by waterbody id; by location in older layers.
- Intervention – waterbody
- Linked by location to the nearest matching waterbody (impact-link).
- The home-tehsil rule matters because CoRE Stack returns a straddling MWS in every tehsil it touches, sometimes with different values; each MWS is counted once, from its home tehsil. In tehsil_entities("mws") each row says in_tehsil: home or shared. Waterbody layers overlap across tehsils (413 duplicates in Godda alone). Since the November 2026 layers, every zone of influence carries its waterbody id. Recorded works are linked spatially, which is how the registry moved to the renumbered waterbodies.

## 10. Variables
- The knowledge pack: from indicator to action
- 137
- Signals
- 113
- Causal pathways
- 28
- Observed stresses
- Production systems
- 5
- Gate where rules apply
- 10 system archetypes as area shares; 6 context dimensions.
- Hang off pathways
- 58 schemes, 58 works, 42 community questions with likelihood ratios.
- Set thresholds
- Published norms where they exist; pooled percentiles otherwise.
- Every rule lives in knowledge/*.json. Variables are CoRE Stack indicators and derived values. Signals compare a variable with a threshold. Causal pathways (the stress rules) combine signals. Observed stresses group pathways under a production system. Archetypes and contexts decide where a rule applies at all. Schemes, interventions and questions attach to pathways. Pools are percentiles computed over a sample of districts, so thresholds don’t move with each district.

## 11. File
- Inside the knowledge pack: watersheds
- Holds
- archetypes.json
- 10 systems, each an area-share formula
- contexts.json
- 6 dimensions: rainfall, aquifer, terrain, groundwater, canal, cropping
- signals.json
- 113 signals: 23 system, 68 stress, 22 context
- causal_graph.json
- 36 nodes; 28 pathways (24 stresses, 4 opportunities)
- taxonomy.json
- 5 production systems and their observed stresses
- schemes, interventions
- 58 schemes, 58 works, each tied to pathways
- questions.json
- 42 questions; answers shift systems and stresses
- All in knowledge/. variables.json (137 entries) defines every indicator; pools.json holds the pooled percentiles; notes.json the templates of the intro notes; commons_connect.json the Commons Connect forms and must-ask scoring; sheet_rules.json the Signal_Verification patterns used only for comparison. The knowledge pack is versioned (0.5.5) and ships with the library.

## 12. Inside the knowledge pack: waterbodies and impact
- File
- Holds
- waterbody/types.json
- 10 types by size, drainage and catchment
- waterbody/roles.json
- 5 likely uses, each a score from 0 to 1
- waterbody/rules.json
- 11 rules: 9 stresses, 2 fishery rules
- waterbody/questions.json
- Type and stress questions, as for watersheds
- impact/settings.json
- Desilting: controls, windows, verdicts
- impact/farmponds.json
- New ponds: zone cropping before and after
- Recorded works sit outside the pack, in data/registries, downloaded from GitHub.
- Waterbody types: farm pond, village pond, headwater pond or check dam, small on-stream pond, on-stream tank, canal-fed, river reach; reservoirs and large rivers are out of scope. Roles: irrigation, drought protection, fishery, livestock, recharge and domestic. The registry of desilting works is data, not knowledge, so it lives in data/registries; the library downloads it from the repository on GitHub until CoRE Stack serves it through an API.

## 13. uid 12_313813
- Example: watershed 12_313813, Basantrai
- tehsil Basantrai (also Mahagama)
- area 1,324 ha · 4 villages
- mix groundwater-irrigated 64%
- other land 11% · rainfed 10%
- context humid · alluvium · plain
- semi-critical · intensive
- stresses
- water security 60 likely
- drinking water 66 likely
- waterbody 40 likely
- schemes 6
- Mix: shares of the area under each system.
- Context: the setting each rule reads.
- Stresses: intensity 0–100 and a band.
- Intro note: one paragraph built from these fields.
- From analyse("mws", state="Jharkhand", district="Godda", uid="12_313813") or one row of tehsil_entities("mws", ...). The intro note reads: a micro-watershed of 1,324 ha dominated by groundwater-irrigated farming (64% of its area); moist sub-humid, alluvium, plain; semi-critical groundwater; intensive cropping; likely stresses water security, drinking water and waterbody issues; 6 schemes match. Each row also carries the pathways under each stress and the signals they read, with values and thresholds.

## 14. Watershed
- Example: village Kapeta (357120), Basantrai
- Share
- Largest
- 12_319491
- 42%
- yes
- 12_318701
- 23%
- 12_319749
- 18%
- 12_317826
- 15%
- 179 ha, 1,054 people (2011)
- Antyodaya rates 10 of 21 themes low: energy, water and sanitation, financial inclusion.
- Flagged in its watersheds: drinking water (4 of 4), water security (1 of 4).
- A village gets no stress rules of its own: it inherits them from the watersheds it falls in, each listed if it holds at least 10% of the village (and always the largest), and joins them with its own Census and Mission Antyodaya profile: population, ST and SC shares, literacy, development themes rated low, and services that are far away. Community questions stay with each watershed.

## 15. Example: waterbody 4265298, Susti village pond
- uid 4265298 · village pond
- area 0.77 ha · home MWS 12_318701
- status holds water regularly
- zone of influence by wb_id
- roles irrigation 0.61
- drought protection 0.50
- rules on
- siltation
- drought failure
- schemes 4 · works 8
- Held water 9 of 9 years, about 27.5 weeks a year.
- Down from 35.6 weeks in 2017–2020 to 21.1 in 2021–2025.
- Answers “desilted recently” and “served fields in the last drought” clear both stresses.
- From analyse("waterbody", state="Jharkhand", district="Godda", tehsil="Basantrai", uid="4265298"). The type comes from size and drainage position; roles from the zone of influence’s cropping, the home watershed’s irrigation and the village profile; the rules read the water held in kharif, rabi and summer each year. Notebook 02 shows the answers clearing both stresses.

## 16. Folder
- Where the data lives
- What, and who writes it
- data/store/
- <entity>/<grain>/…
- The raw cache as GeoParquet: MWS, waterbody, village, tehsil; static, annual, sub-annual (fetch, wb-fetch)
- data/computed/
- <state>/<district>
- Saved results as parquet: mws, waterbody, impact, and flat tables (commands or library)
- data/computed/atlas
- The atlas page’s bundles (run, wb-run, impact-run)
- data/registries
- Recorded works, linked to waterbody ids (impact-link)
- knowledge, core_seft/models
- Rules and pools; fitted impact models
- Git keeps the code, the knowledge pack, the registries, the models and the raw cache of the seven example tehsils. Since 0.5.3 fetches are cached as GeoParquet only; tehsils still in the older per-dataset JSON under data/raw keep loading from it (Session(store='json') reads JSON throughout). Everything under data/computed is built locally. Each saved file carries a stamp (its tehsils and their raw-file times, the knowledge-pack hash, the code hash and, for impact, the registries hash); a file whose stamp no longer matches is recomputed when next needed.

## 17. Nine steps from data to a reading
- Methodology
- 1
- Fetch a tehsil
- 2
- Indicators by year
- 3
- System mix
- 4
- Contexts
- 5
- Signals graded
- 6
- Causal pathways
- 7
- Observed stresses
- 8
- Schemes and works
- 9
- Questions, then answers
- Steps 3 to 7 are the same for every unit; villages inherit from their watersheds, and waterbodies swap systems for types and roles.
- 1. One API call per tehsil, cached. 2. Datasets are joined per MWS and turned into series on 2017 onwards. 3. Archetype formulas turn land use and cropping into area shares. 4. Six context dimensions are classed. 5. Each signal compares a variable with a threshold and grades it 0, 0.5 or 1. 6. Causal pathways combine signals into a status and an intensity. 7. Pathways roll up into observed stresses under each production system present. 8. Schemes and interventions are matched to what is present. 9. Questions are ranked by how much their answer could change the result; answers update the probabilities.

## 18. A watershed is a mix of systems, not one type
- System archetypes
- Rainfed dryland farming
- Rainfed sub-humid farming (rice)
- Groundwater-irrigated farming
- Canal-irrigated farming
- Tank- and pond-irrigated farming
- Forest and forest fringe
- Orchards and farm trees
- Pastoral and commons livestock
- Peri-urban and settlement
- Water and other land
- 12_313813, shares of area:
- Groundwater-irrigated 64%, other land 11%, rainfed 10%, peri-urban 7%, trees 4%, pastoral 4%
- A system is present at its own threshold, 15% for most.
- Each archetype is a formula over CoRE Stack land use and cropping (knowledge/archetypes.json), for example the irrigated slice of cropland scaled by the block’s stage of groundwater extraction. Shares partition the MWS area; what no system claims goes to “water bodies, unclassified and other land”. Thresholds: 15% for most, 10% for tank and pastoral, 8% for peri-urban. Socio-economic is a cross-cutting system present in every MWS and is not an area share. Community answers can shift shares (for example “little of the cropland is irrigated”).

## 19. Six settings that decide which rules apply
- Contexts
- Rainfall
- Semi-arid, dry or moist sub-humid, against district normals
- Aquifer
- Hard rock, alluvium, saline
- Terrain
- Plain, undulating, hilly
- Groundwater
- Block stage: safe, semi-critical, critical, over-exploited
- Canal
- A canal crosses the watershed, or not
- Cropping
- Single-season, under-sown, moderate, intensive
- knowledge/contexts.json. Rainfall uses CoRE precipitation rescaled to district normals (CS-68). Groundwater uses CGWB categories with their published 70/90/100% cut-offs. Contexts are both gates (a drought rule needs a rainfall-limited setting) and amplifiers. 22 context signals add finer settings: headwater position, rainfall reliability, institutions.

## 20. Existence of stresses are determined by signals
- Signals
- System · 23
- Where a rule is checked: farms irrigated from wells cover a tenth of the area.
- Stress · 68
- The evidence: block stage of groundwater extraction above 70%.
- Context · 22
- Settings and amplifiers: hard-rock aquifer, headwater position.
- 0 below threshold
- 0.5 at threshold (70%)
- 1 at severe (100%)
- Thresholds: published norms (CGWB, Drought Manual) where they exist, else pooled percentiles.
- knowledge/signals.json. A stress signal’s grade rises from 0 below its threshold to 0.5 at the threshold and 1 at its severe threshold. Example: s_soge_stage uses CGWB’s 70% (semi-critical) and 100% (over-exploited); where an absolute threshold is switched off it falls back to the 75th and 90th percentile of a pooled sample of districts. Pooling keeps thresholds stable across districts instead of re-ranking each district against itself.

## 21. Anatomy of a rule: E.g. groundwater over-extraction
- Causal pathways
- Part
- In this rule
- Applies where
- Farms irrigated from wells cover a tenth of the area
- Trigger
- Block stage above 70% plus a local reason (hard rock, intensive cropping, headwater, no canal or river); or falling water level with storage losses
- Intensity
- 0–100 from the strongest evidence, raised in hard rock; severe at 70
- Note
- A plain sentence naming the evidence it used
- Confidence
- High: pulls the prior less toward 0.5
- knowledge/causal_graph.json, rule groundwater.over_extraction. systems: sys_gw_users. trigger: (s_soge_stage and (ctx_hard_rock or ctx_high_ci or ctx_headwater or (ctx_no_canal and ctx_no_river) or s_wl_fall or s_dg_neg_years)) or (s_wl_fall and s_dg_neg_years). intensity: 100 × max(s_soge_stage, min(s_wl_fall, s_dg_neg_years)) × (0.75 + 0.25 × max(ctx_hard_rock, ctx_high_ci, ctx_headwater)). 28 such rules: 24 stresses and 4 opportunities. Status is triggered, not triggered, unknown (an input missing) or not applicable (system absent).

## 22. Agriculture
- System › observed stress › pathway
- Water security issues
- Groundwater over-extraction
- Recurrent kharif drought
- Rabi irrigation water falling short
- Unstable kharif sowing
- An observed stress shows only where its system is present, is flagged when any pathway is, and takes the highest intensity.
- knowledge/taxonomy.json. Five production systems: agriculture (water security, land and soil, waterbody, flood, agroforestry opportunity); livestock and commons (fodder, water, flood, fishery opportunity); forest (forest degradation); peri-urban (land pressure, flood); socio-economic, present everywhere (drinking water, multi-dimensional vulnerability, flood). Water security groups three families: groundwater (4 pathways), drought (2) and irrigation (2); four are shown.

## 23. Data set a prior; community answers move it
- Re-assessment
- Triggered
- Prior 0.60 to 0.90, rising with intensity
- Not triggered
- Prior 0.15 to 0.35, partial evidence counts
- Data missing
- Prior 0.40
- Each answer multiplies the odds by its likelihood ratio. The result, the posterior, is named by its band:
- unlikely
- uncertain
- likely
- confirmed
- Bands start at 0, 0.25, 0.5 and 0.8. A stress counts as present from 0.5.
- knowledge/questions.json, assessment. Lower-confidence rules have their prior pulled toward 0.5 (shrink 1.0, 0.8, 0.6 for high, medium, low), so answers move them further. A stress counts as present at a posterior of 0.5 or more: that is when it appears in the notes and drives scheme and intervention matches. For an observed stress the posterior is that of its most probable rule. Answers about systems (for example “little of the cropland is irrigated”) also shift the mix and re-check where rules apply.

## 24. Schemes, works and questions follow from what is present
- From reading to action
- Schemes · 58
- Listed when a scheme addresses a present stress, fits a present system, and its state and condition hold.
- Works · 58
- Suited or possible, by stress, system and setting; split into supply and demand side.
- Questions · 42
- Ranked must, useful or skip by how much an answer could change the reading.
- Each scheme lists the stresses it addresses (one direction only, so the link can’t drift); matching reads that list plus systems at or above their share, the state and any condition. Interventions carry where they suit and their evidence. Must-ask scores are shared with the Commons Connect forms, so the library and the atlas’s field-visit tab rank the same questions.

## 25. Type, water held, likely uses, rules
- Waterbodies
- Type
- From size, drainage position and catchment: farm pond, village pond, headwater pond, on-stream tank, canal-fed, river reach.
- Water held
- Share of its extent wet in kharif, rabi and summer, each year 2017–2025, and its status.
- Likely uses
- 5 roles scored 0–1: irrigation, drought protection, fishery, livestock, recharge.
- Rules · 11
- Siltation, poor retention, drought failure, water not reaching fields, fishery.
- knowledge/waterbody/. Bodies under the minimum area are dropped. Status says whether it holds water regularly, rarely or not at all. Roles read the zone of influence’s cropping, the home watershed’s irrigation share and the village profile. Rules are gated by type and role, use the same prior and likelihood-ratio re-assessment as watersheds, and carry schemes, works and questions. The November 2026 layers extend the series to 2025 and tie every zone of influence to its waterbody id.

## 26. A village reads through the watersheds it falls in
- Villages
- Its watersheds
- Each holding 10% or more of it, and always the largest, with share, intro note and triggered stresses.
- Its people
- Population, ST and SC shares and literacy from the Census.
- Its gaps
- Antyodaya themes rated low, and services that are far away.
- No stress rules of its own: questions and answers stay with each watershed.
- Village Atlas and analyse(kind="village"). The note counts each stress across the listed watersheds (“drinking water, in 4 of 4”). A village’s watersheds can lie in a neighbouring tehsil: those in an uncached tehsil are listed with an error until that tehsil is fetched. Villages across a district boundary are not listed by the API, a known gap.

## 27. Did desilting change how long a waterbody holds water?
- Impact assessment
- 1
- Recorded work and year
- 2
- Link by geometry
- 3
- 10 similar untreated nearby
- 4
- Weeks of water, before and after
- 5
- Verdict
- Work
- Estimate
- Verdict
- 3229891, 2024
- −0.8 weeks a year
- no change
- 3229973, 2023
- +13.6 weeks a year
- inconclusive: placebo
- Daund, Pune. Works come from the registry (data/registries/atecf_desilting.json). impact-link links each record by geometry over every cached waterbody tehsil (its point inside a waterbody, else the nearest within 100 m), so records whose place names did not resolve link too; names are only a check. Controls: 10 similar untreated waterbodies within 20 km. The effect compares weeks of water against the controls after the work with the gap before it. A placebo check flags works that were already pulling away before the work (3229973), making the result unsettled. Verdicts: likely gain, early sign, no change, loss, inconclusive, not assessable. Every linked work in a cached tehsil is assessed, but only the training sample (impact districts with role reference or test) drives averages across places, the review and the prediction model; other works are averaged within their own district. Full sample: 924 records, 488 assessable; the headline DiD averages +1.1 weeks a year.

## 28. New farm ponds, and predicting a new work
- Impact assessment
- Observed: new ponds
- A pond first wet in 2019 or later; cropping intensity of its zone before and after, against zones without one.
- +1.4
- points of cropping intensity, 9,605 ponds (lined +2.4)
- Predicted: a proposed work
- A lined farm pond in MWS 18_63286: about +2.5 points of cropping intensity.
- Desilting tank 3230063 with 5,000 m³: about +0.7 weeks a year.
- Predictions come with the range of similar works, which matters more than the point value.
- Observed effects up to 2022-23 by the imputation estimator (Borusyak, Jaravel and Spiess 2024): all farm ponds +1.4 points (95% range +0.9 to +1.8), lined +2.4, unlined +0.5; headwater ponds +3.0. Every pond of every cached tehsil is assessed, but the estimator's shared coefficients are fitted on the waterbody pools sample and published in knowledge/impact/farmpond_fit.json, so a district's estimates do not change when coverage districts are added. predict_impact uses the models in core_seft/models, refitted only by impact-farmpond --update-model (pools sample cached in full) and impact-model. The new-pond prediction places a site among assessed ponds of its type (here the middle fifth of 1,503, 0.8 to 2.9 points on average) and lists the most similar ones with their observed effect. One structure varies by about 20 points from year to year. Site features explain little of the desilting effect (R² 0.024), so its prediction stays close to the average of 593 works.

## 29. Choices that shape the results
- Data decisions
- Issue
- What the atlas does
- Boundary watersheds
- The API returns differing copies; one is kept, from the home tehsil
- Irrigation
- Greenness overstates it; scaled by block groundwater extraction
- Rainfall
- Smoothed in the API; rescaled to district normals
- Groundwater change
- Biased negative; pooled percentiles, not absolute levels
- Renumbering
- Waterbody ids changed in November 2026; works re-linked by location
- Full account in docs/core_stack_api_issues.md (CS-01 to CS-91) and the atlas Methodology tab. Boundary MWS: CS-63; irrigation: CS-70; rainfall: CS-68; groundwater: CS-67. Literacy thresholds are lowered because CoRE literacy counts children aged 0–6 (CS-69). Districts are computed independently, so a watershed crossing a district line is analysed in each district from that district’s copy: an open item. Likelihood ratios and many thresholds are expert judgement awaiting field calibration.

## 30. Watersheds › Explore: map, intro note and system mix
- The atlas: a watershed, its mix and its note
- Example atlas built from the example tehsils (python -m seft.cli examples; python -m seft.cli atlas). The right panel opens with the intro note, then the system mix with each system’s share and rule confidence, the context pills, observed stresses with their pathways and evidence, schemes, interventions and questions. The published atlas on claude.ai has all 40 districts.

## 31. Waterbody 4265298: type, note, water held each season, 2017–2025
- Waterbodies and villages
- Village Kapeta: its four watersheds and their stresses
- Waterbodies › Explore can filter to desilted waterbodies and new ponds; the Impact assessment tab lists recorded works with their verdicts and district averages. Villages › Explore outlines each watershed that holds at least a tenth of the village and lists them below the note.

## 32. Knowledge graph: drivers to outcomes; click a node for its evidence
- The knowledge graph and the field visit
- Commons Connect: what the atlas infers, then the must-ask questions
- Every rule, signal, scheme and question also has its own tab (System archetypes, Observed stresses, Interventions, Community questions, Schemes, Methodology, Data). The Commons Connect view lays out the landscape, resource-mapping and planning forms of Commons Connect, with each field ranked by how likely its answer is to change what the atlas infers; answers can be saved as JSON.

## 33. Build an atlas from a fresh clone
- Usage · the commands
- # the example tehsils, no API key
- python -m seft.cli examples
- python -m seft.cli atlas
- # more districts: watersheds, then waterbodies
- python -m seft.cli fetch && python -m seft.cli run
- python -m seft.cli wb-fetch && python -m seft.cli wb-run
- # impact: link works, estimate, new ponds
- python -m seft.cli impact-link
- python -m seft.cli impact-run --no-link
- python -m seft.cli impact-farmpond
- fetch and wb-fetch need CORE_STACK_API_KEY. Locations are in config/locations.json, config/waterbody/locations.json and config/impact/locations.json. Useful options: --examples (only the example tehsils), --force (download again), --merge (keep other districts’ bundles), --update-pools (recompute pooled percentiles: changes the knowledge pack), --source api (waterbodies from the Waterbody APIs v2 instead of GeoServer layers). add / wb-add --from FILE adds every district of another locations file; tehsils added to a pools district as coverage go under coverage_tehsils and stay out of its sample. impact-model refits the desilting prediction model. The README’s “Data and commands” section has every option.

## 34. One unit at a time: analyse and report
- Usage · the library
- from core_seft import Session
- s = Session(data_dir="data")
- r = s.analyse("mws", state="Jharkhand",
- district="Godda", uid="12_313813")
- print(r.intro_note, r.observed_stresses)
- # kinds: mws, waterbody, village, tehsil, district
- s.report("mws", ..., persona="officer").save("r.html")
- pip install core-seft. A Session keeps a data folder: a miss downloads the tehsil (fetch=True by default), computes the district and saves it, so later calls take a fraction of a second. analyse returns intro_note, identity, mix, context, notes, observed_stresses, pathways, schemes, interventions, questions, commons_connect and must_ask_summary. answers={question: option} re-assesses. report writes an HTML briefing for a persona: facilitator, expert or officer.

## 35. Every unit of a tehsil in one call
- Usage · the library
- M = s.tehsil_entities("mws", state="Jharkhand",
- district="Godda", tehsil="Basantrai")
- for m in M["entities"]:
- print(m["uid"], m["in_tehsil"], m["intro_note"])
- # kinds: "mws", "village", "waterbody" (or "wb")
- s.waterbodies("Jharkhand", "Godda", "Basantrai")
- Each row: intro note and the fields it is written from, stresses or rules with intensity, posterior and band. Basantrai: 14 watersheds, 85 villages, 211 waterbodies.
- tehsil_entities reads the district’s saved results, so the three calls take about 0.3, 0.4 and 1 second once the district is computed. MWS rows say in_tehsil: home or shared, home first. Questions and Commons Connect fields are left out; analyse one unit for those. waterbodies() lists the ids in a cache, largest first. These are in core-seft 0.4.4 and later.

## 36. One table across places, with its schema
- Usage · the library
- s.places() # every cached state, district, tehsil
- Y = s.table("mws", ["Godda", ("Maharashtra", "Pune", "Baramati")],
- grain="year", conditions=True, as_="polars")
- s.schema("mws", "year", "Godda") # unit, label, categories
- s.data("mws", ..., id="12_313813", detail=True)
- Grains: entity, year, season. Every row carries place, context and system shares; conditions=True adds each rule's outcome as columns.
- New in core-seft 0.5.4 and 0.5.5, built for apps and language-model agents. table() reads the same saved results as analyse(), across any mix of district, tehsil or state names; a micro-watershed crossing tehsils is one row with tehsil and tehsils. The year grain has every yearly series named as in SEFT expressions (hydro.precipitation, drought.moderate) plus crop_ts, irr_ts and dbl_ts; the season grain has hseas.* and swb.area by kharif, rabi and zaid. conditions=True adds <rule>__holds, __status, __intensity, __severity, __posterior and the signals that fired. Unknown places raise CacheMiss naming the closest cached ones; unknown columns raise UnknownColumn with the nearest names. Each district's table is saved and reused, so Godda and Pune load in under a second.

## 37. s.analyse("waterbody-impact", state="Maharashtra",
- Impact, prediction and site suitability
- district="Pune", tehsil="Daund", uid="3229891")
- s.predict_impact("desilting", ..., waterbody="3230063",
- volume_m3=5000)
- s.predict_impact("new_pond", ..., mws="18_63286",
- type="farm_pond", area_ha=0.3, lined=True)
- s.site_suitability({"slope_pct": 3, ...}, mws="18_63286")
- Recorded works come from the registry on GitHub; any other work is passed as intervention=.
- The first impact call downloads data/registries from GitHub (main) into the data folder; s.fetch_registries() checks for updates. Without a registry entry, pass intervention={"type": "desilting", "year": 2024, "volume_m3": 30736}. A tehsil or district call returns the average of its recorded works. site_suitability rates 19 structures for a site from slope, stream order, catchment, drainage distance, land use and soil; with a watershed it adds the predicted impact.

## 38. A briefing page for each reader
- Usage · reports
- Screenshot to add: a facilitator report.
- Run notebook 06_report, open notebooks/reports/ for MWS 12_313813, facilitator, and capture its first screen.
- Facilitator: plain notes, asks, Commons Connect next steps.
- Expert: evidence, recce sites, data gaps.
- Officer: NREGA works, people, underserved areas.
- s.report(kind, state=, district=, uid=, persona=).save(path). Maps are drawn from CoRE Stack layers in the browser; embed_maps=True puts the images in the file. Personas are configured in knowledge/report/personas.json: sections, how many stresses and numbers, and which text each stress uses. To fill the placeholder: in the repository run notebooks/06_report.ipynb, open the facilitator page it writes for MWS 12_313813 in notebooks/reports/, and screenshot the top of the page (intro note and first stress).

## 39. Saved once, refreshed when inputs change
- Usage · saved results
- s.status("Maharashtra", "Pune") # up to date, or why not
- s.recompute("Maharashtra", "Pune") # after editing knowledge/
- s.refresh("Maharashtra", "Pune") # download again
- s.fetch_registries() # newer works
- Each saved file records its tehsils, raw-file times and the hashes of the knowledge pack, the code and the registries. A mismatch triggers a recompute on the next call.
- Results live in <data_dir>/computed/<state>/<district>/{mws,waterbody}.parquet and impact.json.gz, with an in-memory layer on top inside a Session. Nothing needs clearing by hand: a re-fetched tehsil, a new tehsil in the cache, an edited knowledge pack, recomputed pools or a newer library each make the file out of date. Community answers are never saved; they re-score a copy.

## 40. Start with the examples, then add districts
- Where to find it, and what is open
- Find it
- Atlas on claude.ai · repository social-ecological-functional-types · pip install core-seft · notebooks 01–06
- Open items
- Watersheds across district lines · field calibration of thresholds and ratios · registries and waterbody geometry from the API
- Docs: the SEFT technical report (method, DPSIR reading, full rule listings, impact methods and prediction), README (Data and commands), docs/core-seft.md (library), docs/core-seft-plan.md, docs/core_stack_api_issues.md. Notebooks: 01 MWS, 02 waterbody, 03 district, tehsil and tehsil_entities, 04 fetch and knowledge, 05 impact and prediction, 06 reports. Open items: districts are computed independently, so a watershed crossing a district line is analysed twice and village links stop at the district; likelihood ratios and many thresholds are expert judgement; CoRE Stack has no API yet for the registry of works or for waterbody geometries.
