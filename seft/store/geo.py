"""WKB, bbox covering, GeoParquet 1.1 metadata, Hilbert order of bbox centres."""
import json
from shapely.geometry import mapping, shape
from shapely import to_wkb, from_wkb

CRS84 = 'OGC:CRS84'


def _rot(n, x, y, rx, ry):
    if ry == 0:
        if rx == 1:
            x, y = n - 1 - x, n - 1 - y
        x, y = y, x
    return x, y


def hilbert_index(lon, lat, bits=16):
    """Integer Hilbert index of a WGS84 point (for row order)."""
    n = 1 << bits
    try:
        x = int(max(0, min(n - 1, (float(lon) + 180.0) / 360.0 * (n - 1))))
        y = int(max(0, min(n - 1, (float(lat) + 90.0) / 180.0 * (n - 1))))
    except (TypeError, ValueError):
        return 0
    d = 0
    s = n // 2
    while s > 0:
        rx = 1 if (x & s) else 0
        ry = 1 if (y & s) else 0
        d += s * s * ((3 * rx) ^ ry)
        x, y = _rot(s, x, y, rx, ry)
        s //= 2
    return d


def geom_to_wkb(g):
    """shapely geometry, GeoJSON dict, or None -> little-endian WKB bytes."""
    if g is None:
        return None
    if isinstance(g, (bytes, bytearray, memoryview)):
        return bytes(g)
    if isinstance(g, dict):
        try:
            g = shape(g)
        except Exception:
            return None
    if getattr(g, 'is_empty', False):
        return None
    try:
        if not g.is_valid:
            g = g.buffer(0)
        return to_wkb(g, byte_order=1)
    except Exception:
        return None


def wkb_to_shape(b):
    if not b:
        return None
    try:
        g = from_wkb(bytes(b))
        return None if g is None or g.is_empty else g
    except Exception:
        return None


def wkb_to_geojson(b):
    g = wkb_to_shape(b)
    if g is None:
        return None
    return mapping(g)


def bbox_of(g):
    """(xmin, ymin, xmax, ymax) from shapely, GeoJSON, WKB, or a 4-list bbox."""
    if g is None:
        return None
    if isinstance(g, (list, tuple)) and len(g) == 4 and not isinstance(g[0], (list, tuple)):
        try:
            return [float(g[0]), float(g[1]), float(g[2]), float(g[3])]
        except (TypeError, ValueError):
            return None
    if isinstance(g, (bytes, bytearray)):
        g = wkb_to_shape(g)
    if isinstance(g, dict) and g.get('type'):
        try:
            g = shape(g)
        except Exception:
            return None
    if g is None or getattr(g, 'is_empty', False):
        return None
    try:
        x0, y0, x1, y1 = g.bounds
        return [float(x0), float(y0), float(x1), float(y1)]
    except Exception:
        return None


def bbox_struct(bb):
    if not bb:
        return None
    return {'xmin': bb[0], 'ymin': bb[1], 'xmax': bb[2], 'ymax': bb[3]}


def geo_metadata(bbox=None, types=('Polygon', 'MultiPolygon')):
    """GeoParquet 1.1 `geo` object (JSON-serialisable)."""
    col = {'encoding': 'WKB', 'geometry_types': list(types),
           'crs': CRS84,
           'covering': {'bbox': {'xmin': ['bbox', 'xmin'], 'ymin': ['bbox', 'ymin'],
                                 'xmax': ['bbox', 'xmax'], 'ymax': ['bbox', 'ymax']}}}
    if bbox:
        col['bbox'] = list(bbox)
    return {'version': '1.1.0', 'primary_column': 'geometry', 'columns': {'geometry': col}}


def with_geo_metadata(table, bbox=None, types=('Polygon', 'MultiPolygon')):
    import pyarrow as pa
    meta = dict(table.schema.metadata or {})
    meta[b'geo'] = json.dumps(geo_metadata(bbox, types), separators=(',', ':')).encode('utf-8')
    return table.replace_schema_metadata(meta)
