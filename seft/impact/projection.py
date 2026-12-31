"""Impact projection of Commons Connect works (ex-ante, outcome layer).

Crude per-site estimates of recharge, drought-protected area, households, income and plantation carbon from the
dimensions on the Commons Connect planning forms and the landscape context of the micro-watershed (MWS) that holds
each work; year-by-year decay of structures and growth of plantations; village totals (sums, no union); a runoff-cap
check per MWS (warning only); and a caste-based equity index on demands and on benefits.

Everything numeric lives in knowledge/impact/projection.json (constants with their basis and sources, variables,
families of rules, work types, maintenance, plantations, timing, runoff cap, equity). This module only applies it.

project(works, settlements=None, contexts=None, ...) is pure: contexts maps a work id to its MWS context
({uid, precip_mean, runoff_ratio, ctx_aquifer, ctx_terrain, area_ha, swb_frac}). core_seft's Session.crude_projection
resolves the contexts from the cache (the MWS holding each work's location) and calls this.

Work (one dict per Commons Connect form submission):
  id, work_type (the form's name, e.g. 'Check dam', or a type id), maintenance (bool; default: True if repairs given),
  lat, lon, length_ft, width_ft, height_ft, depth_ft, diameter_ft, spacing_ft, area_acres, count (default 1),
  demand_type ('Community_demand' | 'Individual_demand' | ...), gender, settlement (typed name), beneficiary_hh,
  repairs (list of the form's repair names), silt ('Low' | 'Moderate' | 'High'), silt_volume_m3, wb_area_ha,
  year (completion or planting year), and for plantations: species (list), saplings, model.
Settlement: name, lat, lon, number_households, count_sc, count_st, count_obc, count_general, landless_farmers,
  marginal_farmers.
"""
import difflib, math, re
from ..expr import evaluate
from ..util import knowledge_dir, load_json

DIMS = {'L': 'length_ft', 'W': 'width_ft', 'H': 'height_ft', 'D': 'depth_ft', 'DIA': 'diameter_ft'}
WATER = ('recharge_m3', 'protect_ha', 'income_inr')

def knowledge():
    return load_json(knowledge_dir() / 'impact' / 'projection.json')

def _num(v):
    """A number from the form: 12, '12', '12 ft', '12.5'; None when missing or not a number."""
    if v is None or isinstance(v, bool): return None
    if isinstance(v, (int, float)): return float(v) if math.isfinite(v) else None
    m = re.search(r'-?\d+(?:\.\d+)?', str(v))
    return float(m.group()) if m else None

def _norm(s):
    return re.sub(r'[^a-z0-9%]+', '', str(s or '').lower())

def _opts(v):
    """A Commons Connect answer as normalised option ids: a list, or ODK's space-separated multiple choice."""
    if v is None: return []
    xs = v if isinstance(v, (list, tuple)) else str(v).split()
    return [_norm(x) for x in xs if _norm(x)]

def fish_kg(w, field):
    """Fish a year (kg) the forms record: the work's fish_kg_year, else its Commons Connect answer (field)."""
    kg = _num(w.get('fish_kg_year'))
    return kg if kg is not None else _num((w.get('cc') or {}).get(field))

def _fished(w):
    """A waterbody the waterbody form says is fished now, with the fish it gives a year (kg), else None."""
    if _norm(w.get('work_type') or w.get('type')) in ('fisheries', 'fishery'): return None
    cc = w.get('cc') or {}
    if not ('group' in _opts(cc.get('wbx_wbq_fishing')) or 'aquaculture' in _opts(cc.get('select_multiple_uses_structure'))): return None
    return fish_kg(w, 'wbx_wbq_fish_kg')

def _settlement_hh(K, w, settlements):
    """Households of the settlement a work is matched to by name (or the only settlement given). -> (households, name)"""
    f = K['equity']['households_field']
    sts = [x for x in settlements or [] if _num(x.get(f))]
    nm = w.get('settlement')
    m = [x for x in sts if _norm(x.get('name') or x.get('Settlements_name')) == _norm(nm)] if nm else (sts if len(sts) == 1 else [])
    return (_num(m[0][f]), m[0].get('name') or m[0].get('Settlements_name')) if m else (None, None)

def _tlu(K, settlements, name=None):
    """Tropical livestock units of the settlements (all, or the one named), from the settlement form's counts. None if none."""
    T = {_norm(k): v for k, v in K['forest']['tlu'].items()}; tot = None
    for st in settlements or []:
        if name and _norm(st.get('name') or st.get('Settlements_name')) != _norm(name): continue
        for k, v in st.items():
            f = T.get(_norm(k)); x = _num(v)
            if f is not None and x is not None: tot = (tot or 0.0) + f * x
    return tot

