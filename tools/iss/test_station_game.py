"""Vérification de la grille jouable du modèle ISS, hors moteur physique."""
from collections import Counter, defaultdict
import json
import os
from pathlib import Path
import unittest
import xml.etree.ElementTree as ET

if __package__:
    from . import station_game as sg
else:
    import station_game as sg

PLAN = Path(__file__).resolve().parents[2] / 'docs/ISS/R04/ISS-coordonnees.json'
GAME = Path(os.environ.get('DATADIR', r'C:\Program Files (x86)\Steam\steamapps\common\SpaceEngineers\Content\Data'))
AXES = {name: v for v, name in sg.SE_DIRECTION.items()}


def connected(root, neighbors):
    seen = {root}
    todo = [root]
    while todo:
        for q in neighbors(todo.pop()):
            if q not in seen:
                seen.add(q)
                todo.append(q)
    return seen


def walk(root, cells):
    if root not in cells:
        raise ValueError(f'Point occupé en {root}')
    return connected(root, lambda p: {sg.plus(p, axis) for axis in AXES.values()} & cells)


class StationTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = json.loads(PLAN.read_text(encoding='utf-8-sig'))
        cls.ext = cls.d['extensions']
        cls.blocks = sg.station(cls.d)
        cls.cells = {}
        for b in cls.blocks:
            for p in sg.footprint(b['sub'], b['pos'], AXES[b['f']], AXES[b['u']]):
                if p in cls.cells:
                    raise ValueError(f'Chevauchement en {p}')
                cls.cells[p] = b

    def test_errors(self):
        g = sg.Grid()
        g.add('LargeBlockSolarPanel', (0, 0, 0), sg.Z, sg.X)
        with self.assertRaisesRegex(ValueError, 'Collision'):
            g.add(sg.ARMOR, (1, 3, 0))
        with self.assertRaisesRegex(ValueError, 'Orientation'):
            g.add(sg.ARMOR, (2, 0, 0), sg.X, sg.opposite(sg.X))

    def test_airlocks_and_free_space(self):
        # Je vérifie d’abord les compartiments fermés, puis la totalité du parcours
        # intérieur. Les coordonnées des lampes ne doivent condamner aucune sortie.
        vols = list(self.d['modules'].values()) + self.ext['hangars']
        inside = set()
        for v in vols:
            region = set(sg.box(v['lo'], v['hi']))
            inside.update(region)
            self.assertTrue(any(self.cells[p]['sub'] == 'SmallLight' for p in region & self.cells.keys()))
        free = inside - self.cells.keys()
        rest = free.copy()
        for v in vols:
            source = v['flow'] if 'flow' in v else v['air'][0]['flow']
            room = walk(tuple(source), rest)
            self.assertLessEqual(room, set(sg.box(v['lo'], v['hi'])))
            rest -= room
        self.assertFalse(rest)
        passage = free | {b['pos'] for b in self.blocks if b['sub'] == sg.DOOR}
        self.assertEqual(walk((0, 0, 0), passage), passage)
        for h in self.ext['hangars']:
            self.assertLessEqual(set(map(tuple, h['marche'])), passage)
            for base in map(tuple, h['portail']):
                door = self.cells[base]
                self.assertEqual(door['role'], h['id'] + ':port')
                self.assertEqual(AXES[door['u']][2], -1 if base[2] == h['lo'][2] else 1)
            for i, j, k in sg.box((3, -2, -1), (88, 2, 2)):
                p = tuple(org + step for org, step in zip(h['porte'], (h['signe']*i, h['signe']*j, k)))
                if p in self.cells:
                    self.assertEqual(self.cells[p].get('role'), h['id'] + ':port', p)

    def test_life_support(self):
        pipes = {p for p, b in self.cells.items() if b['sub'] == 'LargeBlockConveyor'}
        self.assertEqual(walk((-5, 1, -2), pipes), pipes)
        for entry in self.d['survie']['raccords']:
            self.assertIn(tuple(entry['jonction']), pipes)
        for b in self.blocks:
            p, f, u = b['pos'], AXES[b['f']], AXES[b['u']]
            if b['sub'] in ('AirVent', 'Connector'):
                self.assertIn(sg.plus(p, sg.opposite(f)), pipes)
                self.assertNotIn(sg.plus(p, f), self.cells)
            elif b['sub'] in ('OxygenGenerator', 'OxygenTank', 'LargeHydrogenTankSmall') or (
                    b.get('role') in ('Wheatfarm', 'Composter', 'ShroomFarmT2')):
                self.assertIn(sg.plus(p, sg.opposite(u)), pipes)
            elif b['sub'] == 'BasicAssembler':
                self.assertIn(sg.plus(p, f), pipes)
            elif b['sub'] in ('FoodProcessor', 'SurvivalKitLarge'):
                self.assertIn(sg.plus(p, sg.opposite(sg.cross(f, u))), pipes)
            elif b['sub'] == 'LargeBlockAlgaeFarm':
                self.assertIn(sg.plus(p, sg.cross(f, u)), pipes)
        counts = Counter(b['sub'] for b in self.blocks)
        for key, n in [('LargeBlockBedFree', 7), ('AirVent', 28), ('Connector', 11),
                       ('LargeBlockSolarPanel', 506), ('LargeBlockBatteryBlock', 12),
                       ('LargeCameraBlock', 54), ('Window1x1Flat', 7),
                       ('SurvivalKitLarge', 2), ('OxygenGenerator', 2), ('OxygenTank', 4),
                       ('LargeHydrogenTankSmall', 2), ('AirtightHangarDoor', 30), (sg.DOOR, 34)]:
            self.assertEqual(counts[key], n, key)

    def test_cameras_and_terminals(self):
        roles = Counter(b.get('role') for b in self.blocks)
        for k, n in [('pilot', 2), ('ice', 3), ('pantry', 1), ('CustomKitchen', 1),
                     ('Wheatfarm', 1), ('ShroomFarmT2', 1), ('Composter', 1)]:
            self.assertEqual(roles[k], n, k)
        for h in self.ext['hangars']:
            for k, n in [('inner', 1), ('outer', 1), ('vent', 2), ('dock', 1), ('port', 10)]:
                self.assertEqual(roles[h['id'] + ':' + k], n)
        for c in self.ext['cameras']:
            b = self.cells[tuple(c['pos'])]
            self.assertEqual((b['name'], AXES[b['f']]), (c['nom'], sg.vector(c['sens'])))
            self.assertIn(self.cells[tuple(c['support'])]['sub'],
                          [sg.ARMOR, 'LargeBlockInteriorWall', 'LargeBlockConveyor'])

    @unittest.skipUnless((GAME/'CubeBlocks').is_dir(), 'Space Engineers indisponible')
    def test_installed_mounts(self):
        # Je contrôle les faces d’ancrage des modèles natifs. Le moteur reste
        # nécessaire pour confirmer le contact exact des petites surfaces.
        defs = {}
        for file in (GAME / 'CubeBlocks').glob('CubeBlocks_*.sbc'):
            for node in ET.parse(file).findall('./CubeBlocks/*'):
                if node.findtext('CubeSize') == 'Large' and node.find('DLC') is None:
                    defs[node.findtext('Id/SubtypeId') or node.findtext('Id/TypeId')] = node
        mounts = {}
        for b in self.blocks:
            k, f, u = b['sub'], AXES[b['f']], AXES[b['u']]
            obj, r = defs[k], sg.cross(f, u)
            size = tuple(int(obj.find('Size').get(a)) for a in 'xyz')
            self.assertEqual(size, sg.SIZES.get(k, (1, 1, 1)), k)
            sides = {'Back': sg.opposite(f), 'Front': f, 'Left': sg.opposite(r),
                     'Right': r, 'Top': u, 'Bottom': sg.opposite(u)}
            points = {p.get('Side') for p in obj.findall('MountPoints/MountPoint')}
            faces = {face for key, face in sides.items() if not points or key in points}
            for p in sg.footprint(k, b['pos'], f, u):
                # La partie mobile des portes rétractables ne porte jamais la grille.
                base = b['pos'][2] + (2 if u[2] == 1 else 0)
                mounts[p] = set() if k == 'AirtightHangarDoor' and p[2] != base else faces
        graph = defaultdict(set)
        for p, b in self.cells.items():
            a = b['pos']
            for axis in mounts[p]:
                q = sg.plus(p, axis)
                if q in self.cells:
                    dest = self.cells[q]['pos']
                    if sg.opposite(axis) in mounts[q]:
                        graph[a].add(dest)
        self.assertEqual(connected(next(iter(graph)), graph.__getitem__), {b['pos'] for b in self.blocks})


if __name__ == '__main__':
    unittest.main()
