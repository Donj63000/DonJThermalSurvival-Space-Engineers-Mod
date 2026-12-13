"""Vérification de la partie de largage préparée par earth_test.py, sans toucher au jeu."""
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET

if __package__:
    from . import earth_test as qa
else:
    import earth_test as qa


class EarthTest(unittest.TestCase):
    def test_source_unique_parmi_les_profils(self):
        with tempfile.TemporaryDirectory() as root, patch.dict(os.environ, {'APPDATA': root}):
            saves = Path(root) / 'SpaceEngineers' / 'Saves'
            first = saves / 'profil1' / qa.SOURCE
            second = saves / 'profil2' / qa.SOURCE
            first.mkdir(parents=True)
            second.mkdir(parents=True)
            (first / 'SANDBOX_0_0_0_.sbs').touch()
            (second / 'EarthLike-1.vx2').touch()
            with self.assertRaisesRegex(ValueError, 'introuvable'):
                qa.build()
            (first / 'EarthLike-2.vx2').touch()
            self.assertEqual(qa.find_source(), first)
            (second / 'SANDBOX_0_0_0_.sbs').touch()
            with self.assertRaisesRegex(ValueError, 'Plusieurs profils'):
                qa.build()

    def test_isolated_ship(self):
        ship = qa.drop_prefab(qa.BUILD / 'Standard/Data/Prefabs/DonJ_ISS_R04.sbc')
        grid, = ship.findall('Prefabs/Prefab/CubeGrids/CubeGrid')
        self.assertEqual(len(grid.find('CubeBlocks')), 1313)
        self.assertEqual(grid.findtext('IsStatic'), 'false')
        self.assertEqual(grid.findtext('DampenersEnabled'), 'false')
        self.assertFalse(grid.findall('.//ConnectedEntityId'))
        self.assertFalse(grid.findall('.//Storage/dictionary'))
        positions = [int(p.get('x')) for p in grid.findall('./CubeBlocks/*/Min')]
        self.assertEqual((min(positions), max(positions)), (-12, 12))
        ids = {x.text for x in grid.findall('CubeBlocks/*/EntityId')}
        for ref in grid.findall('.//BlockEntityId'):
            self.assertIn(ref.text, ids)
        engines = chutes = 0
        for b in grid.find('CubeBlocks'):
            if b.get(qa.TYPE) == 'MyObjectBuilder_Thrust':
                engines += 1
                self.assertEqual(b.findtext('Enabled'), 'false')
            elif b.get(qa.TYPE) == 'MyObjectBuilder_Parachute':
                chutes += 1
                self.assertEqual(b.findtext('Enabled'), 'true')
                self.assertEqual(b.findtext('AutoDeploy'), 'true')
                self.assertEqual(b.findtext('DeployHeight'), '1000')
                self.assertEqual(b.findtext('.//PhysicalContent/SubtypeName'), 'Canvas')
        self.assertEqual((engines, chutes), (22, 10))

    def test_reject_other_world(self):
        with tempfile.TemporaryDirectory(dir=qa.BUILD) as directory:
            p = Path(directory) / 'Sandbox.sbc'
            p.write_text('<Game><SessionName>Autre partie</SessionName></Game>')
            with self.assertRaises(ValueError):
                qa.config(p)

    def test_original_and_clone(self):
        source = qa.find_source()
        target = qa.BUILD / 'EarthQA/Saves' / qa.SESSION
        for f in source.iterdir():
            if not f.is_file():
                continue
            clone = target / f.name
            if f.name in ('Sandbox.sbc', 'Sandbox_config.sbc'):
                self.assertEqual(ET.parse(f).findtext('Settings/AutoSaveInMinutes'), '5')
                self.assertEqual(clone.read_bytes(), qa.config(f))
                config = ET.parse(clone)
                self.assertEqual(config.findtext('SessionName'), qa.SESSION)
                self.assertEqual(config.findtext('Settings/AutoSaveInMinutes'), '0')
                self.assertEqual([x.text for x in config.findall('Mods/ModItem/Name')],
                                 ['DonJThermalSurvival', qa.MOD])
            else:
                self.assertEqual(f.read_bytes(), clone.read_bytes(), f.name)


if __name__ == '__main__':
    unittest.main()