class Projector:
    def __init__(self, K=None):
        self.K = K or knowledge()
        self.C = {k: v['value'] for k, v in self.K['constants'].items()}
        self.fam = {f['id']: f for f in self.K['families']}
        self.types = self.K['work_types']
        self.by_name = {}
        for t in self.types:
            self.by_name[_norm(t['id'])] = t
            self.by_name[_norm(t['label'])] = t
            for n in t['cc_names']: self.by_name[_norm(n)] = t

    # ------------------------------------------------------------------ one work
    def work_type(self, w):
        name = w.get('work_type') or w.get('type') or ''
        if _norm(name) in ('plantation', 'agrohorticulture', 'plantations'): return 'plantation'
        if w.get('species') or w.get('saplings'): return 'plantation'
        if _norm(name) in ('forest', 'forestpatch', 'forestplanning') or w.get('activities'): return 'forest'
        if isinstance(w.get('cc'), dict) and any(str(k).startswith(('fp_', 'fpl_')) for k in w['cc']): return 'forest'
        if self.forest_activity(name): return 'forest'
        if _norm(name) in ('livestock', 'kitchengarden', 'kitchengardens', 'didibadi', 'poshanvatika', 'fisheries', 'fishery'): return 'livelihood'
        return self.by_name.get(_norm(name))

    def forest_activity(self, name):
        A = self.K['forest']['activities']; n = _norm(name)
        if not n: return None
        for k, a in A.items():
            if n in (_norm(k), _norm(a['label'])) or (len(n) > 3 and n in _norm(a['label'])): return k
        return None

    def context_env(self, ctx):
        """The MWS context as expression variables, with the knowledge's defaults where missing."""
        D = self.K['context_defaults']; ctx = dict(ctx or {}); used_default = []
        def g(k):
            v = ctx.get(k)
            if v is None or (isinstance(v, float) and math.isnan(v)):
                used_default.append(k); return D.get(k)
            return v
        precip = float(g('precip_mean')); rr = float(g('runoff_ratio'))
        aq = str(g('ctx_aquifer') or 'hard_rock'); aq = 'alluvium' if 'alluv' in aq.lower() else 'hard_rock'
        terr = str(g('ctx_terrain') or 'undulating').lower()
        env = dict(self.C, precip=precip, runoff_mm=rr * precip, aquifer=aq, terrain=terr,
                   mws_area=ctx.get('area_ha'), swb_frac=ctx.get('swb_frac'),
                   f_tree=ctx.get('f_forest'), f_shrub=ctx.get('f_shrub'), f_barren=ctx.get('f_barren'),
                   fire_rate=ctx.get('fire_per_100km2'), ccd_high=_val(ctx.get('ccd_high_share')),
                   ch_short=_val(ctx.get('ch_short_share')), ch_medium=_val(ctx.get('ch_medium_share')), ch_tall=_val(ctx.get('ch_tall_share')),
                   acz=None if ctx.get('acz') is None else str(ctx.get('acz')))
        for vid in ('fillings', 'wet_days', 'bed_slope'):
            env[vid] = evaluate(self.K['variables'][vid]['expr'], env)
        return env, used_default

    def project_work(self, w, ctx=None, horizon=None, settlements=None):
        horizon = int(horizon or self.C['horizon_years'])
        t = self.work_type(w)
        out = dict(id=w.get('id'), work_type=w.get('work_type') or w.get('type'), flags=[], inputs={})
        if t is None:
            out.update(type=None, family=None, flags=['unknown work type: not projected'])
            return out
        env, defaulted_ctx = self.context_env(ctx)
        out['mws'] = (ctx or {}).get('uid')
        if not ctx or not ctx.get('uid'): out['flags'].append('no micro-watershed for this location: default landscape context used')
        elif defaulted_ctx: out['flags'].append('context missing (' + ', '.join(defaulted_ctx) + '): defaults used')
        out['context'] = {k: env[k] for k in ('precip', 'runoff_mm', 'aquifer', 'terrain', 'fillings', 'wet_days', 'bed_slope')}
        if t == 'plantation':
            return self._plantation(w, out, horizon, env)
        if t == 'forest':
            return self._forest(w, out, horizon, env, settlements)
        if t == 'livelihood':
            return self._livelihood(w, out, horizon, ctx)
        out.update(type=t['id'], type_label=t['label'], family=t['family'])
        F = self.fam[t['family']]
        # dimensions, metres; defaults where the form has none
        n = _num(w.get('count')) or 1.0
        for v, f in DIMS.items():
            x = _num(w.get(f))
            if v == 'D' and x is None and t['id'] == 'community_pond': x = _num(w.get('height_ft'))   # request F3
            if x is None and v in t['defaults_ft']:
                x = t['defaults_ft'][v]; out['flags'].append(f'{f} not given: default {x:g} ft')
            out['inputs'][f] = x
            env[v] = (x or 0.0) * self.C['ft_m']
        sp = _num(w.get('spacing_ft'))
        env['spacing'] = sp * self.C['ft_m'] if sp else (self.C['bund_spacing_m'] if t['family'] == 'bund' else self.C['trench_spacing_m'])
        env['S'] = evaluate(t['storage'], env) * n if t.get('storage') else 0.0
        env['A'] = evaluate(t['area'], env) * n if t.get('area') else 0.0
        area_ac = _num(w.get('area_acres'))
        if area_ac and t.get('treated'):
            env['T'] = area_ac * self.C['acre_ha'] * 10000
        else:
            env['T'] = evaluate(t['treated'], env) * n if t.get('treated') else 0.0
        design = {k: float(evaluate(F['rules'][r], env) or 0.0) for k, r in (('recharge_m3', 'recharge'), ('protect_ha', 'protect_ha'))}
        out['storage_m3'] = round(env['S'], 1); out['treated_ha'] = round(env['T'] / 10000, 3)
        maint = bool(w.get('maintenance')) or bool(w.get('repairs'))
        out['kind'] = 'maintenance' if maint else 'new'
        if maint:
            r = self._restored_share(w, t, F, env, out)
            first = {k: v * r for k, v in design.items()}
            out['restored_share'] = round(r, 3)
        else:
            first = design
        rabi = float(evaluate(F['rules']['rabi_ha'], env) or 0.0) * (out.get('restored_share', 1.0) if maint else 1.0) if F['rules'].get('rabi_ha') else 0.0
        if rabi: out['irrigated_ha'] = round(rabi, 3)
        first['income_inr'] = self.income(first['recharge_m3'], first['protect_ha'], rabi)
        out['first_year'] = {k: round(v, 2) for k, v in first.items()}
        out['households'] = self.households(w, first['protect_ha'])
        hl = F.get('half_life'); hl = self.C[hl] if hl else None
        out['half_life'] = hl
        out['series'] = [{k: round(v * (0.5 ** (i / hl) if hl else 1.0), 2) for k, v in first.items()} for i in range(horizon)]
        out['capture_m3'] = self._capture(F['id'], env, out, first)
        self._structure_services(w, t, F, env, out, maint, hl, horizon)
        if F['id'] == 'none': out['flags'].append('not quantified: ' + (t.get('note') or F['about']))
        if F['id'] == 'access': out['statement'] = 'wells_canals'
        if t['id'] == 'canal': out['statement'] = 'wells_canals'
        return out

    def _structure_services(self, w, t, F, env, out, maint, hl, horizon):
        """Ecosystem services of water and soil works: soil kept in place by trenches and bunds, nutrients in desilted silt spread on
        fields, and the wetland habitat of new ponds; the costs of new open water are stated, not quantified."""
        C = self.C; fid = F['id']; stm = []
        decay = [0.5 ** (i / hl) if hl else 1.0 for i in range(horizon)]
        sed = [0.0] * horizon; nut = [(0.0, 0.0)] * horizon; extra = [{} for _ in range(horizon)]; es = False
        if fid in ('trench', 'bund') and t['id'] != 'drainage_channel' and env['T'] > 0:
            if fid == 'bund': base, src = C['eros_cropland'], 'sloping farmland'
            else:
                s_, b_ = env.get('f_shrub') or 0.0, env.get('f_barren') or 0.0
                base, src = ((s_ * C['eros_scrub'] + b_ * C['eros_barren']) / (s_ + b_), 'CoRE Stack scrub and barren land') if s_ + b_ > 0 else (C['eros_scrub'], 'scrub (default)')
            pf = C['swc_p_bund'] if fid == 'bund' else C['swc_p_trench']
            e1 = env['T'] / 10000 * base * (1.0 - pf) * out.get('restored_share', 1.0)
            for i in range(horizon):
                e = e1 * decay[i]; sed[i] = e * C['sediment_delivery'] / C['sediment_density']
                extra[i].update(erosion_avoided_t=round(e, 2), sediment_m3=round(sed[i], 2))
            out['soil'] = dict(base_t_ha=round(base, 2), base_source=src, p_factor=pf, treated_ha=out['treated_ha'])
            stm.append('swc_soil'); es = True
        cc = w.get('cc') if isinstance(w.get('cc'), dict) else {}
        stf = w.get('silt_to_fields', cc.get('silt_to_fields'))
        share = _num(w.get('silt_fields_share', cc.get('silt_fields_share')))
        share = C['silt_field_share'] if share is None else (share / 100.0 if share > 1 else share)
        if maint and str(out.get('repair', '')).startswith('desilting') and not (stf is not None and str(stf).strip().lower() in ('no', 'n', 'false', '0')):
            vol = out['restored_m3'] if out.get('restored_m3') is not None else env['S'] * out.get('restored_share', 0.0)
            tn = vol * share * C['sediment_density']
            n, p, k = tn * C['silt_n_g_kg'], tn * C['silt_p_g_kg'], tn * C['silt_k_g_kg']
            lo = n * C['n_price_low'] + tn * C['silt_p_avail_g_kg'] * C['p_price_low'] + k * C['k_price_low']
            hi = n * C['n_price_high'] + p * C['p_price_high'] + k * C['k_price_high']
            if horizon:
                nut[0] = (lo, hi); extra[0]['nutrients_kg'] = round(n + p + k, 2)
            out['silt_nutrients'] = dict(volume_m3=round(vol * share, 1), share=share, source='form' if (stf is not None or share != C['silt_field_share']) else 'default', n_kg=round(n, 1), p_kg=round(p, 1), k_kg=round(k, 1),
                                         value_low_inr=round(lo, 2), value_high_inr=round(hi, 2))
            stm.append('silt_nutrients'); es = True
        if fid == 'pond' and not maint and env['A'] > 0:
            w0 = env['A'] / 10000 * C['pond_water_share']
            for i in range(horizon): extra[i]['wetland_ha'] = round(w0 * decay[i], 3)
            stm.append('wetland')
        if (fid == 'pond' or t['id'] in ('check_dam', 'percolation_tank')) and not maint: stm.append('water_harms')
        for i, row in enumerate(out['series']):
            row.update(extra[i])
            if es: self._es(row, sed=sed[i], nut=nut[i])
        if out['series']: out['first_year'] = dict(out['series'][0])
        if es: stm.append('es_value')
        if stm: out['statements'] = stm

    def _restored_share(self, w, t, F, env, out):
        M = self.K['maintenance']
        names = {_norm(x) for x in M['desilting_names']}
        repairs = w.get('repairs') or []
        desilt = any(_norm(x) in names for x in repairs)
        silt = (w.get('silt') or M['default_silt']).strip().title() if isinstance(w.get('silt') or M['default_silt'], str) else M['default_silt']
        if silt not in M['silt_depth']: silt = M['default_silt']
        env['silt_depth'] = self.C[M['silt_depth'][silt]]; env['silt_fill'] = self.C[M['silt_fill'][silt]]
        env['silt_volume'] = _num(w.get('silt_volume_m3')) or 0.0
        env['wb_area'] = _num(w.get('wb_area_ha')) or 0.0
        if desilt:
            out['repair'] = f'desilting ({silt} silt)'
            if F['id'] in M['area_families']:
                if not env['A']: env['A'] = env['S'] / max(env.get('D') or env.get('H') or 1.0, 0.1)
                restored = evaluate(M['restore']['desilting_area'], env)
                if env['wb_area'] or env['silt_volume']:
                    out['flags'] = [f for f in out['flags'] if 'not given: default' not in f]
                    out['flags'].append('desilting volume from ' + ('the form' if env['silt_volume'] else 'the CoRE Stack water-spread area') +
                                        '; the rules scale the type\'s default design by the restored share')
                else:
                    out['flags'].append('no CoRE Stack waterbody area: the type footprint is used')
                out['restored_m3'] = round(restored, 1)
                return restored / env['S'] if env['S'] else 0.0
            return env['silt_fill']
        out['repair'] = 'repair'
        return self.C['repair_fraction']

    def _capture(self, fam, env, out, first):
        """Runoff a work takes out of the MWS in a year, for the runoff cap."""
        if fam in ('wcs', 'pond', 'subsurface', 'infield'):
            r = out.get('restored_share', 1.0)
            return round(env['S'] * r * (env['fillings'] if fam in ('wcs', 'pond') else self.C['runoff_events']), 1)
        return round(first['recharge_m3'], 1)

    def income(self, recharge, protect, irrigated=0.0):
        """Rabi income of the land the added groundwater (and a canal's command) irrigates, plus the kharif drought-protection gain."""
        C = self.C
        rabi_ha = recharge / (C['rabi_water_m'] * 10000) + irrigated
        return rabi_ha * C['acres_per_ha'] * C['income_per_acre'] + protect * C['acres_per_ha'] * C['income_per_acre'] * C['drought_income_gain']

    def households(self, w, protect):
        hh = _num(w.get('beneficiary_hh'))
        if hh is not None: return hh
        if _norm(w.get('demand_type')).startswith('individual'): return 1.0
        return round(protect * self.C['hh_per_protected_ha'], 2)

    # ------------------------------------------------------------------ plantations
    def growth_increments(self, t_mature, horizon):
        """Share of the asymptotic stock S_max added in each year: f(t + 1) − f(t), f(t) = (1 − e^(−k t))^c."""
        c = self.C['growth_shape']
        k = -math.log(1 - 0.9 ** (1 / c)) / max(t_mature, 1)
        f = lambda t: (1 - math.exp(-k * t)) ** c if t > 0 else 0.0
        return [f(i + 1) - f(i) for i in range(horizon)]

    def _es(self, row, carbon=0.0, sed=0.0, forage=0.0, hab=0.0, nut=(0.0, 0.0)):
        """Money value of ecosystem services, low and high, by part (es_<part>_low_inr ...) and in total (es_low_inr, es_high_inr)."""
        C = self.C
        parts = dict(carbon=(carbon * C['carbon_price_low'] * C['usd_inr'], carbon * C['carbon_price_high'] * C['usd_inr']),
                     silt=(sed * C['silt_cost_low'], sed * C['silt_cost_high']), nutrient=tuple(nut),
                     forage=(forage * 1000.0 * C['fodder_price_low'], forage * 1000.0 * C['fodder_price_high']),
                     other=(hab * C['es_other_low'] * C['usd_inr'], hab * C['es_other_high'] * C['usd_inr']))
        for j, b in enumerate(('low', 'high')):
            row[f'es_{b}_inr'] = round(parts['carbon'][j] + parts['silt'][j] + parts['forage'][j] + parts['other'][j] + parts['nutrient'][j], 2)
            for p in ES_PARTS: row[f'es_{p}_{b}_inr'] = round(parts[p][j], 2)
        return row

    def _plantation(self, w, out, horizon, env=None):
        P = self.K['plantations']; C = self.C
        out.update(type='plantation', type_label='Plantation (agrohorticulture)', family='plantation', kind='new')
        species = w.get('species') or []
        if isinstance(species, str): species = [s.strip() for s in re.split(r'[,;]', species) if s.strip()]
        known = {s.lower(): s for s in P['species']}
        sp = [known.get(str(s).lower(), 'Other') for s in species] or ['Other']
        if not species: out['flags'].append('no species given: "Other" used')
        saplings = _num(w.get('saplings'))
        model = w.get('model') or 'Orchard_development'
        M = P['models'].get(model) or next((m for k, m in P['models'].items() if _norm(k) == _norm(model) or _norm(m['label']) == _norm(model)), P['models']['Orchard_development'])
        area_ac = _num(w.get('area_acres'))
        if saplings is None:
            if area_ac:
                saplings = sum(area_ac * C['acre_ha'] * P['species'][s]['density'] * M.get('density_factor', 1) for s in sp) / len(sp)
                out['flags'].append('no sapling count: estimated from the area and spacing')
            else:
                saplings = 0; out['flags'].append('no sapling count or area: nothing projected')
        alive = saplings * C['sapling_survival']
        per = alive / len(sp)
        if area_ac: area = area_ac * C['acre_ha']
        elif M.get('area') == 'line': area = saplings * C['boundary_spacing_m'] * 3 / 10000
        else: area = sum(saplings / len(sp) / (P['species'][s]['density'] * M.get('density_factor', 1)) for s in sp)
        series = []
        incs = {s: self.growth_increments(P['species'][s]['t_mature'], horizon) for s in set(sp)}
        # canopy services by the forest rules: condition rises from the land's (scrub or barren) to plantation_condition as the trees mature
        env = env or self.context_env(None)[0]
        F = self.K['forest']; s_, b_ = env.get('f_shrub') or 0.0, env.get('f_barren') or 0.0
        c0 = (s_ * C['cond_scrub'] + b_ * C['cond_barren']) / (s_ + b_) if s_ + b_ > 0 else C['cond_scrub']
        cm = max(c0, C['plantation_condition'])
        ep = [[x, C[k]] for x, k in F['erosion_points']]; cnw = F['curve_numbers']['woods']
        e0 = _pw(ep, c0); q0 = _runoff_mm(env, _pw(cnw, c0))
        for i in range(horizon):
            tc = sum(per * P['species'][s]['kgc'] * P['species'][s]['t_mature'] / 0.9 / 1000 * incs[s][i] for s in sp)
            ct = tc * C['c_to_co2']
            share = sum(min(1.0, (i + 1) / P['species'][s]['t_mature']) for s in sp) / len(sp)
            ci = c0 + (cm - c0) * share
            eros = area * (e0 - _pw(ep, ci)); sed = eros * C['sediment_delivery'] / C['sediment_density']
            roff = area * 10.0 * (q0 - _runoff_mm(env, _pw(cnw, ci))); hab = area * (ci - c0)
            series.append(self._es(dict(carbon_tco2=round(ct, 3), recharge_m3=0.0, protect_ha=0.0, income_inr=0.0,
                                        erosion_avoided_t=round(eros, 2), sediment_m3=round(sed, 2), runoff_reduced_m3=round(roff, 1),
                                        habitat_ha=round(hab, 3)), carbon=ct, sed=sed))
        out['canopy'] = dict(start_condition=round(c0, 3), mature_condition=round(cm, 3))
        out['statements'] = ['plantation_es', 'es_value']
        out['inputs'] = dict(species=sp, saplings=saplings, area_acres=area_ac, model=model)
        out['species_split'] = {s: round(per, 1) for s in sp}
        out['trees_alive'] = round(alive, 1); out['plantation_ha'] = round(area, 3)
        out['first_year'] = series[0] if series else {}
        out['series'] = series
        out['households'] = self.households(w, 0.0)
        out['capture_m3'] = 0.0
        out['flags'].append('no fruit or timber income projected yet')
        return out

    # ------------------------------------------------------------------ forests and livelihoods
    def forest_type(self, w, env):
        T = self.K['forest']['types']; n = _norm(w.get('forest_type'))
        if n:
            for k, t in T.items():
                if n in (_norm(k), _norm(t['label'])) or (len(n) > 3 and n in _norm(t['label'])): return k, 'form'
        for k, t in T.items():
            if t['rain_max'] is None or env['precip'] < t['rain_max']: return k, 'rainfall'
        return list(T)[-1], 'rainfall'

    def tree_condition(self, env):
        """Condition of the micro-watershed's tree/forest land: from the CoRE Stack canopy density and height classes where
        the agro-climatic zone has thresholds, else cond_tree. -> (condition, details or None)."""
        F = self.K['forest']; C = self.C; z = F['acz'].get(env.get('acz') or '')
        h, sh, sm, st = env.get('ccd_high'), env.get('ch_short'), env.get('ch_medium'), env.get('ch_tall')
        if z is None or None in (h, sh, sm, st) or sh + sm + st <= 0:
            return C['cond_tree'], None
        pts = [[x, C[k]] for x, k in F['cover_points']]
        lo, hi = (C['canopy_min_cover'] + z['ccd']) / 2.0, (z['ccd'] + 100.0) / 2.0
        cover = _pw(pts, lo) * (1.0 - h) + _pw(pts, hi) * h
        hf = (sh * z['h_med'] / z['h_75'] + sm * 1.0 + st * z['h_max'] / z['h_75']) / (sh + sm + st)
        c = min(1.0, cover * hf)
        return c, dict(acz=env['acz'], acz_label=z['label'], high_density_share=h, short=sh, medium=sm, tall=st,
                       cover_condition=round(cover, 4), height_factor=round(hf, 4), tree_condition=round(c, 4))

    def from_cc(self, w, env, settlements=None):
        """Projection inputs inferred from the Commons Connect forest forms' answers (w['cc']: fp_* and fpl_* by option id,
        and the landscape form's ls_4_5). Fills only what the work does not give. -> (work, inferred notes, condition factor, fire named)"""
        F = self.K['forest']; C = self.C; cc = w.get('cc') or {}; w = dict(w); notes = []
        o = lambda k: _opts(cc.get(k))
        # area
        ak = next((v for k, v in F['cc_area'].items() if _norm(k) in o('fp_area')), None)
        area = C[ak] if ak else C['fp_area_default']
        notes.append(f"area {area:g} ha from the area class" if ak else f"area {area:g} ha: area class not known")
        degraded = 'yes' in o('fp_degraded')
        # activities
        if w.get('activities') is None:
            acts = []
            for a in o('fpl_activities'):
                key = next((v for k, v in F['cc_activities'].items() if _norm(k) == a), None)
                if key is None: continue
                ar = area * C['degraded_share'] if (degraded and F['activities'][key]['kind'] == 'restoration') else area
                acts.append(dict(activity=key, area_ha=ar))
            w['activities'] = acts
            notes.append('activities: ' + (', '.join(F['activities'][a['activity']]['label'] + f" {a['area_ha']:g} ha" for a in acts) or 'none planned')
                         + (f" (restoration on {C['degraded_share']:g} of the patch, reported degraded)" if degraded and any(F['activities'][a['activity']]['kind'] == 'restoration' for a in acts) else ''))
        # forest type: rainfall band, moved to the nearest type that every NTFP species named grows in; thorn in the Western Dry zone
        if not w.get('forest_type'):
            T = list(F['types']); ft, _ = self.forest_type({}, env); why = 'rainfall'
            if env.get('acz') in F['acz_thorn']: ft, why = 'thorn', 'Western Dry zone'
            ok = set(T)
            for sp in o('fp_ntfp'):
                ts = F['species_types'].get(sp)
                if ts and ok & set(ts): ok &= set(ts)
            if ft not in ok:
                i = T.index(ft); ft = min(ok, key=lambda k: (abs(T.index(k) - i), T.index(k))); why += ' and the NTFP species named'
            w['forest_type'] = ft; w['_ft_src'] = 'Commons Connect: ' + why; notes.append(f"forest type {F['types'][ft]['label']} ({why})")
        # starting condition: factor on the micro-watershed's estimate
        drivers = set()
        for q, ids in F['cc_drivers'].items():
            drivers |= {x for x in o(q) if x in [_norm(i) for i in ids]}
        fac = C['cond_degraded_factor'] if degraded else 1.0
        fac *= 1.0 - min(C['cond_driver_max'], C['cond_driver_step'] * len(drivers))
        prot = bool({'protected', 'sacred'} & set(o('fp_land_use')))
        if prot: fac *= C['cond_protected_factor']
        if 'yes' in o('fp_rules'): fac *= C['cond_rules_factor']
        why = ([f"{len(drivers)} drivers of degradation: {', '.join(sorted(drivers))}"] if drivers else []) + (['degraded areas reported'] if degraded else []) \
            + (['protected or sacred'] if prot else []) + (['community rules'] if 'yes' in o('fp_rules') else [])
        notes.append(f"starting condition × {fac:.3f}" + (f" ({'; '.join(why)})" if why else ''))
        fire = 'fire' in o('fp_problems') or 'fire' in o('fp_degraded_why') or 'frequent' in o('ls_4_5')
        # grazing
        if not w.get('grazing_mode') and any(a['activity'] == 'grazing' for a in w.get('activities') or []):
            w['grazing_mode'] = 'protected' if prot else 'rotational'; notes.append(f"grazing management: {w['grazing_mode']}")
        # NTFP
        hh_dep = _num(cc.get('fp_households')); hh_src = 'households depending on the patch'
        if hh_dep is None:
            hh_dep, nm = _settlement_hh(self.K, w, settlements)
            if hh_dep is not None: hh_src = f'households of {nm}'
        if w.get('ntfp_products') is None and o('fp_ntfp'):
            prods = []
            for sp in o('fp_ntfp'):
                for pk in F['cc_ntfp'].get(sp, []):
                    P_ = F['products'][pk]
                    conv = C['tendu_kg_per_bag'] if P_.get('per_hh_unit') == 'kg' and P_['unit'] != 'kg' else 1.0
                    qh = hh_dep * P_['per_hh'] / conv if (hh_dep is not None and P_.get('per_hh')) else None
                    qa = area * P_['yield_ha'] if P_.get('yield_ha') else None
                    # quantities settled in _forest, once the patch's condition and forest type are known
                    prods.append(dict(product=pk, _qh=qh, _qa=qa, _sp=sp))
            w['ntfp_products'] = prods
            notes.append('NTFP: ' + ', '.join(F['products'][x['product']]['label'] for x in prods) + (f" for {hh_dep:g} {hh_src}" if hh_dep is not None else ': no households known, per-hectare yields only'))
        if w.get('collective_marketing') is None:
            col = any(set(o(q)) & {_norm(i) for i in ids} for q, ids in F['cc_collective'].items())
            w['collective_marketing'] = col
            if col: notes.append('collective marketing (a group raises the demand, or CFR)')
        if w.get('beneficiary_hh') is None:
            hh = _num(cc.get('fpl_households')); hh = hh_dep if hh is None else hh
            if hh is not None: w['beneficiary_hh'] = hh
        return w, notes, fac, fire

    def _ntfp_quantities(self, prods, c0, ft, notes):
        """Products inferred from the forms: the smaller of households × what a household collects and the patch's area × what a
        hectare yields, the latter scaled by the patch's condition ÷ cond_moderate and, outside the sal-mahua belt, ntfp_offbelt_share;
        no per-hectare limit where the forest type is not one the species grows in."""
        F = self.K['forest']; C = self.C
        cr = c0 / C['cond_moderate']; ts = 1.0 if ft in ('dry_deciduous', 'moist_deciduous') else C['ntfp_offbelt_share']
        out, capped = [], []
        for x in prods:
            if not (isinstance(x, dict) and '_sp' in x): out.append(x); continue
            qh, qa = x.get('_qh'), x.get('_qa')
            types = F['species_types'].get(x['_sp'])
            qa = None if qa is None or (types and ft not in types) else qa * cr * ts
            q = min(qh, qa) if (qh is not None and qa is not None) else (qh if qh is not None else qa)
            if qh is not None and qa is not None and qa < qh: capped.append(F['products'][x['product']]['label'])
            out.append(dict(product=x['product']) if q is None else dict(product=x['product'], quantity=q))
        if notes is not None and capped:
            notes.append(f"NTFP limited by the patch's yield (condition {c0:.2f} ÷ {C['cond_moderate']:g}" + ('' if ts == 1.0 else f", × {ts:g} outside the sal-mahua belt") + f"): {', '.join(capped)}")
        return out

    def _forest(self, w, out, horizon, env, settlements=None):
        F = self.K['forest']; C = self.C; co2 = C['c_to_co2']; cf = C['c_fraction']
        inferred, cfac, fire_named = None, 1.0, False
        if isinstance(w.get('cc'), dict):
            w, inferred, cfac, fire_named = self.from_cc(w, env, settlements)
        out.update(type='forest', type_label='Forest patch', family='forest', kind='new')
        acts = w.get('activities')
        if acts is None or (not acts and inferred is None):      # one activity given as the work type
            acts = [dict(activity=w.get('work_type') or w.get('type'), area_ha=w.get('area_ha'))]
        if isinstance(acts, dict): acts = [dict(activity=k, **(v if isinstance(v, dict) else {'area_ha': v})) for k, v in acts.items()]
        rows, kind_area = [], {}
        for a in acts:
            key = self.forest_activity(a.get('activity') or a.get('name'))
            if key is None:
                out['flags'].append(f"unknown forest activity {a.get('activity')!r}"); continue
            area = _num(a.get('area_ha')) or 0.0
            kind = F['activities'][key]['kind']
            rows.append(dict(activity=key, label=F['activities'][key]['label'], area_ha=area, kind=kind))
            if area > 0: kind_area[kind] = max(kind_area.get(kind, 0.0), area)
            if not area: out['flags'].append(f"{F['activities'][key]['label']}: no area" + (f" ({F['activities'][key]['extra']})" if F['activities'][key].get('extra') else ''))
        area = max([r['area_ha'] for r in rows] or [0.0])
        grassland = set(kind_area) == {'grazing'}
        fire_area = max([r['area_ha'] for r in rows if r['activity'] == 'fire'] or [0.0])
        graze_area = kind_area.get('grazing', 0.0); ntfp_area = kind_area.get('ntfp', 0.0)
        # forest type and starting condition
        ft, ft_src = self.forest_type(w, env); T = F['types'][ft]
        if w.get('_ft_src'): ft_src = w['_ft_src']
        ref, G = T['agb_ref'], T['growth']
        cond = _norm(w.get('condition'))
        ck = next((k for k in F['conditions'] if _norm(k) == cond), None) if cond else None
        a_, s_, b_ = (env.get('f_tree') or 0.0), (env.get('f_shrub') or 0.0), (env.get('f_barren') or 0.0)
        ct, canopy = self.tree_condition(env)
        if ck:
            c0, c_src = C[F['conditions'][ck]], f'form ({ck})'; cfac = 1.0
        elif grassland and s_ + b_ > 0:
            c0, c_src = (s_ * C['cond_scrub'] + b_ * C['cond_barren']) / (s_ + b_), 'CoRE Stack land cover (shrub/scrub, barren)'
        elif not grassland and a_ + s_ + b_ > 0:
            c0, c_src = (a_ * ct + s_ * C['cond_scrub'] + b_ * C['cond_barren']) / (a_ + s_ + b_), 'CoRE Stack land cover (tree/forest, shrub/scrub, barren)' + (f", tree condition from canopy density and height (zone {canopy['acz']})" if canopy else '')
        else:
            c0, c_src = (C['cond_scrub'] if grassland else C['cond_default']), 'default'
            out['flags'].append('no condition on the form and no CoRE Stack land cover: default starting condition')
        # layers: each part of the patch once, at the strongest activity covering it
        layers, covered = [], 0.0
        for kind in ('restoration', 'protection', 'ntfp', 'grazing'):
            ak = kind_area.get(kind, 0.0)
            if ak > covered:
                fac = 0.0 if grassland else C[F['recovery'][kind]]
                layers.append(dict(kind=kind, area_ha=ak - covered, factor=fac)); covered = ak
        if cfac != 1.0:
            c0 = min(1.0, c0 * cfac); c_src += ', adjusted by the forest patch form'
        S0 = c0 * ref
        if any('_sp' in x for x in w.get('ntfp_products') or [] if isinstance(x, dict)):
            w = dict(w, ntfp_products=self._ntfp_quantities(w['ntfp_products'], c0, ft, inferred))
        # fire, grazing, NTFP
        fr = env.get('fire_rate')
        p_burn = min(1.0, fr * C['fire_ha_per_detection'] / 10000.0) if fr is not None else 0.0
        if fire_named and p_burn < C['fire_reported_floor']: p_burn = C['fire_reported_floor']
        if fire_area and fr is None and not fire_named: out['flags'].append('no CoRE Stack fire data: no fire emissions avoided')
        fire_t = fire_area * p_burn * C['fire_fuel_t_ha'] * cf * co2 * C['fire_prevention_effect']
        mode = _norm(w.get('grazing_mode')) or 'rotational'
        if mode not in F['grazing_modes']: mode = 'rotational'
        base = C['forage_arid'] if env['precip'] < 500 else (C['forage_semiarid'] if env['precip'] < 1000 else C['forage_humid'])
        forage = graze_area * base * (C['graze_' + mode] - 1.0)
        tlu = _tlu(self.K, settlements, w.get('settlement')) if graze_area else None
        need = tlu * C['tlu_intake_t'] * C['commons_fodder_share'] if tlu is not None else None
        if need is not None and forage > need:
            forage = need; out['flags'].append("forage gain capped at the settlements' livestock fodder need")
        fodder = forage * 1000.0 * C['fodder_price']
        soc = graze_area * C['grass_soc_tc_ha'] * co2
        products, gross0 = [], 0.0
        Pk = F['products']
        for x in (w.get('ntfp_products') or []):
            if isinstance(x, str): x = {'product': x}
            pk = next((k for k in Pk if _norm(k) == _norm(x.get('product')) or _norm(Pk[k]['label']) == _norm(x.get('product'))), None)
            if pk is None:
                out['flags'].append(f"unknown NTFP product {x.get('product')!r}"); continue
            P_ = Pk[pk]; qty = _num(x.get('quantity'))
            if qty is None and P_.get('yield_per_tree'):
                tph = _num(x.get('trees_per_ha')); tph = P_['trees_per_ha'] if tph is None else tph
                qty = tph * P_['yield_per_tree'] * ntfp_area
            if qty is None:
                out['flags'].append(f"{P_['label']}: no quantity, not valued"); continue
            val = qty * P_['price']; gross0 += val
            products.append(dict(product=pk, label=P_['label'], quantity=round(qty, 1), unit=P_['unit'], price=P_['price'], value_inr=round(val, 2)))
        premium = C['ntfp_premium_collective'] if w.get('collective_marketing') else 0.0
        if ntfp_area and not products:
            out['flags'].append("NTFP management names no products: the KPI calculator's ntfp_income_ha is used")
        pw = _pw
        ep = [[x, C[k]] for x, k in F['erosion_points']]
        cnw = F['curve_numbers']['woods']; cnp = F['curve_numbers']['pasture']
        runoff_mm = lambda cn: _runoff_mm(env, cn)
        e0 = pw(ep, c0); q0 = runoff_mm(pw(cnw, c0))
        graze_eros = graze_area * e0 * C['eros_graze_' + mode] if grassland else 0.0
        graze_runoff = graze_area * 10.0 * (runoff_mm(cnp['open']) - runoff_mm(cnp[mode])) if grassland else 0.0
        series = []
        for i in range(horizon):
            seq = 0.0; cw = 0.0
            for L in layers:
                sp = min(ref, S0 + G * L['factor'] * i); sn = min(ref, S0 + G * L['factor'] * (i + 1))
                R = T['r_low'] if sn < T['r_threshold'] else T['r_high']
                seq += L['area_ha'] * (sn - sp) * (1.0 + R) * cf * co2
                cw += L['area_ha'] * sn / ref
            ci = cw / area if area else c0
            ratio = min(C['ntfp_stock_cap'], ci / c0) if c0 else 1.0
            ntfp = gross0 * ((1.0 + premium) * ratio - 1.0) if products else ntfp_area * C['ntfp_income_ha']
            eros = (area * (e0 - pw(ep, ci)) if not grassland else 0.0) + graze_eros
            sed = eros * C['sediment_delivery'] / C['sediment_density']
            roff = (area * 10.0 * (q0 - runoff_mm(pw(cnw, ci))) if not grassland else 0.0) + graze_runoff
            hab = area * (ci - c0) if not grassland else 0.0
            carbon = seq + soc
            series.append(self._es(dict(carbon_tco2=round(carbon, 3), recharge_m3=0.0, protect_ha=0.0, income_inr=round(ntfp + fodder, 2),
                               fire_avoided_tco2=round(fire_t, 3), erosion_avoided_t=round(eros, 2), sediment_m3=round(sed, 2),
                               runoff_reduced_m3=round(roff, 1), forage_t=round(forage, 3), habitat_ha=round(hab, 3),
                               ntfp_inr=round(ntfp, 2), fodder_inr=round(fodder, 2)), carbon=carbon + fire_t, sed=sed, forage=forage, hab=hab))
        out['inputs'] = dict(activities=rows)
        out['forest_ha'] = round(area, 3); out['grassland'] = grassland
        out['forest'] = dict(forest_type=ft, forest_type_label=T['label'], forest_type_source=ft_src, start_condition=round(c0, 3),
                             condition_source=c_src, canopy=canopy, reference_agb_t_ha=ref, growth_t_ha_yr=G,
                             layers=[dict(L, area_ha=round(L['area_ha'], 3)) for L in layers],
                             end_condition=round((sum(L['area_ha'] * min(ref, S0 + G * L['factor'] * horizon) / ref for L in layers) / area) if area else c0, 3),
                             burnt_share=round(p_burn, 4), grazing_mode=mode if graze_area else None, forage_base_t_ha=base if graze_area else None,
                             ntfp_products=products, ntfp_value_start_inr=round(gross0, 2), collective_marketing=bool(w.get('collective_marketing')),
                             livestock_tlu=None if tlu is None else round(tlu, 2), fodder_need_t=None if need is None else round(need, 2),
                             fire_reported=fire_named, inferred=inferred)
        out['first_year'] = dict(series[0]) if series else {}; out['series'] = series
        hh = _num(w.get('beneficiary_hh'))
        out['households'] = hh if hh is not None else round(area * C['hh_per_forest_ha'], 1)
        out['capture_m3'] = 0.0
        out['statements'] = ['forest_water', 'forest_soil', 'es_value'] + (['women_ntfp'] if ntfp_area else []) + (['forest_cc'] if inferred is not None else [])
        if len(rows) > 1: out['flags'].append('activities on one patch overlap: each part is credited once, at the strongest activity')
        return out

    def _livelihood(self, w, out, horizon, ctx=None):
        L = self.K['livelihood']; name = _norm(w.get('work_type') or w.get('type'))
        kind = 'kitchen_garden' if ('kitchen' in name or 'didi' in name or 'poshan' in name) else ('fisheries' if 'fish' in name else 'livestock')
        out.update(type=kind, type_label=L['types'][kind], family='livelihood', kind='new')
        ac = _num(w.get('area_acres'))
        out['kitchen_garden_ha'] = round(ac * self.C['acre_ha'], 3) if (kind == 'kitchen_garden' and ac) else 0.0
        members = _num(w.get('total_cluster') or w.get('members'))
        hh = _num(w.get('beneficiary_hh')); individual = _norm(w.get('demand_type')).startswith('individual')
        out['households'] = hh if hh is not None else (members if members else (1.0 if individual else self.C['group_hh']))
        zero = dict(carbon_tco2=0.0, recharge_m3=0.0, protect_ha=0.0, income_inr=0.0)
        out['capture_m3'] = 0.0; out['inputs'] = dict(support=w.get('support') or w.get('demands'))
        sup = _norm(w.get('support') or w.get('demands'))
        storage = kind == 'fisheries' and 'storage' in sup and 'promotion' not in sup
        kg = fish_kg(w, 'fish_kg_year_fisheries') if kind == 'fisheries' else None; src = 'livelihood form'
        if kind == 'fisheries' and kg is None and not storage:
            kg = self.C['fish_kg_group'] / self.C['group_hh'] if individual else self.C['fish_kg_group']
            src = 'default: ' + ("one household's share of a group" if individual else 'a group on a village pond')
        if kind == 'kitchen_garden':
            C = self.C; n = out['households'] or 1.0
            veg = n * C['kg_veg_garden']; why = 'a household garden each'
            if ac:
                byarea = ac * C['acre_ha'] * 10000 * C['kg_veg_m2']
                if byarea < veg: veg, why = byarea, 'limited by the area'
            need = n * C['persons_hh'] * C['veg_g_person_day'] / 1000.0 * 365
            row = dict(zero, vegetables_kg=round(veg, 1))
            out['first_year'] = dict(row); out['series'] = [dict(row) for _ in range(horizon)]
            out['kitchen_garden'] = dict(vegetables_kg=round(veg, 1), basis=why, households=n, need_kg=round(need, 1),
                                         share_of_need=round(min(1.0, veg / need), 3) if need else None, person_days=round(veg * 1000.0 / C['veg_g_person_day'], 1))
            out['statements'] = ['kitchen_garden']
            return out
        if kind == 'livestock':
            C = self.C; base = out['households'] * C['livestock_income_hh']
            row = dict(zero, income_inr=round(base * C['shelter_gain'], 2))
            out['first_year'] = dict(row); out['series'] = [dict(row) for _ in range(horizon)]
            out['livestock'] = dict(households=out['households'], livestock_income_inr=round(base, 2), gain_share=C['shelter_gain'])
            out['statements'] = ['livestock']
            return out
        if kind == 'fisheries' and kg and not storage:
            inc = round(kg * self.C['fish_price'] * self.C['fish_net_share'], 2)
            row = dict(zero, income_inr=inc)
            out['first_year'] = dict(row); out['series'] = [dict(row) for _ in range(horizon)]
            C = self.C; n = out['households'] or 1.0
            prot = kg * C['fish_edible_share'] * C['fish_protein_share']; need = n * C['persons_hh'] * C['protein_g_person_day'] / 1000.0 * 365
            out['fisheries'] = dict(fish_kg=round(kg, 1), source=src, protein_kg=round(prot, 1), households=n, protein_need_kg=round(need, 1),
                                    share_of_need=round(min(1.0, prot / need), 3) if need else None)
            out['statements'] = ['fisheries']
            return out
        if storage:
            out['first_year'] = dict(zero); out['series'] = [dict(zero) for _ in range(horizon)]
            out['flags'].append('fisheries storage facilities: post-harvest, counted as an activity')
            return out
        out['first_year'] = dict(zero); out['series'] = [dict(zero) for _ in range(horizon)]
        out['flags'].append('counted as an activity: the form records no quantities for water, carbon or income')
        return out

    # ------------------------------------------------------------------ village, runoff cap, equity
    def project(self, works, settlements=None, contexts=None, horizon=None, weights=None, existing=None):
        horizon = int(horizon or self.C['horizon_years'])
        contexts = contexts or {}
        res = [self.project_work(w, contexts.get(str(w.get('id'))), horizon, settlements) for w in works]
        start = min([int(w['year']) for w in works if _num(w.get('year'))] or [None]) if any(_num(w.get('year')) for w in works) else None
        # calendar alignment: each work's series starts at its own year
        years = list(range(start, start + horizon)) if start else list(range(horizon))
        def totals(idx):
            t = {m: [0.0] * horizon for m in METRICS}
            for k in idx:
                w, r = works[k], res[k]
                if not r.get('series'): continue
                off = (int(_num(w.get('year'))) - start) if (start and _num(w.get('year'))) else 0
                for i, row in enumerate(r['series']):
                    j = i + off
                    if j >= horizon: break
                    for m in t: t[m][j] += row.get(m, 0.0) or 0.0
            return t
        tot = totals(range(len(res)))
        village = dict(
            first_year={m: round(v[0], 2) for m, v in tot.items()},
            over_horizon={m: round(sum(v), 2) for m, v in tot.items()},
            by_year=[dict(year=y, **{m: round(tot[m][i], 2) for m in tot}) for i, y in enumerate(years)],
            households=round(sum(r.get('households') or 0 for r in res), 1),
            trees_alive=round(sum(r.get('trees_alive') or 0 for r in res), 1),
            plantation_ha=round(sum(r.get('plantation_ha') or 0 for r in res), 3),
            forest_ha=round(sum(r.get('forest_ha') or 0 for r in res), 3),
            kitchen_garden_ha=round(sum(r.get('kitchen_garden_ha') or 0 for r in res), 3),
            works=len(res), projected=sum(1 for r in res if r.get('series')),
            demand_reduction_m3=None,
        )
        # the same totals for each micro-watershed the plan reaches (a plan may span several; read one by filtering)
        by_mws = []
        for u in dict.fromkeys(r.get('mws') for r in res):
            idx = [k for k, r in enumerate(res) if r.get('mws') == u]; t = totals(idx)
            by_mws.append(dict(mws=u, works=len(idx), projected=sum(1 for k in idx if res[k].get('series')),
                               households=round(sum(res[k].get('households') or 0 for k in idx), 1),
                               trees_alive=round(sum(res[k].get('trees_alive') or 0 for k in idx), 1),
                               plantation_ha=round(sum(res[k].get('plantation_ha') or 0 for k in idx), 3),
                               forest_ha=round(sum(res[k].get('forest_ha') or 0 for k in idx), 3),
                               kitchen_garden_ha=round(sum(res[k].get('kitchen_garden_ha') or 0 for k in idx), 3),
                               first_year={m: round(v[0], 2) for m, v in t.items()}, over_horizon={m: round(sum(v), 2) for m, v in t.items()},
                               by_year=[dict(year=y, **{m: round(t[m][i], 2) for m in t}) for i, y in enumerate(years)]))
        village['by_mws'] = by_mws
        out = dict(works=res, village=village, horizon=horizon, years=years,
                   runoff_cap=self.runoff_cap(res, contexts, works),
                   statements=self._statements(res), knowledge_version=self.K.get('version'),
                   layer=self.K.get('layer'))
        if settlements:
            out['equity'] = self.equity(works, res, settlements, weights)
            if existing:
                rex = [self.project_work(w, contexts.get(str(w.get('id'))), horizon, settlements) for w in existing]
                self._fish(existing, rex)
                out['equity_existing'] = self.equity(existing, rex, settlements, weights)
                out['equity_with_existing'] = self.equity(list(existing) + list(works), rex + res, settlements, weights)
                out['existing_works'] = len(existing)
        out['women'] = self.women(works, village)
        return out

    def _fish(self, works, res):
        """Existing works: fish from a waterbody the waterbody form says is fished now, kg a year × fish_price, added to its income
        each year (a benefit already there, for the equity index of existing works; never credited to a new work)."""
        for w, r in zip(works, res):
            if not r.get('series') or not ('group' in _opts((w.get('cc') or {}).get('wbx_wbq_fishing')) or 'aquaculture' in _opts((w.get('cc') or {}).get('select_multiple_uses_structure'))): continue
            if _norm(w.get('work_type') or w.get('type')) in ('fisheries', 'fishery'): continue
            kg = _fished(w); src = 'waterbody form'
            if kg is None: kg, src = self.C['fish_kg_group'], 'default: a group on a village pond'
            if not kg: continue
            inc = kg * self.C['fish_price'] * self.C['fish_net_share']
            for row in r['series']: row['income_inr'] = round((row.get('income_inr') or 0.0) + inc, 2)
            r['first_year'] = dict(r['first_year'], income_inr=r['series'][0]['income_inr'])
            r['fisheries'] = dict(fish_kg=kg, source=src)
            r['statements'] = sorted(set(r.get('statements') or []) | {'fisheries'})

    def _statements(self, res):
        S = self.K['statements']
        keys = ['ex_ante', 'demand'] + sorted({r['statement'] for r in res if r.get('statement')} | {x for r in res for x in (r.get('statements') or [])})
        return {k: S[k] for k in keys if k in S}

    def runoff_cap(self, res, contexts, works):
        R = self.K['runoff_cap']; rows = {}
        for w, r in zip(works, res):
            uid = r.get('mws')
            if not uid: continue
            ctx = contexts.get(str(w.get('id'))) or {}
            if uid not in rows:
                env, _ = self.context_env(ctx)
                if env.get('mws_area') is None: continue
                env['swb_frac'] = env.get('swb_frac') or 0.0
                rows[uid] = dict(mws=uid, aquifer=env['aquifer'], runoff_m3=evaluate(R['runoff'], env),
                                 existing_m3=evaluate(R['existing'], env), cap=evaluate(R['cap'], env), new_m3=0.0, works=0)
            rows[uid]['new_m3'] += r.get('capture_m3') or 0.0; rows[uid]['works'] += 1
        out = []
        for x in rows.values():
            ro = x['runoff_m3'] or 0.0
            x['share_existing'] = round(x['existing_m3'] / ro, 3) if ro else None
            x['share_total'] = round((x['existing_m3'] + x['new_m3']) / ro, 3) if ro else None
            x['warning'] = bool(ro) and x['share_total'] > x['cap']
            for k in ('runoff_m3', 'existing_m3', 'new_m3'): x[k] = round(x[k], 0)
            if x['warning']:
                x['message'] = (f"Existing and planned structures would capture {x['share_total']:.0%} of this micro-watershed's "
                                f"annual runoff, above the {x['cap']:.0%} limit for {x['aquifer'].replace('_', ' ')} aquifers; "
                                "downstream users and streams may lose water. Results are not scaled down.")
            out.append(x)
        return out

    # ------------------------------------------------------------------ equity
    def match_settlement(self, w, S):
        E = self.K['equity']['match']
        name = _norm(w.get('settlement') or w.get('beneficiary_settlement'))
        names = {_norm(s.get('name')): i for i, s in enumerate(S)}
        if name and name in names: return names[name], 'name'
        if name:
            best = max(((difflib.SequenceMatcher(None, name, k).ratio(), i) for k, i in names.items() if k), default=(0, None))
            if best[0] >= E['min_similarity']: return best[1], 'similar name'
        lat, lon = _num(w.get('lat')), _num(w.get('lon'))
        if lat is not None and lon is not None:
            d = [(_km(lat, lon, _num(s.get('lat')), _num(s.get('lon'))), i) for i, s in enumerate(S)
                 if _num(s.get('lat')) is not None and _num(s.get('lon')) is not None]
            d = [x for x in d if x[0] <= E['max_km']]
            if d: return min(d)[1], 'nearest'
        return None, 'unmatched'

    def equity(self, works, res, settlements, weights=None):
        E = self.K['equity']; groups = [g['id'] for g in E['groups']]
        W = dict(E['weights']); W.update(weights or {})
        fields = {g['id']: g['field'] for g in E['groups']}
        S = []
        for s in settlements:
            cnt = {g: _num(s.get(fields[g])) or 0.0 for g in groups}
            tot_c = sum(cnt.values())
            hh = _num(s.get(E['households_field'])) or tot_c
            landless = min(_num(s.get(E['landless_field'])) or 0.0, hh) if hh else 0.0
            marginal = _num(s.get(E['marginal_field'])) or 0.0
            S.append(dict(name=s.get('name'), lat=s.get('lat'), lon=s.get('lon'), hh=hh, share={g: (cnt[g] / tot_c if tot_c else None) for g in groups},
                          cnt=cnt, landless=landless, marginal=marginal))
        pop = {g: sum(s['cnt'][g] for s in S) for g in groups}; pop_tot = sum(pop.values())
        hh_tot = sum(s['hh'] for s in S); landless_tot = sum(s['landless'] for s in S)
        common_types = set(E['common_types'])
        dem = {g: 0.0 for g in groups}; ben = {g: 0.0 for g in groups}; ben_tot = 0.0; dem_tot = 0.0
        ben_landless = 0.0; ben_lm = 0.0; matches = []
        for w, r in zip(works, res):
            if not r.get('series'): continue
            b = sum(row.get('income_inr', 0.0) or 0.0 for row in r['series'])
            i, how = self.match_settlement(w, S)
            alloc = [(i, 1.0)] if i is not None else [(j, 1.0 / len(S)) for j in range(len(S))]
            individual = _norm(w.get('demand_type')).startswith('individual')
            fam_kind = self.fam[r['family']]['kind'] if r['family'] in self.fam else ('common' if r['family'] == 'forest' else 'land')
            # livelihood demands (livestock, fisheries, kitchen gardens) need no farmland: they reach landless households too
            kind = 'common' if r['family'] in ('forest', 'livelihood') else ('land' if individual or (fam_kind == 'land' and r.get('type') not in common_types) else 'common')
            matches.append(dict(id=r['id'], settlement=S[i]['name'] if i is not None else None, how=how, benefit_kind=kind))
            for j, f in alloc:
                s = S[j]
                known = [g for g in groups if s['share'][g] is not None]
                if not known: continue
                for g in known:
                    dem[g] += f * s['share'][g]; ben[g] += b * f * s['share'][g]
                dem_tot += f; ben_tot += b * f
                if s['hh']:
                    ll = s['landless'] / s['hh']
                    landed = max(s['hh'] - s['landless'], 0.0)
                    if kind == 'common':
                        ben_landless += b * f * ll; ben_lm += b * f * min(1.0, (s['landless'] + s['marginal']) / s['hh'])
                    else:
                        ben_lm += b * f * (min(1.0, s['marginal'] / landed) if landed else 0.0)
        def rep(x, tot):
            return {g: (round((x[g] / tot) / (pop[g] / pop_tot), 3) if tot and pop_tot and pop[g] else None) for g in groups}
        def idx(R):
            num = sum(W[g] * min(R[g], 1.0) for g in groups if R[g] is not None)
            den = sum(W[g] for g in groups if R[g] is not None)
            return round(num / den, 3) if den else None
        Rd, Rb = rep(dem, dem_tot), rep(ben, ben_tot)
        return dict(
            groups=[dict(id=g, label=next(x['label'] for x in E['groups'] if x['id'] == g), households=pop[g],
                         household_share=round(pop[g] / pop_tot, 3) if pop_tot else None,
                         demand_share=round(dem[g] / dem_tot, 3) if dem_tot else None,
                         benefit_share=round(ben[g] / ben_tot, 3) if ben_tot else None,
                         demand_representation=Rd[g], benefit_representation=Rb[g], weight=W[g]) for g in groups],
            index_demands=idx(Rd), index_benefits=idx(Rb), weights=W,
            landless=dict(households=landless_tot, household_share=round(landless_tot / hh_tot, 3) if hh_tot else None,
                          benefit_share=round(ben_landless / ben_tot, 3) if ben_tot else None,
                          representation=round((ben_landless / ben_tot) / (landless_tot / hh_tot), 3) if ben_tot and landless_tot and hh_tot else None),
            landless_marginal_benefit_share=round(ben_lm / ben_tot, 3) if ben_tot else None,
            matches=matches, unmatched=sum(1 for m in matches if m['how'] == 'unmatched'))

    def women(self, works, village=None):
        ind = [w for w in works if _norm(w.get('demand_type')).startswith('individual')]
        fem = [w for w in ind if _norm(w.get('gender')) in ('female', 'f', 'woman')]
        ntfp = (village or {}).get('over_horizon', {}).get('ntfp_inr') or 0.0
        return dict(individual_demands=len(ind), female=len(fem), share=round(len(fem) / len(ind), 3) if ind else None,
                    ntfp_women_inr=round(ntfp * self.C['women_ntfp_share'], 2), ntfp_women_share=self.C['women_ntfp_share'],
                    ntfp_statement=self.K['statements']['women_ntfp'] if ntfp else None,
                    about=self.K['equity']['women_about'])

