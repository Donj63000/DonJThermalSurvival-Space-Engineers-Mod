import math
from pathlib import Path
import unittest
import xml.etree.ElementTree as ET


ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "Mod/Data"
XSI_TYPE = "{http://www.w3.org/2001/XMLSchema-instance}type"


class VenusAtmosphereGraphicsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.weather_root = ET.parse(DATA / "VenusWeather.sbc").getroot()
        cls.effects = cls.weather_root.findall("WeatherEffects/WeatherEffect")
        cls.weather = cls.effects[0]
        cls.planets = ET.parse(DATA / "PlanetGeneratorDefinitions.sbc").getroot().findall("Definition")

    def scalar(self, name):
        value = float(self.weather.findtext(name))
        self.assertTrue(math.isfinite(value), name)
        return value

    def test_native_weather_definition_is_bound_only_to_venus(self):
        self.assertEqual(len(self.effects), 1)
        self.assertEqual(self.weather.get(XSI_TYPE), "MyObjectBuilder_WeatherEffectDefinition")
        self.assertEqual(self.weather.findtext("Id/TypeId"), "WeatherEffectDefinition")
        subtype = self.weather.findtext("Id/SubtypeId")
        self.assertTrue(subtype.startswith("DonJVenus"))
        bound = [planet for planet in self.planets if planet.findtext("PersistentWeather") == subtype]
        self.assertEqual([planet.findtext("Id/SubtypeId") for planet in bound], ["DonJVenus"])
        all_effects = []
        for path in DATA.glob("*.sbc"):
            all_effects.extend(ET.parse(path).getroot().findall("WeatherEffects/WeatherEffect"))
        self.assertEqual(sum(effect.findtext("Id/SubtypeId", "").lower() == subtype.lower()
                             for effect in all_effects), 1)

    def test_haze_cannot_add_particles_damage_lightning_or_sound(self):
        for tag in ("HealthHazard", "RadiationHazard", "HazardNotification", "Lightning",
                    "EffectName", "AmbientSound"):
            self.assertIsNone(self.weather.find(tag), tag)
        for tag in ("ParticleCount", "ParticleRadius", "ParticleScale", "AmbientVolume",
                    "LightningIntervalMin", "LightningIntervalMax",
                    "LightningCharacterHitIntervalMin", "LightningCharacterHitIntervalMax",
                    "LightningGridHitIntervalMin", "LightningGridHitIntervalMax"):
            self.assertEqual(self.scalar(tag), 0.0, tag)

    def test_visual_weather_preserves_native_gameplay_and_thermal_inputs(self):
        for tag in ("WindOutputModifier", "FoliageWindModifier", "SolarOutputModifier",
                    "TemperatureModifier", "OxygenLevelModifier"):
            self.assertEqual(self.scalar(tag), 1.0, tag)
        venus = next(planet for planet in self.planets if planet.findtext("Id/SubtypeId") == "DonJVenus")
        self.assertEqual(venus.findtext("Atmosphere/Breathable"), "false")
        self.assertEqual(float(venus.findtext("Atmosphere/OxygenDensity")), 0.0)
        self.assertEqual(venus.findtext("DefaultSurfaceTemperature"), "ExtremeHot")

    def test_fog_preserves_nearby_geometry_and_filters_distant_sky(self):
        red, green, blue = (self.scalar("FogColor/" + channel) for channel in ("X", "Y", "Z"))
        self.assertTrue(0.0 < blue < green < red <= 1.0)
        density = self.scalar("FogDensity")
        multiplier = self.scalar("FogMultiplier")
        self.assertTrue(0.0 < density < 0.01)
        self.assertTrue(0.0 < multiplier <= 1.0)
        self.assertLess(multiplier * (1.0 - math.exp(-density * 25.0)), 0.05)
        self.assertGreater(multiplier * (1.0 - math.exp(-density * 1000.0)), 0.5)
        self.assertEqual(self.scalar("FogSkyboxMultiplier"), 1.0)
        self.assertTrue(0.8 <= self.scalar("FogAtmoMultiplier") <= 1.0)
        self.assertTrue(0.0 < self.scalar("SunIntensity") <= 15.0)


if __name__ == "__main__":
    unittest.main()
