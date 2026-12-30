"""Command line entry point. Run from the repository root.

    python -m seft.cli add --state Maharashtra --district Yavatmal --tehsils "Darwha,Pusad" [--role coverage]
                                       # add a district (and tehsils) to config/locations.json; --role pools,
                                       # groundtruth or coverage (default) says what it is for
    python -m seft.cli fetch           # API data + GeoServer geometry for every location (needs CORE_STACK_API_KEY)
    python -m seft.cli audit           # which datasets are missing or incomplete
    python -m seft.cli validate        # check the knowledge JSONs after editing
    python -m seft.cli refresh-knowledge   # put edited text-only knowledge (interventions, notes) into the atlas
    python -m seft.cli cc-build --forms <folder>   # Commons Connect ODK templates -> knowledge/commons_connect.json
    python -m seft.cli rules-xlsx --v1 FILE.xlsx   # site rules -> suitability-rules workbook in data/computed/
    python -m seft.cli priority [--district pune]  # must-ask scores of the community questions -> data/computed/priority
    python -m seft.cli run             # indicators, systems, stresses, schemes -> data/computed (saved results, atlas)
    python -m seft.cli all             # fetch, validate and run in one go
    python -m seft.cli examples        # build every atlas from the example tehsils kept in git (no API key)
    python -m seft.cli atlas           # serve the repository and open the atlas page (web/index.html)
    python -m seft.cli groundtruth --truth FILE
                                       # fetch ground-truth tehsils, score atlas and sheet rules, write
                                       # confusion matrices to docs/results/groundtruth/
    python -m seft.cli fieldsheet --kind mws --state Jharkhand --district Godda --uid 12_333040 [--out F.pdf]
                                       # A4 PDF of one MWS / waterbody / village with its validation questions

Waterbody atlas (same operations, on config/waterbody/locations.json):
    python -m seft.cli wb-add --state ... --district ... --tehsils "..."
    python -m seft.cli wb-fetch        # API data (as fetch) + GeoServer waterbody layers (or --source api)
    python -m seft.cli wb-audit        # missing layers and datasets
    python -m seft.cli wb-validate     # check knowledge/waterbody/*.json
    python -m seft.cli wb-run          # -> data/computed (saved waterbodies, atlas/waterbody)
    python -m seft.cli wb-all          # wb-fetch, wb-validate and wb-run
    python -m seft.cli wb-census       # compare with the Water Body Census fields -> docs/results/census/
    python -m seft.cli wb-assess --answers community_answers.json   # re-assess with answers saved from the page

Waterbody impact (config/impact/locations.json, registries in data/registries/):
    python -m seft.cli impact-build-registry --id atecf_desilting --layers swb_layers.csv [--zoi zoi_layers.csv]
                                       # GeoServer layers of intervened waterbodies -> data/registries/<id>.json,
                                       # tehsils added to the waterbody and impact locations (--role, --scope)
    python -m seft.cli impact-link     # link registry records to atlas waterbodies (after wb-fetch)
    python -m seft.cli impact-run      # effects, verdicts, averages -> data/computed/impact and the atlas
    python -m seft.cli impact-validate # check knowledge/impact, config/impact and the registries
    python -m seft.cli impact-farmpond [--data-root DIR]
                                       # new farm ponds (first wet 2019-2023) in every waterbody tehsil: effect on
                                       # cropping in their zone of influence, lined/unlined class, older structures
                                       # -> data/computed/impact/farmpond and the atlas (fp.json, fp_<district>.json),
                                       # and the prediction model core_seft/models/farmpond.json.gz
    python -m seft.cli impact-model    # desilting prediction model from the atlas's desilting bundles
                                       # -> core_seft/models/desilting.json.gz (run after impact-run)

    python -m seft.cli store-migrate [--examples]   # JSON cache -> GeoParquet under data/store/
    python -m seft.cli store-verify [--examples]    # JsonStore vs ParquetStore documents
    python -m seft.cli store-info                   # parquet sizes by entity and table

Common options: --locations FILE (default config/locations.json); --examples (only the tehsils of
config/examples.json, on fetch, audit, run, all and the wb- and impact- data commands); --store json|parquet
(raw cache backend, default parquet). For run and wb-run: --answers FILE
(community answers saved from the atlas), --merge (keep districts already in the atlas that this run does not
cover), --update-pools (recompute the percentile pools over the 'pools' districts; otherwise the published
pools in knowledge/pools.json are used).

Location roles (each district in a locations file has 'roles'):
    pools        the sample for the percentile pools (the eight original districts)
    groundtruth  compared with labels: config/groundtruth/locations.json (final_ground_truth.json) for watersheds,
                 the Water Body Census fields (wb-census) for waterbodies
    coverage     extra districts, fetched for the atlas or cached on demand, scored with the published pools
"""
import argparse, sys
from argparse import Namespace
from pathlib import Path
from .util import ROOT, load_json, dump_json, raw_dir, iter_locations, load_locations

DEFAULT_LOC = str(ROOT / 'config' / 'locations.json')
WB_LOC = str(ROOT / 'config' / 'waterbody' / 'locations.json')

def _roles(a):
    from .util import ROLES
    roles = [r.strip() for r in (a.role or 'coverage').split(',') if r.strip()]
    bad = [r for r in roles if r not in ROLES]
    if bad: raise SystemExit(f"Unknown role(s) {', '.join(bad)}; use {', '.join(ROLES)} (comma-separated for several).")
    return roles