def _val(v):
    return None if v is None or (isinstance(v, float) and math.isnan(v)) else v

def _pw(pts, x):
    """Piecewise-linear interpolation through [[x, y], ...], flat beyond the ends."""
    if x <= pts[0][0]: return pts[0][1]
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        if x <= x1: return y0 + (y1 - y0) * (x - x0) / (x1 - x0)
    return pts[-1][1]

def acz_of(K, state, district):
    """Agro-climatic zone of a district (knowledge forest.acz_by_district, else acz_by_state), or None."""
    F = K['forest']; z = F['acz_by_district'].get(f'{state}/{district}')
    return z if z is not None else F['acz_by_state'].get(state)

METRICS = ('recharge_m3', 'protect_ha', 'income_inr', 'carbon_tco2', 'fire_avoided_tco2', 'erosion_avoided_t', 'sediment_m3',
           'runoff_reduced_m3', 'forage_t', 'habitat_ha', 'ntfp_inr', 'fodder_inr', 'es_low_inr', 'es_high_inr', 'vegetables_kg',
           'wetland_ha', 'nutrients_kg') + tuple(f'es_{p}_{b}_inr' for p in ('carbon', 'silt', 'nutrient', 'forage', 'other') for b in ('low', 'high'))
ES_PARTS = ('carbon', 'silt', 'nutrient', 'forage', 'other')

