from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
SESSION = ROOT / "Mod/Data/Scripts/DonJThermal/Integration/ThermalSession.cs"


class ThermalSessionOrderTests(unittest.TestCase):
    def test_native_compatibility_precedes_charge_and_state_mutations(self):
        source = SESSION.read_text(encoding="utf-8-sig")
        body = source.split("private void UpdateCharacter(", 1)[1]
        compatibility = body.index("_native.Manage(character);")
        for mutation in (
            "body.SuitChanges.Observe(",
            "SuitEnergyAdapter.TransferCapacity(",
            "body.State =",
            "_store.Record(",
            "SuitEnergyAdapter.TryDebit(",
        ):
            with self.subTest(mutation=mutation):
                self.assertLess(compatibility, body.index(mutation))
