"""Impact projection (seft/impact/projection.py, knowledge/impact/projection.json)."""
import json, math
from seft.impact.projection import Projector, crude_projection, works_rows, summary_lines
from seft.util import ROOT, load_json

CTX = {'uid': 'm1', 'precip_mean': 961, 'runoff_ratio': 0.14, 'ctx_aquifer': 'alluvium', 'ctx_terrain': 'plain',
       'area_ha': 1300, 'swb_frac': 0.005}

def P():
    return Projector()

def test_knowledge_complete():
    K = P().K
    refs = {r['id'] for r in load_json(ROOT / 'knowledge' / 'impact' / 'references.json')['references']}
    for cid, c in K['constants'].items():
        assert {'value', 'unit', 'label', 'about', 'basis', 'sources'} <= set(c), cid
        assert c['basis'] in ('norm', 'literature', 'empirical', 'programme', 'definition', 'assumption'), cid
        assert set(c['sources']) <= refs, cid
    fams = {f['id'] for f in K['families']}
    for t in K['work_types']:
        assert t['family'] in fams, t['id']
    for s in K['plantations']['species'].values():
        assert set(s['sources']) <= refs

def test_every_type_projects():
    p = P()
    for t in p.types:
        r = p.project_work({'id': t['id'], 'work_type': t['cc_names'][0], 'year': 2026}, CTX, 5)
        assert r['type'] == t['id'] and len(r['series']) == 5
        assert all(v >= 0 for v in r['first_year'].values())

def test_gec_check_dam():
    p = P()
    r = p.project_work({'id': 'cd', 'work_type': 'Check dam', 'length_ft': 50, 'height_ft': 5, 'width_ft': 3}, CTX, 3)
    L, H = 50 * 0.3048, 5 * 0.3048
    S = L * H * (H / 0.005) / 3
    assert math.isclose(r['first_year']['recharge_m3'], S * 1.5 * 0.4, rel_tol=1e-3)

def test_decay_and_maintenance():
    p = P()
    new = p.project_work({'id': 'a', 'work_type': 'Percolation tank'}, CTX, 11)
    assert math.isclose(new['series'][10]['recharge_m3'], new['series'][0]['recharge_m3'] / 2, rel_tol=1e-2)
    rep = p.project_work({'id': 'b', 'work_type': 'Percolation tank', 'repairs': ['Breach_in_embankments']}, CTX, 2)
    assert rep['kind'] == 'maintenance' and math.isclose(rep['first_year']['recharge_m3'], new['first_year']['recharge_m3'] * 0.25, rel_tol=1e-2)
    des = p.project_work({'id': 'c', 'work_type': 'Community Pond', 'repairs': ['De_sitling'], 'silt': 'High', 'wb_area_ha': 1}, CTX, 2)
    assert des['restored_m3'] == 7000.0

def test_plantation_growth_matches_mango_stock():
    p = P()
    inc = p.growth_increments(12, 12)
    assert math.isclose(sum(inc), 0.9, rel_tol=1e-6)
    r = p.project_work({'id': 'p', 'work_type': 'Plantation', 'species': ['Mango'], 'saplings': 100}, CTX, 12)
    stock_c = sum(x['carbon_tco2'] for x in r['series']) / (44 / 12)
    assert math.isclose(stock_c / r['trees_alive'] * 1000, 11 * 12, rel_tol=0.02)     # ~130 kg C per tree at 12 years

def test_wells_have_no_water_and_carry_statement():
    r = crude_projection([{'id': 'w', 'work_type': 'Well', 'demand_type': 'Individual_demand'}], contexts={'w': CTX})
    assert r['works'][0]['first_year']['recharge_m3'] == 0 and 'wells_canals' in r['statements']
    assert r['works'][0]['households'] == 1

def test_runoff_cap_warns_not_scales():
    ctx = dict(CTX, area_ha=10, swb_frac=0.2)
    works = [{'id': str(i), 'work_type': 'Percolation tank'} for i in range(5)]
    r = crude_projection(works, contexts={str(i): ctx for i in range(5)})
    cap = r['runoff_cap'][0]
    assert cap['warning'] and 'not scaled' in cap['message']
    one = crude_projection(works[:1], contexts={'0': ctx})
    assert math.isclose(r['village']['first_year']['recharge_m3'], 5 * one['village']['first_year']['recharge_m3'], rel_tol=1e-6)

