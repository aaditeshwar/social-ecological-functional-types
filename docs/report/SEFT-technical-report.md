# SEFT: Social-Ecological Functional Types for Watershed Diagnosis — Technical Report

Dec 9, 2026

## Abstract

SEFT (social-ecological functional types) reads each Indian micro-watershed as a mixture of farming and land-use systems. It then infers, from public satellite and census indicators, which stresses and opportunities those systems face, how strongly, and what to do about them. The framework sits on top of the CoRE Stack data platform (CoRE Stack, n.d.) and adds no new data collection. All of its reasoning lives in an editable knowledge pack of JSON files:

- 137 variables;
- 10 system archetypes and 6 context dimensions;
- 113 graded signals;
- 28 causal pathways nested under 5 production systems;
- 58 schemes, 58 interventions and 42 community questions.

The causal structure follows a Drivers–Pressures–State–Impact–Response (DPSIR) reading. Drivers and pressures are inferred from the indicators, state is read from them, and impacts are the outcomes the stress rules warn of. Responses are the schemes and works matched to each stress, plus the impact assessment of works already done. Each data-based finding is held as a prior probability that community answers revise through likelihood ratios. The same method extends to villages (through the watersheds they fall in) and to waterbodies (through type, likely uses and eleven rules).

For interventions, SEFT measures two kinds of effect from satellite series. For desilting, it estimates the change in weeks of water held, using matched difference-in-differences against untreated waterbodies. For new farm ponds, it estimates the change in cropping intensity around the pond, using an imputation event-study estimator. Fitted models then predict the effect of a proposed work.

The published atlas covers 40 districts in 8 states: 227 tehsils, about 18,000 micro-watersheds and 180,450 waterbodies. A ground-truth check on 145 labels gives balanced accuracy of 0.67–0.80 for the main agricultural pathways. The framework ships as the open-source `seft` pipeline, the `core-seft` Python library (version 0.5.5) and an interactive atlas.

## 1 Motivation

India spends large public budgets on watershed works through MGNREGA, PMKSY and state missions. Choosing where to work and what to build is still mostly done without a reading of the landscape's own data (Ministry of Rural Development, 2024). CoRE Stack now publishes more than 130 indicators per micro-watershed (MWS, typically 500–2,000 ha). They cover land use, seasonal cropping, a modelled water balance, drought weeks, groundwater assessment, soils, forests, surface water, NREGA works and village census data, all as yearly series since 2017 (CoRE Stack, n.d.). The data gap has narrowed; an interpretation gap has opened.

Three readers need that interpretation, each differently:

- **The landscape steward or facilitator** knows the place but not the data. They need a short reading to start a conversation with the community, and a list of what to verify. They work in field apps such as Commons Connect (Mehta et al., 2024).
- **The hydrology or ecology expert** needs the evidence behind each claim: which indicator crossed which threshold, how sure the inference is, and where to go on a recce.
- **The government officer** needs the key stresses in a block, the works that suit them, the schemes that pay for them, and where earlier works have or have not helped.

Indicator dashboards answer none of these directly. A reader confronted with 130 numbers per watershed cannot tell which matter in that setting. The same value can also mean different things in different systems. For example, a falling rabi water spread is a problem for a tank-irrigated village but irrelevant to a forest watershed. Purely statistical typologies, such as clusters of indicator profiles, group places but do not explain them. A clustering also changes whenever the sample changes, and cannot be argued with by a field worker.

SEFT takes a different route, informed by three lines of work:

- **Social-ecological functional types.** Vallejos et al. (2020) argue that a landscape is better described by the functions its people and ecosystems jointly perform than by land cover alone. SEFT keeps that idea but replaces their clustering with explicit, editable rules.
- **Social-ecological systems.** Ostrom (2009) frames outcomes as arising from interacting resource systems, users and governance. SEFT's production systems, contexts and institutional signals follow that decomposition.
- **DPSIR.** The Drivers–Pressures–State–Impact–Response chain (Smeets & Weterings, 1999; Kristensen, 2004) gives a vocabulary for causation that both scientists and administrators already use. SEFT's causal graph and rules are organised along it (Section 3).

The design goals that follow are:

1. **Explainable by construction.** Every inference names the signals it used, their values and thresholds, in plain language.
2. **Editable by domain experts.** All logic lives in JSON knowledge files, not code, and is versioned as a knowledge pack.
3. **Context-aware.** A rule applies only where its production system is present, and its thresholds and amplifiers depend on rainfall, aquifer, terrain and groundwater settings.
4. **Revisable by communities.** Data findings are priors, not verdicts. Answers from the field move them.
5. **Linked to action and its evaluation.** Stresses lead to schemes and works, and the effect of past works is measured from the same satellite series.

## 2 The framework

SEFT turns one micro-watershed's yearly indicators into a ranked reading in nine steps. Steps 3 to 7 are the same for every unit; villages and waterbodies reuse them with small changes (Sections 5.5 and 6).

1. **Fetch.** One CoRE Stack API call per tehsil returns every dataset for its micro-watersheds and villages. Waterbody layers and their zones of influence come from the Waterbody APIs v2 or the GeoServer layers. Everything is cached per tehsil, as GeoParquet by default.
2. **Indicators.** Datasets are joined per MWS and aligned on agricultural years 2017–24. 137 variables are computed, some as yearly series and most as scalars, for example the mean, trend, worst year or share of years.
3. **System mix.** Ten archetype formulas split the MWS area into shares of farming and land-use systems (Section 4). A socio-economic system is present everywhere, across those shares.
4. **Contexts.** Six context dimensions classify the setting: rainfall regime, aquifer, terrain, groundwater category, canal access and cropping regime.
5. **Signals.** 113 signals each compare one variable with a threshold and grade the result from 0 to 1. There are three kinds: 23 system signals (where a rule applies), 68 stress signals (the evidence) and 22 context signals (settings and amplifiers).
6. **Causal pathways.** 28 rules combine signals into a status (triggered, not triggered, not applicable, unknown) and an intensity from 0 to 100.
7. **Observed stresses.** Pathways roll up into observed stresses under each production system present.
8. **Response.** Schemes and interventions are matched to the stresses present, the systems and the state.
9. **Questions.** Community questions are ranked by how much their answer could change the reading. Answers re-assess both the system mix and the stresses.

![Figure 1. The SEFT pipeline: data, reasoning and response](figures/fig1.png)

*Figure 1. The SEFT pipeline: data, reasoning and response*

Every step reads the knowledge pack. Community answers loop back and re-score the mix and every rule.

### 2.1 Design principles

- **Rules, not code.** The expression language (`seft/expr.py`) evaluates JSON expressions over variables, signal grades and context classes. Domain experts change a threshold, a trigger or a note without touching Python.
- **Explicit uncertainty.** Each archetype and rule carries a confidence (high, medium, low) that says how directly CoRE Stack measures it. Confidence never scales a share or an intensity. It sets how firmly the data result is held before community answers.
- **Published, pooled thresholds.** Thresholds come from published norms where they exist, for example CGWB's 70/90/100% stages of extraction and the Drought Manual's dry-spell weeks (Department of Agriculture & Farmers Welfare, 2020). Elsewhere they are percentiles pooled over a fixed sample of eight districts: 4,598 MWS and 66,052 waterbodies, published in `pools.json`. A district is never ranked against itself, so adding districts does not move anyone's thresholds.
- **One reading, many front ends.** The pipeline writes saved results per district, stamped with input times and knowledge and code hashes. The atlas page, the `core-seft` library, the Commons Connect forms and the briefing reports all read those same results.

### 2.2 Units and how they link

The unit of analysis is the micro-watershed. A district has tehsils, and a micro-watershed can straddle tehsils. CoRE Stack returns a straddling MWS in each tehsil it touches, sometimes with different values. SEFT keeps one copy, from its home tehsil: the tehsil holding most of its village area. A village belongs to one tehsil and links to every MWS holding at least 10% of it, and always the largest. A waterbody belongs to the tehsil holding its centre, has one home MWS, and is matched one-to-one with its zone of influence by waterbody id.

## 3 A DPSIR reading of the watershed

SEFT's causal knowledge graph (`knowledge/causal_graph.json`) is organised along the DPSIR chain of the European Environment Agency (Smeets & Weterings, 1999). It has 36 nodes, typed as drivers, pressures, states and outcomes, and 87 signed edges. Each edge carries a mechanism, a condition, a confidence and its sources. The 28 stress rules are the operational paths through this graph: each rule is anchored to the state node it diagnoses. Schemes, works and the impact assessment of past works form the response.

![Figure 2. DPSIR elements and the SEFT objects that carry them](figures/fig2.png)

*Figure 2. DPSIR elements and the SEFT objects that carry them*

The top of each box names the graph nodes; the bottom names the SEFT objects that carry them. The 28 rules diagnose state, per production system present.

| DPSIR element | In SEFT | Nodes in the graph | How the data reach it |
| --- | --- | --- | --- |
| Drivers | Settings and external forces that a watershed cannot change in the short run | Monsoon variability, rainfall amount, aquifer type, terrain, canal import, river floods, market pull, population growth, livestock numbers, mining (10) | Context dimensions and context signals |
| Pressures | Human use that loads the resource | Well pumping, expansion of second-season cropping, canal seepage, clearing of tree cover, grazing, conversion to built-up, tank neglect, forest fires (8) | Stress signals on land-use change and cropping trends |
| State | Condition of the resource and the people | Groundwater storage, surface water, kharif soil moisture, landscape water use, tree cover, commons, soil and land, rising water table, soil nutrients, socio-economic deprivation (10) | Stress signals on levels, balances and shares, pooled where models are biased |
| Impact | Outcomes for livelihoods and well-being | Crop failure, reduced rabi cropping, well failure and debt, drinking-water risk, loss of forest livelihoods, distress migration, livestock water and fodder, fishery livelihoods (8) | What each rule's interpretation and public note warn of. These are checked through community questions, not measured |
| Response | What can be done, and whether it worked | Not graph nodes: 58 schemes, 58 interventions, 42 questions, and the impact assessment | Matched to triggered rules; effects of past works estimated from satellite series (Section 7) |

