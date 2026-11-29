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
    md('# Analyse a micro-watershed\n\nUses the cached Godda district in this repo (`data/`). No network if that cache is present.\n\nSelect the **`.venv`** kernel (the one you `pip install`ed into), then **restart the kernel** after upgrading `core-seft`. A kernel that still has 0.1.0 will fail against knowledge pack 0.3.0.\n\n`r.intro_note` is the same short summary the atlas panel opens with (mix, context, likely stresses). `r.notes` are the observed stresses and opportunities; each observed stress is made of causal **pathways** (`r.pathways`).'),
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
print("schemes", [x["name"] for x in r.schemes[:8]])
print("interventions", [(x["fit"], x["name"]) for x in r.interventions[:8]])
print("knowledge", r.knowledge_version, "library", r.library_version)'''),
    code('''# Community answers rebuild mix / stresses / works. The summary note follows.
r2 = s.analyse("mws", state="Jharkhand", district="Godda", uid="12_313813",
               answers={"sys_irrigated_share": "low"}, fetch=False)
print("intro_note after answers:", r2.intro_note)
print("answers", r2.answers_applied)
print("diff", r2.diff)
print("mix after", r2.mix["dominant"])
print("interventions after", [(x["fit"], x["name"]) for x in r2.interventions[:8]])'''),
])

write('02_analyse_waterbody.ipynb', [
    md('# Analyse a waterbody\n\nNeeds watershed datasets **and** `swb_layers.json.gz` for Godda in `data/raw`.\n\n`intro_note` covers type, size, water presence, likely uses and stresses. `kind="waterbody-impact"` is a separate call: recorded works (or a supplied intervention) against similar untreated waterbodies.'),
    code(SETUP + '''
s = Session(data_dir=ROOT / "data", knowledge_dir=ROOT / "knowledge")
r = s.analyse("waterbody", state="Jharkhand", district="Godda", uid="9628377", fetch=False)
print(r.identity)
print("intro_note:", r.intro_note)
print("type", r.type, "status", r.status)
print("roles", r.roles)
print("home mix", (r.mix or {}).get("dominant"))
print("home context", r.context)
print("notes", [n["id"] for n in r.notes])
print("schemes", [x["name"] for x in r.schemes[:8]])
print("interventions", [(x["fit"], x["name"]) for x in r.interventions[:8]])'''),
    code('''# Impact of a recorded work on this waterbody (registry), or skip if this district has none.
from core_seft import CacheMiss, CoreSeftError
try:
    imp = s.analyse("waterbody-impact", state="Jharkhand", district="Godda", uid="9628377", fetch=False)
    print("kind", type(imp).__name__ if not isinstance(imp, dict) else "dict")
    if isinstance(imp, dict):
        print("source", imp.get("source"), "screened", imp.get("screened"))
        recs = imp.get("records") or []
        print("n records", len(recs))
        if recs:
            print("note:", recs[0].get("note"))
            print("verdict:", recs[0].get("verdict"))
except (CacheMiss, CoreSeftError, FileNotFoundError, KeyError) as e:
    print("waterbody-impact skipped:", type(e).__name__, e)
# With a supplied intervention instead of the registry:
# s.analyse("waterbody-impact", state="Jharkhand", district="Godda", uid="9628377",
#           intervention={"type": "desilting", "year": 2023, "volume_m3": 10000}, fetch=False)'''),
])

write('03_district_and_tehsil.ipynb', [
    md('# District then tehsil\n\nNo community answers. Tehsil rows on the district result are a drill-down list. Both kinds have an `intro_note` (size, mix, common stresses).'),
    code(SETUP + '''
s = Session(data_dir=ROOT / "data", knowledge_dir=ROOT / "knowledge")
d = s.analyse("district", state="Jharkhand", district="Godda", fetch=False)
print(d.identity)
print("intro_note:", d.intro_note)
print("mix", d.mix)
print("context", d.context)
print("top interventions", d.interventions[:8])
print("tehsils", d.tehsils)
t = s.analyse("tehsil", state="Jharkhand", district="Godda", tehsil="Basantrai", fetch=False)
print("tehsil intro_note:", t.intro_note)
print("tehsil mix", t.mix["dominant"], "n_mws", t.identity["n_mws"])
print("questions", t.questions)'''),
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
# s2.refresh_knowledge()   # copies the bundled pack into data_dir/knowledge
# Needs CORE_STACK_API_KEY and the network:
# s.analyse("district", state="Jharkhand", district="Godda", fetch=True)'''),
])

