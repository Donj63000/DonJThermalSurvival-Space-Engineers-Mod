import importlib.util
import io
import json
from pathlib import Path, PurePosixPath
import struct
import tempfile
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET

import numpy as np
from PIL import Image
from scipy import ndimage

from tools import venus_volcanic_surface as surfaces


ROOT = Path(__file__).resolve().parents[1]
MOD = ROOT / "Mod"
SURFACE = MOD / "Textures/DonJVenus/Surface"
MATERIAL_NAMES = ("Basalt", "Regolith", "Highlands")
RELIEF_SURFACE = MOD / "Textures/DonJVenusRelief/Surface"
RELIEF_NAMES = ("Volcanic", "Talus", "Tessera", "Caldera", "Scarp")
DISTANT_NAMES = ("Plains", "Ridges")
MATERIAL_IDS = {"DonJVenus" + name for name in MATERIAL_NAMES}
XSI_TYPE = "{http://www.w3.org/2001/XMLSchema-instance}type"
SPEC = importlib.util.spec_from_file_location("build_venus_surface_assets", ROOT / "tools/build_venus_assets.py")
BUILDER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(BUILDER)


def local_asset_path(value):
    path = PurePosixPath(value.replace("\\", "/"))
    if path.is_absolute() or ".." in path.parts:
        raise ValueError("La référence doit rester relative au dossier du mod.")
    return MOD.joinpath(*path.parts)