Two departures from a textbook DPSIR are deliberate:

- **Who experiences the state.** The same state, such as falling groundwater, is a stress for groundwater-irrigated farming and drinking water, but not for a forest system. So every rule is gated by the production systems present (the *system* role of its signals). DPSIR is thus read per social-ecological system, not per area.
- **Drivers as moderators.** Contexts both gate rules and amplify intensity. Hard rock, headwater position and high cropping intensity raise the intensity of groundwater over-extraction by up to a third, because each makes a given pressure more damaging. In DPSIR terms they are drivers that modulate the pressure–state link rather than act through it.

The response side closes the loop. A response is first *proposed*: schemes and works are matched to triggered stresses. It is then *verified*: community answers confirm or reject the stress. Finally it is *evaluated*: the impact module measures whether past works of the same kind changed water held or cropping (Section 7). In the atlas, the knowledge graph tab lets a reader click any node to see the indicators, rules and edges behind it.

![Knowledge graph tab of the atlas: drivers, pressures, states, stress rules and outcomes joined by causal links](figures/fig3.png)

*Figure 3. The atlas's knowledge graph tab. Clicking a node shows its indicators, rules and edges.*

## 4 System archetypes

A micro-watershed is a mixture of systems, not one type. SEFT estimates the share of its area under each of nine production-system archetypes plus a residual class, so that the shares add up to 100%. The socio-economic system (households, assets, institutions, access to work and credit) is present in every MWS and sits across the mixture rather than in it. Appendix A gives each archetype's formula, signatures, typical places and key stresses.

| Archetype | Short description | Present at | Confidence |
| --- | --- | --- | --- |
| Rainfed dryland farming | Single kharif crop (groundnut, cotton, soybean, millets) on semi-arid uplands | 15% | Medium |
| Rainfed sub-humid farming (rice) | Rainfed paddy; rabi largely fallow or on residual moisture | 15% | Medium |
| Groundwater-irrigated farming | Double cropping from dug wells and borewells | 15% | Medium |
| Canal-irrigated farming | Paddy, sugarcane or wheat in a canal command | 15% | Low |
| Tank- and pond-irrigated farming | Crops irrigated from tanks and ponds that hold water past the monsoon | 10% | Low |
| Forest and forest fringe | Natural forest used for produce, fuel, grazing and shifting cultivation | 15% | Medium |
| Orchards and farm trees | Tree cover on plains outside forests: orchards, plantations, groves | 15% | Low |
| Pastoral and commons livestock | Scrub and barren commons grazed by sheep, goats and cattle | 5% | Medium |
| Peri-urban and settlement | Built-up land and expanding settlements | 3% | High |
| Water bodies, unclassified and other land | Residual: water, commons not grazed, village settlement, unclassified | not a system | High |
| Socio-economic (cross-cutting) | The households of the MWS; not an area share | always | — |

### 4.1 How the mixture is estimated

The mixture is built from CoRE Stack's land-cover and cropping layers by a fixed sequence of splits (`knowledge/archetypes.json`):

1. **Land cover.** Split the MWS by mean 2017–24 land cover: cropland, tree cover, open commons (shrub and barren), built-up (last year) and water.
2. **Season.** Split cropland into kharif-only and non-kharif (cropped also in rabi or summer).
3. **Water source.** Attribute non-kharif cropping to a water source in fixed order: canal, then tanks, then groundwater, then residual moisture.
   - Canal weight is 0.5 for one crossing canal and 0.7 for two or more, because a crossing canal rarely commands the whole MWS.
   - Tank weight comes from the water spread still present in rabi, with an assumed command of 5 times the water spread, capped at 0.6.
   - Groundwater weight is scaled by the block stage of extraction. It ramps from 0 at 20% to 1 at 70%, since non-kharif greenness in a low-extraction block cannot be mostly well-irrigated.
   - The remainder is counted as rainfed.
4. **Rainfall.** Split rainfed cropland into dryland and sub-humid by rainfall rescaled to the district normal (all dryland below 900 mm, none above 1,300 mm).
5. **Tree cover.** Split it into natural forest and tree crops using three ramps: slope, Scheduled Tribe share and extent of tree cover.
6. **Commons and built-up.** Split commons into grazing land by the sheep-and-goat share of livestock. Split built-up land into peri-urban and village settlement by population density (the Census-town criterion of 400 persons/km²).
7. **Close to 100%.** Land left unclassified goes to the residual class. Overlaps are rescaled. Community answers then move share between archetypes without changing the total.

An archetype is *present* when its share reaches its threshold. Rules gated on a system check its presence, and scheme matching treats a system as relevant from 15%.

**Worked example.** MWS 12\_313813 in Basantrai, Godda (1,324 ha) is 64% groundwater-irrigated farming, 11% other land, 10% rainfed farming, 7% peri-urban, 4% trees and 4% pastoral. Its context is moist sub-humid, alluvium, plain, semi-critical groundwater and intensive cropping. Three stresses are likely: water security (intensity 60), drinking water (66) and waterbody (40). Six schemes match.

![Watershed atlas showing MWS 12_313813 in Basantrai: map, intro note and system mix table](figures/fig4.png)

*Figure 4. MWS 12\_313813 in the watershed atlas: map, intro note and the system mix with each archetype's share and rule confidence.*

## 5 Stresses, pathways and signals

SEFT reasons in a three-level hierarchy: production system, then observed stress, then causal pathway. A **causal pathway** is one rule over signals, such as groundwater over-extraction. An **observed stress** groups the pathways one system experiences, such as water security issues for agriculture. It is shown only where its system is present, is flagged when any of its pathways is, and takes the highest intensity among them. Of the 28 pathways, 24 are stresses and 4 are opportunities. Appendix B lists every pathway with its signals, trigger, intensity and public note.

| Production system | Observed stress | Pathways |
| --- | --- | --- |
| Agriculture (rainfed, irrigated, tank, tree crops) | Water security issues | Groundwater (4), drought (2), irrigation (2) |
|  | Land degradation and soil issues | Soil (2), productivity (3) |
|  | Waterbody issues | Tanks and ponds shrinking |
|  | Flood issues | Flood exposure |
|  | Agroforestry opportunity | Tree-based restoration |
| Livestock and commons | Fodder issues | Grazing pressure, commons degrading |
|  | Water issues | Water scarcity for livestock |
|  | Flood issues | Flood exposure |
|  | Fishery opportunity | Water bodies suited to fish culture |
| Forest | Forest degradation | Tree cover loss, fringe degradation, fire |
| Peri-urban | Land pressure | Farmland lost to built-up |
|  | Flood issues | Flood exposure |
| Socio-economic (every MWS) | Drinking water | Scarcity, salinity, mining |
|  | Multi-dimensional vulnerability | Multi-sector vulnerability |
|  | Flood issues | Flood exposure |

### 5.1 The 28 causal pathways

| Pathway | Kind | What it detects | Confidence |
| --- | --- | --- | --- |
| Groundwater over-extraction | Stress | Block extraction above 70% with a local reason to depend on wells, or a modelled groundwater deficit in most years | High |
| Irrigation expanding on a depleting aquifer | Stress | Double cropping rising while groundwater storage fell, with no canal | Medium |
| Water use exceeds rainfall | Stress | Evapotranspiration above rainfall over 2017–24 | Low |
| Groundwater recharge opportunity | Opportunity | Runoff available on a stressed hard-rock aquifer | Medium |
| Recurrent kharif drought | Stress | Frequent or long drought weeks in a rainfall-limited setting | High |
| Unstable kharif sowing | Stress | Kharif area swinging widely between years | Medium |
| Rabi irrigation water falling short | Stress | Rabi water spread dropping against kharif where double cropping is common | Low |
| Waterlogging risk in canal commands | Stress | Groundwater surplus on flat land in a canal command | Low |
| Tanks and ponds shrinking | Stress | Rabi water area falling and retention low | Low |
| Low soil nutrients | Stress | Two or more of N, P, K and organic carbon low over most cropland | Medium |
| Erosion risk on sloping farmland | Stress | Cultivated slopes with high runoff | Medium |
| Farmland going out of use | Stress | Farmland turning to scrub in an under-sown or single-season regime | Medium |
| Cropping intensity declining | Stress | Falling cropping intensity or cropped area | Low |
| Rice fallows | Opportunity | Rainfed paddy land left fallow in rabi | Medium |
| Farmland lost to built-up | Stress | Farm or tree land becoming built-up | Medium |
| Water scarcity for livestock | Stress | Dense livestock with little summer water | Low |
| Grazing pressure on commons | Stress | Livestock units per ha of commons far above carrying capacity | Medium |
| Commons degrading | Stress | Tree loss or browning in shrub commons, or edge loss | Low |
| Water bodies suited to fish culture | Opportunity | Water bodies large enough that keep water into summer | Low |
| Tree-based restoration | Opportunity | Land suited to wide-scale or mosaic restoration | Medium |
| Net loss of tree cover | Stress | Tree loss exceeding gain, or forest cleared for farms | Medium |
| Forest edges degrading | Stress | Loss or thinning at the forest fringe | Low |
| Frequent forest fires | Stress | Fire counts in the top 15% of the pool | Low |
| Multi-sector vulnerability | Stress | Two of six disadvantages overlap (ST/SC, literacy, NREGA, bank, SHG, housing) | Medium |
| Drinking water scarcity | Stress | Groundwater under pressure with little summer water or piped supply | Low |
| Saline groundwater | Stress | CGWB saline aquifer class | High |
| Mining near water sources | Stress | Mining sites recorded in the MWS | Low |
| Flood exposure | Stress | Monsoon water spreading over land | Low |

