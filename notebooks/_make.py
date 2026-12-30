"""Write the sample notebooks. Run: python notebooks/_make.py"""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def md(text):
    return ('markdown', text)


def code(text):
    return ('code', text)


def nb(cells):
    out = []
    for kind, text in cells:
        src = [x + '\n' for x in text.split('\n')]
        if kind == 'code' and src:
            src[-1] = src[-1].rstrip('\n')
        cell = {'cell_type': kind, 'metadata': {}, 'source': src}
        if kind == 'code':
            cell['execution_count'] = None
            cell['outputs'] = []
        out.append(cell)
    return {
        'nbformat': 4, 'nbformat_minor': 5,
        'metadata': {'kernelspec': {'display_name': 'Python 3', 'language': 'python', 'name': 'python3'},
                     'language_info': {'name': 'python'}},
        'cells': out,
    }


def write(name, cells):
    p = HERE / name
    p.write_text(json.dumps(nb(cells), indent=1), encoding='utf-8')
    print(p)


# Prefer the checkout over a pip install. Always put ROOT first and drop a
# cached core_seft (re-running the cell otherwise keeps the old module).
SETUP = '''import sys
import importlib
from pathlib import Path

p = Path.cwd().resolve()
ROOT = next((c for c in [p, *p.parents] if (c / "knowledge" / "manifest.json").exists()), p)
sys.path.insert(0, str(ROOT))
for _name in [k for k in list(sys.modules) if k == "core_seft" or k.startswith("core_seft.")]:
    del sys.modules[_name]
importlib.invalidate_caches()

from core_seft import Session
print("core_seft", __import__("core_seft").__version__, "from", __import__("core_seft").__file__)
'''


write('01_analyse_mws.ipynb', [
    md('# Analyse a micro-watershed\n\nUses the cached Godda district in this repo (`data/`). No network if that cache is present.\n\nSelect the **`.venv`** kernel (the one you `pip install`ed into), then **restart the kernel** after upgrading `core-seft`. A kernel that still has 0.1.0 will fail against knowledge pack 0.3.0.\n\n`r.intro_note` is the same short summary the atlas panel opens with (mix, context, likely stresses). `r.notes` are the observed stresses and opportunities; each observed stress is made of causal **pathways** (`r.pathways`). `s.data("mws", ..., id=)` dumps the scoring columns (the same names rules and signals read, including computed `share_*` and `ctx_*`).'),
    code(SETUP + '''
s = Session(data_dir=ROOT / "data", knowledge_dir=ROOT / "knowledge")
r = s.analyse("mws", state="Jharkhand", district="Godda", uid="12_313813", fetch=False)
print(r.identity)
print("intro_note:", r.intro_note)
print("mix", r.mix["dominant"], r.mix["shares"])
print("context", r.context)
print("notes", [(n["id"], n.get("type")) for n in r.notes])
print("observed stresses", [(o["id"], o.get("intensity"), o.get("positive")) for o in r.observed_stresses])
print("pathways on", [(p["id"], p.get("intensity")) for p in r.pathways if p.get("public_note")])
print("must-ask atlas", (r.must_ask_summary or {}).get("atlas"))
print("questions", [(q["id"], (q.get("must_ask") or {}).get("score"), (q.get("must_ask") or {}).get("band"), q["text"])
                   for q in r.questions])
print("schemes", [x["name"] for x in r.schemes[:8]])
print("interventions", [(x["fit"], x["name"]) for x in r.interventions[:8]])
print("knowledge", r.knowledge_version, "library", r.library_version)'''),
    code('''# Scoring columns: same names as in knowledge/variables.json, signals and mix (not the analyse envelope).
row = s.data("mws", state="Jharkhand", district="Godda", tehsil="Basantrai", id="12_313813", fetch=False)
print(row["f_crop"], row["rain_norm"], row["share_groundwater_irrigated"], row["ctx_aquifer"])
print("n columns", len(row), "dominant_system", row["dominant_system"])
full = s.data("mws", state="Jharkhand", district="Godda", tehsil="Basantrai", id="12_313813", fetch=False, detail=True)
print(full["years"], full["crop_ts"], full["lulc"]["cropland_area"][:3], full["hseas"]["et_kharif"][:3])'''),
    code('''# Community answers rebuild mix / stresses / works. The summary note follows.
r2 = s.analyse("mws", state="Jharkhand", district="Godda", uid="12_313813",
               answers={"sys_irrigated_share": "low"}, fetch=False)
print("intro_note after answers:", r2.intro_note)
print("answers", r2.answers_applied)
print("diff", r2.diff)
print("mix after", r2.mix["dominant"])
print("interventions after", [(x["fit"], x["name"]) for x in r2.interventions[:8]])'''),
    md("## A village\n\nA village lists every micro-watershed that holds at least 10% of its area, and always the largest, each with its summary; it also carries the village's development profile (Mission Antyodaya ratings, household figures, distances to services). Questions and answers stay with each micro-watershed."),
    code("""v = s.analyse("village", state="Jharkhand", district="Godda", uid=357120, fetch=False)
print(v.intro_note)
for m in v.mws:
    print(f"  {m['uid']}: {round(100 * m['share'])}% of the village, {m['area_ha']:.0f} ha, largest={m['largest']}, flagged: {[o['label'] for o in m['observed_stresses']]}")
dev = v.villages[0]["development"]
print("gaps (rated low):", dev["gaps"])
print("far:", dev["far"])"""),
])

