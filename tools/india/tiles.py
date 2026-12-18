"""Vector map tiles of the assembled pan-India atlas -> data-india/tiles/*.pmtiles (for web/india.html).

    python tools/india/tiles.py [--layers admin,mws,wb,village] [--keep-geojson]

Needs tippecanoe 2.17 or later (it writes PMTiles directly): `sudo apt install tippecanoe` on Ubuntu 24.04 and
Debian 12, or build it from https://github.com/felt/tippecanoe. Reads data-india/atlas/ (tools/india/assemble.py).

    admin.pmtiles    layers state, district (with its largest system), tehsil          zoom 0-11
    mws.pmtiles      layer mws: every micro-watershed with its largest system, the
                     number of likely stresses and opportunities, and each pathway's
                     data-based probability (p0, p1, ... in india.json's stress order)  zoom 5-12
    wb.pmtiles       layer wb: waterbodies as points with type and status              zoom 8-13
    village.pmtiles  layer village: village outlines with population                    zoom 9-13

The probability of a pathway is the atlas's prior before community answers (seft/assess.py prior(), the same as the
page shows with no answers): -1 where the pathway does not apply. A pathway counts as likely at 50 or more.
"""
import argparse, json, shutil, subprocess, sys, tempfile, time
from pathlib import Path
from common import ROOT, atlas_root, load_json, tiles_root
from assemble import decode

LAYERS = ['admin', 'mws', 'wb', 'village']


def _poly(rings):
    rings = [[list(p) for p in r] for r in rings if len(r) >= 3]
    for r in rings:
        if r[0] != r[-1]:
            r.append(r[0])
    if not rings:
        return None
    return {'type': 'MultiPolygon', 'coordinates': [[r] for r in rings]}


def _feat(geom, props):
    return json.dumps({'type': 'Feature', 'geometry': geom, 'properties': props}, separators=(',', ':'), ensure_ascii=False)


def prior_fn(K):
    A = K['questions']['assessment']; bp = A['base_prior']; shrink = A['confidence_shrink']
    def prior(code, inten, conf):
        I = (inten or 0) / 100
        if code == 2: base = bp['triggered_min'] + (bp['triggered_max'] - bp['triggered_min']) * I
        elif code == 1: base = bp['not_triggered'] + (bp['partial_max'] - bp['not_triggered']) * I
        elif code == 0: return None
        else: base = bp['unknown']
        return 0.5 + (base - 0.5) * shrink.get(conf, 0.8)
    return prior


def write_layers(atlas, tmp, layers, log=print):
    index = load_json(atlas / 'index.json'); K = index['knowledge']
    arch = [a['id'] for a in K['archetypes']['archetypes']]; aix = {a: i for i, a in enumerate(arch)}
    stresses = K['causal_graph']['stresses']; prior = prior_fn(K)
    files = {}
    def out(name):
        p = tmp / f'{name}.geojsonl'; files[name] = p
        return open(p, 'w', encoding='utf-8')
    if 'admin' in layers:
        with out('state') as f:
            for name, g in index.get('states') or []:
                geom = _poly(decode(g))
                if geom: f.write(_feat(geom, {'name': name}) + '\n')
    fd = out('district') if 'admin' in layers else None
    ft = out('tehsil') if 'admin' in layers else None
    fm = out('mws') if 'mws' in layers else None
    fv = out('village') if 'village' in layers else None
    fw = out('wb') if 'wb' in layers else None
    n = {'district': 0, 'mws': 0, 'village': 0, 'wb': 0}
    for d in index['districts']:
        sl = d['slug']
        mix = d.get('mix') or {}
        dom = max(mix, key=mix.get) if mix else None
        if fd:
            geom = _poly(decode(d.get('outline')))
            if geom:
                fd.write(_feat(geom, {'name': d['district'], 'state': d['state'], 'slug': sl, 'n_mws': d.get('n_mws'),
                                      'dom': aix.get(dom, -1)}) + '\n'); n['district'] += 1
        need_b = ft or fm or fv
        b = load_json(atlas / f'd_{sl}.json') if need_b else None
        if b and ft:
            for t in b.get('tehsils') or []:
                geom = _poly(decode(t.get('geom')))
                if geom: ft.write(_feat(geom, {'name': t['name'], 'district': d['district'], 'slug': sl}) + '\n')
        if b and fm:
            for m in b.get('mws') or []:
                geom = _poly(decode(m.get('g')))
                if not geom:
                    continue
                props = {'u': m['u'], 'd': sl, 't': m.get('t'), 'a': m.get('a'), 'dom': aix.get(m.get('dom'), -1)}
                ns = no = 0
                for i, s in enumerate(stresses):
                    x = (m.get('s') or {}).get(s['id'])
                    p = prior(x[0], x[2], s.get('confidence')) if x else None
                    v = -1 if p is None else int(round(p * 100))
                    props[f'p{i}'] = v
                    if v >= 50:
                        if s.get('type') == 'opportunity': no += 1
                        else: ns += 1
                props['ns'] = ns; props['no'] = no
                fm.write(_feat(geom, props) + '\n'); n['mws'] += 1
        if fv:
            v = load_json(atlas / f'v_{sl}.json')
            pop = {}
            if b:
                cols = b.get('village_cols') or []
                if 'id' in cols and 'pop' in cols:
                    i_id, i_pop = cols.index('id'), cols.index('pop')
                    pop = {r[i_id]: r[i_pop] for r in b.get('villages') or []}
            if v:
                ix = {c: i for i, c in enumerate(v['cols'])}
                for r in v['villages']:
                    geom = _poly(decode(r[ix['geom']]))
                    if geom:
                        fv.write(_feat(geom, {'id': r[ix['id']], 'name': r[ix['name']], 't': r[ix['tehsil']], 'd': sl,
                                              'pop': pop.get(r[ix['id']])}) + '\n'); n['village'] += 1
        if fw:
            w = load_json(atlas / 'waterbody' / f'w_{sl}.json')
            for x in (w or {}).get('waterbodies') or []:
                if not x.get('xy'):
                    continue
                fw.write(_feat({'type': 'Point', 'coordinates': x['xy']},
                               {'id': x['id'], 't': x.get('t'), 'st': x.get('st'), 'a': x.get('a'), 'm': x.get('mws'), 'd': sl}) + '\n')
                n['wb'] += 1
    for f in (fd, ft, fm, fv, fw):
        if f: f.close()
    log('features: ' + ', '.join(f'{k} {v}' for k, v in n.items() if v))
    return files


