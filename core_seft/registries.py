"""Intervention registries for the library: downloaded from the repository on GitHub and cached in data_dir.

The registries (data/registries/<id>.json: recorded works with their location, year and volume, linked to the
CoRE Stack waterbody ids) are kept in the repository, not in the wheel or the knowledge pack. Until CoRE Stack
serves them through its API, the repository on GitHub is the authoritative copy: Session.fetch_registries()
downloads every <id>.json from REPO/PATH at REF into <data_dir>/registries/ and records where each came from in
<data_dir>/registries/source.meta. Later calls download only files whose content changed (by git blob sha).

Running from a clone, the clone's data/registries/ is read as well (a file with the same id in data_dir wins).
"""
import datetime, json, os, urllib.request
from pathlib import Path

REPO = os.environ.get('CORE_SEFT_REGISTRY_REPO', 'aaditeshwar/social-ecological-functional-types')
REF = os.environ.get('CORE_SEFT_REGISTRY_REF', 'main')
PATH = 'data/registries'
SOURCE = 'source.meta'          # JSON; not *.json, so it is neither read as a registry nor part of the stamp


def _get(url, timeout=60):
    req = urllib.request.Request(url, headers={'User-Agent': 'core-seft', 'Accept': 'application/vnd.github+json'})
    tok = os.environ.get('GITHUB_TOKEN')
    if tok and 'api.github.com' in url:
        req.add_header('Authorization', f'Bearer {tok}')
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def listing(repo=REPO, ref=REF, path=PATH):
    """[{name, sha, size, download_url}] of the registry files (<id>.json) in the repository."""
    items = json.loads(_get(f'https://api.github.com/repos/{repo}/contents/{path}?ref={ref}'))
    if not isinstance(items, list):
        raise RuntimeError(f'unexpected answer from GitHub for {repo}/{path}@{ref}: {str(items)[:200]}')
    return [{k: x.get(k) for k in ('name', 'sha', 'size', 'download_url')} for x in items
            if x.get('type') == 'file' and x['name'].endswith('.json') and not x['name'].startswith('_')]


def read_source(folder):
    p = Path(folder) / SOURCE
    try:
        return json.loads(p.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}


def fetch(folder, repo=REPO, ref=REF, path=PATH, force=False, log=print):
    """Download the registries that are missing or changed into folder. Returns {name: 'downloaded'|'unchanged'}."""
    folder = Path(folder); folder.mkdir(parents=True, exist_ok=True)
    src = read_source(folder)
    files = dict(src.get('files') or {})
    out = {}
    for it in listing(repo, ref, path):
        dest = folder / it['name']
        if not force and dest.exists() and (files.get(it['name']) or {}).get('sha') == it['sha']:
            out[it['name']] = 'unchanged'; continue
        data = _get(it['download_url'], timeout=300)
        json.loads(data)                                   # a registry is JSON; fail before replacing a good copy
        tmp = dest.with_suffix('.part'); tmp.write_bytes(data); tmp.replace(dest)
        files[it['name']] = {'sha': it['sha'], 'size': it['size']}
        out[it['name']] = 'downloaded'
        log(f'registry {it["name"]} ({it["size"] // 1024} KB) from {repo}@{ref}')
    (folder / SOURCE).write_text(json.dumps({
        'repo': repo, 'ref': ref, 'path': path, 'checked': datetime.datetime.now().isoformat(timespec='seconds'),
        'files': files}, indent=1), encoding='utf-8')
    return out
