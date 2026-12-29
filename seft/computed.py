"""Computed results, saved under <data_dir>/computed/ and reused until their inputs change.

    computed/<state>/<district>/mws.parquet         scored micro-watersheds (one row each; typed stress/pathway/signal
                                                    columns plus a `record` blob). villages/clusters/meta in mws_meta.json.gz
    computed/<state>/<district>/waterbody.parquet   built and scored waterbodies (same shape; waterbody_meta.json.gz)
    computed/<state>/<district>/impact.json.gz      impact estimates of the district's registered works (library)
    computed/<state>/<district>/<part>.stamp.json   the stamp of each, so status checks need not open the results
    computed/atlas/                                 the atlas page's bundles (JSON for the browser)
    computed/impact/, computed/priority/, ...       other command outputs

Older `mws.json.gz` / `waterbody.json.gz` files are still read. A full read of parquet reconstructs the same
Python objects as the gzip JSON did. Values JSON cannot hold (numpy arrays, tuples, sets, dicts with
non-string keys) are tagged in the `record` column (and in impact.json.gz) and restored on reading.

Results are computed per district, over every tehsil of the district that is in the raw cache: a district's
rainfall normal, village aggregates and waterbody year reference are taken over its loaded tehsils, so a smaller
set of tehsils gives (slightly) different numbers. The commands (run, wb-run) and the library (core_seft.Session)
write and read the same files.

Each file carries a stamp of what it was computed from: the tehsils and the modification time of their raw cache,
a hash of the knowledge pack (which holds the pools), a hash of the seft code and, for impact, a hash of the
registries. A file whose stamp differs from the current state is out of date and is recomputed when next needed.
"""
import gzip, hashlib, json, math, os, time
from pathlib import Path

import numpy as np

from .util import ROOT, data_root, knowledge_dir, raw_dir, slug

PARTS = ('mws', 'waterbody', 'impact')
FORMAT = 1
LAYERS_FILE = 'swb_layers.json.gz'

def store_dir():
    from .util import computed_dir
    return computed_dir()

def district_dir(state, district):
    return store_dir() / slug(state) / slug(district)

from .util import atlas_dir                      # noqa: E402  the atlas page's bundles

def path(state, district, part):
    """Legacy gzip JSON path (impact, and older mws/waterbody files)."""
    return district_dir(state, district) / f'{part}.json.gz'


def parquet_path(state, district, part):
    from .computed_pq import parquet_path as _p
    return _p(state, district, part)


def meta_path(state, district, part):
    from .computed_pq import meta_path as _p
    return _p(state, district, part)


def result_path(state, district, part):
    """The file `saved_stamp` fingerprints: parquet when present, else gzip JSON."""
    pq = parquet_path(state, district, part) if part in ('mws', 'waterbody') else None
    if pq is not None and pq.exists():
        return pq
    p = path(state, district, part)
    if p.exists():
        return p
    return pq if pq is not None else p

# ------------------------------------------------------------------ encoding
def _enc_slow(o):
    if type(o) is not dict and isinstance(o, dict):
        from .expr import Namespace
        if isinstance(o, Namespace):                     # dataset aliases (lulc.tree_forest_area)
            return {'__t': 'n', 'v': _enc(dict(o))}
        o = dict(o)                                      # defaultdict and other dict subclasses: plain dict
    if isinstance(o, dict):
        return _enc(o)
    if isinstance(o, (set, frozenset)):
        return {'__t': 's', 'v': [_enc(x) for x in sorted(o, key=repr)]}
    if isinstance(o, np.ndarray):
        return {'__t': 'a', 'dt': o.dtype.str, 'sh': list(o.shape),
                'v': [None if (isinstance(x, float) and math.isnan(x)) else x for x in o.ravel().tolist()]}
    if isinstance(o, np.generic):
        return _enc(o.item())
    if isinstance(o, float):
        return _enc(float(o))
    if isinstance(o, list):
        return [_enc(x) for x in o]
    if isinstance(o, tuple):
        return {'__t': 't', 'v': [_enc(x) for x in o]}
    return o

