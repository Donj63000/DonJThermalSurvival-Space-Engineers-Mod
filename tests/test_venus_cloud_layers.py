from pathlib import Path
import sys
import unittest
import xml.etree.ElementTree as ET

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
try:
    from tools import venus_clouds
finally:
    sys.path.pop(0)

if __package__:
    from .test_venus_assets import MOD, read_dds_levels
else:
    from test_venus_assets import MOD, read_dds_levels


CLOUDS = Path("Textures/DonJVenusRelief/Clouds")
HEIGHTS = {"Deck": 48000, "Veil": 57000, "Cirrus": 70000}


class VenusCloudLayersTests(unittest.TestCase):
    def test_cloud_shells_follow_absolute_altitudes_and_westward_shear(self):
        planets = [
            planet for path in (MOD / "Data").glob("*.sbc")
            for planet in ET.parse(path).getroot().findall("Definition")
            if planet.findtext("Id/SubtypeId") == "DonJVenusRelief"
        ]
        self.assertEqual(len(planets), 1)
        max_height = 6051000 * float(planets[0].find("HillParams").get("Max"))
        layers = planets[0].findall("CloudLayers/CloudLayer")
        self.assertEqual(len(layers), 3)
        speeds = {}
        for layer in layers:
            self.assertEqual(layer.findtext("Model"), "Models/Environment/Sky/CloudSphere.mwm")
            self.assertEqual(layer.findtext("ScalingEnabled"), "false")
            self.assertEqual(len(layer.findall("Textures/Texture")), 1)
            path = Path(layer.findtext("Textures/Texture").replace("\\", "/"))
            self.assertEqual(path.parent, CLOUDS)
            self.assertEqual(path.suffix, ".dds")
            altitude = max_height * (1.0 + float(layer.findtext("RelativeAltitude"))) / 2.0
            self.assertAlmostEqual(altitude, HEIGHTS[path.stem], delta=0.01)
            axis = [float(layer.findtext("RotationAxis/" + xyz)) for xyz in "XYZ"]
            self.assertEqual(axis, [0, -1, 0])
            speeds[path.stem] = float(layer.findtext("AngularVelocity"))
        self.assertEqual(set(speeds), set(HEIGHTS))
        self.assertTrue(0 < speeds["Deck"] < speeds["Veil"] < speeds["Cirrus"])

    def test_procedural_layers_are_repeatable_independent_and_closed(self):
        fields = []
        for layer in venus_clouds.LAYERS:
            field = venus_clouds.cloud_field(layer, 256, 128)
            np.testing.assert_array_equal(field, venus_clouds.cloud_field(layer, 256, 128))
            np.testing.assert_array_equal(field[:, 0], field[:, -1])
            self.assertEqual(np.ptp(field[[0, -1]]), 0.0)
            self.assertTrue(np.all(np.abs(field) <= 1.0))
            self.assertGreater(field.std(), 0.2)
            for other in fields:
                self.assertLess(abs(np.corrcoef(field.ravel(), other.ravel())[0, 1]), 0.35)
            fields.append(field)
        self.assertEqual({layer.name for layer in venus_clouds.LAYERS}, set(HEIGHTS))

    def test_all_mips_preserve_color_and_dense_combined_cover(self):
        transmission = np.ones(12)
        colors = []
        for name in HEIGHTS:
            for suffix in ("cm", "alphamask", "ng"):
                path = MOD / CLOUDS / (name + "_" + suffix + ".dds")
                levels = read_dds_levels(path)
                self.assertEqual(len(levels), 12)
                for level, image in enumerate(levels):
                    with self.subTest(layer=name, texture=suffix, mip=level):
                        self.assertEqual(image.size, (max(1, 2048 >> level), max(1, 1024 >> level)))
                        red, green, blue, alpha = image.getextrema()
                        if suffix == "cm":
                            self.assertGreater(red[0], 180)
                            self.assertGreater(blue[0], 100)
                            self.assertEqual(alpha, (0, 0))
                        elif suffix == "alphamask":
                            self.assertEqual(alpha, (255, 255))
                            transmission[level] *= 1.0 - red[0] / 255.0
                        else:
                            self.assertGreaterEqual(blue[0], 248)
                            self.assertEqual(alpha, (0, 0))
                if suffix != "ng":
                    red = np.asarray(levels[0].getchannel(0), dtype=np.int16)
                    self.assertGreater(red.std(), 3)
                    self.assertLessEqual(np.max(np.abs(red[:, -1] - red[:, 0])), 16)
                    self.assertEqual(np.ptp(red[[0, -1]]), 0)
                    if suffix == "cm":
                        colors.append(red.mean())
        self.assertTrue(colors[0] < colors[1] < colors[2])
        self.assertLess(np.max(transmission), 0.01)


if __name__ == "__main__":
    unittest.main()
