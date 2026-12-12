import unittest
import xml.etree.ElementTree as ET

import numpy as np
from PIL import Image

from tools.venus_volcanic_surface import BASE, ROCKS, surface_maps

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
        signatures = {field: set() for field in ("ColorMetal", "NormalGloss", "Ext")}
        distant_scales = set()
        for m in self.materials:
            name = definition_id(m)[1].removeprefix("DonJVenus")
            with self.subTest(material=name):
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
                for color, normal in zip(colors, normals):
                    self.assertTrue(local_asset_path(color.text).is_file())
                    self.assertTrue(local_asset_path(normal.text).is_file())
                    self.assertEqual(color.text.replace("_cm.dds", "_ng.dds"), normal.text)
                self.assertEqual(colors[0].text, m.findtext("ColorMetalXZnY"))
                self.assertEqual(normals[0].text, m.findtext("NormalGlossXZnY"))
                directory = SURFACE if name in BASE else VOLCANIC.parent
                stem = "Volcanic" if name == "LavaFlow" else name
                distant = "Ridges" if name in ("Highlands", "Tessera", "Scarp") else "Plains"
                for field, suffix in (("ColorMetal", "cm"), ("NormalGloss", "ng"), ("Ext", "add")):
                    target = directory / f"{stem}_{suffix}.dds"
                    far = VOLCANIC.parent / f"{distant}_{suffix}.dds"
                    self.assertTrue(target.is_file())
                    self.assertTrue(far.is_file())
                    for axis in ("XZnY", "Y"):
                        self.assertEqual(local_asset_path(m.findtext(field + axis)), target)
                        for level in ("Far1", "Far2"):
                            self.assertEqual(local_asset_path(m.findtext(field + axis + level)), far)
                    signatures[field].add(target)
                self.assertEqual(float(m.findtext("InitialScale")), ROCKS[name].meters)
                for key in ("InitialScale", "ScaleMultiplier", "Far1Scale", "Far2Scale",
                            "InitialDistance", "Far1Distance", "Far2Distance"):
                    self.assertGreater(float(m.findtext(key)), 0)
                    self.assertEqual(m.findtext(key), m.findtext("SimpleTilingSetup/" + key))
                for suffix in ("Scale", "Distance"):
                    near, first, second = [float(m.findtext(prefix + suffix)) for prefix in ("Initial", "Far1", "Far2")]
                    self.assertTrue(near < first < second)
                distant_scales.add((m.findtext("Far1Scale"), m.findtext("Far2Scale")))
        self.assertEqual(len(distant_scales), len(MATERIALS))
        for paths in signatures.values():
            self.assertEqual(len(paths), len(MATERIALS))

    def test_distant_rocks_keep_their_tone_and_lose_small_scale_contrast(self):
        def sample(material, channel, distance):
            with Image.open(local_asset_path(material.findtext(channel + "Y" + distance))) as image:
                # J'échantillonne les tuiles BC7 décodées, avant le filtrage du jeu.
                return np.asarray(image)[::8, ::8, :3].astype(np.float32)

        for material in self.materials:
            with self.subTest(material=definition_id(material)[1]):
                close = sample(material, "ColorMetal", "")
                distant = sample(material, "ColorMetal", "Far1")
                np.testing.assert_allclose(close.mean(axis=(0, 1)), distant.mean(axis=(0, 1)), atol=14)
                self.assertLess(float(distant[:, :, 0].std()), float(close[:, :, 0].std()))
                self.assertGreater(float(distant[:, :, 0].std()), 3)
                close_normal = sample(material, "NormalGloss", "")
                distant_normal = sample(material, "NormalGloss", "Far1")
                self.assertLess(float(distant_normal[:, :, :2].std()), float(close_normal[:, :, :2].std()))

    def test_rock_spawning_stays_local_and_bounded(self):
        collections = {definition_id(n)[1]: n for n in self.rocks
                       if definition_id(n)[0] == "VoxelMapCollectionDefinition"}
        modifiers = {definition_id(n)[1]: n for n in self.rocks
                     if definition_id(n)[0] == "VoxelMaterialModifierDefinition"}
        self.assertEqual(len(collections) + len(modifiers), len(self.rocks))
        self.assertEqual(self.environment.findtext("MaxSyncLod"), "0")
        candidates = float(self.environment.findtext("SectorSize")) ** 2 * float(self.environment.findtext("ItemsPerSqMeter"))
        totals = {}
        slopes = {}
        used = set()
        for mapping in self.environment.findall("EnvironmentMappings/Mapping"):
            self.assertEqual(mapping.findtext("Biome"), "0")
            material = mapping.findtext("Material")
            slopes[material] = float(mapping.find("Slope").get("Max"))
            self.assertTrue(0 < slopes[material] <= 42)
            expected = []
            for item in mapping.findall("Item"):
                self.assertEqual(item.get("Type"), "VoxelMap")
                used.add(item.get("Subtype"))
                if material == MATERIALS[40]:
                    collection = collections[item.get("Subtype")]
                    modifier = modifiers[collection.findtext("Modifier")]
                    self.assertEqual({change.get("To") for change in modifier.findall("Options/Option/Change")},
                                     {MATERIALS[40], MATERIALS[80]})
                count = float(item.get("Density")) * candidates
                self.assertGreater(count, 0)
                if item.get("Subtype").endswith("LargeRocks"):
                    self.assertLess(count, 0.05)
                expected.append(count)
            self.assertEqual(len(expected), 3)
            self.assertTrue(1 < sum(expected) < 9)
            totals[mapping.findtext("Material")] = sum(expected)
        self.assertGreater(totals[MATERIALS[40]], totals[MATERIALS[20]] * 4)
        self.assertGreater(totals[MATERIALS[40]], totals[MATERIALS[80]] * 4)
        self.assertLess(totals[MATERIALS[30]], totals[MATERIALS[10]])
        self.assertLess(totals[MATERIALS[10]], 3)
        self.assertLess(totals[MATERIALS[50]], totals[MATERIALS[60]])
        scatter = {definition_id(m)[1]: float(m.findtext("FoliageDensity")) for m in self.materials}
        self.assertLess(scatter[MATERIALS[20]], scatter[MATERIALS[30]])
        self.assertLess(scatter[MATERIALS[30]], scatter[MATERIALS[10]])
        self.assertLess(scatter[MATERIALS[10]], 1)
        self.assertGreater(scatter[MATERIALS[40]], 2 * scatter[MATERIALS[10]])
        self.assertLess(slopes[MATERIALS[80]], slopes[MATERIALS[40]])
        self.assertLess(slopes[MATERIALS[30]], slopes[MATERIALS[40]])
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
        expected = np.asarray(surface_maps("LavaFlow")["cm"]).astype(np.int16)
        compressed = np.asarray(images[0])
        self.assertLess(float(np.abs(expected - compressed).mean()), 2.0)
        for image in images:
            pixels = np.asarray(image)
            self.assertLessEqual(pixels[:, :, 3].max(), 1)
            self.assertTrue(0.55 < pixels[:, :, :3].mean() / original < 0.82)
        self.assertGreater(compressed[:, :, 0].std(), 5)


if __name__ == "__main__":
    unittest.main()