_PLAIN = (str, int, bool, type(None))

def _enc(o):
    """Tag the values JSON cannot hold (see the module docstring). Exact types are tested first: this runs over
    every value of a district's results."""
    t = type(o)
    if t in _PLAIN:
        return o
    if t is float:
        if o != o: return {'__t': 'f', 'v': 'nan'}
        if o in (math.inf, -math.inf): return {'__t': 'f', 'v': 'inf' if o > 0 else '-inf'}
        return o
    if t is dict:
        for k in o:
            if type(k) is not str:
                return {'__t': 'd', 'v': [[_enc(k), _enc(v)] for k, v in o.items()]}
        if '__t' in o:
            return {'__t': 'd', 'v': [[k, _enc(v)] for k, v in o.items()]}
        return {k: _enc(v) for k, v in o.items()}
    if t is list:
        return [_enc(x) for x in o]
    if t is tuple:
        return {'__t': 't', 'v': [_enc(x) for x in o]}
    return _enc_slow(o)

def _hook(d):
    """json object_hook: undo one tag (objects are decoded innermost first, so tagged contents are done)."""
    t = d.get('__t')
    if t is None or len(d) > 4: return d
    if t == 'd': return {k: v for k, v in d['v']}
    if t == 't': return tuple(d['v'])
    if t == 's': return set(d['v'])
    if t == 'f': return float(d['v'])
    if t == 'n':
        from .expr import Namespace
        return Namespace(d['v'])
    if t == 'a':
        dt = np.dtype(d['dt'])
        v = [np.nan if x is None and dt.kind == 'f' else x for x in d['v']]
        return np.array(v, dtype=dt).reshape(d['sh'])
    return d

def _dec(o):
    """Undo the tags of an already parsed document (load() does this while parsing)."""
    return json.loads(json.dumps(o), object_hook=_hook)

def dump(obj, p, level=3):
    """Write obj as gzipped JSON: encoded in one go (much faster than streaming into gzip), written to a temporary
    file and moved into place."""
    p = Path(p); p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(p.suffix + '.tmp')
    data = json.dumps(_enc(obj), separators=(',', ':'), ensure_ascii=False, allow_nan=False).encode('utf-8')
    with open(tmp, 'wb') as f:
        f.write(gzip.compress(data, compresslevel=level, mtime=0))
    os.replace(tmp, p)

def load(p):
    with open(p, 'rb') as f:
        return json.loads(gzip.decompress(f.read()), object_hook=_hook)

# ------------------------------------------------------------------ stamps
_HASH = {}

_UNSCORED = {'validation.json', 'projection.json', 'references.json', 'projection.py'}   # files no computed result reads: editing them recomputes nothing

def _tree_hash(folder, pattern):
    """sha1 over the files under folder matching pattern (paths and contents); cached per process by mtimes."""
    folder = Path(folder)
    files = sorted(p for p in folder.rglob(pattern) if p.is_file() and '__pycache__' not in p.parts
                   and p.name not in _UNSCORED)
    sig = tuple((str(p), p.stat().st_mtime_ns, p.stat().st_size) for p in files)
    key = (str(folder), pattern)
    if _HASH.get(key, (None,))[0] == sig:
        return _HASH[key][1]
    h = hashlib.sha1()
    for p in files:
        h.update(str(p.relative_to(folder)).encode()); h.update(p.read_bytes())
    _HASH[key] = (sig, h.hexdigest()[:16])
    return _HASH[key][1]

def code_hash():
    return _tree_hash(ROOT / 'seft', '*.py')

def knowledge_hash(kd=None):
    return _tree_hash(Path(kd or knowledge_dir()), '*.json')

def registries_hash():
    from .impact import registry as REG
    folders = [ROOT / 'data' / 'registries', data_root() / 'registries']
    return '-'.join(_tree_hash(f, '*.json') for f in dict.fromkeys(folders) if f.is_dir())

