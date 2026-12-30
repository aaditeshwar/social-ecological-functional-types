"""Session: cache root, fetch-on-miss, analyse for district / tehsil / mws / waterbody."""
import copy
import os
from pathlib import Path

from seft.util import (
    ROOT, set_data_root, set_knowledge_dir,
    raw_dir, load_json, iter_locations, atlas_mws_pools, atlas_wb_pools,
)
from seft.pipeline import run, score as score_mws
from seft.archetypes import mixture
from seft.assess import system_overrides
from seft.interventions import load_interventions

from . import __version__
from .errors import CacheMiss, UnknownEntity, KnowledgeError
from .knowledge import bundled_knowledge, pack_version, min_library, parse_ver, refresh as refresh_pack
from .present import present_mws, present_waterbody, rollup, mws_diff, dump_mws, dump_waterbody
from .report import REPORT_KINDS, build as build_report

_DEFAULT = None
KINDS = ('district', 'tehsil', 'mws', 'waterbody', 'waterbody-impact', 'village')
DATA_KINDS = ('mws', 'waterbody')
_KIND_ALIAS = {'wb': 'waterbody'}
LAYERS_FILE = 'swb_layers.json.gz'


def configure(data_dir=None, api_key=None, knowledge_dir=None, log=print, waterbody_source='layers', store=None):
    global _DEFAULT
    _DEFAULT = Session(data_dir=data_dir, api_key=api_key, knowledge_dir=knowledge_dir, log=log,
                       waterbody_source=waterbody_source, store=store)
    return _DEFAULT


def predict_impact(intervention, **kw):
    if _DEFAULT is None:
        configure()
    return _DEFAULT.predict_impact(intervention, **kw)


def site_suitability(values=None, **kw):
    if _DEFAULT is None:
        configure()
    return _DEFAULT.site_suitability(values, **kw)


def analyse(kind, *, state, district, tehsil=None, uid=None, answers=None, fetch=True, include=None, detail='summary',
            intervention=None, recompute=False):
    if _DEFAULT is None:
        configure()
    return _DEFAULT.analyse(kind, state=state, district=district, tehsil=tehsil, uid=uid, intervention=intervention,
                            answers=answers, fetch=fetch, include=include, detail=detail, recompute=recompute)


def report(kind, *, state, district, tehsil=None, uid=None, persona='facilitator', answers=None, fetch=True,
           include=None, detail=None, embed_maps=False, map_timeout=30, recompute=False):
    if _DEFAULT is None:
        configure()
    return _DEFAULT.report(kind, state=state, district=district, tehsil=tehsil, uid=uid, persona=persona,
                           answers=answers, fetch=fetch, include=include, detail=detail,
                           embed_maps=embed_maps, map_timeout=map_timeout, recompute=recompute)


def fieldsheet(kind, *, state, district, tehsil=None, uid=None, out=None, answers=None, fetch=True, optional=False,
               community=True, atlas_url=None, extra=None):
    if _DEFAULT is None:
        configure()
    return _DEFAULT.fieldsheet(kind, state=state, district=district, tehsil=tehsil, uid=uid, out=out,
                               answers=answers, fetch=fetch, optional=optional, community=community,
                               atlas_url=atlas_url, extra=extra)


def crude_projection(works, settlements=None, *, existing=None, state=None, district=None, horizon=None, weights=None, fetch=True):
    if _DEFAULT is None:
        configure()
    return _DEFAULT.crude_projection(works, settlements, existing=existing, state=state, district=district, horizon=horizon,
                                     weights=weights, fetch=fetch)


def data(kind, *, state, district, tehsil=None, id=None, uid=None, answers=None, fetch=True, recompute=False,
         detail=False):
    if _DEFAULT is None:
        configure()
    return _DEFAULT.data(kind, state=state, district=district, tehsil=tehsil, id=id, uid=uid,
                         answers=answers, fetch=fetch, recompute=recompute, detail=detail)


