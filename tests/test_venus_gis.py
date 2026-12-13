import hashlib
import json
import math
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import numpy as np

from tools import venus_gis as gis


SOURCE = Path(__file__).resolve().parents[1] / "artifacts/venus-maps/Geojson.zip"


def rectangle(west, south, east, north):
    return [[west, south], [east, south], [east, north], [west, north], [west, south]]


def feature(kind, coordinates, properties=None):
    return {"type": "Feature", "properties": properties or {},
            "geometry": {"type": kind, "coordinates": coordinates}}


def write_catalogue(path):
    # L'îlot est déjà dessiné lorsque le polygone suivant l'entoure d'un trou.
    island = rectangle(178, -2, -178, 2)
    border = rectangle(160, -15, -160, 15)
    hole = rectangle(-172, -8, 172, 8)
    shell = feature("MultiPolygon", [[island], [border, hole], [rectangle(40, -30, 50, -20)]])
    footprint = np.deg2rad(rectangle(12, 24, 28, 36)) * 6051000.0
    volcano = feature("Polygon", [footprint.tolist()],
                      {"Lat_Center": 30, "Lon_Center": 20, "Height_km": 1.8, "Diam_Geo": 380})
    crater = feature("Point", [-2, 45], {"Diam km": "30.4", "Type": None, "Subtype": "irregular",
                                         "Name": "Test", "Degradatio": "f1 slightly fractured"})
    caldera = feature("Point", [-50, -38], {"Diam min w": "60", "Diam max /": "100", "Confidence": "?"})
    entries = {gis.CRATERS: crater, gis.CALDERAS: caldera}
    for key, names in gis.LAYERS.items():
        for name in names:
            if key in gis.LINES:
                # Deux notations distinctes pour le même franchissement du méridien.
                entries[name] = feature("LineString", [[176, 12], [-176 if key == "wrinkle" else 184, 12]])
            else:
                entries[name] = volcano if name in gis.VOLCANOES else shell
    with ZipFile(path, "w") as archive:
        for name, item in entries.items():
            contents = json.dumps({"type": "FeatureCollection", "features": [item]})
            archive.writestr("geojson/" + name + ".geojson", contents)


class VenusGISTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / "Geojson.zip"
            write_catalogue(path)
            data = path.read_bytes()
            with patch.multiple(gis, WIDTH=720, GIS_BYTES=len(data), GIS_SHA256=hashlib.sha256(data).hexdigest()):
                cls.maps = gis.VenusGIS(path)

    def test_antimeridian_hole_island_and_disconnected_polygon(self):
        lat = np.deg2rad([0, 0, 0, 0, 0, 0, 0, -25, -25, 90, -90])
        lon = np.deg2rad([0, 166, -166, 175, -175, 180, -180, 45, 405, 0, 0])
        data = self.maps.sample(lat, lon)
        self.assertEqual(set(data), set(gis.LAYERS))
        for key in data.keys() - {"volcano"} - gis.LINES.keys():
            self.assertEqual(data[key].dtype, np.float32)
            np.testing.assert_allclose(data[key], [0, 1, 1, 0, 0, 1, 1, 1, 1, 0, 0], atol=0.02)
        self.assertGreater(float(self.maps.sample(0, math.radians(160))["plain"]), 0)
        self.assertLess(float(self.maps.sample(0, math.radians(160))["plain"]), 1)

    def test_linear_features_cross_the_dateline_without_spanning_the_world(self):
        samples = self.maps.sample(np.deg2rad(12), np.deg2rad([0, -178, 178, 180, -180]))
        np.testing.assert_array_equal(samples["wrinkle"], samples["valley"])
        self.assertEqual(samples["valley"][0], 0)
        self.assertTrue(np.all(samples["wrinkle"][1:] > 0.3))
        with self.assertRaisesRegex(ValueError, "Tracé"):
            gis._draw_line(None, [[12, 4], [13, 118]], 720)

    def test_projected_volcanoes_and_geographic_centres(self):
        weights = self.maps.sample(np.deg2rad([[30], [0]]), np.deg2rad([20, 380, 0]))["volcano"]
        np.testing.assert_allclose(weights, [[1, 1, 0], [0, 0, 0]])
        self.assertEqual({item.kind for item in self.maps.volcanoes}, {"large", "intermediate"})
        volcano = self.maps.volcanoes[0]
        self.assertAlmostEqual(volcano.lat, math.radians(30))
        self.assertAlmostEqual(volcano.lon, math.radians(20))
        self.assertEqual(volcano.diameter_km, 380)
        self.assertEqual(volcano.height_km, 1.8)
        crater, = self.maps.craters
        self.assertEqual((crater.name, crater.kind, crater.diameter_km), ("Test", "irregular", 30.4))
        self.assertEqual(crater.degradation, "f1 slightly fractured")
        self.assertAlmostEqual(crater.lon, math.radians(-2))
        caldera, = self.maps.calderas
        self.assertEqual((caldera.kind, caldera.diameter_km, caldera.uncertain), ("caldera", 80, True))
        self.assertAlmostEqual(caldera.lat, math.radians(-38))
        self.assertEqual(self.maps.metadata["layers"][gis.CALDERAS], 1)
        json.dumps(self.maps.metadata, allow_nan=False)

    def test_invalid_inputs_cannot_be_projected(self):
        for lat, lon in [(math.pi, 0), (0, math.nan), (-math.inf, 0)]:
            with self.assertRaises(ValueError):
                self.maps.sample(lat, lon)
        with self.assertRaisesRegex(ValueError, "Projection"):
            gis._ring_pixels(rectangle(100000, 10, 200000, 20), 720, False)
        with self.assertRaisesRegex(ValueError, "dimensions"):
            gis.Landform(0, 0, -20, "caldera")

    def test_source_integrity_checked_before_reading_any_geometry(self):
        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / "Geojson.zip"
            path.write_bytes(b"bad")
            with self.assertRaisesRegex(ValueError, "Taille"):
                gis.VenusGIS(path)
            with patch.object(gis, "GIS_BYTES", 3), self.assertRaisesRegex(ValueError, "Empreinte"):
                gis.VenusGIS(path)

    @unittest.skipUnless(SOURCE.exists(), "Le catalogue source facultatif de Venus GIS est absent.")
    def test_real_catalogue_landmarks_and_counts(self):
        maps = gis.VenusGIS(SOURCE)
        self.assertEqual((len(maps.craters), len(maps.volcanoes), len(maps.calderas)), (961, 849, 97))
        self.assertEqual(sum(site.uncertain for site in maps.calderas), 14)
        self.assertEqual(maps.metadata["layers"][gis.LINES["wrinkle"][0]], 66031)
        self.assertEqual(sum(maps.metadata["layers"][key] for key in gis.LINES["valley"]), 332)
        cleopatra = next(site for site in maps.craters if site.name == "Cleopatra")
        self.assertEqual((cleopatra.kind, cleopatra.diameter_km), ("double-ring basin", 105))
        patera = next(site for site in maps.calderas if site.name == "Vovchok Patera")
        self.assertEqual(patera.diameter_km, 80)
        # Maxwell, Ovda, Alpha, Diana, Lakshmi et le sommet de Maat.
        lat = np.deg2rad([65.2, -2.8, -25.5, -14.8, 68.6, 0.5])
        lon = np.deg2rad([3.3, 85.6, 0.3, 154.8, 339.3, 194.6])
        weights = maps.sample(lat, lon)
        for i, key in enumerate(("mountain", "tessera", "tessera", "rift", "plain", "volcano")):
            self.assertGreater(weights[key][i], 0.95, key)
        self.assertLess(weights["tessera"][-1], 0.05)


if __name__ == "__main__":
    unittest.main()