write('05_impact_and_predict.ipynb', [
    md('# Predict impact and site suitability\n\n`site_suitability` only needs a dict of site values (no cache). `predict_impact` looks up the micro-watershed (or waterbody) in `data_dir` — Pune/Daund if that cache is present, otherwise the cell prints the miss.\n\n`kind="waterbody-impact"` on `analyse` is the **observed** effect of a recorded work. `predict_impact` is the **expected** effect of a proposed pond or desilting, from the models in `core_seft/models`.'),
    code(SETUP + '''from core_seft import CacheMiss, CoreSeftError

s = Session(data_dir=ROOT / "data", knowledge_dir=ROOT / "knowledge")

# Rules only: no fetch, no model.
rows = s.site_suitability({
    "slope_pct": 3, "stream_order": 2, "catchment_ha": 4,
    "drainage_distance_m": 100, "land_use": "single kharif", "soil_group": "C",
})
print([(x["structure"], x["verdict"]) for x in rows[:8]])
print("n structures", len(rows))'''),
    code('''# Predicted cropping-intensity gain of a new lined farm pond. Needs a cached MWS (Pune here).
try:
    p = s.predict_impact("new_pond", state="Maharashtra", district="Pune", mws="25_14510",
                         type="farm_pond", area_ha=0.3, lined=True, fetch=False)
    print("predicted pp", p["predicted"])
    print("group", p["group"])
    print("similar", p["similar"][:3])
    print("caution:", p.get("caution"))
except (CacheMiss, CoreSeftError, FileNotFoundError, KeyError) as e:
    print("predict new_pond skipped:", type(e).__name__, e)'''),
    code('''# Desilting: needs an existing waterbody and volume_m3.
try:
    d = s.predict_impact("desilting", state="Maharashtra", district="Pune",
                         waterbody=7809068, volume_m3=5000, fetch=False)
    print("predicted weeks", d["predicted"], "range95_single", d.get("range95_single"))
except (CacheMiss, CoreSeftError, FileNotFoundError, KeyError, TypeError) as e:
    print("predict desilting skipped:", type(e).__name__, e)'''),
    code('''# Observed impact of registered works in a tehsil (first call in a district can take tens of seconds).
try:
    imp = s.analyse("waterbody-impact", state="Maharashtra", district="Pune", tehsil="Daund", fetch=False)
    if isinstance(imp, dict):
        avg = imp.get("average") or {}
        print("n", avg.get("n"), "note:", avg.get("note"))
except (CacheMiss, CoreSeftError, FileNotFoundError, KeyError) as e:
    print("waterbody-impact skipped:", type(e).__name__, e)'''),
    code('''# Site + predicted impact together, when the MWS is cached.
try:
    both = s.site_suitability(
        {"slope_pct": 3, "stream_order": 2, "catchment_ha": 4,
         "drainage_distance_m": 100, "land_use": "single kharif", "soil_group": "C"},
        state="Maharashtra", district="Pune", mws="25_14510", area_ha=0.3, fetch=False,
    )
    with_pred = [x for x in both if x.get("impact")]
    print("with predicted impact", [(x["structure"], x["verdict"], (x.get("impact") or {}).get("predicted")) for x in with_pred[:5]])
except (CacheMiss, CoreSeftError, FileNotFoundError, KeyError) as e:
    print("site_suitability+predict skipped:", type(e).__name__, e)'''),
])