def _runoff_mm(env, cn):
    """Curve-number storm runoff (mm a year) of daily rains following an exponential distribution with the wet-day mean."""
    m = env['precip'] / max(env['wet_days'], 1.0)
    S = 25400.0 / cn - 254.0; ia = 0.2 * S; q = 0.0
    for k in range(40):
        P = -m * math.log(1.0 - (k + 0.5) / 40.0)
        if P > ia: q += (P - ia) * (P - ia) / (P + 0.8 * S)
    return env['wet_days'] * q / 40.0

def _km(a, b, c, d):
    p = math.pi / 180
    h = math.sin((c - a) * p / 2) ** 2 + math.cos(a * p) * math.cos(c * p) * math.sin((d - b) * p / 2) ** 2
    return 12742 * math.asin(math.sqrt(h))

def works_rows(r):
    """One flat row per work for a CSV."""
    rows = []
    for x in r['works']:
        fy = x.get('first_year') or {}
        tot = {m: round(sum((row.get(m) or 0) for row in x.get('series') or []), 2) for m in METRICS}
        rows.append(dict(id=x.get('id'), work_type=x.get('work_type'), type=x.get('type'), family=x.get('family'), kind=x.get('kind'),
                         mws=x.get('mws'), storage_m3=x.get('storage_m3'), restored_share=x.get('restored_share'),
                         recharge_m3_first_year=fy.get('recharge_m3'), protect_ha_first_year=fy.get('protect_ha'),
                         income_inr_first_year=fy.get('income_inr'), carbon_tco2_first_year=fy.get('carbon_tco2'),
                         **{f'{m}_over_horizon': v for m, v in tot.items()},
                         households=x.get('households'), trees_alive=x.get('trees_alive'), forest_ha=x.get('forest_ha'), flags='; '.join(x.get('flags') or [])))
    return rows