### 5.2 Signals and grades

A signal compares one variable with a threshold in the direction that is bad. Its **grade** is 0 below the threshold, 0.5 at it, and rises linearly to 1 at a severe threshold. A signal is *on* when its grade is at least 0.5. Missing data give an unknown signal.

Thresholds are chosen in a fixed order:

- **Published norms first.** For example, the stage of extraction uses 70% (semi-critical) and 100% (over-exploited) from CGWB (2017). Soil nutrients use the Soil Health Card ratings.
- **Context-specific values next.** For example, drought needs 3 weeks a season in semi-arid areas but 2 elsewhere.
- **Pooled percentiles last.** These cover indicators without a norm or with known bias. Modelled groundwater change, for instance, is biased negative, so its signals use the 75th and 90th percentiles of the 4,598-MWS pool.

### 5.3 Triggers, intensity and confidence

A rule has four parts: where it applies (system signals), a trigger (a Boolean expression over stress and context signals), an intensity (an expression over grades, scaled 0–100) and a public note. Triggers use `or` where any one symptom is enough. They use `and` where a stress is a co-incident change, or needs a setting. `ntrue(...) >= k` expresses "k of N" patterns. Unknown inputs propagate as unknown, so an `or` can still trigger but an `and` cannot.

Intensity is usually 100 times the grade of the strongest evidence, times an amplifier between 0.75 and 1 that rises with context. For groundwater over-extraction:

```latex
I = 100 \cdot \max\big(g_{\text{soge}},\ \min(g_{\text{deficit}}, g_{\text{neg\,years}})\big) \cdot \big(0.75 + 0.25 \cdot \max(g_{\text{hard rock}}, g_{\text{high CI}}, g_{\text{headwater}})\big)
```

A triggered rule is severe at intensity 70 or more. Intensity is computed whether or not the rule triggers, so partial evidence is visible.

### 5.4 Re-assessment with community answers

The data result is a prior probability that the stress is present. Triggered rules start at 0.60 to 0.90, rising with intensity. Rules not triggered start at 0.15 to 0.35, so partial evidence counts. Rules with missing data start at 0.40. Rule confidence then pulls the prior toward 0.5, by a shrink factor of 1.0, 0.8 or 0.6 for high, medium or low confidence:

```latex
p_0 = 0.5 + (p_{\text{base}} - 0.5)\cdot s_{\text{conf}}, \qquad \frac{p}{1-p} = \frac{p_0}{1-p_0}\cdot \prod_{a \in \text{answers}} LR_a
```

Each community answer multiplies the odds by its likelihood ratio. There are 42 multiple-choice questions: 7 about systems and 35 about stresses. The posterior is placed in a band: unlikely below 0.25, uncertain up to 0.5, likely up to 0.8, and confirmed above. A stress counts as present from 0.5; that is when it drives scheme and work matches. Answers about systems, such as "little of the cropland is irrigated", move archetype shares and re-run every gated rule. Questions are ranked *must ask*, *useful* or *skip* by how much their answer could change the reading. The Commons Connect field forms share that ranking.

![Commons Connect field visit for MWS 12_313813: what the atlas infers, likely and uncertain stresses, must-ask questions](figures/fig5.png)

*Figure 5. The Commons Connect view for MWS 12\_313813: what the atlas infers, likely and uncertain stresses, and the must-ask questions ranked by how much their answers could change the reading.*

### 5.5 Villages

Villages have no stress rules of their own. A village reads through the watersheds it falls in: each that holds at least 10% of it, and always the largest. It shows their intro notes and stresses, counted across them, for example "drinking water, in 4 of 4". To this it adds its own Census 2011 and Mission Antyodaya profile: population, ST and SC shares, literacy, development themes rated low, and services that are far away.

![Village atlas showing Kapeta with its four watersheds outlined and its intro note](figures/fig6.png)

*Figure 6. Village Kapeta (Basantrai) with the four watersheds it falls in. Its note counts each stress across them.*

## 6 Waterbodies

The waterbody atlas applies the same signal–rule–prior machinery to each surface waterbody. It swaps the system mix for a **type** and five **likely uses**. Its context comes from its home micro-watershed: rainfall, aquifer, terrain, archetype shares and drought years. Its own evidence is the share of its maximum extent that is wet in kharif (k), through rabi (kr) and through summer (krz), each year from 2017 to 2025. The zone of influence adds cropping around it.

**Types.** A waterbody's type comes from its size, its drainage position and its catchment (`knowledge/waterbody/types.json`):

| Type | Rule | Scope |
| --- | --- | --- |
| Farm pond | Off the drainage network, under 0.5 ha | In scope |
| Village pond | Off the drainage network, 0.5 ha or more | In scope |
| Headwater pond or check dam | On a first- or second-order stream | In scope |
| Small on-stream pond | Under 1 ha on a stream of order 3 or more | In scope |
| On-stream tank | 1 ha or more on a stream of order 3 or more | In scope |
| Canal-fed | On or fed by a canal | In scope |
| River reach | A wet stretch of river | In scope |
| Reservoir, large river | Spanning three or more MWS, or very large | Out of scope |

Waterbodies under 0.05 ha are dropped. Each waterbody also gets a status: *regular* (wet in 3 or more of 8 years), *rarely wet* or *new* (first wet in 2022 or later and wet since, mostly new farm ponds).

**Likely uses.** Five role scores from 0 to 1 say what the waterbody is probably used for: irrigation, kharif drought protection, fishery, livestock water, and recharge and domestic water. They are read from cropping in its zone of influence, the home MWS's irrigated share and its villages' Mission Antyodaya profile. Irrigation, for example, weighs double cropping in the zone of influence at 60%, the MWS's irrigated share at 20% and villages naming surface water as their irrigation source at 20%.

**Rules.** Eleven rules (9 stresses, 1 opportunity, 1 constraint) are gated by type and role:

- inflow shortfall;
- poor retention;
- shrinking or silting;
- stopped holding water;
- fails in drought years;
- water not reaching fields;
- no summer water for livestock;
- fishery candidate;
- too short-lived for fishery;
- short of canal water;
- river drying in summer.

They use 20 waterbody signals and link to 20 schemes and 19 community questions. Community answers about ownership or inflow reassign the type and re-score every rule, and stress answers update each rule's odds, as for watersheds.

**An external check.** The rules were compared with the Water Body Census fields that CoRE Stack matched to 4,441 waterbodies (Ministry of Jal Shakti, 2023), without using the census as an input. The census describes 2017–18, so it checks the starting state and the uses, not change since. For example, waterbodies the census records as never filling fail in drought years in 24% of cases, against 17–19% for those that fill.

![Waterbody atlas showing village pond 4265298 with its note, details and water-held chart for 2017 to 2025](figures/fig7.png)

*Figure 7. Village pond 4265298 near Susti: type, likely uses, rules and the share of its extent wet each season, 2017–2025. It held water 9 of 9 years, but fell from 35.6 weeks a year in 2017–20 to 21.1 in 2021–25, and the siltation and drought-failure rules fire.*

## 7 Impact assessment

The impact module measures whether works already done changed what the satellite series show. It covers two intervention types:

- **Desilting**, from a registry of recorded works (ATECF), measured as the change in how long a waterbody holds water.
- **New farm ponds**, detected from the series themselves, measured as the change in cropping around the pond.

Both use quasi-experimental designs against untreated comparison units, with placebo checks. Each work gets a verdict that is careful about what one structure's noisy series can show. Settings live in `knowledge/impact/settings.json` and `farmponds.json`, and every public note is template-driven.

### 7.1 Desilting: matched difference-in-differences on weeks of water

The design follows Singh et al. (2026), who matched desilted waterbodies to untreated ones on the same CoRE Stack series.

**Outcome.** Each season is about 17.3 weeks. A waterbody wet over its whole extent in all three seasons holds water 52 weeks a year:

```latex
W_{t} = 17.3 \cdot \frac{k_t + kr_t + krz_t}{100}
```

Rabi retention (kr/k) and summer retention (krz/k) are secondary outcomes, used only when the kharif fill is at least 10%. Hydrological years start in June. A work in year Y is done before the monsoon, so Y is its first post year.

**Linking.** Each registry record is linked to an atlas waterbody by geometry. The rule is the record's point inside a cached waterbody fragment, else the nearest fragment within 100 m, searched over every cached tehsil whose bounding box is near the record. Names are only a check: a link outside the named district is noted. Records get quality flags: far match, missing or implausible silt volume (more than 2 m of depth), type out of scope, below minimum area, unlinked. Flagged works are assessed but kept out of averages.

**Controls.** Up to 10 untreated waterbodies of the same type within 20 km, with at least 5 required. They are taken from outside the treated waterbody's MWS and more than 200 m from any waterbody treated in the same window. Controls are matched by Mahalanobis distance on log area, log catchment, stream order, pre-period rainfall, drought weeks, rabi retention and the weeks of water in each pre year (Stuart, 2010). Waterbodies treated later count as not-yet-treated controls.

**Estimators.** Four are reported. Difference-in-differences over all (at least 4) pre years is the headline:

