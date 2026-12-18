import json, re, os
from contextvars import ContextVar
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
_data_root: ContextVar = ContextVar('seft_data_root', default=None)
_knowledge_root: ContextVar = ContextVar('seft_knowledge_root', default=None)

def data_root():
    """The data folder: set_data_root (library, the CLI's --data-dir), else SEFT_DATA, else data/ in the repository.
    The pan-India tools (tools/india/) give every district its own folder under data-india/, so data/ and the atlas
    built from config/locations.json are left as they are."""
    p = _data_root.get()
    if p is not None:
        return Path(p)
    env = os.environ.get('SEFT_DATA')
    return Path(env).expanduser() if env else ROOT / 'data'

def knowledge_dir():
    p = _knowledge_root.get()
    return Path(p) if p is not None else ROOT / 'knowledge'

def geom_path():
    """The geometry cache fetch writes (gitignored)."""
    return data_root() / 'geo' / 'geometry_raw.json'

def load_geometry():
    """MWS, village and tehsil geometry keyed 'district/tehsil': the example tehsils kept in git
    (data/geo/geometry_examples.json) overlaid by the local cache that fetch writes (data/geo/geometry_raw.json)."""
    from .store import get_store
    return get_store().geometry_index()


def set_store(kind):
    """'json' | 'parquet'. See seft.store.set_store."""
    from .store import set_store as _set
    return _set(kind)

def set_data_root(p):
    """Point the raw cache and geometry at a folder (library use). None restores the repo default."""
    return _data_root.set(None if p is None else Path(p))

def set_knowledge_dir(p):
    return _knowledge_root.set(None if p is None else Path(p))

def slug(s):
    """Lowercase, non-alphanumerics to underscore. Used for cache paths."""
    return re.sub(r'[^a-z0-9]+', '_', s.lower()).strip('_')

def gs_slug(s):
    """Slug used in CoRE Stack GeoServer layer names: lowercase, spaces to underscores, hyphens kept."""
    return re.sub(r'[^a-z0-9\-]+', '_', s.lower()).strip('_')

def load_json(p):
    with open(p, encoding='utf-8') as f:
        return json.load(f)

def dump_json(o, p, compact=True):
    Path(p).parent.mkdir(parents=True, exist_ok=True)
    with open(p, 'w', encoding='utf-8') as f:
        json.dump(o, f, separators=(',', ':') if compact else None, indent=None if compact else 1, ensure_ascii=False)

def computed_dir():
    """Everything the commands and the library compute (gitignored): seft.computed's per-district results, the
    atlas page's bundles (atlas/) and command outputs (impact/, priority/, ...)."""
    return data_root() / 'computed'

def atlas_dir():
    """The atlas page's bundles; web/index.html reads ../data/computed/atlas/."""
    return computed_dir() / 'atlas'

RESULTS = ROOT / 'docs' / 'results'   # evaluation reports kept in git (groundtruth, census, impact reviews)

def raw_dir(state, district, tehsil):
    return data_root() / 'raw' / slug(state) / slug(district) / slug(tehsil)

def atlas_mws_pools():
    """Published MWS percentile thresholds (knowledge pack, else the atlas index)."""
    p = knowledge_dir() / 'pools.json'
    if p.exists():
        d = load_json(p)
        return d.get('mws', d)
    ip = atlas_dir() / 'index.json'
    return load_json(ip).get('pools') if ip.exists() else None

def atlas_wb_pools():
    p = knowledge_dir() / 'pools.json'
    if p.exists():
        d = load_json(p)
        if d.get('waterbody'):
            return d['waterbody']
    ip = atlas_dir() / 'waterbody' / 'index.json'
    return load_json(ip).get('pools') if ip.exists() else None

ROLES = ('pools', 'groundtruth', 'coverage')

def district_roles(d):
    """Roles of a locations entry. Entries without 'roles' (older files) count as 'pools'."""
    return list(d.get('roles') or ['pools'])

