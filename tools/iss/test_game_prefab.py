"""Régressions entre le modèle R04, le préfabriqué et la copie de partie."""
from copy import deepcopy
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET
import check_save
import game_prefab as game
import install_game as install


class GameTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        path = Path(cls.tmp.name)
        cls.cost = game.build(path)
        cls.blueprint = ET.parse(path / game.BLUEPRINT / 'bp.sbc').find('.//CubeGrids')
        cls.variant = ET.parse(path / 'Venera' / game.FILE).find('.//CubeGrids')

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_amarrages_dans_la_sauvegarde(self):
        grids = list(self.variant)
        check_save.check_docks(grids)
        # Trois liaisons réciproques peuvent cacher une inversion entre Aurore et Boréale.
        with self.assertRaisesRegex(AssertionError, 'mauvaise liaison'):
            check_save.check_docks([grids[0], grids[2], grids[1], grids[3]])
        with self.assertRaisesRegex(AssertionError, 'Trois baies'):
            check_save.check_docks(grids[:-1])
        grids[1] = deepcopy(grids[1])
        next(grids[1].iter('ConnectedEntityId')).text = '0'
        with self.assertRaisesRegex(AssertionError, 'prise absente'):
            check_save.check_docks(grids)

    def test_prefab_matches_blueprint(self):
        src = ET.parse(game.ROOT / 'Mod' / game.FILE).find('.//CubeGrids')
        self.assertEqual(ET.tostring(src), ET.tostring(self.blueprint))
        for grids in [self.variant, self.blueprint]:
            self.assertEqual(['true', 'false', 'false', 'false'], [x.findtext('IsStatic') for x in grids])
            self.assertEqual([6385, 1313, 1313, 1313], [len(g.find('CubeBlocks')) for g in grids])
            self.assertEqual(21, len([x for x in grids.iter('Value') if (x.text or '').startswith('ISS=sign:')]))
            self.assertEqual([4, 4, 4], [len(x.findall('Toolbar/Slots/Slot')) for x in grids[0].find('CubeBlocks')
                                        if x.findtext('SubtypeName') == 'ButtonPanelLarge'])
            ids = [e.text for e in grids.iter('EntityId')]
            self.assertEqual(len(ids), len(set(ids)))
            pairs = {b.findtext('EntityId'): b.findtext('ConnectedEntityId')
                     for b in grids.iter('MyObjectBuilder_CubeBlock') if b.find('ConnectedEntityId') is not None}
            self.assertEqual(len(pairs), 6)
            for x, y in pairs.items():
                self.assertEqual(pairs[y], x)
                self.assertNotEqual(x, y)
            self.assertEqual('-1', grids[2].find('PositionAndOrientation/Up').get('y'))

    def test_controls(self):
        for i, g in enumerate(self.variant):
            blocks = g.find('CubeBlocks')
            cameras = {b.findtext('EntityId') for b in blocks if b.get(game.TYPE).endswith('_CameraBlock')}
            self.assertEqual(len(cameras), 4 if i else 54)
            bar_count = 0
            for b in blocks:
                if b.get(game.TYPE).endswith('EventControllerBlock'):
                    self.assertIsNotNone(b.find('Toolbar/Slots'))
                    self.assertIsNotNone(b.find('SelectedBlocks'))
                if b.get(game.TYPE).endswith('_Cockpit') and b.find('Toolbar/Slots/Slot') is not None:
                    bar_count += 1
                    slots = b.findall('Toolbar/Slots/Slot')
                    views = {s.findtext('Data/BlockEntityId') for s in slots if s.findtext('Data/Action') == 'View'}
                    self.assertSetEqual(views, cameras)
                    self.assertFalse(any(s.findtext('Data/Action') == 'SwitchLock' for s in slots))
            self.assertEqual(bar_count, 1 if i else 2)

    def test_stocks_and_dependencies(self):
        for grids, extra in [(self.blueprint, False), (self.variant, True)]:
            subs = set(s.text for s in grids[0].iter('SubtypeName'))
            self.assertEqual(subs.intersection(game.FARM), set(game.FARM) if extra else set())
            for i, grid in enumerate(grids):
                items = list(grid.iter('MyObjectBuilder_InventoryItem'))
                def count(sub):
                    return sum(int(x.findtext('Amount')) for x in items if x.findtext('PhysicalContent/SubtypeName') == sub)
                crew = 4 if i else 7
                self.assertEqual(60 * crew, count('MealPack_Lasagna'))
                self.assertEqual(144 * crew if extra else 0, count('SparklingWater'))
                self.assertEqual(192 * crew if extra else 0, count('Bread'))
                if i:
                    self.assertEqual(8, count('HydrogenBottle'))
                    self.assertEqual(8, count('OxygenBottle'))
                    self.assertEqual(20, count('Canvas'))
                    self.assertEqual(10, len(grid.findall('.//DeployHeight[.="1000"]')))
                    self.assertEqual(4, len(grid.findall('.//IsStockpiling[.="true"]')))

    def test_isolated_copy(self):
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            src, dst = folder / 'src', folder / 'dst'
            src.mkdir()
            for f in ('Sandbox.sbc', 'Sandbox_config.sbc'):
                (src / f).write_text(f'<Root><SessionName>{install.SOURCE}</SessionName>'
                    f'<ModItem FriendlyName="{install.OLD}"><Name>{install.OLD}</Name></ModItem></Root>')
            (src / 'Storage' / (install.OLD + '_DonJThermal')).mkdir(parents=True)
            for f in (install.SECTOR, install.SECTOR + 'B5', 'planet.vx2'):
                (src / f).write_bytes(b'untouched')
            before = install.manifest(src)
            install.copy_save(src, dst, '567')
            self.assertEqual(before, install.manifest(src))
            self.assertEqual(ET.parse(dst / 'Sandbox.sbc').findtext('SessionName'), install.COPY)
            self.assertEqual(next(dst.rglob('ISS-prepare.txt')).read_text(), '567')
            with self.assertRaises(FileExistsError):
                install.copy_save(src, dst, '999')

    def test_prefab_cache(self):
        with tempfile.TemporaryDirectory() as work, patch.object(install, 'BUILD', Path(work)):
            path = Path(work) / 'Data' / 'Prefabs'
            path.mkdir(parents=True)
            source, target, binary = (path / x for x in ('new.sbc', 'iss.sbc', 'iss.sbcB5'))
            source.write_bytes(b'current')
            target.write_bytes(b'current')
            binary.write_bytes(b'old cache')
            install.preserve_old_cache(target, source)
            self.assertTrue(binary.exists())
            source.write_bytes(b'updated')
            install.preserve_old_cache(target, source)
            self.assertFalse(binary.exists())
            self.assertEqual(next((Path(work) / 'anciens-caches').rglob('*.sbcB5')).read_bytes(), b'old cache')


if __name__ == '__main__':
    unittest.main()
