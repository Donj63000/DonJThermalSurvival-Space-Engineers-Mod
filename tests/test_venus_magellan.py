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

    def test_compression_ridges_and_valleys_have_opposite_profiles(self):
        g = venus.geology
        zero = np.zeros((96, 96), np.float32)
        masks = {key: zero.copy() for key in venus.maps.LAYERS}
        masks["wrinkle"][:, 25] = 0.6
        masks["valley"][:, 68] = 0.6
        plain, _ = g.local_relief(zero, zero, masks, (zero, zero), (zero, zero, zero))
        self.assertGreater(plain[48, 25], 350)
        self.assertLess(plain[48, 68], -700)
        self.assertLess(abs(plain.mean()), 0.001)
        self.assertLess(np.ptp(plain[:, 5:10]), 5)
        masks["plain"].fill(1)
        high, _ = g.local_relief(zero + 4300, zero, masks, (zero, zero), (zero, zero, zero))
        self.assertGreater(high[48, 25], 0)
        self.assertLess(np.ptp(high), 0.4 * np.ptp(plain))

    def test_fault_blocks_and_lava_front_are_not_rounded_hills(self):
        g = venus.geology
        x = np.broadcast_to(np.linspace(-1, 1, 121), (67, 121))
        zero = np.zeros_like(x)
        masks = {key: zero.copy() for key in venus.maps.LAYERS}
        masks["rift"].fill(1)
        faults = g.tectonic_relief(x, zero, masks, zero, zero, zero)
        # Le fond plat du fossé est nettement sous les deux lèvres.
        self.assertGreater(min(faults[33, 33], faults[33, 87]) - faults[33, 60], 900)
        self.assertLess(np.ptp(faults[33, 58:63]), 150)
        masks["rift"].fill(0)
        noise = (zero, x, zero)
        plain = g.local_relief(zero, zero, masks, (zero, zero), noise)[0]
        masks["flow"].fill(1)
        lava = g.local_relief(zero, zero, masks, (zero, zero), noise)[0]
        self.assertGreater(np.ptp(lava), 3 * np.ptp(plain))
        self.assertLess(np.ptp(lava[:, :8]), 2)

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
    def test_viewpoints_have_distinct_silhouettes_at_eye_level(self):
        import re
        code = (MOD / "Data/Scripts/DonJThermal/Core/VenusReliefs.cs").read_text(encoding="utf-8")
        sites = re.findall(r'new Site\("([^"]+)".*?"Cap (\d+)° [^"]+", ([-.\d]+), ([-.\d]+)\)', code)
        self.assertEqual(len(sites), 3)
        heights = profiles.load_heights(MAPS, revised=True)
        distances = np.arange(0, 801, 25)
        for name, cap, lat, lon in sites:
            center = profiles.transect(float(lat), float(lon), [0])[0]
            angle = np.radians(float(lon))
            east = np.array([np.cos(angle), 0, -np.sin(angle)])
            north = np.cross(center, east)

            def sight(bearing):
                direction = np.sin(np.radians(bearing)) * east + np.cos(np.radians(bearing)) * north
                arc = distances[:, None] / profiles.RADIUS
                h = profiles.altitudes(heights, center * np.cos(arc) + direction * np.sin(arc))
                # Je retire la courbure et place le regard à 1,90 m du sol.
                z = h - h[0] - 1.9 - distances**2 / (2 * profiles.RADIUS)
                return np.degrees(np.arctan(z[1:] / distances[1:]))

            a = sight(float(cap))
            if name.startswith("Panorama"):
                self.assertGreater(a[5:12].max(), a[:5].max() + 2)
                self.assertGreater(a[12:23].max(), a[5:12].max() + 2)
            elif name.startswith("Gorge"):
                for flank in (-60, 60):
                    self.assertGreater(sight(float(cap) + flank)[5:12].max(), a[5:12].max() + 10)
            else:
                self.assertTrue(name.startswith("Dalles"))
                self.assertLess(a.max(), 3)

    def test_plains_and_steep_terrain_coexist_across_the_whole_planet(self):
        # J'échantillonne chaque huitième pixel avec ses voisins immédiats.
        # La pondération corrige la surreprésentation des coins du cube.
        totals = np.zeros(4)
        size = 2048
        axis = np.arange(1, size - 1, 8)
        y, x = np.meshgrid(axis, axis, indexing="ij")
        u, v = 2 * x / (size - 1) - 1, 2 * y / (size - 1) - 1
        d = 1 + u ** 2 + v ** 2
        area = d ** -1.5
        for face in venus.base.FACE_NAMES:
            with Image.open(MAPS / (face + ".png")) as image:
                data = np.asarray(image).astype(np.float32) * (15000 / 65535) - 3000
            width = (6051000 + data[y, x]) * 4 / (size - 1)
            du = (data[y, x + 1] - data[y, x - 1]) / width
            dv = (data[y + 1, x] - data[y - 1, x]) / width
            gradient = np.sqrt(d * (du ** 2 + dv ** 2 + (du*u + dv*v) ** 2))
            angle = np.degrees(np.arctan(gradient))
            totals += [area.sum(), area[angle < 1].sum(), area[angle > 5].sum(), area[angle > 10].sum()]
        total, quiet, rough, steep = totals
        self.assertGreater(quiet / total, 0.25)
        self.assertGreater(rough / total, 0.10)
        self.assertGreater(steep / total, 0.03)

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
        # Je compare les mêmes coupes de 1,6 km à la version Venera (gain 5).
        # Le sommet de Maxwell garde moins de marge que les basses terres.
        for lat, lon, low, high in [(65.2, 3.3, 50, 64), (-14.8, 154.8, 77, 91),
                                     (-25.5, 0.3, 41, 47), (-2.8, 85.6, 62, 71)]:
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
        self.assertEqual(manifest["relief"]["max_local_gain"], 7.0)
        self.assertEqual(manifest["relief"]["regional_scale"], 1.0)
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