def tippecanoe(args, log=print):
    exe = shutil.which('tippecanoe')
    if not exe:
        raise SystemExit('tippecanoe not found: `sudo apt install tippecanoe` (Ubuntu 24.04, Debian 12) or build it '
                         'from https://github.com/felt/tippecanoe (2.17 or later writes PMTiles).')
    t0 = time.time()
    r = subprocess.run([exe, '--force', '--quiet'] + args, capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(f'tippecanoe failed: {r.stderr[-1500:]}')
    log(f'  {Path(args[args.index("-o") + 1]).name}: {time.time() - t0:.0f} s')


def build_tiles(layers=None, keep=False, log=print):
    layers = layers or LAYERS
    atlas = atlas_root(); out = tiles_root(); out.mkdir(parents=True, exist_ok=True)
    if not (atlas / 'index.json').exists():
        raise SystemExit(f'{atlas / "index.json"} not found: run tools/india/assemble.py first.')
    tmp = Path(tempfile.mkdtemp(prefix='india-tiles-', dir=out))
    try:
        files = write_layers(atlas, tmp, layers, log=log)
        if 'admin' in layers:
            tippecanoe(['-o', str(out / 'admin.pmtiles'), '-Z0', '-z11', '--no-feature-limit', '--no-tile-size-limit',
                        '--detect-shared-borders', '--simplification=2',
                        '-L', f'state:{files["state"]}', '-L', f'district:{files["district"]}',
                        '-L', f'tehsil:{files["tehsil"]}'], log)
        if 'mws' in layers:
            tippecanoe(['-o', str(out / 'mws.pmtiles'), '-l', 'mws', '-Z5', '-z12', '--detect-shared-borders',
                        '--simplification=2', '--drop-densest-as-needed', '--extend-zooms-if-still-dropping',
                        str(files['mws'])], log)
        if 'wb' in layers:
            tippecanoe(['-o', str(out / 'wb.pmtiles'), '-l', 'wb', '-Z8', '-z13', '-r1',
                        '--drop-densest-as-needed', str(files['wb'])], log)
        if 'village' in layers:
            tippecanoe(['-o', str(out / 'village.pmtiles'), '-l', 'village', '-Z9', '-z13', '--detect-shared-borders',
                        '--drop-densest-as-needed', str(files['village'])], log)
    finally:
        if keep:
            log(f'GeoJSON kept in {tmp}')
        else:
            shutil.rmtree(tmp, ignore_errors=True)
    for p in sorted(out.glob('*.pmtiles')):
        log(f'  {p.name}: {p.stat().st_size / 1e6:.1f} MB')
    return out


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--layers', help='comma-separated, of ' + ', '.join(LAYERS))
    ap.add_argument('--keep-geojson', action='store_true')
    a = ap.parse_args()
    build_tiles([x.strip() for x in a.layers.split(',')] if a.layers else None, a.keep_geojson)
