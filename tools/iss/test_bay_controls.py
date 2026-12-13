"""Vérifie les affectations natives derrière les boutons et les sécurités du mod."""
import json
import unittest

import game_prefab as game


class BayControlsTests(unittest.TestCase):
    def test_only_local_indicator_and_no_thrust_at_startup(self):
        plan = json.loads(game.PLAN.read_text(encoding="utf-8-sig"))
        for variant in (False, True):
            grids, _ = game.assemble(plan, variant)
            station = {b.findtext(".//Value"): b for b in grids[0].find("CubeBlocks")}
            for n in range(1, 4):
                with self.subTest(venera=variant, bay=n):
                    key = f"ISS=H0{n}:"
                    lamp = station[key + "lightIn"].findtext("EntityId")
                    panel = station[key + "button"]
                    self.assertEqual(panel.findtext("SubtypeName"), "ButtonPanelLarge")
                    slots = panel.findall("Toolbar/Slots/Slot")
                    self.assertEqual([int(x.findtext("Index")) for x in slots], list(range(4)))
                    for slot in slots:
                        self.assertEqual(slot.findtext("Data/Action"), "OnOff_On")
                        self.assertEqual(slot.findtext("Data/BlockEntityId"), lamp)
                    engines = [b for b in grids[n].find("CubeBlocks")
                               if b.get(game.TYPE) == "MyObjectBuilder_Thrust"]
                    self.assertEqual(len(engines), 22)
                    for thrust in engines:
                        self.assertIn(thrust.findtext(".//Value"),
                                      (f"ISS=CS0{n}:ion", f"ISS=CS0{n}:h2thruster"))
                        self.assertEqual(thrust.findtext("Enabled"), "false")


if __name__ == "__main__":
    unittest.main()
