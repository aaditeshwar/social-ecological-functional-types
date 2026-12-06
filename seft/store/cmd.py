"""CLI helpers: store-migrate, store-verify, store-info."""
import json
import math
import sys
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

from ..util import ROOT, data_root, iter_locations, load_locations, raw_dir, slug
from . import schema as S
from .read import JsonStore, ParquetStore, set_store
from .write import write_tehsil


def _tehsils_from_args(locations=None, examples=False, all_cached=False):
    if examples:
        from ..util import examples as ex, restrict, load_json, EXAMPLES_PATH
        keep = ex()
        cfg = restrict(load_json(locations or ROOT / 'config' / 'locations.json'), keep)
        return list(iter_locations(cfg))
    if locations:
        return list(iter_locations(load_locations(locations)))
    if all_cached:
        out = []
        raw = data_root() / 'raw'
        if not raw.is_dir():
            return out
        js = JsonStore()
        for sp in sorted(raw.iterdir()):
            if not sp.is_dir():
                continue
            for dp in sorted(sp.iterdir()):
                if not dp.is_dir():
                    continue
                # recover labels from first lulc
                for tp in sorted(dp.iterdir()):
                    f = tp / 'lulc_vector.json'
                    if not f.exists():
                        continue
                    try:
                        d = json.loads(f.read_text(encoding='utf-8'))
                        out.append((d.get('state') or sp.name, d.get('district') or dp.name,
                                    d.get('tehsil') or tp.name))
                    except Exception:
                        out.append((sp.name, dp.name, tp.name))
        return out
    return list(iter_locations())


def _one_migrate(args):
    state, district, tehsil = args
    set_store('json')
    p = write_tehsil(state, district, tehsil)
    return state, district, tehsil, str(p) if p else None


def _log(log, msg):
    log(msg)
    try:
        sys.stdout.flush()
    except Exception:
        pass


def migrate(locations=None, examples=False, keep_json=True, workers=4, log=print):
    _inner = log
    log = lambda m: _log(_inner, m)
    triples = _tehsils_from_args(locations, examples, all_cached=not locations and not examples)
    log(f'store-migrate: {len(triples)} tehsils')
    before = _raw_size(triples)
    ok, failed = 0, []
    if workers <= 1 or len(triples) <= 1:
        for t in triples:
            try:
                _one_migrate(t); ok += 1
                log(f'  {t[1]} / {t[2]}')
            except Exception as e:
                failed.append((t, str(e))); log(f'  {t[1]} / {t[2]}: FAILED {e}')
    else:
        with ProcessPoolExecutor(max_workers=workers) as ex:
            futs = {ex.submit(_one_migrate, t): t for t in triples}
            for fut in as_completed(futs):
                t = futs[fut]
                try:
                    fut.result(); ok += 1
                    log(f'  {t[1]} / {t[2]}')
                except Exception as e:
                    failed.append((t, str(e))); log(f'  {t[1]} / {t[2]}: FAILED {e}')
    after = _store_size()
    log(f'{ok} written, {len(failed)} failed; raw JSON { _fmt(before) }, parquet { _fmt(after) }')
    if not keep_json:
        log('--keep-json was not set: JSON dataset files are left in place this release; use --no-json on fetch')
    return ok, failed


def _raw_size(triples):
    n = 0
    for s, d, t in triples:
        p = raw_dir(s, d, t)
        if p.is_dir():
            n += sum(f.stat().st_size for f in p.rglob('*') if f.is_file())
    return n


def _store_size():
    root = S.store_root()
    if not root.is_dir():
        return 0
    return sum(f.stat().st_size for f in root.rglob('*.parquet') if f.is_file())


def _fmt(n):
    if n < 1024:
        return f'{n} B'
    if n < 1024 ** 2:
        return f'{n/1024:.1f} KB'
    return f'{n/1024**2:.1f} MB'


def _unj(v):
    if isinstance(v, str) and v[:1] in '[{':
        try:
            return json.loads(v)
        except Exception:
            return v
    return v


