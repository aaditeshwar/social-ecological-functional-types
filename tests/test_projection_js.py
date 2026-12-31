"""The atlas's JavaScript copy of the impact projection (web/index.html, PrjEngine) gives the same results as
seft/impact/projection.py. Skipped when node is not installed."""
import json, re, shutil, subprocess, tempfile, math
from pathlib import Path
import pytest
from seft.impact.projection import Projector, knowledge

ROOT = Path(__file__).resolve().parents[1]
NODE = shutil.which('node')

def _js_source():
    html = (ROOT / 'web' / 'index.html').read_text(encoding='utf-8')
    i = html.index('const PyEval=(()=>{'); j = html.index('})();', i) + len('})();')
    a = html.index('/* PRJ-ENGINE START'); b = html.index('/* PRJ-ENGINE END */') + len('/* PRJ-ENGINE END */')
    return html[i:j] + '\n' + html[a:b]

CTX = {
    'dry': dict(uid='dry', precip_mean=650, runoff_ratio=0.08, ctx_aquifer='hard_rock', ctx_terrain='plain', area_ha=900, swb_frac=0.01,
                f_forest=0.05, f_shrub=0.2, f_barren=0.05, fire_per_100km2=0.5, acz=14, ccd_high_share=0.3, ch_short_share=0.5, ch_medium_share=0.5, ch_tall_share=0.0),
    'semi': dict(uid='semi', precip_mean=900, runoff_ratio=0.15, ctx_aquifer='hard_rock', ctx_terrain='undulating', area_ha=1500, swb_frac=0.02,
                 f_forest=0.25, f_shrub=0.1, f_barren=0.01, fire_per_100km2=3.2,
                 acz=7, ccd_high_share=0.004, ch_short_share=0.97, ch_medium_share=0.02, ch_tall_share=0.01),
    'humid': dict(uid='humid', precip_mean=1400, runoff_ratio=0.3, ctx_aquifer='alluvium', ctx_terrain='hilly', area_ha=2500, swb_frac=0.05,
                  f_forest=0.6, f_shrub=0.05, f_barren=0.0, fire_per_100km2=None,
                  acz='3', ccd_high_share=0.55, ch_short_share=0.2, ch_medium_share=0.3, ch_tall_share=0.5),
    'wet': dict(uid='wet', precip_mean=2900, runoff_ratio=0.4, ctx_aquifer='hard_rock', ctx_terrain='hilly', area_ha=800, swb_frac=0.01),
    'tiny': dict(uid='tiny', precip_mean=700, runoff_ratio=0.1, ctx_aquifer='hard_rock', ctx_terrain='undulating', area_ha=60, swb_frac=0.03),
}