def cmd_impact_build(a):
    from .impact.registry import build
    if a.role not in ('reference', 'test', 'coverage'): raise SystemExit('--role is reference, test or coverage')
    build(a.id, a.layers, a.zoi, name=a.name, role=a.role, scope=a.scope, refresh_locations=a.refresh_locations,
          add_locations=not a.no_locations)

def cmd_impact_link(a):
    from .impact import registry as R
    from .util import sync_dependencies
    sync_dependencies('impact'); sync_dependencies('waterbody')
    paths = [R.REG_DIR / f'{x}.json' for x in a.registry.split(',')] if a.registry else None
    for doc in R.load_all(paths):
        R.link(doc); R.save(doc, R.REG_DIR / f"{doc['registry']['id']}.json")

def cmd_impact_run(a):
    from .impact.run import main as imain
    from .util import sync_dependencies
    sync_dependencies('impact'); sync_dependencies('waterbody')
    if a.finalize_only:
        from .impact.run import finalize_only
        finalize_only(web=not a.no_web); return
    imain(a.registry.split(',') if a.registry else None, link=not a.no_link, web=not a.no_web)

def cmd_impact_farmpond(a):
    from .impact.farmpond import main as fmain
    from .util import set_data_root
    if a.data_root: set_data_root(a.data_root)
    if a.update_model and a.examples: raise SystemExit('--update-model fits on the pools sample: not with --examples.')
    fmain(web=not a.no_web, update_model=a.update_model)

def cmd_impact_model(a):
    from .impact.model import build_desilting_model, save
    from .util import slug
    from .util import atlas_dir
    from .impact.run import TRAIN_ROLES
    from .store.presence import has_waterbodies
    icfg = load_json(ROOT / 'config' / 'impact' / 'locations.json')
    tr = [d for d in icfg['districts'] if set(d.get('roles') or []) & set(TRAIN_ROLES)]
    have = {f.stem[4:] for f in (atlas_dir() / 'waterbody').glob('imp_*.json')}
    want = {slug(d['district']) for d in tr}
    uncached = [(d['district'], t) for d in tr for t in d['tehsils'] if not has_waterbodies(d['state'], d['district'], t)]
    if (want - have or uncached) and not a.partial:
        raise SystemExit(f'The model is fitted on the training districts (impact districts with the role reference or test). '
                         f'{len(want - have)} of {len(want)} have no impact bundle in data/computed/atlas/waterbody and {len(uncached)} of '
                         f'their tehsils have no cached waterbodies, so the model would rest on part of the sample and replace the '
                         f'published one. Run wb-fetch and impact-run for them first, or pass --partial.')
    from . import __version__ as v
    m = build_desilting_model(version=v, districts=want)
    if m: save(m, 'desilting')

def cmd_add(a):
    """add / wb-add: one district (--state, --district, --tehsils), or every district of a locations file (--from)."""
    if getattr(a, 'from_file', None):
        if a.state or a.district or a.tehsils:
            raise SystemExit('Give either --from FILE or --state, --district and --tehsils, not both.')
        src = load_json(Path(a.from_file))
        for e in src.get('districts', []):
            role = a.role or ','.join(r for r in (e.get('roles') or ['coverage']))
            _add_one(a, e['state'], e['district'], e['tehsils'], role)
        return
    if not (a.state and a.district):
        raise SystemExit('Give --state and --district (and --tehsils), or --from FILE.')
    tehsils = [t.strip() for t in (a.tehsils or '').split(',') if t.strip()]
    _add_one(a, a.state, a.district, tehsils, a.role)

def _add_one(a, state, district, tehsils, role):
    roles = _roles(Namespace(role=role))
    loc = a.locations
    if roles == ['groundtruth'] and a.cmd == 'add' and loc == DEFAULT_LOC:
        loc = str(ROOT / 'config' / 'groundtruth' / 'locations.json')   # watershed ground-truth tehsils live here
    p = Path(loc)
    cfg = load_json(p) if p.exists() else {'districts': []}
    if not tehsils:
        raise SystemExit('Give the tehsils with --tehsils "A,B,C", spelt exactly as the CoRE Stack API lists them '
                         '(get_active_locations).')
    d = next((x for x in cfg['districts'] if x['district'] == district and x['state'] == state), None)
    if d is None:
        d = {'state': state, 'district': district, 'tehsils': [], 'roles': []}; cfg['districts'].append(d)
    added = [t for t in tehsils if t not in d['tehsils']]
    d['tehsils'] += added
    old = d.get('roles') or []
    if roles == ['coverage'] and set(old) - {'coverage'}:
        # Coverage tehsils added to a pools or ground-truth district stay out of its sample: they are listed under
        # coverage_tehsils (as register_locations does), and the district keeps its roles.
        if added: d['coverage_tehsils'] = sorted(set(d.get('coverage_tehsils') or []) | set(added))
    else:
        new = set(old) | set(roles)
        if new - {'coverage'}: new.discard('coverage')     # a pools or ground-truth district is no longer only coverage
        d['roles'] = [r for r in ('pools', 'groundtruth', 'coverage') if r in new]
        if set(roles) - {'coverage'} and d.get('coverage_tehsils'):
            # tehsils named explicitly with a sample role join the sample
            d['coverage_tehsils'] = [t for t in d['coverage_tehsils'] if t not in tehsils]
            if not d['coverage_tehsils']: d.pop('coverage_tehsils')
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(__import__('json').dumps(cfg, indent=1, ensure_ascii=False) + '\n')
    cov = f" ({len(d.get('coverage_tehsils') or [])} as coverage outside the sample)" if d.get('coverage_tehsils') else ''
    print(f"{district}, {state}: added {len(added)} tehsil(s) to {p} ({len(d['tehsils'])} in total{cov}); roles: {', '.join(d['roles'])}")
    if a.cmd == 'wb-add' and Path(loc).resolve() == (ROOT / 'config' / 'waterbody' / 'locations.json').resolve():
        from .util import register_locations     # the waterbody atlas draws on the watershed atlas's MWS bundles
        register_locations('mws', {(state, district): d['tehsils']}, 'coverage', cascade=False, dependency=True)
    if 'pools' in d['roles'] and 'pools' not in old:
        run = 'wb-run' if a.cmd == 'wb-add' else 'run'
        print(f"This district is now part of the pools sample: after fetching, `python -m seft.cli {run} --update-pools` "
              f"recomputes the percentile pools (thresholds change for every district).")
    if len(d['tehsils']) < 4:
        print('Note: the pilot used districts with at least 4 populated tehsils; fewer tehsils give thinner district summaries.')

