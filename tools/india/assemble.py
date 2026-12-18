"""Assemble the pan-India atlas from the districts' data folders -> data-india/atlas/.

    python tools/india/assemble.py

Reads data-india/districts/*/*/computed/atlas/ (written by `run` and `wb-run` in each district's folder) and writes
one atlas in the layout web/index.html reads (index.json, d_<slug>.json, v_<slug>.json, waterbody/index.json,
waterbody/w_<slug>.json, commons_connect.json), plus what the national map page (web/india.html) reads:

    india.json        states and districts with their bounds and summaries, the system and pathway labels
    search/index.json districts and tehsils with their bounds
    search/v_<xx>.json  villages whose name starts with xx (lower case, letters only)
    search/m_<p>.json   micro-watersheds whose id starts with <p>_ : id -> [district slug, lon, lat]

District names that occur in more than one state (Aurangabad, Bilaspur, Hamirpur, Pratapgarh ...) are shown as
"Aurangabad (Bihar)" and get the slug aurangabad_bihar, in the index and in their bundles, since the page finds a
district by its name. Bundles that need no change are hard-linked (copied where links are not possible), so the
atlas takes little extra space. The atlas is built in a new folder and swapped in at the end.
"""
import json, os, re, shutil, sys, time
from collections import Counter, defaultdict
from pathlib import Path
from common import ROOT, atlas_root, districts_root, dump_json, load_json, slug


def _link(src, dst):
    dst.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.link(src, dst)
    except OSError:
        shutil.copyfile(src, dst)


def decode(s):
    """The atlas's compact rings ('x0,y0,dx,dy,...' in 1e-4 degrees, rings separated by '|') -> [[(lon, lat)]]."""
    out = []
    for part in (s or '').split('|'):
        if not part:
            continue
        v = [int(float(x)) for x in part.split(',') if x != '']
        x = y = 0; ring = []
        for i in range(0, len(v) - 1, 2):
            x += v[i]; y += v[i + 1]; ring.append((x / 1e4, y / 1e4))
        if ring:
            out.append(ring)
    return out


def bounds_of(rings):
    xs = [p[0] for r in rings for p in r]; ys = [p[1] for r in rings for p in r]
    return [round(min(xs), 4), round(min(ys), 4), round(max(xs), 4), round(max(ys), 4)] if xs else None


def centroid(rings):
    best = max(rings, key=len) if rings else []
    if not best:
        return None
    return [round(sum(p[0] for p in best) / len(best), 5), round(sum(p[1] for p in best) / len(best), 5)]


def name_key(s):
    k = re.sub(r'[^a-z]', '', (s or '').lower())
    return k[:2] if len(k) >= 2 else (k + '_')[:2] if k else '__'


def sources():
    """[(folder, index)] of districts whose watershed atlas is built."""
    out = []
    for p in sorted(districts_root().glob('*/*/computed/atlas/index.json')):
        try:
            out.append((p.parent, json.loads(p.read_text(encoding='utf-8'))))
        except Exception as e:
            print(f'  skipped {p}: {e}')
    return out


