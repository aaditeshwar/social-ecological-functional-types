"""Read and write parquet via pyarrow._parquet and file objects.

The high-level `pyarrow.parquet` import pulls in `pyarrow._fs`, which some
Windows Application Control policies block. The C parquet bindings themselves
load. Callers still use pyarrow Tables.
"""
import os
from pathlib import Path

import pyarrow as pa
import pyarrow._parquet as _pq


def write_table(table, path, compression='zstd', compression_level=3,
                use_dictionary=True, row_group_size=65536):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    from ..util import tmp_path
    tmp = tmp_path(path)
    with open(tmp, 'wb') as f:
        w = _pq.ParquetWriter(
            f, table.schema,
            compression=compression,
            compression_level=compression_level,
            use_dictionary=use_dictionary,
            write_statistics=True,
            writer_engine_version='V2',
        )
        w.write_table(table, row_group_size=row_group_size)
        w.close()
    os.replace(tmp, path)
    return path


def read_schema(path):
    with open(path, 'rb') as f:
        r = _pq.ParquetReader()
        r.open(f)
        return r.schema_arrow


def read_table(path, columns=None):
    with open(path, 'rb') as f:
        r = _pq.ParquetReader()
        r.open(f)
        if columns:
            names = list(r.schema_arrow.names)
            idx = [names.index(c) for c in columns if c in names]
            if not idx:
                return pa.table({})
            return r.read_all(column_indices=idx)
        return r.read_all()
