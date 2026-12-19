"""Fetch and score the pan-India atlas district by district, in parallel, resumably.

    python tools/india/pipeline.py district  [--states ...] [--districts ...] [--workers 4]   # fetch, run, wb-fetch, wb-run
    python tools/india/pipeline.py fetch|run|wb-fetch|wb-run  [...]                          # one step only
    python tools/india/pipeline.py status    [--states ...]                                    # progress and failures
    python tools/india/pipeline.py assemble                                                    # -> data-india/atlas/
    python tools/india/pipeline.py tiles                                                       # -> data-india/tiles/
    python tools/india/pipeline.py all       [--workers 4]                                     # district, assemble, tiles

Every district has its own data folder, data-india/districts/<state>/<district>/, on which the usual commands run
(`python -m seft.cli --data-dir <folder> fetch --locations <folder>/locations.json`, then run, wb-fetch, wb-run),
each in a process of its own, with its log in <folder>/logs/ and the outcome in <folder>/status.json. A step that
succeeded is not run again unless --force is given; --retry-failed runs only the districts whose last attempt failed.
Tehsils that could not be fetched are left out of the scoring (listed in status.json as missing) rather than
failing the district.

Needs CORE_STACK_API_KEY in the environment for the fetch steps. The repository's own data/ and config/ are not
touched (SEFT_NO_SYNC is set for every command).
"""
import argparse, datetime, os, subprocess, sys, threading, time
from concurrent.futures import ThreadPoolExecutor, as_completed
from common import ROOT, all_districts, district_dir, dump_json, load_json, split_list, india_root

STEPS = ['fetch', 'run', 'wb-fetch', 'wb-run']
TIMEOUT = {'fetch': 4 * 3600, 'run': 3600, 'wb-fetch': 6 * 3600, 'wb-run': 3600}
_lock = threading.Lock()
WB_SOURCE = 'layers'   # --wb-source: GeoServer layers (default) or the CoRE Stack v2 APIs


def _now():
    return datetime.datetime.now().isoformat(timespec='seconds')


def _status(folder):
    return load_json(folder / 'status.json', {}) or {}


def _set_status(folder, step, **kw):
    with _lock:
        st = _status(folder)
        st[step] = {**st.get(step, {}), **kw}
        dump_json(st, folder / 'status.json', compact=False)


def _locations(folder, state, district, entry):
    """locations.json (every listed tehsil) for the fetch steps."""
    p = folder / 'locations.json'
    dump_json({'districts': [{'state': state, 'district': district, 'tehsils': list(entry['tehsils']),
                              'roles': ['coverage']}]}, p, compact=False)
    return p


def _prune(folder, state, district, kind):
    """locations_<kind>.json: only the tehsils whose data are cached (kind 'mws' or 'wb'), and the missing ones."""
    code = ("import json,sys; sys.path.insert(0, %r)\n"
            "from seft.util import set_data_root, load_json\n"
            "from seft.store.presence import has_mws, has_waterbodies\n"
            "set_data_root(%r)\n"
            "cfg = load_json(%r)\n"
            "kind = %r\n"
            "f = has_mws if kind == 'mws' else has_waterbodies if kind == 'wbonly' else (lambda *k: has_waterbodies(*k) and has_mws(*k))\n"
            "d = cfg['districts'][0]\n"
            "ok = [t for t in d['tehsils'] if f(d['state'], d['district'], t)]\n"
            "print(json.dumps({'ok': ok, 'missing': [t for t in d['tehsils'] if t not in ok]}))\n"
            % (str(ROOT), str(folder), str(folder / 'locations.json'), kind))
    r = subprocess.run([sys.executable, '-c', code], cwd=ROOT, capture_output=True, text=True, env=_env())
    if r.returncode:
        raise RuntimeError(r.stderr.strip()[-500:])
    import json
    res = json.loads(r.stdout.strip().splitlines()[-1])
    if kind == 'wbonly':
        return None, res
    p = folder / f'locations_{kind}.json'
    dump_json({'districts': [{'state': state, 'district': district, 'tehsils': res['ok'], 'roles': ['coverage']}]}
              if res['ok'] else {'districts': []}, p, compact=False)
    return p, res


def _tail(p, n=800):
    try:
        return p.read_text(encoding='utf-8', errors='replace')[-n:]
    except OSError:
        return ''


def _env():
    env = dict(os.environ)
    env['SEFT_NO_SYNC'] = '1'
    env.pop('SEFT_DATA', None)
    env['PYTHONUNBUFFERED'] = '1'
    return env


