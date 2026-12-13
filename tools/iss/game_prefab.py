"""Je construis les quatre grilles de l'ISS à partir des cotes vérifiées de la R04."""
import argparse
import collections
import itertools
import json
import os
from pathlib import Path
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]
PLAN = ROOT / 'docs/ISS/R04/ISS-coordonnees.json'
GAME = Path(os.environ.get('DATADIR', r'C:\Program Files (x86)\Steam\steamapps\common\SpaceEngineers\Content\Data'))
WORKSHOP = GAME.parents[3] / 'workshop/content/244850'
BUILD = ROOT / 'artifacts/iss'
PREFAB = 'DonJ_ISS_R04'
FILE = Path('Data/Prefabs') / (PREFAB + '.sbc')
SCRIPT = Path('Data/Scripts/DonJThermal/ISS')
BLUEPRINT = 'ISS R04 - DonJ'
XSI = 'http://www.w3.org/2001/XMLSchema-instance'
ET.register_namespace('xsi', XSI)
TYPE = '{' + XSI + '}type'
CUSTOM = '74de02b3-27f9-4960-b1c4-27351f2b06d1'
AXES = {'Right': (1, 0, 0), 'Left': (-1, 0, 0), 'Up': (0, 1, 0),
        'Down': (0, -1, 0), 'Backward': (0, 0, 1), 'Forward': (0, 0, -1)}
DIRECTIONS = dict(zip(('+i', '-i', '+j', '-j', '+k', '-k'), AXES))
PALETTE = {
    'white': (0, -.8, .14), 'blue': (.59, .08, -.17), 'gold': (.102, .16, .08),
    'orange': (.056, .17, .08), 'black': (0, -.8, -.47), 'grey': (.61, -.69, -.24),
    'red': (.005, .17, -.08), 'green': (.39, 0, -.1), 'cyan': (.5, .15, .12),
}
FARM = ('CustomKitchen', 'Wheatfarm', 'Composter', 'ShroomFarmT2')
TAG = {
    'ConnectorMedium': 'dock', 'SmallBlockCockpit': 'pilot', 'SmallHydrogenTank': 'h2',
    'OxygenTankSmall': 'o2', 'SmallBlockBatteryBlock': 'battery', 'SmParachute': 'chute',
    'SmallBlockSoundBlock': 'alarm', 'SmallBlockSmallThrust': 'ion',
    'SmallBlockLargeHydrogenThrust': 'h2thruster', 'SmallBlockSmallHydrogenThrust': 'h2thruster',
    'SmallBlockSmallMagneticPlate': 'pad', 'SmallBlockRadioAntenna': 'antenna',
    'SmallBlockBeacon': 'beacon', 'OxygenGeneratorSmall': 'generator',
}
GROUPS = {'ion': 'Ions', 'h2thruster': 'Propulsion H₂', 'battery': 'Batteries', 'o2': 'Réservoirs O₂',
          'h2': 'Réservoirs H₂', 'chute': 'Parachutes', 'pad': 'Patins', 'vent': 'Air cabine',
          'generator': 'Générateurs', 'lighting': 'Éclairage'}


def definitions(venera=False):
    """Je relève les tailles, les types d'objets et les PCU dans le jeu installé."""
    files = sorted((GAME / 'CubeBlocks').glob('*.sbc'))
    if venera:
        files += sorted((WORKSHOP / '2570427696/Data').glob('CubeBlocks_*.sbc'))
    defs = {}
    for file in files:
        for x in ET.parse(file).findall('./CubeBlocks/*'):
            kind = x.findtext('Id/TypeId', '').removeprefix('MyObjectBuilder_')
            sub = x.findtext('Id/SubtypeId') or ''
            if x.find('Size') is None or x.find('DLC') is not None:
                continue
            dims = tuple(int(x.find('Size').get(a) or x.find('Size').findtext(a.upper()) or 1) for a in 'xyz')
            defs[x.findtext('CubeSize'), sub or kind] = (kind, sub, dims, int(x.findtext('PCU') or 0))
    if not defs:
        raise FileNotFoundError(GAME)
    return defs


