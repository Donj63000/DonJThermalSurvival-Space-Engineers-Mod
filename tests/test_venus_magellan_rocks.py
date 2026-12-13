import gzip
from pathlib import Path
import struct
import unittest
import xml.etree.ElementTree as ET


MOD = Path(__file__).resolve().parents[1] / "Mod"
DATA = MOD / "Data"
PREFIX = "DonJVenusMagellan"
XSI_TYPE = "{http://www.w3.org/2001/XMLSchema-instance}type"


def definitions(filename):
    return ET.parse(DATA / (filename + ".sbc")).getroot()


class MagellanRocksTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.planet = definitions("DonJVenusReliefs").find("Definition")
        cls.environment = definitions(PREFIX + "Environment").find("Definition")
        cls.mappings = cls.environment.findall("EnvironmentMappings/Mapping")
        cls.rocks = definitions(PREFIX + "Rocks")
        cls.collections = {d.find("Id").get("Subtype"): d for d in cls.rocks.findall("Definition")}

    def test_only_the_public_planet_uses_the_new_physical_environment(self):
        name = self.environment.find("Id").get("Subtype")
        self.assertEqual(self.planet.find("Environment").get("Subtype"), name)
        for legacy, expected in (("DonJVenusRelief", "DonJVenusReliefEnvironment"),
                                 ("PlanetGeneratorDefinitions", "DonJVenusEnvironment")):
            self.assertEqual(definitions(legacy).find("Definition/Environment").get("Subtype"), expected)
        self.assertEqual(self.environment.get(XSI_TYPE), "VR.ProceduralWorldEnvironment")
        self.assertEqual(self.environment.findtext("MaxSyncLod"), "0")
        item, = self.environment.findall("ItemTypes/Item")
        self.assertEqual(item.get("Name"), "VoxelMap")
        self.assertEqual(item.findtext("LodFrom"), "0")
        self.assertEqual(item.findtext("LodTo"), "-1")
        self.assertEqual(item.find("Provider").get("Subtype"), "Memory")
        self.assertEqual(item.find("Proxy").get("Subtype"), "VoxelMap")

    def test_rocks_are_local_stone_storages_with_a_bounded_compressed_size(self):
        entries = self.rocks.findall("VoxelMapStorages/VoxelMapStorage")
        self.assertEqual(len(entries), 10)
        paths = set()
        names = set()
        for entry in entries:
            self.assertEqual(entry.findtext("Id/TypeId"), "VoxelMapStorageDefinition")
            path = MOD / entry.findtext("StorageFile").replace("\\", "/")
            self.assertEqual(path.parent, MOD / "VoxelMaps/DonJVenusMagellan")
            name = entry.findtext("Id/SubtypeId")
            self.assertEqual(name, PREFIX + path.stem)
            self.assertNotIn(name, names)
            names.add(name)
            paths.add(path)
            data = gzip.decompress(path.read_bytes())
            self.assertEqual(data[:8], b"\x06Octree\x02")
            self.assertEqual(data[10:13], b"\x01\x01\x11")
            self.assertEqual(struct.unpack_from("<4I", data, 13), (4, 32, 32, 32))
            self.assertEqual(data[30:44], b"\x02\x01\x0b\x01\x00\x00\x00\x00\x05Stone")
        self.assertEqual(paths, set((MOD / "VoxelMaps/DonJVenusMagellan").glob("*.vx2")))
        self.assertLess(sum(p.stat().st_size for p in paths), 16 * 1024)
        self.assertEqual(len({gzip.decompress(p.read_bytes()) for p in paths}), len(paths))
        self.assertEqual(names, {s.get("Storage") for s in self.rocks.findall("Definition/Storage")})

    def test_every_substrate_selects_an_appropriate_native_modifier_and_distribution(self):
        materials = {m.get("Material") for m in self.planet.findall("CustomMaterialTable/Material")}
        self.assertCountEqual([m.findtext("Material") for m in self.mappings], materials)
        existing = {d.find("Id").get("Subtype"): d
                    for f in ("DonJVenusRockCollections", "DonJVenusReliefRocks")
                    for d in definitions(f).findall("Definition")}
        counts = {}
        terrain = {}
        candidates = float(self.environment.findtext("ItemsPerSqMeter")) * float(self.environment.findtext("SectorSize")) ** 2
        self.assertEqual(candidates, 136)
        for mapping in self.mappings:
            key = mapping.findtext("Material").removeprefix("DonJVenus")
            items = mapping.findall("Item")
            self.assertTrue(all(i.get("Type") == "VoxelMap" for i in items))
            self.assertEqual(mapping.findtext("Biome"), "0")
            self.assertTrue(0 < float(mapping.find("Slope").get("Max")) <= 37)
            self.assertEqual(items[0].get("Subtype"), PREFIX + key + "Rocks")
            collection = self.collections[items[0].get("Subtype")]
            self.assertEqual(collection.get(XSI_TYPE), "VR.EI.VoxelMapCollection")
            modifier = existing[collection.findtext("Modifier")]
            self.assertEqual(modifier.get(XSI_TYPE), "MyObjectBuilder_VoxelMaterialModifierDefinition")
            for option in modifier.findall("Options/Option"):
                replacement, = [c.get("To") for c in option.findall("Change") if c.get("From") == "Stone"]
                self.assertIn(replacement, materials)
            distribution = {}
            for shape in collection.findall("Storage"):
                group = shape.get("Storage").removeprefix(PREFIX)[:-2]
                probability = float(shape.get("Probability"))
                self.assertGreater(probability, 0)
                distribution[group] = distribution.get(group, 0) + probability
            self.assertAlmostEqual(sum(distribution.values()), 1)
            terrain[key] = distribution
            counts[key] = candidates * sum(float(i.get("Density")) for i in items)
            self.assertTrue(1 < counts[key] < 8.5)
            for rare in items[1:]:
                self.assertIn(rare.get("Subtype"), existing)
                self.assertTrue(rare.get("Subtype").endswith("SmallRocks"))
                self.assertLess(float(rare.get("Density")) * candidates, 0.11)
        self.assertEqual(len(self.collections), len(self.mappings))
        self.assertGreater(counts["Talus"], 4 * counts["LavaFlow"])
        self.assertGreater(terrain["Regolith"]["Shards"], 0.8)
        self.assertGreater(terrain["Talus"]["Shards"], 0.6)
        self.assertGreater(terrain["Basalt"]["Slab"], 0.6)
        self.assertGreater(terrain["LavaFlow"]["Slab"], 0.7)
        self.assertGreaterEqual(terrain["Tessera"]["Ridge"], 0.5)


if __name__ == "__main__":
    unittest.main()