```latex
\hat\tau_{\text{DiD}} = \big(\bar W^{T}_{\text{post}} - \bar W^{C}_{\text{post}}\big) - \big(\bar W^{T}_{\text{pre}} - \bar W^{C}_{\text{pre}}\big)
```

The other three are a rainfall-matched DiD that weights pre years with rainfall like the post years, a rainfall-matched post-minus-pre without controls, and a counterfactual model in the spirit of synthetic control (Abadie et al., 2010).

![Figure 8. The desilting design: difference-in-differences against matched controls (illustrative values)](figures/fig8.png)

*Figure 8. The desilting design: difference-in-differences against matched controls (illustrative values)*

**Verdicts.** Every untreated waterbody of the same district and type is run through the same pipeline as if treated in the same year (a sample of 200). This gives a reference distribution of effects under no treatment. A work is a likely gain at or above its 90th percentile and a likely loss at or below its 10th. Two conditions apply: the placebos (starts 2 and 3 years earlier) must fall within the reference's 25th–75th band, and the counterfactual must agree. Otherwise the verdict is inconclusive. Between those percentiles there is no detectable change. With only one post year, a gain or loss is shown as an early sign. Small waterbodies (under 0.5 ha), river reaches, canal-fed bodies and areas without a registry to screen controls get warnings.

**Averages and the training sample.** Works are averaged by state, district, tehsil, MWS, type, context and dominant system, with bootstrapped 95% ranges. A unit whose placebo estimates average a week or more, or whose placebo range excludes zero, is marked as a concern. Since December 2026 the analysis separates two groups of works:

- **Training sample.** These are the works of the impact districts with role *reference* or *test*. Only they feed averages across places, comparison groups beyond a district, the review and the prediction model.
- **Coverage works.** These are assessed the same way but averaged only within their own district, tehsil and MWS.

Adding coverage districts therefore never shifts the published averages or model.

**Results (full-sample review).** There are 924 records, of which 488 are assessable single or first windows. The headline DiD averages +1.1 weeks of water a year over unflagged works. The rainfall-matched DiD agrees in sign 85% of the time, and the counterfactual 92% of the time. Placebo DiD averages −0.01 weeks over 713 windows, which supports the design. Verdicts:

| Verdict | Works |
| --- | --- |
| No detectable change | 378 |
| Inconclusive | 57 |
| Likely gain | 25 |
| Early sign of gain | 13 |
| Likely loss | 11 |
| Early sign of loss | 9 |
| Not assessable (mostly no post year yet, or type out of scope) | 431 |

District means range from +4.0 weeks in Bid (95% range +2.1 to +6.0) to about −1.9 in Aurangabad.

### 7.2 New farm ponds: imputation event study on cropping

**Detection.** No registry exists, so new ponds are found in the series. A farm or headwater pond that first holds water from 2019 onward, and stays wet in at least 75% of years since, is taken as built in its first wet year. One condition applies: one of its earlier years must have been a normal year in which most waterbodies of its MWS were wet, so the pond was not simply dry.

**Outcome.** Cropping in the pond's zone of influence. Cropping intensity is the headline; rabi and summer cropping, multi-cropped and cropped shares are the others. Each is corrected after construction for the cropland the pond takes. The background is the MWS's cropping without other new ponds' fields.

**Estimator.** The headline is the imputation estimator of Borusyak et al. (2024). A model of untreated outcomes is fitted only on pond-years before each pond was built:

```latex
Y_{it}(0) = \alpha_i + \lambda_{d(i),t} + \beta\, B_{it} + \gamma\, D_{it} + \varepsilon_{it}, \qquad \hat\tau_{it} = Y_{it} - \hat Y_{it}(0)
```

Here α is the pond's baseline, λ a district-year effect, B the MWS background cropping and D the kharif drought weeks. A pond's effect averages its years up to 2022–23. Later years have few ponds left unbuilt, rest on the background, and are reported as early signs. The shared coefficients (β, γ and the pooled year effects used for thin district-years) are fitted on the waterbody pools sample and published in `knowledge/impact/farmpond_fit.json`. They are then held fixed, so a district's estimates do not change when coverage districts are added.

**Checks.**

- Same-district DiD against ponds not yet built, both simple and doubly robust with pond and MWS covariates (Callaway & Sant'Anna, 2021; Sant'Anna & Zhao, 2020).
- A placebo on the year before each pond appeared.
- The change against the MWS background.

**Lined and unlined.** The class is read from the pond's water after it first fills. A pond with summer water in most years over much of its area looks lined; one with little summer water looks unlined.

**Heterogeneity.** A cross-fitted random forest with BLP, GATES and CLAN tests which ponds gain most (Chernozhukov et al., 2018/2025; Wager & Athey, 2018).

**Results (full-sample review).** There are 20,257 farm ponds new since 2019; 9,605 were assessed in 35 districts.

| Ponds | Effect on cropping intensity up to 2022 (points) | 95% range |
| --- | --- | --- |
| All farm ponds | +1.4 | +0.9 to +1.8 |
| Lined | +2.4 | +1.3 to +3.3 |
| Unlined | +0.5 | −0.3 to +1.3 |
| Headwater ponds | +3.0 | +2.1 to +3.8 |

Effects are larger in drought years for headwater ponds (+8.2). The placebo is +0.2 (range −0.4 to +0.8). The heterogeneity forest finds real variation, with a BLP slope of 1.33 (SE 0.07). The highest-gaining fifth of ponds gains +8.1 points and the lowest loses 4.8. Pastoral share, prior cropping intensity and dryland share explain most of the variation.

### 7.3 Older structures

Structures wet since 2017 cannot be assessed by before-and-after. For them SEFT reports a cross-sectional measure. It takes the zone-of-influence-minus-MWS cropping gap. From it, it subtracts the same gap at sites where structures of that type were built later, measured before they were built. The result places an older structure among others of its type in its district.

The prediction models built on these assessments are described in Appendix C.

## 8 Implementation

SEFT is open source (repository `social-ecological-functional-types`). It has three parts, all reading the same knowledge pack and the same saved results, so a unit reads the same everywhere.

![Figure 9. Architecture: one knowledge pack, one set of saved results, many front ends](figures/fig9.png)

*Figure 9. Architecture: one knowledge pack, one set of saved results, many front ends*

**The pipeline (`seft`).** It is a command-line package:

- `fetch` and `wb-fetch` cache CoRE Stack data per tehsil;
- `run` and `wb-run` score watersheds and waterbodies;
- `impact-link`, `impact-run` and `impact-farmpond` assess works;
- `groundtruth` and `wb-census` evaluate the rules.

The raw cache is GeoParquet, laid out by entity (MWS, waterbody, village, tehsil) and grain (static, annual, sub-annual). Saved results are parquet per district. Each saved file carries a stamp: its tehsils and their fetch times, plus hashes of the knowledge pack, the code and, for impact, the registries. A file whose stamp no longer matches is recomputed when next needed, so no step needs clearing by hand.

Locations carry **roles**:

- `pools` is the eight-district sample over which percentile thresholds are computed.
- `groundtruth` marks districts compared with labels.
- `coverage` covers everything else, which is scored with the published pools and never moves them.

Tehsils added to a pools district as coverage are kept out of its sample.

**The library (`core-seft`, `pip install core-seft`, version 0.5.5).** A `Session` keeps a data folder. On a miss it downloads the tehsil, scores the district and saves it, so later calls take a fraction of a second.

| Call | Returns |
| --- | --- |
| `analyse(kind, ...)` | The full reading of one MWS, village, waterbody, tehsil or district: intro note, mix, context, stresses with evidence, schemes, works, questions; `answers=` re-assesses |
| `tehsil_entities(kind, ...)` | Every MWS, village or waterbody of a tehsil, one row each |
| `data(kind, ..., detail=)` | The scoring columns of one entity, with typed yearly series |
| `table(kind, places, grain=, conditions=)` | One flat table across places at grain entity, year or season, with rule outcomes as columns |
| `places()`, `schema(kind, grain)` | What is cached; every column with its unit, label, categories and expression |
| `report(kind, ..., persona=)` | An HTML briefing for a facilitator, an expert or an officer |
| `analyse("waterbody-impact", ...)`, `predict_impact(...)`, `site_suitability(...)` | Assessed impact of a recorded work; predicted impact of a proposed one; which of 19 structures suit a site |

**The atlas.** This is a single HTML page that reads the saved bundles. It has tabs for watersheds, waterbodies, villages, the impact assessment, the knowledge graph, every rule, signal, scheme and question, and a Commons Connect field-visit view. That view lays out the Commons Connect forms with each field ranked by how likely its answer is to change the reading. The published atlas covers 40 districts in 8 states: 227 tehsils, about 18,000 MWS and 180,450 waterbodies.

**Other consumers.** The knowledge-graph experiments in `grounded-knowledge-graphs` use `table()` and `schema()` to give language models a typed, documented view of the same data.

## 9 Validation

**Ground truth.** Field teams labelled 39 micro-watersheds in 32 tehsils with pathways known to be present or absent: 145 labels in all. The labels were made independently of the atlas rules. SEFT was scored against them twice:

- with its published pooled thresholds and production-system gates;
- with the 13 patterns of the CoRE Stack team's Signal\_Verification sheet, which is the rule set in production use (`knowledge/sheet_rules.json`).

Balanced accuracy (the mean of recall and specificity) is the headline, because label sets are small and unbalanced.

| Pathway | Labels | SEFT atlas | Sheet rules | SEFT fires in sample |
| --- | --- | --- | --- | --- |
| Drought | 23 | 0.80 | 0.75 | 32% |
| Soil degradation | 23 | 0.79 | 0.84 | 27% |
| Irrigation difficulties | 23 | 0.77 | 0.91 | 21% |
| Forest degradation | 12 | 0.69 | 0.75 | 37% |
| Low yield | 23 | 0.67 | 0.83 | 32% |
| Livestock decline (fodder) | 6 | 0.80 | 1.00 | 42% |
| Groundwater | 23 | 0.36 | 0.34 | 33% |