def capsule(d, code):
    for p in d['extensions']['capsule']['pieces']:
        sub, label = p['bloc'], p['nom']
        right, up, back = p['axes'].split()
        forward = ('+' if back[0] == '-' else '-') + back[1]
        role = TAG.get(sub)
        if sub == 'SmallDoor':
            role = 'inner' if 'intérieure' in label else 'outer'
        elif sub == 'SmallAirVent':
            role = 'lockvent' if 'Sas' in label else 'vent'
        elif sub == 'SmallBlockSmallLight':
            role = 'light' if label.endswith('8') else 'lighting'
        elif sub == 'SmallBlockMediumContainer':
            role = 'pantry' if label.startswith('Vivres') else 'ice'
        color = {'Transit': 'orange', 'Caméra': 'black', 'Gaz': 'blue', 'Propulsion': 'grey',
                 'Conduite': 'grey', 'Sécurité': 'red'}.get(p['categorie'], 'white')
        if p['categorie'] == 'Peau':
            i, j, k = p['lo']
            if i in (5, 20):
                color = {'CS01': 'orange', 'CS02': 'blue', 'CS03': 'green'}[code]
            elif k <= -4:
                color = 'grey'
        name = f'{code} {label}'
        if sub == 'SmallCameraBlock':
            name += ' | ' + p['sens']
        yield dict(sub=sub, name=name, pos=tuple(p['lo']), hi=tuple(p['hi']),
                   f=DIRECTIONS[forward], u=DIRECTIONS[up], color=color, role=role)