def tehsil_mtime(state, district, tehsil, part):
    """Latest fetch time of the tehsil's raw files this part reads (ISO date, else file mtime)."""
    from .store import get_store
    return get_store().tehsil_mtime(state, district, tehsil, part)

def cached_tehsils(state, district, part='mws', names=None):
    """Tehsils of the district in the raw cache: with lulc_vector.json ('mws') or the waterbody layers too
    ('waterbody', 'impact'). names: the official tehsil labels, to map cache folders back to them."""
    from .store import get_store
    return get_store().tehsils(state, district, part, names)

def stamp(state, district, tehsils, part, kd=None):
    s = {'format': FORMAT, 'part': part, 'state': state, 'district': district, 'tehsils': sorted(tehsils),
         'raw': {t: tehsil_mtime(state, district, t, part) for t in sorted(tehsils)},
         'knowledge': knowledge_hash(kd), 'code': code_hash()}
    if part == 'impact': s['registries'] = registries_hash()
    return s

def why_stale(saved, now):
    """None when saved matches now; else a short reason."""
    if saved is None: return 'not computed'
    if saved.get('format') != now['format']: return 'older file format'
    if saved.get('tehsils') != now['tehsils']:
        a, b = set(saved.get('tehsils') or []), set(now['tehsils'])
        bits = ([f"now also {', '.join(sorted(b - a))}"] if b - a else []) + ([f"no longer {', '.join(sorted(a - b))}"] if a - b else [])
        return 'tehsils in the cache changed (' + '; '.join(bits) + ')'
    changed = [t for t in now['tehsils'] if (saved.get('raw') or {}).get(t) != now['raw'].get(t)]
    if changed: return 'raw data re-fetched for ' + ', '.join(changed)
    if saved.get('knowledge') != now['knowledge']: return 'knowledge pack changed (rules, pools or text)'
    if saved.get('code') != now['code']: return 'seft code changed'
    if now.get('registries') and saved.get('registries') != now['registries']: return 'registries changed'
    return None

def stamp_path(state, district, part):
    return district_dir(state, district) / f'{part}.stamp.json'

def saved_stamp(state, district, part):
    """The stamp of a saved result, from its small side file when that matches the result file (same size and
    modification time), else from the result file itself. None when nothing is saved."""
    p = result_path(state, district, part)
    if p is None or not p.exists():
        return None
    sp = stamp_path(state, district, part)
    if sp.exists():
        try:
            side = json.loads(sp.read_text(encoding='utf-8'))
            st = p.stat()
            if side.get('file') == [st.st_size, st.st_mtime_ns]:
                return side['stamp']
        except Exception:
            pass
    if p.suffix == '.parquet':
        from .computed_pq import meta_stamp
        st = meta_stamp(state, district, part)
        return st if st is not None else {'format': None}
    try:
        return load(p).get('stamp')
    except Exception:
        return {'format': None}

def read(state, district, part, tehsils, kd=None):
    """(value, None) when the saved file is up to date for these tehsils, else (None, reason). The stamp is checked
    before the (large) result file is opened."""
    p = result_path(state, district, part)
    if p is None or not p.exists():
        return None, 'not computed'
    why = why_stale(saved_stamp(state, district, part), stamp(state, district, tehsils, part, kd))
    if why is not None:
        return None, why
    try:
        if p.suffix == '.parquet':
            from .computed_pq import read_value, meta_stamp
            value = read_value(state, district, part)
            file_stamp = meta_stamp(state, district, part) or saved_stamp(state, district, part)
        else:
            doc = load(p)
            value, file_stamp = doc.get('value'), doc.get('stamp')
    except Exception as e:
        return None, f'unreadable ({type(e).__name__})'
    why = why_stale(file_stamp, stamp(state, district, tehsils, part, kd))
    return (value, None) if why is None else (None, why)

