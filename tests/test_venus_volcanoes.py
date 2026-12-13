import math
from pathlib import Path
import tempfile
import unittest

import numpy as np

from tools import venus_profiles as profiles, venus_vents as vents


class VenusVolcanoTests(unittest.TestCase):
    def test_catalogue_matches_distributed_sources_and_has_clear_space(self):
        table = vents.ROOT / "Mod" / vents.TABLE
        data = np.array([[float(x) for x in line.strip().rstrip(",").split(",")]
                         for line in table.read_text(encoding="utf-8").splitlines() if line.endswith(",")])
        self.assertEqual(data.shape, (360, 3))
        np.testing.assert_array_equal(data[0], [0.9, 194.6, 3])
        lat, lon = np.radians(data[:, :2]).T
        directions = np.column_stack((np.cos(lat) * np.sin(lon), np.sin(lat), np.cos(lat) * np.cos(lon)))
        separation = np.linalg.norm(directions[:, None, :] - directions[None, :, :], axis=2)
        np.fill_diagonal(separation, np.inf)
        self.assertGreater(separation.min() * profiles.RADIUS, 2100)
        self.assertTrue(np.all(np.histogram(data[:, 1], bins=12, range=(0, 360))[0] > 4))
        with tempfile.TemporaryDirectory() as work:
            output = Path(work) / "sites.cs"
            archive = Path(work) / "source.zip"
            archive.write_bytes(b"incorrect")
            with self.assertRaisesRegex(ValueError, "Empreinte"):
                vents.write_table(archive, output)
            self.assertFalse(output.exists())
            source = vents.ROOT / "artifacts/venus-maps/Geojson.zip"
            if source.is_file():
                self.assertEqual(360, vents.write_table(source, output))
                self.assertEqual(table.read_bytes(), output.read_bytes())

    def test_horizons_across_planet_retain_open_plains_and_pronounced_relief(self):
        # Je répartis les observateurs sur la sphère, sans surpondérer les pôles.
        n = 256
        index = np.arange(n)
        y = 1 - 2 * (index + 0.5) / n
        longitude = index * math.pi * (3 - math.sqrt(5))
        r = np.sqrt(1 - y * y)
        up = np.column_stack((r * np.sin(longitude), y, r * np.cos(longitude)))
        east = np.column_stack((np.cos(longitude), np.zeros(n), -np.sin(longitude)))
        north = np.cross(up, east)
        bearings = np.radians(np.arange(0, 360, 15))[:, None]
        angle = np.arange(0, 1001, 25) / profiles.RADIUS
        axes = north[:, None, :] * np.cos(bearings) + east[:, None, :] * np.sin(bearings)
        directions = up[:, None, None, :] * np.cos(angle[:, None]) + axes[:, :, None, :] * np.sin(angle[:, None])
        heights = profiles.load_heights(vents.ROOT / "Mod" / profiles.FOLDER, revised=True)
        samples = profiles.altitudes(heights, directions.reshape(-1, 3)).reshape(n, len(bearings), len(angle))
        ranges = np.ptp(samples, axis=(1, 2))
        self.assertTrue(35 < np.median(ranges) < 55)
        self.assertTrue(0.08 < np.mean(ranges < 15) < 0.22)
        # Hauteur des crêtes au-dessus de l'œil après correction de la courbure.
        radius = profiles.RADIUS + samples
        sight = np.arctan2(radius * np.cos(angle) - radius[:, :, :1] - 1.7, radius * np.sin(angle))
        headings = np.max(sight[:, :, 10:], axis=2) > np.radians(2)
        self.assertGreater(np.mean(np.sum(headings, axis=1) >= 3), 0.30)