write('02_analyse_waterbody.ipynb', [
    md('# Analyse a waterbody\n\nNeeds watershed datasets **and** `swb_layers.json.gz` for Godda in `data/raw` (both kept in git for the example tehsils). Ids are those of the CoRE Stack layers, renumbered in November 2026; `s.waterbodies("Jharkhand", "Godda", "Basantrai")` lists the ids in a cache.\n\nThe example is `4265298`, a 0.8 ha village pond at Susti in Basantrai (MWS 12_318701) that is shrinking and fails in drought years. `tehsil=` names the tehsil to download on a miss; the waterbody\'s own tehsil is the one that holds its centre.\n\n`intro_note` covers type, size, water presence, likely uses and stresses. `s.data("wb", ..., id=)` dumps waterbody variable names plus the home MWS columns. `kind="waterbody-impact"` (notebook 05) is a separate call: recorded works, or a supplied intervention, against similar untreated waterbodies.'),
    code(SETUP + """
s = Session(data_dir=ROOT / "data", knowledge_dir=ROOT / "knowledge")
r = s.analyse("waterbody", state="Jharkhand", district="Godda", tehsil="Basantrai", uid="4265298", fetch=False)
print({k: r.identity.get(k) for k in ("uid", "type_label", "status", "area_ha", "home_mws", "tehsil", "villages")})
print("intro_note:", r.intro_note)
print("roles", r.roles)
print("home mix", (r.mix or {}).get("dominant"))
print("notes", [n["id"] for n in r.notes])
print("schemes", [x["name"] for x in r.schemes[:8]])
print("interventions", [(x["fit"], x["name"]) for x in r.interventions[:8]])"""),
    code("""# Scoring columns: waterbody variables.json ids, plus home-MWS mws_*, share_* and ctx_*.
row = s.data("wb", state="Jharkhand", district="Godda", tehsil="Basantrai", id="4265298", fetch=False)
print(row["k_fill"], row["retention_kr"], row.get("mws_f_crop"), row.get("share_groundwater_irrigated"))
print("n columns", len(row), "type", row["type"], "status", row["status"])
full = s.data("wb", state="Jharkhand", district="Godda", tehsil="Basantrai", id="4265298", fetch=False, detail=True)
print(full["years"], full["k"], (full.get("zoi") or {}).get("cropping_intensity"))"""),
    code("""# Community answers re-assess its rules: villagers say it was desilted recently and still served most
# fields in the last drought, so neither stress holds up.
print([(q["id"], q["text"][:80]) for q in r.questions[:6]])
r2 = s.analyse("waterbody", state="Jharkhand", district="Godda", tehsil="Basantrai", uid="4265298", fetch=False,
               answers={"wbq_silt": "little", "wbq_drought": "enough"})
print("answers", r2.answers_applied)
print("notes after", [n["id"] for n in r2.notes])
print("intro_note after:", r2.intro_note)"""),
    code("""# A waterbody on a tehsil boundary: 4327904 is listed in Basantrai's layer but its centre lies in Pathargama,
# so it belongs to Pathargama (a 5.6 ha headwater pond that is silting up).
b = s.analyse("waterbody", state="Jharkhand", district="Godda", tehsil="Basantrai", uid="4327904", fetch=False)
print(b.tehsil, b.identity["type_label"], [n["id"] for n in b.notes])
print(b.intro_note)"""),
])

write('03_district_and_tehsil.ipynb', [
    md('# District then tehsil\n\nNo community answers. Tehsil rows on the district result are a drill-down list. Both kinds have an `intro_note` (size, mix, common stresses). Scoring columns for one MWS or waterbody are `s.data` (notebooks 01 and 02); a tehsil or district has no such row.\n\nA district needs every one of its tehsils. The repository ships four of Godda\'s nine (the example tehsils in `config/examples.json`), so with `FETCH = False` the district cell reports the miss; set `FETCH = True` with `CORE_STACK_API_KEY` set to download the other five (or run `python -m seft.cli fetch`).'),
    code(SETUP + '''from core_seft import CacheMiss
FETCH = False
s = Session(data_dir=ROOT / "data", knowledge_dir=ROOT / "knowledge")
try:
    d = s.analyse("district", state="Jharkhand", district="Godda", fetch=FETCH)
    print(d.identity)
    print("intro_note:", d.intro_note)
    print("mix", d.mix)
    print("context", d.context)
    print("top interventions", d.interventions[:8])
    print("tehsils", d.tehsils)
except CacheMiss as e:
    print("district skipped:", e)
t = s.analyse("tehsil", state="Jharkhand", district="Godda", tehsil="Basantrai", fetch=False)
print("tehsil intro_note:", t.intro_note)
print("tehsil mix", t.mix["dominant"], "n_mws", t.identity["n_mws"])
print("questions", t.questions)'''),
    md('## Every unit of a tehsil in one call\n\n`s.tehsil_entities(kind, state=, district=, tehsil=)` returns every micro-watershed (`kind="mws"`), village (`"village"`) or waterbody (`"waterbody"` or `"wb"`) of the tehsil, from the district\'s saved results: for a map or a list. Each row has the same `intro_note` as `analyse` for that unit, `note_fields` (the values the note is written from) and the stress or rule outputs. `status` is what the data say, `intensity` (0-100) how strongly, `posterior` the probability that the stress is present (from the data alone here, since no answers are given) and `band` its name: confirmed (0.8+), likely (0.5+), uncertain (0.25+), unlikely. Questions, Commons Connect forms and interventions are left out; `analyse` one unit for those.'),
    code('''M = s.tehsil_entities("mws", state="Jharkhand", district="Godda", tehsil="Basantrai", fetch=False)
print(M["kind"], M["n"], "MWS;", M["library_version"], M["knowledge_version"])
for m in M["entities"][:5]:
    print(m["uid"], m["mix"]["dominant"], [(o["label"], o["intensity"], o["band"]) for o in m["observed_stresses"]])
m = M["entities"][0]
print(m["intro_note"])
print("note_fields:", sorted(m["note_fields"]))
print("pathways:", [(p["id"], p["status"], p["intensity"], p["posterior"], p["band"]) for p in m["pathways"][:4]])
print("signals:", [(x["id"], x["on"], x["value"], x["threshold"]) for x in m["signals"][:4]])'''),
    code('''V = s.tehsil_entities("village", state="Jharkhand", district="Godda", tehsil="Basantrai", fetch=False)
print(V["n"], "villages")
v = V["entities"][0]
print(v["name"], v["uid"], v["population"])
print(v["intro_note"])
print([(x["uid"], round(x["share"], 2), [o["label"] for o in x.get("observed_stresses") or []]) for x in v["mws"]])'''),
    code('''import collections
W = s.tehsil_entities("waterbody", state="Jharkhand", district="Godda", tehsil="Basantrai", fetch=False)
print(W["n"], "waterbodies (largest first)")
print(collections.Counter(w["type"] for w in W["entities"]).most_common())
w = next(w for w in W["entities"] if any(r["on"] for r in w["rules"]))
print(w["uid"], w["type_label"], w["status"], w["area_ha"], "ha")
print(w["intro_note"])
for r in w["rules"]:
    if r["status"] != "not applicable":
        print(" ", r["id"], r["status"], "on" if r["on"] else "off", r["intensity"], r["band"], r["signals"])'''),
])