write('06_report.ipynb', [
    md('# Report: HTML briefing for an MWS or waterbody\n\n`report()` calls `analyse` (same scoring, same `answers=`) and returns a spec plus HTML. Maps are WMS from `geoserver.core-stack.org:8443`; if they fail, the notes still stand. The HTML never includes the API key.\n\n**Water security** is one observed stress with several causal pathways. Groundwater change is one number per micro-watershed, so that map shows the tehsil with this unit outlined. Recurrent kharif drought highlights **single-kharif** cropland; rabi irrigation shortfall highlights **single non-kharif and double crop**; drinking water and waterbody issues show **seasonal water** only. Other land-use classes are masked. A waterbody’s holding pattern is a chart; its working landscape is land use framed on the **zone of influence**.\n\n**Village vulnerability** has no map. Census 2011 composition is a table (ST / SC / other bars, literacy), in the style of the CoRE Stack village report.\n\nThe **facilitator** persona keeps four stresses open; extras stay on the page behind “See more…”.'),
    code(SETUP + '''import tempfile

s = Session(data_dir=ROOT / "data", knowledge_dir=ROOT / "knowledge")
page = s.report("mws", state="Jharkhand", district="Godda", tehsil="Basantrai",
                uid="12_313813", persona="facilitator", fetch=False)
d = page.to_dict()
print(d["title"], d["place"], d["persona"])
print("intro_note:", d.get("intro_note"))
for c in d["chapters"]:
    flag = " [see more]" if c.get("collapsed") else ""
    maps = []
    if (c.get("map") or {}).get("layer_id"):
        maps.append(c["map"]["layer_id"])
    for p in c.get("pathways") or []:
        lid = (p.get("map") or {}).get("layer_id")
        if lid:
            maps.append(f"{p.get('id')}->{lid}")
    print(f"  {c['id']}{flag}: {c.get('title')}  maps={maps or '-'}")
print("people chapter present:", any(c["id"] == "people" for c in d["chapters"]))'''),
    code('''ws = next((c for c in d["chapters"] if c["id"] == "agriculture.water_security"), None)
if ws:
    print("water security prose:\\n", ws.get("prose"))
    for p in ws.get("pathways") or []:
        m = p.get("map") or {}
        print(" pathway", p.get("id"), "layer", m.get("layer_id"),
              "sld", bool(m.get("sld")), "cql", m.get("cql"),
              "stats", [s.get("label") for s in (p.get("stats") or [])])
else:
    print("water security did not fire on this MWS")
vuln = next((c for c in d["chapters"] if c["id"] == "socio_economic.vulnerability"), None)
print("vulnerability table rows:", len(((vuln or {}).get("villages_table") or {}).get("rows") or []))
people = next((c for c in d["chapters"] if c["id"] == "people"), None)
print("people chapter:", None if not people else people.get("title"))'''),
    code('''html = page.to_html()
assert "CORE_STACK_API_KEY" not in html
out = Path(tempfile.gettempdir()) / "seft_report_mws.html"
out.write_text(html, encoding="utf-8")
print("wrote", out, "chars", len(html))
print("SLD_BODY in html:", "SLD_BODY" in html, "; Who lives here:", "Who lives here" in html)
print("Reload that file in the browser (a tab already open will still show the old page).")'''),
    code('''# Same MWS, officer persona; then a waterbody.
off = s.report("mws", state="Jharkhand", district="Godda", tehsil="Basantrai",
               uid="12_313813", persona="officer", fetch=False)
print("officer chapters", [c["id"] for c in off.to_dict()["chapters"]])
wb = s.report("waterbody", state="Jharkhand", district="Godda", uid="9628377",
              persona="facilitator", fetch=False)
wd = wb.to_dict()
print(wd["title"], [c["id"] for c in wd["chapters"]])
wout = Path(tempfile.gettempdir()) / "seft_report_waterbody.html"
wout.write_text(wb.to_html(), encoding="utf-8")
print("wrote", wout)'''),
    code('''# Answers rebuild the whole page (not a patch).
a = s.report("mws", state="Jharkhand", district="Godda", tehsil="Basantrai",
             uid="12_313813", fetch=False)
b = s.report("mws", state="Jharkhand", district="Godda", tehsil="Basantrai",
             uid="12_313813", answers={"sys_irrigated_share": "low"}, fetch=False)
print("answers_applied", b.to_dict().get("answers_applied"))
print("same answers dict?", a.to_dict().get("answers_applied") == b.to_dict().get("answers_applied"))'''),
    md('## More micro-watersheds and waterbodies\n\nWrite HTML for other Godda units so drought, rabi shortfall, drinking water, forest, canal and river maps can be checked. Files go in the system temp folder (`seft_report_mws_<uid>.html` and `seft_report_wb_<uid>.html`).'),
    code('''# Other Godda units, so drought / rabi / drinking-water / forest / canal / river maps get a look.
td = Path(tempfile.gettempdir())
extra_mws = [
    ("12_317826", "Basantrai", "kharif drought"),
    ("12_315443", "Pathargama", "rabi shortfall, drinking water, waterbody"),
    ("12_301208", "Sundarpahari", "forest degradation"),
]
extra_wb = [
    ("9595704", "canal-fed siltation / fishery"),
    ("9585505", "canal tail shortfall"),
    ("9664717", "river dry-season loss"),
]
for uid, teh, why in extra_mws:
    pg = s.report("mws", state="Jharkhand", district="Godda", tehsil=teh, uid=uid, fetch=False)
    out = td / f"seft_report_mws_{uid}.html"
    out.write_text(pg.to_html(), encoding="utf-8")
    chs = [(c["id"], (c.get("map") or {}).get("layer_id")
            or [((p.get("map") or {}).get("layer_id")) for p in (c.get("pathways") or []) if (p.get("map") or {}).get("layer_id")])
           for c in pg.to_dict()["chapters"] if c.get("kind") in ("stress", "opportunity")]
    print("mws", uid, why, "->", out.name)
    for row in chs:
        print("   ", row)
for uid, why in extra_wb:
    pg = s.report("waterbody", state="Jharkhand", district="Godda", uid=uid, fetch=False)
    out = td / f"seft_report_wb_{uid}.html"
    out.write_text(pg.to_html(), encoding="utf-8")
    d = pg.to_dict()
    working = next((c for c in d["chapters"] if c["id"] == "working"), None)
    halo = bool((working or {}).get("map", {}).get("halo"))
    notes = [c["id"] for c in d["chapters"] if c.get("kind") in ("stress", "opportunity")]
    print("wb", uid, why, "->", out.name, "zoi_halo", halo, "notes", notes)'''),
])