def summary_lines(r):
    v = r['village']; fy, oh = v['first_year'], v['over_horizon']
    L = [f"{v['projected']} of {v['works']} works projected over {r['horizon']} years (ex-ante)",
         f"Increased recharge: {fy['recharge_m3']:,.0f} m3 in the first year, {oh['recharge_m3']:,.0f} m3 over the horizon",
         f"Drought-protected area: {fy['protect_ha']:,.1f} ha in the first year; households {v['households']:,.0f}",
         f"Income gain: Rs {fy['income_inr']:,.0f} in the first year, Rs {oh['income_inr']:,.0f} over the horizon",
         f"Carbon: {oh['carbon_tco2']:,.1f} t CO2 over the horizon; trees alive {v['trees_alive']:,.0f}; forest and commons {v.get('forest_ha', 0):,.1f} ha"]
    if oh.get('erosion_avoided_t') or oh.get('nutrients_kg') or oh.get('wetland_ha') or oh.get('runoff_reduced_m3'):
        L.append(f"Ecosystem services (all works): soil loss avoided {oh.get('erosion_avoided_t', 0):,.0f} t ({oh.get('sediment_m3', 0):,.0f} m3 of silt kept out of waterbodies), "
                 f"storm runoff reduced {oh.get('runoff_reduced_m3', 0):,.0f} m3; nutrients returned in desilted silt {oh.get('nutrients_kg', 0):,.0f} kg; "
                 f"wetland habitat {(v['by_year'][0].get('wetland_ha') or 0) if v['by_year'] else 0:,.3f} ha in the first year")
    fs = [x['fisheries'] for x in r['works'] if (x.get('fisheries') or {}).get('protein_kg') is not None]
    if fs:
        pr, need = sum(f['protein_kg'] for f in fs), sum(f['protein_need_kg'] for f in fs)
        L.append(f"Fish protein: {pr:,.0f} kg a year, {min(1, pr / need) * 100 if need else 0:.0f}% of the fishing households' protein need")
    if v.get('forest_ha'):
        L.append(f"Forests and commons: fire emissions avoided {oh['fire_avoided_tco2']:,.1f} t CO2, extra forage {oh['forage_t']:,.1f} t, NTFP income Rs {oh['ntfp_inr']:,.0f}")
    gs = [x['kitchen_garden'] for x in r['works'] if x.get('kitchen_garden')]
    if gs:
        veg, need = sum(g['vegetables_kg'] for g in gs), sum(g['need_kg'] for g in gs)
        L.append(f"Kitchen gardens: {veg:,.0f} kg of vegetables a year for {sum(g['households'] for g in gs):,.1f} households, "
                 f"{min(1, veg / need) * 100 if need else 0:.0f}% of their vegetable need ({sum(g['person_days'] for g in gs):,.0f} person-days of the 400 g a day)")
    if oh.get('es_high_inr'):
        L.append(f"Ecosystem services, money value (separate range, not income): Rs {oh['es_low_inr']:,.0f} to Rs {oh['es_high_inr']:,.0f} over the horizon: "
                 + '; '.join(f"{lab} Rs {oh.get(f'es_{k}_low_inr', 0):,.0f}-{oh.get(f'es_{k}_high_inr', 0):,.0f}" for k, lab in
                             (('carbon', 'carbon'), ('silt', 'silt'), ('nutrient', 'nutrients in silt'), ('forage', 'forage'), ('other', 'other forest services'))
                             if oh.get(f'es_{k}_high_inr')))
    for x in r.get('runoff_cap') or []:
        if x.get('warning'): L.append(f"WARNING MWS {x['mws']}: {x['message']}")
    e = r.get('equity')
    if e: L.append(f"Equity index: demands {e['index_demands']}, benefits {e['index_benefits']}; landless representation {e['landless']['representation']}; unmatched works {e['unmatched']}")
    ex, ew = r.get('equity_existing'), r.get('equity_with_existing')
    if ex and ew: L.append(f"Equity on benefits: existing works {ex['index_benefits']}, existing and planned {ew['index_benefits']} (plan alone {e['index_benefits']})")
    return L

def crude_projection(works, settlements=None, contexts=None, horizon=None, weights=None, K=None, existing=None):
    """Project a list of Commons Connect works (see the module docstring). Returns per-work results, village totals,
    the runoff-cap check per MWS, the equity index (when settlements are given), the women share and statements."""
    return Projector(K).project(works, settlements, contexts, horizon, weights, existing)
