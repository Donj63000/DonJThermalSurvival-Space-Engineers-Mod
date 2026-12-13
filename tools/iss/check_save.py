"""Je contrôle les données réellement réécrites par le jeu après déploiement."""
from collections import Counter
import json
from pathlib import Path
import math
import os
import xml.etree.ElementTree as ET
import game_prefab as game
import install_game as install


def xyz(v):
    return [float(v.get(k)) for k in 'xyz']


def contents(entity):
    lots = Counter()
    for item in entity.iter('MyObjectBuilder_InventoryItem'):
        lots[item.findtext('PhysicalContent/SubtypeName')] += float(item.findtext('Amount'))
    return lots


def check_docks(parts):
    """Je vérifie la destination de chaque prise et les deux sens de la liaison."""
    def connected(grid):
        return [b for b in grid.find('CubeBlocks') if b.findtext('ConnectedEntityId', '0') != '0']

    station, *ships = parts
    bays = connected(station)
    assert len(bays) == len(ships) == 3, 'Trois baies occupées attendues'
    seen = set()
    for i, ship in enumerate(ships, 1):
        label = f'ISS H{i:02} | '
        match = [b for b in bays if b.findtext('CustomName', '').startswith(label)]
        plugs = connected(ship)
        assert len(match) == len(plugs) == 1, label + 'prise absente ou en double'
        bay, plug = match[0], plugs[0]
        for end, other in ((bay, plug), (plug, bay)):
            entity = end.findtext('EntityId')
            assert entity and entity != '0' and entity not in seen, label + 'identifiant invalide'
            assert other.findtext('ConnectedEntityId') == entity, label + 'mauvaise liaison'
            seen.add(entity)


def inspect(home):
    ledger = json.loads((game.BUILD / 'installation.json').read_text(encoding='utf-8'))
    path = Path(ledger['save'])
    source = path.with_name(install.SOURCE)
    assert path.name == install.COPY
    assert install.manifest(source) == ledger['original'], 'La partie source a changé'
    assert install.manifest(home / 'Mods' / install.OLD) == ledger['terrain'], 'Mod Venera modifié'
    for k, expected in ledger['installed'].items():
        assert install.sha(Path(k)) == expected, k
    orig = ET.parse(source / install.SECTOR).find('SectorObjects')
    now = ET.parse(path / install.SECTOR).find('SectorObjects')
    config = ET.parse(path / 'Sandbox.sbc')
    owner = config.findtext('.//AllPlayersData//IdentityId')
    player = config.findtext('ControlledObject')
    def find(objects, entity):
        return next(x for x in objects if x.findtext('EntityId') == entity)
    before, after = find(orig, player), find(now, player)
    assert after.get(game.TYPE) == 'MyObjectBuilder_Character'
    assert contents(before) == contents(after), 'Inventaire du personnage modifié'
    assert len([x for x in now if x.findtext('DisplayName', '').startswith('ISS ')]) == 4
    spec = json.loads((game.BUILD / 'costs.json').read_text(encoding='utf-8'))['Venera']
    parts = [next(x for x in now if x.findtext('DisplayName') == entry['name']) for entry in spec]
    assert parts[0].findtext('IsStatic') == 'true'
    assert all(x.findtext('IsStatic') != 'true' for x in parts[1:])
    assert 'DonJ_ISS_R04_Grids' in (path / 'Sandbox.sbc').read_text(encoding='utf-8-sig')
    gps = [i.text for i in config.findall('.//Gps//name')]
    assert {'ISS R04 • Départ', 'ISS R04 • Unity'} <= set(gps)
    unity = xyz(parts[0].find('PositionAndOrientation/Position'))
    assert math.dist(unity, xyz(after.find('PositionAndOrientation/Position'))) < 1.5
    planet = next(e for e in now if e.findtext('StorageName', '').startswith('DonJVenusReliefs-'))
    # Venera emploie le stockage 131072³. Dans le moteur, le centre est décalé d'un demi-voxel.
    center = [v + 65536.5 for v in xyz(planet.find('PositionAndOrientation/Position'))]
    altitude = math.dist(center, unity) - float(planet.findtext('Radius'))
    assert abs(altitude - 30000) < 1
    print(f'Unity à {altitude:.2f} m, identité et inventaire vérifiés.')
    check_docks(parts)
    for i, (grid, entry) in enumerate(zip(parts, spec)):
        blocks = grid.find('CubeBlocks')
        assert len(blocks) == entry['blocks']
        cams = {e.findtext('EntityId') for e in blocks if e.get(game.TYPE, '').endswith('_CameraBlock')}
        assert len(cams) == (4 if i else 54)
        pilots = 0
        for b in blocks:
            if b.get(game.TYPE) == 'MyObjectBuilder_Cockpit' and b.find('Toolbar/Slots/Slot') is not None:
                pilots += 1
                assert b.findtext('Owner') == owner
                assert {x.findtext('BlockEntityId') for x in b.findall('Toolbar/Slots/Slot/Data')
                        if x.findtext('Action') == 'View'} == cams
            if b.findtext('SubtypeName') == 'SmParachute':
                assert b.findtext('AutoDeploy') == 'true' and contents(b)['Canvas'] == 1
        assert pilots == (1 if i else 2)
        stock = contents(grid)
        occupants = 4 if i else 7
        assert stock['MealPack_Lasagna'] >= occupants * 60
        assert stock['SparklingWater'] >= occupants * 144
        assert stock['Bread'] >= occupants * 192
        if i:
            assert stock['Canvas'] == 20
            assert stock['HydrogenBottle'] == stock['OxygenBottle'] == 8
        else:
            assert len([x for x in blocks if x.findtext('SubtypeName') == 'LargeBlockBedFree']) == 7
            assert len([x for x in blocks if x.findtext('SubtypeName') == 'LargeBlockSolarPanel']) == 506
        print(entry['name'], len(blocks), 'blocs,', len(cams), 'caméras,', pilots, 'poste(s) configuré(s).')
    print('Trois amarrages réciproques. Mod Venera source, partie originale et fichiers installés vérifiés.')


if __name__ == '__main__':
    inspect(Path(os.environ['APPDATA']) / 'SpaceEngineers')
