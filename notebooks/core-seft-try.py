from pathlib import Path

from core_seft import Session

# git clone: the example GeoParquet under data/store (no API key).
# pip install core-seft, script copied elsewhere: fetch into ./data next to this file
# (needs CORE_STACK_API_KEY on the first miss).
try:
    HERE = Path(__file__).resolve().parent
except NameError:
    HERE = Path.cwd()
ROOT = next((p for p in [HERE, *HERE.parents]
             if (p / 'knowledge' / 'manifest.json').exists() and (p / 'data' / 'store').exists()), None)
DATA = (ROOT / 'data') if ROOT else (HERE / 'data')

s = Session(data_dir=DATA)
if not any((DATA / 'store').glob('**/*.parquet')) and not s.api_key:
    raise SystemExit(
        f'No cached CoRE Stack data at {DATA} and CORE_STACK_API_KEY is not set.\n'
        'In a git clone this script uses data/store. After a pip-only install, set the key '
        '(see docs/core-seft.md) so Godda/Basantrai and Pune/Daund can be fetched.'
    )

# --- Godda / Basantrai ---
r = s.analyse("mws", state="Jharkhand", district="Godda", tehsil="Basantrai", uid="12_313813")
print(r.library_version, r.knowledge_version)
print(r.intro_note)
print([(x["fit"], x["name"]) for x in r.interventions[:5]])
print("must-ask atlas", (r.must_ask_summary or {}).get("atlas"))
print("questions", [(q["id"], (q.get("must_ask") or {}).get("score"), (q.get("must_ask") or {}).get("band"), q["text"])
                   for q in r.questions])
row = s.data("mws", state="Jharkhand", district="Godda", tehsil="Basantrai", id="12_313813")
print(row["f_crop"], row["rain_norm"], row["share_groundwater_irrigated"], row["ctx_aquifer"])
full = s.data("mws", state="Jharkhand", district="Godda", tehsil="Basantrai", id="12_313813", detail=True)
print(full["years"], full["crop_ts"])
print()

wb_uid = "4265298"                    # 0.8 ha village pond at Susti, silting up and failing in droughts
w = s.analyse("waterbody", state="Jharkhand", district="Godda", tehsil="Basantrai", uid=wb_uid)
print(w.intro_note)
print(w.identity.get("type_label"), w.status, w.tehsil)
wb_row = s.data("wb", state="Jharkhand", district="Godda", tehsil="Basantrai", id=wb_uid)
print(wb_row["k_fill"], wb_row["retention_kr"], wb_row.get("mws_f_crop"))
wb_full = s.data("wb", state="Jharkhand", district="Godda", tehsil="Basantrai", id=wb_uid, detail=True)
print(wb_full["years"], wb_full["k"])
print()

v = s.analyse("village", state="Jharkhand", district="Godda", uid=357120)
print(v.intro_note)
print()

# every MWS, village and waterbody of the tehsil, one call per kind (core-seft 0.4.4+)
M = s.tehsil_entities("mws", state="Jharkhand", district="Godda", tehsil="Basantrai")
print(M["n"], "MWS:", [(m["uid"], [(o["label"], o["intensity"], o["band"]) for o in m["observed_stresses"]])
                       for m in M["entities"][:3]])
print()
V = s.tehsil_entities("village", state="Jharkhand", district="Godda", tehsil="Basantrai")
print(V["n"], "villages; first:", V["entities"][0]["name"], "-", V["entities"][0]["intro_note"])
print()
W = s.tehsil_entities("waterbody", state="Jharkhand", district="Godda", tehsil="Basantrai")
print(W["n"], "waterbodies; largest:", W["entities"][0]["uid"], W["entities"][0]["type"],
      [r["id"] for r in W["entities"][0]["rules"] if r["on"]])
print()

s.report("mws", state="Jharkhand", district="Godda", tehsil="Basantrai", uid="12_313813",
         persona="facilitator").save("reports/mws_12_313813.html", embed=False)
s.report("waterbody", state="Jharkhand", district="Godda", uid=wb_uid).save(f"reports/wb_{wb_uid}.html", embed=False)
s.report("village", state="Jharkhand", district="Godda", uid=357120,
         persona="officer").save("reports/village_357120_officer/", embed=False)
print("reports written to reports/")

# --- Pune / Daund ---
# 3229891: the Bhandgaon tank desilted in 2024, a work in the registry (downloaded from GitHub on first use).
# A work not in a registry is passed in: intervention={"type": "desilting", "year": 2024, "volume_m3": 30736}.
# 3229973: a headwater pond at Bharatgaon desilted in 2023, also recorded.
for uid in ("3229891", "3229973"):
    imp = s.analyse("waterbody-impact", state="Maharashtra", district="Pune", tehsil="Daund", uid=uid)
    print(uid, imp.get("source"), imp.get("message") or "")
    for rec in imp.get("records") or []:
        print(" ", rec.get("verdict"), "-", rec.get("note"))
avg = s.analyse("waterbody-impact", state="Maharashtra", district="Pune", tehsil="Daund")
print("Daund:", (avg.get("average") or {}).get("note"))
print()

# 3230063: a 7.6 ha on-stream tank in Daund that is silting up and has no recorded work
d = s.predict_impact("desilting", state="Maharashtra", district="Pune", tehsil="Daund",
                     waterbody="3230063", volume_m3=5000)
print(d.get("note"))
p = s.predict_impact("new_pond", state="Maharashtra", district="Pune", tehsil="Daund", mws="18_63286",
                     type="farm_pond", area_ha=0.3, lined=True)
print(p.get("note"), p.get("predicted"))
print("most similar assessed farm ponds (observed):", [(x["waterbody"], x["first_wet"], x["effect"]) for x in p["similar"][:3]])
print()

suit = s.site_suitability({"slope_pct": 3, "stream_order": 2, "catchment_ha": 4,
                           "drainage_distance_m": 100, "land_use": "single kharif", "soil_group": "C"},
                          state="Maharashtra", district="Pune", tehsil="Daund", mws="18_63286", area_ha=0.3)
print([(x["structure"], x["verdict"]) for x in suit])