"""Impact projection of Commons Connect works (ex-ante, outcome layer).

Crude per-site estimates of recharge, drought-protected area, households, income and plantation carbon from the
dimensions on the Commons Connect planning forms and the landscape context of the micro-watershed (MWS) that holds
each work; year-by-year decay of structures and growth of plantations; village totals (sums, no union); a runoff-cap
check per MWS (warning only); and a caste-based equity index on demands and on benefits.

Everything numeric lives in knowledge/impact/projection.json (constants with their basis and sources, variables,
families of rules, work types, maintenance, plantations, timing, runoff cap, equity). This module only applies it.

project(works, settlements=None, contexts=None, ...) is pure: contexts maps a work id to its MWS context
({uid, precip_mean, runoff_ratio, ctx_aquifer, ctx_terrain, area_ha, swb_frac}). core_seft's Session.project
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
                   mws_area=ctx.get('area_ha'), swb_frac=ctx.get('swb_frac'))
        for vid in ('fillings', 'wet_days', 'bed_slope'):
            env[vid] = evaluate(self.K['variables'][vid]['expr'], env)
        return env, used_default

    def project_work(self, w, ctx=None, horizon=None):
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
            return self._plantation(w, out, horizon)
        if t == 'forest':
            return self._forest(w, out, horizon)
        if t == 'livelihood':
            return self._livelihood(w, out, horizon)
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
        first['income_inr'] = self.income(first['recharge_m3'], first['protect_ha'])
        out['first_year'] = {k: round(v, 2) for k, v in first.items()}
        out['households'] = self.households(w, first['protect_ha'])
        hl = F.get('half_life'); hl = self.C[hl] if hl else None
        out['half_life'] = hl
        out['series'] = [{k: round(v * (0.5 ** (i / hl) if hl else 1.0), 2) for k, v in first.items()} for i in range(horizon)]
        out['capture_m3'] = self._capture(F['id'], env, out, first)
        if F['id'] == 'none': out['flags'].append('not quantified: ' + (t.get('note') or F['about']))
        if F['id'] == 'access': out['statement'] = 'wells_canals'
        if t['id'] == 'canal': out['statement'] = 'wells_canals'
        return out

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

    def income(self, recharge, protect):
        C = self.C
        rabi_ha = recharge / (C['rabi_water_m'] * 10000)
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

    def _plantation(self, w, out, horizon):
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
        for i in range(horizon):
            tc = sum(per * P['species'][s]['kgc'] * P['species'][s]['t_mature'] / 0.9 / 1000 * incs[s][i] for s in sp)
            series.append(dict(carbon_tco2=round(tc * C['c_to_co2'], 3), recharge_m3=0.0, protect_ha=0.0, income_inr=0.0))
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
    def _forest(self, w, out, horizon):
        F = self.K['forest']; C = self.C
        out.update(type='forest', type_label='Forest patch', family='forest', kind='new')
        acts = w.get('activities')
        if not acts:      # one activity given as the work type
            acts = [dict(activity=w.get('work_type') or w.get('type'), area_ha=w.get('area_ha'))]
        if isinstance(acts, dict): acts = [dict(activity=k, **(v if isinstance(v, dict) else {'area_ha': v})) for k, v in acts.items()]
        rows, kinds = [], set()
        for a in acts:
            key = self.forest_activity(a.get('activity') or a.get('name'))
            if key is None:
                out['flags'].append(f"unknown forest activity {a.get('activity')!r}"); continue
            area = _num(a.get('area_ha')) or 0.0
            rows.append(dict(activity=key, label=F['activities'][key]['label'], area_ha=area))
            if area > 0: kinds.add(F['activities'][key]['kind'])
            if not area: out['flags'].append(f"{F['activities'][key]['label']}: no area" + (f" ({F['activities'][key]['extra']})" if F['activities'][key].get('extra') else ''))
        area = max([r['area_ha'] for r in rows] or [0.0])
        grassland = kinds == {'grazing'}
        rate = C['grassland_tco2_ha'] if grassland else C['forest_tco2_ha']
        ntfp = min(max([r['area_ha'] for r in rows if r['activity'] == 'ntfp'] or [0.0]), area)
        income = area * C['grazing_income_ha'] if grassland else ntfp * C['ntfp_income_ha'] + (area - ntfp) * C['forest_income_ha']
        row = dict(carbon_tco2=round(area * rate, 3), recharge_m3=0.0, protect_ha=0.0, income_inr=round(income, 2))
        out['inputs'] = dict(activities=rows)
        out['forest_ha'] = round(area, 3); out['grassland'] = grassland
        out['first_year'] = dict(row); out['series'] = [dict(row) for _ in range(horizon)]
        hh = _num(w.get('beneficiary_hh'))
        out['households'] = hh if hh is not None else round(area * C['hh_per_forest_ha'], 1)
        out['capture_m3'] = 0.0
        if len(rows) > 1: out['flags'].append('activities on one patch overlap: the largest area is counted')
        return out

    def _livelihood(self, w, out, horizon):
        L = self.K['livelihood']; name = _norm(w.get('work_type') or w.get('type'))
        kind = 'kitchen_garden' if ('kitchen' in name or 'didi' in name or 'poshan' in name) else ('fisheries' if 'fish' in name else 'livestock')
        out.update(type=kind, type_label=L['types'][kind], family='livelihood', kind='new')
        ac = _num(w.get('area_acres'))
        out['kitchen_garden_ha'] = round(ac * self.C['acre_ha'], 3) if (kind == 'kitchen_garden' and ac) else 0.0
        members = _num(w.get('total_cluster') or w.get('members'))
        hh = _num(w.get('beneficiary_hh'))
        out['households'] = hh if hh is not None else (members if members else (1.0 if _norm(w.get('demand_type')).startswith('individual') else 0.0))
        zero = dict(carbon_tco2=0.0, recharge_m3=0.0, protect_ha=0.0, income_inr=0.0)
        out['first_year'] = dict(zero); out['series'] = [dict(zero) for _ in range(horizon)]
        out['capture_m3'] = 0.0; out['inputs'] = dict(support=w.get('support') or w.get('demands'))
        out['flags'].append('counted as an activity: the form records no quantities for water, carbon or income')
        return out

    # ------------------------------------------------------------------ village, runoff cap, equity
    def project(self, works, settlements=None, contexts=None, horizon=None, weights=None):
        horizon = int(horizon or self.C['horizon_years'])
        contexts = contexts or {}
        res = [self.project_work(w, contexts.get(str(w.get('id'))), horizon) for w in works]
        start = min([int(w['year']) for w in works if _num(w.get('year'))] or [None]) if any(_num(w.get('year')) for w in works) else None
        # calendar alignment: each work's series starts at its own year
        years = list(range(start, start + horizon)) if start else list(range(horizon))
        tot = {m: [0.0] * horizon for m in ('recharge_m3', 'protect_ha', 'income_inr', 'carbon_tco2')}
        for w, r in zip(works, res):
            if not r.get('series'): continue
            off = (int(_num(w.get('year'))) - start) if (start and _num(w.get('year'))) else 0
            for i, row in enumerate(r['series']):
                j = i + off
                if j >= horizon: break
                for m in tot: tot[m][j] += row.get(m, 0.0) or 0.0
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
        out = dict(works=res, village=village, horizon=horizon, years=years,
                   runoff_cap=self.runoff_cap(res, contexts, works),
                   statements=self._statements(res), knowledge_version=self.K.get('version'),
                   layer=self.K.get('layer'))
        if settlements:
            out['equity'] = self.equity(works, res, settlements, weights)
        out['women'] = self.women(works)
        return out

    def _statements(self, res):
        S = self.K['statements']
        keys = ['ex_ante', 'demand'] + sorted({r['statement'] for r in res if r.get('statement')})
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
            kind = 'land' if individual or (fam_kind == 'land' and r.get('type') not in common_types) else 'common'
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

    def women(self, works):
        ind = [w for w in works if _norm(w.get('demand_type')).startswith('individual')]
        fem = [w for w in ind if _norm(w.get('gender')) in ('female', 'f', 'woman')]
        return dict(individual_demands=len(ind), female=len(fem), share=round(len(fem) / len(ind), 3) if ind else None,
                    about=self.K['equity']['women_about'])

def _km(a, b, c, d):
    p = math.pi / 180
    h = math.sin((c - a) * p / 2) ** 2 + math.cos(a * p) * math.cos(c * p) * math.sin((d - b) * p / 2) ** 2
    return 12742 * math.asin(math.sqrt(h))

def works_rows(r):
    """One flat row per work for a CSV."""
    rows = []
    for x in r['works']:
        fy = x.get('first_year') or {}
        tot = {m: round(sum((row.get(m) or 0) for row in x.get('series') or []), 2) for m in ('recharge_m3', 'protect_ha', 'income_inr', 'carbon_tco2')}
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
    for x in r.get('runoff_cap') or []:
        if x.get('warning'): L.append(f"WARNING MWS {x['mws']}: {x['message']}")
    e = r.get('equity')
    if e: L.append(f"Equity index: demands {e['index_demands']}, benefits {e['index_benefits']}; landless representation {e['landless']['representation']}; unmatched works {e['unmatched']}")
    return L

def project(works, settlements=None, contexts=None, horizon=None, weights=None, K=None):
    """Project a list of Commons Connect works (see the module docstring). Returns per-work results, village totals,
    the runoff-cap check per MWS, the equity index (when settlements are given), the women share and statements."""
    return Projector(K).project(works, settlements, contexts, horizon, weights)
