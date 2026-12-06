"""Load MWS and village records from parquet tables without rebuilding JSON documents."""
import json
from collections import defaultdict

import numpy as np

from ..expr import NAN, Namespace
from ..schema import normalise_row, village_row
from . import schema as S
from .write import _loads_list, _prefix_fields, _read_table, _static_mws, _trow, _year


def _annual_row(uid, md, ymap, trow, name):
    times = _loads_list(trow.get(f'{name}__times'))
    if times:
        ys = [_year(y) for y in times]
        tlabels = [str(y) for y in times]
    else:
        ys = sorted(ymap)
        tlabels = [str(y) for y in ys]
    series = {}
    fields = sorted({f for d in ymap.values() for f in d})
    for f in fields:
        series[f] = [ymap.get(y, {}).get(f) for y in ys]
        if all(v is None for v in series[f]):
            del series[f]
    if not fields:
        return None
    idf = trow.get(f'{name}__id_field') or 'uid'
    return {'metadata': {idf: uid, **md}, 'annual': {'time': tlabels, **series}}


def _sub_ymap(rows, alias):
    prefix = alias + '__'
    by = defaultdict(dict)
    for r in rows:
        y = int(r['year'])
        season = r.get('season')
        for f, v in _prefix_fields(r, prefix).items():
            by[y][f'{f}_{season}' if season else f] = v
    return by


def load_tehsil_bio(state, district, tehsil):
    from ..load import ALIASES, EXTRA_ALIASES, FLAT_MWS, YEARS, _count_list, flat_row
    trow = _trow(state, district, tehsil) or {}
    static_rows = _static_mws(state, district, tehsil)
    ap = S.parquet_path('mws', 'annual', state, district, tehsil)
    sp = S.parquet_path('mws', 'sub-annual', state, district, tehsil)
    annual_by = defaultdict(list)
    if ap.exists():
        for r in _read_table(ap).to_pylist():
            annual_by[str(r['mws_id'])].append(r)
    sub_by = defaultdict(list)
    if sp.exists():
        for r in _read_table(sp).to_pylist():
            sub_by[str(r['mws_id'])].append(r)

    items_by = {alias: defaultdict(list) for alias in S.ITEM_MWS.values()}
    for name, alias in S.ITEM_MWS.items():
        raw = trow.get(f'{name}__rows')
        rows = json.loads(raw) if raw else []
        for r in rows:
            uid = r.get('uid') or r.get('UID') or (r.get('metadata') or {}).get('uid')
            if uid:
                items_by[alias][str(uid)].append({k: v for k, v in r.items() if k != 'kml_url'})

    present = {}
    for ds, alias in ALIASES.items():
        present[alias] = bool(trow.get(f'{ds}__present') and (trow.get(f'{ds}__n_rows') or 0) > 0)

    mws = defaultdict(lambda: {a: Namespace() for a in list(ALIASES.values()) +
                               ['canal', 'gc', 'mine', 'vill', 'vtop', 'vmax'] + EXTRA_ALIASES})
    for r in static_rows:
        uid = str(r.get('mws_id') or '')
        if not uid:
            continue
        rec = mws[uid]
        by_alias = defaultdict(dict)
        for k, v in r.items():
            if v is None:
                continue
            a, f = S.parse_col(k)
            if a and f:
                by_alias[a][f] = v

        for name, alias in S.ANNUAL_MWS.items():
            if not trow.get(f'{name}__present'):
                continue
            form = trow.get(f'{name}__form')
            md = by_alias.get(alias) or {}
            if form == 'annual':
                ymap = {}
                prefix = alias + '__'
                for ar in annual_by.get(uid, []):
                    fields = _prefix_fields(ar, prefix)
                    if fields and any(v is not None for v in fields.values()):
                        ymap[int(ar['year'])] = fields
                row = _annual_row(uid, md, ymap, trow, name)
                if not row:
                    continue
                _, scal, ser = normalise_row(alias, row)
            else:
                _, scal, ser = normalise_row(alias, {'uid': uid, **md})
            ns = rec[alias]
            ns.update(scal)
            ns.update(ser)
            ns['n'] = 1

        for name, alias in S.SUBANNUAL_MWS.items():
            if not trow.get(f'{name}__present'):
                continue
            ymap = _sub_ymap(sub_by.get(uid, []), alias)
            row = _annual_row(uid, {'uid': uid}, ymap, trow, name)
            if not row:
                continue
            _, scal, ser = normalise_row(alias, row)
            ns = rec[alias]
            ns.update(scal)
            ns.update(ser)
            ns['n'] = 1

        for name, alias in S.STATIC_MWS.items():
            if name in FLAT_MWS or alias in ('conn',):
                continue
            if not trow.get(f'{name}__present'):
                continue
            md = by_alias.get(alias) or {}
            if not md:
                continue
            _, scal, ser = normalise_row(alias, {'uid': uid, **md})
            ns = rec[alias]
            ns.update(scal)
            ns.update(ser)
            ns['n'] = 1

        for ds, alias in FLAT_MWS.items():
            if not trow.get(f'{ds}__present'):
                continue
            md = by_alias.get(alias)
            if not md:
                continue
            ns = rec[alias]
            ns.update(flat_row(md, alias))
            ns['n'] = 1

        if trow.get('mws_connectivity__present') and by_alias.get('conn'):
            md = by_alias['conn']
            rec['conn'].update(flat_row(md))
            rec['conn']['n_upstream'] = _count_list(md.get('upstream_mws'))
            rec['conn']['n_downstream'] = _count_list(md.get('downstream_mws'))

        for alias in ('canal', 'gc', 'mine'):
            items = items_by[alias].get(uid, [])
            rec[alias]['n'] = len(items)
            rec[alias]['items'] = items
            if alias == 'canal':
                rec[alias]['projects'] = sorted({i.get('project_name') for i in items if i.get('project_name')})

    present['nrega'] = bool(trow.get('nrega_annual__present') and (trow.get('nrega_annual__n_rows') or 0) > 0)
    present['swb'] = bool(trow.get('surfacewaterbodies_annual__present') and
                          (trow.get('surfacewaterbodies_annual__n_rows') or 0) > 0)

    river_cnt = {uid: len(items) for uid, items in items_by.get('river', {}).items()}
    mine_present = bool(trow.get('mining__present'))
    for uid, rec in list(mws.items()):
        rec['river']['n'] = river_cnt.get(uid, 0)
        if not mine_present:
            rec['mine']['n'] = NAN
        if present.get('nrega'):
            ns = rec['nrega']
            if 'n' not in ns:
                for c in ('soil_and_water_conservation', 'land_restoration', 'plantations', 'irrigation_on_farms',
                          'other_farm_works', 'off_farm_livelihood_assets', 'community_assets'):
                    ns[c] = np.zeros(len(YEARS))
                ns['n'] = 1
                ns['imputed_zero'] = True
        if present.get('swb') and 'total_area' not in rec['swb']:
            for c in ('total_area', 'kharif_area', 'rabi_area', 'zaid_area'):
                rec['swb'][c] = np.zeros(len(YEARS))
            rec['swb']['total_swb_area'] = 0.0
            rec['swb']['imputed_zero'] = True
        if trow.get('forest_fire__present') and 'fire_count_per_year' not in rec['fire']:
            rec['fire']['fire_count_per_year'] = 0.0

    out = {}
    for uid, rec in mws.items():
        a = rec['lulc'].get('area') or rec['terrain'].get('area') or rec['aquifer'].get('area') or rec['ci'].get('area')
        if a is None:
            continue
        rec['uid'] = uid
        rec['area'] = float(a)
        out[uid] = rec
    return out