def _eq(a, b, path=''):
    """Yield difference strings. None, missing and 'NA' match; floats within 1e-12."""
    if a == 'NA' or a == '':
        a = None
    if b == 'NA' or b == '':
        b = None
    if a is None and b is None:
        return
    if isinstance(a, list) and b is None and all(x is None for x in a):
        return
    if isinstance(b, list) and a is None and all(x is None for x in b):
        return
    if (isinstance(a, str) and a in ('[]', '{}')) or (isinstance(b, str) and b in ('[]', '{}')):
        aa, bb = _unj(a), _unj(b)
        if aa != a or bb != b:
            yield from _eq(aa, bb, path)
            return
    if isinstance(a, float) and isinstance(b, float):
        if math.isnan(a) and math.isnan(b):
            return
        if abs(a - b) <= 1e-12:
            return
        yield f'{path}: {a} != {b}'
        return
    if isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool) and not isinstance(b, bool):
        if abs(float(a) - float(b)) <= 1e-12:
            return
    if isinstance(a, (int, str)) and isinstance(b, (int, str)) and not isinstance(a, bool) and not isinstance(b, bool):
        if str(a) == str(b):
            return
    if isinstance(a, float) and isinstance(b, float):
        if abs(a - b) <= 1e-6:
            return
    if isinstance(a, dict) and isinstance(b, dict):
        keys = set(a) | set(b)
        for k in sorted(keys, key=str):
            yield from _eq(a.get(k), b.get(k), f'{path}.{k}' if path else str(k))
        return
    if isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            yield f'{path}: len {len(a)} != {len(b)}'
            return
        for i, (x, y) in enumerate(zip(a, b)):
            yield from _eq(x, y, f'{path}[{i}]')
        return
    if a != b:
        yield f'{path}: {a!r} != {b!r}'


def verify(locations=None, examples=False, log=print, limit=20):
    _inner = log
    log = lambda m: _log(_inner, m)
    triples = _tehsils_from_args(locations, examples, all_cached=not locations and not examples)
    js, ps = JsonStore(), ParquetStore()
    diffs = []
    datasets = (list(S.ANNUAL_MWS) + list(S.SUBANNUAL_MWS) + list(S.STATIC_MWS)
                + list(S.ITEM_MWS) + list(S.VILLAGE) + [S.LINKS])
    for s, d, t in triples:
        n = 0
        for name in datasets:
            a, b = js.dataset(s, d, t, name), ps.dataset(s, d, t, name)
            if a is None and b is None:
                continue
            if (a is None) != (b is None):
                diffs.append(f'{d}/{t} {name}: present on one side only')
                n += 1
                continue
            for msg in _eq(a, b, name):
                diffs.append(f'{d}/{t} {msg}')
                n += 1
                if n >= limit:
                    break
            if n >= limit:
                break
        wa, wb = js.waterbody_layers(s, d, t), ps.waterbody_layers(s, d, t)
        if (wa is None) != (wb is None):
            diffs.append(f'{d}/{t} swb_layers: present on one side only')
        elif wa and wb:
            for msg in _eq(_wb_cmp(wa), _wb_cmp(wb), 'swb_layers'):
                diffs.append(f'{d}/{t} {msg}')
        log(f'  {d} / {t}: {"ok" if n == 0 else str(n) + " diffs"}')
    log(f'{len(triples)} tehsils, {len(diffs)} differences')
    for m in diffs[:50]:
        log('  ' + m)
    if len(diffs) > 50:
        log(f'  ... {len(diffs) - 50} more')
    return diffs


def _wb_cmp(doc):
    """Drop geometry coordinates for a first-pass compare; keep ids, years and series."""
    def one(w):
        o = {k: v for k, v in w.items() if k not in ('geom',)}
        return o
    return {'fetched': doc.get('fetched'), 'source': doc.get('source'),
            'zoi_has_wb_id': doc.get('zoi_has_wb_id'),
            'n': len(doc.get('waterbodies') or []),
            'uids': sorted(str(w.get('UID') or w.get('wb_id')) for w in (doc.get('waterbodies') or [])),
            'waterbodies': [one(w) for w in (doc.get('waterbodies') or [])],
            'zoi': [one(z) for z in sorted(doc.get('zoi') or [],
                                            key=lambda z: str(z.get('UID') or z.get('wb_id') or ''))]}


def info(log=print):
    _inner = log
    log = lambda m: _log(_inner, m)
    root = S.store_root()
    man = S.load_manifest()
    sizes = {}
    n_tehsil = 0
    if root.is_dir():
        for ent in ('mws', 'waterbody', 'village', 'tehsil', 'links'):
            for table in ('static', 'annual', 'sub-annual', 'mws_village'):
                d = root / ent / table
                if not d.is_dir():
                    continue
                files = list(d.rglob('*.parquet'))
                sizes[f'{ent}/{table}'] = (len(files), sum(f.stat().st_size for f in files))
                if ent == 'mws' and table == 'static':
                    n_tehsil = len(files)
    log(f'store {root}')
    log(f'format {man.get("format")} schema {man.get("schema_version")} tehsils {n_tehsil}')
    for k, (n, b) in sorted(sizes.items()):
        log(f'  {k}: {n} files, {_fmt(b)}')
    log(f'total parquet {_fmt(_store_size())}')
    return sizes
