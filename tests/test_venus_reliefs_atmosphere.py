import math
from pathlib import Path
import unittest
import xml.etree.ElementTree as ET

import numpy as np

from tools import venus_reliefs_clouds as clouds

if __package__:
    from .test_venus_assets import MOD, read_dds_levels
else:
    from test_venus_assets import MOD, read_dds_levels


DATA = MOD / "Data"
CLOUDS = Path("Textures/DonJVenusReliefs/Clouds")
HEIGHTS = {"Deck": 48000, "Veil": 57000, "Cirrus": 70000}


class VenusReliefsAtmosphereTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.planet = ET.parse(DATA / "DonJVenusReliefs.sbc").find("Definition")
        cls.weather = ET.parse(DATA / "DonJVenusReliefsWeather.sbc").find("WeatherEffects/WeatherEffect")

    def test_new_atmosphere_matches_unexaggerated_terrain_and_uses_its_own_weather(self):
        base = ET.parse(DATA / "PlanetGeneratorDefinitions.sbc").find("Definition")
        self.assertEqual(self.planet.findtext("DisplayName"), "Venus")
        self.assertEqual(len(self.planet.findall("Public")), 1)
        self.assertEqual(self.planet.findtext("Public"), "true")
        self.assertEqual(self.planet.findtext("FolderName"), "DonJVenusReliefs")
        self.assertEqual(self.planet.find("HillParams").attrib, base.find("HillParams").attrib)
        for field in ("SurfaceGravity", "Atmosphere/Breathable", "Atmosphere/OxygenDensity",
                      "Atmosphere/LimitAltitude", "Atmosphere/MaxWindSpeed", "DefaultSurfaceTemperature"):
            self.assertEqual(self.planet.findtext(field), base.findtext(field))
        subtype = self.weather.findtext("Id/SubtypeId")
        self.assertEqual(subtype, "DonJVenusReliefsHaze")
        bindings = []
        definitions = 0
        for path in DATA.glob("*.sbc"):
            root = ET.parse(path).getroot()
            bindings.extend(planet.findtext("Id/SubtypeId") for planet in root.findall("Definition")
                            if planet.findtext("PersistentWeather") == subtype)
            definitions += sum(effect.findtext("Id/SubtypeId") == subtype
                               for effect in root.findall("WeatherEffects/WeatherEffect"))
        self.assertEqual(bindings, ["DonJVenusReliefs"])
        self.assertEqual(definitions, 1)

    def test_golden_haze_does_not_change_gameplay(self):
        color = tuple(round(float(self.weather.findtext("FogColor/" + channel)) * 255) for channel in "XYZ")
        self.assertEqual(color, (240, 201, 23))
        self.assertEqual(float(self.weather.findtext("FogDensity")), 0.0034)
        self.assertEqual(float(self.weather.findtext("FogAtmoMultiplier")), 1.014)
        self.assertEqual(float(self.weather.findtext("FogMultiplier")), 0.97)
        self.assertEqual(float(self.weather.findtext("FogSkyboxMultiplier")), 1)
        self.assertTrue(0.97 <= float(self.weather.findtext("ShadowFadeout")) < 1.0)
        self.assertTrue(0 < float(self.weather.findtext("SunIntensity")) < 6)
        for tag in ("WindOutputModifier", "FoliageWindModifier", "SolarOutputModifier",
                    "TemperatureModifier", "OxygenLevelModifier"):
            self.assertEqual(float(self.weather.findtext(tag)), 1.0, tag)
        for tag in ("ParticleCount", "AmbientVolume", "LightningIntervalMin", "LightningIntervalMax",
                    "LightningCharacterHitIntervalMin", "LightningCharacterHitIntervalMax",
                    "LightningGridHitIntervalMin", "LightningGridHitIntervalMax"):
            self.assertEqual(float(self.weather.findtext(tag)), 0.0, tag)
        for tag in ("HealthHazard", "RadiationHazard", "HazardNotification", "Lightning", "EffectName"):
            self.assertIsNone(self.weather.find(tag), tag)

    def test_rock_lighting_is_warm_and_consistent_when_weather_takes_over(self):
        atmosphere = self.planet.find("AtmosphereSettings")
        for field in ("SunColor", "SunSpecularColor"):
            rgb = [float(atmosphere.findtext(field + "/" + c)) for c in "XYZ"]
            self.assertEqual(rgb, [float(self.weather.findtext(field + "/" + c)) for c in "XYZ"])
            red, green, blue = rgb
            self.assertTrue(red > green >= 0.82 * red)
            self.assertTrue(0.30 * red <= blue < 0.52 * red)
        for field in ("RayleighScattering", "MieColorScattering"):
            red, green, blue = [float(atmosphere.findtext(field + "/" + c)) for c in "XYZ"]
            self.assertTrue(0 < red < green < blue < 3 * red)

    def test_scaled_heights_and_westward_rotation(self):
        maximum = float(self.planet.find("HillParams").get("Max")) * 6051000.0
        self.assertAlmostEqual(maximum * float(self.planet.findtext("Atmosphere/LimitAltitude")),
                               200000.0, delta=0.01)
        layers = self.planet.findall("CloudLayers/CloudLayer")
        self.assertEqual(len(layers), 3)
        previous = 0
        for layer, (name, height) in zip(layers, HEIGHTS.items()):
            actual = maximum * (1.0 + float(layer.findtext("RelativeAltitude"))) / 2.0
            self.assertAlmostEqual(actual, height, delta=0.01)
            for tag, expected in (("Start", 60000), ("End", 42000)):
                relative = float(layer.findtext("FadeOutRelativeAltitude" + tag))
                self.assertAlmostEqual(maximum * (1.0 + relative) / 2.0, expected, delta=0.01)
            self.assertEqual(layer.findtext("ScalingEnabled"), "false")
            self.assertEqual(Path(layer.findtext("Textures/Texture")), CLOUDS / (name + ".dds"))
            self.assertEqual([float(layer.findtext("RotationAxis/" + axis)) for axis in "XYZ"], [0, -1, 0])
            speed = float(layer.findtext("AngularVelocity"))
            self.assertTrue(math.isfinite(speed) and previous < speed)
            previous = speed

    def test_layer_fields_close_at_the_poles_and_masks_tile_in_both_directions(self):
        fields = []
        for layer in clouds.LAYERS:
            field, mask = clouds.cloud_fields(layer, 512, 256)
            other, other_mask = clouds.cloud_fields(layer, 512, 256)
            np.testing.assert_array_equal(field, other)
            np.testing.assert_array_equal(mask, other_mask)
            for samples in (field, mask):
                np.testing.assert_array_equal(samples[:, 0], samples[:, -1])
                self.assertEqual(np.ptp(samples[[0, -1]]), 0.0)
                self.assertTrue(np.all(np.abs(samples) <= 1.0))
                self.assertGreater(samples.std(), 0.2)
            for previous in fields:
                self.assertLess(abs(np.corrcoef(previous.ravel(), field.ravel())[0, 1]), 0.35)
            fields.append(field)

    def test_shipped_cloud_textures_have_dense_masks_and_subtle_cream_structure(self):
        brightness = []
        for name in HEIGHTS:
            for suffix in ("cm", "alphamask", "ng"):
                levels = read_dds_levels(MOD / CLOUDS / (name + "_" + suffix + ".dds"))
                self.assertEqual(len(levels), 13)
                for mip, image in enumerate(levels):
                    with self.subTest(layer=name, texture=suffix, mip=mip):
                        self.assertEqual(image.size, (max(1, 4096 >> mip), max(1, 2048 >> mip)))
                        red, green, blue, alpha = image.getextrema()
                        if suffix == "alphamask":
                            self.assertGreaterEqual(red[0], 230)
                            self.assertEqual(alpha, (255, 255))
                        elif suffix == "cm":
                            self.assertTrue(120 <= blue[0] < green[0] < red[0])
                            self.assertEqual(alpha, (0, 0))
                        else:
                            self.assertEqual(blue, (255, 255))
                            self.assertEqual(alpha, (0, 0))
                if suffix != "ng":
                    red = np.asarray(levels[0].getchannel(0), dtype=np.int16)
                    self.assertLessEqual(np.max(np.abs(red[:, -1] - red[:, 0])), 12)
                    self.assertEqual(np.ptp(red[[0, -1]]), 0)
                    self.assertTrue(2 < red.std() < 9)
                    if suffix == "cm":
                        brightness.append(red.mean())
        self.assertTrue(brightness[0] < brightness[1] < brightness[2])


if __name__ == "__main__":
    unittest.main()