class Session:
    """Analyse CoRE Stack entities against a local cache and a knowledge pack."""

    def __init__(self, data_dir=None, api_key=None, knowledge_dir=None, log=print, waterbody_source='layers',
                 store=None):
        default = os.environ.get('CORE_SEFT_DATA') or str(Path.home() / 'core-seft-data')
        self.data_dir = Path(data_dir or default).expanduser()
        self.api_key = api_key or os.environ.get('CORE_STACK_API_KEY')
        if waterbody_source not in ('api', 'layers'):
            raise ValueError("waterbody_source must be 'api' or 'layers'")
        self.waterbody_source = waterbody_source
        kind = store or os.environ.get('SEFT_STORE')
        if kind not in (None, 'json', 'parquet'):
            raise ValueError("store must be 'json' or 'parquet'")
        self.store = kind
        self._knowledge_override = Path(knowledge_dir).expanduser() if knowledge_dir else None
        self.log = log if log is not None else (lambda *a, **k: None)
        # In-memory layer over <data_dir>/computed (seft.computed): results of each district, computed over every
        # tehsil of it in the cache, with the stamp they were computed from. Lives as long as this object.
        self._mws = {}          # (state, district) -> (stamp, (records, villages, clusters, meta))
        self._wb = {}           # (state, district) -> (stamp, bodies)
        self._imp = {}          # (state, district) -> (stamp, impact records); ('pool', state, district) -> estimator
        self._kn = None         # loaded knowledge objects
        self._tokens = []
        self._recompute = False # True (analyse(..., recompute=True)) or a set of parts (recompute()): ignore saved
                                # results of those parts once per district in this call
        self._fresh = set()

    @property
    def library_version(self):
        return __version__

    @property
    def knowledge_dir(self):
        if self._knowledge_override:
            return Path(self._knowledge_override)
        packed = Path(self.data_dir) / 'knowledge'
        if (packed / 'variables.json').exists():
            return packed
        return bundled_knowledge()

    @property
    def knowledge_version(self):
        return pack_version(self.knowledge_dir)

    def refresh_knowledge(self, version='latest'):
        dest = Path(self.data_dir) / 'knowledge'
        refresh_pack(dest, version=version, src=bundled_knowledge())
        self._knowledge_override = dest
        self._kn = None
        self.clear_memory()          # saved results stamped with the old pack are recomputed when next needed
        return dest

    def _activate(self):
        self.data_dir.mkdir(parents=True, exist_ok=True)
        set_data_root(self.data_dir)
        set_knowledge_dir(self.knowledge_dir)
        if self.store:
            from seft.store import set_store
            set_store(self.store)
        need = min_library(self.knowledge_dir)
        if parse_ver(need) > parse_ver(self.library_version):
            raise KnowledgeError(
                f'knowledge pack {self.knowledge_version} needs core-seft>={need}; this library is {self.library_version}'
            )
        if self.api_key:
            os.environ['CORE_STACK_API_KEY'] = self.api_key
        import seft.pipeline as P
        P._IV = None

    def _versions(self):
        return {'library': self.library_version, 'knowledge': self.knowledge_version}

    def _knowledge(self):
        if self._kn is None:
            kd = self.knowledge_dir
            from seft.indicators import load_variables
            from seft.context import load_contexts
            from seft.archetypes import load_archetypes
            from seft.stresses import load_graph, load_taxonomy
            from seft.signals import load_signals
            from seft.schemes import load_schemes
            from seft.assess import load_questions
            from seft.util import load_json
            cc_path = kd / 'commons_connect.json'
            self._kn = {
                'V': load_variables(kd / 'variables.json'),
                'C': load_contexts(kd / 'contexts.json'),
                'A': load_archetypes(kd / 'archetypes.json'),
                'G': load_graph(kd / 'causal_graph.json'),
                'T': load_taxonomy(kd / 'taxonomy.json'),
                'S': load_signals(kd / 'signals.json'),
                'SC': load_schemes(kd / 'schemes.json'),
                'Q': load_questions(kd / 'questions.json'),
                'IV': load_interventions(kd / 'interventions.json'),
                'CC': load_json(cc_path) if cc_path.exists() else None,
            }
        return self._kn

    def _tehsils(self, state, district):
        """Tehsils of this district: atlas locations files if the district is listed there, else CoRE Stack
        list_tehsils (every tehsil with data), else tehsils already in data_dir/index.json.

        get_active_locations is the Commons Connect field subset, not the districts that have data, so it is
        not used as a gate."""
        for cfg_path in (ROOT / 'config' / 'locations.json', ROOT / 'config' / 'waterbody' / 'locations.json'):
            if cfg_path.exists():
                for d in load_json(cfg_path).get('districts', []):
                    if d.get('state') == state and d.get('district') == district:
                        return list(d['tehsils'])
        remote = self._remote_tehsils(state, district)
        if remote:
            return remote
        idx = Path(self.data_dir) / 'index.json'
        if idx.exists():
            for d in load_json(idx).get('districts', []):
                if d.get('state') == state and d.get('district') == district:
                    have = list(d.get('tehsils') or [])
                    if have:
                        return have
        raise UnknownEntity(
            f'{state} / {district} is not a CoRE Stack district (list_tehsils), and it is not in the cache. '
            f'Names must match the API exactly, or pass tehsil= for one tehsil.'
        )

    def _remote_tehsils(self, state, district):
        """Official tehsil labels from /api/v2/list_tehsils/, or None when there is no API key."""
        key = (state, district)
        mem = getattr(self, '_remote_tehsil_lists', None) or {}
        if key in mem:
            return mem[key]
        if not self.api_key:
            return None
        os.environ['CORE_STACK_API_KEY'] = self.api_key
        from seft.fetch import API_BASE, API_VERSION, _get, _key
        try:
            r = _get(f'{API_BASE}/api/{API_VERSION}/list_tehsils/',
                     {'state': state, 'district': district},
                     headers={'X-API-Key': _key()}, retries=3, timeout=60)
        except Exception:
            return None
        body = r.json()
        data = body.get('data', body) if isinstance(body, dict) else body
        rows = (data or {}).get('tehsils') if isinstance(data, dict) else data
        names = []
        for t in rows or []:
            n = t.get('tehsil') or t.get('label') if isinstance(t, dict) else t
            if n:
                names.append(n)
        if not names:
            return None
        self._remote_tehsil_lists = {**mem, key: names}
        return names

    def _cfg(self, state, district, tehsils=None):
        return {'districts': [{'state': state, 'district': district, 'tehsils': tehsils or self._tehsils(state, district)}]}

    def _missing(self, cfg, layers=False):
        from seft.store.presence import has_mws, has_waterbodies
        out = []
        for s, d, t in iter_locations(cfg):
            if not has_mws(s, d, t):
                out.append((s, d, t, 'lulc_vector'))
            elif layers and not has_waterbodies(s, d, t):
                out.append((s, d, t, 'swb_layers'))
        return out

    def _known_tehsils(self, state, district):
        """Official tehsil labels from the locations files or data_dir/index.json (no API call)."""
        for cfg_path in (ROOT / 'config' / 'locations.json', ROOT / 'config' / 'waterbody' / 'locations.json',
                         Path(self.data_dir) / 'index.json'):
            if cfg_path.exists():
                for d in load_json(cfg_path).get('districts', []):
                    if d.get('state') == state and d.get('district') == district:
                        return list(d.get('tehsils') or [])
        return None

    def _cached_tehsils(self, state, district, part='mws'):
        """Official tehsil labels with lulc_vector.json under data_dir ('mws'), or the waterbody layers too."""
        from seft import computed as CP
        set_data_root(self.data_dir)
        return CP.cached_tehsils(state, district, part, self._known_tehsils(state, district))

    def _tehsil_has_mws(self, state, district, tehsil, uid):
        from seft.store.presence import mws_has_uid
        return mws_has_uid(state, district, tehsil, uid)

    def _tehsil_has_wb(self, state, district, tehsil, uid):
        from seft.store.presence import waterbody_has_uid
        return waterbody_has_uid(state, district, tehsil, uid)

    def _tehsils_for_query(self, kind, state, district, tehsil=None, uid=None, fetch=True):
        """Tehsils to load/fetch for this analyse call. Grain is tehsil except kind=district."""
        if kind == 'district':
            return self._tehsils(state, district)
        if kind == 'tehsil':
            if not tehsil:
                raise UnknownEntity('analyse(kind="tehsil") needs tehsil=')
            return [tehsil]
        if tehsil:
            return [tehsil]
        if kind == 'waterbody':
            try:                     # the district's computed waterbodies, when up to date, say where it is
                B = self._district_wb(state, district, compute=False)
            except CacheMiss:
                B = None
            if B:
                hits = sorted({b['tehsil'] for b in B if str(b.get('wb_id')) == str(uid)
                               or str(uid) in {str(x) for x in (b.get('fragment_ids') or [])}})
                if hits:
                    return hits
        hits = []
        for t in self._cached_tehsils(state, district):
            if kind == 'mws' and self._tehsil_has_mws(state, district, t, uid):
                hits.append(t)
            elif kind == 'waterbody' and self._tehsil_has_wb(state, district, t, uid):
                hits.append(t)
        if hits:
            return sorted(hits)
        if not fetch:
            raise CacheMiss(
                f'no cached tehsil in {state}/{district} contains {kind} {uid}. '
                f'Pass fetch=True and tehsil=... to download that tehsil, or fetch_district().'
                + (' Waterbody ids depend on the layers fetched (CoRE Stack renumbered them in November 2026); '
                   'Session.waterbodies(state, district, tehsil) lists the ids in this cache.' if kind == 'waterbody' else '')
            )
        raise UnknownEntity(
            f'{kind} {uid} is not in the {state}/{district} cache. '
            f'Pass tehsil= so only that tehsil is downloaded.'
        )

    def fetch_tehsils(self, state, district, tehsils, include=None, force=False):
        """Download the named tehsils into data_dir. Waterbodies (GeoServer layers, or APIs v2 when
        waterbody_source='api') when include='waterbody'. force=True downloads again what is already cached
        (as `fetch --force`); the district's saved results then count as out of date."""
        self._activate()
        if not self.api_key:
            raise CacheMiss('Set CORE_STACK_API_KEY or pass api_key= to Session before fetching.')
        os.environ['CORE_STACK_API_KEY'] = self.api_key
        from seft.store.read import set_no_json, store_kind
        if store_kind() != 'json':
            set_no_json(True)
        tehsils = list(tehsils)
        cfg = self._cfg(state, district, tehsils)
        miss = self._missing(cfg, layers=(include == 'waterbody'))
        if force or any(m[3] == 'lulc_vector' for m in miss):
            from seft.fetch import fetch_all
            fetch_all(cfg, force=force, log=self.log)
        if include == 'waterbody' and (force or self._missing(cfg, layers=True)):
            if self.waterbody_source == 'layers':
                from seft.wb.layers import fetch_all_layers
                fetch_all_layers(cfg, force=force, api=False, log=self.log)
            else:
                from seft.wb.api import fetch_all_api
                fetch_all_api(cfg, force=force, api=False, log=self.log)
        self._write_index(state, district, tehsils)
        self._invalidate(state, district)
        return cfg

    def fetch_district(self, state, district, include=None, force=False):
        """Download every tehsil of this district into data_dir. Waterbodies when include='waterbody'."""
        self._activate()
        return self.fetch_tehsils(state, district, self._tehsils(state, district), include=include, force=force)

    # ------------------------------------------------------------------ every unit of a tehsil
    def tehsil_entities(self, kind, *, state, district, tehsil, fetch=True):
        """Every unit of one kind in a tehsil, in one call, from the district's saved results.
        kind='mws': every micro-watershed touching the tehsil, with its stresses (status, intensity, severity,
        posterior, band, signals), signal values and thresholds, mix, context and schemes.
        kind='village': every village whose census tehsil it is, with population, development gaps, far services
        and its micro-watersheds (share, intro note, triggered stresses).
        kind='waterbody' (or 'wb'): every waterbody whose centre lies in the tehsil, largest first, with type,
        status, every rule (status, on, intensity, posterior, band and the signal values it reads), roles and
        recorded works; fetches the tehsil's waterbodies on a miss.
        Every row has intro_note and note_fields (the values the note is written from), as analyse() for that unit.
        Returns {'kind', 'state', 'district', 'tehsil', 'library_version', 'knowledge_version', 'n', 'entities'}."""
        from . import tehsil as TE
        fn = {'mws': TE.tehsil_mws, 'village': TE.tehsil_villages, 'waterbody': TE.tehsil_waterbodies,
              'wb': TE.tehsil_waterbodies}.get(kind)
        if fn is None:
            raise UnknownEntity(f"kind must be 'mws', 'village' or 'waterbody', not {kind!r}")
        if not (state and district and tehsil):
            raise UnknownEntity('tehsil_entities requires state=, district= and tehsil=')
        self._activate()
        return fn(self, state, district, tehsil, fetch=fetch)

    # ------------------------------------------------------------------ saved results (data_dir/computed)
    def waterbodies(self, state, district, tehsil=None, fetch=True):
        """The waterbodies of a tehsil (or of every cached tehsil of the district), largest first, as
        [{'uid', 'tehsil', 'type', 'area_ha', 'status', 'home_mws'}]: the ids to pass to analyse("waterbody", ...)
        and predict_impact. Ids depend on the CoRE Stack layers fetched, so list them from the cache you use."""
        self._activate()
        tehsils = [tehsil] if tehsil else (self._cached_tehsils(state, district, 'waterbody')
                                           or self._tehsils(state, district))
        B = self._score_wb(state, district, tehsils, fetch=fetch)
        return [{'uid': str(b['wb_id']), 'tehsil': b.get('tehsil'), 'type': b.get('type'),
                 'area_ha': round(float(b.get('area_ha') or 0), 2), 'status': b.get('status'), 'home_mws': b.get('home_mws')}
                for b in sorted(B, key=lambda b: -(b.get('area_ha') or 0))]

    def status(self, state, district):
        """What is cached and computed for a district: for each part ('mws', 'waterbody', 'impact') the tehsils it
        covers, whether the saved results are up to date (else why not), when and by what they were computed, and
        whether this session holds them in memory."""
        from seft import computed as CP
        self._activate()
        out = CP.status(state, district, self._known_tehsils(state, district), self.knowledge_dir)
        for part, mem in (('mws', self._mws), ('waterbody', self._wb), ('impact', self._imp)):
            out[part]['in_memory'] = (state, district) in mem
        return out

    def recompute(self, state, district, parts=('mws', 'waterbody', 'impact')):
        """Recompute and save a district's results from the raw cache and the current knowledge pack (as `run`,
        `wb-run` and impact for that district), whatever their stamps say. Parts whose data are not cached are
        skipped. Returns status()."""
        self._activate()
        self.clear_memory(state, district)
        # Only the parts asked for are forced; the others are read back when their saved results are up to date
        # (e.g. parts=('waterbody',) reuses current watershed results instead of scoring every MWS again).
        self._recompute, self._fresh = frozenset(parts), set()
        try:
            if 'mws' in parts or 'waterbody' in parts or 'impact' in parts:
                self._district_mws(state, district)
            if ('waterbody' in parts or 'impact' in parts) and self._cached_tehsils(state, district, 'waterbody'):
                self._district_wb(state, district)
                if 'impact' in parts:
                    self._district_impact(state, district)
        finally:
            self._recompute, self._fresh = False, set()
        return self.status(state, district)

    def update(self, places=None, parts=('mws', 'waterbody', 'impact'), tables=True, force=False, check=False,
               on_district=None):
        """Bring the saved results of every cached district (or of places: district or state names) up to date with
        the current knowledge pack, code and raw cache, so later sessions (coredata, the KG server, notebooks) read
        them instead of computing them on first use. Only stale parts are computed (force=True: all of them);
        tables=True also rebuilds the saved district tables that Session.table reads. check=True computes nothing
        and only reports. Returns one row per district: {state, district, before: {part: state}, after, seconds,
        error}; on_district(row) is called after each."""
        import time
        from . import tables as TB
        self._activate()
        want = {str(x).strip().lower() for x in ([places] if isinstance(places, str) else (places or []))}
        pairs = sorted({(r['state'], r['district']) for r in TB.cached_places(self)})
        if want:
            pairs = [(s, d) for s, d in pairs if s.lower() in want or d.lower() in want]
        out = []
        for state, district in pairs:
            t0 = time.time()
            row = {'state': state, 'district': district, 'before': {}, 'after': {}, 'seconds': 0.0, 'error': None}
            try:
                st = self.status(state, district)
                row['before'] = {p: st[p]['state'] for p in parts}
                stale = [p for p in parts if force or st[p]['state'] not in ('up to date', 'no cached tehsils')]
                if not check:
                    if force:
                        self.recompute(state, district, tuple(stale))
                    elif stale:
                        self._district_mws(state, district)
                        if self._cached_tehsils(state, district, 'waterbody'):
                            self._district_wb(state, district)
                            if 'impact' in stale:
                                self._district_impact(state, district)
                    if tables:
                        wb = bool(self._cached_tehsils(state, district, 'waterbody'))
                        for kind, grain, cond in (('mws', 'entity', False), ('mws', 'entity', True), ('mws', 'year', False),
                                                  ('mws', 'season', False), ('waterbody', 'entity', False),
                                                  ('waterbody', 'entity', True), ('waterbody', 'year', False)):
                            if kind == 'mws' or wb:
                                TB._district_table(self, kind, state, district, grain, cond)
                    st = self.status(state, district)
                row['after'] = {p: st[p]['state'] for p in parts}
            except Exception as e:
                row['error'] = f'{type(e).__name__}: {e}'
            finally:
                self.clear_memory(state, district)
            row['seconds'] = round(time.time() - t0, 1)
            out.append(row)
            if on_district:
                on_district(row)
        return out

    def refresh(self, state, district, tehsils=None, include=None):
        """Download a district's tehsils again (all cached ones, or those named) and recompute its results."""
        self._activate()
        tehsils = list(tehsils or self._cached_tehsils(state, district) or self._tehsils(state, district))
        if include is None and self._cached_tehsils(state, district, 'waterbody'):
            include = 'waterbody'
        self.fetch_tehsils(state, district, tehsils, include=include, force=True)
        return self.recompute(state, district)

    def clear_memory(self, state=None, district=None):
        """Forget results held in memory (all, or one district's). Saved files are kept."""
        for mem in (self._mws, self._wb, self._imp):
            for k in [k for k in mem if state is None or (k[-2:] == (state, district))]:
                del mem[k]

    def _forced(self, part, key):
        r = self._recompute
        return bool(r) and (r is True or part in r) and (part, key) not in self._fresh

    def _stamp_ok(self, mem, key, part, tehs):
        from seft import computed as CP
        hit = mem.get(key)
        if hit is None or self._forced(part, key):
            return None
        now = CP.stamp(key[0], key[1], tehs, part, self.knowledge_dir)
        return hit[1] if CP.why_stale(hit[0], now) is None else None

    def _load_or_compute(self, mem, state, district, part, tehs, compute_fn, compute=True):
        from seft import computed as CP
        key = (state, district)
        v = self._stamp_ok(mem, key, part, tehs)
        if v is not None:
            return v
        if not self._forced(part, key):
            v, why = CP.read(state, district, part, tehs, self.knowledge_dir)
        else:
            v, why = None, 'recompute requested'
        if v is None:
            if not compute:
                return None
            self.log(f'{district}: computing {part} for {len(tehs)} cached tehsil(s) ({why})')
            v = compute_fn()
            CP.write(state, district, part, tehs, v, self.knowledge_dir, by=f'core-seft {self.library_version}')
            self._fresh.add((part, key))
        mem[key] = (CP.stamp(state, district, tehs, part, self.knowledge_dir), v)
        return v

    def _district_mws(self, state, district, compute=True):
        """(records, villages, clusters, meta) of every cached tehsil of the district."""
        from seft import computed as CP
        tehs = self._cached_tehsils(state, district)
        if not tehs:
            raise CacheMiss(f'nothing cached for {state}/{district}')
        v = self._load_or_compute(self._mws, state, district, 'mws', tehs,
                                  lambda: list(CP.compute_mws(state, district, tehs, self.knowledge_dir, self.log)), compute)
        return tuple(v) if v is not None else None

    def _district_wb(self, state, district, compute=True):
        """Scored waterbodies of every cached tehsil of the district that has the waterbody layers."""
        from seft import computed as CP
        tehs = self._cached_tehsils(state, district, 'waterbody')
        if not tehs:
            raise CacheMiss(f'no waterbody layers cached for {state}/{district}')
        def fn():
            recs = self._district_mws(state, district)[0]
            return CP.compute_waterbodies(state, district, tehs, recs, self.knowledge_dir, self.log)
        return self._load_or_compute(self._wb, state, district, 'waterbody', tehs, fn, compute)

    def _invalidate(self, state, district):
        self.clear_memory(state, district)

    def _write_index(self, state, district, tehsils):
        p = Path(self.data_dir) / 'index.json'
        doc = load_json(p) if p.exists() else {'districts': []}
        rest = [d for d in doc.get('districts', []) if not (d.get('state') == state and d.get('district') == district)]
        have = []
        for d in doc.get('districts', []):
            if d.get('state') == state and d.get('district') == district:
                have = list(d.get('tehsils') or [])
                break
        for t in tehsils:
            if t not in have:
                have.append(t)
        rest.append({'state': state, 'district': district, 'tehsils': have, 'roles': ['coverage'],
                     'note': 'cached on demand by core-seft; scored with the published pools'})
        from seft.util import dump_json
        dump_json({'districts': rest}, p, compact=False)

    def _ensure(self, state, district, tehsils, fetch=True, layers=False):
        self._activate()
        cfg = self._cfg(state, district, list(tehsils))
        miss = self._missing(cfg, layers=layers)
        if not miss:
            return cfg
        need_fetch = any(m[3] == 'lulc_vector' for m in miss) or (layers and any(m[3] == 'swb_layers' for m in miss))
        if need_fetch and not fetch:
            bits = ', '.join(f'{d}/{t} ({what})' for _, d, t, what in miss[:8])
            raise CacheMiss(
                f'tehsil cache incomplete for {state}/{district}: {bits}. '
                f'Pass fetch=True (the default) or call fetch_tehsils() / fetch_district().'
            )
        self.fetch_tehsils(state, district, tehsils, include='waterbody' if layers else None)
        still = [m for m in self._missing(cfg, layers=False) if m[3] == 'lulc_vector']
        if still:
            bits = ', '.join(f'{d}/{t}' for _, d, t, _ in still[:8])
            raise CacheMiss(f'lulc_vector still missing after fetch for {state}/{district}: {bits}')
        return cfg

    def _score_mws(self, state, district, tehsils, fetch=True):
        """The district's scored MWS (computed over every cached tehsil, saved in data_dir/computed), restricted to
        the MWS that lie in these tehsils. Fetches missing tehsils first when fetch=True."""
        self._ensure(state, district, tehsils, fetch=fetch, layers=False)
        recs, vill, cl, meta = self._district_mws(state, district)
        want = set(tehsils)
        if want >= set(self._cached_tehsils(state, district)):
            return recs, vill, cl, meta
        sel = [r for r in recs if want & set(r.get('tehsils') or [r.get('tehsil')])]
        return sel, vill, cl, meta

    def _find_mws(self, recs, uid, state, district):
        want = str(uid)
        for r in recs:
            if str(r['uid']) == want:
                return r
        raise UnknownEntity(f'MWS {uid} is not in {state}/{district}')

    def _apply_answers(self, r, answers, pools):
        kn = self._knowledge()
        before = copy.deepcopy({'stress': r['stress'], 'schemes': r['schemes'],
                                'interventions': r.get('interventions'), 'mix': r['mix']})
        r = copy.copy(r)
        r['env'] = dict(r['env'])
        r['answers'] = dict(answers or {})
        sets, shifts = system_overrides(kn['Q'], r['answers'])
        mix0 = r.get('mix0') or r['mix']
        r['mix'] = mixture(r['env'], kn['A'], sets, shifts) if (sets or shifts) else mix0
        for k, v in r['mix']['shares'].items():
            r['env']['share_' + k] = v
        score_mws(r, kn['G'], kn['Q'], kn['S'], kn['T'], kn['SC'], pools)
        mix_before = before['mix'] if before['mix'] != r['mix'] else None
        return r, mix_before, mws_diff(before, r)

    def _wb_section(self, state, district, tehsils, recs, fetch, include, tehsil=None):
        cfg = self._cfg(state, district, tehsils)
        have = not self._missing(cfg, layers=True)
        if not have and include != 'waterbody':
            return None
        bodies = self._score_wb(state, district, tehsils,
                                fetch=fetch if include == 'waterbody' else False)
        if not bodies:
            return None
        from collections import Counter
        from seft.wb.run import recent_ponds, rates
        from seft.wb.score import load_knowledge
        K = load_knowledge()
        scope = {t['id'] for t in K['types']['types'] if t['in_scope']}
        in_scope = [b for b in bodies if b.get('type') in scope]
        rp = recent_ponds(bodies, scope)
        return {
            'n_waterbodies': len(bodies),
            'by_type': dict(Counter(b.get('type') for b in bodies)),
            'by_status': dict(Counter(b.get('status') for b in in_scope)),
            'recent_ponds': sum(n for n, _ in rp.values()),
            'rules': rates(bodies, K, scope),
            'note': self._wb_unit_note(bodies, K, state, district, tehsil=tehsil),
        }

    def _works(self, district, fetch=False):
        """Recorded intervention years by waterbody id (str), from the registries' linked records in this district."""
        from seft.util import slug
        out = {}
        for doc in self._registries(fetch=fetch):
            for r in doc.get('interventions') or []:
                w = r.get('waterbody') or {}
                if w.get('wb_id') is not None and r.get('year') and slug(w.get('district') or '') == slug(district):
                    out.setdefault(str(w['wb_id']), []).append(r['year'])
        return out

    def _wb_unit_note(self, bodies, K, state, district, tehsil=None, uid=None):
        from seft.intro_notes import render, rules, wb_unit_env
        if uid is not None:
            sel, label = [b for b in bodies if str(b.get('home_mws')) == str(uid)], 'this micro-watershed'
        elif tehsil:
            sel, label = [b for b in bodies if b.get('tehsil') == tehsil], f'{tehsil} tehsil'
        else:
            sel, label = bodies, f'{district} district'
        return render(rules('waterbody').get('unit'), wb_unit_env(sel, label, K, set(self._works(district)))) or None

    def _score_wb(self, state, district, tehsils, fetch=True):
        """The district's scored waterbodies (every cached tehsil with layers, saved in data_dir/computed),
        restricted to these tehsils. Fetches missing tehsils and layers first when fetch=True."""
        self._ensure(state, district, tehsils, fetch=fetch, layers=True)
        B = self._district_wb(state, district)
        want = set(tehsils)
        # waterbodies marked outside_run (their centre lies in a tehsil without cached layers) are kept for lookups
        # by uid (_find_wb over _district_wb) but not counted in tehsil or district rollups
        if want >= set(self._cached_tehsils(state, district, 'waterbody')):
            return [b for b in B if not b.get('outside_run')]
        return [b for b in B if b.get('tehsil') in want and not b.get('outside_run')]

    def _find_wb(self, bodies, uid, state, district):
        want = str(uid)
        hits = [b for b in bodies if str(b.get('wb_id')) == want]
        if not hits:  # merged fragments keep the largest fragment's id
            hits = [b for b in bodies if want in {str(x) for x in (b.get('fragment_ids') or [])}]
        if not hits:
            some = sorted((b for b in bodies if not b.get('outside_run')), key=lambda b: -(b.get('area_ha') or 0))[:5]
            ex = ', '.join(f"{b['wb_id']} ({b.get('tehsil')}, {b.get('type')}, {round(b.get('area_ha') or 0, 1)} ha)" for b in some)
            raise UnknownEntity(
                f'waterbody {uid} is not among the {len(bodies)} waterbodies of {state}/{district} in {self.data_dir}. '
                f'CoRE Stack renumbered its waterbodies in November 2026, so ids from an older cache (such as the '
                f"repository's example tehsils) do not exist in newly fetched layers, and vice versa. "
                f'Use Session.waterbodies(state, district, tehsil) to list the ids in this cache'
                + (f'; the largest are {ex}.' if ex else '.')
            )
        hits.sort(key=lambda b: (0 if b.get('zoi_match') in ('wb_id', 'location') else 1, -(b.get('area_ha') or 0)))
        return hits[0]

    def analyse(self, kind, *, state, district, tehsil=None, uid=None, answers=None,
                fetch=True, include=None, detail='summary', intervention=None, recompute=False):
        """recompute=True ignores the district's saved results (data_dir/computed) and computes them again."""
        self._recompute, self._fresh = bool(recompute), set()
        try:
            return self._analyse(kind, state=state, district=district, tehsil=tehsil, uid=uid, answers=answers,
                                 fetch=fetch, include=include, detail=detail, intervention=intervention)
        finally:
            self._recompute, self._fresh = False, set()

    def _analyse(self, kind, *, state, district, tehsil=None, uid=None, answers=None,
                 fetch=True, include=None, detail='summary', intervention=None):
        if kind not in KINDS:
            raise UnknownEntity(f'kind must be one of {KINDS}, not {kind!r}')
        if kind == 'waterbody-impact':
            if not state or not district:
                raise UnknownEntity('analyse requires state= and district=')
            self._activate()
            return self._impact(state, district, tehsil=tehsil, uid=uid, intervention=intervention, fetch=fetch)
        if not state or not district:
            raise UnknownEntity('analyse requires state= and district=')
        if kind == 'tehsil' and not tehsil:
            raise UnknownEntity('kind="tehsil" requires tehsil=')
        if kind == 'village':
            if not uid:
                raise UnknownEntity('kind="village" requires uid= (the census village code)')
            self._activate()
            from .village import analyse_village
            return analyse_village(self, state, district, uid, tehsil=tehsil, answers=answers, fetch=fetch,
                                   detail=detail)
        if kind in ('mws', 'waterbody') and not uid:
            raise UnknownEntity(f'kind="{kind}" requires uid=')
        self._activate()
        kn = self._knowledge()
        versions = self._versions()
        tehsils = self._tehsils_for_query(kind, state, district, tehsil=tehsil, uid=uid, fetch=fetch)
        if kind in ('district', 'tehsil', 'mws'):
            recs, vill, cl, meta = self._score_mws(state, district, tehsils, fetch=fetch)
        if kind == 'mws':
            r = self._find_mws(recs, uid, state, district)
            mix_before = diff = None
            if answers:
                r, mix_before, diff = self._apply_answers(r, answers, meta.get('pools') or atlas_mws_pools() or {})
            from .present import _villages
            vrows = _villages(r['uid'], vill, cl, district)
            r = dict(r)
            r['n_villages'] = r.get('n_villages') if r.get('n_villages') is not None else len(vrows)
            res = present_mws(r, kn['G'], kn['T'], kn['S'], kn['SC'], kn['Q'], kn['IV'], versions,
                              answers=answers, mix_before=mix_before, diff=diff, detail=detail,
                              A=kn['A'], C=kn['C'], CC=kn.get('CC'), villages=vrows)
            if include == 'waterbody':
                # the waterbodies whose home is this MWS, as in the waterbody atlas's MWS panel
                from seft.wb.score import load_knowledge
                bodies = self._score_wb(state, district, tehsils, fetch=fetch)
                mine = [b for b in bodies if str(b.get('home_mws')) == str(r['uid'])]
                res.waterbodies = {'n_waterbodies': len(mine),
                                   'note': self._wb_unit_note(bodies, load_knowledge(), state, district, uid=r['uid'])}
            return res
        if kind in ('district', 'tehsil'):
            wb = None
            try:
                wb = self._wb_section(state, district, tehsils, recs, fetch, include,
                                      tehsil=tehsil if kind == 'tehsil' else None)
            except CacheMiss:
                wb = None
            return rollup(recs, kn['G'], kn['T'], kn['SC'], kn['IV'], versions,
                          kind, state, district, tehsil=tehsil if kind == 'tehsil' else None,
                          waterbodies=wb, A=kn['A'], C=kn['C'])
        self._score_wb(state, district, tehsils, fetch=fetch)
        # uid is unique in the district; tehsil= is only the fetch grain. Tehsil layers overlap, so a waterbody
        # fetched under Basantrai may be assigned to Pathargama (the boundary that holds its centre).
        b = self._find_wb(self._district_wb(state, district), uid, state, district)
        from seft.wb.assess import assess
        from seft.wb.score import load_knowledge
        K = load_knowledge()
        pools = atlas_wb_pools() or {}
        R = assess(b, answers or {}, K, pools, K['types'])
        b = dict(b)
        b['type'] = R['type']
        b['type_data'] = R['type_data']
        b['rules'] = R['rules']
        recs, _, _, _ = self._score_mws(state, district, tehsils, fetch=fetch)
        home = None
        if b.get('home_mws'):
            try:
                home = self._find_mws(recs, b['home_mws'], state, district)
            except UnknownEntity:
                try:
                    home = self._find_mws(self._district_mws(state, district)[0], b['home_mws'], state, district)
                except (UnknownEntity, CacheMiss):
                    home = None
        return present_waterbody(b, K, home, versions, answers=answers, detail=detail,
                                 A=kn['A'], C=kn['C'], CC=kn.get('CC'), works=self._works(district, fetch=fetch).get(str(b.get('wb_id'))))

    def data(self, kind, *, state, district, tehsil=None, id=None, uid=None, answers=None,
             fetch=True, recompute=False, detail=False):
        """JSON dump of one entity's scoring columns: variables.json ids, computed extras, ctx_* and share_*.

        kind is 'mws' or 'waterbody' ('wb'). Pass id= (uid= is the same as analyse). Same locate/fetch as analyse.
        detail=False (default) is that scalar dump. detail=True also returns annual and seasonal series,
        dataset namespaces, and leftover record fields."""
        self._recompute, self._fresh = bool(recompute), set()
        try:
            return self._data(kind, state=state, district=district, tehsil=tehsil, id=id, uid=uid,
                              answers=answers, fetch=fetch, detail=detail)
        finally:
            self._recompute, self._fresh = False, set()

    def _data(self, kind, *, state, district, tehsil=None, id=None, uid=None, answers=None, fetch=True,
              detail=False):
        kind = _KIND_ALIAS.get(kind, kind)
        if kind not in DATA_KINDS:
            raise UnknownEntity(f'data kind must be one of {DATA_KINDS} (or "wb"), not {kind!r}')
        if not state or not district:
            raise UnknownEntity('data requires state= and district=')
        eid = uid if uid is not None else id
        if eid is None:
            raise UnknownEntity(f'kind="{kind}" requires id= (or uid=)')
        if id is not None and uid is not None and str(id) != str(uid):
            raise UnknownEntity('id= and uid= disagree')
        self._activate()
        kn = self._knowledge()
        versions = self._versions()
        tehsils = self._tehsils_for_query(kind, state, district, tehsil=tehsil, uid=eid, fetch=fetch)
        if kind == 'mws':
            recs, _, _, meta = self._score_mws(state, district, tehsils, fetch=fetch)
            r = self._find_mws(recs, eid, state, district)
            if answers:
                r, _, _ = self._apply_answers(r, answers, meta.get('pools') or atlas_mws_pools() or {})
            return dump_mws(r, kn['V'], kn['A'], kn['C'], versions, detail=detail)
        self._score_wb(state, district, tehsils, fetch=fetch)
        b = self._find_wb(self._district_wb(state, district), eid, state, district)
        from seft.wb.score import load_knowledge
        K = load_knowledge()
        if answers:
            from seft.wb.assess import assess
            R = assess(b, answers, K, atlas_wb_pools() or {}, K['types'])
            b = dict(b)
            b['type'] = R['type']
            b['type_data'] = R['type_data']
        return dump_waterbody(b, K, versions, detail=detail)

    # ------------------------------------------------------------------ flat tables across places
    def places(self, as_='rows'):
        """Every cached tehsil: rows {state, district, tehsil, mws, waterbody} (mws/waterbody: data cached).
        as_: 'rows' (default), 'arrow', 'polars' or 'pandas'."""
        from . import tables as TB
        rows = TB.cached_places(self)
        if as_ == 'rows':
            return rows
        return TB.convert(TB.to_arrow(rows, {}), self._check_format(as_))

    def table(self, kind='mws', places=None, *, grain='entity', conditions=False, columns=None, fetch=False,
              as_='arrow'):
        """One flat table of micro-watersheds (kind='mws') or waterbodies (kind='waterbody') across places.

        places: None (every cached place), or one or a list of: a district, tehsil or state name; (state, district);
          (state, district, tehsil). Names are matched to the cache (Session.places()); a miss raises CacheMiss
          naming the closest cached places.
        grain: 'entity' (one row per MWS or waterbody, the data() columns), 'year' (one row per entity and
          agricultural year, every yearly series as a number column named as in SEFT expressions, e.g.
          hydro.precipitation), 'season' (MWS only: one row per MWS, year and season, hseas.* and swb.area).
          Every grain carries state, district, tehsil, tehsils, ctx_* and share_*.
        conditions=True adds the SEFT outcome of every condition: <id>__holds, __status, __intensity (and for
          MWS __severity, __posterior), plus signals_on (list of {id, kind, grade}).
        columns: keep only these (plus the key columns); unknown names raise UnknownColumn with the nearest names.
        fetch=True fetches an exact (state, district[, tehsil]) that is not cached yet.
        as_: 'arrow' (pyarrow.Table, default), 'polars', 'pandas' or 'rows' (list of dicts).
        A micro-watershed that crosses tehsils is one row per district: tehsil is its main tehsil, tehsils all of
        them, and asking for a tehsil matches on tehsils. Table metadata (arrow) carries kind, grain, the year
        convention and the library and knowledge versions."""
        from . import tables as TB
        as_ = self._check_format(as_)
        tbl = self._table(kind, places, grain, conditions, fetch)
        if columns:
            tbl = TB.select_columns(tbl, list(columns), {'wb': 'waterbody'}.get(kind, kind), grain)
        return TB.convert(tbl, as_)

    def schema(self, kind='mws', grain='entity', places=None, *, conditions=False):
        """The columns of table(kind, places, grain=grain, conditions=conditions), one dict each:
        {name, dtype, unit, label, description, group, values (categories present), expr, source}.
        Built from variables.json, contexts.json, archetypes.json and the table itself."""
        from . import tables as TB
        kind = {'wb': 'waterbody'}.get(kind, kind)
        tbl = self._table(kind, places, grain, conditions, False)
        return TB.schema_rows(self, kind, grain, tbl)

    def _table(self, kind, places, grain, conditions, fetch):
        from . import tables as TB
        self._activate()
        versions = self._versions()
        meta = {'kind': {'wb': 'waterbody'}.get(kind, kind), 'grain': grain, 'year_note': TB.YEAR_NOTE,
                'library_version': versions['library'], 'knowledge_version': versions['knowledge']}
        return TB.build_table(self, kind, places, grain, conditions, fetch, {k: str(v) for k, v in meta.items()})

    @staticmethod
    def _check_format(as_):
        from .tables import FORMATS
        if as_ not in FORMATS:
            raise ValueError(f'as_ must be one of {FORMATS}, not {as_!r}')
        return as_

    def crude_projection(self, works, settlements=None, *, existing=None, state=None, district=None, horizon=None, weights=None, fetch=True):
        """Impact projection of Commons Connect works (ex-ante): recharge, drought-protected area, households,
        income and plantation carbon per work and year, village totals, the runoff-cap check per micro-watershed
        and the caste-based equity index. See seft/impact/projection.py for the work and settlement fields and
        knowledge/impact/projection.json for every rule and constant.

        works: list of dicts, one per form submission (work_type, dimensions in feet, lat, lon, year, ...).
        settlements: list of dicts from the settlement form (name, lat, lon, household counts by caste, landless).
        state=, district= apply to works that do not carry their own. Each work's location is placed in the MWS of
        the cache that holds it (its landscape context); a maintenance work also takes the area of the CoRE Stack
        waterbody whose bounds hold it, unless wb_area_ha is given. horizon: years (default from the knowledge);
        weights: equity priority weights, e.g. {'sc': 1.5, 'st': 1.5}. existing: works already built (same fields); with
        settlements, the equity index is also reported for them alone and for existing plus planned works."""
        from seft.impact.projection import Projector, knowledge, _num, acz_of
        from .predict import Predictor
        self._activate()
        P = Projector(knowledge())
        contexts, mws_cache, wb_cache, out_works = {}, {}, {}, []
        keep = ('precip_mean', 'runoff_ratio', 'ctx_aquifer', 'ctx_terrain', 'area_ha', 'swb_frac', 'f_forest', 'f_shrub', 'f_barren', 'fire_per_100km2',
                'ccd_high_share', 'ch_short_share', 'ch_medium_share', 'ch_tall_share')
        n_plan = len(works)
        for i, w in enumerate(list(works) + list(existing or [])):
            w = dict(w); w.setdefault('id', str(i + 1) if i < n_plan else f'E{i - n_plan + 1}')
            st, di = w.get('state') or state, w.get('district') or district
            lat, lon = _num(w.get('lat')), _num(w.get('lon'))
            if st and di and (w.get('mws') or w.get('mws_uid')) and (lat is None or lon is None):
                uid = str(w.get('mws') or w.get('mws_uid'))     # the atlas scoring tab places works by micro-watershed
                try:
                    if uid not in mws_cache:
                        d = self.data('mws', state=st, district=di, uid=uid, fetch=fetch)
                        mws_cache[uid] = dict({k: d.get(k) for k in keep}, uid=uid, acz=acz_of(P.K, st, di))
                    contexts[str(w['id'])] = mws_cache[uid]
                except Exception as e:
                    w.setdefault('_context_error', str(e))
            elif st and di and lat is not None and lon is not None:
                try:
                    uid, teh = Predictor(self)._mws_at(st, di, lat, lon)
                    if uid not in mws_cache:
                        d = self.data('mws', state=st, district=di, uid=uid, fetch=fetch)
                        mws_cache[uid] = dict({k: d.get(k) for k in keep}, uid=uid, tehsil=teh, acz=acz_of(P.K, st, di))
                    contexts[str(w['id'])] = mws_cache[uid]
                    if (w.get('repairs') or w.get('maintenance')) and _num(w.get('wb_area_ha')) is None:
                        key = (st, di, teh)
                        if key not in wb_cache:
                            from seft.util import gs_slug
                            ts = [t for t in self._tehsils(st, di) if gs_slug(t) == teh or t.lower().replace(' ', '_') == teh] \
                                or (self._cached_tehsils(st, di, 'waterbody') or [])
                            wb_cache[key] = [(b.get('bbox'), b) for b in self._score_wb(st, di, ts, fetch=fetch) if b.get('bbox')]
                        hits = [b for bb, b in wb_cache[key] if bb[0] <= lon <= bb[2] and bb[1] <= lat <= bb[3]]
                        if hits:
                            b = min(hits, key=lambda b: b.get('area_ha') or 0)
                            w['wb_area_ha'] = float(b.get('area_ha') or 0); w['wb_uid'] = str(b.get('wb_id'))
                except Exception as e:
                    w.setdefault('_context_error', str(e))
            out_works.append(w)
        # a fisheries demand not linked to a pond: the nearest CoRE Stack pond of a public kind in its micro-watershed
        fish_types = set(P.K['livelihood'].get('fish_pond_types') or [])
        for w in out_works:
            if 'fish' not in str(w.get('work_type') or w.get('type') or '').lower() or _num(w.get('wb_area_ha')) is not None: continue
            ctx = contexts.get(str(w['id'])); st, di = w.get('state') or state, w.get('district') or district
            if not ctx or not st or not di: continue
            try:
                key = ('fish', st, di)
                if key not in wb_cache:
                    ts = self._cached_tehsils(st, di, 'waterbody') or []
                    wb_cache[key] = [b for b in self._score_wb(st, di, ts, fetch=fetch) if b.get('type') in fish_types and (b.get('area_ha') or 0) > 0]
                cand = [b for b in wb_cache[key] if b.get('mws') == ctx['uid'] or ctx['uid'] in (b.get('mws_uids') or [])]
                if not cand: continue
                lat, lon = _num(w.get('lat')), _num(w.get('lon'))
                if lat is not None and lon is not None and all(b.get('centroid') for b in cand):
                    b = min(cand, key=lambda b: (b['centroid'][0] - lon) ** 2 + (b['centroid'][1] - lat) ** 2); how = 'nearest'
                else:
                    b = max(cand, key=lambda b: b.get('area_ha') or 0); how = 'largest'
                w.update(wb_area_ha=float(b['area_ha']), wb_uid=str(b.get('wb_id')), wb_kr=b.get('kr'), wb_krz=b.get('krz'),
                         wb_pick=f"{how} {str(b.get('type')).replace('_', ' ')} in the micro-watershed (CoRE Stack waterbody {b.get('wb_id')}), assumed")
            except Exception as e:
                w.setdefault('_context_error', str(e))
        ex_works = out_works[n_plan:]; out_works = out_works[:n_plan]
        res = P.project(out_works, settlements, contexts, horizon, weights, existing=ex_works or None)
        for w, r in zip(out_works, res['works']):
            if w.get('wb_uid'): r['wb_uid'] = w['wb_uid']
            if w.get('_context_error'): r['flags'].append('location not resolved: ' + w['_context_error'])
        res['library_version'] = self.library_version; res['knowledge_version_pack'] = self.knowledge_version
        return res

    def fieldsheet(self, kind, *, state, district, tehsil=None, uid=None, out=None, answers=None, fetch=True,
                   optional=False, community=True, atlas_url=None, extra=None):
        """A4 PDF field sheet of one micro-watershed, waterbody or village: what the atlas shows, with the
        validation questions beside each part (tick boxes and note lines). Writes out (default
        fieldsheet_<kind>_<district>_<uid>.pdf) and returns {'path', 'pages', 'questions', 'left_out', 'bytes'}.
        optional=True also prints the lower-priority questions. community=True (default) adds the must-ask community
        questions that fit without adding a page ('community' in the result says how many). Needs reportlab and
        matplotlib. atlas_url: the atlas deployment the QR code opens, e.g.
        https://act4d.iitd.ac.in/seft/web/index.html (default: SEFT_ATLAS_URL, else the published claude.ai atlas).
        extra: custom fields printed in a box under the facts (a dict, a list of [label, value], or JSON text)."""
        from .field_sheet import fieldsheet as _fs
        return _fs(self, kind, state=state, district=district, tehsil=tehsil, uid=uid, out=out, answers=answers,
                   fetch=fetch, optional=optional, community=community, atlas_url=atlas_url, extra=extra)

    def report(self, kind, *, state, district, tehsil=None, uid=None, persona='facilitator',
               answers=None, fetch=True, include=None, detail=None, embed_maps=False, map_timeout=30, recompute=False):
        """Briefing HTML/JSON for one MWS or waterbody. Calls analyse; does not change its contract.

        persona: facilitator, expert or officer (knowledge/report/personas.json). embed_maps=True fetches every
        map image from GeoServer once and puts it in the page as a data URI, so the HTML shows its maps offline,
        when e-mailed and in viewers that block outside images; run it where geoserver.core-stack.org:8443 is
        reachable (images that fail keep their live link)."""
        if kind not in REPORT_KINDS:
            raise UnknownEntity(f'report kind must be one of {REPORT_KINDS}, not {kind!r}')
        if recompute:
            self.recompute(state, district)
        return build_report(self, kind, state=state, district=district, tehsil=tehsil, uid=uid,
                            persona=persona, answers=answers, fetch=fetch, include=include, detail=detail,
                            embed_maps=embed_maps, map_timeout=map_timeout)


    # ------------------------------------------------------------------ waterbody impact
    def predict_impact(self, intervention, *, state, district, type=None, waterbody=None, mws=None, lat=None, lon=None,
                       tehsil=None, area_ha=None, zoi_area_ha=None, catchment_ha=None, stream_order=None, lined=None,
                       volume_m3=None, fetch=True, k=10):
        """Predicted impact of a new pond or tank (intervention='new_pond') or of desilting (intervention='desilting').

        new_pond: where (waterbody= an existing one, or mws=, or lat= and lon=), type= (farm_pond, headwater_pond,
        onstream_tank, village_pond; default farm_pond or the waterbody's type),
        area_ha=, and if known zoi_area_ha=, catchment_ha=, stream_order=, lined= (farm ponds: True, False or None).
        desilting: waterbody= and volume_m3=. Returns the predicted effect, the group of assessed structures it falls in
        with their range, the most similar assessed structures and the model's notes (see core_seft/predict.py)."""
        from .predict import Predictor
        return Predictor(self).predict(intervention, state=state, district=district, type=type, waterbody=waterbody, mws=mws,
                                       lat=lat, lon=lon, tehsil=tehsil, area_ha=area_ha, zoi_area_ha=zoi_area_ha,
                                       catchment_ha=catchment_ha, stream_order=stream_order, lined=lined, volume_m3=volume_m3,
                                       fetch=fetch, k=k)

    def site_suitability(self, values=None, *, structures=None, state=None, district=None, waterbody=None, mws=None,
                         lat=None, lon=None, tehsil=None, predict=True, area_ha=None, fetch=True):
        """Which structures suit a site, from the suitability rules in knowledge/interventions.json.

        values: {slope_pct, stream_order, catchment_ha, drainage_distance_m, land_use, soil_group}; with waterbody=
        its stream order and catchment fill the missing ones. With a location (state, district and waterbody=, mws=
        or lat=/lon=) and predict=True, structures the impact model covers (farm ponds, check dams and community
        ponds) also get predict_impact for that site."""
        from .predict import suitability, Predictor, STRUCTURE_TYPES
        from seft.util import load_json
        self._activate()
        values = dict(values or {})
        if waterbody is not None:
            b, _ = Predictor(self)._wb(state, district, waterbody, tehsil, fetch)
            values.setdefault('stream_order', b.get('stream_order')); values.setdefault('catchment_ha', b.get('catchment_ha'))
        I = load_json(self.knowledge_dir / 'interventions.json')
        res = suitability(I, values, structures)
        if predict and state and district and (waterbody is not None or mws is not None or (lat is not None and lon is not None)):
            for r in res:
                t = STRUCTURE_TYPES.get(r['structure'])
                if not t or r['verdict'] == 'not suitable': continue
                try:
                    r['impact'] = self.predict_impact('new_pond', state=state, district=district, type=t, mws=mws,
                                                      waterbody=None, lat=lat, lon=lon, tehsil=tehsil, area_ha=area_ha,
                                                      catchment_ha=values.get('catchment_ha'), stream_order=values.get('stream_order'),
                                                      fetch=fetch, k=5) if (mws is not None or lat is not None) else \
                                  self.predict_impact('new_pond', state=state, district=district, type=t, waterbody=waterbody,
                                                      tehsil=tehsil, area_ha=area_ha, fetch=fetch, k=5)
                except Exception as e:
                    r['impact'] = {'error': str(e)}
        from .predict import note_suitability, structure_note, SuitabilityResult
        for r in res:
            r['note'] = structure_note(r)
        return SuitabilityResult(res, note_suitability(res))

    def fetch_registries(self, force=False, ref=None, repo=None):
        """Download the intervention registries (recorded works linked to waterbody ids) from the repository on
        GitHub into <data_dir>/registries/: only files missing or changed since the last download, all with
        force=True. ref: branch, tag or commit (default main). Returns {file: 'downloaded'|'unchanged'}."""
        from . import registries as RG
        self._activate()
        out = RG.fetch(Path(self.data_dir) / 'registries', repo=repo or RG.REPO, ref=ref or RG.REF, force=force,
                       log=self.log)
        self._reg_checked = True
        return out

    def _registries(self, fetch=False):
        """Registries from <data_dir>/registries and the repository's data/registries (same id: data_dir wins).
        fetch=True: when neither folder has one, download them from GitHub once in this session (fetch_registries)."""
        if fetch and not getattr(self, '_reg_checked', False):
            self._reg_checked = True
            have = any(d.is_dir() and any(d.glob('*.json')) for d in (ROOT / 'data' / 'registries', Path(self.data_dir) / 'registries'))
            if not have:
                try:
                    self.fetch_registries()
                except Exception as e:      # offline, rate-limited: recorded works stay unknown, nothing else fails
                    self.log(f'intervention registries not downloaded ({type(e).__name__}: {e}); '
                             'call Session.fetch_registries() or copy data/registries/*.json into ' + str(Path(self.data_dir) / 'registries'))
        out = {}
        for d in (ROOT / 'data' / 'registries', Path(self.data_dir) / 'registries'):
            if d.is_dir():
                for p in sorted(d.glob('*.json')):
                    doc = load_json(p); out[doc['registry']['id']] = doc
        return list(out.values())

    def _impact_registered(self, district, ids=None):
        """{wb_id: [works]} of the registries' records linked to waterbodies of this district (ids: limit to these)."""
        import collections
        from seft.util import slug
        reg = collections.defaultdict(list)
        for doc in self._registries():
            for r in doc['interventions']:
                w = r.get('waterbody') or {}
                if w.get('wb_id') is None or not r.get('year') or slug(w.get('district') or '') != slug(district):
                    continue
                if ids is not None and str(w['wb_id']) not in ids:
                    continue
                reg[str(w['wb_id'])].append({'year': r['year'], 'volume_m3': r.get('volume_m3'), 'ids': [r['id']],
                                             'quality_flags': r.get('quality_flags') or []})
        return reg

    def _impact_estimator(self, state, district):
        """(pool, estimator) over every cached waterbody of the district: the controls of the impact estimates.
        Built only when estimates are computed, not when saved ones are read."""
        key = ('pool', state, district)
        if key not in self._imp:
            from seft.impact import registry as REG
            from seft.impact.pool import Pool, pool_years, mws_years
            from seft.impact.estimate import Estimator
            from seft.impact.run import type_labels, treated_map
            S = REG.settings(); _, scope = type_labels()
            B = self._district_wb(state, district)
            ms = {}
            for t in self._cached_tehsils(state, district, 'waterbody'):
                ms.update(mws_years(state, district, t))
            pool = Pool(B, pool_years(B), scope, None, ms)
            self._imp[key] = (pool, Estimator(pool, S, treated_map(self._registries(), pool)))
        return self._imp[key]

    def _impact_records(self, state, district, wb, xs, screened):
        from seft.impact import registry as REG
        from seft.impact.pool import CTX_KEYS
        from seft.impact.run import assess_waterbody, type_labels
        S = REG.settings(); labels, _ = type_labels()
        pool, E = self._impact_estimator(state, district)
        i = pool.index[wb]
        info = self._wb_info(pool.bodies[i])
        ctx = {c: (pool.ctx[i] or {}).get(c) for c in CTX_KEYS}
        return [{**info, 'ctx': ctx, **rec} for rec in assess_waterbody(E, i, xs, S, labels, screened=screened)]

    @staticmethod
    def _wb_info(b):
        c = b.get('centroid') or [None, None]
        return {'wb_id': str(b['wb_id']), 'state': b.get('state'), 'district': b.get('district'), 'tehsil': b.get('tehsil'),
                'mws': b.get('home_mws'), 'type': b.get('type'), 'area': round(float(b.get('area_ha') or 0.0), 2),
                'xy': [round(float(x), 5) if x is not None else None for x in c]}

    def _district_impact(self, state, district, compute=True):
        """Estimates for every registered work in the district (saved in data_dir/computed): the group means and
        unit averages draw on them. A district with no registered works needs no estimation at all."""
        tehs = self._cached_tehsils(state, district, 'waterbody')
        if not tehs:
            raise CacheMiss(f'no waterbody layers cached for {state}/{district}')
        def fn():
            reg = self._impact_registered(district)
            if not reg:
                return []
            ids = {str(b['wb_id']) for b in self._district_wb(state, district)}
            return [r for k, xs in sorted(reg.items()) if k in ids for r in self._impact_records(state, district, k, xs, True)]
        return self._load_or_compute(self._imp, state, district, 'impact', tehs, fn, compute)

    def _impact(self, state, district, tehsil=None, uid=None, intervention=None, fetch=True):
        """Impact of an intervention on a waterbody (uid), or averages over the registered works of a district or
        tehsil. Controls come from every cached tehsil of the district."""
        from seft.impact import registry as REG
        from seft.impact.run import note_env, type_labels, unit_stats, pick_group, usable
        from seft.impact.notes import render, rules as note_rules
        S = REG.settings(); R = note_rules(); labels, _ = type_labels()
        if uid is not None:
            tehs = self._tehsils_for_query('waterbody', state, district, tehsil=tehsil, uid=uid, fetch=fetch)
            self._score_wb(state, district, tehs, fetch=fetch)
        elif tehsil:
            self._ensure(state, district, [tehsil], fetch=fetch, layers=True)
        elif not self._cached_tehsils(state, district, 'waterbody'):
            self._ensure(state, district, self._tehsils(state, district), fetch=fetch, layers=True)
        regs = self._registries(fetch=fetch)
        screened = any(any((r.get('location') or {}).get('district') == district for r in d['interventions']) for d in regs)
        versions = self._versions()
        allrecs = self._district_impact(state, district)
        ok = [r for r in allrecs if usable(r)]
        if uid is None:
            unit = f'{tehsil} tehsil' if tehsil else f'{district} district'
            sel = [r for r in ok if not tehsil or r['tehsil'] == tehsil]
            return {'kind': 'waterbody-impact', 'unit': unit, 'state': state, 'district': district, 'tehsil': tehsil,
                    'average': unit_stats(sel, S, unit, R), 'records': [r for r in allrecs if not tehsil or r['tehsil'] == tehsil],
                    'registries': [d['registry']['id'] for d in regs], 'versions': versions}
        k = str(uid)
        body = self._find_wb(self._district_wb(state, district), uid, state, district)
        keys = {k, str(body.get('wb_id'))} | {str(x) for x in (body.get('fragment_ids') or [])}
        reg = self._impact_registered(district, keys)
        source, xs, scr = None, None, screened
        if intervention:
            iv = dict(intervention)
            if not iv.get('year'): raise UnknownEntity('intervention needs a year (hydrological year, e.g. 2023 for 2023-24)')
            xs = [{'year': int(iv['year']), 'volume_m3': iv.get('volume_m3'), 'ids': ['supplied'], 'quality_flags': []}]
            source = 'supplied'
            rid = next((x for x in keys if x in reg), None)
            if rid:
                same = sorted({x['year'] for x in reg[rid]}) == [int(iv['year'])]
                source = 'supplied (matches the registry)' if same else 'supplied (the registry lists other works on this waterbody)'
        else:
            rid = next((x for x in keys if x in reg), None)
            if rid:
                xs, source = reg[rid], 'registry'
        if not xs:
            return {'kind': 'waterbody-impact', 'waterbody': self._wb_info(body), 'records': [], 'source': None,
                    'message': 'No intervention is known for this waterbody. Pass intervention={"type": "desilting", "year": 2023, "volume_m3": ...}.',
                    'versions': versions}
        if source == 'registry':
            recs = [dict(r) for r in allrecs if str(r['wb_id']) in keys]     # estimated with the district, saved
        else:
            recs = self._impact_records(state, district, str(body['wb_id']), xs, scr)
        cache = {}
        for r in recs:
            g = pick_group(r, ok, S, labels, cache)   # district and type; else rainfall regime and type (works cached here)
            r['note'] = render('waterbody', note_env(r, r, S, labels, g), R)
            r['group'] = g
        return {'kind': 'waterbody-impact', 'waterbody': self._wb_info(body), 'records': recs, 'source': source,
                'screened': scr, 'registries': [d['registry']['id'] for d in regs], 'versions': versions}
