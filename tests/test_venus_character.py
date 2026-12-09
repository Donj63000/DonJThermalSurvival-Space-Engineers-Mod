import json
import math
from pathlib import Path
import unittest
import xml.etree.ElementTree as ET


ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "Mod/Data"
SUBTYPE = "DonJVenusReinforcedSuit"


class VenusCharacterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.character = ET.parse(DATA / "DonJVenusCharacter.sbc").getroot().find("Characters/Character")
        cls.components = ET.parse(DATA / "DonJVenusCharacterComponents.sbc").getroot()
        cls.rig = json.loads((ROOT / "tools/assets/venus_suit_rig.json").read_text())
        cls.bones = {bone["name"] for bone in cls.rig["bones"]}

    def test_selectable_custom_identity_preserves_native_animation_contract(self):
        c = self.character
        self.assertEqual(c.findtext("Id/TypeId"), "MyObjectBuilder_Character")
        self.assertEqual(c.findtext("Id/SubtypeId"), SUBTYPE)
        self.assertEqual(c.findtext("Name"), SUBTYPE)
        for field in ("Public", "UsableByPlayer", "AvailableInSurvival", "EnableFirstPersonView"):
            self.assertEqual(c.findtext(field), "true")
        self.assertEqual(c.findtext("Skeleton"), "Humanoid")
        self.assertEqual(c.findtext("AnimationController"), "Default_Astronaut")
        self.assertEqual(c.findtext("Model").replace("\\", "/"),
            "Models/Characters/DonJVenusReinforcedSuit/DonJVenusReinforcedSuit.mwm")
        self.assertEqual(c.findtext("Icon").replace("\\", "/"), "Textures/GUI/Icons/DonJVenusReinforcedSuit.dds")
        translations = ET.parse(DATA / "Localization/DonJVenusSuit.resx").getroot()
        self.assertEqual(translations.find("data[@name='" + SUBTYPE + "']/value").text, "Combinaison renforcée Vénus")

    def test_locomotion_caps_cover_every_direction_without_a_jetpack(self):
        c = self.character
        self.assertEqual(c.findtext("UseOnlyWalking"), "true")
        self.assertIsNone(c.find("Jetpack"))
        self.assertIsNone(c.find("JumpForce"))
        self.assertEqual(float(c.findtext("MaxWalkSpeed")), 1.8)
        for field in ("MaxSprintSpeed", "MaxRunSpeed", "MaxBackrunSpeed", "MaxRunStrafingSpeed",
                      "MaxWalkSpeed", "MaxBackwalkSpeed", "MaxWalkStrafingSpeed",
                      "MaxCrouchWalkSpeed", "MaxCrouchBackwalkSpeed", "MaxCrouchStrafingSpeed"):
            speed = float(c.findtext(field))
            self.assertTrue(math.isfinite(speed) and 0 < speed <= 1.8, field)
        for running, walking in (("MaxSprintSpeed", "MaxWalkSpeed"), ("MaxRunSpeed", "MaxWalkSpeed"),
                                 ("MaxBackrunSpeed", "MaxBackwalkSpeed"), ("MaxRunStrafingSpeed", "MaxWalkStrafingSpeed")):
            self.assertLessEqual(float(c.findtext(running)), float(c.findtext(walking)))

    def test_camera_tools_lights_animation_and_ragdoll_bones_exist_in_native_rig(self):
        for node in self.character:
            if node.tag.endswith("Bone") or node.tag.endswith("BoneName"):
                self.assertIn(node.text, self.bones, node.tag)
        for group in ("BoneSets", "BoneLODs", "RagdollBonesMappings"):
            for entry in self.character.findall(group + "/BoneSet"):
                for bone in entry.findtext("Bones").split():
                    self.assertIn(bone, self.bones, group + ":" + entry.findtext("Name"))
        indices = [int(node.text) for node in self.character.findall("WeakPointBoneIndices/int")]
        self.assertTrue(all(0 <= index < len(self.rig["bones"]) for index in indices))
        self.assertEqual(self.character.findtext("RagdollDataFile"), "Models\\Characters\\Astronaut\\SE_astronaut.hkt")

    def test_first_person_hides_head_shell_without_hiding_hands(self):
        hidden = {node.text for node in self.character.findall("MaterialsDisabledIn1st/Material")}
        self.assertEqual(hidden, {"DonJVenusHelmet", "DonJVenusVisor", "DonJVenusCollar", "DonJVenusLightsHead"})
        self.assertNotIn("DonJVenusArmor", hidden)
        self.assertNotIn("DonJVenusJoint", hidden)

    def test_native_oxygen_inventory_death_and_thermal_bridge_remain_connected(self):
        c = self.character
        self.assertGreater(float(c.findtext("SuitConsumptionInTemperatureExtreme")), 0)
        self.assertNotEqual(c.findtext("UnlimitedSuitEnergy", "false"), "true")
        oxygen = next(r for r in c.findall("SuitResourceStorage/Resource") if r.findtext("Id/SubtypeId") == "Oxygen")
        self.assertEqual(float(oxygen.findtext("MaxCapacity")), 30)
        self.assertGreater(float(c.findtext("OxygenConsumption")), 0)
        self.assertEqual(c.findtext("NeedsOxygen"), "false")
        self.assertEqual(float(c.findtext("Inventory/InventoryVolume")), 0.4)
        self.assertEqual(c.findtext("EnableSpawnInventoryAsContainer"), "true")
        self.assertEqual(c.findtext("SpawnInventoryOnBodyRemoval"), "true")
        self.assertEqual(c.findtext("InventorySpawnContainerId/SubtypeId"), "AstronautBackpack")

    def test_movement_permission_is_an_isolated_bounded_stat_and_one_script(self):
        container = self.components.find("EntityContainers/Container")
        self.assertEqual(container.findtext("Id/SubtypeId"), SUBTYPE)
        stat_component = container.find("DefaultComponents/Component")
        self.assertEqual(stat_component.get("BuilderType"), "MyObjectBuilder_CharacterStatComponent")
        self.assertEqual(stat_component.get("SubtypeId"), SUBTYPE)
        definition = self.components.find("EntityComponents/EntityComponent")
        self.assertEqual(definition.findtext("Id/SubtypeId"), SUBTYPE)
        self.assertEqual([x.text for x in definition.findall("Scripts/Script")], ["DonJVenusReinforcedStats"])
        gate = self.components.find("StatDefinitions/Stat")
        self.assertEqual(gate.findtext("Id/SubtypeId"), "DonJVenusMovementPermission")
        self.assertEqual(gate.findtext("Name"), "DonJVenusMovementPermission")
        self.assertEqual(float(gate.findtext("MinValue")), 0)
        self.assertEqual(float(gate.findtext("MaxValue")), 1)
        self.assertEqual(float(gate.findtext("DefaultValue")), 0)
        self.assertEqual(gate.get("EnabledInCreative"), "true")


if __name__ == "__main__":
    unittest.main()
