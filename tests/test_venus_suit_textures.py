import hashlib
import importlib.util
import io
from pathlib import Path
import struct
import tempfile
import unittest

import numpy as np
from PIL import Image


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("build_venus_suit_textures", ROOT / "tools/build_venus_suit_textures.py")
BUILDER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(BUILDER)
TEXTURES = ROOT / "Mod/Textures/DonJVenusSuit"


def dds_levels(path):
    data = Path(path).read_bytes()
    if data[:4] != b"DDS " or data[84:88] != b"DX10" or len(data) < 148:
        raise ValueError("Texture DDS DX10 attendue.")
    height, width = struct.unpack_from("<II", data, 12)
    count = struct.unpack_from("<I", data, 28)[0]
    format_id, resource, misc, array_size, flags = struct.unpack_from("<5I", data, 128)
    if format_id not in (98, 99) or resource != 3 or misc != 0 or array_size != 1 or flags != 0:
        raise ValueError("Texture BC7 2D simple attendue.")
    offset = 148
    result = []
    for level in range(count):
        length = max(1, (width + 3) // 4) * max(1, (height + 3) // 4) * 16
        header = bytearray(data[:148])
        struct.pack_into("<II", header, 12, height, width)
        struct.pack_into("<I", header, 20, length)
        struct.pack_into("<I", header, 28, 1)
        with Image.open(io.BytesIO(header + data[offset:offset + length])) as image:
            result.append(image.convert("RGBA"))
        offset += length
        width, height = max(1, width // 2), max(1, height // 2)
    if offset != len(data) or not result or result[-1].size != (1, 1):
        raise ValueError("Chaîne de mipmaps DDS tronquée ou incomplète.")
    return format_id, result


class VenusSuitTexturesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.maps = BUILDER.build_atlas()
        cls.pixels = {suffix: np.asarray(image) for suffix, image in cls.maps.items()}

    def tile(self, suffix, index):
        row, column = divmod(index, 4)
        return self.pixels[suffix][row * 512:(row + 1) * 512, column * 512:(column + 1) * 512]

    def test_sixteen_tiles_have_the_fixed_size_and_order(self):
        self.assertEqual(len(BUILDER.MATERIALS), 16)
        for suffix, image in self.maps.items():
            with self.subTest(suffix=suffix):
                self.assertEqual(image.size, (2048, 2048))
                self.assertEqual(image.mode, "RGBA")
        self.assertEqual(BUILDER.MATERIALS[8][0], "Nameplate")
        self.assertEqual(BUILDER.MATERIALS[9][0], "Controls")
        self.assertEqual(BUILDER.MATERIALS[13][0], "BronzeGradient")
        for index, (name, color, metal, gloss) in enumerate(BUILDER.MATERIALS):
            with self.subTest(index=index, material=name):
                np.testing.assert_array_equal(self.tile("cm", index)[0, 0], (*color, metal))
                np.testing.assert_array_equal(self.tile("ng", index)[0, 0], (128, 128, 255, gloss))

    def test_gutters_are_flat_and_neutral_in_every_channel(self):
        for index, (name, color, metal, gloss) in enumerate(BUILDER.MATERIALS):
            for suffix, expected in (("cm", (*color, metal)), ("ng", (128, 128, 255, gloss)),
                                     ("add", (255, 0, 0, 0))):
                tile = self.tile(suffix, index)
                for edge in (tile[:16], tile[-16:], tile[:, :16], tile[:, -16:]):
                    with self.subTest(index=index, suffix=suffix):
                        self.assertTrue(np.all(edge == expected))

    def test_fixed_palette_has_no_player_paint_mask_or_dirt(self):
        self.assertFalse(np.any(self.pixels["add"][:, :, 3]))
        self.assertFalse(np.any(self.pixels["add"][:, :, 2]))
        self.assertGreaterEqual(int(self.pixels["add"][:, :, 0].min()), 200)
        self.assertEqual(int(self.pixels["add"][:, :, 0].max()), 255)

    def test_emissive_mask_is_restricted_to_lamps_and_control_markings(self):
        for index in range(16):
            count = np.count_nonzero(self.tile("add", index)[:, :, 1])
            with self.subTest(index=index):
                if index in (6, 9, 12):
                    self.assertGreater(count, 1000)
                else:
                    self.assertEqual(count, 0)
        for index in (6, 12):
            encoded = self.tile("add", index)[256, 256, 1] / 255.0
            linear = ((encoded + 0.055) / 1.055) ** 2.4
            self.assertAlmostEqual(linear, 0.9, delta=0.005)

    def test_normal_vectors_are_normalized_and_face_outwards(self):
        normals = self.pixels["ng"][:, :, :3].astype(np.float32) / 127.5 - 1.0
        lengths = np.linalg.norm(normals, axis=2)
        self.assertLess(float(np.max(np.abs(lengths - 1.0))), 0.008)
        self.assertGreater(float(normals[:, :, 2].min()), 0.6)
        self.assertGreater(float(np.std(normals[:, :, :2])), 0.015)

    def test_painted_labels_and_radiator_have_visible_material_detail(self):
        for index in (8, 9, 10, 11, 14, 15):
            with self.subTest(index=index):
                rgb = self.tile("cm", index)[32:-32, 32:-32, :3]
                self.assertGreater(int(rgb.max()) - int(rgb.min()), 12)
        self.assertGreater(np.count_nonzero(self.tile("cm", 8)[:, :, 0] > 170), 8000)
        self.assertGreater(np.count_nonzero(self.tile("add", 11)[:, :, 0] < 240), 40000)

    def test_panoramic_visor_keeps_its_gold_gradient_and_smooth_finish(self):
        glass = self.tile("cm", 13)[40:-40, 40:-40].astype(np.int16)
        finish = self.tile("ng", 13)[40:-40, 40:-40]
        # Le dégradé est continu au centre et aux tempes, du bord du casque au menton.
        for column in (0, 216, -1):
            with self.subTest(column=column):
                stripe = glass[:, column, :3]
                gold = stripe[len(stripe) // 2]
                self.assertGreater(gold[0], gold[1] + 30)
                self.assertGreater(gold[1], gold[2] + 60)
                self.assertGreater(gold[1], max(stripe[0, 1], stripe[-1, 1]) + 85)
                self.assertLessEqual(np.abs(np.diff(stripe, axis=0)).max(), 3)
        self.assertTrue(np.all(glass[:, :, 3] > 210))
        self.assertTrue(np.all(finish[:, :, 3] > 210))
        self.assertTrue(np.all(finish[:, :, :3] == (128, 128, 255)))

    def test_textile_relief_is_distinct_from_the_smooth_ceramic(self):
        textile = self.tile("ng", 4)[32:-32, 32:-32]
        ceramic = self.tile("ng", 0)[32:-32, 32:-32]
        self.assertLess(textile[:, :, 3].max(), ceramic[:, :, 3].min())
        self.assertGreater(textile[:, :, :2].std(), ceramic[:, :, :2].std() * 2)
        self.assertTrue(np.all(self.tile("cm", 4)[:, :, 3] == 0))

    def test_atlas_generation_is_deterministic(self):
        repeated = BUILDER.build_atlas()
        for suffix in self.maps:
            with self.subTest(suffix=suffix):
                self.assertEqual(hashlib.sha256(self.maps[suffix].tobytes()).digest(),
                                 hashlib.sha256(repeated[suffix].tobytes()).digest())

    def test_shipped_dds_files_have_complete_mips_and_correct_color_spaces(self):
        for suffix, expected_format in (("cm", 99), ("ng", 98), ("add", 99)):
            with self.subTest(suffix=suffix):
                format_id, levels = dds_levels(TEXTURES / ("Suit_" + suffix + ".dds"))
                self.assertEqual(format_id, expected_format)
                self.assertEqual([image.size for image in levels],
                                 [(2 ** exponent, 2 ** exponent) for exponent in range(11, -1, -1)])
                first = np.asarray(levels[0], dtype=np.float32)
                difference = np.abs(first - self.pixels[suffix].astype(np.float32))
                self.assertLess(float(difference.mean()), 1.5)
                if suffix == "add":
                    for image in levels:
                        self.assertFalse(np.any(np.asarray(image)[:, :, 3]))
                        self.assertFalse(np.any(np.asarray(image)[:, :, 2]))

    def test_bc7_encoding_is_deterministic_and_retains_packed_alpha(self):
        source = self.maps["cm"].crop((768, 256, 832, 320))
        with tempfile.TemporaryDirectory() as directory:
            first, second = Path(directory) / "first.dds", Path(directory) / "second.dds"
            BUILDER._ASSETS.save_bc7_mipmaps(source, first, "color")
            BUILDER._ASSETS.save_bc7_mipmaps(source, second, "color")
            self.assertEqual(first.read_bytes(), second.read_bytes())
            format_id, levels = dds_levels(first)
            self.assertEqual(format_id, 99)
            self.assertTrue(np.all(np.asarray(levels[0])[:, :, 3] == 110))

    def test_preview_output_cannot_pollute_the_mod(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with self.assertRaises(ValueError):
                BUILDER.build_textures(root / "Mod", root / "Mod/previews")


if __name__ == "__main__":
    unittest.main()