def test_equity_and_unmatched():
    S = [dict(name='A', lat=24.0, lon=86.0, number_households=100, count_sc=50, count_st=0, count_obc=50, count_general=0, landless_farmers=20),
         dict(name='B', lat=24.1, lon=86.1, number_households=100, count_sc=0, count_st=100, count_obc=0, count_general=0, landless_farmers=0)]
    works = [{'id': '1', 'work_type': 'Check dam', 'settlement': 'a '}, {'id': '2', 'work_type': 'Check dam', 'settlement': 'nowhere'}]
    r = crude_projection(works, S, contexts={'1': CTX, '2': CTX})
    e = r['equity']
    assert [m['how'] for m in e['matches']] == ['name', 'unmatched']
    st = next(g for g in e['groups'] if g['id'] == 'st')
    assert math.isclose(st['demand_share'], 0.25, rel_tol=1e-6)        # half of the unmatched work, all of B
    assert e['index_demands'] < 1 and e['landless']['benefit_share'] == 0.0   # check dams are land-based
    r2 = crude_projection(works, S, contexts={'1': CTX, '2': CTX}, weights={'st': 3})
    assert r2['equity']['weights']['st'] == 3

def test_example_plan_rows():
    plan = load_json(ROOT / 'examples' / 'projection' / 'godda_plan.json')
    r = crude_projection(plan['works'], plan['settlements'])
    rows = works_rows(r)
    assert len(rows) == len(plan['works']) and summary_lines(r)
    assert r['women']['individual_demands'] >= 1

def test_forest_patch_layers_and_ntfp_income():
    w = {'id': 'f', 'work_type': 'Forest', 'condition': 'open', 'activities': [{'activity': 'ANR', 'area_ha': 20},
         {'activity': 'Forest fire prevention / management', 'area_ha': 35}, {'activity': 'Sustainable NTFP management', 'area_ha': 15}]}
    p = P(); r = p.project_work(w, dict(CTX, precip_mean=1000), 3); C = p.C; T = p.K['forest']['types']['dry_deciduous']
    assert r['forest_ha'] == 35 and r['forest']['forest_type'] == 'dry_deciduous'
    # 20 ha restored at the full rate, the other 15 ha protected at half; open forest starts at 0.25 of 130 t/ha (above the 20 t/ha threshold)
    exp = (20 * T['growth'] + 15 * T['growth'] * C['rec_protection']) * (1 + T['r_high']) * C['c_fraction'] * C['c_to_co2']
    assert abs(r['first_year']['carbon_tco2'] - round(exp, 3)) < 1e-6
    assert r['first_year']['income_inr'] == 15 * C['ntfp_income_ha'] and r['households'] == 175   # no products: KPI fallback
    q = p.project_work(dict(w, ntfp_products=['mahua_flower'], collective_marketing=True), dict(CTX, precip_mean=1000), 3)
    gross = 4 * 77.5 * 15 * 35
    assert q['forest']['ntfp_value_start_inr'] == gross and q['series'][0]['ntfp_inr'] > gross * p.C['ntfp_premium_collective']
    g = p.project_work({'id': 'g', 'work_type': 'Grazing management', 'area_ha': 10, 'beneficiary_hh': 30}, dict(CTX, precip_mean=800), 2)
    assert g['grassland'] and g['households'] == 30
    assert abs(g['first_year']['carbon_tco2'] - round(10 * C['grass_soc_tc_ha'] * C['c_to_co2'], 3)) < 1e-6
    assert abs(g['first_year']['forage_t'] - round(10 * C['forage_semiarid'] * (C['graze_rotational'] - 1), 3)) < 1e-6
    assert g['first_year']['runoff_reduced_m3'] > 0 and g['first_year']['es_high_inr'] > g['first_year']['es_low_inr'] > 0