The main agricultural pathways reach 0.67–0.80. Removing the system gates lowers accuracy for irrigation (0.77 to 0.60) and forest (0.69 to 0.56), which supports gating rules by system. Both rule sets fail on groundwater. Only one groundwater label is positive, and the block-level stage of extraction flags most MWS in stressed blocks. Siltation, livestock water and vulnerability have three to six labels each, too few to judge.

The sheet rules score higher on several pathways, but they were tuned on these labels; the atlas rules were not. Every atlas change made after the check is logged with its effect on these labels and on firing rates across the 4,598-MWS sample (`docs/results/groundtruth/report.md`). The check therefore guides the rules but is not an independent test of them. New labels are needed for that.

**Water Body Census.** The waterbody rules were compared with census fields matched by CoRE Stack (Section 6). The census is not an input.

**Impact.** The impact estimates carry their own checks: placebo windows, a reference distribution from untreated waterbodies, agreement across estimators, and district-level placebo concerns (Section 7). The farm-pond method follows an earlier field-validated study in Northern India (Kaur et al., 2024). Desilting results are being compared with field observations from waterbody rejuvenation in Madhya Pradesh (Kaur, 2026).

## 10 Limitations and next steps

**Data limits that shape the results.** Each is logged as an issue for the CoRE Stack team (`docs/core_stack_api_issues.md`, CS-01 to CS-91):

- **Groundwater.** The modelled change is biased negative and has no baseflow or pumping term, so SEFT uses pooled percentiles rather than absolute levels.
- **Irrigation.** Non-kharif greenness overstates irrigation in sub-humid districts, so it is scaled by block extraction.
- **Rainfall.** Rainfall is smoothed in the API and is rescaled to district normals.
- **Village data.** Literacy counts children aged 0–6 in its denominator. Piped-water data predate the Jal Jeevan Mission.
- **Coarse inputs.** Block-level groundwater assessment and canal crossings are coarse proxies for MWS conditions.

**Method limits.**

- **Expert judgement.** Many thresholds and every likelihood ratio rest on expert judgement and await calibration against field data.
- **District boundaries.** Districts are computed independently, so a watershed crossing a district line is analysed in each district, and village links stop at the boundary.
- **No layering.** A stress does not yet modify another stress's result; the sheet's layering of one stress on another was not adopted.
- **Impact precision.** Impact estimates for single structures are noisy: one pond varies by about 20 points of cropping intensity from year to year. Desilting effects are poorly explained by site features (R² 0.024).

**Next steps.**

- New, independent ground-truth labels, and calibration of likelihood ratios from Commons Connect answers.
- An API for the registry of works and for waterbody geometries, so impact linking does not depend on files in the repository.
- Cross-district watersheds.
- Grounding the knowledge graph against literature for what-if questions.

## References

References follow APA style (7th edition). The knowledge pack cites further sources per rule (`knowledge/sources.json`, `knowledge/impact/references.json`).

Abadie, A., Diamond, A., & Hainmueller, J. (2010). Synthetic control methods for comparative case studies: Estimating the effect of California's tobacco control program. *Journal of the American Statistical Association, 105*(490), 493–505. https://doi.org/10.1198/jasa.2009.ap08746

Borusyak, K., Jaravel, X., & Spiess, J. (2024). Revisiting event-study designs: Robust and efficient estimation. *Review of Economic Studies, 91*(6), 3253–3285. https://doi.org/10.1093/restud/rdae007

Callaway, B., & Sant'Anna, P. H. C. (2021). Difference-in-differences with multiple time periods. *Journal of Econometrics, 225*(2), 200–230. https://doi.org/10.1016/j.jeconom.2020.12.001

Central Ground Water Board. (2017). *Report of the Ground Water Resource Estimation Committee (GEC-2015)*. Ministry of Water Resources, River Development and Ganga Rejuvenation, Government of India. https://cgwb.gov.in

Chernozhukov, V., Demirer, M., Duflo, E., & Fernández-Val, I. (2018, revised 2025). *Generic machine learning inference on heterogeneous treatment effects in randomized experiments* (NBER Working Paper No. 24678). National Bureau of Economic Research. https://arxiv.org/abs/1712.04802

CoRE Stack. (n.d.). *Commoning for Resilience and Equity: Layers and API documentation*. Retrieved December 9, 2026, from https://core-stack.org

Department of Agriculture & Farmers Welfare. (2020). *Manual for drought management* (Updated ed.). Government of India. https://agriwelfare.gov.in

Food and Agriculture Organization of the United Nations. (2011). *Guidelines for the preparation of livestock sector reviews* (Animal Production and Health Guidelines No. 5). FAO. https://www.fao.org/4/i2294e/i2294e00.pdf

Jain, M., Fishman, R., Mondal, P., Galford, G. L., Bhattarai, N., Naeem, S., Lall, U., Balwinder-Singh, & DeFries, R. S. (2021). Groundwater depletion will reduce cropping intensity in India. *Science Advances, 7*(9), eabd2849. https://doi.org/10.1126/sciadv.abd2849

Kaur, R. (2026). *Validating impact: Field observations from waterbody rejuvenation in Madhya Pradesh*. CoRE Stack. https://core-stack.org/validating-impact-field-observations-from-waterbody-rejuvenation-in-madhya-pradesh/