def assemble(log=print):
    t0 = time.time()
    src = sources()
    if not src:
        raise SystemExit(f'No district atlas under {districts_root()}: run tools/india/pipeline.py district first.')
    final = atlas_root(); stage = final.with_name(final.name + '.new')
    if stage.exists():
        shutil.rmtree(stage)
    (stage / 'waterbody').mkdir(parents=True); (stage / 'search').mkdir()

    # names: a district name used in more than one state gets its state added
    entries = []
    for folder, idx in src:
        for e in idx['districts']:
            entries.append((folder, idx, e))
    count = Counter(e['district'].lower() for _, _, e in entries)
    rename = {}
    used = set()
    for folder, idx, e in entries:
        name, sl = e['district'], e['slug']
        if count[name.lower()] > 1:
            name = f"{e['district']} ({e['state']})"; sl = f"{e['slug']}_{slug(e['state'])}"
        while sl in used:
            sl += '_x'
        used.add(sl)
        rename[(e['state'], e['district'])] = (name, sl)
    dup = sorted({n for n, c in count.items() if c > 1})
    if dup:
        log(f'  {len(dup)} district name(s) shared by several states, shown with their state: {", ".join(dup[:12])}'
            + (' ...' if len(dup) > 12 else ''))

    base = src[0][1]
    index = {k: v for k, v in base.items() if k != 'districts'}
    index['districts'] = []
    wb_index = None; wb_districts = []; tehsil_stats = {}; rules = {}
    search_d, search_t = [], []
    villages = defaultdict(list); mws_ix = defaultdict(dict)
    nat = []
    for folder, idx, e in entries:
        name, sl = rename[(e['state'], e['district'])]
        changed = (name, sl) != (e['district'], e['slug'])
        ne = {**e, 'district': name, 'slug': sl}
        index['districts'].append(ne)
        # watershed and village bundles
        d_path = folder / f"d_{e['slug']}.json"
        b = load_json(d_path)
        if b is None:
            log(f"  {e['state']} / {e['district']}: no d_{e['slug']}.json, left out"); index['districts'].pop(); continue
        if changed:
            b['district'] = name; dump_json(b, stage / f'd_{sl}.json')
        else:
            _link(d_path, stage / f'd_{sl}.json')
        v_path = folder / f"v_{e['slug']}.json"
        if v_path.exists():
            if changed:
                v = load_json(v_path); v['district'] = name; dump_json(v, stage / f'v_{sl}.json')
            else:
                _link(v_path, stage / f'v_{sl}.json')
            try:
                v = load_json(v_path); cols = v['cols']
                ix = {c: i for i, c in enumerate(cols)}
                for r in v['villages']:
                    villages[name_key(r[ix['name']])].append([r[ix['name']], r[ix['tehsil']], sl, r[ix['lon']], r[ix['lat']], r[ix['id']]])
            except Exception as ex:
                log(f'  villages of {name}: not indexed ({ex})')
        # search and national summary
        search_d.append([name, e['state'], sl, e.get('bounds')])
        for t in b.get('tehsils') or []:
            search_t.append([t['name'], name, e['state'], sl, bounds_of(decode(t.get('geom')))])
        for m in b.get('mws') or []:
            c = centroid(decode(m.get('g')))
            mws_ix[m['u'].split('_')[0]][m['u']] = [sl] + (c or [None, None])
        mix = e.get('mix') or {}
        nat.append({'state': e['state'], 'district': name, 'slug': sl, 'bounds': e.get('bounds'),
                    'n_mws': e.get('n_mws'), 'n_villages': e.get('n_villages'), 'tehsils': e.get('tehsils'),
                    'mix': mix, 'stress_rate': e.get('stress_rate')})
        # waterbodies
        wi = load_json(folder / 'waterbody' / 'index.json')
        if wi:
            if wb_index is None:
                wb_index = {k: v for k, v in wi.items() if k not in ('districts', 'tehsil_stats', 'rules')}
            for wd in wi['districts']:
                if (wd['state'], wd['district']) != (e['state'], e['district']):
                    continue
                w_path = folder / 'waterbody' / f"w_{wd['slug']}.json"
                if not w_path.exists():
                    continue
                if changed:
                    w = load_json(w_path); w['district'] = name; dump_json(w, stage / 'waterbody' / f'w_{sl}.json')
                else:
                    _link(w_path, stage / 'waterbody' / f'w_{sl}.json')
                wb_districts.append({**wd, 'district': name, 'slug': sl})
            for k, v in (wi.get('tehsil_stats') or {}).items():
                dn, _, tn = k.partition('/')
                if dn == e['district']:
                    tehsil_stats[f'{name}/{tn}'] = v
            for k, v in (wi.get('rules') or {}).items():
                r = rules.setdefault(k, {**v, **{x: 0 for x in ('applicable', 'triggered', 'insufficient') if x in v}})
                for x in ('applicable', 'triggered', 'insufficient'):
                    if isinstance(v.get(x), (int, float)):
                        r[x] = r.get(x, 0) + v[x]

    index['districts'].sort(key=lambda d: (d['state'], d['district']))
    dump_json(index, stage / 'index.json')
    if wb_index is not None:
        wb_index['districts'] = sorted(wb_districts, key=lambda d: (d['state'], d['district']))
        wb_index['tehsil_stats'] = tehsil_stats; wb_index['rules'] = rules
        dump_json(wb_index, stage / 'waterbody' / 'index.json')
    cc = src[0][0] / 'commons_connect.json'
    if cc.exists():
        shutil.copyfile(cc, stage / 'commons_connect.json')

    # national summary for web/india.html
    K = base['knowledge']
    states = defaultdict(list)
    for d in nat:
        states[d['state']].append(d)
    def ubounds(bs):
        bs = [b for b in bs if b]
        return [min(b[0] for b in bs), min(b[1] for b in bs), max(b[2] for b in bs), max(b[3] for b in bs)] if bs else None
    india = {
        'generated': time.strftime('%Y-%m-%d %H:%M'),
        'knowledge_version': (load_json(ROOT / 'knowledge' / 'manifest.json') or {}).get('version'),
        'arch': [{'id': a['id'], 'label': a.get('label'), 'color': a.get('color')} for a in K['archetypes']['archetypes']],
        'stresses': [{'id': s['id'], 'label': s.get('label'), 'type': s.get('type'), 'confidence': s.get('confidence')}
                     for s in K['causal_graph']['stresses']],
        'states': [{'state': s, 'slug': slug(s), 'bounds': ubounds([d['bounds'] for d in ds]),
                    'n_districts': len(ds), 'n_mws': sum(d['n_mws'] or 0 for d in ds)} for s, ds in sorted(states.items())],
        'districts': sorted(nat, key=lambda d: (d['state'], d['district'])),
        'waterbodies': wb_index is not None,
    }
    dump_json(india, stage / 'india.json')
    dump_json({'districts': sorted(search_d), 'tehsils': sorted(search_t)}, stage / 'search' / 'index.json')
    for k, rows in villages.items():
        dump_json(sorted(rows), stage / 'search' / f'v_{k}.json')
    for p, rows in mws_ix.items():
        dump_json(rows, stage / 'search' / f'm_{slug(p) or "x"}.json')

    old = final.with_name(final.name + '.old')
    if old.exists():
        shutil.rmtree(old)
    if final.exists():
        final.rename(old)
    stage.rename(final)
    if old.exists():
        shutil.rmtree(old)
    n_mws = sum(d['n_mws'] or 0 for d in nat)
    log(f'assembled {len(nat)} districts in {len(states)} states ({n_mws} MWS, {sum(len(v) for v in villages.values())} '
        f'villages, {len(wb_districts)} waterbody districts) into {final} in {time.time() - t0:.0f} s')
    return final


if __name__ == '__main__':
    assemble()
