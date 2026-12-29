"""Read a GeoPackage vector layer into a GeoJSON FeatureCollection with the standard library and shapely.

CoRE Stack serves some tehsils' layers as GeoPackage downloads (get_generated_layer_urls: source "local",
delivery "download") rather than on GeoServer, typically tehsils that are not enabled in the CoRE Stack app.
A GeoPackage is an SQLite file; each geometry is a small 'GP' header followed by WKB.
"""
import sqlite3
import struct

from shapely import wkb
from shapely.geometry import mapping

_ENVELOPE = {0: 0, 1: 32, 2: 48, 3: 48, 4: 64}


def gpkg_geometry(blob):
    """shapely geometry from a GeoPackage geometry blob (or None for an empty one)."""
    if blob is None:
        return None
    b = bytes(blob)
    if b[:2] != b'GP':
        return wkb.loads(b)                     # plain WKB
    flags = b[3]
    if flags & 0x10:                            # empty geometry
        return None
    env = _ENVELOPE.get((flags >> 1) & 0x07)
    if env is None:
        raise ValueError('GeoPackage geometry with an unknown envelope code')
    return wkb.loads(b[8 + env:])


def read_gpkg(path, table=None):
    """{'type': 'FeatureCollection', 'features': [...], 'srs_id': n} for the (first) feature table."""
    con = sqlite3.connect(f'file:{path}?mode=ro', uri=True)
    try:
        cur = con.cursor()
        rows = cur.execute("SELECT table_name, column_name, srs_id FROM gpkg_geometry_columns").fetchall()
        if not rows:
            raise ValueError(f'{path}: no geometry table')
        if table:
            rows = [r for r in rows if r[0] == table] or rows
        tname, gcol, srs = rows[0]
        if srs not in (4326, 0, -1):
            org = cur.execute('SELECT organization, organization_coordsys_id FROM gpkg_spatial_ref_sys WHERE srs_id=?',
                              (srs,)).fetchone()
            if not org or str(org[1]) != '4326':
                raise ValueError(f'{path}: layer is in SRS {srs} {org}, expected EPSG:4326')
        cols = [c[1] for c in cur.execute(f'PRAGMA table_info("{tname}")').fetchall()]
        feats = []
        for row in cur.execute(f'SELECT * FROM "{tname}"'):
            props, geom = {}, None
            for c, v in zip(cols, row):
                if c == gcol:
                    geom = gpkg_geometry(v)
                elif c != 'fid':
                    props[c] = v
            feats.append({'type': 'Feature', 'properties': props, 'geometry': mapping(geom) if geom is not None else None})
        return {'type': 'FeatureCollection', 'features': feats, 'srs_id': srs}
    finally:
        con.close()


def _envelope_header(srs=4326):
    """A minimal 'GP' header (no envelope), for writing test files."""
    return b'GP' + bytes([0, 0x01]) + struct.pack('<i', srs)
