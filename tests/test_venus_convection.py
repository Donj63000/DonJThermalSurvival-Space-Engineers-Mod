from pathlib import Path
import struct
import unittest
import xml.etree.ElementTree as ET

import numpy as np
from PIL import Image


ROOT = Path(__file__).resolve().parents[1]
MOD = ROOT / "Mod"


class VenusConvectionTests(unittest.TestCase):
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


if __name__ == "__main__":
    unittest.main()
