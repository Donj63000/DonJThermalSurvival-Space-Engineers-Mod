from pathlib import Path
import struct
import tempfile
import unittest
import xml.etree.ElementTree as ET

import numpy as np
from PIL import Image

from tools import build_venus_convection as builder
if __package__:
    from .test_venus_suit_mwm import Cursor, read_blocks, stream_array
else:
    from test_venus_suit_mwm import Cursor, read_blocks, stream_array


ROOT = Path(__file__).resolve().parents[1]
MOD = ROOT / "Mod"
MODEL = Path("Models/DonJVenusConvection/Refraction.mwm")
PRESENTATION = MOD / "Data/Scripts/DonJThermal/Presentation"


class VenusConvectionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        definitions = ET.parse(MOD / "Data/VenusConvection.sbc").findall("TransparentMaterials/TransparentMaterial")
        cls.materials = {m.findtext("Id/SubtypeId"): m for m in definitions}

    def test_billboard_id_texture_and_draw_binding_agree(self):
        material = ET.parse(MOD / "Data/VenusConvection.sbc").find("TransparentMaterials/TransparentMaterial")
        self.assertEqual(material.findtext("Id/TypeId"), "TransparentMaterialDefinition")
        self.assertEqual(material.findtext("UseAtlas"), "false")
        self.assertGreater(float(material.findtext("SoftParticleDistanceScale")), 0)
        script = (MOD / "Data/Scripts/DonJThermal/Presentation/VenusVisualEnvironment.cs").read_text(encoding="utf-8")
        self.assertIn('MyStringId.GetOrCompute("' + material.findtext("Id/SubtypeId") + '")', script)
        texture = MOD / material.findtext("Texture")
        header = texture.read_bytes()[:128]
        self.assertEqual(header[:4], b"DDS ")
        self.assertEqual(header[84:88], b"DXT5")
        self.assertEqual(struct.unpack_from("<I", header, 28)[0], 9)
        expected_size = 128 + sum(max(1, 64 >> n) * max(1, 32 >> n) * 16 for n in range(9))
        self.assertEqual(texture.stat().st_size, expected_size)
        with Image.open(texture) as image:
            self.assertEqual(image.size, (256, 128))
            alpha = np.asarray(image.convert("RGBA"))[:, :, 3]
            self.assertLessEqual(int(alpha[[0, -1], :].max()), 1)
            self.assertLessEqual(int(alpha[:, [0, -1]].max()), 1)
            self.assertGreater(int(alpha.max()), 150)
            self.assertGreater(np.unique(alpha).size, 32)
            self.assertLess(alpha.mean(), 50)

    def test_plumes_and_ripples_remain_transparent_at_the_edges_and_respect_depth(self):
        script = (PRESENTATION / "VenusVisualEnvironment.cs").read_text(encoding="utf-8")
        for name, size in (("DonJVenusRipples", (512, 128)), ("DonJVenusMineralPlume", (256, 256)),
                           ("DonJVenusVapor", (256, 256)), ("DonJVenusMist", (256, 256))):
            material = self.materials[name]
            self.assertIn('MyStringId.GetOrCompute("' + name + '")', script)
            self.assertEqual(material.findtext("IgnoreDepth"), "false")
            self.assertEqual(material.findtext("UseAtlas"), "false")
            self.assertGreater(float(material.findtext("SoftParticleDistanceScale")), 0)
            with Image.open(MOD / material.findtext("Texture")) as image:
                self.assertEqual(image.size, size)
                alpha = np.asarray(image.convert("RGBA"), dtype=float)[:, :, 3]
                self.assertEqual(float(alpha[[0, -1], :].max()), 0)
                self.assertEqual(float(alpha[:, [0, -1]].max()), 0)
                self.assertGreater(alpha.max(), 120)
                self.assertTrue(5 < alpha.mean() < 40)
                if name == "DonJVenusRipples":
                    self.assertGreater(np.diff(alpha, axis=0).std(), 2 * np.diff(alpha, axis=1).std())

    def test_shield_shader_uses_scrolling_normals_without_reflections_or_emission(self):
        material = self.materials["DonJVenusRefraction"]
        for field in ("Reflectivity", "LightMultiplier/X", "LightMultiplier/Z", "SpecularColorFactor"):
            self.assertEqual(float(material.findtext(field)), 0.0)
        self.assertTrue(0 < float(material.findtext("ReflectionShadow")) < 0.01)
        self.assertGreater(float(material.findtext("ShadowMultiplier/Y")), 0)
        with Image.open(MOD / material.findtext("Texture")) as image:
            self.assertEqual(np.asarray(image).max(), 0)
        texture = MOD / material.findtext("GlossTexture")
        self.assertEqual(struct.unpack_from("<I", texture.read_bytes(), 128), (98,))
        with Image.open(texture) as image:
            data = np.asarray(image.convert("RGBA"), dtype=float)
        self.assertGreaterEqual(data[:, :, 3].min(), 250)
        normals = data[:, :, :3] / 127.5 - 1
        np.testing.assert_allclose(np.linalg.norm(normals, axis=2), 1.0, atol=0.025)
        self.assertGreater(normals[:, :, 0].std(), 0.05)
        self.assertLess(np.abs(normals[[0, -1], :, :2]).max(), 0.02)
        # Le raccord U doit rester comparable au déplacement entre deux colonnes ordinaires.
        self.assertLess(np.abs(normals[:, 0] - normals[:, -1]).mean(), 2 * np.abs(np.diff(normals, axis=1)).mean())

    def test_model_uses_one_static_shield_and_no_havok_or_skinning(self):
        blocks = read_blocks(MOD / MODEL)
        for block in ("HavokCollisionGeometry", "Bones", "BlendIndices", "BlendWeights"):
            self.assertEqual(blocks[block], struct.pack("<i", 0))
        vertices = stream_array(blocks["Vertices"], "<f2", 4).astype(float)
        positions = vertices[:, :3] * vertices[:, 3:4]
        uv = stream_array(blocks["TexCoords0"], "<f2", 2)
        self.assertTrue(np.all((0 <= uv) & (uv <= 1)))
        self.assertGreater(np.ptp(positions[:, 0]), 4)
        self.assertLess(np.ptp(positions[:, 1]), 1)
        parts = Cursor(blocks["MeshParts"])
        self.assertEqual(parts.read("i"), (1,))
        parts.read("I")
        count, = parts.read("i")
        triangles = np.array(parts.read(f"{count}i")).reshape(-1, 3)
        self.assertEqual(len(triangles), 24)
        self.assertTrue(np.all((0 <= triangles) & (triangles < len(positions))))
        self.assertEqual(parts.read("B"), (1,))
        self.assertEqual(parts.string(), "DonJVenusRefraction")
        self.assertEqual(parts.read("ii"), (0, 0))
        self.assertEqual(parts.string(), "SHIELD")
        self.assertEqual(parts.stream.read(), b"")
        script = (PRESENTATION / "VenusRefraction.cs").read_text(encoding="utf-8")
        self.assertIn(MODEL.as_posix(), script)
        for flag in ("Save", "SyncFlag", "Render.CastShadows"):
            self.assertIn("model." + flag + " = false", script)
        self.assertIn("model.Close()", script)

    def test_generator_reproduces_shipped_convection_resources(self):
        with tempfile.TemporaryDirectory() as output:
            folder = Path(output)
            builder.build(folder)
            expected = {MODEL}
            for material in self.materials.values():
                for tag in ("Texture", "GlossTexture"):
                    if material.findtext(tag):
                        expected.add(Path(material.findtext(tag)))
            self.assertEqual({p.relative_to(folder) for p in folder.rglob("*") if p.is_file()}, expected)
            for path in expected:
                self.assertTrue((folder / path).read_bytes() == (MOD / path).read_bytes(), str(path))


if __name__ == "__main__":
    unittest.main()