write('04_fetch_and_knowledge.ipynb', [
    md('# Fetch-on-miss and knowledge version\n\n`fetch=False` raises `CacheMiss` when the needed tehsil (or, for a district query, any of its tehsils) is not in `data_dir`. Fetch grain is tehsil except `kind="district"`, which downloads every tehsil. Keep `CORE_STACK_API_KEY` in the environment; do not put it in this file.'),
    code(SETUP + '''import tempfile
from core_seft import CacheMiss

empty = tempfile.mkdtemp()
s = Session(data_dir=empty, knowledge_dir=ROOT / "knowledge")
try:
    s.analyse("district", state="Jharkhand", district="Godda", fetch=False)
except CacheMiss as e:
    print("miss:", e)

s2 = Session(data_dir=ROOT / "data", knowledge_dir=ROOT / "knowledge")
r = s2.analyse("mws", state="Jharkhand", district="Godda", uid="12_313813", fetch=False)
print("knowledge_version", r.knowledge_version, "library_version", r.library_version)
print("intro_note:", r.intro_note)
row = s2.data("mws", state="Jharkhand", district="Godda", id="12_313813", fetch=False)
print("f_crop", row["f_crop"], "rain_norm", row["rain_norm"])
print("crop_ts", s2.data("mws", state="Jharkhand", district="Godda", id="12_313813", fetch=False, detail=True)["crop_ts"])
# s2.refresh_knowledge()   # copies the bundled pack into data_dir/knowledge
# Needs CORE_STACK_API_KEY and the network:
# s.analyse("district", state="Jharkhand", district="Godda", fetch=True)'''),
    md('## Saved results and refreshing them\n\nThe first request in a district computes its results over every cached tehsil and saves them in `data_dir/computed/<state>/<district>/` (`mws`, `waterbody`, `impact`), so later requests, in this or any later session, read them in about a second. Each file is stamped with what it was computed from (the raw files, the knowledge pack with its pools, the code); when any of these changes, the file is recomputed when next needed. `status()` shows the state, `recompute()` forces a rebuild, `refresh()` downloads the district again and rebuilds, `clear_memory()` empties the in-memory layer, and `analyse(..., recompute=True)` ignores the saved results for one call.'),
    code('''import json
print(json.dumps(s2.status("Jharkhand", "Godda"), indent=1))
# s2.recompute("Jharkhand", "Godda")          # rebuild from the raw cache and the current knowledge pack
# s2.refresh("Jharkhand", "Godda")            # download again (needs CORE_STACK_API_KEY), then rebuild
# s2.analyse("mws", state="Jharkhand", district="Godda", uid="12_313813", recompute=True)
s2.clear_memory()                              # the saved files stay'''),
])

write('05_impact_and_predict.ipynb', [
    md('# Predict impact and site suitability\n\n`site_suitability` only needs a dict of site values (no cache). `predict_impact` looks up the micro-watershed (or waterbody) in `data_dir`: Daund (Pune), one of the example tehsils kept in git, otherwise the cell prints the miss.\n\n`kind="waterbody-impact"` on `analyse` is the **observed** effect of a recorded work. `predict_impact` is the **expected** effect of a proposed pond or desilting, from the models in `core_seft/models`.'),
    code(SETUP + '''from core_seft import CacheMiss, CoreSeftError

s = Session(data_dir=ROOT / "data", knowledge_dir=ROOT / "knowledge")

# Rules only: no fetch, no model.
rows = s.site_suitability({
    "slope_pct": 3, "stream_order": 2, "catchment_ha": 4,
    "drainage_distance_m": 100, "land_use": "single kharif", "soil_group": "C",
})
print([(x["structure"], x["verdict"]) for x in rows[:8]])
print("n structures", len(rows))'''),
    code('''# Predicted cropping-intensity gain of a new lined farm pond. Needs a cached MWS (Daund, Pune: an example tehsil).
try:
    p = s.predict_impact("new_pond", state="Maharashtra", district="Pune", mws="18_63286",
                         type="farm_pond", area_ha=0.3, lined=True, fetch=False)
    print("predicted pp", p["predicted"])
    print("group", p["group"])
    print("similar", p["similar"][:3])
    print("caution:", p.get("caution"))
except (CacheMiss, CoreSeftError, FileNotFoundError, KeyError) as e:
    print("predict new_pond skipped:", type(e).__name__, e)'''),
    code('''# Desilting: needs an existing waterbody and volume_m3. 3230063 is a 7.6 ha on-stream tank in Daund that is
# silting up and has no recorded work.
try:
    d = s.predict_impact("desilting", state="Maharashtra", district="Pune", tehsil="Daund",
                         waterbody="3230063", volume_m3=5000, fetch=False)
    print("predicted weeks", d["predicted"], "range95_single", d.get("range95_single"))
    print(d.get("note"))
except (CacheMiss, CoreSeftError, FileNotFoundError, KeyError, TypeError) as e:
    print("predict desilting skipped:", type(e).__name__, e)'''),
    md('## Observed impact of desilting\\n\\nThe works recorded in `data/registries/` (the library downloads them from the repository on GitHub when a data folder has none) are compared with similar untreated waterbodies nearby, before and after the work. Daund has six recorded works: `3229891` (an 8.3 ha tank at Bhandgaon, desilted in 2024) and `3229973` (a 1.1 ha headwater pond at Bharatgaon, desilted in 2023) are two of them.'),
    code('''for uid in ("3229891", "3229973"):
    try:
        imp = s.analyse("waterbody-impact", state="Maharashtra", district="Pune", tehsil="Daund", uid=uid, fetch=False)
        print(uid, "source:", imp.get("source"), imp.get("message") or "")
        for rec in imp.get("records") or []:
            print("  verdict:", rec.get("verdict"))
            print("  ", rec.get("note"))
    except (CacheMiss, CoreSeftError, FileNotFoundError, KeyError) as e:
        print("waterbody-impact skipped:", type(e).__name__, e)
# A work not in a registry is passed in (here the same Bhandgaon work, as a check):
# s.analyse("waterbody-impact", state="Maharashtra", district="Pune", tehsil="Daund", uid="3229891",
#           intervention={"type": "desilting", "year": 2024, "volume_m3": 30736}, fetch=False)'''),
    code('''# Observed impact of registered works in a tehsil (the first call in a district computes and saves its results; later calls read them).
try:
    imp = s.analyse("waterbody-impact", state="Maharashtra", district="Pune", tehsil="Daund", fetch=False)
    if isinstance(imp, dict):
        avg = imp.get("average") or {}
        print("n", avg.get("n"), "note:", avg.get("note"))
        print([(r["wb_id"], r["type"], r["verdict"]) for r in imp.get("records") or []])
except (CacheMiss, CoreSeftError, FileNotFoundError, KeyError) as e:
    print("waterbody-impact skipped:", type(e).__name__, e)'''),
    md('## Observed impact of new farm ponds\\n\\nNew ponds (first wet in 2019 or later) were assessed by `impact-farmpond`: the cropping intensity of their zone of influence before and after, against similar zones without a new pond. The library does not list them one by one (the atlas does), but `predict_impact("new_pond")` returns the most similar assessed ponds with their observed effect, and the group it falls in.'),
    code('''try:
    p = s.predict_impact("new_pond", state="Maharashtra", district="Pune", tehsil="Daund", mws="18_63286",
                         type="farm_pond", area_ha=0.3, lined=True, fetch=False)
    print("assessed farm ponds in the model:", p["model"]["n"])
    for x in p["similar"][:5]:
        print(f"  {x['waterbody']} ({x['district']}): first wet {x['first_wet']}, {x['lining']}, observed {x['effect']:+.1f} points of cropping intensity")
except (CacheMiss, CoreSeftError, FileNotFoundError, KeyError) as e:
    print("new_pond skipped:", type(e).__name__, e)'''),
    code('''# Site + predicted impact together, when the MWS is cached.
try:
    both = s.site_suitability(
        {"slope_pct": 3, "stream_order": 2, "catchment_ha": 4,
         "drainage_distance_m": 100, "land_use": "single kharif", "soil_group": "C"},
        state="Maharashtra", district="Pune", mws="18_63286", area_ha=0.3, fetch=False,
    )
    with_pred = [x for x in both if x.get("impact")]
    print("with predicted impact", [(x["structure"], x["verdict"], (x.get("impact") or {}).get("predicted")) for x in with_pred[:5]])
except (CacheMiss, CoreSeftError, FileNotFoundError, KeyError) as e:
    print("site_suitability+predict skipped:", type(e).__name__, e)'''),
])

