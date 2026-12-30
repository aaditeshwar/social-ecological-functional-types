"""Dataset -> entity/table/alias mapping, column names, store paths and the store manifest."""
import json
import os
from pathlib import Path

from ..util import data_root, slug

FORMAT = 1
SCHEMA_VERSION = 1
LAYERS_FILE = 'swb_layers.json.gz'
VILLAGE_FILE = 'village_geometries.json.gz'
RESPONSE_FILE = '_response.json.gz'
SWB_RESPONSE = 'swb_response.json.gz'

# MWS datasets whose rows are {metadata, annual:{time, col:...}} (or seasonal suffixes).
ANNUAL_MWS = {
    'lulc_vector': 'lulc', 'croppingintensity_annual': 'ci', 'croppingdrought_kharif': 'drought',
    'hydrological_annual': 'hydro', 'surfacewaterbodies_annual': 'swb', 'nrega_annual': 'nrega',
    'soge_vector': 'soge', 'canopy_cover_density': 'ccd', 'canopy_height': 'ch',
}
SUBANNUAL_MWS = {'hydrological_seasonal': 'hseas'}
# One row per MWS, flat columns (yearly suffixes stay on static).
STATIC_MWS = {
    'aquifer_vector': 'aquifer', 'terrain': 'terrain', 'restoration_vector': 'rest',
    'change_detection_degradation': 'degr', 'change_detection_tree_cover_decrease': 'tcd',
    'change_detection_tree_cover_increase': 'tci', 'change_detection_urbanization': 'urb',
    'soil_health': 'soil', 'forest_fringes': 'fringe', 'forest_fire': 'fire',
    'tree_in_grassland': 'tig', 'ndvi': 'ndvi', 'ndvi_shrub': 'ndvi',
    'mws_connectivity': 'conn',
}
# One row per item (canal, mine, river, green credit); stored as JSON rows on tehsil/static
# and listed on the MWS static row for scoring.
ITEM_MWS = {'canal': 'canal', 'green_credit': 'gc', 'mining': 'mine', 'river': 'river'}
VILLAGE = {
    'antyodaya': 'anty', 'facilities_proximity': 'fac',
    'livestock': 'lv', 'social_economic_indicator': 'soc',
}
LINKS = 'mws_intersect_villages'

SEASON_DATE = {'kharif': (6, 1), 'rabi': (10, 1), 'zaid': (3, 1)}  # zaid uses year+1
SEASONS = ('kharif', 'rabi', 'zaid')

RENAMED = {'change_detection_deforestation': 'change_detection_tree_cover_decrease',
           'change_detection_afforestation': 'change_detection_tree_cover_increase'}

# Datasets whose mtime/fetched count toward an MWS stamp (not village outlines or waterbody files).
MWS_STAMP_SKIP = {VILLAGE_FILE, LAYERS_FILE, SWB_RESPONSE, RESPONSE_FILE}
WB_STAMP_SKIP = {VILLAGE_FILE, RESPONSE_FILE, SWB_RESPONSE}

ALIAS_OF = {**ANNUAL_MWS, **SUBANNUAL_MWS, **STATIC_MWS, **ITEM_MWS, **VILLAGE}
ALIAS_OF[LINKS] = 'link'


def store_root():
    return data_root() / 'store'


def manifest_path():
    return store_root() / 'manifest.json'


def parquet_path(entity, table, state, district, tehsil):
    return (store_root() / entity / table / f'state={slug(state)}' / f'district={slug(district)}'
            / f'{slug(tehsil)}.parquet')


def col(alias, field):
    return f'{alias}__{field}'


def parse_col(name):
    if '__' not in name:
        return None, name
    a, f = name.split('__', 1)
    return a, f


def kind_of(name):
    """'annual' | 'subannual' | 'static' | 'item' | 'village' | 'links' | None."""
    if name == LINKS:
        return 'links'
    if name in ANNUAL_MWS:
        return 'annual'
    if name in SUBANNUAL_MWS:
        return 'subannual'
    if name in ITEM_MWS:
        return 'item'
    if name in VILLAGE:
        return 'village'
    if name in STATIC_MWS:
        return 'static'
    if name in RENAMED:
        return kind_of(RENAMED[name])
    return None


def alias_of(name):
    return ALIAS_OF.get(name) or ALIAS_OF.get(RENAMED.get(name, name))


def split_season_field(field):
    for s in SEASONS:
        suf = '_' + s
        if field.endswith(suf):
            return field[:-len(suf)], s
    return field, None


def season_date(year, season):
    import datetime
    y = int(year)
    if season == 'zaid':
        return datetime.date(y + 1, 3, 1)
    m, d = SEASON_DATE[season]
    return datetime.date(y, m, d)


def load_manifest():
    p = manifest_path()
    if not p.exists():
        return {'format': FORMAT, 'schema_version': SCHEMA_VERSION, 'columns': {}}
    with open(p, encoding='utf-8') as f:
        return json.load(f)


def save_manifest(doc):
    p = manifest_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix('.json.tmp')
    tmp.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    os.replace(tmp, p)


def merge_manifest_columns(entity_table, columns):
    """columns: {name: {source, field, unit, type}}."""
    doc = load_manifest()
    cat = doc.setdefault('columns', {}).setdefault(entity_table, {})
    for k, v in columns.items():
        cur = cat.get(k) or {}
        cur.update({kk: vv for kk, vv in v.items() if vv is not None})
        cat[k] = cur
    doc['format'] = FORMAT
    doc['schema_version'] = SCHEMA_VERSION
    save_manifest(doc)
    return doc
