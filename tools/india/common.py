"""Shared paths and helpers of the pan-India tools.

Layout (SEFT_INDIA_DATA, default data-india/ at the repository root; gitignored):

    data-india/districts/<state>/<district>/   one seft data folder per district (raw/, store/, geo/, computed/),
                                                with locations.json, status.json and logs/
    data-india/atlas/                           the assembled atlas the pages read (index.json, d_/v_ bundles,
                                                waterbody/, india.json, search/)
    data-india/tiles/                           PMTiles for web/india.html

A district is the unit of work: its commands run in a process of their own on its own data folder, so districts
run in parallel without sharing a file, and data/ (the atlas of config/locations.json) is never touched.
"""
import json, os, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

CONFIG = Path(os.environ['SEFT_INDIA_CONFIG']) if os.environ.get('SEFT_INDIA_CONFIG') else ROOT / 'config' / 'india'


def slug(s):
    return re.sub(r'[^a-z0-9]+', '_', str(s).lower()).strip('_')


def india_root():
    p = os.environ.get('SEFT_INDIA_DATA')
    return Path(p).expanduser().resolve() if p else ROOT / 'data-india'


def districts_root():
    return india_root() / 'districts'


def district_dir(state, district):
    return districts_root() / slug(state) / slug(district)


def atlas_root():
    return india_root() / 'atlas'


def tiles_root():
    return india_root() / 'tiles'


def load_json(p, default=None):
    p = Path(p)
    if not p.exists():
        return default
    with open(p, encoding='utf-8') as f:
        return json.load(f)


def dump_json(o, p, compact=True):
    p = Path(p); p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(f'{p.name}.{os.getpid()}.tmp')
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(o, f, ensure_ascii=False, separators=(',', ':') if compact else None, indent=None if compact else 1)
    os.replace(tmp, p)


def state_files():
    """config/india/<state>.json, one per state (written by tools/india/locations.py)."""
    return sorted(p for p in CONFIG.glob('*.json') if p.name != 'index.json')


def all_districts(states=None, districts=None):
    """[(state, district, entry)] from config/india, optionally limited to some states and districts
    (names or slugs, case-insensitive)."""
    want_s = {slug(x) for x in states} if states else None
    want_d = {slug(x) for x in districts} if districts else None
    out = []
    for p in state_files():
        doc = load_json(p)
        for e in doc['districts']:
            if want_s and slug(e['state']) not in want_s:
                continue
            if want_d and slug(e['district']) not in want_d:
                continue
            out.append((e['state'], e['district'], e))
    return out


def split_list(s):
    return [x.strip() for x in s.split(',') if x.strip()] if s else None
