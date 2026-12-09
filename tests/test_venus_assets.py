import importlib.util
import io
import json
import math
from pathlib import Path
import struct
import tempfile
import unittest
import xml.etree.ElementTree as ET

import numpy as np
from PIL import Image


ROOT = Path(__file__).resolve().parents[1]
MOD = ROOT / "Mod"
MAPS = MOD / "Data/PlanetDataFiles/DonJVenus"
SPEC = importlib.util.spec_from_file_location("build_venus_assets", ROOT / "tools/build_venus_assets.py")
BUILDER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(BUILDER)


def read_dds_levels(path):
    data = Path(path).read_bytes()
    if data[:4] != b"DDS " or data[84:88] != b"DXT5":
        raise ValueError("DDS BC3 attendu.")
    height, width = struct.unpack_from("<II", data, 12)
    mip_count = struct.unpack_from("<I", data, 28)[0]
    offset = 128
    images = []
    for level in range(mip_count):
        length = max(1, (width + 3) // 4) * max(1, (height + 3) // 4) * 16
        header = bytearray(data[:128])
        struct.pack_into("<II", header, 12, height, width)
        struct.pack_into("<I", header, 20, length)
        struct.pack_into("<I", header, 28, 1)
        with Image.open(io.BytesIO(header + data[offset:offset + length])) as image:
            images.append(image.copy())
        offset += length
        width, height = max(1, width // 2), max(1, height // 2)
    if offset != len(data) or images[-1].size != (1, 1):
        raise ValueError("Chaîne DDS tronquée ou incomplète.")
    return images


def cube_elevation(heights, latitude_degrees, longitude_degrees):
    latitude = math.radians(latitude_degrees)
    longitude = math.radians(longitude_degrees)
    x = math.cos(latitude) * math.sin(longitude)
    y = math.sin(latitude)
    z = math.cos(latitude) * math.cos(longitude)
    axis = max(abs(x), abs(y), abs(z))
    x, y, z = x / axis, y / axis, z / axis
    if abs(y) >= abs(x) and abs(y) >= abs(z):
        face, u, v = ("up", -x, -z) if y >= 0 else ("down", x, -z)
    elif abs(x) >= abs(z):
        face, u, v = ("left", -z, -y) if x >= 0 else ("right", z, -y)
    else:
        face, u, v = ("back", x, -y) if z >= 0 else ("front", -x, -y)
    pixels = heights[face]
    column = (u + 1.0) * 0.5 * (pixels.shape[1] - 1)
    row = (v + 1.0) * 0.5 * (pixels.shape[0] - 1)
    r0, c0 = int(row), int(column)
    r1, c1 = min(r0 + 1, pixels.shape[0] - 1), min(c0 + 1, pixels.shape[1] - 1)
    dy, dx = row - r0, column - c0
    value = (int(pixels[r0, c0]) * (1.0 - dy) * (1.0 - dx)
             + int(pixels[r0, c1]) * (1.0 - dy) * dx
             + int(pixels[r1, c0]) * dy * (1.0 - dx)
             + int(pixels[r1, c1]) * dy * dx)
    return -3000.0 + value / 65535.0 * 15000.0


class VenusAssetsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest = json.loads((MAPS / "provenance.json").read_text(encoding="utf-8"))
        cls.definition = ET.parse(MOD / "Data/PlanetGeneratorDefinitions.sbc").getroot().find("Definition")
        cls.heights = {}
        cls.materials = {}
        for face in BUILDER.FACE_NAMES:
            with Image.open(MAPS / (face + ".png")) as image:
                cls.heights[face] = np.asarray(image).copy()
            with Image.open(MAPS / (face + "_mat.png")) as image:
                cls.materials[face] = np.asarray(image).copy()

    def test_assets_match_manifest(self):
        self.assertEqual(len(self.manifest["assets"]), 24)
        for asset in self.manifest["assets"]:
            with self.subTest(path=asset["path"]):
                path = MOD / asset["path"]
                self.assertEqual(path.stat().st_size, asset["bytes"])
                self.assertEqual(BUILDER.sha256_file(path), asset["sha256"])

    def test_maps_are_16_bit_and_materials_are_rgb(self):
        size = self.manifest["heightmap_resolution"]
        self.assertEqual(size, 2048)
        for face in BUILDER.FACE_NAMES:
            with self.subTest(face=face):
                data = (MAPS / (face + ".png")).read_bytes()
                self.assertEqual(data[:8], b"\x89PNG\r\n\x1a\n")
                self.assertEqual(data[24:26], b"\x10\x00")
                self.assertEqual(self.heights[face].shape, (size, size))
                self.assertGreater(np.ptp(self.heights[face].astype(np.int32)), 5000)
                self.assertEqual(self.materials[face].shape, (size, size, 3))
                self.assertTrue(set(np.unique(self.materials[face][:, :, 0])).issubset({10, 30, 50}))
                self.assertFalse(np.any(self.materials[face][:, :, 1:]))

    def test_every_cube_edge_matches_its_neighbor(self):
        edges = (
            ("front", "left", "left", "right", False),
            ("front", "right", "right", "left", False),
            ("front", "top", "up", "bottom", False),
            ("front", "bottom", "down", "bottom", True),
            ("back", "left", "right", "right", False),
            ("back", "right", "left", "left", False),
            ("back", "top", "up", "top", True),
            ("back", "bottom", "down", "top", False),
            ("left", "top", "up", "left", False),
            ("left", "bottom", "down", "right", False),
            ("right", "top", "up", "right", True),
            ("right", "bottom", "down", "left", True)
        )

        def edge(pixels, side):
            if side == "left":
                return pixels[:, 0]
            if side == "right":
                return pixels[:, -1]
            return pixels[0 if side == "top" else -1, :]

        for first, a, second, b, reverse in edges:
            for maps in (self.heights, self.materials):
                with self.subTest(first=first, edge=a, second=second):
                    expected = edge(maps[second], b)
                    if reverse:
                        expected = expected[::-1]
                    np.testing.assert_array_equal(edge(maps[first], a), expected)

    def test_geographic_landmarks_preserve_magellan_elevations(self):
        landmarks = (
            ("Maxwell Montes", 65.2, 3.3, 10415.8),
            ("Ishtar Terra", 70.4, 27.5, 3953.7),
            ("Lakshmi Planum", 68.6, 339.3, 4549.4),
            ("Maat Mons", 0.5, 194.6, 9142.5),
            ("Aphrodite Terra", -5.8, 104.8, 3313.1),
            ("Ovda Regio", -2.8, 91.4, 5285.6)
        )
        for name, latitude, longitude, elevation in landmarks:
            with self.subTest(landmark=name):
                self.assertAlmostEqual(cube_elevation(self.heights, latitude, longitude), elevation, delta=150.0)

    def test_definition_uses_geometric_scale_and_physical_gravity(self):
        definition = self.definition
        radius = self.manifest["reference_radius_m"]
        hills = definition.find("HillParams")
        self.assertEqual(definition.findtext("Id/SubtypeId"), "DonJVenus")
        self.assertEqual(definition.findtext("FolderName"), "DonJVenus")
        self.assertAlmostEqual(float(hills.get("Min")) * radius, -3000.0, places=6)
        self.assertAlmostEqual(float(hills.get("Max")) * radius, 12000.0, places=6)
        self.assertAlmostEqual(float(definition.findtext("SurfaceGravity")) * 9.81, 8.87, places=6)
        self.assertEqual(float(definition.findtext("GravityFalloffPower")), 2.0)
        self.assertEqual(self.manifest["vertical_exaggeration"], 1.0)

    def test_atmosphere_cannot_supply_oxygen_or_spawn_forests(self):
        definition = self.definition
        self.assertEqual(definition.findtext("Atmosphere/Breathable"), "false")
        self.assertEqual(float(definition.findtext("Atmosphere/OxygenDensity")), 0.0)
        environment = definition.find("Environment")
        self.assertIsNotNone(environment)
        self.assertEqual(environment.get("Type"), "ProceduralWorldEnvironment")
        self.assertEqual(environment.get("Subtype"), "DonJVenusEnvironment")
        self.assertIsNone(definition.find("EnvironmentItems"))
        self.assertIsNone(definition.find("InheritFrom"))
        self.assertIsNone(definition.find("AnimalSpawnInfo"))
        maps = definition.find("PlanetMaps")
        self.assertEqual(maps.get("Material"), "true")
        self.assertEqual(maps.get("Biome"), "true")
        for name in ("Ores", "Occlusion"):
            self.assertEqual(maps.get(name), "false")
        ids = {int(material.get("Value")) for material in definition.findall("CustomMaterialTable/Material")}
        self.assertEqual(ids, {10, 30, 50})

    def test_clouds_and_atmospheric_ceiling_match_climate_model(self):
        radius = self.manifest["reference_radius_m"]
        maximum_hill = radius * float(self.definition.find("HillParams").get("Max"))
        gas_ceiling = maximum_hill * float(self.definition.findtext("Atmosphere/LimitAltitude"))
        self.assertAlmostEqual(gas_ceiling, 200000.0, places=3)
        heights = []
        for layer in self.definition.findall("CloudLayers/CloudLayer"):
            heights.append(maximum_hill * (1.0 + float(layer.findtext("RelativeAltitude"))) / 2.0)
            self.assertEqual(layer.findtext("ScalingEnabled"), "false")
            self.assertEqual(layer.findtext("Model"), "Models/Environment/Sky/CloudSphere.mwm")
            texture = Path(layer.findtext("Textures/Texture"))
            for suffix in ("_cm", "_alphamask", "_ng"):
                self.assertTrue((MOD / texture.with_name(texture.stem + suffix + texture.suffix)).is_file())
        np.testing.assert_allclose(heights, [50000.0, 70000.0], atol=0.001)

    def test_cloud_mips_remain_colored_and_opaque(self):
        texture_dir = MOD / "Textures/DonJVenus"
        for name in ("Clouds_cm.dds", "Clouds_alphamask.dds", "Clouds_ng.dds"):
            images = read_dds_levels(texture_dir / name)
            self.assertEqual(images[0].size, (2048, 1024))
            self.assertEqual(len(images), 12)
            for level, image in enumerate(images):
                with self.subTest(texture=name, level=level):
                    bands = image.getextrema()
                    if name == "Clouds_cm.dds":
                        self.assertGreater(bands[0][0], 190)
                        self.assertGreater(bands[2][0], 150)
                        self.assertEqual(bands[3], (0, 0))
                    elif name == "Clouds_alphamask.dds":
                        self.assertGreaterEqual(bands[0][0], 238)
                    else:
                        self.assertGreaterEqual(bands[0][0], 120)
                        self.assertGreaterEqual(bands[2][0], 248)

    def test_manifest_distinguishes_observations_and_appearance(self):
        source = self.manifest["source"]
        self.assertEqual(source["sha256"], BUILDER.SOURCE_SHA256)
        self.assertEqual(source["observed_elevation_range_m"], [-2993.0, 11579.0])
        fraction = source["missing_footprint_pixels"] / source["footprint_pixels"]
        self.assertGreater(fraction, 0.02)
        self.assertLess(fraction, 0.03)
        self.assertIn("not measured", self.manifest["appearance"]["material_placement"])
        self.assertIn("procedural", self.manifest["appearance"]["cloud_texture"])


class VenusBuilderTests(unittest.TestCase):
    def test_source_projection_is_centered_on_pixels(self):
        row, column = BUILDER.source_coordinates(0.0, 0.0)
        self.assertEqual(float(row), 2047.5)
        self.assertEqual(float(column), 4095.5)
        latitude, longitude = BUILDER.source_angles(np.array([2047.5]), np.array([4095.5]))
        np.testing.assert_array_equal(latitude, [0.0])
        np.testing.assert_array_equal(longitude, [0.0])

    def test_face_centers_use_engine_orientation(self):
        expected = {"front": (0, 0, -1), "back": (0, 0, 1), "left": (1, 0, 0),
                    "right": (-1, 0, 0), "up": (0, 1, 0), "down": (0, -1, 0)}
        for face, direction in expected.items():
            coordinates = BUILDER.face_vectors(face, 3)
            np.testing.assert_array_equal([axis[1, 1] for axis in coordinates], direction)

    def test_height_encoding_never_wraps_invalid_data(self):
        values = BUILDER.encode_elevation([-3000.0, 12000.0])
        np.testing.assert_array_equal(values, [0, 65535])
        for invalid in (-3000.01, 12000.01, float("nan"), float("inf")):
            with self.subTest(value=invalid), self.assertRaises(ValueError):
                BUILDER.encode_elevation([invalid])

    def test_metalness_zero_does_not_blacken_distant_clouds(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "color.dds"
            BUILDER.save_dds_mipmaps(Image.new("RGBA", (8, 4), (226, 218, 189, 0)), path)
            for image in read_dds_levels(path):
                red, green, blue, metal = image.getpixel((0, 0))
                self.assertGreater(red, 210)
                self.assertGreater(green, 200)
                self.assertGreater(blue, 170)
                self.assertEqual(metal, 0)

    def test_wrong_source_is_rejected_before_interpolation(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "incorrect.img"
            path.write_bytes(b"not a Magellan product")
            with self.assertRaises(ValueError):
                BUILDER.MagellanTopography(path)

    def test_gap_smoothing_preserves_observations_and_bounds(self):
        samples = np.full((32, 32), 12000.0, dtype=np.float32)
        samples[:, :4] = 0.0
        samples[10:22, 10:22] = 14000.0
        samples[10:22, 16:22] = 10000.0
        missing = np.zeros_like(samples, dtype=bool)
        missing[10:22, 10:22] = True
        original = samples.copy()
        BUILDER.smooth_interpolated_samples(samples, missing)
        np.testing.assert_array_equal(samples[~missing], original[~missing])
        self.assertTrue(np.all(samples[missing] >= 10000.0))
        self.assertTrue(np.all(samples[missing] <= 14000.0))
        self.assertLess(float(np.max(np.abs(np.diff(samples[10:22, 10:22], axis=1)))), 400.0)

    def test_cloud_field_is_repeatable_and_seamless(self):
        first = BUILDER.periodic_cloud_field(128, 64)
        second = BUILDER.periodic_cloud_field(128, 64)
        np.testing.assert_array_equal(first, second)
        np.testing.assert_array_equal(first[:, 0], first[:, -1])
        self.assertEqual(np.ptp(first[0, :]), 0.0)
        self.assertEqual(np.ptp(first[-1, :]), 0.0)
        self.assertLessEqual(np.max(np.abs(first)), 1.0)


if __name__ == "__main__":
    unittest.main()