write('06_report.ipynb', [
    md("""# Reports for micro-watersheds and waterbodies

`report()` calls `analyse` (same scoring, same `answers=`) and returns a page spec plus HTML for one of three readers (`knowledge/report/personas.json`):

| Persona | Who | What the report carries |
|---|---|---|
| `facilitator` | Landscape steward: knows the area, limited data literacy; starts the conversation with the community and then works in Commons Connect | Plain text on what people may be living with (no thresholds or signal ids), one number per stress, *Ask the village* under each stress, works split into supply side and demand side, and **Next steps in Commons Connect**: geotag the water assets, mark the ones that need maintenance (numbered on a map), find sites for new structures with the site rules, the fields to fill first. |
| `expert` | Hydrology or ecology expert preparing a visit and advising donors | **Hydrogeology at a glance** (setting and water balance against the tehsil), every pathway with the signals that fired, their thresholds and the rationale, **Recce sites** (waterbodies whose record triggered a rule, numbered on a map), **What to ask on the visit**, strategies with the pathways they address, siting, cautions and where they have worked, and **Data gaps**. |
| `officer` | Block or district officer | Key stresses with their spread in the tehsil, works with the schemes that fund them, **NREGA works already done** (by category, per 1,000 ha against the tehsil, by year, and the geotagged assets on a map), who lives here with Mission Antyodaya household figures, and **Underserved areas in the tehsil**. |

Maps show only the land a stress is likely to hit (land-use classes, clipped to terrain where that matters), chosen by the signals that fired. They are WMS images from `geoserver.core-stack.org:8443`. With `embed_maps=True` the report fetches each image once and puts it in the HTML, so the file shows its maps offline, by e-mail and in previews that block outside images; run that where port 8443 is reachable. The HTML never includes the API key."""),
    code("""import sys
import importlib
from pathlib import Path

p = Path.cwd().resolve()
ROOT = next((c for c in [p, *p.parents] if (c / "knowledge" / "manifest.json").exists()), p)
sys.path.insert(0, str(ROOT))
for _name in [k for k in list(sys.modules) if k == "core_seft" or k.startswith("core_seft.")]:
    del sys.modules[_name]
importlib.invalidate_caches()

from core_seft import Session
print("core_seft", __import__("core_seft").__version__, "from", __import__("core_seft").__file__)

s = Session(data_dir=ROOT / "data", knowledge_dir=ROOT / "knowledge")
OUT = ROOT / "notebooks" / "reports"          # generated pages (not committed)
OUT.mkdir(parents=True, exist_ok=True)
EMBED = True        # put map images in the HTML; needs geoserver.core-stack.org:8443 from this machine
FETCH = False       # True to refresh CoRE Stack data (needs the API key)"""),
    md("## One micro-watershed, three readers"),
    code("""ARGS = dict(state="Jharkhand", district="Godda", tehsil="Basantrai", uid="12_313813", fetch=FETCH)
pages = {}
for persona in ("facilitator", "expert", "officer"):
    pg = s.report("mws", persona=persona, embed_maps=EMBED, map_timeout=20, **ARGS)
    pages[persona] = pg
    d = pg.to_dict()
    print(f"== {persona}: {d['persona_label']}   maps embedded: {d.get('embed_stats')}")
    for c in d["chapters"]:
        flag = " [see more]" if c.get("collapsed") else ""
        maps = [m.get("layer_id") for m in (c.get("maps") or [])]
        maps += [f"{p['id']}->{m.get('layer_id')}" for p in (c.get("pathways") or []) for m in (p.get("maps") or [])]
        extra = []
        if c.get("groups"):
            extra.append("groups: " + "; ".join(g["title"] for g in c["groups"]))
        if c.get("table"):
            extra.append(f"table: {len(c['table']['rows'])} rows")
        if c.get("asks"):
            extra.append(f"asks: {len(c['asks']['items'])}")
        print(f"  {c['id']}{flag}: {c.get('title')}  maps={maps or '-'}  {'  '.join(extra)}")
print()
print("intro note (shown once, at the top):", pages["facilitator"].to_dict()["intro_note"][:200], "...")"""),
    md("### What the facilitator and the expert read about the same stress"),
    code("""def chapter(pg, cid):
    return next((c for c in pg.to_dict()["chapters"] if c["id"] == cid), None)

for persona in ("facilitator", "expert"):
    c = chapter(pages[persona], "agriculture.water_security")
    if not c:
        print("water security did not fire"); break
    print(f"--- {persona}")
    print(c.get("prose"))
    for p in c.get("pathways") or []:
        print(f"  * {p['title']}: {(p.get('prose') or '')[:200]}")
        for st in p.get("stats") or []:
            print(f"      {st['label']}: {st['value']}" + (f"  ({st['hint']})" if st.get("hint") else ""))
    if c.get("asks"):
        print("  Ask the village:", c["asks"]["items"])"""),
    code("""ft = chapter(pages["facilitator"], "field_tasks")
for g in ft["groups"]:
    print(g["title"])
    if g.get("prose"):
        print("   ", g["prose"])
    for it in g.get("items") or []:
        print("    -", it["name"], "|", (it.get("what") or it.get("where") or "")[:100])"""),
    code("""for cid in ("nrega", "underserved"):
    c = chapter(pages["officer"], cid)
    print("==", c["title"]); print(c.get("prose"))
    t = c.get("table") or {}
    print(" | ".join(t.get("columns") or []))
    for row in t.get("rows") or []:
        print(" | ".join(str(x) for x in row))
    print()"""),
    md("## Write the pages\n\nOne file per unit and persona in `notebooks/reports/`. Open them in a browser; with `EMBED = True` they also show their maps offline."),
    code("""MWS = [
    ("12_313813", "Basantrai", "groundwater-irrigated, drinking water, waterbodies"),
    ("12_317826", "Basantrai", "kharif drought"),
    ("12_315443", "Pathargama", "rabi shortfall, drinking water, waterbody"),
    ("12_301208", "Sundarpahari", "forest degradation"),
]
WB = [
    ("4264202", "village pond: siltation, fishery"),
    ("4263446", "canal-fed: siltation / fishery"),
    ("4327869", "canal tail shortfall"),
    ("4265201", "river dry-season loss"),
]
written = []
for uid, teh, why in MWS:
    for persona in ("facilitator", "expert", "officer"):
        pg = s.report("mws", state="Jharkhand", district="Godda", tehsil=teh, uid=uid, persona=persona,
                      fetch=FETCH, embed_maps=EMBED, map_timeout=20)
        out = pg.save(OUT / f"mws_{uid}_{persona}.html", embed=False)
        written.append(out)
    print("mws", uid, why, "->", f"mws_{uid}_*.html", pg.to_dict().get("embed_stats"))
for uid, why in WB:
    for persona in ("facilitator", "expert", "officer"):
        pg = s.report("waterbody", state="Jharkhand", district="Godda", uid=uid, persona=persona,
                      fetch=FETCH, embed_maps=EMBED, map_timeout=20)
        out = pg.save(OUT / f"wb_{uid}_{persona}.html", embed=False)
        written.append(out)
    print("wb ", uid, why, "->", f"wb_{uid}_*.html", pg.to_dict().get("embed_stats"))
for p in written:
    html = Path(p).read_text(encoding="utf-8")
    assert "CORE_STACK_API_KEY" not in html
print(len(written), "pages in", OUT)"""),
    md("## A village and its micro-watersheds\n\n`analyse(\"village\", ...)` lists the micro-watersheds that hold at least 10% of the village (and always the largest) with their summaries; `report(\"village\", ...)` writes a village page plus one report per micro-watershed, linked to one another."),
    code("""v = s.analyse("village", state="Jharkhand", district="Godda", uid=357120, fetch=FETCH)
print(v.intro_note)
for m in v.mws:
    print(f"  {m['uid']}  {round(100 * m['share'])}% of the village  {m['area_ha']:.0f} ha  largest={m['largest']}")
    print("     ", (m.get("intro_note") or "")[:160], "...")"""),
    code("""for persona in ("facilitator", "expert", "officer"):
    bundle = s.report("village", state="Jharkhand", district="Godda", uid=357120, persona=persona,
                      fetch=FETCH, embed_maps=EMBED, map_timeout=20)
    files = bundle.save(OUT / f"village_357120_{persona}", embed=False)
    print(persona, "->", [f.name for f in files])"""),
    md("## Answers rebuild the page\n\nAnswers from the village go through `analyse`, so the page is rebuilt (not patched)."),
    code("""a = s.report("mws", persona="expert", **ARGS)
b = s.report("mws", persona="expert", answers={"sys_rabi_source": "bore"}, **ARGS)
print("answers_applied", b.to_dict().get("answers_applied"))
print("diff shown to the expert:", bool(b.to_dict().get("diff")))"""),
])