def read_bc7_levels(path):
    data = Path(path).read_bytes()
    if len(data) < 148 or data[:4] != b"DDS " or data[84:88] != b"DX10":
        raise ValueError("Une texture DDS BC7 avec en-tête DX10 est requise.")
    if struct.unpack_from("<I", data, 4)[0] != 124 or struct.unpack_from("<I", data, 76)[0] != 32:
        raise ValueError("En-tête DDS invalide.")
    height, width = struct.unpack_from("<II", data, 12)
    mip_count = struct.unpack_from("<I", data, 28)[0]
    texture_format, dimension, flags, array_size, _ = struct.unpack_from("<5I", data, 128)
    if texture_format not in (98, 99) or dimension != 3 or array_size != 1 or flags & 4:
        raise ValueError("La texture doit être une image 2D BC7, sans tableau ni cubemap.")
    if width < 1 or height < 1 or width & (width - 1) or height & (height - 1):
        raise ValueError("Les dimensions doivent être des puissances de deux.")
    if mip_count != max(width, height).bit_length():
        raise ValueError("La chaîne des mipmaps est incomplète.")
    offset = 148
    images = []
    for level in range(mip_count):
        length = max(1, (width + 3) // 4) * max(1, (height + 3) // 4) * 16
        if offset + length > len(data):
            raise ValueError("Les blocs BC7 sont tronqués.")
        header = bytearray(data[:148])
        struct.pack_into("<II", header, 12, height, width)
        struct.pack_into("<I", header, 20, length)
        struct.pack_into("<I", header, 28, 1)
        with Image.open(io.BytesIO(header + data[offset:offset + length])) as image:
            images.append(image.convert("RGBA"))
        offset += length
        width, height = max(1, width // 2), max(1, height // 2)
    if offset != len(data) or images[-1].size != (1, 1):
        raise ValueError("La chaîne BC7 contient des données superflues ou manque son dernier niveau.")
    return texture_format, images


class VenusSurfaceDefinitionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root = ET.parse(MOD / "Data/VenusVoxelMaterials.sbc").getroot()
        cls.materials = root.findall("VoxelMaterials/VoxelMaterial")
        cls.planet = ET.parse(MOD / "Data/PlanetGeneratorDefinitions.sbc").getroot().find("Definition")

    def test_materials_are_unique_native_stone_definitions(self):
        identifiers = [node.findtext("Id/SubtypeId") for node in self.materials]
        self.assertEqual(len(identifiers), len(MATERIAL_IDS))
        self.assertEqual(set(identifiers), MATERIAL_IDS)
        for material in self.materials:
            with self.subTest(material=material.findtext("Id/SubtypeId")):
                self.assertEqual(material.get(XSI_TYPE), "MyObjectBuilder_Dx11VoxelMaterialDefinition")
                self.assertEqual(material.findtext("Id/TypeId"), "VoxelMaterialDefinition")
                self.assertEqual(material.findtext("MaterialTypeName"), "Rock")
                self.assertEqual(material.findtext("MinedOre"), "Stone")
                self.assertGreater(float(material.findtext("MinedOreRatio")), 0.0)
                self.assertEqual(material.findtext("CanBeHarvested"), "true")
                for flag in ("SpawnsInAsteroids", "SpawnsFromMeteorites", "IsRare", "IsIndestructible"):
                    self.assertEqual(material.findtext(flag), "false")
                self.assertIsNone(material.find("InheritFrom"))

    def test_planet_surface_uses_all_three_dedicated_materials(self):
        mappings = {int(node.get("Value")): node.get("Material")
                    for node in self.planet.findall("CustomMaterialTable/Material")}
        self.assertEqual(mappings, {10: "DonJVenusBasalt", 30: "DonJVenusRegolith", 50: "DonJVenusHighlands"})
        for tag in ("DefaultSurfaceMaterial", "DefaultSubSurfaceMaterial"):
            self.assertIn(self.planet.find(tag).get("Material"), MATERIAL_IDS)

    def test_texture_references_resolve_inside_the_mod(self):
        fields = {"ColorMetal": "cm", "NormalGloss": "ng", "Ext": "add"}
        for material in self.materials:
            name = material.findtext("Id/SubtypeId").removeprefix("DonJVenus")
            for prefix, suffix in fields.items():
                with self.subTest(material=name, channel=suffix):
                    required = material.findtext(prefix + "XZnY")
                    self.assertIsNotNone(required)
                    self.assertEqual(local_asset_path(required), SURFACE / (name + "_" + suffix + ".dds"))
                    for node in material:
                        if node.tag.startswith(prefix) and node.tag != "ExtDetailScale":
                            self.assertIsNotNone(node.text)
                            self.assertTrue(local_asset_path(node.text).is_file(), node.text)
            self.assertEqual(float(material.findtext("ExtDetailScale", "0")), 0.0)

    def test_surface_scatter_is_rock_and_has_matching_textures(self):
        for material in self.materials:
            with self.subTest(material=material.findtext("Id/SubtypeId")):
                self.assertEqual(material.findtext("FoliageType"), "1")
                self.assertGreater(float(material.findtext("FoliageDensity")), 0.0)
                colors = material.findall("FoliageColorTextureArray/Color")
                normals = material.findall("FoliageNormalTextureArray/Normal")
                self.assertGreater(len(colors), 0)
                self.assertEqual(len(colors), len(normals))
                for color, normal in zip(colors, normals):
                    color_path = local_asset_path(color.text)
                    normal_path = local_asset_path(normal.text)
                    self.assertTrue(color_path.is_file())
                    self.assertTrue(normal_path.is_file())
                    self.assertEqual(color_path.parent, SURFACE)
                    self.assertEqual(normal_path.parent, SURFACE)
                    self.assertEqual(color_path.name.replace("_cm.dds", "_ng.dds"), normal_path.name)
                self.assertIsNone(material.find("FoliageTextureArray1"))
                self.assertIsNone(material.find("FoliageTextureArray2"))
        self.assertIsNone(self.planet.find("AnimalSpawnInfo"))
        self.assertIsNone(self.planet.find("InheritFrom"))

    def test_surface_detail_uses_available_native_geometry(self):
        detail = self.planet.find("SurfaceDetail")
        self.assertIsNotNone(detail)
        self.assertEqual(detail.findtext("Texture").replace("\\", "/"),
                         "Data/PlanetDataFiles/Extra/material_detail_4")
        self.assertEqual(float(detail.findtext("Size")), 96.0)
        self.assertEqual(float(detail.findtext("Scale")), 2.5)
        slope = detail.find("Slope")
        self.assertEqual(float(slope.get("Min")), 0.0)
        self.assertEqual(float(slope.get("Max")), 80.0)
        transition = float(detail.findtext("Transition"))
        self.assertGreaterEqual(transition, 0.05)
        self.assertLessEqual(transition, 0.2)
        values = np.cos(np.radians(np.array([0.0, transition, 80.0 - transition, 80.0], dtype=np.float32)))
        self.assertGreater(float(values[0] - values[1]), 0.0)
        self.assertGreater(float(values[2] - values[3]), 0.0)


class VenusSurfaceTextureTests(unittest.TestCase):
    def test_basalt_slabs_remain_legible_behind_the_near_surface_details(self):
        _, levels = read_bc7_levels(SURFACE / "Basalt_cm.dds")
        for level in (0, 3, 5):
            with self.subTest(level=level):
                pixels = np.asarray(levels[level])[:, :, :3].astype(np.float32)
                red, green, blue = pixels.mean(axis=(0, 1))
                self.assertTrue(102 < red < 139)
                self.assertTrue(blue < green < red < 1.28 * blue)
                dark, light = np.quantile(pixels[:, :, 1], (0.10, 0.90))
                self.assertGreater(light - dark, 25)

    def test_volcanic_sheets_and_folded_ridges_keep_distinct_patterns_in_flight(self):
        # À 32 texels par tuile, seules les grandes unités géologiques
        # doivent encore se distinguer. Les graviers ont disparu.
        patterns = []
        for name in DISTANT_NAMES:
            _, levels = read_bc7_levels(RELIEF_SURFACE / f"{name}_cm.dds")
            pattern = np.asarray(levels[6])[:, :, 1].astype(np.float32)
            self.assertEqual(pattern.shape, (32, 32))
            self.assertGreater(float(pattern.std()), 7)
            patterns.append(pattern.ravel())
        self.assertLess(abs(float(np.corrcoef(patterns)[0, 1])), 0.30)

    def test_only_two_distant_triplets_are_shipped_in_the_surface_budget(self):
        names = {f"{name}_{suffix}.dds" for name in MATERIAL_NAMES + RELIEF_NAMES + DISTANT_NAMES
                 for suffix in ("cm", "ng", "add")}
        files = [file for directory in (SURFACE, RELIEF_SURFACE) for file in directory.glob("*.dds")]
        self.assertCountEqual([file.name for file in files], names)
        # Chaque DDS ajoute un en-tête DX10 et deux petits blocs BC7
        # incomplets aux niveaux de 2 et 1 texels.
        self.assertLessEqual(sum(file.stat().st_size for file in files), 160 * 1024 ** 2 + 30 * (148 + 32))

    def test_all_surface_textures_match_engine_arrays_and_channels(self):
        for name in MATERIAL_NAMES + RELIEF_NAMES + DISTANT_NAMES:
            directory = SURFACE if name in MATERIAL_NAMES else RELIEF_SURFACE
            for suffix in ("cm", "ng", "add"):
                with self.subTest(material=name, channel=suffix):
                    texture_format, images = read_bc7_levels(directory / (name + "_" + suffix + ".dds"))
                    self.assertEqual(texture_format, 98 if suffix == "ng" else 99)
                    self.assertEqual(images[0].size, (2048, 2048))
                    self.assertEqual(len(images), 12)
                    for level, image in enumerate(images):
                        with self.subTest(level=level):
                            pixels = np.asarray(image)
                            if suffix == "cm":
                                self.assertLessEqual(int(pixels[:, :, 3].max()), 1)
                                self.assertGreater(float(pixels[:, :, :3].mean()), 12.0)
                            elif suffix == "ng":
                                normals = pixels[:, :, :3].astype(np.float32) / 127.5 - 1.0
                                lengths = np.linalg.norm(normals, axis=2)
                                length_errors = np.abs(lengths - 1.0)
                                self.assertGreater(float(lengths.min()), 0.5)
                                self.assertLess(float(lengths.max()), 1.5)
                                self.assertLessEqual(float(np.sqrt(np.mean(length_errors ** 2))), 0.03)
                                self.assertLessEqual(float(np.quantile(length_errors, 0.99)), 0.1)
                                self.assertLessEqual(int(pixels[:, :, 3].max()), 128)
                                self.assertGreater(int(pixels[:, :, 2].min()), 127)
                            else:
                                self.assertLessEqual(int(pixels[:, :, 1].max()), 1)
                                self.assertGreaterEqual(int(pixels[:, :, 2].min()), 254)
                                self.assertLessEqual(int(pixels[:, :, 3].max()), 1)
                                self.assertGreater(float(pixels[:, :, 0].mean()), 128.0)
                                self.assertGreaterEqual(float(np.quantile(pixels[:, :, 0], 0.75)), 180.0)


class VenusSurfaceBuilderTests(unittest.TestCase):
    def test_angular_fragments_cover_multiple_sizes_and_keep_flat_faces(self):
        field = surfaces.fragment_field(1024, np.random.default_rng(265))
        footprint = field > 0
        self.assertTrue(0.27 < footprint.mean() < 0.55)
        labels, _ = ndimage.label(footprint)
        areas = np.bincount(labels.ravel())[1:]
        self.assertGreater(np.count_nonzero((areas >= 3) & (areas <= 25)), 1000)
        self.assertGreater(np.count_nonzero(areas > 160), 180)
        # Sur une facette plane, l'inclinaison ne change pas d'un texel
        # à l'autre. Un champ de galets bombés échouerait ici.
        for axis in (0, 1):
            lines = np.moveaxis(field, axis, 1)
            upper = lines[:, 1:-1] > 0.005
            curvature = np.abs(np.diff(lines, n=2, axis=1))
            self.assertGreater(np.mean(curvature[upper] < 1e-7), 0.55)

    def test_bad_worker_count_cannot_replace_the_textures(self):
        with tempfile.TemporaryDirectory() as work:
            output = Path(work) / "Mod"
            for count in (0, 5, 1.5):
                with self.subTest(count=count), self.assertRaises(ValueError):
                    surfaces.build_surfaces(output, workers=count)
            self.assertFalse(output.exists())

    def test_partial_rebuild_updates_only_its_assets_and_the_linked_manifest(self):
        with tempfile.TemporaryDirectory() as work:
            output = Path(work) / "Mod"
            base = output / "Data/PlanetDataFiles/DonJVenus/provenance.json"
            relief = base.parent.with_name("DonJVenusRelief") / base.name
            for path in (base, relief):
                path.parent.mkdir(parents=True)
                path.write_bytes((MOD / path.relative_to(output)).read_bytes())
            original = json.loads(base.read_text(encoding="utf-8"))
            tile = Image.new("RGBA", (8, 8), (71, 66, 57, 0))
            with patch.object(surfaces, "surface_maps", return_value={"cm": tile}):
                surfaces.build_surfaces(output, channel="cm")
            for asset in original["assets"]:
                path = output / asset["path"]
                if path.is_file():
                    self.assertTrue(path.name.endswith("_cm.dds"))
                    asset.update(bytes=path.stat().st_size, sha256=BUILDER.sha256_file(path))
            self.assertEqual(json.loads(base.read_text(encoding="utf-8")), original)
            linked = json.loads(relief.read_text(encoding="utf-8"))
            self.assertEqual(linked["source_manifest_sha256"], BUILDER.sha256_file(base))

    def test_baseline_and_relief_use_the_same_deterministic_builder(self):
        signatures = {suffix: set() for suffix in ("cm", "ng", "add")}
        self.assertCountEqual(surfaces.DISTANT, DISTANT_NAMES)
        for name in (*surfaces.ROCKS, *surfaces.DISTANT):
            with self.subTest(material=name):
                first = surfaces.surface_maps(name, size=128)
                second = BUILDER.surface_maps(name, size=128)
                for suffix in signatures:
                    self.assertEqual(first[suffix].tobytes(), second[suffix].tobytes())
                    signatures[suffix].add(first[suffix].tobytes())
        for values in signatures.values():
            self.assertEqual(len(values), 10)

    def test_invalid_surface_requests_are_rejected(self):
        for name, size in (("Unknown", 64), ("Basalt", 0), ("Basalt", 84), ("Talus", -1)):
            with self.subTest(material=name, size=size), self.assertRaises(ValueError):
                surfaces.surface_maps(name, size=size)

    def test_periodic_surface_edges_have_no_abrupt_change_in_tone_or_normal(self):
        for name in MATERIAL_NAMES + RELIEF_NAMES + DISTANT_NAMES:
            directory = SURFACE if name in MATERIAL_NAMES else RELIEF_SURFACE
            for suffix in ("cm", "ng", "add"):
                with self.subTest(material=name, channel=suffix):
                    with Image.open(directory / (name + "_" + suffix + ".dds")) as image:
                        pixels = np.asarray(image)
                    if name in DISTANT_NAMES:
                        # Je contrôle les variations sur la dalle entière. Au loin
                        # l'occlusion entre deux pixels voisins est presque constante.
                        self.assertGreater(float(pixels[::4, ::4, 0].std()), 1)
                    for axis in (0, 1):
                        # Je compare la couture aux autres frontières de blocs BC7
                        # (4 × 4). Un bloc partage sa propre palette de couleurs.
                        lines = np.moveaxis(pixels, axis, 0)
                        across = np.abs(lines[0].astype(np.int16) - lines[-1]).mean()
                        inside = np.abs(lines[4::4].astype(np.int16) - lines[3:-1:4]).mean()
                        self.assertGreater(inside, 0 if name in DISTANT_NAMES else 0.1)
                        self.assertLess(across, 2.0 * inside)

    def test_authored_normal_vectors_and_mips_are_unit_length_before_compression(self):
        for name in (*surfaces.ROCKS, *surfaces.DISTANT):
            image = BUILDER.surface_maps(name, size=64)["ng"]
            while True:
                with self.subTest(material=name, size=image.size):
                    pixels = np.asarray(image)
                    normals = pixels[:, :, :3].astype(np.float32) / 127.5 - 1.0
                    np.testing.assert_allclose(np.linalg.norm(normals, axis=2), 1.0, atol=0.01)
                    self.assertGreater(int(pixels[:, :, 2].min()), 127)
                if image.size == (1, 1):
                    break
                image = BUILDER.resize_material_mip(image, "normal")

    def test_color_mips_average_light_without_using_metalness_as_transparency(self):
        pixels = np.zeros((8, 8, 4), dtype=np.uint8)
        checker = (np.indices((8, 8)).sum(axis=0) % 2).astype(np.uint8) * 255
        pixels[:, :, :3] = checker[:, :, None]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "color.dds"
            BUILDER.save_bc7_mipmaps(Image.fromarray(pixels), path, "color")
            texture_format, images = read_bc7_levels(path)
            self.assertEqual(texture_format, 99)
            self.assertEqual(len(images), 4)
            for image in images:
                self.assertLessEqual(image.getextrema()[3][1], 1)
            np.testing.assert_allclose(np.asarray(images[-1])[0, 0, :3], [188, 188, 188], atol=3)

    def test_normal_mips_renormalize_vectors_and_preserve_gloss(self):
        pixels = np.empty((8, 8, 4), dtype=np.uint8)
        pixels[:, :, 0] = np.where(np.indices((8, 8)).sum(axis=0) % 2, 204, 51)
        pixels[:, :, 1] = 128
        pixels[:, :, 2] = 230
        pixels[:, :, 3] = 42
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "normal.dds"
            BUILDER.save_bc7_mipmaps(Image.fromarray(pixels), path, "normal")
            texture_format, images = read_bc7_levels(path)
            self.assertEqual(texture_format, 98)
            for image in images:
                decoded = np.asarray(image)
                normals = decoded[:, :, :3].astype(np.float32) / 127.5 - 1.0
                np.testing.assert_allclose(np.linalg.norm(normals, axis=2), 1.0, atol=0.03)
                np.testing.assert_allclose(decoded[:, :, 3], 42, atol=2)
            self.assertGreaterEqual(images[-1].getpixel((0, 0))[2], 253)

    def test_extension_mips_preserve_nonemissive_material_channels(self):
        pixels = np.zeros((8, 8, 4), dtype=np.uint8)
        pixels[:, :, 0] = (np.indices((8, 8)).sum(axis=0) % 2).astype(np.uint8) * 255
        pixels[:, :, 2] = 255
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "extension.dds"
            BUILDER.save_bc7_mipmaps(Image.fromarray(pixels), path, "extension")
            texture_format, images = read_bc7_levels(path)
            self.assertEqual(texture_format, 99)
            for image in images:
                red, green, blue, alpha = image.getextrema()
                self.assertLessEqual(green[1], 1)
                self.assertGreaterEqual(blue[0], 254)
                self.assertLessEqual(alpha[1], 1)
            self.assertAlmostEqual(images[-1].getpixel((0, 0))[0], 188, delta=3)


if __name__ == "__main__":
    unittest.main()