def with_role(cfg, role):
    """The locations entries that carry this role, as a locations document. For the 'pools' and 'groundtruth'
    roles, tehsils listed under 'coverage_tehsils' (added later because another module needed them) are left out,
    so the sample does not change; for 'coverage' those tehsils count too."""
    out = []
    for d in cfg['districts']:
        cov = set(d.get('coverage_tehsils') or [])
        if role in district_roles(d):
            out.append({**d, 'tehsils': [t for t in d['tehsils'] if role == 'coverage' or t not in cov]})
        elif role == 'coverage' and cov:
            out.append({**d, 'tehsils': [t for t in d['tehsils'] if t in cov]})
    return {'districts': out}

def role_tehsils(cfg, role):
    """{(state, district, tehsil)} carrying a role (see with_role)."""
    return {(d['state'], d['district'], t) for d in with_role(cfg, role)['districts'] for t in d['tehsils']}

# ------------------------------------------------------------------ locations of the modules
# Each module lists its locations in its own file. A module also uses the data of the modules it depends on
# (the waterbody atlas draws on the watershed atlas's MWS bundles and context; the impact module on the
# waterbody atlas), so registering a location in a module registers it, as coverage, in its dependencies.
MODULE_LOCATIONS = {'mws': ('config', 'locations.json'), 'waterbody': ('config', 'waterbody', 'locations.json'),
                    'impact': ('config', 'impact', 'locations.json')}
MODULE_DEPENDS = {'mws': [], 'waterbody': ['mws'], 'impact': ['waterbody', 'mws']}

def module_locations_path(module):
    return ROOT.joinpath(*MODULE_LOCATIONS[module])

def _role_order(roles):
    order = ('pools', 'groundtruth', 'reference', 'test', 'coverage')
    rs = set(roles)
    if rs - {'coverage'}: rs.discard('coverage')
    return [r for r in order if r in rs] + sorted(rs - set(order))

def register_locations(module, entries, role='coverage', log=print, cascade=True, dependency=False):
    """Add tehsils to a module's locations file and, as coverage, to the modules it depends on.

    entries: {(state, district): [tehsils]}. In the module itself the district gets `role`. In a dependency, a new
    district gets the role 'coverage'; tehsils added to an existing pools or ground-truth district are recorded
    under 'coverage_tehsils', so its sample is unchanged. dependency=True treats `module` itself that way (used when
    another module's locations are synced into it). Returns {module: number of tehsils added}."""
    added = {}
    for m in [module] + (MODULE_DEPENDS[module] if cascade else []):
        p = module_locations_path(m)
        cfg = load_json(p) if p.exists() else {'districts': []}
        n = 0
        for (s, dn), ts in sorted(entries.items()):
            e = next((x for x in cfg['districts'] if x['state'] == s and x['district'] == dn), None)
            new_district = e is None
            own = m == module and not dependency
            if new_district:
                e = {'state': s, 'district': dn, 'tehsils': [], 'roles': [role if own else 'coverage']}
                cfg['districts'].append(e)
            new = [t for t in ts if t not in e['tehsils']]
            e['tehsils'] += new; n += len(new)
            if own:
                e['roles'] = _role_order((e.get('roles') or []) + [role])
            elif new and not new_district and set(district_roles(e)) - {'coverage'}:
                e['coverage_tehsils'] = sorted(set(e.get('coverage_tehsils') or []) | set(new))
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(cfg, indent=1, ensure_ascii=False) + '\n', encoding='utf-8')
        added[m] = n
        log(f'  {p.relative_to(ROOT)}: {n} tehsil(s) added' + ('' if m == module and not dependency else ' (as coverage, for the modules that use it)'))
    return added

def sync_dependencies(module, log=print):
    """Register every location of a module in the modules it depends on (for files edited by hand or older runs).
    Skipped when SEFT_NO_SYNC is set: the pan-India tools run many commands at once on locations files of their
    own, and must neither touch nor race on the repository's locations files."""
    if os.environ.get('SEFT_NO_SYNC'):
        return {}
    p = module_locations_path(module)
    if not p.exists(): return {}
    cfg = load_json(p)
    entries = {(d['state'], d['district']): list(d['tehsils']) for d in cfg['districts']}
    out = {}
    for dep in MODULE_DEPENDS[module]:
        out.update(register_locations(dep, entries, 'coverage', log=log, cascade=False, dependency=True))
    return out