write('07_impact_projection.ipynb', [
    md("""# Impact projection of Commons Connect works

The impact projection turns works planned in Commons Connect into crude, ex-ante estimates: **increased recharge** (m³/yr), **drought-protected area** (ha), **households**, **income** (₹/yr) and **carbon** (t CO₂/yr) from plantations, forests and commons, year by year. It sums them by village, checks the runoff each micro-watershed's structures capture (a warning, never a correction) and scores how evenly the benefits reach caste groups.

- Rules and constants: `knowledge/impact/projection.json` (every constant has a value, unit, basis and sources).
- Method and citations: `docs/report/SEFT-impact-projection.md`; input fields: `docs/impact_projection.md`.
- The same rules are on the atlas's Commons Connect view, Impact projection tab.

The notebook uses the cached Godda data in this repo for the sections that need a real micro-watershed; the other sections pass a landscape context by hand, so they run anywhere."""),
    code(SETUP + """
import json
import pandas as pd
import core_seft
from seft.impact.projection import Projector, crude_projection, works_rows

s = Session(data_dir=ROOT / "data", knowledge_dir=ROOT / "knowledge")
P = Projector()
K = P.K
print("knowledge", K["version"], "-", len(K["work_types"]), "work types,", len(K["constants"]), "constants")"""),
    md("""## 1. The knowledge: families, work types and constants

Each Commons Connect work type belongs to a **family** whose rules give recharge and drought-protected area from the structure's storage `S`, footprint `A` or treated area `T`."""),
    code("""pd.DataFrame([{"family": f["id"], "label": f["label"], "benefit": f["kind"], "half-life": f["half_life"],
               "recharge (m3/yr)": f["rules"]["recharge"], "protected (ha)": f["rules"]["protect_ha"]} for f in K["families"]])"""),
    code("""pd.DataFrame([{"type": t["id"], "family": t["family"], "form name(s)": " | ".join(t["cc_names"]),
               "defaults (ft)": t["defaults_ft"], "storage S": t.get("storage"), "treated T": t.get("treated")} for t in K["work_types"]])"""),
    code("""# every constant with its basis; 'assumption' marks the ones to replace with field evidence
C = pd.DataFrame([{"id": k, "group": c["group"], "value": c["value"], "unit": c["unit"], "basis": c["basis"],
                   "sources": ", ".join(c["sources"])} for k, c in K["constants"].items()])
print(C["basis"].value_counts().to_dict())
C[C.group.isin(["water", "use"])]"""),
    md("""## 2. One check dam, three landscapes

The landscape context comes from the micro-watershed that holds the work: rainfall sets the fillings per year, terrain the stream-bed slope behind the barrier. Here three made-up contexts show how much they matter for the same 40 × 3 × 5 ft check dam."""),
    code("""contexts = {
    "dry plain (650 mm)":      dict(uid="a", precip_mean=650,  runoff_ratio=0.08, ctx_aquifer="hard_rock", ctx_terrain="plain"),
    "semi-arid undulating":    dict(uid="b", precip_mean=900,  runoff_ratio=0.15, ctx_aquifer="hard_rock", ctx_terrain="undulating"),
    "humid hills (1,400 mm)":  dict(uid="c", precip_mean=1400, runoff_ratio=0.30, ctx_aquifer="hard_rock", ctx_terrain="hilly"),
}
dam = dict(id="cd", work_type="Check dam", length_ft=40, width_ft=3, height_ft=5)
rows = []
for name, ctx in contexts.items():
    r = P.project_work(dam, ctx, horizon=10)
    rows.append(dict(context=name, fillings=r["context"]["fillings"], bed_slope=r["context"]["bed_slope"], storage_m3=r["storage_m3"], **r["first_year"]))
pd.DataFrame(rows)"""),
    md("A flatter bed holds a longer wedge of water, so the plain stores more; more rain fills it more often. Recharge is GEC-2015's 0.4 × storage × fillings; 70% of it is taken to be pumped back for two 50 mm protective irrigations."),
    md("## 3. Every work type at its defaults\n\nMissing dimensions take the type's defaults and the work is flagged, so a plan with incomplete forms still projects."),
    code("""ctx = contexts["semi-arid undulating"]
rows = []
for t in K["work_types"]:
    r = P.project_work(dict(id=t["id"], work_type=t["cc_names"][0]), ctx, horizon=10)
    rows.append(dict(type=t["label"], family=r["family"], storage_m3=r.get("storage_m3"), treated_ha=r.get("treated_ha"),
                     recharge_m3=r["first_year"]["recharge_m3"], protect_ha=r["first_year"]["protect_ha"],
                     income_inr=r["first_year"]["income_inr"], flags=len(r["flags"])))
pd.DataFrame(rows).sort_values("recharge_m3", ascending=False)"""),
    md("""## 4. Maintenance: desilting and repairs

Desilting restores the silt depth over the water-spread area (Low 0.05 m, Moderate 0.2 m, High 0.7 m, from the ATECF desilting registry); the area comes from the CoRE Stack waterbody at the location, or `wb_area_ha`. Other repairs restore 25% of the design."""),
    code("""rows = []
for silt in ("Low", "Moderate", "High"):
    for area in (0.5, 2.0):
        r = P.project_work(dict(id="m", work_type="Community Pond", repairs=["De_sitling"], silt=silt, wb_area_ha=area), ctx, 10)
        rows.append(dict(silt=silt, wb_area_ha=area, restored_m3=r["restored_m3"], **r["first_year"]))
r = P.project_work(dict(id="m", work_type="Percolation tank", repairs=["Breach_in_embankments"]), ctx, 10)
rows.append(dict(silt="(breach repair, percolation tank)", restored_m3=None, **r["first_year"]))
pd.DataFrame(rows)"""),
    md("## 5. Over time: decay of structures, growth of plantations\n\nStructures lose function with a half-life by family; plantations follow a Chapman-Richards curve to maturity."),
    code("""import matplotlib.pyplot as plt
fig, ax = plt.subplots(1, 2, figsize=(10, 3.2))
for wt in ("Check dam", "Continuous contour trenches (CCT)", "Recharge pits"):
    r = P.project_work(dict(id="x", work_type=wt), ctx, 20)
    y = [row["recharge_m3"] for row in r["series"]]
    ax[0].plot(range(20), [v / y[0] for v in y], label=wt)
ax[0].set(title="Recharge, share of the first year", xlabel="years after completion"); ax[0].legend(fontsize=8)
for sp in ("Mango", "Guava", "Teak", "Subabul"):
    r = P.project_work(dict(id="p", work_type="Plantation", species=[sp], saplings=100), ctx, 20)
    ax[1].plot(range(20), [row["carbon_tco2"] for row in r["series"]], label=sp)
ax[1].set(title="Carbon from 100 saplings (t CO2/yr)", xlabel="years after planting"); ax[1].legend(fontsize=8)
plt.tight_layout(); plt.show()"""),
    md("## 6. Plantations: species, models and survival\n\nSaplings are split evenly across the species chosen; 60% survive. Without an area, the area comes from each species' spacing."),
    code("""rows = []
for w in [dict(species=["Mango", "Guava"], saplings=120, model="Orchard_development"),
          dict(species=["Mango", "Cashew"], saplings=60, area_acres=1, model="Orchard_development"),
          dict(species=["Teak", "Bamboo", "Neem"], saplings=600, model="Block_plantation"),
          dict(species=["Subabul"], saplings=400, model="Boundary_plantation"),
          dict(species=["Banana"], saplings=300, model="Homestead_plantation")]:
    r = P.project_work(dict(id="p", work_type="Plantation", **w), ctx, 10)
    rows.append(dict(species="+".join(w["species"]), model=w["model"], saplings=w["saplings"], trees_alive=r["trees_alive"],
                     area_ha=r["plantation_ha"], carbon_y1=r["series"][0]["carbon_tco2"], carbon_y5=r["series"][4]["carbon_tco2"],
                     carbon_10yr=round(sum(x["carbon_tco2"] for x in r["series"]), 1)))
pd.DataFrame(rows)"""),
    md("""## 7. Forest patches and commons

The forest type comes from rainfall (or the form); the starting condition (woody stock as a share of the type's mature stock) from the form or the CoRE Stack land cover of the micro-watershed. Each part of a patch is credited once, at its strongest activity: restoration recovers at the full IPCC Tier 1 growth rate, protection at half, managed use at a quarter. Grazing commons earn soil carbon, forage, soil loss and storm-runoff benefits; NTFP is valued product by product."""),
    code("""lc = dict(ctx, f_forest=0.25, f_shrub=0.10, f_barren=0.01, fire_per_100km2=3.2,   # land cover and fire, as the CoRE Stack gives them
          acz=7, ccd_high_share=0.05, ch_short_share=0.8, ch_medium_share=0.15, ch_tall_share=0.05)   # canopy classes, Eastern Plateau and Hills
patches = {
    "ANR + fire + NTFP (mahua, tamarind; collective)": dict(activities=[dict(activity="Assisted Natural Regeneration (ANR)", area_ha=20),
                                     dict(activity="Forest fire prevention / management", area_ha=35), dict(activity="Sustainable NTFP management", area_ha=15)],
                                     ntfp_products=["mahua_flower", "tamarind"], collective_marketing=True),
    "ANR on scrub":                 dict(activities=[dict(activity="ANR", area_ha=20)], condition="scrub"),
    "protection only":              dict(activities=[dict(activity="Protection from illegal tree cutting", area_ha=20)]),
    "sacred grove, dense":          dict(activities=[dict(activity="Protection of sacred groves", area_ha=4)], condition="dense"),
    "grazing commons, rotational":  dict(work_type="Grazing management", area_ha=12, grazing_mode="rotational"),
    "grazing commons, closed":      dict(work_type="Grazing management", area_ha=12, grazing_mode="protected"),
}
rows = []
for name, w in patches.items():
    r = P.project_work(dict(dict(id="f", work_type="Forest"), **w), lc, 10); f = r["forest"]
    S = lambda k: round(sum(x[k] for x in r["series"]), 1)
    rows.append({"patch": name, "type": f["forest_type"], "condition": f"{f['start_condition']} -> {f['end_condition']}", "ha": r["forest_ha"],
                 "carbon t (10 yr)": S("carbon_tco2"), "fire avoided t": S("fire_avoided_tco2"), "soil kept t": S("erosion_avoided_t"),
                 "runoff reduced m3": S("runoff_reduced_m3"), "forage t": S("forage_t"), "income Rs": S("income_inr"),
                 "services Rs (low-high)": f"{S('es_low_inr'):,.0f} - {S('es_high_inr'):,.0f}"})
pd.DataFrame(rows).set_index("patch")"""),
    code("""# condition of the tree/forest land from the CoRE Stack canopy layers (Goyal et al., ICTD 2024)
env, _ = P.context_env(lc)
P.tree_condition(env)"""),
    code("""# the same restoration in each forest type: reference stock and growth from IPCC Tier 1
rows = []
for ft in K["forest"]["types"]:
    r = P.project_work(dict(id="f", work_type="Forest", activities=[dict(activity="ANR", area_ha=10)], condition="open", forest_type=ft), lc, 30)
    rows.append(dict(type=ft, year1=r["series"][0]["carbon_tco2"], year10=r["series"][9]["carbon_tco2"], year30=r["series"][29]["carbon_tco2"], end_condition=r["forest"]["end_condition"]))
pd.DataFrame(rows)"""),
    md("""### A forest patch from the Commons Connect forms' answers

The forest forms give the area only as a class and no condition, forest type, quantities or grazing system. Pass their answers as `cc` (question name to option id; ODK's space-separated multiple choice works) and SEFT infers the rest; `forest.inferred` lists what it inferred. The settlements' livestock caps the forage credited."""),
    code("""cc_patch = dict(id="F-cc", work_type="Forest", settlement="Dom Tola",
                cc=dict(fp_area="10_50", fp_households=60, fp_ntfp="mahua sal tendu", fp_problems="fire overgrazing cutting",
                        fp_degraded="yes", fp_degraded_why="fire overgrazing", fp_land_use="produce", fp_rules="yes", fp_rights="cfr",
                        fpl_activities="anr fire grazing ntfp", fpl_households=55))
herds = [dict(name="Dom Tola", Cattle=30, Bail=6, Goats=70, Sheep=10)]
r = P.project([cc_patch], herds, {"F-cc": lc}, 10)["works"][0]
for line in r["forest"]["inferred"]: print("-", line)
print("flags:", r["flags"])
{k: r["forest"][k] for k in ("forest_type", "start_condition", "end_condition", "burnt_share", "grazing_mode", "livestock_tlu", "fodder_need_t", "collective_marketing")}"""),
    code("""# fisheries: valued from the fish a year the forms give (requested fields), at fish_price
fish = dict(id="L-fish", work_type="Fisheries", total_cluster=12, cc=dict(fish_kg_year_fisheries=800))
r = P.project_work(fish, lc, 10); r["fisheries"], r["first_year"]["income_inr"]"""),
    code("""# defaults: a community fisheries demand with no fish a year, and a kitchen-garden cluster (vegetables and the share of need)
print(P.project_work(dict(id="F0", work_type="Fisheries"), lc, 10)["fisheries"])
P.project_work(dict(id="KG", work_type="Kitchen garden", total_cluster=15, area_acres=0.5), lc, 10)["kitchen_garden"]"""),
    md("""## 8. Three kinds of intervention, compared

The same projection serves different programmes. Below: a **watershed development** plan of supply-side structures, an **agroforestry** plan (plantations, field bunds and farm ponds; demand-side crop changes are not projected because Commons Connect does not record them yet), and a **forest restoration** plan. All three use the semi-arid context."""),
    code("""plans = {
  "watershed development": [
    dict(work_type="Check dam", length_ft=50, height_ft=5, count=2), dict(work_type="Percolation tank"),
    dict(work_type="Continuous contour trenches (CCT)", length_ft=3000), dict(work_type="Earthen gully plug", count=6),
    dict(work_type="Bunding:Contour bunds/ graded bunds", length_ft=4000), dict(work_type="Recharge pits", count=8),
    dict(work_type="Farm pond", count=4), dict(work_type="Community Pond", repairs=["De_sitling"], silt="Moderate", wb_area_ha=1.2)],
  "agroforestry": [
    dict(work_type="Plantation", species=["Mango", "Cashew"], saplings=240, area_acres=4, model="Orchard_development", demand_type="Individual_demand"),
    dict(work_type="Plantation", species=["Subabul", "Neem"], saplings=500, model="Boundary_plantation"),
    dict(work_type="Farm bund", length_ft=3000), dict(work_type="Farm pond", count=3, demand_type="Individual_demand"),
    dict(work_type="Kitchen garden", area_acres=1, total_cluster=20)],
  "forest restoration": [
    dict(work_type="Forest", activities=[dict(activity="ANR", area_ha=40), dict(activity="Forest fire prevention / management", area_ha=60)], beneficiary_hh=120),
    dict(work_type="Forest", activities=[dict(activity="Sustainable NTFP management", area_ha=25)], ntfp_products=["mahua_flower", "mahua_seed", "tamarind"], collective_marketing=True),
    dict(work_type="Grazing management", area_ha=15, grazing_mode="rotational"),
    dict(work_type="Continuous contour trenches (CCT)", length_ft=5000),
    dict(work_type="Plantation", species=["Mahua", "Tamarind", "Bamboo"], saplings=900, model="Block_plantation")],
}
rows = []
for name, works in plans.items():
    works = [dict(w, id=f"{name[:3]}{i}", year=2026) for i, w in enumerate(works)]
    r = crude_projection(works, contexts={w["id"]: lc for w in works}, horizon=10)
    v = r["village"]
    rows.append({"plan": name, "works": v["works"], "recharge m3 (yr 1)": v["first_year"]["recharge_m3"],
                 "recharge m3 (10 yr)": v["over_horizon"]["recharge_m3"], "protected ha (yr 1)": v["first_year"]["protect_ha"],
                 "households": v["households"], "income Rs (10 yr)": v["over_horizon"]["income_inr"],
                 "carbon tCO2 (10 yr)": v["over_horizon"]["carbon_tco2"], "forest ha": v["forest_ha"], "trees alive": v["trees_alive"],
                 "soil kept t (10 yr)": v["over_horizon"]["erosion_avoided_t"], "storm runoff reduced m3 (10 yr)": v["over_horizon"]["runoff_reduced_m3"],
                 "services Rs low (10 yr)": v["over_horizon"]["es_low_inr"], "services Rs high (10 yr)": v["over_horizon"]["es_high_inr"]})
pd.DataFrame(rows).set_index("plan").T"""),
    md("""## 9. A real plan: locations, the runoff cap and equity

`core_seft.crude_projection` places each work in the cached micro-watershed that holds it and, for maintenance works, finds the CoRE Stack waterbody at the location. The example plan in `examples/projection/godda_plan.json` has 18 works and three settlements."""),
    code("""plan = json.loads((ROOT / "examples" / "projection" / "godda_plan.json").read_text())
r = s.crude_projection(plan["works"], plan["settlements"], state=plan["state"], district=plan["district"], fetch=False)
pd.DataFrame(works_rows(r))[["id", "type", "kind", "mws", "recharge_m3_first_year", "protect_ha_first_year",
                            "income_inr_first_year", "carbon_tco2_over_horizon", "households", "flags"]]"""),
    code("""print(json.dumps(r["village"]["first_year"], indent=1))
print("runoff cap:", r["runoff_cap"])
pd.DataFrame(r["village"]["by_year"]).set_index("year")"""),
    code("""e = r["equity"]
print("index on demands", e["index_demands"], "| on benefits", e["index_benefits"])
print("landless:", e["landless"], "| landless + marginal share of benefits", e["landless_marginal_benefit_share"])
print("women:", r["women"]["share"], "of individual demands; NTFP income credited to women (70%, an attribution):", r["women"]["ntfp_women_inr"])
pd.DataFrame(e["groups"]).set_index("label")[["household_share", "demand_share", "benefit_share", "demand_representation", "benefit_representation"]]"""),
    code("""# priority weights change the index, not the shares
for w in ({}, {"sc": 2, "st": 2}):
    q = s.crude_projection(plan["works"], plan["settlements"], state=plan["state"], district=plan["district"], weights=w, fetch=False)
    print(w or "default weights", "->", q["equity"]["index_demands"], q["equity"]["index_benefits"])
# settlement matching: name, similar name, nearest within 2 km, or unmatched (then spread equally)
pd.DataFrame(e["matches"]).how.value_counts()"""),
    md("""### A plan that spans micro-watersheds

A Commons Connect plan is made for a village, and its settlements, resources and demands can fall in several micro-watersheds; the village's extent need not match the CoRE Stack village boundary, so SEFT never uses that boundary. Score the whole plan in **one call**: each work is placed in the micro-watershed that holds its location and takes that landscape, the runoff check is made for each micro-watershed, and the settlements belong to the plan, so equity, households and the fodder need are counted once. `village.by_mws` gives the totals for each micro-watershed; filter `works` by `mws` for one micro-watershed's view.

Below, the Godda plan again, with seven works moved about 3 km north or south, into three neighbouring micro-watersheds."""),
    code("""spread = json.loads(json.dumps(plan))
north, south = {"NR-2", "NI-2", "P-2", "F-1"}, {"NR-4", "NI-3", "X-1"}
for w in spread["works"]:
    if w["id"] in north: w["lat"] += 0.03
    if w["id"] in south: w["lat"] -= 0.03
rs = s.crude_projection(spread["works"], spread["settlements"], state=spread["state"], district=spread["district"], fetch=False)
pd.DataFrame([{"mws": x["mws"], "works": x["works"], "households": x["households"], "recharge m3, year 1": x["first_year"]["recharge_m3"],
               "income Rs, year 1": x["first_year"]["income_inr"], "carbon t CO2, horizon": x["over_horizon"]["carbon_tco2"]}
              for x in rs["village"]["by_mws"]])"""),
    code("""# the runoff check, one row per micro-watershed
pd.DataFrame(rs["runoff_cap"])[["mws", "aquifer", "runoff_m3", "existing_m3", "new_m3", "share_total", "cap", "warning"]]"""),
    code("""# one micro-watershed's view: filter the works
[(x["id"], x["type"]) for x in rs["works"] if x["mws"] == "12_318701"][:5]"""),
    md("""**Why not one call per micro-watershed?** Additive totals (recharge, income, carbon) would add up, but the equity index compares each caste group's share of benefits with its share of households: a part's index describes only that part's works, and the parts' indices cannot be added or averaged into the plan's. Households served from several parts would also be counted once per part, and a herd grazing patches in two parts would be credited twice. Scored separately, the same plan gives:"""),
    code("""rows = [dict(scored="whole plan, one call", works=rs["village"]["works"], households=rs["village"]["households"],
             equity_on_benefits=rs["equity"]["index_benefits"], landless_representation=rs["equity"]["landless"]["representation"])]
for u in dict.fromkeys(x["mws"] for x in rs["works"]):
    part = [w for w, x in zip(spread["works"], rs["works"]) if x["mws"] == u]
    q = s.crude_projection(part, spread["settlements"], state=spread["state"], district=spread["district"], fetch=False)
    rows.append(dict(scored=f"part in {u}", works=len(part), households=q["village"]["households"],
                     equity_on_benefits=q["equity"]["index_benefits"], landless_representation=q["equity"]["landless"]["representation"]))
pd.DataFrame(rows).set_index("scored")"""),
    md("Runoff is local to each micro-watershed in both cases: water caught upstream is not taken off what reaches a micro-watershed downstream."),
    md("## 10. When structures capture too much runoff\n\nA small micro-watershed with many existing water bodies and new tanks crosses the cap: the projection warns, and does not scale the results."),
    code("""small = dict(uid="tiny", precip_mean=700, runoff_ratio=0.1, ctx_aquifer="hard_rock", ctx_terrain="undulating", area_ha=60, swb_frac=0.03)
works = [dict(id=f"t{i}", work_type="Percolation tank") for i in range(6)]
q = crude_projection(works, contexts={w["id"]: small for w in works})
q["runoff_cap"]"""),
    md("## 11. Save the results\n\n`python -m seft.cli crude_projection --works plan.json --csv works.csv` does the same from the command line."),
    code("""out = ROOT / "examples" / "projection"
pd.DataFrame(works_rows(r)).to_csv(out / "godda_projection_notebook.csv", index=False)
print("wrote", out / "godda_projection_notebook.csv")"""),
])
