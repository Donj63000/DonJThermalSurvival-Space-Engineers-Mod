import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET

import numpy as np

from tools import venus_profiles as profiles


class VenusProfileTests(unittest.TestCase):
    def test_eastward_great_circles_on_a_120_km_planet(self):
        x, y, z = profiles.transect(0, 180).T
        np.testing.assert_allclose(np.arcsin(-x) * 60000, profiles.DISTANCES, atol=1e-8)
        np.testing.assert_allclose(y, 0)
        self.assertTrue(np.all(z < 0))
        for _, _, lat, lon in profiles.SITES:
            path = profiles.transect(lat, lon)
            center = path[len(path) // 2]
            self.assertAlmostEqual(np.rad2deg(np.arcsin(center[1])), lat)
            self.assertAlmostEqual(np.rad2deg(np.arctan2(center[0], center[2])) % 360, lon)
            np.testing.assert_allclose(np.linalg.norm(path, axis=1), 1)

    def test_orientation_of_all_faces_edges_and_altitude_scale(self):
        # Une fonction continue de la direction permet de détecter les rotations
        # et inversions de carte, même lors d'une traversée des arêtes du cube.
        directions = []
        heights = {}
        for face in profiles.base.FACE_NAMES:
            vectors = np.stack(profiles.base.face_vectors(face, 17), axis=-1)
            directions.append(vectors.reshape(-1, 3))
            heights[face] = profiles.base.encode_elevation(vectors @ [1000, 2000, 3500] + 4500)
        points = np.concatenate(directions)
        expected = (points @ [1000, 2000, 3500] + 4500) * (60000 / 6051000)
        np.testing.assert_allclose(profiles.altitudes(heights, points), expected, atol=0.0012)

    def test_interpolation_retains_subpixel_heights(self):
        heights = {"back": np.array([[0, 65535], [0, 65535]], dtype=np.uint16)}
        actual = profiles.altitudes(heights, np.array([[0., 0., 1.], [0.5, 0., 1.]]))
        np.testing.assert_allclose(actual, np.array([4500, 8250]) * (60000 / 6051000))

    def test_wrong_edition_or_changed_map_aborts_the_comparison(self):
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            manifest = {
                "planet_subtype": "DonJVenusReliefs", "reference_radius_m": 6051000,
                "height_range_m": [-3000, 12000], "heightmap_resolution": 2048,
                "heightmap_bits": 16, "vertical_exaggeration": 1, "files": {"front.png": "invalid"},
            }
            path = folder / "provenance.json"
            path.write_text(json.dumps(manifest), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Édition"):
                profiles.compare(folder, folder)
            manifest["geology"] = {"dataset": "Venus GIS"}
            path.write_text(json.dumps(manifest), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Édition"):
                profiles.load_heights(folder, revised=False)
            (folder / "front.png").write_bytes(b"partial")
            with self.assertRaisesRegex(ValueError, "incohérente"):
                profiles.load_heights(folder, revised=True)
            manifest["relief"] = {"max_local_gain": 2.5}
            path.write_text(json.dumps(manifest), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "incohérente"):
                profiles.load_heights(folder, revised=False)
            manifest["relief"]["max_local_gain"] = 5.0
            path.write_text(json.dumps(manifest), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "incohérente"):
                profiles.load_heights(folder, revised=False)
            manifest["relief"]["max_local_gain"] = 7.0
            path.write_text(json.dumps(manifest), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Édition"):
                profiles.load_heights(folder, revised=False)

    def test_equal_terrain_is_never_labelled_as_a_change(self):
        faces = {name: np.zeros((3, 3), dtype=np.uint16) for name in profiles.base.FACE_NAMES}
        with patch.object(profiles, "load_heights", return_value=faces):
            with self.assertRaisesRegex(ValueError, "mêmes cartes"):
                profiles.compare(Path("before"), Path("after"))

    def test_diagram_uses_common_scales_and_both_series_per_site(self):
        previous = profiles.DISTANCES * 0.01
        current = profiles.DISTANCES * 0.025
        sites = [(name, kind, previous + i, current + i) for i, (name, kind, _, _) in enumerate(profiles.SITES)]
        svg = ET.fromstring(profiles.diagram(sites))
        lines = svg.findall(".//{*}polyline")
        self.assertEqual(len(lines), 16)
        self.assertIn("16,0  →  40,0 m", "".join(svg.itertext()))
        for i, line in enumerate(lines):
            points = np.array([pair.split(",") for pair in line.get("points").split()], float)
            self.assertEqual(points.shape, (len(previous), 2))
            np.testing.assert_allclose(points[[0, -1], 0], [70, 646])
            self.assertTrue(np.all((points[:, 1] >= 94) & (points[:, 1] <= 254)))
            self.assertAlmostEqual(np.ptp(points[:, 1]), (40 if i % 2 == 0 else 16) * 40 / 15, delta=0.11)


if __name__ == "__main__":
    unittest.main()
