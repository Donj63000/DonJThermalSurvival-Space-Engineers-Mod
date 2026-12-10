import json
from pathlib import Path
import unittest
import xml.etree.ElementTree as ET

import numpy as np
from PIL import Image

from tools import venus_relief as relief


DATA = Path(__file__).resolve().parents[1] / "Mod/Data"
BASE = DATA / "PlanetDataFiles/DonJVenus"
MAPS = BASE.with_name("DonJVenusRelief")


class VenusReliefTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.definition = ET.parse(DATA / "DonJVenusRelief.sbc").find("Definition")
        cls.manifest = json.loads((MAPS / "provenance.json").read_text(encoding="utf-8"))

    def test_original_and_relief_are_independent_with_same_gravity_and_ceiling(self):
        original = ET.parse(DATA / "PlanetGeneratorDefinitions.sbc").find("Definition")
        self.assertEqual(self.definition.findtext("Id/SubtypeId"), MAPS.name)
        self.assertEqual(self.definition.findtext("FolderName"), MAPS.name)
        self.assertEqual(original.findtext("FolderName"), BASE.name)
        for field in ("SurfaceGravity", "Atmosphere/Breathable", "Atmosphere/OxygenDensity",
                      "PersistentWeather", "DefaultSurfaceTemperature"):
            self.assertEqual(self.definition.findtext(field), original.findtext(field))
        hills = self.definition.find("HillParams")
        low, high = [float(hills.get(name)) * 6051000 for name in ("Min", "Max")]
        self.assertAlmostEqual(low, relief.MINIMUM, places=5)
        self.assertAlmostEqual(high, relief.MAXIMUM, places=5)
        ceiling = high * float(self.definition.findtext("Atmosphere/LimitAltitude"))
        self.assertAlmostEqual(ceiling, 200000.0, places=4)
        self.assertEqual(self.manifest["source_manifest_sha256"], relief.sha256_file(BASE / "provenance.json"))
        self.assertEqual(self.manifest["visual_range_m"], [low, high])

    def test_maps_match_manifest_and_all_cube_seams(self):
        manifest = self.manifest["files"]
        self.assertEqual(len(manifest), 12)
        edges = {}
        counts = {}
        occurrences = np.zeros(256, dtype=np.int64)
        lo, hi = 65535, 0
        for face in relief.FACE_NAMES:
            maps = []
            for suffix, mode in [(".png", "I;16"), ("_mat.png", "RGB")]:
                path = MAPS / (face + suffix)
                self.assertEqual(relief.sha256_file(path), manifest[path.name])
                with Image.open(path) as image:
                    self.assertEqual(image.mode, mode)
                    self.assertEqual(image.size, (2048, 2048))
                    maps.append(np.asarray(image))
            h, mat = maps
            self.assertFalse(np.any(mat[:, :, 1:]))
            lo, hi = min(lo, int(h.min())), max(hi, int(h.max()))
            occurrences += np.bincount(mat[:, :, 0].ravel(), minlength=256)
            for row in range(0, 2048, 128):
                mask = np.zeros((128, 2048), dtype=bool)
                mask[:, [0, -1]] = True
                if row == 0:
                    mask[0] = True
                if row == 1920:
                    mask[-1] = True
                vectors = relief.face_vectors(face, 2048, row, 128)
                keys = np.rint(np.stack([v[mask] for v in vectors], axis=1) * 1e9).astype(np.int64)
                for (i, j), xyz in zip(np.argwhere(mask), keys):
                    key = tuple(xyz)
                    record = int(h[i + row, j]), int(mat[i + row, j, 0])
                    self.assertEqual(edges.setdefault(key, record), record)
                    counts[key] = counts.get(key, 0) + 1
        self.assertEqual(list(counts.values()).count(2), 12 * 2046)
        self.assertEqual(list(counts.values()).count(3), 8)
        self.assertEqual(len(edges), 12 * 2046 + 8)
        self.assertEqual(set(np.flatnonzero(occurrences)), set(range(10, 81, 10)))
        self.assertTrue(0 < lo < hi < 65535)
        self.assertGreater((hi - lo) * 38000 / 65535 / 100.85, 300.0)

    def test_physical_pixels_and_procedural_features_match_the_delivered_terrain(self):
        for face in relief.FACE_NAMES:
            with Image.open(BASE / (face + ".png")) as image:
                original = np.asarray(image) * (15000.0 / 65535.0) - 3000.0
            with Image.open(MAPS / (face + ".png")) as image:
                visual = np.asarray(image)
            for row in (0, 490, 986, 1420, 1990):
                vectors = relief.face_vectors(face, 2048, row, 58)
                expected = relief.uplift(original[row:row + 58]) + relief.landforms(*vectors)
                np.testing.assert_array_equal(relief.encode(expected), visual[row:row + 58])

    def test_rift_and_caldera_have_depth_and_vent_is_volcanic(self):
        xy = np.deg2rad([288.0, 288.8, 194.6, 194.94])
        lat = np.deg2rad([0.0, 0.0, 0.5, 0.5])
        displacement = relief.landforms(np.cos(lat) * np.sin(xy), np.sin(lat), np.cos(lat) * np.cos(xy))
        self.assertGreater(displacement[1] - displacement[0], 3000)
        self.assertGreater(displacement[3] - displacement[2], 2700)
        with Image.open(MAPS / "front_mat.png") as image:
            self.assertEqual(image.getpixel((1290, 1014)), (70, 0, 0))

    def test_bad_heights_cannot_wrap(self):
        for value in (-8001.0, 30001.0, np.inf, np.nan):
            with self.assertRaises(ValueError):
                relief.encode(np.array([value]))


if __name__ == "__main__":
    unittest.main()