def cmd_fetch(a):
    from .fetch import fetch_all
    only = a.only.split(',') if a.only else None
    cfg = load_locations(a.locations)
    fetch_all(cfg, force=a.force, only=only)
    if not only or 'village_geometries' in only:
        # village outlines (get_village_geometries) for the Village Atlas and analyse/report kind='village';
        # cached per tehsil and skipped when present, like the datasets
        from .villages import fetch_all as fetch_village_outlines
        print('village outlines:')
        fetch_village_outlines(cfg, force=a.force)

def cmd_audit(a):
    from .audit import report
    report(load_locations(a.locations))

def cmd_validate(a):
    from .validate import validate
    return validate(Path(a.knowledge))

def cmd_run(a):
    cfg = load_locations(a.locations); kd = Path(a.knowledge)
    from .store.presence import has_mws
    missing = [(s, d, t) for s, d, t in iter_locations(cfg) if not has_mws(s, d, t)]
    if missing:
        names = ', '.join(f'{d}/{t}' for _, d, t in missing[:8]) + (' ...' if len(missing) > 8 else '')
        raise SystemExit(f'No cached data for {len(missing)} tehsil(s): {names}\n'
                         f'Run `python -m seft.cli fetch --locations {a.locations}` first.')
    from .pipeline import run
    from .export import write_web, _knowledge
    answers = load_json(a.answers) if a.answers else None
    if answers and 'answers' in answers: answers = answers['answers']
    from .util import with_role, pools_doc, write_pools, role_tehsils
    import datetime
    pub = pools_doc().get('mws')
    pool_d = {(d['state'], d['district']) for d in with_role(cfg, 'pools')['districts']}
    pool_t = role_tehsils(cfg, 'pools')          # coverage_tehsils of a pools district stay out of the sample
    if a.update_pools and getattr(a, 'examples', False):
        raise SystemExit('--update-pools needs every pools district; it cannot be used with --examples.')
    if a.update_pools or not pub:
        if not pool_d: raise SystemExit("No district in the locations file has the 'pools' role.")
        print(f"pooling the signal thresholds over the 'pools' districts: {', '.join(d for _, d in sorted(pool_d))}")
        recs, vill, cl, meta = run(cfg, kd, answers=answers, pool_filter=lambda r: (r['state'], r['district'], r['tehsil']) in pool_t)
        from .util import pool_provenance
        write_pools('mws', meta['pools'], {'districts': [d for _, d in sorted(pool_d)],
                    'n_mws': sum(1 for r in recs if (r['state'], r['district'], r['tehsil']) in pool_t),
                    'computed': f'{datetime.date.today()}, run --update-pools', **pool_provenance(pool_t, 'mws')})
        print('wrote the MWS pools to knowledge/pools.json (bump knowledge/manifest.json before releasing a pack)')
        if a.merge: print('Note: districts kept from the atlas by --merge were scored with the previous pools; '
                          'run them again (or run every district without --merge) so that all use the new pools.')
    else:
        print('scoring with the published pools (knowledge/pools.json); --update-pools to recompute them')
        recs, vill, cl, meta = run(cfg, kd, answers=answers, pools=pub)
    for r in recs: r['n_villages'] = len(cl[r['district']].get(r['uid'], []))
    _save_mws(cfg, recs, vill, cl, meta, kd, by='run' + (' (with answers: not saved)' if answers else ''), skip=bool(answers))
    if not a.no_web:
        import tempfile
        from .util import atlas_dir
        K = _knowledge(kd)
        with tempfile.TemporaryDirectory() as stage:
            write_web(recs, vill, cl, meta, K, cfg, stage)
            from .webdata import build
            build(stage, atlas_dir(), merge=a.merge)
        # Village Atlas bundles (v_<district>.json) from the same cache
        from .villages import write_web as write_village_web
        write_village_web(cfg, atlas_dir(), prune=not a.merge)

def _save_mws(cfg, recs, vill, cl, meta, kd, by='run', skip=False):
    """Save each district's scored MWS in data/computed (seft.computed), where wb-run and the library reuse them.
    Only districts whose locations match the cached tehsils are saved: results depend on the tehsils loaded."""
    if skip:
        return
    from . import computed as CP
    import collections
    by_d = collections.defaultdict(list)
    for r in recs: by_d[(r['state'], r['district'])].append(r)
    n = 0
    for d in cfg['districts']:
        key = (d['state'], d['district'])
        if sorted(CP.cached_tehsils(*key, 'mws', d['tehsils'])) != sorted(d['tehsils']):
            continue
        CP.write(*key, 'mws', d['tehsils'], [by_d.get(key, []), {d['district']: vill.get(d['district'])},
                                             {d['district']: cl.get(d['district'])}, meta], kd, by=by)
        n += 1
    print(f'saved the scored MWS of {n} district(s) in {CP.store_dir()}')

