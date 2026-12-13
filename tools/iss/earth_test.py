"""Préparation locale du vol d’essai, sans installation ni modification de la partie source."""
import os
from pathlib import Path
import shutil
import xml.etree.ElementTree as ET


ROOT = Path(__file__).resolve().parents[2]
BUILD = ROOT / 'artifacts' / 'iss'
SOURCE = 'DonJ Thermal - Essai Terre'
SESSION = 'ISS - Test Terre'
MOD = 'DonJISSDropTest'
PREFAB = 'DonJ_Aurore_Drop'
TYPE = '{http://www.w3.org/2001/XMLSchema-instance}type'
ET.register_namespace('xsi', TYPE[1:TYPE.index('}')])


def drop_prefab(source):
    """Je détache Aurore avec ses provisions standard et recentre son origine sur le patin médian."""
    doc = ET.parse(source)
    p = doc.find('Prefabs/Prefab')
    p.find('Id/SubtypeId').text = PREFAB
    grids = p.find('CubeGrids')
    ship, = [g for g in grids if g.findtext('DisplayName') == 'ISS CS01 Aurore']
    grids[:] = [ship]
    ship.find('DisplayName').text = 'Aurore - Essai Terre'
    ship.find('PositionAndOrientation/Position').attrib.update(x='0', y='0', z='0')
    ship.find('DampenersEnabled').text = 'false'
    # La boîte source va de i=0 à i=24, j et k sont déjà centrés.
    for cell in ship.findall('BlockGroups/*/Blocks/Vector3I/X'):
        cell.text = str(int(cell.text) - 12)
    for block in ship.find('CubeBlocks'):
        point = block.find('Min')
        point.set('x', str(int(point.get('x')) - 12))
        kind = block.get(TYPE)
        if kind == 'MyObjectBuilder_ShipConnector':
            block.find('Connected').text = 'false'
            block.remove(block.find('ConnectedEntityId'))
        if kind == 'MyObjectBuilder_Thrust':
            block.find('Enabled').text = 'false'
        if kind == 'MyObjectBuilder_Parachute':
            block.find('Enabled').text = 'true'
            block.find('AutoDeploy').text = 'true'
            block.find('DeployHeight').text = '1000'
        # Le montage d’essai n’utilise aucun rôle, déclencheur ou groupe de la station.
        components = block.find('ComponentContainer/Components')
        if components is not None:
            for entry in list(components):
                if entry.findtext('TypeId') == 'MyModStorageComponent':
                    components.remove(entry)
            if not len(components):
                block.remove(block.find('ComponentContainer'))
    return doc


def config(file):
    data = file.read_bytes()
    xml = ET.fromstring(data)
    if xml.findtext('SessionName') != SOURCE or xml.findtext('Settings/OnlineMode') != 'OFFLINE':
        raise ValueError(f'Partie hors ligne attendue dans {file}')
    if any(x.text == MOD for x in xml.findall('Mods/ModItem/Name')):
        raise ValueError('Le monde source ne doit pas déjà charger le module de test.')
    minutes = xml.findtext('Settings/AutoSaveInMinutes')
    change = [
        (f'<SessionName>{SOURCE}</SessionName>', f'<SessionName>{SESSION}</SessionName>'),
        (f'<AutoSaveInMinutes>{minutes}</AutoSaveInMinutes>', '<AutoSaveInMinutes>0</AutoSaveInMinutes>'),
        ('</Mods>', f'<ModItem FriendlyName="{MOD}"><Name>{MOD}</Name>'
                    '<PublishedFileId>0</PublishedFileId></ModItem></Mods>'),
    ]
    for old, new in change:
        if data.count(old.encode()) != 1:
            raise ValueError(f'Structure de configuration ambiguë dans {file}')
        data = data.replace(old.encode(), new.encode())
    ET.fromstring(data)
    return data


def find_source():
    """Je n’utilise la partie d’essai que si elle est unique parmi les profils locaux."""
    saves = Path(os.environ['APPDATA']) / 'SpaceEngineers' / 'Saves'
    matches = [
        path for path in saves.glob('*/' + SOURCE)
        if (path / 'SANDBOX_0_0_0_.sbs').is_file()
        and any(voxel.is_file() for voxel in path.glob('EarthLike-*.vx2'))
    ]
    if not matches:
        raise ValueError('La sauvegarde d’essai EarthLike est introuvable.')
    if len(matches) > 1:
        raise ValueError('Plusieurs profils contiennent la sauvegarde d’essai EarthLike.')
    return matches[0]


def build():
    source = find_source()
    out = BUILD / 'EarthQA'
    dest = out / 'Saves' / SESSION
    docs = {name: config(source / name) for name in ('Sandbox.sbc', 'Sandbox_config.sbc')}
    prefab = drop_prefab(BUILD / 'Standard/Data/Prefabs/DonJ_ISS_R04.sbc')
    # Je refuse d’écraser une partie même si elle porte le nom de notre essai.
    if not dest.exists():
        shutil.copytree(source, dest, ignore=shutil.ignore_patterns('Backup', *docs))
        for name, data in docs.items():
            (dest / name).write_bytes(data)
    elif any((dest / name).read_bytes() != data for name, data in docs.items()):
        raise FileExistsError(dest)
    data = out / 'Mods' / MOD / 'Data'
    scripts = data / 'Scripts' / MOD
    scripts.mkdir(parents=True, exist_ok=True)
    (data / 'Prefabs').mkdir(exist_ok=True)
    prefab.write(data / 'Prefabs' / (PREFAB + '.sbc'), encoding='utf-8', xml_declaration=True)
    shutil.copyfile(Path(__file__).with_name('IssDropTest.cs'), scripts / 'IssDropTest.cs')
    print(out)


if __name__ == '__main__':
    build()