Kaur, R., Bansal, K., Garg, D., Sardana, R., Vishnubhatla, S., Agrawal, S., Kumari, S., Singla, P., & Seth, A. (2024). Assessing the impact of farm ponds on agricultural productivity in Northern India. In *Proceedings of the ACM SIGCAS/SIGCHI Conference on Computing and Sustainable Societies (COMPASS '24)*. ACM. https://doi.org/10.1145/3674829.3675085

Kristensen, P. (2004). *The DPSIR framework* \[Paper presentation\]. Workshop on a comprehensive/detailed assessment of the vulnerability of water resources to environmental change in Africa using river basin approach, UNEP, Nairobi, Kenya.

Mehta, S. A., Dutt, A., Tannirkulam, A., Singh, A. P., Verma, A., Singh, A., Sreenidhi, A., Nandi, A., & Seth, A. (2024). Initial observations from field testing of a digital participatory tool to improve water security in rural India. In *Proceedings of the ACM SIGCAS/SIGCHI Conference on Computing and Sustainable Societies (COMPASS '24)*. ACM. https://www.cse.iitd.ac.in/\~aseth/commons-connect-ictd2024.pdf

Ministry of Jal Shakti, Department of Water Resources, River Development and Ganga Rejuvenation. (2023). *Water bodies: First census, 2017–18* (All India and state reports). Government of India. https://jalshakti-dowr.gov.in

Ministry of Rural Development. (2024). *Samarthya: Technical manual for natural resource management works under MGNREGA*. Government of India. https://nrega.nic.in

Ostrom, E. (2009). A general framework for analyzing sustainability of social-ecological systems. *Science, 325*(5939), 419–422. https://doi.org/10.1126/science.1172133

Palanisami, K., & Easter, K. W. (2000). *Tank irrigation in the 21st century: What next?* Discovery Publishing.

Sant'Anna, P. H. C., & Zhao, J. (2020). Doubly robust difference-in-differences estimators. *Journal of Econometrics, 219*(1), 101–122. https://doi.org/10.1016/j.jeconom.2020.06.003

Shah, T. (2009). *Taming the anarchy: Groundwater governance in South Asia*. RFF Press and International Water Management Institute.

Singh, T., Gujar, S., Kaur, R., & Seth, A. (2026). *Use of satellite data for impact assessment of desilting interventions in waterbodies* \[Unpublished manuscript\]. IIT Delhi and Plaksha University.

Smeets, E., & Weterings, R. (1999). *Environmental indicators: Typology and overview* (Technical Report No. 25). European Environment Agency.

Stuart, E. A. (2010). Matching methods for causal inference: A review and a look forward. *Statistical Science, 25*(1), 1–21. https://doi.org/10.1214/09-STS313

Vallejos, M., Aguiar, S., Baldi, G., Mastrángelo, M. E., Gallego, F., Pacheco-Romero, M., Alcaraz-Segura, D., & Paruelo, J. M. (2020). Social-ecological functional types: Connecting people and ecosystems in the Argentine Chaco. *Ecosystems, 23*, 471–484. https://doi.org/10.1007/s10021-019-00415-6

Wager, S., & Athey, S. (2018). Estimation and inference of heterogeneous treatment effects using random forests. *Journal of the American Statistical Association, 113*(523), 1228–1242. https://doi.org/10.1080/01621459.2017.1319839

WRI India. (2023). *Atlas of forest and landscape restoration opportunities in India*. World Resources Institute India. https://wri-india.org

## Appendix A: System archetypes in full

Each archetype's share is an expression over CoRE Stack variables and the helper weights below (`knowledge/archetypes.json`). "Present at" is the share from which the system counts as present and its rules are checked.

| Archetype | Share formula | Present at | Signatures | Typical places | Key stresses | Confidence and why |
| --- | --- | --- | --- | --- | --- | --- |
| Rainfed dryland farming | `rainfed_crop * (1 - humid_w)` | 15% | kharif-only cropping; < 1200 mm rainfall; high drought weeks; low groundwater extraction or no well access | Ananthapur (groundnut), Udaipur (maize), dryland Amaravati (cotton-soybean), eastern Pune (Daund, Baramati uplands) | drought.kharif\_drought, drought.unstable\_sowing, soil.erosion, productivity.farmland\_abandonment, soil.nutrient\_deficiency, productivity.declining\_intensity, flood\_exposure | Medium: the kharif-only area is measured directly, but the residual part and the 900–1300 mm rainfall split are inferred. |
| Rainfed sub-humid farming (rice-based) | `rainfed_crop * humid_w` | 15% | sub-humid rainfall; low groundwater extraction; non-kharif greenness without canal, tank or well water | Godda, Koraput, upland Srikakulam | productivity.rice\_fallow\_opportunity, drought.kharif\_drought, soil.erosion, soil.nutrient\_deficiency, flood\_exposure | Medium: depends on the rainfall rescaling and on the residual weight, which is driven by block groundwater extraction. |
| Groundwater-irrigated farming (wells and borewells) | `f_crop * irr_share * gw_w` | 15% | non-kharif cropping; no canal; block stage of extraction ≥ 70% | Warud-Morshi oranges (Amaravati), Kadiri borewell belt (Ananthapur), Udaipur open-well belt, Pune, Ballia tube wells | groundwater.over\_extraction, groundwater.irrigation\_expansion, groundwater.water\_balance\_deficit, drinking\_water.salinity, drinking\_water.scarcity, productivity.declining\_intensity | Medium: non-kharif cropping is measured; its attribution to wells uses block-level extraction, which is coarser than the MWS. |
| Canal-irrigated farming | `f_crop * irr_share * canal_w` | 15% | canal crosses MWS; high non-kharif cropping; ET can exceed rainfall | Baramati, Indapur, Daund (Pune); Srikakulam plains; Jaypur (Koraput) | irrigation.waterlogging, groundwater.water\_balance\_deficit, flood\_exposure | Low: a canal line crossing an MWS does not tell which fields it commands, and tail-end fields often get no water. Missing canal data (Ballia) gives zero. |
| Tank- and pond-irrigated farming | `f_crop * irr_share * tank_w` | 10% | water bodies persisting into rabi; no canal | Srikakulam (tanks \~35% of irrigation), Udaipur, Godda (tanks largest source) | waterbody\_shrinkage, drought.kharif\_drought, irrigation.rabi\_water\_shortfall, fishery\_potential | Low: the command ratio of 5 is a rule of thumb (South Indian tanks range from about 2 to 8; Palanisami & Easter, 2000). |
| Forest and forest-fringe livelihoods | `f_forest * natural_w` | 15% | tree cover on hill slopes; high Scheduled Tribe share; low built-up | Melghat (Dharni, Chikhaldara), Western Ghats tehsils of Pune, Koraput, Sundarpahari (Godda), tribal mandals of Srikakulam, Udaipur hills | forest.tree\_cover\_loss, soil.erosion, forest.fringe\_degradation, forest.fire | Medium: tree cover is measured, but the land-cover class does not separate forest from orchards and plantations, so the split uses terrain and social proxies. |
| Orchards, plantations and farm trees | `f_forest * (1 - natural_w)` | 15% | tree cover on plains; not tribal; often with high groundwater extraction | Warud-Morshi (oranges), Kadiri (mango, sweet orange), Srikakulam (cashew, coconut) | groundwater.over\_extraction, agroforestry\_opportunity | Low: residual of the forest split; orchards on slopes or in tribal villages are counted as forest. |
| Pastoral and commons-based livestock | `f_commons * pastoral_w` | 5% | shrub/barren commons; high sheep-and-goat share of livestock | Ananthapur (3.9 M sheep), Udaipur (1.2 M goats) | fodder.grazing\_pressure, productivity.farmland\_abandonment, livestock\_water\_scarcity, fodder.commons\_degradation, flood\_exposure | Medium: commons are measured; their use for grazing is inferred from the village livestock census (FAO, 2011, livestock units), apportioned to the MWS by area. |
| Peri-urban and settlement | `f_built_last * urban_w` | 3% | built-up share; rising built-up; town-like population density | Haveli (Pune), Ballia and Godda towns, Amaravati city fringe | urban\_encroachment, flood\_exposure | High: built-up land is a direct land-cover class and density comes from the census. |
| Water bodies, unclassified and other land | `f_water_any + f_commons * (1 - pastoral_w) + f_built_last * (1 - urban_w)` | residual | — | — | — | High: residual class; not a production system. |
| Socio-economic system (cross-cutting) | not an area share | every MWS | ST and SC share, literacy (Census 2011); NREGA works; SHG membership, piped water and kuccha houses (Mission Antyodaya); distance to a bank branch | everywhere | drinking\_water.\*, multidimensional\_vulnerability, flood\_exposure | — |

**Helper weights.**

| Helper | Expression | Meaning |
| --- | --- | --- |
| Canal weight (`canal_w`) | `0.7 if n_canals >= 2 else (0.5 if n_canals == 1 else 0.0)` | Share of non-kharif cropping attributed to canal water when canals cross the MWS. A crossing canal does not mean the whole MWS is commanded (tail-end deprivation, distributary coverage), hence < 1. |
| Tank-irrigable area (`tank_irrigable`) | `5 * nz(swb_frac) * nz(swb_rabi_persist)` | Irrigable area from water bodies that still hold water in rabi, assuming a command of about 5 times the water spread. |
| Tank weight (`tank_w`) | `min(div(tank_irrigable, max(f_crop * irr_share, 0.02)), 0.6) * (1 - canal_w) * (1.0 if aquifer_class == 'Hard Rock' else 0.3)` | Share of non-kharif cropping attributed to tanks and ponds, capped at 0.6; down-weighted on alluvium, where shallow tube wells are cheap and large water bodies are mostly rivers and floodplain lakes. |
| Groundwater plausibility (`gw_plaus`) | `ramp(nz(soge_stage, 50), 20, 70)` | Plausibility that non-kharif cropping is groundwater-irrigated, from the block stage of extraction (0 at ≤ 20%, 1 at ≥ 70%). |
| Groundwater weight (`gw_w`) | `gw_plaus * (1 - canal_w - tank_w)` | Share of non-kharif cropping attributed to wells and borewells. |
| Residual-moisture weight (`resid_w`) | `max(1 - canal_w - tank_w - gw_w, 0)` | Rainfed second crops on residual moisture (rice-fallow pulses), long-duration kharif crops, or unexplained. |
| Sub-humid weight (`humid_w`) | `ramp(rain_norm, 900, 1300)` | Weight of the sub-humid rice-based system within rainfed cropland, from rainfall rescaled to the district normal. |
| Rainfed cropland (`rainfed_crop`) | `f_crop * (rainfed_share + irr_share * resid_w)` | Rainfed cropland as a share of the MWS. |
| Natural-forest weight (`natural_w`) | `max(ramp(f_hill + f_slopy, 0.15, 0.45), ramp(nz(st_share), 0.15, 0.5), ramp(f_forest, 0.3, 0.6))` | High on slopes, in tribal villages and where tree cover is extensive; low for scattered trees on plains. |
| Grazing weight (`pastoral_w`) | `0.4 + 0.6 * ramp(nz(small_rum_share, 0.15), 0.15, 0.5)` | Pastoral use within open commons; rises with the sheep-and-goat share of livestock units. |
| Peri-urban weight (`urban_w`) | `0.5 + 0.5 * ramp(nz(pop_density, 200), 400, 2000)` | Built-up land counts fully only where density is town-like (400 persons/km² is the census-town criterion). |

## Appendix B: Causal pathways in full

Each rule is listed from `knowledge/causal_graph.json` (knowledge pack 0.5.5) with five parts:

- where it applies (system signals);
- its trigger and intensity expressions over signals, where `_g` is a signal's grade;
- its severe level and confidence;
- the DPSIR node it diagnoses;
- its interpretation.

Signal definitions and thresholds are in `knowledge/signals.json`. Every rule also carries a rationale, sources and a plain-language public note shown in the atlas. Groundwater rules draw on CGWB (2017), Shah (2009) and Jain et al. (2021). Restoration uses the WRI India (2023) classes.

**Groundwater over-extraction** (`groundwater.over_extraction`, stress, high confidence, node `S_gw`)

- Applies where: `sys_gw_users`
- Trigger: `(s_soge_stage and (ctx_hard_rock or ctx_high_ci or ctx_headwater or (ctx_no_canal and ctx_no_river) or s_gw_deficit or s_dg_neg_years)) or (s_gw_deficit and s_dg_neg_years)`
- Intensity: `100 * max(s_soge_stage, min(s_gw_deficit, s_dg_neg_years)) * (0.75 + 0.25 * max(ctx_hard_rock, ctx_high_ci, ctx_headwater))`; severe at 70
- Interpretation: extraction exceeds or approaches recharge. Expect well failure, deeper borewells and reduced rabi area; in hard rock the fall is fast.

**Irrigation expanding on a depleting aquifer** (`groundwater.irrigation_expansion`, stress, medium, node `P_dbl`)

- Applies where: `sys_gw_irrigated`
- Trigger: `s_dbl_rising and s_dg_recent_loss and ctx_no_canal`
- Intensity: `100 * min(s_dbl_rising, s_dg_recent_loss) * (0.8 + 0.2 * ctx_hard_rock)`
- Interpretation: second-season cropping grows while groundwater is drawn down, with no imported water. Gains are likely temporary.

**Water use exceeds rainfall** (`groundwater.water_balance_deficit`, stress, low, node `S_et`)

- Applies where: `sys_irrigated`
- Trigger: `s_et_excess`
- Intensity: `100 * s_et_excess * (0.8 + 0.2 * ctx_no_canal)`
- Interpretation: the landscape evaporates more water than it receives as rain; without canal water this means mining storage.

**Groundwater recharge opportunity** (`groundwater.recharge_opportunity`, opportunity, medium, node `S_gw`)

- Applies where: `sys_gw_users`
- Trigger: `ctx_hard_rock and s_runoff_available and s_soge_stage`
- Intensity: `100 * min(s_runoff_available, s_soge_stage) * (0.8 + 0.2 * ctx_headwater)`
- Interpretation: runoff leaves the watershed while aquifers are stressed; check dams, percolation tanks and recharge shafts can help, with demand management.

**Recurrent kharif drought** (`drought.kharif_drought`, stress, high, node `S_soilm`)

- Applies where: `sys_cropland`
- Trigger: `(s_drought_weeks or s_drought_years or s_drought_worst or (s_dry_spells and ctx_semi_arid)) and ntrue(ctx_low_kharif_rain, ctx_runoff_loss, ctx_dry_year) >= 1`
- Intensity: `100 * max(s_drought_weeks, s_drought_years, s_drought_worst, min(s_dry_spells, ctx_semi_arid)) * (0.8 + 0.2 * max(s_dry_spells, ctx_headwater))`
- Interpretation: kharif crops repeatedly face moisture stress; expect yield loss, re-sowing and reliance on crop insurance and relief.

**Unstable kharif sowing** (`drought.unstable_sowing`, stress, medium, node `S_soilm`)

- Applies where: `sys_rainfed`
- Trigger: `s_kharif_min and s_kharif_cv and ntrue(ctx_low_kharif_rain, ctx_runoff_loss, ctx_dry_year) >= 2`
- Intensity: `100 * max(s_kharif_min, s_kharif_cv)`
- Interpretation: farmers leave land unsown in bad years, a sign of high risk and thin buffers.

**Rabi irrigation water falling short** (`irrigation.rabi_water_shortfall`, stress, low, node `S_swb`)

- Applies where: `sys_irrigated_cropland`
- Trigger: `(s_rabi_water_drop and ntrue(s_swb_shrinking or s_swb_rabi_trend, s_soge_stage or s_gw_deficit, ctx_no_canal and ctx_no_river, ctx_low_nrega_water) >= 1) and ctx_flat`
- Intensity: `100 * s_rabi_water_drop * (0.6 + 0.4 * max(s_swb_shrinking, s_swb_rabi_trend, s_soge_stage, s_gw_deficit, min(ctx_no_canal, ctx_no_river), ctx_low_nrega_water))`
- Interpretation: irrigated second-season cropping is exposed: surface water shrinks by rabi and there is no reliable fallback.

**Waterlogging and salinity risk in canal commands** (`irrigation.waterlogging`, stress, low, node `S_wt_rise`)

- Applies where: `sys_canal`
- Trigger: `s_gw_surplus and ctx_flat`
- Intensity: `100 * s_gw_surplus`
- Interpretation: canal water plus poor drainage can lift the water table into the root zone.

**Tanks and ponds shrinking or drying early** (`waterbody_shrinkage`, stress, low, node `S_swb`)

- Applies where: `sys_waterbodies`
- Trigger: `(s_swb_rabi_trend and s_swb_rabi_persist_low) or s_swb_rabi_trend_g >= 1 or s_swb_rabi_persist_low_g >= 1`
- Intensity: `100 * avg(s_swb_rabi_trend, s_swb_rabi_persist_low) * (0.8 + 0.2 * ctx_sloping)`
- Interpretation: water bodies hold less water, or dry before rabi: siltation, encroachment, broken supply channels or falling groundwater.

**Low soil nutrients** (`soil.nutrient_deficiency`, stress, medium, node `S_nutrients`)

- Applies where: `sys_cropland`
- Trigger: `ntrue(s_n_very_low, s_p_medium, s_k_medium, s_oc_low) >= 2`
- Intensity: `100 * avg(s_n_very_low, s_p_medium, s_k_medium, s_oc_low)`
- Interpretation: two or more major nutrients are low over most of the cropland.

**Erosion risk on sloping farmland** (`soil.erosion`, stress, medium, node `S_soil`)

- Applies where: `sys_cropland`
- Trigger: `ctx_sloping and s_runoff_high and s_cultivated`
- Intensity: `100 * min(s_runoff_high, s_cultivated) * (0.5 + 0.5 * ctx_sloping)`
- Interpretation: cultivation on sloping land with high runoff; priority for ridge-to-valley treatment and contour measures.

**Farmland going out of use** (`productivity.farmland_abandonment`, stress, medium, node `S_soil`)

- Applies where: `sys_cropland`
- Trigger: `s_farm_to_scrub and (ctx_under_sown or ctx_single_season)`
- Intensity: `100 * s_farm_to_scrub`
- Interpretation: cultivated land going out of use through erosion, salinity, water loss or abandonment.

**Cropping intensity declining** (`productivity.declining_intensity`, stress, low, node `O_yield`)

- Applies where: `sys_cropland`
- Trigger: `s_ci_decline or s_ci_fell or s_crop_area_decline`
- Intensity: `100 * avg(max(s_ci_decline, s_ci_fell), s_crop_area_decline) * (0.7 + 0.3 * max(s_soge_stage, s_drought_years, s_farm_to_scrub))`
- Interpretation: fewer crops per year or less land cropped; often the visible end of water or soil stress.

**Rice fallows** (`productivity.rice_fallow_opportunity`, opportunity, medium, node `O_rabi`)

- Applies where: `sys_rice_rainfed`
- Trigger: `s_low_ci or s_kharif_only`
- Intensity: `100 * (0.7 * max(s_low_ci, s_kharif_only) + 0.3 * min(s_low_ci, s_kharif_only))`
- Interpretation: after rainfed paddy, land stays fallow although residual moisture could support short-duration pulses or oilseeds.

**Farmland lost to built-up** (`urban_encroachment`, stress, medium, node `P_urban`)

- Applies where: `sys_peri_urban or sys_cropland_20`
- Trigger: `s_farm_to_built or s_built_trend`
- Intensity: `100 * max(s_farm_to_built, s_built_trend)`
- Interpretation: settlement expansion is taking farmland and drainage paths.

**Water scarcity for livestock** (`livestock_water_scarcity`, stress, low, node `S_swb`)

- Applies where: `sys_pastoral`
- Trigger: `s_livestock_dense and s_summer_water_low`
- Intensity: `100 * min(s_livestock_dense, s_summer_water_low) * (0.8 + 0.2 * max(ctx_headwater, ctx_no_river, ctx_low_nrega_water))`
- Interpretation: many animals and little surface water in summer; herders travel far or migrate for water.

**Grazing pressure on commons** (`fodder.grazing_pressure`, stress, medium, node `S_commons`)

- Applies where: `sys_pastoral`
- Trigger: `s_grazing_density`
- Intensity: `100 * s_grazing_density * (0.8 + 0.2 * s_commons_shrinking)`
- Interpretation: more animals than the commons can feed; expect degradation and fodder deficits.

**Commons degrading** (`fodder.commons_degradation`, stress, low, node `S_commons`)

- Applies where: `sys_pastoral`
- Trigger: `s_grass_tree_loss or s_shrub_tree_loss_ha or s_shrub_ndvi_decline or s_fringe_loss or (s_commons_shrinking and (s_livestock_dense or s_grazing_density))`
- Intensity: `100 * max(s_grass_tree_loss, s_shrub_tree_loss_ha, s_shrub_ndvi_decline, s_fringe_loss, min(s_commons_shrinking, max(s_livestock_dense, s_grazing_density)))`
- Interpretation: scrub and grassland commons are shrinking, losing trees or getting less green.

**Water bodies suited to fish culture** (`fishery_potential`, opportunity, low, node `S_swb`)

- Applies where: `sys_waterbodies`
- Trigger: `s_waterbody_extent and (s_swb_zaid_persist_high or (nknown(s_swb_zaid_persist_high) == 0 and s_swb_rabi_persist_high))`
- Intensity: `100 * min(s_waterbody_extent, max(s_swb_zaid_persist_high, 0.8 * s_swb_rabi_persist_high)) * (0.7 + 0.15 * ctx_shg_strong + 0.15 * ctx_swc_works)`
- Interpretation: water bodies hold water long enough for a fish crop.

**Tree-based restoration opportunity** (`agroforestry_opportunity`, opportunity, medium, node `S_tree`)

- Applies where: `sys_any`
- Trigger: `s_rest_wide or s_rest_mosaic_g >= 1`
- Intensity: `100 * max(s_rest_wide, 0.8 * s_rest_mosaic) * (0.7 + 0.15 * max(s_farm_to_scrub, s_ci_decline) + 0.15 * avg(ctx_plantation_works, ctx_shg_strong, ctx_fpo_access))`
- Interpretation: land suited to wide-scale restoration of degraded open land, or to mosaic trees on farms.

**Net loss of tree cover** (`forest.tree_cover_loss`, stress, medium, node `S_tree`)

- Applies where: `sys_trees`
- Trigger: `s_net_tree_loss or (s_forest_to_farm and s_net_tree_neg) or (sys_forest and s_gain_below_loss) or (s_forest_to_farm_rel and ctx_large_forest)`
- Intensity: `100 * max(s_net_tree_loss, min(s_forest_to_farm, s_net_tree_neg), min(sys_forest, s_gain_below_loss), min(s_forest_to_farm_rel, ctx_large_forest)) * (0.8 + 0.2 * ctx_mfp_dependent)`
- Interpretation: forest is cleared faster than it regrows; forest-dependent households lose produce, fuel and fodder.

**Forest edges degrading** (`forest.fringe_degradation`, stress, low, node `S_tree`)

- Applies where: `sys_forest`
- Trigger: `s_fringe_loss or s_farm_degradation`
- Intensity: `100 * max(s_fringe_loss, s_farm_degradation) * (0.8 + 0.2 * max(ctx_mfp_dependent, s_livestock_dense))`
- Interpretation: trees are lost or thinned along forest edges, where people and animals enter the forest.

**Frequent forest fires** (`forest.fire`, stress, low, node `S_tree`)

- Applies where: `sys_forest`
- Trigger: `s_fire_frequent`
- Intensity: `100 * s_fire_frequent`
- Interpretation: repeated fires degrade forest, kill regeneration and reduce forest produce.

**Multi-sector vulnerability** (`multidimensional_vulnerability`, stress, medium, node `M_social`)

- Applies where: `sys_socio`
- Trigger: `ntrue(s_st_share or s_sc_share, s_low_literacy, s_low_nrega, s_bank_far, s_low_shg, s_kuccha) >= 2`
- Intensity: `100 * avg(max(s_st_share, s_sc_share), s_low_literacy, s_low_nrega, s_bank_far, s_low_shg, s_kuccha)`
- Interpretation: several kinds of disadvantage overlap; raises the priority of any other stress in the MWS.

**Drinking water scarcity** (`drinking_water.scarcity`, stress, low, node `O_drinking`)

- Applies where: `sys_socio`
- Trigger: `(s_soge_stage or s_gw_deficit) and (s_summer_water_low or s_low_piped_water)`
- Intensity: `100 * avg(max(s_soge_stage, s_gw_deficit), max(s_summer_water_low, s_low_piped_water)) * (0.75 + 0.25 * max(ctx_hard_rock, ctx_headwater, s_swb_shrinking))`
- Interpretation: groundwater, the main drinking source, is under pressure and there is no reliable summer alternative.

**Saline groundwater** (`drinking_water.salinity`, stress, high, node `D_aquifer`)

- Applies where: `sys_socio`
- Trigger: `s_saline`
- Intensity: `60 * s_saline + 40 * s_saline * s_low_piped_water`
- Interpretation: groundwater unfit for drinking in parts of the aquifer; rainwater harvesting and piped supply matter more.

**Mining near water sources** (`drinking_water.mining`, stress, low, node `D_mining`)

- Applies where: `sys_socio`
- Trigger: `s_mining`
- Intensity: `60 * s_mining + 40 * s_mining * s_low_piped_water`
- Interpretation: mining may contaminate wells, streams and ponds with sediment, metals or acid drainage.

**Flood exposure** (`flood_exposure`, stress, low, node `D_flood`)

- Applies where: `sys_any`
- Trigger: `(s_kharif_water or s_water_any) and (ctx_alluvial_plain or (ctx_river and ctx_flat))`
- Intensity: `100 * max(s_kharif_water, s_water_any) * (0.8 + 0.2 * ctx_river)`
- Interpretation: seasonal water spread on flat land near rivers; likely flooding of kharif crops, settlements and grazing land.

Every rule is severe at intensity 70 or more.

## Appendix C: Impact prediction

The assessments of Section 7 are turned into predictions for proposed works. `core_seft.predict_impact` answers "what would this work likely do here?", and `site_suitability` answers "which works suit this site at all?". Both return a template-driven note beside the numbers. Both read models shipped with the library (`core_seft/models/`), so prediction needs no full sample on the user's machine.

### C.1 New ponds

**Model.** There is one random forest per structure type: farm pond and headwater pond, plus on-stream tank and village pond as exploratory types. Each forest has 100 trees, stored as plain arrays. The training targets are the per-pond imputation effects on cropping intensity measured by the atlas, for years up to 2022–23.

**Inputs.** The call needs a location: an existing `waterbody`, an `mws`, or a latitude and longitude. It also takes the structure's area and, if known, the zone-of-influence area, catchment, stream order and lining (for farm ponds). The MWS's cropping intensity before the pond, kharif drought weeks, contexts and archetype shares are looked up. Unknown sizes are set to the median of assessed structures and listed in the result's notes.

**Output.** Three things are returned:

- the predicted effect;
- the fifth of assessed structures it falls in, with that group's observed mean, 95% range and 10th–90th percentiles;
- the most similar assessed structures, from the same district first, with their observed effects.

A single pond's effect varies by about 20 points from year to year, so the group range matters more than the point value.

**Example.** A lined 0.3 ha farm pond in MWS 18\_63286 (Daund, Pune) is predicted to add about 2.5 points of cropping intensity. It falls in the middle fifth of 1,503 assessed farm ponds, whose effects average 0.8 to 2.9 points.

**Sample.** The model is refitted only by `impact-farmpond --update-model`. That refit uses the waterbody pools sample (pools districts, without their coverage tehsils) and is refused unless that sample is cached in full. The shared imputation coefficients (`knowledge/impact/farmpond_fit.json`) are refitted at the same time. Assessments in coverage districts use the published coefficients and never change the model.

### C.2 Desilting

**Model.** This is a linear model of the headline DiD effect on weeks of water, fitted on the assessable, unflagged works of the training sample: impact districts with role *reference* or *test*. Its predictors are waterbody size, depth of silt removed (volume divided by area), catchment, stream order, rainfall zone and type.

**Fit.** Site features explain little of the variation (R² = 0.024 over 593 works), so predictions stay close to the sample average. The result reports `range95_single`, the wide range expected for one work. For example, desilting tank 3230063 in Daund with 5,000 m³ is predicted to add about 0.7 weeks of water a year.

**Refit.** `impact-model` refits it, and refuses to do so unless every training district is cached; `--partial` overrides this. A partial build therefore never replaces the published model.

### C.3 Site suitability

`site_suitability` judges a site for each of the 19 structures in `knowledge/interventions.json`: farm ponds (including 5% and 30×40 models), check dams, percolation tanks, community ponds, trenches, gully plugs and others. Each structure's rules state accepted, partly accepted and rejected ranges of six inputs:

- slope;
- stream order;
- catchment area;
- distance to a drainage line;
- land use;
- hydrologic soil group.

These rules come from CoRE Stack's structure-suitability rules and published watershed manuals (Ministry of Rural Development, 2024). Each structure is rated suitable, suitable on the values given, partly suitable, not suitable or unknown. The result lists missing inputs and each rule with its basis.

Structures that match an assessed type (farm ponds, check dams as headwater ponds, community ponds as village ponds) also get the predicted impact from C.1. Point layers (slope, drainage distance, soil) are not fetched yet, so the caller passes them in.

## Appendix D: Contexts, signals and variables

**Context dimensions** (`knowledge/contexts.json`). The first matching class is taken. Rainfall uses CoRE Stack precipitation rescaled to the district normal. The groundwater classes follow CGWB's published stage-of-extraction limits.

| Dimension | Classes and definitions |
| --- | --- |
| Rainfall regime | Semi-arid (< 900 mm); dry sub-humid (900–1,300 mm); moist sub-humid or humid (≥ 1,300 mm) |
| Aquifer | Saline (CGWB saline class); alluvium; hard rock |
| Terrain | Hilly (hill slope and ridge ≥ 25%); undulating (plain < 60%); plain (plain ≥ 60%) |
| Groundwater category (block) | Over-exploited (> 100%); critical (90–100%); semi-critical (70–90%); safe (≤ 70%); saline |
| Canal access | A canal crosses the MWS; no canal |
| Cropping regime | Intensive (CI ≥ 1.5); under-sown kharif (CI < 1.5 and kharif sown < 85%); single-season (CI < 1.2, kharif fully sown); moderate (CI 1.2–1.5, kharif fully sown) |

**Signals** (`knowledge/signals.json`, 113 in all):

- **System signals (23)** check shares of the mix, for example `sys_gw_users` (groundwater-using systems ≥ 10%) and `sys_cropland` (cropland archetypes ≥ 10%).
- **Stress signals (68)** compare an indicator with a threshold in the bad direction.
- **Context signals (22)** mark finer settings and amplifiers, such as headwater position (no upstream MWS), hard rock, high cropping intensity, institutional strength (SHG coverage, NREGA works per 1,000 ha) and FPO access.

Each threshold signal lists its thresholds by context. The first matching one is used, and a pooled percentile is the fallback. The pooled values are in `knowledge/pools.json`, with their provenance: districts, tehsils, counts and fetch dates.

**Variables** (`knowledge/variables.json`, 137 in all), by group:

| Group | Variables | Examples |
| --- | --- | --- |
| Water | 23 | Mean rainfall, runoff ratio, groundwater balance as a share of rainfall, water-body share, rabi and summer persistence |
| Change | 16 | Trends in cropping intensity, double cropping, built-up, commons and water area |
| Society | 16 | ST and SC shares, literacy, kuccha houses, piped water, population density |
| Cropping | 15 | Cropping intensity, kharif-only share, double-cropped share, cropping series |
| Context | 13 | Rainfall rescaled to district normal, aquifer class, stage of extraction, number of canals |
| Institutions | 12 | NREGA works by category, SHG coverage, bank distance, FPO access |
| Land cover | 11 | Cropland, tree, commons, built-up and water shares |
| Soil | 9 | Shares of cropland low in N, P, K and organic carbon; hill and slope shares |
| Drought | 7 | Moderate and severe drought weeks, drought years, dry spells, worst season |
| Forest | 7 | Tree cover gain and loss, forest to farm, fringe loss, fires |
| Agriculture, climate, programmes, pressure | 8 | Livestock units, small-ruminant share, kharif rainfall share, restoration classes |

Each variable has an id, a label, a unit, a group, an expression over CoRE Stack datasets, and the CoRE Stack fields it reads. `core_seft.Session.schema()` returns the same metadata for every column of a table.