def cmd_examples(a):
    """Build every atlas from the example tehsils kept in git (config/examples.json): the watershed and village
    atlas (run), the waterbody atlas (wb-run), desilting impact (impact-run) and new farm ponds (impact-farmpond).
    Scores with the published pools; needs no API key. Replaces the atlas in data/computed/atlas."""
    from argparse import Namespace
    from .util import set_examples
    set_examples(True)
    print('== watersheds and villages (run --examples)')
    cmd_run(Namespace(locations=DEFAULT_LOC, knowledge=str(ROOT / 'knowledge'), answers=None,
                      merge=False, update_pools=False, no_web=False, examples=True))
    print('== waterbodies (wb-run --examples)')
    cmd_wb_run(Namespace(locations=WB_LOC, merge=False, no_web=False, update_pools=False))
    print('== desilting impact (impact-run --examples)')
    cmd_impact_run(Namespace(registry=None, no_link=False, no_web=False, finalize_only=False))
    print('== new farm ponds (impact-farmpond --examples)')
    cmd_impact_farmpond(Namespace(data_root=None, no_web=False, examples=True, update_model=False))
    print('done: python -m seft.cli atlas  (serves the repository and opens the atlas)')

def cmd_wb_fetch(a):
    from .util import sync_dependencies
    sync_dependencies('waterbody')                # the tehsils fetched here are also in the watershed locations
    src = getattr(a, 'source', 'layers') or 'layers'
    workers = getattr(a, 'workers', 4)
    if src == 'layers':
        from .wb.layers import fetch_all_layers
        fetch_all_layers(load_locations(a.locations), force=a.force)
    else:
        from .wb.api import fetch_all_api
        fetch_all_api(load_locations(a.locations), force=a.force, workers=workers)
    _bundle_check()

def _bundle_check():
    """Waterbody districts whose watershed bundle (atlas d_<district>.json) is missing: the atlas needs both."""
    from .util import slug, atlas_dir
    wcfg = load_locations(ROOT / 'config' / 'waterbody' / 'locations.json')
    miss = [d['district'] for d in wcfg['districts'] if not (atlas_dir() / f"d_{slug(d['district'])}.json").exists()]
    if miss:
        print(f"{len(miss)} waterbody district(s) have no watershed bundle yet ({', '.join(miss[:8])}{' ...' if len(miss) > 8 else ''}): "
              f"run `python -m seft.cli fetch` and `python -m seft.cli run --merge` so the atlas can show them.")

def cmd_wb_audit(a):
    if getattr(a, 'compare_sources', None):
        from .wb.audit import compare_sources
        compare_sources(*a.compare_sources)
        return
    from .wb.audit import report
    report(load_locations(a.locations))

def cmd_wb_validate(a):
    from .wb.validate import validate
    return validate()

def cmd_wb_run(a):
    from .wb.run import main as wb_run
    wb_run(a.locations, merge=a.merge, web=not a.no_web, update_pools=a.update_pools)
    _bundle_check()

def cmd_wb_census(a):
    from .wb.census import main as wb_census
    wb_census(a.locations, a.out, all_districts=a.all)

def cmd_refresh_knowledge(a):
    from .webdata import refresh_knowledge
    refresh_knowledge()

def cmd_wb_assess(a):
    from .wb.assess import main as wb_assess
    wb_assess(a.answers, a.locations, a.out)

def cmd_atlas(a):
    from .webdata import serve
    serve(a.port, not a.no_browser)

def _extra(x):
    if x and x.startswith('@'):
        return open(x[1:], encoding='utf-8').read()
    return x or None

def cmd_fieldsheet(a):
    import core_seft
    from .util import data_root
    core_seft.configure(data_dir=data_root(), log=lambda *x, **k: None)    # the repository's data, as run uses
    r = core_seft.fieldsheet(a.kind, state=a.state, district=a.district, tehsil=a.tehsil, uid=a.uid, out=a.out,
                             fetch=not a.no_fetch, optional=a.optional, community=not a.no_community,
                             atlas_url=a.atlas_url, extra=_extra(a.extra))
    print(f"{r['path']}: {r['pages']} page(s), {r['questions']} questions"
          + (f", {r['left_out']} lower-priority left out" if r['left_out'] else '')
          + (f", {r['community']} of {r['community_must_ask']} must-ask community questions" if r['community_must_ask'] else ''))

