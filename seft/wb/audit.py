"""`python -m seft.cli wb-audit`: per tehsil, whether the waterbody layers are cached, how many waterbodies
and zones of influence they hold, whether the zones carry wb_id (WB-02), whether the layer has drainage fields
(WB-10), and whether the API datasets the waterbody rules use are cached.

`wb-audit --compare-sources STATE DISTRICT TEHSIL` compares the Waterbody APIs v2 compact document with the
GeoServer layer cache (the 2 December 2026 check: matching UIDs, series within 0.01, ZoI links, built counts).
"""
import gzip, json
from ..util import load_json, raw_dir, iter_locations
from .layers import LAYERS_FILE

NEEDED = ['antyodaya.json', 'mws_intersect_villages.json', 'croppingdrought_kharif.json', 'lulc_vector.json']

def _load_layers(state, district, tehsil):
    p = raw_dir(state, district, tehsil) / LAYERS_FILE
    if not p.exists():
        return None
    with gzip.open(p, 'rt', encoding='utf-8') as f:
        return json.load(f)

def report(cfg, log=print):
    ok = 0; n = 0
    for s, d, t in iter_locations(cfg):
        n += 1; p = raw_dir(s, d, t) / LAYERS_FILE; notes = []
        if not p.exists(): notes.append('no waterbody layers')
        else:
            with gzip.open(p, 'rt', encoding='utf-8') as f: doc = json.load(f)
            W, Z = doc['waterbodies'], doc['zoi']
            src = doc.get('source') or 'layers'
            if not doc.get('zoi_has_wb_id'): notes.append('zones matched by location (no wb_id)')
            if W and 'on_drainage_line' not in W[0]: notes.append('old layer without drainage fields')
            notes.insert(0, f'{len(W)} waterbody records, {len(Z)} zones ({src})')
        miss = [x for x in NEEDED if not (raw_dir(s, d, t) / x).exists()]
        if miss: notes.append('missing ' + ', '.join(miss))
        good = p.exists() and not miss
        ok += good
        log(f"{d} / {t}: " + '; '.join(notes))
    log(f'{ok} of {n} tehsils have the waterbody cache and the API datasets the rules need.')

def _uids(doc):
    return {str(w.get('UID', w.get('wb_id'))) for w in doc.get('waterbodies') or []}

def _close(a, b, tol=0.01):
    if a is None and b is None: return True
    if a is None or b is None: return False
    try: return abs(float(a) - float(b)) <= tol
    except (TypeError, ValueError): return a == b

def _series_bad(wa, wb, names, tol=0.01):
    n = bad = 0
    for name in names:
        sa, sb = wa.get(name) or [], wb.get(name) or []
        n += max(len(sa), len(sb))
        for i in range(max(len(sa), len(sb))):
            x = sa[i] if i < len(sa) else None
            y = sb[i] if i < len(sb) else None
            if not _close(x, y, tol):
                bad += 1
    return n, bad

def _build_counts(doc, types):
    from .build import merge_fragments, merged_record, match_zoi
    W = [w for w in doc['waterbodies'] if w.get('bbox')]
    bodies = [merged_record([W[i] for i in g]) for g in merge_fragments(W)]
    kept = [b for b in bodies if b['area_ha'] >= types['min_area_ha']]
    zs = match_zoi(kept, doc['zoi'], doc.get('zoi_has_wb_id'))
    return len(W), len(bodies), len(kept), zs

def compare_sources(state, district, tehsil, log=print):
    """API vs GeoServer compact documents for one tehsil. Does not overwrite the cache."""
    cached = _load_layers(state, district, tehsil)
    api_doc = layer_doc = None
    if cached and (cached.get('source') or 'layers') == 'api-v2':
        api_doc = cached
    if cached and (cached.get('source') or 'layers') != 'api-v2':
        layer_doc = cached
    if api_doc is None:
        from .api import download_api, compact_from_api
        log(f'{district} / {tehsil}: fetching Waterbody APIs v2 (not writing)')
        _, recs, wb_feats, zoi_feats = download_api(state, district, tehsil)
        api_doc = compact_from_api(recs, wb_feats, zoi_feats, log=log)
    if layer_doc is None:
        from .layers import layers_document
        log(f'{district} / {tehsil}: fetching GeoServer layers (not writing)')
        layer_doc = layers_document(state, district, tehsil)
    au, lu = _uids(api_doc), _uids(layer_doc)
    log(f'UIDs: API {len(au)}, layers {len(lu)}, both {len(au & lu)}, API only {len(au - lu)}, layers only {len(lu - au)}')
    L = {str(w.get('UID', w.get('wb_id'))): w for w in layer_doc['waterbodies']}
    n = bad = 0
    for w in api_doc['waterbodies']:
        o = L.get(str(w.get('UID', w.get('wb_id'))))
        if not o: continue
        k, b = _series_bad(w, o, ('area', 'k', 'kr', 'krz'))
        n += k; bad += b
    log(f'series (area/k/kr/krz) within 0.01: {n - bad} of {n} values'
        + ('' if not bad else f' ({bad} disagree)'))
    az = {str(z.get('wb_id', z.get('UID'))): z for z in api_doc['zoi']}
    lz = {str(z.get('wb_id', z.get('UID'))): z for z in layer_doc['zoi']}
    zboth = set(az) & set(lz)
    zn = zbad = 0
    for u in zboth:
        k, b = _series_bad(az[u], lz[u], ('cropping_intensity', 'single_cropped_area', 'doubly_cropped_area',
                                         'triply_cropped_area'))
        zn += k; zbad += b
    log(f'ZoI records: API {len(az)}, layers {len(lz)}, both {len(zboth)}; cropping series within 0.01: '
        f'{zn - zbad} of {zn}')
    from ..util import knowledge_dir
    types = load_json(knowledge_dir() / 'waterbody' / 'types.json')
    for label, doc in (('API', api_doc), ('layers', layer_doc)):
        recs, n_all, kept, zs = _build_counts(doc, types)
        log(f'built ({label}): {recs} records -> {n_all} waterbodies, {kept} kept; '
            f'ZoI by wb_id {zs["wb_id"]}, by location {zs["location"]}, none {zs["none"]}')