def test_forest_starting_condition_from_core_land_cover():
    p = P(); C = p.C
    ctx = dict(CTX, f_forest=0.3, f_shrub=0.1, f_barren=0.0)
    r = p.project_work({'id': 'f', 'work_type': 'Forest', 'activities': [{'activity': 'ANR', 'area_ha': 5}]}, ctx, 2)
    assert abs(r['forest']['start_condition'] - round((0.3 * C['cond_tree'] + 0.1 * C['cond_scrub']) / 0.4, 3)) < 1e-9
    g = p.project_work({'id': 'g', 'work_type': 'Grazing management', 'area_ha': 5}, dict(ctx, f_barren=0.1), 2)
    assert abs(g['forest']['start_condition'] - round((0.1 * C['cond_scrub'] + 0.1 * C['cond_barren']) / 0.2, 3)) < 1e-9
    f = p.project_work({'id': 'x', 'work_type': 'Forest', 'activities': [{'activity': 'Forest fire prevention / management', 'area_ha': 10}]}, dict(ctx, fire_per_100km2=4), 1)
    assert f['forest']['burnt_share'] == 0.01 and f['first_year']['fire_avoided_tco2'] > 0

def test_livelihood_counted_as_activity():
    r = P().project_work({'id': 'k', 'work_type': 'Kitchen garden', 'area_acres': 1, 'total_cluster': 12}, CTX, 2)
    assert r['households'] == 12 and r['first_year']['income_inr'] == 0 and r['kitchen_garden_ha'] > 0.4

def test_tree_condition_from_canopy_layers():
    p = P(); C = p.C
    env, _ = p.context_env(dict(CTX, acz=7, ccd_high_share=0.0, ch_short_share=1.0, ch_medium_share=0.0, ch_tall_share=0.0))
    c, d = p.tree_condition(env)
    z = p.K['forest']['acz']['7']; lo = (C['canopy_min_cover'] + z['ccd']) / 2     # low class at 35% cover
    cover = C['cond_open'] + (C['cond_moderate'] - C['cond_open']) * (lo - 25) / 30
    assert abs(c - cover * z['h_med'] / z['h_75']) < 1e-12 and d['acz'] == '7'
    env, _ = p.context_env(dict(CTX, acz=13, ccd_high_share=0.5, ch_short_share=1.0, ch_medium_share=0.0, ch_tall_share=0.0))
    assert p.tree_condition(env) == (C['cond_tree'], None)          # no canopy model in zone 13


def test_forest_inferred_from_commons_connect_forms():
    from seft.impact.projection import Projector
    P = Projector(); C = P.C
    S = [dict(name='Dom Tola', Cattle=40, Goats=60, Bail=6)]
    w = dict(id='c1', work_type='Forest', settlement='Dom Tola',
             cc=dict(fp_area='10_50', fp_households='60', fp_ntfp='mahua tendu', fp_problems='fire overgrazing', fp_degraded='yes',
                     fp_rules='yes', fp_rights='cfr', fpl_activities='anr grazing ntfp', fpl_households=55))
    ctx = dict(uid='x', precip_mean=1200, runoff_ratio=0.2, f_forest=0.3, f_shrub=0.1, f_barren=0.05, fire_per_100km2=0.1)
    r = P.project([w], S, {'c1': ctx})['works'][0]; f = r['forest']
    assert r['forest_ha'] == C['fp_area_10_50'] and r['households'] == 55
    assert [L['area_ha'] for L in f['layers']] == [C['fp_area_10_50'] * C['degraded_share'], C['fp_area_10_50'] * (1 - C['degraded_share'])]
    assert f['grazing_mode'] == 'rotational' and f['collective_marketing'] and f['fire_reported'] and f['burnt_share'] == C['fire_reported_floor']
    mf = next(p for p in f['ntfp_products'] if p['product'] == 'mahua_flower')
    cap = C['fp_area_10_50'] * P.K['forest']['products']['mahua_flower']['yield_ha'] * f['start_condition'] / C['cond_moderate']
    assert abs(mf['quantity'] - min(60 * P.K['forest']['products']['mahua_flower']['per_hh'], cap)) < 50   # degraded patch: limited by its yield
    tlu = 40 * 0.5 + 60 * 0.1 + 6 * 0.5
    assert f['livestock_tlu'] == tlu and r['first_year']['forage_t'] <= round(tlu * C['tlu_intake_t'] * C['commons_fodder_share'], 3) + 1e-9
    assert 'forest_cc' in r['statements'] and f['inferred']