def write(state, district, part, tehsils, value, kd=None, by=''):
    st = stamp(state, district, tehsils, part, kd)
    st['computed'] = time.strftime('%Y-%m-%d %H:%M:%S'); st['by'] = by
    p = None
    if part in ('mws', 'waterbody'):
        from .computed_pq import write_value
        p = write_value(state, district, part, value, st)
        if p is not None:
            old = path(state, district, part)
            if old.exists():
                old.unlink()
    if p is None:
        p = path(state, district, part)
        dump({'stamp': st, 'value': value}, p)
        if part in ('mws', 'waterbody'):
            pq, mp = parquet_path(state, district, part), meta_path(state, district, part)
            if pq.exists():
                pq.unlink()
            if mp.exists():
                mp.unlink()
    s = p.stat()
    sp = stamp_path(state, district, part); tmp = sp.with_suffix('.json.tmp')
    tmp.write_text(json.dumps({'file': [s.st_size, s.st_mtime_ns], 'stamp': st}, ensure_ascii=False), encoding='utf-8')
    os.replace(tmp, sp)
    return p

def status(state, district, names=None, kd=None):
    """{part: {'tehsils': [...], 'state': 'up to date' | reason, 'computed': ..., 'by': ...}} for a district."""
    out = {}
    for part in PARTS:
        tehs = cached_tehsils(state, district, part, names)
        saved = saved_stamp(state, district, part)
        why = why_stale(saved, stamp(state, district, tehs, part, kd)) if tehs else 'no cached tehsils'
        out[part] = {'tehsils': tehs, 'state': why or 'up to date',
                     'computed': (saved or {}).get('computed'), 'by': (saved or {}).get('by')}
    return out

def drop(state, district, parts=PARTS):
    for part in parts:
        files = [path(state, district, part), stamp_path(state, district, part)]
        if part in ('mws', 'waterbody'):
            files += [parquet_path(state, district, part), meta_path(state, district, part)]
        for p in files:
            if p.exists():
                p.unlink()

# ------------------------------------------------------------------ the computations
def compute_mws(state, district, tehsils, kd=None, log=None):
    """Score every MWS of the district's tehsils with the published pools -> (records, villages, clusters, meta)."""
    from .pipeline import run
    from .util import atlas_mws_pools
    cfg = {'districts': [{'state': state, 'district': district, 'tehsils': list(tehsils)}]}
    recs, vill, cl, meta = run(cfg, knowledge_dir=kd, log=log or (lambda *a, **k: None), pools=atlas_mws_pools())
    for r in recs:
        r['n_villages'] = len((cl.get(district) or {}).get(r['uid'], []))
    return recs, vill, cl, meta

def mws_context(recs):
    """Landscape context of each MWS for its waterbodies (ctx_*, share_*, mws_* and a few fields)."""
    out = {}
    for r in recs:
        row = {f'ctx_{k}': v for k, v in (r.get('ctx') or {}).items()}
        row.update({f'share_{k}': v for k, v in (r.get('mix') or {}).get('shares', {}).items()})
        row.update({f'mws_{k}': v for k, v in (r.get('ind') or {}).items()})
        row['mws_area_ha'] = r.get('area')
        row['dominant_system'] = (r.get('mix') or {}).get('dominant')
        row['mws_tehsil'] = r.get('tehsil')
        out[r['uid']] = row
    return out

def compute_waterbodies(state, district, tehsils, recs, kd=None, log=None):
    """Build and score every waterbody of the district's tehsils with the published pools, in the MWS context of
    recs (the district's scored MWS)."""
    from .wb.run import score_all
    from .util import atlas_wb_pools
    cfg = {'districts': [{'state': state, 'district': district, 'tehsils': list(tehsils)}]}
    pub = atlas_wb_pools()
    pools = {k: {t: tuple(x) for t, x in v.items()} for k, v in pub.items()} if pub else None
    kdir = Path(kd) / 'waterbody' if kd else None
    B, stats, types, K, pools = score_all(cfg, log=log or (lambda *a, **k: None), pools=pools,
                                          ctx=mws_context(recs), kdir=kdir)
    return B