def load_tehsil_villages(state, district, tehsil):
    from ..load import FLAT_VILLAGE, flat_row
    trow = _trow(state, district, tehsil) or {}
    lp = S.parquet_path('links', 'mws_village', state, district, tehsil)
    vp = S.parquet_path('village', 'static', state, district, tehsil)
    pairs = []
    if lp.exists():
        for r in _read_table(lp).to_pylist():
            try:
                vid = int(r['village_id'])
            except (TypeError, ValueError, KeyError):
                continue
            pairs.append((str(r['mws_id']), vid, float(r.get('area_intersect_ha') or 0)))
    vill_rows = _read_table(vp).to_pylist() if vp.exists() else []
    socd, lvd = {}, {}
    flat = {alias: {} for alias in FLAT_VILLAGE.values()}
    names = {}
    for r in vill_rows:
        vid = r.get('village_id')
        if vid is None:
            continue
        vid = int(vid)
        soc = village_row(_prefix_fields(r, 'soc__'))
        if soc:
            soc['village_id'] = vid
            if r.get('village_name') and not soc.get('village_name'):
                soc['village_name'] = r['village_name']
            socd[vid] = soc
        lv = village_row(_prefix_fields(r, 'lv__'))
        if lv.get('data_availability_status') == 'matched':
            lv['village_id'] = vid
            lvd[vid] = lv
        if r.get('village_name'):
            names[vid] = r['village_name']
        for ds, alias in FLAT_VILLAGE.items():
            raw = _prefix_fields(r, alias + '__')
            if not raw:
                continue
            raw['village_id'] = vid
            row = flat_row(raw, alias)
            if alias == 'anty':
                fp = raw.get('availability_of_fpos_pacs')
                if isinstance(fp, str) and fp.strip():
                    row['fpo_known'] = 1.0
                    row['fpo_available'] = 1.0 if fp.strip().lower() in ('fpo', 'both') else 0.0
                    row['fpo_text'] = fp.strip()
                elif raw.get('total_hhd') not in (None, 0):
                    row['fpo_known'] = 1.0
                    row['fpo_available'] = 0.0
            flat[alias][vid] = row
    villages = {}
    for v in {v for _, v, _ in pairs}:
        s, l = socd.get(v, {}), lvd.get(v)
        villages[v] = {
            'village_id': v,
            'name': s.get('village_name') or names.get(v) or (l or {}).get('village_name'),
            'tehsil': tehsil,
            'pop': s.get('total_population'), 'sc': s.get('total_sc_population'),
            'st': s.get('total_st_population'), 'literacy': s.get('literacy_rate'),
            'livestock': None if l is None else {k: l.get(k) for k in (
                'all_livestock_total', 'cattle_total', 'buffalo_total', 'sheep_total', 'goat_total', 'pig_total',
                'large_animals_total', 'small_animals_total')},
            'anty': flat['anty'].get(v), 'fac': flat['fac'].get(v),
        }
    return pairs, villages