def _cases():
    K = knowledge(); cases = []
    for name, tpl in K['templates'].items():
        if name.startswith('_') or not tpl['works']: continue
        for c in ('dry', 'semi', 'humid'):
            works = []
            for i, w in enumerate(tpl['works']):
                w = dict(w, id=f'{name}-{i}'); n = w.pop('wb', None)
                if n: w['wb_area_ha'] = [2.4, 1.1, 0.6][n - 1]
                works.append(w)
            cases.append(dict(name=f'{name}/{c}', works=works, ctx={w['id']: CTX[c] for w in works}))
    every = [dict(id=f"t{i}", work_type=t['cc_names'][0]) for i, t in enumerate(K['work_types'])]
    cases.append(dict(name='every type', works=every, ctx={w['id']: CTX['semi'] for w in every}))
    A = [{'activity': 'Assisted Natural Regeneration (ANR)', 'area_ha': 12}, {'activity': 'Forest fire prevention / management', 'area_ha': 30},
         {'activity': 'Sustainable NTFP management', 'area_ha': 18}, {'activity': 'Grazing management', 'area_ha': 35}, {'activity': 'Boundary protection / fencing', 'area_ha': 0}]
    fw = [dict(id='f1', work_type='Forest', activities=A, ntfp_products=['mahua_flower', {'product': 'tamarind', 'trees_per_ha': 3}, {'product': 'tendu', 'quantity': 40}, {'product': 'sal_seed'}, 'nonsense'], collective_marketing=True, year=2026),
          dict(id='f2', work_type='Forest', activities=A[:1], condition='scrub', forest_type='Tropical thorn forest', year=2027),
          dict(id='f3', work_type='Grazing management', area_ha=20, grazing_mode='protected', beneficiary_hh=12, year=2026),
          dict(id='f4', work_type='Grazing management', area_ha=9),
          dict(id='f5', work_type='Forest', activities={'Sacred groves': {'area_ha': 3}, 'Bamboo': 2}, condition='Dense'),
          dict(id='f6', work_type='Forest', activities=[{'activity': 'Forest fire prevention / management', 'area_ha': 50}], ntfp_products=['honey']),
          dict(id='f7', work_type='Plantation', species=['Teak', 'Mango'], saplings=300)]
    for c in ('dry', 'semi', 'humid', 'wet'):
        cases.append(dict(name=f'forest/{c}', works=fw, ctx={w['id']: CTX[c] for w in fw}, horizon=25))
    cases.append(dict(name='forest/no context', works=fw, ctx={}))
    # forests and fisheries inferred from the Commons Connect forms' answers
    S = [dict(name='Bada Gaon', number_households=400, Cattle=300, Goats='200', Bail=80, Poultry=500),
         dict(name='Dom Tola', number_households=45, Cattle=40, Goats=60, Sheep=10, Piggery=12)]
    ccw = [dict(id='c1', work_type='Forest', settlement='Dom Tola', cc=dict(fp_area='10_50', fp_households='60', fp_ntfp='mahua sal tendu', fp_problems='fire overgrazing cutting',
                fp_degraded='yes', fp_degraded_why='fire erosion', fp_land_use='produce', fp_rules='yes', fp_rights='cfr', fpl_activities='anr fire grazing ntfp native', fpl_households='55')),
           dict(id='c2', work_type='Forest', cc=dict(fp_area='gt100', fp_ntfp=['tamarind', 'harra'], fp_land_use='protected', fpl_activities=['grazing', 'patrol'], fpl_who='shg')),
           dict(id='c3', cc=dict(fp_area='dk', fp_ntfp='lac kusum honey', fp_problems='mining encroachment invasive harvesting regeneration habitat', fpl_activities='', ls_4_5='frequent')),
           dict(id='c4', work_type='Forest', condition='open', grazing_mode='rotational', cc=dict(fp_area='lt10', fp_households=20, fp_ntfp='char amla bahera', fpl_activities='fencing grazing sacred')),
           dict(id='c5', work_type='Fisheries', fish_kg_year=1200),
           dict(id='c6', work_type='Fisheries', cc=dict(fish_kg_year_fisheries='850'), support='Promotion_of_fisheries_in_seasonal_water_bodies_on_public_land'),
           dict(id='c7', work_type='Fisheries', fish_kg_year=600, support='Storage_facilities'),
           dict(id='c8', work_type='Fisheries'),
           dict(id='c9', work_type='Fisheries', demand_type='Individual_demand'),
           dict(id='c10', work_type='Kitchen garden', total_cluster=12, area_acres=0.3),
           dict(id='c11', work_type='Kitchen garden', demand_type='Individual_demand', area_acres=0.004),
           dict(id='c12', work_type='Kitchen garden'),
           dict(id='c13', work_type='Livestock'),
           dict(id='c16', work_type='Livestock', demand_type='Individual_demand'),
           dict(id='c17', work_type='Canal'), dict(id='c18', work_type='Canal', length_ft=600, width_ft=6, depth_ft=2),
           dict(id='c19', work_type='Canal', repairs=['Breach_in_embankments']),
           dict(id='c20', work_type='Drainage/soakage channels'), dict(id='c21', work_type='Diversion drains'),
           dict(id='c14', work_type='Forest', settlement='Bada Gaon', cc=dict(fp_area='gt100', fp_ntfp='mahua sal tamarind', fpl_activities='ntfp fire')),
           dict(id='c15', work_type='Forest', settlement='Dom Tola', cc=dict(fp_area='10_50', fp_ntfp='char karanj tendu', fpl_activities='ntfp'))]
    for c in ('dry', 'semi', 'humid', 'wet'):
        cases.append(dict(name=f'commons connect/{c}', works=ccw, ctx={w['id']: CTX[c] for w in ccw}, settlements=S))
    # one plan across three micro-watersheds (and a work with none): per-MWS totals and runoff caps
    span = [dict(w, id=f's{i}', year=2027 + i % 3) for i, w in enumerate(ccw[:4] + [dict(id='x', work_type='Check dam', length_ft=60, height_ft=6), dict(id='y', work_type='Farm pond', length_ft=50, width_ft=50, depth_ft=8, demand_type='Individual_demand')])]
    cx = [dict(CTX['dry'], uid='m-dry'), dict(CTX['semi'], uid='m-semi'), dict(CTX['humid'], uid='m-humid'), None]
    cases.append(dict(name='plan across micro-watersheds', works=span, ctx={w['id']: cx[i % 4] for i, w in enumerate(span) if cx[i % 4]}, settlements=S))
    exf = [dict(id='E1', work_type='Community Pond', cc=dict(wbx_wbq_fishing='group', wbx_wbq_fish_kg=900), settlement='Dom Tola'),
           dict(id='E2', work_type='Farm pond', cc=dict(select_multiple_uses_structure='Irrigation Aquaculture'), fish_kg_year='300', settlement='Bada Gaon'),
           dict(id='E3', work_type='Check dam', cc=dict(wbx_wbq_fishing='interest', wbx_wbq_fish_kg=500)),
           dict(id='E4', work_type='Fisheries', fish_kg_year=400, settlement='Dom Tola'),
           dict(id='E5', work_type='Community Pond', cc=dict(wbx_wbq_fishing='group'))]
    cases.append(dict(name='existing fished ponds', works=ccw, ctx={w['id']: CTX['semi'] for w in ccw + exf}, settlements=S, existing=exf))
    cases.append(dict(name='commons connect/no settlements', works=ccw, ctx={w['id']: CTX['semi'] for w in ccw}))
    es = [dict(id='v1', work_type='Community Pond', repairs=['De_sitling'], silt='High', wb_area_ha=1.7),
          dict(id='v2', work_type='Community Pond', repairs=['De_sitling'], silt_volume_m3=900, silt_to_fields=False),
          dict(id='v3', work_type='Check dam', repairs=['De_sitling'], silt='Moderate'),
          dict(id='v4', work_type='Continuous contour trenches (CCT)', repairs=['De_sitling'], length_ft=2000),
          dict(id='v5', work_type='Stone bunding', area_acres=6), dict(id='v6', work_type='Farm bund', length_ft=1200, spacing_ft=60),
          dict(id='v7', work_type='Large water body', length_ft=300, width_ft=200, depth_ft=10),
          dict(id='v8', work_type='Plantation', species=['Subabul', 'Neem'], saplings=500, model='Boundary_plantation', year=2027),
          dict(id='v9', work_type='Fisheries', total_cluster=9, fish_kg_year=700),
          dict(id='v10', work_type='Community Pond', repairs=['De_sitling'], silt='Low', wb_area_ha=1.2, cc=dict(silt_to_fields='no')),
          dict(id='v11', work_type='Farm pond', repairs=['De_sitling'], silt='High', cc=dict(silt_to_fields='yes', silt_fields_share='50')),
          dict(id='v12', work_type='Community Pond', repairs=['De_sitling'], wb_area_ha=0.8, silt_fields_share=0.3)]
    for c in ('dry', 'humid', 'tiny'):
        cases.append(dict(name=f'water and soil services/{c}', works=es, ctx={w['id']: CTX[c] for w in es}))
    cases.append(dict(name='water and soil services/no context', works=es, ctx={}))
    cap = [dict(id=f'p{i}', work_type='Percolation tank') for i in range(6)]
    cases.append(dict(name='runoff cap', works=cap, ctx={w['id']: CTX['tiny'] for w in cap}))
    plan = json.loads((ROOT / 'examples' / 'projection' / 'godda_plan.json').read_text())
    ws = [dict(w) for w in plan['works']]
    ex = [dict(id='E1', work_type='Check dam', settlement='Bada Gaon'), dict(id='E2', work_type='Farm pond', count=3, demand_type='Individual_demand'),
          dict(id='E3', work_type='Forest', activities=[{'activity': 'ANR', 'area_ha': 5}])]
    cases.append(dict(name='godda plan, existing', works=ws, existing=ex, ctx={str(w['id']): CTX['semi'] for w in ws + ex}, settlements=plan['settlements']))
    cases.append(dict(name='godda plan', works=ws, ctx={str(w['id']): CTX['humid'] for w in ws if not str(w['id']).startswith('X')},
                      settlements=plan['settlements'], weights={'sc': 2}))
    cases.append(dict(name='godda no context', works=ws, ctx={}, settlements=plan['settlements']))
    return cases

