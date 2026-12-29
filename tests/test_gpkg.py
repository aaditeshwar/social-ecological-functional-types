"""GeoPackage reader and the waterbody-layer download fallback."""
import json, os, sqlite3, tempfile, unittest
from unittest import mock

from shapely.geometry import Polygon


def _write_gpkg(path, feats, srs=4326, envelope=False):
    import struct
    from shapely import wkb
    con = sqlite3.connect(path)
    c = con.cursor()
    c.execute('CREATE TABLE gpkg_spatial_ref_sys (srs_name TEXT, srs_id INTEGER, organization TEXT, organization_coordsys_id INTEGER, definition TEXT)')
    c.execute("INSERT INTO gpkg_spatial_ref_sys VALUES ('WGS 84', 4326, 'EPSG', 4326, '')")
    c.execute('CREATE TABLE gpkg_geometry_columns (table_name TEXT, column_name TEXT, geometry_type_name TEXT, srs_id INTEGER, z INTEGER, m INTEGER)')
    c.execute("INSERT INTO gpkg_geometry_columns VALUES ('swb', 'geom', 'POLYGON', ?, 0, 0)", (srs,))
    c.execute('CREATE TABLE swb (fid INTEGER PRIMARY KEY, geom BLOB, UID TEXT, area_ored REAL)')
    for i, (uid, area, g) in enumerate(feats):
        if envelope:
            x0, y0, x1, y1 = g.bounds
            head = b'GP' + bytes([0, 0x03]) + struct.pack('<i', srs) + struct.pack('<4d', x0, x1, y0, y1)
        else:
            head = b'GP' + bytes([0, 0x01]) + struct.pack('<i', srs)
        c.execute('INSERT INTO swb VALUES (?, ?, ?, ?)', (i + 1, head + wkb.dumps(g), uid, area))
    con.commit(); con.close()


SQ = Polygon([(85.0, 26.0), (85.001, 26.0), (85.001, 26.001), (85.0, 26.001)])


class Reader(unittest.TestCase):
    def test_round_trip(self):
        from seft.gpkg import read_gpkg
        for env in (False, True):
            with tempfile.TemporaryDirectory() as d:
                p = os.path.join(d, 'x.gpkg')
                _write_gpkg(p, [('3887374', 0.3, SQ)], envelope=env)
                fc = read_gpkg(p)
                self.assertEqual(len(fc['features']), 1)
                f = fc['features'][0]
                self.assertEqual(f['properties'], {'UID': '3887374', 'area_ored': 0.3})
                self.assertEqual(f['geometry']['type'], 'Polygon')
                self.assertAlmostEqual(f['geometry']['coordinates'][0][1][0], 85.001)

    def test_other_srs_refused(self):
        from seft.gpkg import read_gpkg
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, 'x.gpkg')
            _write_gpkg(p, [('1', 0.3, SQ)], srs=32644)
            with self.assertRaises(ValueError):
                read_gpkg(p)


class Fallback(unittest.TestCase):
    def test_download_when_wfs_fails(self):
        from seft.wb import layers as L
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, 'x.gpkg')
            _write_gpkg(p, [('3887374', 0.3, SQ)])
            blob = open(p, 'rb').read()

        class R:
            def __init__(self, js=None, content=b''):
                self._js, self.content = js, content
            def json(self):
                return self._js

        listing = {'data': {'layers': [
            {'layer_name': 'surface_waterbodies_muzaffarpur_purbi_muzaffarpur', 'layer_url': 'https://x/wb', 'format': 'gpkg'},
            {'layer_name': 'waterbodies_zoi_muzaffarpur_purbi_muzaffarpur', 'layer_url': 'https://x/zoi', 'format': 'gpkg'}]}}

        def fake_get(url, params, **k):
            return R(listing) if 'get_generated_layer_urls' in url else R(content=blob)

        with mock.patch.object(L, 'wfs', side_effect=RuntimeError('HTTP 404')), \
             mock.patch('seft.fetch._get', side_effect=fake_get), mock.patch('seft.fetch._key', return_value='k'):
            doc = L.layers_document('Bihar', 'Muzaffarpur', 'Purbi Muzaffarpur')
        self.assertEqual(doc['source'], 'layers-download')
        self.assertTrue(doc['layers'][0].startswith('download:surface_waterbodies_'))
        self.assertEqual(len(doc['waterbodies']), 1)
        self.assertTrue(doc['waterbodies'][0].get('bbox'))