def test_fisheries_valued_from_the_fish_a_year():
    from seft.impact.projection import Projector
    P = Projector(); C = P.C
    r = P.project_work(dict(id='L', work_type='Fisheries', cc=dict(fish_kg_year_fisheries=800)), {}, 5)
    assert r['first_year']['income_inr'] == round(800 * C['fish_price'] * C['fish_net_share'], 2) and r['fisheries']['source'] == 'livelihood form'
    d = P.project_work(dict(id='M', work_type='Fisheries'), {}, 5)
    assert d['first_year']['income_inr'] == round(C['fish_kg_group'] * C['fish_price'] * C['fish_net_share'], 2) and d['households'] == C['group_hh']
    i = P.project_work(dict(id='I', work_type='Fisheries', demand_type='Individual_demand'), {}, 5)
    assert i['fisheries']['fish_kg'] == round(C['fish_kg_group'] / C['group_hh'], 1) and i['households'] == 1
    assert P.project_work(dict(id='N', work_type='Fisheries', fish_kg_year=500, support='Storage_facilities'), {}, 5)['first_year']['income_inr'] == 0
    # an existing pond fished now adds its fish to the existing works' benefits, never to a new work
    pond = dict(id='E1', work_type='Community Pond', cc=dict(wbx_wbq_fishing='group', wbx_wbq_fish_kg=900))
    S = [dict(name='A', number_households=50, count_sc=20, count_general=30)]
    q = P.project([dict(pond, id='W1')], S, {}, 5, existing=[pond])
    assert 'fisheries' not in q['works'][0]


def test_kitchen_garden_vegetables_and_need():
    from seft.impact.projection import Projector
    P = Projector(); C = P.C
    r = P.project_work(dict(id='K', work_type='Kitchen garden', total_cluster=10, area_acres=0.5), {}, 3)
    g = r['kitchen_garden']
    assert g['vegetables_kg'] == 10 * C['kg_veg_garden'] and r['first_year']['vegetables_kg'] == g['vegetables_kg']
    assert g['share_of_need'] == round(C['kg_veg_garden'] / (C['persons_hh'] * C['veg_g_person_day'] / 1000 * 365), 3)
    small = P.project_work(dict(id='S', work_type='Kitchen garden', demand_type='Individual_demand', area_acres=0.005), {}, 3)['kitchen_garden']
    assert small['basis'] == 'limited by the area' and small['vegetables_kg'] < C['kg_veg_garden']


def test_ntfp_limited_by_patch_and_settlement_households():
    from seft.impact.projection import Projector
    P = Projector()
    S = [dict(name='Big', number_households=2000), dict(name='Small', number_households=20)]
    ctx = dict(uid='x', precip_mean=1200, runoff_ratio=0.2, f_forest=0.3, f_shrub=0.1, f_barren=0.05)
    def q(name):
        w = dict(id='f', work_type='Forest', settlement=name, cc=dict(fp_area='lt10', fp_ntfp='sal', fpl_activities='ntfp'))
        f = P.project([w], S, {'f': ctx})['works'][0]['forest']
        return {p['product']: p['quantity'] for p in f['ntfp_products']}
    big, small = q('Big'), q('Small')
    assert big['sal_leaves'] == small['sal_leaves']                       # sal leaves: per-hectare yield only
    f = P.project([dict(id='f', work_type='Forest', settlement='Big', cc=dict(fp_area='lt10', fp_ntfp='sal', fpl_activities='ntfp'))], S, {'f': ctx})['works'][0]['forest']
    c0 = f['start_condition']   # rounded; the quantity uses the exact condition
    assert abs(big['sal_leaves'] - P.C['fp_area_lt10'] * 200 * c0 / P.C['cond_moderate']) < 1.0


def test_livelihood_demands_reach_the_landless():
    from seft.impact.projection import Projector
    P = Projector()
    S = [dict(name='A', number_households=100, count_sc=50, count_general=50, landless_farmers=40, marginal_farmers=30)]
    for wt in ('Fisheries', 'Livestock'):
        r = P.project([dict(id='x', work_type=wt, demand_type='Individual_demand', settlement='A')], S, {}, 5)
        assert r['equity']['landless']['benefit_share'] == 0.4 and r['equity']['matches'][0]['benefit_kind'] == 'common'

