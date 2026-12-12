import json
from pathlib import Path
import tempfile
import unittest
import xml.etree.ElementTree as ET

import numpy as np
from PIL import Image

from tools import venus_magellan as venus
from tools import venus_profiles as profiles

if __package__:
    from .test_venus_assets import cube_elevation
else:
    from test_venus_assets import cube_elevation


MOD = Path(__file__).resolve().parents[1] / "Mod"
MAPS = MOD / venus.FOLDER


class MagellanTests(unittest.TestCase):
    def test_incompatible_heightmap_cannot_disable_the_game_pruning_tree(self):
        with tempfile.TemporaryDirectory() as work:
            with self.assertRaisesRegex(ValueError, "2048"):
                venus.build(Path(work), Path(work), size=4096)

    def test_bad_source_cannot_replace_the_delivered_maps(self):
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            (folder / "gsdr_sinus.img").write_bytes(b"truncated")
            with self.assertRaisesRegex(ValueError, "Taille"):
                venus.source_file(folder, "gsdr_sinus.img", False)
            with self.assertRaises(FileNotFoundError):
                venus.source_file(folder, "mosaic_allstereo.img", False)

    def test_stereo_radius_projection_and_coverage(self):
        raw = np.full((300, 300), 11400.0, np.float32)
        raw[:, :90] = -3.402823e38
        raw[:, -6:] = np.nan
        weighted, confidence = venus.reduce_stereo(raw)
        self.assertTrue(np.all(np.isfinite(weighted)))
        self.assertAlmostEqual(float(weighted[50, 50]), 400, places=3)
        self.assertEqual(confidence[50, 0], 0)
        self.assertEqual(confidence[50, -1], 0)
        self.assertTrue(0 < confidence[50, 31] < 1)
        cx = np.array([0, 31, 50, 105], dtype=float)
        lon = ((cx + 0.5) * 1800 + venus.STEREO_ORIGIN[0]) / venus.STEREO_RADIUS
        lat = np.full(cx.shape, (venus.STEREO_ORIGIN[1] - 50.5 * 1800) / venus.STEREO_RADIUS)
        result = venus.blend_stereo(np.full(cx.shape, 100.0), (weighted, confidence), lat, lon)
        np.testing.assert_allclose(result[[0, 2, 3]], [100, 400, 100])
        self.assertTrue(100 < result[1] < 400)
        np.testing.assert_allclose(venus.stereo_coordinates(lat, lon + 2 * np.pi)[1], cx, atol=1e-10)

    def test_rock_classes_respond_to_physical_features(self):
        zeros = np.zeros(8, np.float32)
        masks = {k: zeros.copy() for k in venus.maps.LAYERS}
        for i, key in enumerate(("flow", "plain", "mountain", "tessera", "rift")):
            masks[key][[1, 2, 4, 5, 7][i]] = 1
        broad = zeros.copy()
        broad[2] = 1
        ids = venus.geology.material_ids(np.array([0, 0, 0, 0, 4500, 2800, 9050, 1800]),
                                         np.array([0, 0, 0.019, 0.07, 0.01, 0.09, 0.05, 0.27]),
                                         np.array([0, 0, 0, 0.2, 0, 0, 0, 0]),
                                         np.array([3, 0.6, 1, 3, 3, 6, 4, 4]), masks,
                                         (broad, zeros, zeros), zeros, np.arange(8) == 6, zeros)
        np.testing.assert_array_equal(ids, np.arange(10, 81, 10))

    def test_interpolation_excludes_missing_radar_samples_and_keeps_fractions(self):
        source = np.array([[0, 52], [21, 0]], dtype=np.uint8)
        dn, weight = venus.geology.normalized_sample(source, [0.5, 0], [0.5, 0])
        np.testing.assert_allclose(dn, [36.5, 0])
        np.testing.assert_allclose(weight, [0.5, 0])
        np.testing.assert_allclose(venus.fill_roughness(dn, weight), 3.55)
        np.testing.assert_allclose(venus.fill_roughness(np.zeros(4), np.zeros(4)), 2.6)
        wrapped, _ = venus.geology.normalized_sample(source, [0, 0], [-0.5, 1.5], wrap=True)
        np.testing.assert_allclose(wrapped, [52, 52])

    def test_physical_bounds_and_structures_respect_observed_depth(self):
        g = venus.geology
        heights = np.array([-3000, -2999, 0, 11999, 12000], dtype=float)
        h = g.bounded_elevation(heights, np.array([-400, -400, 0, 500, 300]))
        self.assertTrue(np.all(np.diff(h) >= 0))
        np.testing.assert_allclose(h[[0, 2, 4]], [-3000, 0, 12000])
        impact = g.Landform(0, 0, 105, "double-ring basin", "Cleopatra")
        r = np.array([0.0, 0.51, 0.7, 1.0, 1.9])
        fresh = g.structure_profile(g.Structure(impact, None, 0.01, 20, 0), r)
        measured = g.structure_profile(g.Structure(impact, None, 0.01, 20, 2500), r)
        self.assertGreater(fresh[3] - fresh[0], 2400)
        self.assertGreater(fresh[1], fresh[0])
        self.assertLess(abs(measured[3] - measured[0]), 1)
        self.assertLess(abs(fresh[-1]), 1)

    def test_isolated_step_is_softened_without_flattening_neighboring_plains(self):
        terrain = np.zeros((31, 31), np.float32)
        terrain[15, 15] = 11000
        terrain[0] = 310
        mass = terrain.sum()
        venus.geology.soften_steps(terrain, 2048)
        self.assertAlmostEqual(terrain.sum(), mass, delta=0.01)
        self.assertLess(terrain.max(), 7000)
        self.assertTrue(np.all(terrain[0] == 310))
        self.assertFalse(terrain[1:12].any())

    def test_volcanic_flow_is_limited_to_the_surveyed_edifice(self):
        g = venus.geology
        size = 161
        vectors = venus.base.face_vectors("back", size, halo=g.MARGIN)
        relief = np.zeros_like(vectors[0])
        masks = {"flow": relief.copy(), "volcano": np.ones_like(relief)}
        masks["volcano"][:, :len(relief)//2] = 0
        volcano = g.Landform(0, 0, 320, "large")
        feature = g.Structure(volcano, np.array([0, 0, 1]), 0.125, 20, 0)
        caldera, ejecta = g.apply_structures("back", size, vectors, [feature], relief,
                                             np.zeros_like(relief), masks)
        self.assertGreater(masks["flow"].max(), 0.95)
        self.assertGreater(relief.max(), 70)
        self.assertFalse(relief[masks["volcano"] == 0].any())
        self.assertFalse(caldera.any() or ejecta.any())

    def test_oriented_folds_and_reproducibility(self):
        g = venus.geology
        vectors = venus.base.face_vectors("up", 160, halo=g.MARGIN)
        a = g.spherical_noise(vectors, 39, 3)
        b = g.spherical_noise(vectors, 39, 3)
        np.testing.assert_array_equal(a, b)
        self.assertLess(abs(np.corrcoef(a[:, :-35].ravel(), a[:, 35:].ravel())[0, 1]), 0.18)
        # Avec des lignes nord-sud la rugosité doit être plus faible le long des plis.
        radar = np.tile(np.sin(np.arange(a.shape[1]) * 0.5), (len(a), 1)) * 30 + 125
        along, across, _ = g.guided_folds(radar.astype(np.float32), np.ones_like(a), a)
        self.assertLess(np.diff(along, axis=0).std(), np.diff(along, axis=1).std())
        self.assertLess(np.diff(across, axis=1).std(), np.diff(across, axis=0).std())
        masks = {key: np.zeros_like(a) for key in venus.maps.LAYERS}
        terrain = np.full_like(a, 2100)
        noise = [g.spherical_noise(vectors, k, k) for k in [6, 18, 39]]
        args = (terrain, np.full_like(a, 2.1), masks, (radar, np.ones_like(a)), noise)
        plain = g.local_relief(*args)[0]
        masks["tessera"].fill(1)
        folded = g.local_relief(*args)[0]
        self.assertLess(abs(folded.mean()), 0.1)
        self.assertGreater(folded.std(), 4 * plain.std())
        np.testing.assert_array_equal(folded, g.local_relief(*args)[0])

    def test_one_visible_venus_and_two_loadable_legacy_definitions(self):
        definitions = {}
        for file in (MOD / "Data").glob("*.sbc"):
            for node in ET.parse(file).findall("Definition"):
                if node.findtext("Id/TypeId") == "PlanetGeneratorDefinition":
                    key = node.findtext("Id/SubtypeId")
                    self.assertNotIn(key, definitions)
                    definitions[key] = node
        self.assertEqual(set(definitions), {"DonJVenus", "DonJVenusRelief", MAPS.name})
        self.assertEqual([n.findtext("DisplayName") for n in definitions.values()
                          if n.findtext("Public", "true") == "true"], ["Venus"])
        for name, node in definitions.items():
            self.assertEqual(node.findtext("FolderName"), name)
            self.assertTrue((MAPS.parent / name / "front.png").exists())
            self.assertNotEqual(node.get("Enabled"), "false")
        hills = definitions[MAPS.name].find("HillParams")
        self.assertAlmostEqual(float(hills.get("Min")) * 6051000, -3000)
        self.assertAlmostEqual(float(hills.get("Max")) * 6051000, 12000)
        planet = definitions[MAPS.name]
        self.assertAlmostEqual(float(planet.findtext("GravityFalloffPower")), 10.15)
        steps = planet.find("MesherPostprocessing/PostprocessingSteps/Step")
        self.assertEqual(steps.get("ForPhysics"), "true")
        self.assertEqual([s.get("FromLod") for s in steps.findall("LodSettings/Settings")], ["0", "1", "2"])


class DeliveredMagellanTests(unittest.TestCase):
    def test_site_profiles_and_summit_in_all_directions(self):
        heights = profiles.load_heights(MAPS, revised=True)

        def ring(lat, lon, radius):
            bearings = np.arange(24) * np.pi / 12
            return np.array([cube_elevation(heights, lat + radius * np.sin(angle) / 105.61,
                                            lon + radius * np.cos(angle) / (105.61 * np.cos(np.radians(lat))))
                             for angle in bearings])

        # Le plancher de la caldeira est bien au sommet et non sur le flanc sud.
        center = cube_elevation(heights, 0.9, 194.6)
        rim = ring(0.9, 194.6, 15)
        self.assertGreater(np.median(rim) - center, 450)
        self.assertGreater(np.mean(rim > center), 0.9)
        bottom = np.median(ring(65.815, 7.077, 9))
        self.assertGreater(np.median(ring(65.815, 7.077, 52.5)) - bottom, 1600)
        self.assertGreater(np.median(ring(65.815, 7.077, 27)) - bottom, 350)
        self.assertLess(cube_elevation(heights, 20.15, 281.58), -1000)
        # Le bord oriental de la coupe à 1,6 km quitte la plaine de Lakshmi.
        # Je teste le plateau sur 600 m et son raccord aux contreforts séparément.
        plateau = profiles.altitudes(heights, profiles.transect(68.6, 339.3))
        self.assertLess(np.ptp(plateau[np.abs(profiles.DISTANCES) <= 300]), 5)
        self.assertGreater(plateau.max() - plateau[len(plateau) // 2], 8)
        for lat, lon, low, high in [(65.2, 3.3, 25, 55), (-14.8, 154.8, 21, 65),
                                     (-25.5, 0.3, 12, 45)]:
            profile = profiles.altitudes(heights, profiles.transect(lat, lon))
            self.assertTrue(low < np.ptp(profile) < high, (lat, lon, np.ptp(profile)))

    def test_all_faces_edges_materials_and_landmarks(self):
        manifest = json.loads((MAPS / "provenance.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["vertical_exaggeration"], 1.0)
        self.assertEqual(manifest["heightmap_resolution"], 8 * 4 ** 4)
        self.assertEqual(len(manifest["files"]), 12)
        self.assertEqual(set(manifest["sources"]), set(venus.SOURCES))
        self.assertEqual(manifest["relief"]["craters"], 961)
        self.assertEqual(manifest["relief"]["volcanoes"], 849)
        self.assertEqual(manifest["relief"]["calderas"], 97)
        self.assertEqual(manifest["relief"]["max_local_gain"], 2.5)
        counts = np.zeros(256, dtype=np.int64)
        heights = {}
        edges = {}
        size = manifest["heightmap_resolution"]
        for face in venus.base.FACE_NAMES:
            images = []
            for suffix, mode in ((".png", "I;16"), ("_mat.png", "RGB")):
                path = MAPS / (face + suffix)
                self.assertEqual(venus.base.sha256_file(path), manifest["files"][path.name])
                with Image.open(path) as image:
                    self.assertEqual(image.mode, mode)
                    self.assertEqual(image.size, (size, size))
                    images.append(np.asarray(image))
            h, material = images
            heights[face] = h
            self.assertFalse(np.any(material[:, :, 1:]))
            counts += np.bincount(material[:, :, 0].ravel(), minlength=256)
            for start in range(0, size, 128):
                vectors = venus.base.face_vectors(face, size, start, 128)
                mask = np.zeros((128, size), dtype=bool)
                mask[:, [0, -1]] = True
                if start == 0:
                    mask[0] = True
                if start == size - 128:
                    mask[-1] = True
                directions = np.rint(np.stack([v[mask] for v in vectors], axis=1) * 1e9).astype(np.int64)
                for (i, j), xyz in zip(np.argwhere(mask), directions):
                    pair = (h[start+i, j], material[start+i, j, 0])
                    self.assertEqual(edges.setdefault(tuple(xyz), pair), pair, (face, i+start, j))
        self.assertEqual(len(edges), 12 * (size - 2) + 8)
        self.assertEqual(set(np.flatnonzero(counts)), set(range(10, 81, 10)))
        self.assertTrue(0.35 < counts[10] / counts.sum() < 0.65)
        self.assertGreater(counts[70], 5000)
        self.assertEqual(manifest["pixels_by_material"], {str(i): int(n) for i, n in enumerate(counts) if n})
        for latitude, longitude, reference in [(65.2, 3.3, 10416), (68.6, 339.3, 4549), (0.5, 194.6, 9143)]:
            altitude = cube_elevation(heights, latitude, longitude)
            self.assertAlmostEqual(altitude, reference, delta=600)
        top = max(int(face.max()) for face in heights.values()) * 15000 / 65535 - 3000
        self.assertTrue(105 < top * 60000 / 6051000 <= 119)


if __name__ == "__main__":
    unittest.main()
