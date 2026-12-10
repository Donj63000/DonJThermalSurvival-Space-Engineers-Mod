import unittest
import xml.etree.ElementTree as ET

import numpy as np
from PIL import Image

from tools.venus_volcanic_surface import volcanic_albedo

if __package__:
    from .test_venus_environment import DATA, VANILLA_ROCK_STORAGE, definition_id
    from .test_venus_surface import MOD, SURFACE, local_asset_path, read_bc7_levels
else:
    from test_venus_environment import DATA, VANILLA_ROCK_STORAGE, definition_id
    from test_venus_surface import MOD, SURFACE, local_asset_path, read_bc7_levels


VOLCANIC = MOD / "Textures/DonJVenusRelief/Surface/Volcanic_cm.dds"
MATERIALS = {10: "DonJVenusBasalt", 20: "DonJVenusLavaFlow", 30: "DonJVenusRegolith",
             40: "DonJVenusTalus", 50: "DonJVenusHighlands", 60: "DonJVenusTessera",
             70: "DonJVenusCaldera", 80: "DonJVenusScarp"}


class VenusReliefMaterialsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.environment = ET.parse(DATA / "DonJVenusReliefEnvironment.sbc").find("Definition")
        cls.rocks = [node for filename in ("DonJVenusRockCollections.sbc", "DonJVenusReliefRocks.sbc")
                     for node in ET.parse(DATA / filename).findall("Definition")]
        cls.materials = [node for filename in ("VenusVoxelMaterials.sbc", "DonJVenusReliefMaterials.sbc")
                         for node in ET.parse(DATA / filename).findall("VoxelMaterials/VoxelMaterial")]

    def test_planet_references_every_rock_substrate_once(self):
        planets = [p for path in DATA.glob("*.sbc") for p in ET.parse(path).findall("Definition")
                   if p.findtext("Id/SubtypeId") == "DonJVenusRelief"]
        self.assertEqual(len(planets), 1)
        self.assertEqual(planets[0].find("Environment").get("Subtype"), definition_id(self.environment)[1])
        mappings = planets[0].findall("CustomMaterialTable/Material")
        self.assertCountEqual([(int(m.get("Value")), m.get("Material")) for m in mappings], MATERIALS.items())
        self.assertCountEqual([definition_id(m)[1] for m in self.materials], MATERIALS.values())
        self.assertCountEqual([m.text for m in self.environment.findall("EnvironmentMappings/Mapping/Material")],
                              MATERIALS.values())

    def test_distinct_stone_surfaces_are_available_at_both_shader_qualities(self):
        signatures = set()
        for m in self.materials:
            with self.subTest(material=definition_id(m)[1]):
                self.assertEqual(m.findtext("MinedOre"), "Stone")
                self.assertEqual(m.findtext("CanBeHarvested"), "true")
                for key in ("SpawnsInAsteroids", "SpawnsFromMeteorites", "IsRare", "IsIndestructible"):
                    self.assertEqual(m.findtext(key), "false")
                self.assertEqual(m.findtext("FoliageType"), "1")
                self.assertTrue(0 < float(m.findtext("FoliageDensity")) <= 2)
                colors = m.findall("FoliageColorTextureArray/Color")
                normals = m.findall("FoliageNormalTextureArray/Normal")
                self.assertTrue(colors)
                self.assertEqual(len(colors), len(normals))
                for texture in colors + normals + [m.find(k + "XZnY") for k in ("ColorMetal", "NormalGloss", "Ext")]:
                    self.assertTrue(local_asset_path(texture.text).is_file())
                for key in ("InitialScale", "ScaleMultiplier", "Far1Scale", "Far2Scale"):
                    self.assertGreater(float(m.findtext(key)), 0)
                    self.assertEqual(m.findtext(key), m.findtext("SimpleTilingSetup/" + key))
                signatures.add((m.findtext("ColorMetalXZnY"), float(m.findtext("InitialScale"))))
        self.assertEqual(len(signatures), len(MATERIALS))

    def test_rock_spawning_stays_local_and_bounded(self):
        collections = {definition_id(n)[1]: n for n in self.rocks
                       if definition_id(n)[0] == "VoxelMapCollectionDefinition"}
        modifiers = {definition_id(n)[1]: n for n in self.rocks
                     if definition_id(n)[0] == "VoxelMaterialModifierDefinition"}
        self.assertEqual(len(collections) + len(modifiers), len(self.rocks))
        self.assertEqual(self.environment.findtext("MaxSyncLod"), "0")
        candidates = float(self.environment.findtext("SectorSize")) ** 2 * float(self.environment.findtext("ItemsPerSqMeter"))
        totals = {}
        used = set()
        for mapping in self.environment.findall("EnvironmentMappings/Mapping"):
            self.assertEqual(mapping.findtext("Biome"), "0")
            self.assertTrue(0 < float(mapping.find("Slope").get("Max")) <= 55)
            expected = []
            for item in mapping.findall("Item"):
                self.assertEqual(item.get("Type"), "VoxelMap")
                used.add(item.get("Subtype"))
                count = float(item.get("Density")) * candidates
                self.assertGreater(count, 0)
                if item.get("Subtype").endswith("LargeRocks"):
                    self.assertLess(count, 0.05)
                expected.append(count)
            self.assertEqual(len(expected), 3)
            self.assertTrue(1 < sum(expected) < 9)
            totals[mapping.findtext("Material")] = sum(expected)
        self.assertGreater(totals[MATERIALS[40]], totals[MATERIALS[20]] * 4)
        self.assertEqual(used, set(collections))
        for collection in collections.values():
            self.assertIn(collection.findtext("Modifier"), modifiers)
            entries = collection.findall("Storage")
            self.assertAlmostEqual(sum(float(n.get("Probability")) for n in entries), 1)
            for entry in entries:
                self.assertIn(entry.get("Storage"), VANILLA_ROCK_STORAGE)
                self.assertGreater(float(entry.get("Probability")), 0)
        for modifier in modifiers.values():
            options = modifier.findall("Options/Option")
            self.assertAlmostEqual(sum(float(o.get("Chance")) for o in options), 1)
            for option in options:
                self.assertGreater(float(option.get("Chance")), 0)
                changes = option.findall("Change")
                self.assertCountEqual([c.get("From") for c in changes], ("Stone", "MoonRocks", "MoonSoil"))
                for change in changes:
                    self.assertIn(change.get("To"), MATERIALS.values())

    def test_lava_color_preserves_nonmetallic_channels_and_mip_contrast(self):
        texture_format, images = read_bc7_levels(VOLCANIC)
        self.assertEqual(texture_format, 99)
        self.assertEqual(images[0].size, (2048, 2048))
        with Image.open(SURFACE / "Basalt_cm.dds") as basalt:
            original = np.asarray(basalt)[:, :, :3].mean()
            expected = np.asarray(volcanic_albedo(basalt)).astype(np.int16)
        compressed = np.asarray(images[0])
        self.assertLess(float(np.abs(expected - compressed).mean()), 2.0)
        for image in images:
            pixels = np.asarray(image)
            self.assertLessEqual(pixels[:, :, 3].max(), 1)
            self.assertTrue(0.55 < pixels[:, :, :3].mean() / original < 0.82)
        self.assertGreater(compressed[:, :, 0].std(), 5)
        with self.assertRaises(ValueError):
            volcanic_albedo(Image.new("RGBA", (64, 32)))


if __name__ == "__main__":
    unittest.main()
