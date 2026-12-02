from core_seft import Session

s = Session(data_dir="data")          # a new folder next to this script, filled by fresh fetches

# --- Godda / Basantrai ---
r = s.analyse("mws", state="Jharkhand", district="Godda", tehsil="Basantrai", uid="12_313813")
print(r.library_version, r.knowledge_version)
print(r.intro_note)
print([(x["fit"], x["name"]) for x in r.interventions[:5]])

wb_uid = "4264443"                    # 0.73 ha waterbody at Athpahara, MWS 12_313813 (new numbering)
w = s.analyse("waterbody", state="Jharkhand", district="Godda", tehsil="Basantrai", uid=wb_uid)
print(w.intro_note)
print(w.identity.get("type_label"), w.status, w.tehsil)

v = s.analyse("village", state="Jharkhand", district="Godda", uid=357120)
print(v.intro_note)

# every MWS, village and waterbody of the tehsil, one call per kind (core-seft 0.4.4+)
M = s.tehsil_entities("mws", state="Jharkhand", district="Godda", tehsil="Basantrai")
print(M["n"], "MWS:", [(m["uid"], [(o["label"], o["intensity"], o["band"]) for o in m["observed_stresses"]])
                       for m in M["entities"][:3]])
V = s.tehsil_entities("village", state="Jharkhand", district="Godda", tehsil="Basantrai")
print(V["n"], "villages; first:", V["entities"][0]["name"], "-", V["entities"][0]["intro_note"])
W = s.tehsil_entities("waterbody", state="Jharkhand", district="Godda", tehsil="Basantrai")
print(W["n"], "waterbodies; largest:", W["entities"][0]["uid"], W["entities"][0]["type"],
      [r["id"] for r in W["entities"][0]["rules"] if r["on"]])

s.report("mws", state="Jharkhand", district="Godda", tehsil="Basantrai", uid="12_313813",
         persona="facilitator").save("reports/mws_12_313813.html", embed=False)
s.report("waterbody", state="Jharkhand", district="Godda", uid=wb_uid).save(f"reports/wb_{wb_uid}.html", embed=False)
s.report("village", state="Jharkhand", district="Godda", uid=357120,
         persona="officer").save("reports/village_357120_officer/", embed=False)

# --- Pune / Daund ---
# 3229891: the Bhandgaon tank desilted in 2024, a work in the registry (downloaded from GitHub on first use).
# Until main has the re-linked registry, add intervention={"type": "desilting", "year": 2024, "volume_m3": 30736}.
imp = s.analyse("waterbody-impact", state="Maharashtra", district="Pune", tehsil="Daund", uid="3229891")
print(imp.get("source"), imp.get("message"))
for rec in imp.get("records") or []:
    print(rec.get("verdict"), rec.get("note"))

d = s.predict_impact("desilting", state="Maharashtra", district="Pune", tehsil="Daund",
                     waterbody="3229891", volume_m3=5000)
print(d.get("note"))
p = s.predict_impact("new_pond", state="Maharashtra", district="Pune", tehsil="Daund", mws="18_63286",
                     type="farm_pond", area_ha=0.3, lined=True)
print(p.get("note"), p.get("predicted"))
suit = s.site_suitability({"slope_pct": 3, "stream_order": 2, "catchment_ha": 4,
                           "drainage_distance_m": 100, "land_use": "single kharif", "soil_group": "C"},
                          state="Maharashtra", district="Pune", tehsil="Daund", mws="18_63286", area_ha=0.3)
print([(x["structure"], x["verdict"]) for x in suit])