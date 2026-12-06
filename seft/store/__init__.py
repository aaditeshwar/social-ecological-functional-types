"""Local GeoParquet cache (cs-geodata layout) behind a Store interface.

Backends: JsonStore (data/raw JSON) and ParquetStore (data/store parquet). Choice is
`set_store('json'|'parquet')`, the environment variable SEFT_STORE, or Session(store=...).
"""
from .read import get_store, set_store, store_kind, JsonStore, ParquetStore, set_no_json
from .presence import has_mws, has_waterbodies
from .schema import store_root, FORMAT, SCHEMA_VERSION

__all__ = ['get_store', 'set_store', 'store_kind', 'JsonStore', 'ParquetStore',
           'has_mws', 'has_waterbodies', 'store_root', 'FORMAT', 'SCHEMA_VERSION']