def cmd_crude_projection(a):
    import core_seft, json, csv
    from .util import data_root
    from .impact.projection import summary_lines, works_rows
    core_seft.configure(data_dir=data_root(), log=lambda *x, **k: None)
    doc = _load_json_arg(a.works)
    works = doc if isinstance(doc, list) else doc.get('works', [])
    settlements = _load_json_arg(a.settlements) if a.settlements else (None if isinstance(doc, list) else doc.get('settlements'))
    state = a.state or (None if isinstance(doc, list) else doc.get('state'))
    district = a.district or (None if isinstance(doc, list) else doc.get('district'))
    weights = {k: float(v) for k, v in (x.split('=') for x in a.weights.split(','))} if a.weights else (None if isinstance(doc, list) else doc.get('weights') or None)
    horizon = a.horizon or (None if isinstance(doc, list) else doc.get('horizon'))
    existing = None if isinstance(doc, list) else doc.get('existing_works')
    r = core_seft.crude_projection(works, settlements, existing=existing, state=state, district=district, horizon=horizon,
                                   weights=weights, fetch=not a.no_fetch)
    out = a.out or 'projection.json'
    with open(out, 'w', encoding='utf-8') as f: json.dump(r, f, indent=1, ensure_ascii=False)
    if a.csv:
        rows = works_rows(r)
        with open(a.csv, 'w', newline='', encoding='utf-8') as f:
            wr = csv.DictWriter(f, fieldnames=list(rows[0]) if rows else ['id']); wr.writeheader(); wr.writerows(rows)
    print('\n'.join(summary_lines(r)))
    print(f'wrote {out}' + (f' and {a.csv}' if a.csv else ''))

def _load_json_arg(x):
    import json
    with open(x[1:] if x.startswith('@') else x, encoding='utf-8-sig') as f: return json.load(f)

def cmd_groundtruth(a):
    from .groundtruth import main as gt
    gt(a.truth, refresh_locations=a.refresh_locations, force=a.force, fetch=not a.no_fetch, pools_from=a.pools,
       sample=not a.no_sample)

def cmd_store_migrate(a):
    from .store.cmd import migrate
    from .store.read import set_no_json
    if a.no_json:
        set_no_json(True)
    migrate(locations=a.locations if getattr(a, 'locations', None) else None,
            examples=getattr(a, 'examples', False), keep_json=not a.no_json, workers=a.workers)


def cmd_store_verify(a):
    from .store.cmd import verify
    diffs = verify(locations=a.locations if getattr(a, 'locations', None) else None,
                   examples=getattr(a, 'examples', False))
    if diffs:
        raise SystemExit(1)


def cmd_store_info(a):
    from .store.cmd import info
    info()


def cmd_update(a):
    """Bring the saved results (data/computed) of every cached district up to date after a knowledge-pack, code or
    cache change, so core-seft users (coredata, the KG server) read them instead of computing on first use."""
    import os
    from core_seft import Session
    data = Path(a.data_dir or os.environ.get('CORE_SEFT_DATA') or (ROOT / 'data')).expanduser()
    s = Session(data_dir=data, log=print if a.verbose else None)
    print(f'data: {data} · knowledge pack {s.knowledge_version} · core-seft {s.library_version}'
          + (' · check only' if a.check else ' · forced' if a.force else ''))
    parts = tuple(x.strip() for x in a.parts.split(',') if x.strip())
    n = {'stale': 0, 'errors': 0}
    def show(r):
        stale = {p: w for p, w in r['before'].items() if w not in ('up to date', 'no cached tehsils')}
        n['stale'] += bool(stale); n['errors'] += bool(r['error'])
        what = '; '.join(f'{p}: {w}' for p, w in stale.items()) or 'up to date'
        tail = f" -> ERROR {r['error']}" if r['error'] else ('' if a.check else f" ({r['seconds']}s)")
        print(f"  {r['state']} / {r['district']}: {what}{tail}")
    rows = s.update(places=a.place or None, parts=parts, tables=not a.no_tables, force=a.force, check=a.check,
                    on_district=show)
    print(f"{len(rows)} district(s); {n['stale']} {'stale' if a.check else 'brought up to date'}; {n['errors']} error(s)")
    if n['errors']:
        sys.exit(1)