def prepare(blocks, defs, code, number, venera):
    """Je vérifie la boîte de chaque bloc après rotation, y compris les équipements en saillie."""
    size = 'Large' if not number else 'Small'
    occupied = {}
    items = []
    for idx, raw in enumerate(blocks, 1):
        b = dict(raw)
        b['pos'] = tuple(b['pos'])
        role = b.get('role') or ''
        if not number:
            if b['pos'] == (-1, 0, 1) and b['sub'] == 'AirVent':
                role = 'Unity:vent'
            if b['sub'] == 'OxygenTank':
                role = 'ISS:o2'
            if role in FARM and venera:
                b['sub'] = role
                b['name'] = 'ISS | ' + dict(zip(FARM, ('Cuisine', 'Blé', 'Compost', 'Champignons')))[role]
        elif role:
            role = code + ':' + role
        b['role'] = role
        kind, sub, dims, cost = defs[size, b['sub']]
        b.update(kind=kind, subtype=sub, cost=cost, id=90044000000000000 + 100000 * number + idx)
        f, u = AXES[b['f']], AXES[b['u']]
        if sum(a * z for a, z in zip(f, u)):
            raise ValueError(f'Orientation invalide {b}')
        extent = tuple(dims[2] if a else dims[1] if z else dims[0] for a, z in zip(f, u))
        hi = tuple(a + x - 1 for a, x in zip(b['pos'], extent))
        if 'hi' in b and hi != tuple(b['hi']):
            raise ValueError((b, hi))
        centre = tuple((a + h) // 2 for a, h in zip(b['pos'], hi))
        if kind == 'AirtightHangarDoor':
            centre = tuple(a + delta for a, delta in zip(centre, u))
        b['centre'] = centre
        for pt in itertools.product(*(range(a, z + 1) for a, z in zip(b['pos'], hi))):
            if pt in occupied:
                raise ValueError(f'{pt} occupé par {occupied[pt]} et {b}')
            occupied[pt] = b['sub']
        items.append(b)
    if not number and (0, 0, 0) in occupied:
        raise ValueError("Le centre d'Unity doit rester libre")
    return items


def add(node, key, value=None, **attrs):
    child = ET.SubElement(node, key, attrs)
    if value is not None:
        child.text = str(value).lower() if isinstance(value, bool) else str(value)
    return child


def vector(parent, key, pos):
    return add(parent, key, **dict(zip('xyz', map(str, pos))))


def components(node, kind):
    data = add(node, 'ComponentData')
    add(data, 'TypeId', 'My' + kind)
    return add(data, 'Component', **{TYPE: 'MyObjectBuilder_' + ('Inventory' if kind == 'InventoryBase' else kind)})


def stock(b, number, venera):
    """Un lot par conteneur. Chaque bouteille non empilable possède son propre identifiant."""
    role = b['role'].split(':')[-1]
    if role == 'chute':
        return [('Component', 'Canvas', 1)]
    if role not in ('pantry', 'ice'):
        return []
    people = 4 if number else 7
    if role == 'pantry':
        items = [('ConsumableItem', 'MealPack_Lasagna', people * 60)]
        if venera:
            items.extend([('ConsumableItem', 'SparklingWater', 144 * people),
                          ('ConsumableItem', 'Bread', 192 * people)])
        return items
    items = [('Ore', 'Ice', 1000 if number else 18000)]
    if number:
        items.append(('Component', 'Canvas', 10))
    elif venera:
        items += [('Ore', 'Organic', 200), ('Ingot', 'Stone', 1000), ('Ingot', 'Iron', 200),
                  ('Ingot', 'Wheat', 100), ('Component', 'EmptyTinCan', 400)]
    for kind, bottle in [('GasContainerObject', 'HydrogenBottle'), ('OxygenContainerObject', 'OxygenBottle')]:
        items.extend([(kind, bottle, 1)] * (people * 2))
    return items


def inventory(container, items):
    inv = components(container, 'InventoryBase')
    add(inv, 'CanPutItems', True)
    contents = add(inv, 'Items')
    for idx, (kind, sub, n) in enumerate(items):
        item = add(contents, 'MyObjectBuilder_InventoryItem')
        add(item, 'Amount', n)
        physical = add(item, 'PhysicalContent', **{TYPE: 'MyObjectBuilder_' + kind})
        add(physical, 'SubtypeName', sub)
        if sub.endswith('Bottle'):
            add(physical, 'GasLevel', 1)
        add(item, 'ItemId', idx)
    add(inv, 'nextItemId', len(items))
    add(inv, 'InventoryFlags', 'CanReceive CanSend')


def toolbar(x, pilot, items, code):
    bar = add(x, 'Toolbar')
    add(bar, 'ToolbarType', 'Character')
    slots = add(bar, 'Slots')
    def key(index, action, block_id, group=None):
        slot = add(slots, 'Slot')
        add(slot, 'Index', index)
        add(slot, 'Item')
        item = add(slot, 'Data', **{TYPE: 'MyObjectBuilder_ToolbarItemTerminal' + ('Group' if group else 'Block')})
        add(item, 'Action', action)
        if group:
            add(item, 'GridEntityId', 0)
        add(item, 'BlockEntityId', block_id)
        if group:
            add(item, 'GroupName', group)

    cameras = sorted((b for b in items if b['kind'] == 'CameraBlock'), key=lambda b: b['name'])
    if code == 'ISS':
        for i, cam in enumerate(cameras):
            key(i, 'View', cam['id'])
        return
    by_role = {b['role'].split(':')[-1]: b for b in items}
    # La séparation passe par la commande contrôlée du pilote. La première touche montre la poupe.
    key(0, 'View', cameras[1]['id'])
    layout = [(1, 'ion', 'OnOff'), (2, 'h2thruster', 'OnOff'),
              (3, 'battery', 'Auto'), (4, 'h2', 'Stockpile'), (5, 'o2', 'Stockpile'),
              (6, 'pad', 'Lock'), (7, 'beacon', 'OnOff'), (8, 'alarm', 'PlaySound'),
              (18, 'outer', 'Open'), (19, 'inner', 'Open'), (20, 'lockvent', 'Depressurize'),
              (21, 'vent', 'OnOff'), (22, 'generator', 'OnOff'), (23, 'lighting', 'OnOff'),
              (24, 'chute', 'AutoDeploy'), (25, 'chute', 'Open_On'), (26, 'antenna', 'OnOff')]
    for i, role, action in layout:
        if role in GROUPS:
            key(i, action, pilot['id'], code + ' | ' + GROUPS[role])
        else:
            key(i, action, by_role[role]['id'])
    for i, cam in enumerate(cameras, 9):
        key(i, 'View', cam['id'])


def write_block(parent, b, items, code, number, venera, mates):
    kind, role, name = b['kind'], b['role'], b.get('name')
    x = add(parent, 'MyObjectBuilder_CubeBlock', **{TYPE: 'MyObjectBuilder_' + kind})
    add(x, 'SubtypeName', b['subtype'])
    if kind != 'CubeBlock':
        add(x, 'EntityId', b['id'])
    vector(x, 'Min', b['pos'])
    add(x, 'BlockOrientation', Forward=b['f'], Up=b['u'])
    vector(x, 'ColorMaskHSV', PALETTE[b.get('color') or 'white'])
    if kind == 'CubeBlock':
        return
    add(x, 'ShareMode', 'Faction')
    supplies = stock(b, number, venera)
    if supplies or role:
        comps = add(add(x, 'ComponentContainer'), 'Components')
        if supplies:
            inventory(comps, supplies)
        if role:
            storage = components(comps, 'ModStorageComponent')
            entry = add(add(add(storage, 'Storage'), 'dictionary'), 'item')
            add(entry, 'Key', CUSTOM)
            add(entry, 'Value', 'ISS=' + role)
    if name and kind not in ('Conveyor', 'ConveyorConnector'):
        add(x, 'CustomName', name)
    enabled = kind not in ('Thrust', 'Beacon', 'OxygenGenerator', 'EventControllerBlock')
    if role.endswith((':port', ':outer', ':inner')):
        enabled = False
    if kind not in ('Conveyor', 'ConveyorConnector', 'Cockpit'):
        add(x, 'Enabled', enabled)
    # Lors du déploiement, le moteur remappe aussi les listes sans affectation.
    # Les omettre suffit à faire échouer EventControllerBlock.Remap.
    def empty_bar(key='Toolbar', category='ButtonPanel'):
        bar = add(x, key)
        add(bar, 'ToolbarType', category)
        add(bar, 'Slots')
        add(bar, 'SlotsGamepad')
    if kind == 'Cockpit':
        if role == 'pilot' or role.endswith(':pilot'):
            toolbar(x, b, items, code)
        else:
            empty_bar(category='Seat')
        add(x, 'HorizonIndicatorEnabled', bool(number))
        empty_bar('BuildToolbar', 'BuildCockpit')
        empty_bar('OnLockedToolbar')
    elif kind == 'ButtonPanel' and role.endswith(':button'):
        # Le jeu ne transmet pas un bouton sans action. Chaque touche garde allumé
        # le témoin de la baie. Le contrôleur serveur gère les interverrouillages.
        bar = add(x, 'Toolbar')
        add(bar, 'ToolbarType', 'ButtonPanel')
        slots = add(bar, 'Slots')
        lamp = next(a for a in items if a['role'] == role.split(':')[0] + ':lightIn')
        for i in range(4):
            slot = add(slots, 'Slot')
            add(slot, 'Index', i)
            add(slot, 'Item')
            entry = add(slot, 'Data', **{TYPE: 'MyObjectBuilder_ToolbarItemTerminalBlock'})
            add(entry, 'Action', 'OnOff_On')
            add(entry, 'BlockEntityId', lamp['id'])
        add(bar, 'SlotsGamepad')
    elif kind in ('EventControllerBlock', 'SensorBlock', 'ButtonPanel', 'TimerBlock'):
        empty_bar()
        if kind == 'EventControllerBlock':
            add(x, 'SelectedEvent', 1)
            add(x, 'SelectedBlocks')
    elif kind == 'BatteryBlock':
        add(x, 'CurrentStoredPower', 1 if number else 3)
        add(x, 'ProducerEnabled', True)
        add(x, 'ChargeMode', 0)
    elif kind == 'OxygenTank':
        add(x, 'IsStockpiling', bool(number))
        add(x, 'FilledRatio', 1 if number else .5 if 'Hydrogen' in b['sub'] else .8)
        add(x, 'AutoRefill', not number)
    elif kind == 'AirVent':
        add(x, 'IsDepressurizing', False)
        empty_bar()
    elif kind == 'Parachute':
        add(x, 'AutoDeploy', True)
        add(x, 'DeployHeight', 1000)
    elif kind == 'ShipConnector' and role in mates:
        add(x, 'Connected', True)
        add(x, 'ConnectedEntityId', mates[role])
    elif kind == 'LandingGear':
        add(x, 'IsLocked', False)
        add(x, 'AutoLock', False)
    elif kind in ('RadioAntenna', 'Beacon'):
        add(x, 'BroadcastRadius', 5000 if number else 50000)
    elif kind == 'InteriorLight':
        add(x, 'Radius', 3 if number else 7)
        add(x, 'Intensity', 1.1 if number else 1.6)
        add(x, 'Falloff', 1)
    elif kind == 'SoundBlock':
        add(x, 'CueName', 'SoundBlockAlert1')
        add(x, 'Volume', .6)
        add(x, 'Range', 20)
        add(x, 'LoopPeriod', 5)


def assemble(d, venera=False):
    from station_game import station
    defs = definitions(venera)
    ships = [('ISS', 'ISS R04', (0., 0., 0.), 1,
              prepare(station(d), defs, 'ISS', 0, venera))]
    for n, bay in enumerate(d['extensions']['hangars'], 1):
        s, code = bay['signe'], bay['vaisseau']
        x, y, z = (2.5 * i for i in bay['porte'])
        # Je laisse 10 cm aux têtes des deux prises, comme sur une baie du jeu.
        origin = (x + 6.6 * s, y, z + 1.)
        ships.append((code, 'ISS ' + code + ' ' + bay['nom'], origin, s,
                      prepare(capsule(d, code), defs, code, n, venera)))
    ids = {b['role']: b['id'] for *_, items in ships for b in items if b['role'].endswith(':dock')}
    mates = {}
    for bay in d['extensions']['hangars']:
        a, b = bay['id'] + ':dock', bay['vaisseau'] + ':dock'
        mates[a], mates[b] = ids[b], ids[a]
    grids = ET.Element('CubeGrids')
    costs = []
    for n, (code, name, origin, side, items) in enumerate(ships):
        grid = add(grids, 'CubeGrid')
        add(grid, 'EntityId', 90044000000000000 + 100000 * n)
        add(grid, 'PersistentFlags', 'CastShadows InScene')
        pose = add(grid, 'PositionAndOrientation')
        vector(pose, 'Position', origin)
        vector(pose, 'Forward', (0, 0, -1))
        vector(pose, 'Up', (0, side, 0))
        add(grid, 'GridSizeEnum', 'Small' if n else 'Large')
        blocks = add(grid, 'CubeBlocks')
        for b in items:
            write_block(blocks, b, items, code, n, venera, mates)
        add(grid, 'IsStatic', not n)
        add(grid, 'DampenersEnabled', not n)
        add(grid, 'DisplayName', name)
        groups = add(grid, 'BlockGroups')
        if n:
            selected = {code + ' | ' + label: [b for b in items if b['role'] == code + ':' + role]
                        for role, label in GROUPS.items()}
        else:
            selected = {'ISS | ' + title: [b for b in items if b['kind'] == kind]
                        for kind, title in [('BatteryBlock', 'Batteries'), ('SolarPanel', 'Voilures'),
                                            ('OxygenGenerator', 'Générateurs'), ('CameraBlock', 'Caméras')]}
            for bay in d['extensions']['hangars']:
                h = bay['id']
                selected['ISS ' + h + ' | Portail'] = [b for b in items if b['role'] == h + ':port']
        for label, grouped in selected.items():
            if not grouped:
                raise ValueError(f'Groupe vide {label}')
            group = add(groups, 'MyObjectBuilder_BlockGroup')
            add(group, 'Name', label)
            cells = add(group, 'Blocks')
            for b in grouped:
                v = add(cells, 'Vector3I')
                for k, val in zip('XYZ', b['centre']):
                    add(v, k, val)
        costs.append(dict(name=name, blocks=len(items), pcu=sum(b['cost'] for b in items)))
    return grids, costs


def document(grids, blueprint=False):
    root = ET.Element('Definitions')
    if blueprint:
        p = add(add(root, 'ShipBlueprints'), 'ShipBlueprint', **{TYPE: 'MyObjectBuilder_ShipBlueprintDefinition'})
        add(p, 'Id', **{'Type': 'MyObjectBuilder_ShipBlueprintDefinition', 'Subtype': BLUEPRINT})
        add(p, 'DisplayName', 'DonJ')
    else:
        p = add(add(root, 'Prefabs'), 'Prefab')
        ident = add(p, 'Id')
        add(ident, 'TypeId', 'MyObjectBuilder_PrefabDefinition')
        add(ident, 'SubtypeId', PREFAB)
    p.append(grids)
    if blueprint:
        add(p, 'WorkshopId', 0)
        add(p, 'OwnerSteamId', 0)
        add(p, 'Points', 0)
    return ET.ElementTree(root)


def emit(doc, file):
    file.parent.mkdir(parents=True, exist_ok=True)
    doc.write(file, encoding='utf-8', xml_declaration=True)


def build(out=BUILD):
    d = json.loads(PLAN.read_text(encoding='utf-8-sig'))
    if len(d['extensions']['hangars']) != 3:
        raise ValueError('Trois baies sont indispensables.')
    summary = {}
    for venera in (False, True):
        grids, costs = assemble(d, venera)
        mode = 'Venera' if venera else 'Standard'
        summary[mode] = costs
        if not venera:
            emit(document(grids, True), out / BLUEPRINT / 'bp.sbc')
        emit(document(grids), out / mode / FILE)
        constants = out / mode / SCRIPT / 'IssCost.cs'
        constants.parent.mkdir(parents=True, exist_ok=True)
        constants.write_text(
            '// Valeurs calculées par tools/iss/game_prefab.py pour les quatre grilles.\n'
            'namespace DonJThermal.ISS\n{\n    internal static class IssCost\n    {\n'
            f'        public const int PCU = {sum(x["pcu"] for x in costs)};\n'
            f'        public const int Blocks = {sum(x["blocks"] for x in costs)};\n'
            f'        public const int MaxGrid = {max(x["blocks"] for x in costs)};\n'
            '    }\n}\n', encoding='utf-8')
    (out / 'costs.json').write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding='utf-8')
    return summary


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--mod', action='store_true', help='Actualiser aussi le préfabriqué du projet.')
    args = parser.parse_args()
    print(json.dumps(build(), ensure_ascii=False))
    if args.mod:
        import shutil
        for rel in (FILE, SCRIPT / 'IssCost.cs'):
            (ROOT / 'Mod' / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(BUILD / 'Standard' / rel, ROOT / 'Mod' / rel)