def _cmd(folder, step, loc):
    base = [sys.executable, '-m', 'seft.cli', '--data-dir', str(folder)]
    if step == 'fetch':
        return base + ['fetch', '--locations', str(loc)]
    if step == 'run':
        return base + ['run', '--locations', str(loc)]
    if step == 'wb-fetch':
        return base + ['wb-fetch', '--locations', str(loc), '--source', WB_SOURCE]
    if step == 'wb-run':
        return base + ['wb-run', '--locations', str(loc)]
    raise ValueError(step)


def run_district(state, district, entry, steps, force=False, log=print):
    folder = district_dir(state, district)
    (folder / 'logs').mkdir(parents=True, exist_ok=True)
    bf = ROOT / 'data' / 'geo' / 'geoserver_backfill.json'      # stored GeoServer rows that fetch applies (seft/backfill.py)
    if bf.exists() and not (folder / 'geo' / bf.name).exists():
        (folder / 'geo').mkdir(exist_ok=True)
        try:
            os.symlink(bf, folder / 'geo' / bf.name)
        except OSError:
            import shutil; shutil.copyfile(bf, folder / 'geo' / bf.name)
    loc_all = _locations(folder, state, district, entry)
    out = {}
    for step in steps:
        st = _status(folder).get(step) or {}
        if st.get('ok') and not force:
            out[step] = 'done'; continue
        if step in ('run', 'wb-fetch', 'wb-run') and not (_status(folder).get('fetch') or {}).get('ok'):
            out[step] = 'skipped (fetch not done)'; break
        if step == 'wb-run' and not (_status(folder).get('wb-fetch') or {}).get('ok'):
            out[step] = 'skipped (wb-fetch not done)'; break
        if step == 'wb-run' and not (_status(folder).get('run') or {}).get('ok'):
            out[step] = 'skipped (run not done)'; break
        loc = loc_all
        extra = {}
        try:
            if step == 'run':
                loc, res = _prune(folder, state, district, 'mws'); extra = {'missing': res['missing'], 'tehsils': len(res['ok'])}
            elif step == 'wb-run':
                loc, res = _prune(folder, state, district, 'wb'); extra = {'missing': res['missing'], 'tehsils': len(res['ok'])}
            elif step == 'wb-fetch':
                wb = entry.get('waterbody_tehsils')
                if wb is not None and set(wb) != set(entry['tehsils']):
                    loc = folder / 'locations_wbfetch.json'
                    dump_json({'districts': [{'state': state, 'district': district, 'tehsils': wb, 'roles': ['coverage']}]},
                              loc, compact=False)
        except Exception as e:
            _set_status(folder, step, ok=False, at=_now(), error=f'prune: {e}'); out[step] = 'failed'; break
        if step in ('run', 'wb-run') and not extra.get('tehsils'):
            _set_status(folder, step, ok=False, at=_now(), error='no tehsil has cached data', **extra)
            out[step] = 'failed (no data)'; break
        t0 = time.time()
        with open(folder / 'logs' / f'{step}.log', 'a', encoding='utf-8') as lf:
            lf.write(f'\n===== {_now()} {" ".join(_cmd(folder, step, loc))}\n'); lf.flush()
            try:
                r = subprocess.run(_cmd(folder, step, loc), cwd=ROOT, env=_env(), stdout=lf, stderr=subprocess.STDOUT,
                                   timeout=TIMEOUT[step])
                code = r.returncode
            except subprocess.TimeoutExpired:
                code = 'timeout'
        secs = round(time.time() - t0, 1)
        ok = code == 0
        err = None if ok else (_tail(folder / 'logs' / f'{step}.log') or str(code))
        if ok and step in ('fetch', 'wb-fetch'):
            # a fetch exits 0 even when every tehsil failed: count what is cached
            try:
                _, res = _prune(folder, state, district, 'mws' if step == 'fetch' else 'wbonly')
                extra = {'fetched': len(res['ok']), 'missing': res['missing']}
                if not res['ok']:
                    ok = False; err = 'nothing was fetched: ' + _tail(folder / 'logs' / f'{step}.log')
            except Exception as e:
                ok = False; err = f'check after {step}: {e}'
        _set_status(folder, step, ok=ok, at=_now(), seconds=secs, exit=code, error=err, **extra)
        out[step] = 'ok' if ok else f'failed ({code})'
        if not ok:
            break
    log(f"{state} / {district}: " + ', '.join(f'{k} {v}' for k, v in out.items()))
    return out