def _close(a, b, path='', bad=None):
    bad = [] if bad is None else bad
    if isinstance(a, dict) and isinstance(b, dict):
        for k in set(a) | set(b):
            if k in ('about',): continue
            _close(a.get(k), b.get(k), f'{path}.{k}', bad)
    elif isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)):
        if len(a) != len(b): bad.append((path, 'len', len(a), len(b)))
        else:
            for i, (x, y) in enumerate(zip(a, b)): _close(x, y, f'{path}[{i}]', bad)
    elif isinstance(a, bool) or isinstance(b, bool):
        if bool(a) != bool(b) or (a is None) != (b is None): bad.append((path, a, b))
    elif isinstance(a, (int, float)) and isinstance(b, (int, float)):
        if not math.isclose(a, b, rel_tol=1e-9, abs_tol=1e-6): bad.append((path, a, b))
    elif a != b: bad.append((path, a, b))
    return bad

@pytest.mark.skipif(NODE is None, reason='node not installed')
def test_js_engine_matches_python():
    K = knowledge(); P = Projector(K); cases = _cases()
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        (d / 'k.json').write_text(json.dumps(K)); (d / 'c.json').write_text(json.dumps(cases))
        (d / 'run.js').write_text(_js_source() + '''
const fs=require("fs"); const K=JSON.parse(fs.readFileSync(process.argv[2])), cases=JSON.parse(fs.readFileSync(process.argv[3]));
const E=PrjEngine.make(K); console.log(JSON.stringify(cases.map(c=>E.project(c.works,c.settlements||null,c.ctx,c.horizon||null,c.weights||null,c.existing||null))));''')
        js = json.loads(subprocess.run([NODE, str(d / 'run.js'), str(d / 'k.json'), str(d / 'c.json')], capture_output=True, text=True, check=True).stdout)
    for c, j in zip(cases, js):
        py = json.loads(json.dumps(P.project(c['works'], c.get('settlements'), c['ctx'], c.get('horizon'), c.get('weights'), c.get('existing'))))
        bad = _close(py, j)
        assert not bad, (c['name'], bad[:8])