def pools_doc():
    p = knowledge_dir() / 'pools.json'
    return load_json(p) if p.exists() else {}

def write_pools(part, pools, provenance):
    """Replace one part ('mws' or 'waterbody') of knowledge/pools.json, with where it came from."""
    p = knowledge_dir() / 'pools.json'
    d = load_json(p) if p.exists() else {}
    d[part] = pools
    d.setdefault('provenance', {})[part] = provenance
    p.write_text(json.dumps(d, separators=(',', ':'), ensure_ascii=False), encoding='utf-8')
    return p

# ------------------------------------------------------------------ example tehsils
# config/examples.json lists the tehsils whose raw cache and atlas files are kept in git, so that a fresh clone
# can open the atlas, run the tests and notebooks, and rebuild the examples with `--examples`. Everything else
# (other tehsils' raw cache, web/data bundles, out/) is built locally by fetch and run and is not tracked.
EXAMPLES_PATH = ROOT / 'config' / 'examples.json'
_examples: ContextVar = ContextVar('seft_examples', default=False)

def examples():
    """{(state, district): [tehsils]} of config/examples.json."""
    d = load_json(EXAMPLES_PATH)
    return {(x['state'], x['district']): list(x['tehsils']) for x in d['districts']}

def set_examples(on=True):
    """Restrict every locations file read through load_locations to the example tehsils (the CLI's --examples)."""
    return _examples.set(bool(on))

def examples_only():
    return _examples.get()

def restrict(cfg, keep):
    """A locations document cut down to the tehsils in keep ({(state, district): [tehsils]}); roles and
    coverage_tehsils are kept for the remaining tehsils."""
    out = []
    for d in cfg['districts']:
        ts = set(keep.get((d['state'], d['district']), []))
        if not ts: continue
        e = {**d, 'tehsils': [t for t in d['tehsils'] if t in ts]}
        if d.get('coverage_tehsils'): e['coverage_tehsils'] = [t for t in d['coverage_tehsils'] if t in ts]
        if e['tehsils']: out.append(e)
    return {**{k: v for k, v in cfg.items() if k != 'districts'}, 'districts': out}

def load_locations(p):
    """Read a locations file; with --examples (set_examples), only its example tehsils."""
    cfg = load_json(p)
    return restrict(cfg, examples()) if examples_only() else cfg

def pool_provenance(tehsils, part):
    """What went into a pool: {'tehsils': {district: [tehsils]}, 'fetched': {district: [first, last]}} for the
    (state, district, tehsil) triples of the pools sample. 'fetched' is the range of fetch dates of the cached
    data (lulc_vector.json for 'mws', swb_layers.json.gz for 'waterbody'), so the CoRE Stack data version behind
    the thresholds stays known when the raw cache is not shared."""
    import gzip
    teh, fet = {}, {}
    for s, d, t in sorted(tehsils):
        teh.setdefault(d, []).append(t)
        from .store.presence import _trow
        trow = _trow(s, d, t) or {}
        key = 'lulc_vector__fetched' if part == 'mws' else 'swb_layers__fetched'
        day = str(trow.get(key) or '')[:10]
        if not day:
            f = raw_dir(s, d, t) / ('lulc_vector.json' if part == 'mws' else 'swb_layers.json.gz')
            if not f.exists():
                continue
            try:
                doc = json.load(gzip.open(f, 'rt', encoding='utf-8')) if f.suffix == '.gz' else load_json(f)
                day = str(doc.get('fetched') or '')[:10]
            except Exception:
                day = ''
        if day:
            lo, hi = fet.get(d, [day, day]); fet[d] = [min(lo, day), max(hi, day)]
    return {'tehsils': teh, 'fetched': fet}

def iter_locations(cfg=None):
    cfg = cfg or load_locations(ROOT / 'config' / 'locations.json')
    for d in cfg['districts']:
        for t in d['tehsils']:
            yield d['state'], d['district'], t


def tmp_path(path):
    """A temporary file next to path, unique to this process and call, so two processes writing the same result
    (a server and a command-line run, say) never move each other's temporary file away."""
    import os, uuid
    path = Path(path)
    return path.with_name(f'{path.name}.{os.getpid()}.{uuid.uuid4().hex[:8]}.tmp')