def cmd_district(a, steps):
    rows = all_districts(split_list(a.states), split_list(a.districts))
    if not rows:
        raise SystemExit('No districts: run tools/india/locations.py first, or check --states / --districts.')
    if a.retry_failed:
        rows = [r for r in rows if any((_status(district_dir(r[0], r[1])).get(s) or {}).get('ok') is False for s in steps)]
    if a.limit:
        rows = rows[:a.limit]
    need_key = any(s in ('fetch', 'wb-fetch') and (a.force or not (_status(district_dir(r[0], r[1])).get(s) or {}).get('ok'))
                   for s in steps for r in rows)
    if need_key and not os.environ.get('CORE_STACK_API_KEY'):
        raise SystemExit('Set CORE_STACK_API_KEY for the fetch steps.')
    print(f'{len(rows)} district(s), steps {", ".join(steps)}, {a.workers} at a time; data in {india_root()}')
    if a.dry_run:
        for s, d, e in rows: print(f'  {s} / {d}: {len(e["tehsils"])} tehsils')
        return
    t0 = time.time(); done = 0
    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        futs = {ex.submit(run_district, s, d, e, steps, a.force): (s, d) for s, d, e in rows}
        for f in as_completed(futs):
            done += 1
            try:
                f.result()
            except Exception as e:
                print(f'{futs[f][0]} / {futs[f][1]}: ERROR {e}')
            if done % 10 == 0 or done == len(rows):
                el = time.time() - t0
                print(f'-- {done}/{len(rows)} districts in {el/60:.1f} min; about {el/done*(len(rows)-done)/60:.0f} min left')


def cmd_status(a):
    rows = all_districts(split_list(a.states), split_list(a.districts))
    if not rows:
        raise SystemExit('No districts: run tools/india/locations.py first, or check --states / --districts.')
    from collections import Counter, defaultdict
    by_state = defaultdict(Counter); failed = []; secs = Counter(); nsecs = Counter(); missing = 0
    for s, d, e in rows:
        st = _status(district_dir(s, d))
        for step in STEPS:
            x = st.get(step)
            k = 'not started' if not x else ('ok' if x.get('ok') else 'failed')
            by_state[s][(step, k)] += 1
            if x and x.get('ok'): secs[step] += x.get('seconds') or 0; nsecs[step] += 1
            if x and x.get('ok') is False: failed.append((s, d, step, (x.get('error') or '').strip().splitlines()[-1:] or ['']))
        missing += len((st.get('run') or {}).get('missing') or [])
    print(f"{'state':28} " + ' '.join(f'{s:>18}' for s in STEPS))
    for s in sorted(by_state):
        c = by_state[s]
        print(f'{s[:28]:28} ' + ' '.join(f"{c[(st, 'ok')]:>6} ok {c[(st, 'failed')]:>3} x {c[(st, 'not started')]:>3}-" for st in STEPS))
    print('average seconds per district: ' + ', '.join(f'{s} {secs[s]/nsecs[s]:.0f}' for s in STEPS if nsecs[s]))
    print(f'tehsils left out of scoring for lack of data: {missing}')
    if failed:
        print(f'\n{len(failed)} failed step(s) (python tools/india/pipeline.py <step> --retry-failed):')
        for s, d, step, err in failed[:60]:
            print(f'  {s} / {d}: {step}: {err[0][:150]}')


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('step', choices=STEPS + ['district', 'status', 'assemble', 'tiles', 'all'])
    ap.add_argument('--states'); ap.add_argument('--districts')
    ap.add_argument('--workers', type=int, default=4, help='districts processed at once (default 4)')
    ap.add_argument('--force', action='store_true', help='redo steps that already succeeded')
    ap.add_argument('--retry-failed', action='store_true', help='only districts whose last attempt at a step failed')
    ap.add_argument('--limit', type=int, help='at most this many districts (for a trial)')
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--wb-source', choices=['layers', 'api'], default='layers',
                    help='waterbodies from the GeoServer layers (default) or the CoRE Stack v2 APIs')
    a = ap.parse_args(argv)
    global WB_SOURCE
    WB_SOURCE = a.wb_source
    if a.step == 'status':
        return cmd_status(a)
    if a.step in STEPS:
        return cmd_district(a, [a.step])
    if a.step in ('district', 'all'):
        cmd_district(a, STEPS)
    if a.step in ('assemble', 'all'):
        from assemble import assemble
        assemble()
    if a.step in ('tiles', 'all'):
        from tiles import build_tiles
        build_tiles()


if __name__ == '__main__':
    main()
