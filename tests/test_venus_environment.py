import math
from pathlib import Path
import unittest
import xml.etree.ElementTree as ET


ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "Mod/Data"
XSI_TYPE = "{http://www.w3.org/2001/XMLSchema-instance}type"
MATERIALS = {"DonJVenusBasalt", "DonJVenusRegolith", "DonJVenusHighlands"}
VANILLA_ROCK_STORAGE = {
    "stone_smallstone", "stone_mediumstone", "stone_largestone",
    "moonrocks_smallstone", "moonrocks_mediumstone", "moonrocks_largestone"
}


def definition_id(definition):
    identity = definition.find("Id")
    return (
        (identity.get("Type") or identity.findtext("TypeId")).removeprefix("MyObjectBuilder_"),
        identity.get("Subtype") or identity.findtext("SubtypeId")
    )


class VenusEnvironmentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.environment = ET.parse(DATA / "DonJVenusEnvironment.sbc").getroot().find("Definition")
        cls.rocks = ET.parse(DATA / "DonJVenusRockCollections.sbc").getroot().findall("Definition")
        cls.collections = {
            definition_id(node)[1]: node for node in cls.rocks
            if definition_id(node)[0] == "VoxelMapCollectionDefinition"
        }
        cls.modifiers = {
            definition_id(node)[1]: node for node in cls.rocks
            if definition_id(node)[0] == "VoxelMaterialModifierDefinition"
        }

    def test_planet_links_the_environment_with_supported_serializer_types(self):
        planet = ET.parse(DATA / "PlanetGeneratorDefinitions.sbc").getroot().find("Definition")
        environment = planet.find("Environment")
        self.assertIsNotNone(environment)
        self.assertEqual(environment.get("Type").removeprefix("MyObjectBuilder_"), "ProceduralWorldEnvironment")
        self.assertEqual(environment.get("Subtype"), definition_id(self.environment)[1])
        self.assertEqual(self.environment.get(XSI_TYPE), "VR.ProceduralWorldEnvironment")
        self.assertEqual(planet.find("PlanetMaps").get("Biome"), "true")
        self.assertIsNone(planet.find("AnimalSpawnInfo"))
        self.assertIsNone(planet.find("NightAnimalSpawnInfo"))

    def test_spawn_graph_resolves_to_native_physical_rocks(self):
        types = {node.get("Name"): node for node in self.environment.findall("ItemTypes/Item")}
        self.assertEqual(set(types), {"VoxelMap"})
        rock_type = types["VoxelMap"]
        self.assertEqual(rock_type.find("Provider").get("Subtype"), "Memory")
        self.assertEqual(rock_type.find("Proxy").get("Subtype"), "VoxelMap")
        self.assertEqual(int(rock_type.findtext("LodFrom")), 0)
        self.assertEqual(int(rock_type.findtext("LodTo")), -1)
        self.assertEqual(int(self.environment.findtext("MaxSyncLod")), 0)
        used = set()
        for item in self.environment.findall("EnvironmentMappings/Mapping/Item"):
            self.assertIn(item.get("Type"), types)
            self.assertIn(item.get("Subtype"), self.collections)
            used.add(item.get("Subtype"))
        self.assertEqual(used, set(self.collections))
        for name, collection in self.collections.items():
            with self.subTest(collection=name):
                self.assertEqual(collection.get(XSI_TYPE), "VR.EI.VoxelMapCollection")
                self.assertIn(collection.findtext("Modifier"), self.modifiers)
                storage = collection.findall("Storage")
                self.assertGreaterEqual(len(storage), 2)
                for entry in storage:
                    self.assertIn(entry.get("Storage"), VANILLA_ROCK_STORAGE)
                    weight = float(entry.get("Probability"))
                    self.assertTrue(math.isfinite(weight) and weight > 0)

    def test_all_substrates_allow_rocks_from_lowlands_to_highlands(self):
        mappings = self.environment.findall("EnvironmentMappings/Mapping")
        self.assertEqual({m.findtext("Material") for m in mappings}, MATERIALS)
        for mapping in mappings:
            with self.subTest(material=mapping.findtext("Material")):
                self.assertEqual([int(b.text) for b in mapping.findall("Biome")], [0])
                height, latitude, longitude, slope = [mapping.find(tag) for tag in ("Height", "Latitude", "Longitude", "Slope")]
                self.assertLessEqual(float(height.get("Min")), 0)
                self.assertGreaterEqual(float(height.get("Max")), 1)
                self.assertLessEqual(float(latitude.get("Min")), 0)
                self.assertGreaterEqual(float(latitude.get("Max")), 90)
                self.assertEqual(latitude.get("Mirror"), "true")
                self.assertLessEqual(float(longitude.get("Min")), -180)
                self.assertGreaterEqual(float(longitude.get("Max")), 180)
                self.assertEqual(float(slope.get("Min")), 0)
                self.assertGreaterEqual(float(slope.get("Max")), 40)
                self.assertLessEqual(float(slope.get("Max")), 60)

    def test_density_is_bounded_and_large_outcrops_remain_rare(self):
        sector = float(self.environment.findtext("SectorSize"))
        candidates = sector * sector * float(self.environment.findtext("ItemsPerSqMeter"))
        self.assertTrue(math.isfinite(candidates) and 1 <= candidates <= 300)
        for mapping in self.environment.findall("EnvironmentMappings/Mapping"):
            density = {item.get("Subtype"): float(item.get("Density")) for item in mapping.findall("Item")}
            self.assertTrue(all(math.isfinite(d) and d > 0 for d in density.values()))
            total = sum(density.values())
            self.assertLess(total, 1)
            self.assertGreater(candidates * total, 1)
            self.assertLess(candidates * total, 10)
            small = sum(d for name, d in density.items() if "Small" in name)
            medium = sum(d for name, d in density.items() if "Medium" in name)
            large = sum(d for name, d in density.items() if "Large" in name)
            self.assertGreater(small, medium * 5)
            self.assertGreater(medium, large * 5)
            self.assertLess(candidates * large, 0.1)

    def test_prefab_materials_are_replaced_without_foreign_surface_colors(self):
        available = {}
        for path in DATA.rglob("*.sbc"):
            for node in ET.parse(path).getroot().iter():
                if node.find("Id") is not None:
                    type_name, subtype = definition_id(node)
                    if type_name in {"VoxelMaterialDefinition", "Dx11VoxelMaterialDefinition"}:
                        available[subtype] = node
        for name, modifier in self.modifiers.items():
            with self.subTest(modifier=name):
                self.assertEqual(modifier.get(XSI_TYPE), "MyObjectBuilder_VoxelMaterialModifierDefinition")
                options = modifier.findall("Options/Option")
                self.assertEqual(len(options), 1)
                self.assertGreater(float(options[0].get("Chance")), 0)
                changes = options[0].findall("Change")
                self.assertEqual({c.get("From") for c in changes}, {"Stone", "MoonRocks", "MoonSoil"})
                for change in changes:
                    self.assertIn(change.get("To"), MATERIALS)
                    self.assertIn(change.get("To"), available)
                    material = available[change.get("To")]
                    self.assertEqual(material.findtext("MinedOre"), "Stone")
                    self.assertEqual(material.findtext("IsRare", "false"), "false")


if __name__ == "__main__":
    unittest.main()