def test_water_and_soil_services():
    p = P(); C = p.C; ctx = dict(CTX, f_shrub=0.1, f_barren=0.05)
    ws = [dict(id='b', work_type='Bunding:Contour bunds/ graded bunds', length_ft=5000),
          dict(id='t', work_type='Continuous contour trenches (CCT)', length_ft=3000),
          dict(id='d', work_type='Community Pond', repairs=['De_sitling'], silt='Moderate', wb_area_ha=2.0),
          dict(id='n', work_type='Community Pond', repairs=['De_sitling'], silt='Moderate', wb_area_ha=2.0, silt_to_fields=False),
          dict(id='f', work_type='Farm pond', count=4),
          dict(id='pl', work_type='Plantation', species=['Mango'], saplings=200, area_acres=5)]
    r = p.project(ws, contexts={w['id']: ctx for w in ws}, horizon=10); W = {x['id']: x for x in r['works']}
    b = W['b']   # bunds: area treated x cropland soil loss x (1 - P)
    assert b['soil']['p_factor'] == C['swc_p_bund'] and b['soil']['base_t_ha'] == C['eros_cropland']
    assert math.isclose(b['first_year']['erosion_avoided_t'], b['treated_ha'] * C['eros_cropland'] * (1 - C['swc_p_bund']), rel_tol=1e-3)
    assert b['series'][-1]['erosion_avoided_t'] < b['series'][0]['erosion_avoided_t']      # fades with the half-life
    assert W['t']['soil']['base_source'] == 'CoRE Stack scrub and barren land'
    d = W['d']['silt_nutrients']   # nutrients once, in the year of desilting; none when the silt stays off fields
    assert d['value_low_inr'] < d['value_high_inr'] and W['d']['series'][0]['es_nutrient_low_inr'] == d['value_low_inr']
    assert W['d']['series'][1]['es_nutrient_low_inr'] == 0 and 'silt_nutrients' not in W['n']
    r2 = p.project([dict(id='y', work_type='Community Pond', repairs=['De_sitling'], wb_area_ha=2.0, cc=dict(silt_to_fields='yes', silt_fields_share='50')),
                    dict(id='z', work_type='Community Pond', repairs=['De_sitling'], wb_area_ha=2.0, cc=dict(silt_to_fields='no'))], contexts={'y': ctx, 'z': ctx})
    y = r2['works'][0]['silt_nutrients']; assert y['share'] == 0.5 and y['source'] == 'form' and 'silt_nutrients' not in r2['works'][1]
    assert W['d']['silt_nutrients']['source'] == 'default'
    assert W['f']['first_year']['wetland_ha'] > 0 and 'water_harms' in W['f']['statements'] and 'es_low_inr' not in W['f']['first_year']
    pl = W['pl']['series']   # canopy services grow as the trees mature
    assert pl[-1]['habitat_ha'] > pl[0]['habitat_ha'] > 0 and pl[-1]['erosion_avoided_t'] > pl[0]['erosion_avoided_t']
    for x in r['works']:     # the parts add up to the total
        for row in x.get('series') or []:
            if 'es_low_inr' in row:
                for bnd in ('low', 'high'):
                    assert math.isclose(row[f'es_{bnd}_inr'], sum(row[f'es_{q}_{bnd}_inr'] for q in ('carbon', 'silt', 'nutrient', 'forage', 'other')), abs_tol=0.05)
    for s in ('swc_soil', 'silt_nutrients', 'wetland', 'water_harms', 'plantation_es'):
        assert s in r['statements']

def test_fish_protein():
    r = P().project([dict(id='f', work_type='Fisheries', total_cluster=10, fish_kg_year=500)], contexts={'f': CTX})
    f = r['works'][0]['fisheries']; C = P().C
    assert math.isclose(f['protein_kg'], 500 * C['fish_edible_share'] * C['fish_protein_share'], rel_tol=1e-3)
    assert math.isclose(f['protein_need_kg'], 10 * C['persons_hh'] * C['protein_g_person_day'] / 1000 * 365, rel_tol=1e-3)