def main(argv=None):
    ap = argparse.ArgumentParser(prog='python -m seft.cli', description=__doc__.split('\n')[0])
    ap.add_argument('--store', choices=['json', 'parquet'], default=None,
                    help='raw cache backend (default: parquet; SEFT_STORE or json to use the JSON files)')
    sub = ap.add_subparsers(dest='cmd', required=True)
    def loc(p): p.add_argument('--locations', default=DEFAULT_LOC, help='locations JSON (default config/locations.json)')
    def ex(p): p.add_argument('--examples', action='store_true',
                              help='only the example tehsils listed in config/examples.json (the data kept in git)')
    ROLE_HELP = ("what the district is for: pools (sample for the percentile pools), groundtruth (compared with labels: "
                 "final_ground_truth.json for watersheds, the Water Body Census for waterbodies), coverage (extra districts, "
                 "scored with the published pools; the default). Comma-separated for several.")
    FROM_HELP = ("add every district of another locations file (its 'districts' list); their roles come from that file "
                 "unless --role is given. Coverage tehsils added to a pools or ground-truth district stay out of its sample.")
    p = sub.add_parser('add', help='add a district and its tehsils to a locations file'); loc(p)
    p.add_argument('--state'); p.add_argument('--district'); p.add_argument('--tehsils')
    p.add_argument('--from', dest='from_file', help=FROM_HELP)
    p.add_argument('--role', help=ROLE_HELP + ' --role groundtruth alone writes to config/groundtruth/locations.json.')
    p = sub.add_parser('fetch', help='download API data and geometry'); loc(p); ex(p)
    p.add_argument('--force', action='store_true', help='re-download datasets already cached')
    p.add_argument('--only', help='comma-separated dataset names to fetch')
    p.add_argument('--json', action='store_true',
                   help='also write per-dataset JSON (default: parquet only; keeps _response.json.gz)')
    p = sub.add_parser('audit', help='list missing or incomplete datasets'); loc(p); ex(p)
    p = sub.add_parser('validate', help='check knowledge JSONs'); p.add_argument('--knowledge', default=str(ROOT / 'knowledge'))
    for name in ('run', 'all'):
        p = sub.add_parser(name, help='run the analysis' if name == 'run' else 'fetch + validate + run'); loc(p); ex(p)
        p.add_argument('--knowledge', default=str(ROOT / 'knowledge'))
        p.add_argument('--answers', help='community answers JSON saved from the atlas')
        p.add_argument('--merge', action='store_true', help='keep atlas districts that this run does not cover')
        p.add_argument('--update-pools', action='store_true',
                       help="recompute the percentile pools over the 'pools' districts (all must be in this run) and write "
                            "knowledge/pools.json; without it the published pools are used")
        p.add_argument('--no-web', action='store_true', help='only save the scored MWS in data/computed, not the atlas bundles')
        if name == 'all':
            p.add_argument('--force', action='store_true'); p.add_argument('--only', help=argparse.SUPPRESS)
            p.add_argument('--json', action='store_true',
                           help='also write per-dataset JSON (default: parquet only)')
    # waterbody atlas: same operations, on config/waterbody/locations.json
    def wloc(p): p.add_argument('--locations', default=WB_LOC, help='locations JSON (default config/waterbody/locations.json)')
    p = sub.add_parser('wb-add', help='add a district and its tehsils to the waterbody locations'); wloc(p)
    p.add_argument('--state'); p.add_argument('--district'); p.add_argument('--tehsils')
    p.add_argument('--from', dest='from_file', help=FROM_HELP)
    p.add_argument('--role', help=ROLE_HELP)
    p = sub.add_parser('wb-fetch', help='download API data and the GeoServer waterbody layers'); wloc(p); ex(p)
    p.add_argument('--force', action='store_true', help='re-download what is already cached')
    p.add_argument('--source', choices=['api', 'layers'], default='layers',
                   help='waterbodies: GeoServer layers (default) or CoRE Stack APIs v2')
    p.add_argument('--workers', type=int, default=4, help='parallel tehsil waterbody fetches (default 4; API waits on the server)')
    p.add_argument('--json', action='store_true',
                   help='also write per-dataset JSON (default: parquet only; keeps _response.json.gz)')
    p = sub.add_parser('wb-audit', help='list missing layers and datasets for the waterbody atlas'); wloc(p); ex(p)
    p.add_argument('--compare-sources', nargs=3, metavar=('STATE', 'DISTRICT', 'TEHSIL'),
                   help='compare Waterbody APIs v2 with the GeoServer layer cache for this tehsil')
    p = sub.add_parser('wb-validate', help='check the waterbody knowledge JSONs')
    for name in ('wb-run', 'wb-all'):
        p = sub.add_parser(name, help='waterbody atlas: build, score -> data/computed (saved results, atlas/waterbody)' if name == 'wb-run'
                           else 'wb-fetch + wb-validate + wb-run'); wloc(p); ex(p)
        p.add_argument('--merge', action='store_true', help='keep atlas districts that this run does not cover')
        p.add_argument('--update-pools', action='store_true',
                       help="recompute the waterbody pools over the 'pools' districts and write knowledge/pools.json")
        p.add_argument('--no-web', action='store_true', help='only save the scored waterbodies in data/computed, not the atlas bundles')
        if name == 'wb-all':
            p.add_argument('--force', action='store_true')
            p.add_argument('--source', choices=['api', 'layers'], default='layers',
                           help='waterbodies: GeoServer layers (default) or CoRE Stack APIs v2')
            p.add_argument('--workers', type=int, default=4, help='parallel tehsil waterbody fetches (default 4)')
            p.add_argument('--json', action='store_true',
                           help='also write per-dataset JSON (default: parquet only)')
    p = sub.add_parser('wb-census', help='compare waterbody patterns with the Water Body Census fields -> docs/results/census'); wloc(p)
    p.add_argument('--out', default=str(ROOT / 'docs' / 'results' / 'census'))
    p.add_argument('--all', action='store_true', help="compare every district of the locations file, not only the 'groundtruth' ones")
    p = sub.add_parser('cc-build', help='structured Commons Connect forms from the ODK templates -> knowledge/commons_connect.json')
    p.add_argument('--forms', required=True, help='folder with the Commons Connect .xlsx templates')
    p = sub.add_parser('rules-xlsx', help='site rules of the interventions -> the suitability-rules workbook layout')
    p.add_argument('--v1', required=True, help='a WaterStructure_Suitability_Rules.xlsx giving the structures, parameters and layout')
    p.add_argument('--out', default=str(ROOT / 'data' / 'computed' / 'WaterStructure_Suitability_Rules_v2.xlsx'))
    p = sub.add_parser('priority', help='must-ask scores of the atlas and Commons Connect questions, by MWS -> data/computed/priority')
    p.add_argument('--district', action='append', help='district slug (repeatable); default all in the atlas')
    sub.add_parser('examples', help='build all atlases from the example tehsils kept in git (run, wb-run, impact-run, '
                   'impact-farmpond with --examples); no API key needed')
    p = sub.add_parser('atlas', help='serve the repository over http and open the atlas page (web/index.html)')
    p.add_argument('--port', type=int, default=8000); p.add_argument('--no-browser', action='store_true')
    sub.add_parser('refresh-knowledge', help='put the current knowledge files (e.g. interventions) into the atlas without re-scoring')
    p = sub.add_parser('wb-assess', help='re-assess waterbodies with community answers saved from the page -> data/computed/waterbody_answers'); wloc(p)
    p.add_argument('--answers', required=True, help='community answers JSON saved from the waterbody atlas')
    p.add_argument('--out', default=str(ROOT / 'data' / 'computed' / 'waterbody_answers'))
    p = sub.add_parser('fieldsheet', help='A4 PDF field sheet of one MWS, waterbody or village with its validation questions')
    p.add_argument('--kind', required=True, choices=['mws', 'waterbody', 'wb', 'village'])
    p.add_argument('--state', required=True); p.add_argument('--district', required=True)
    p.add_argument('--tehsil'); p.add_argument('--uid', required=True, help='MWS uid, waterbody id or village census code')
    p.add_argument('--out', help='PDF path (default fieldsheet_<kind>_<district>_<uid>.pdf)')
    p.add_argument('--optional', action='store_true', help='also print the lower-priority questions')
    p.add_argument('--extra', help='custom fields for the sheet as JSON, e.g. \'{"row": 3, "phase": "Phase 1"}\', '
                   'or @file.json; printed in a box under the facts')
    p.add_argument('--atlas-url', help='atlas page the QR code opens, e.g. https://act4d.iitd.ac.in/seft/web/index.html '
                   '(default: SEFT_ATLAS_URL, else the published claude.ai atlas)')
    p.add_argument('--no-community', action='store_true',
                   help='leave out the must-ask community questions (by default added where they fit without a new page)')
    p.add_argument('--no-fetch', action='store_true', help='use cached data only')
    p = sub.add_parser('crude_projection', help='impact projection of Commons Connect works: recharge, drought-protected area, income, carbon, equity')
    p.add_argument('--works', required=True, help='JSON: a list of works, or {"works": [...], "settlements": [...], "state", "district"}')
    p.add_argument('--settlements', help='JSON list of settlements (settlement form) for the equity index')
    p.add_argument('--state'); p.add_argument('--district')
    p.add_argument('--horizon', type=int, help='years to project (default from knowledge/impact/projection.json)')
    p.add_argument('--weights', help='equity priority weights, e.g. sc=1.5,st=1.5 (default 1 for every group)')
    p.add_argument('--out', help='result JSON (default projection.json)')
    p.add_argument('--csv', help='also write one row per work to this CSV')
    p.add_argument('--no-fetch', action='store_true', help='use cached data only')
    p = sub.add_parser('groundtruth', help='score atlas and sheet rules against ground-truth MWS')
    p.add_argument('--truth', default=str(ROOT / 'config' / 'groundtruth' / 'final_ground_truth.json'))
    p.add_argument('--refresh-locations', action='store_true', help='re-download get_active_locations')
    p.add_argument('--force', action='store_true', help='re-download datasets already cached')
    p.add_argument('--no-fetch', action='store_true', help='use cached data only')
    p.add_argument('--pools', choices=['atlas', 'run'], default='atlas',
                   help="percentile thresholds: the atlas's (default) or pooled over the ground-truth MWS")
    p.add_argument('--no-sample', action='store_true',
                   help='skip firing rates over the atlas sample (computed once per knowledge version, then cached)')
    p = sub.add_parser('impact-build-registry', help='intervention registry from GeoServer layer lists -> data/registries/<id>.json')
    p.add_argument('--id', required=True, help='registry id, e.g. atecf_desilting')
    p.add_argument('--layers', required=True, help='CSV of the intervened-waterbody layers (columns layer, wfs_geojson_url)')
    p.add_argument('--zoi', help='CSV of their zone-of-influence layers (same columns)')
    p.add_argument('--name', help='display name of the registry')
    p.add_argument('--role', default='coverage', help='role of the new districts in config/impact/locations.json: reference, test or coverage')
    p.add_argument('--scope', choices=['tehsil', 'district'], default='tehsil', help='add the tehsils with records (default) or whole districts')
    p.add_argument('--refresh-locations', action='store_true', help='re-download get_active_locations before resolving names')
    p.add_argument('--no-locations', action='store_true', help='do not add tehsils to the locations files')
    p = sub.add_parser('impact-link', help='link registry records to atlas waterbodies (after wb-fetch)'); ex(p)
    p.add_argument('--registry', help='comma-separated registry ids (default: all in data/registries)')
    p = sub.add_parser('impact-run', help='impact of every registered intervention -> data/computed/impact and the atlas'); ex(p)
    p.add_argument('--registry', help='comma-separated registry ids (default: all in data/registries)')
    p.add_argument('--no-link', action='store_true', help='use the links already in the registries')
    p.add_argument('--no-web', action='store_true', help='do not write the atlas bundles')
    p.add_argument('--finalize-only', action='store_true', help='rebuild verdicts, notes and averages from data/computed/impact/records.json without re-estimating')
    sub.add_parser('impact-validate', help='check knowledge/impact, config/impact and the registries')
    p = sub.add_parser('impact-model', help="desilting prediction model from the atlas's impact bundles -> core_seft/models/desilting.json.gz")
    p.add_argument('--partial', action='store_true', help='fit even when some impact districts have no bundle')
    p = sub.add_parser('store-migrate', help='convert the JSON cache to GeoParquet under data/store/')
    p.add_argument('--locations', default=None, help='locations JSON (default: every tehsil already in data/raw/)')
    p.add_argument('--examples', action='store_true',
                   help='only the example tehsils listed in config/examples.json (the data kept in git)')
    p.add_argument('--workers', type=int, default=4)
    p.add_argument('--keep-json', action='store_true', default=True,
                   help='keep per-dataset JSON after converting (the default on migrate)')
    p.add_argument('--no-json', action='store_true', help='drop per-dataset JSON after converting (keep _response.json.gz)')
    p = sub.add_parser('store-verify', help='compare JsonStore and ParquetStore documents for each tehsil')
    p.add_argument('--locations', default=None, help='locations JSON (default: every tehsil already in data/raw/)')
    p.add_argument('--examples', action='store_true',
                   help='only the example tehsils listed in config/examples.json (the data kept in git)')
    sub.add_parser('store-info', help='parquet cache sizes by entity and table')
    p = sub.add_parser('update', help='bring the saved results of every cached district up to date with the knowledge pack '
                                      '(run after a pack, code or cache change; core-seft users then read, not compute)')
    p.add_argument('place', nargs='*', help='only these districts or states (default: every cached district)')
    p.add_argument('--data-dir', help='core-seft data folder (default: CORE_SEFT_DATA, else data/)')
    p.add_argument('--parts', default='mws,waterbody,impact', help='comma-separated parts (default: mws,waterbody,impact)')
    p.add_argument('--check', action='store_true', help='only list what is stale and why')
    p.add_argument('--force', action='store_true', help='recompute even what is up to date')
    p.add_argument('--no-tables', action='store_true', help='skip rebuilding the saved district tables (Session.table)')
    p.add_argument('-v', '--verbose', action='store_true', help='show progress inside each district')
    p = sub.add_parser('impact-farmpond', help='effect of new farm ponds on cropping around them -> data/computed/impact/farmpond and the atlas'); ex(p)
    p.add_argument('--data-root', help='folder holding raw/ and geo/ (default: data/)')
    p.add_argument('--update-model', action='store_true',
                   help="refit the estimator's shared coefficients (knowledge/impact/farmpond_fit.json) and the prediction model "
                        "(core_seft/models/farmpond.json.gz) on the pools sample, which must be cached in full; without it the "
                        "published ones are used and every cached tehsil is assessed")
    p.add_argument('--no-web', action='store_true', help='do not write the atlas bundles')
    a = ap.parse_args(argv)
    if getattr(a, 'store', None):
        from .store import set_store
        set_store(a.store)
    if a.cmd in ('fetch', 'wb-fetch', 'all', 'wb-all'):
        from .store.read import set_no_json
        set_no_json(not (getattr(a, 'json', False) or a.store == 'json'))
    elif getattr(a, 'no_json', False):
        from .store.read import set_no_json
        set_no_json(True)
    if getattr(a, 'examples', False):
        from .util import set_examples, EXAMPLES_PATH
        set_examples(True)
        print(f'--examples: only the example tehsils of {EXAMPLES_PATH.relative_to(ROOT)}')
    if a.cmd == 'add': cmd_add(a)
    elif a.cmd == 'fetch': cmd_fetch(a)
    elif a.cmd == 'audit': cmd_audit(a)
    elif a.cmd == 'validate': sys.exit(0 if cmd_validate(a) else 1)
    elif a.cmd == 'run': cmd_run(a)
    elif a.cmd == 'groundtruth': cmd_groundtruth(a)
    elif a.cmd == 'fieldsheet': cmd_fieldsheet(a)
    elif a.cmd == 'crude_projection': cmd_crude_projection(a)
    elif a.cmd == 'wb-add': cmd_add(a)
    elif a.cmd == 'wb-fetch': cmd_wb_fetch(a)
    elif a.cmd == 'wb-audit': cmd_wb_audit(a)
    elif a.cmd == 'wb-validate': sys.exit(0 if cmd_wb_validate(a) else 1)
    elif a.cmd == 'wb-run': cmd_wb_run(a)
    elif a.cmd == 'wb-census': cmd_wb_census(a)
    elif a.cmd == 'wb-assess': cmd_wb_assess(a)
    elif a.cmd == 'refresh-knowledge': cmd_refresh_knowledge(a)
    elif a.cmd == 'examples': cmd_examples(a)
    elif a.cmd == 'atlas': cmd_atlas(a)
    elif a.cmd == 'impact-build-registry': cmd_impact_build(a)
    elif a.cmd == 'impact-link': cmd_impact_link(a)
    elif a.cmd == 'impact-run': cmd_impact_run(a)
    elif a.cmd == 'impact-farmpond': cmd_impact_farmpond(a)
    elif a.cmd == 'update': cmd_update(a)
    elif a.cmd == 'impact-model': cmd_impact_model(a)
    elif a.cmd == 'impact-validate':
        from .impact.validate import main as iv; sys.exit(0 if iv() else 1)
    elif a.cmd == 'cc-build':
        from .commons_connect import build; build(a.forms)
    elif a.cmd == 'rules-xlsx':
        from .rules_xlsx import main as rx; rx(a.v1, a.out)
    elif a.cmd == 'priority':
        from .priority import main as pmain; pmain(a.district)
    elif a.cmd == 'wb-all':
        cmd_wb_fetch(a)
        if not cmd_wb_validate(a): sys.exit(1)
        cmd_wb_run(a)
    elif a.cmd == 'store-migrate': cmd_store_migrate(a)
    elif a.cmd == 'store-verify': cmd_store_verify(a)
    elif a.cmd == 'store-info': cmd_store_info(a)
    elif a.cmd == 'all':
        cmd_fetch(a)
        if not cmd_validate(a): sys.exit(1)
        cmd_run(a)

if __name__ == '__main__':
    main()
