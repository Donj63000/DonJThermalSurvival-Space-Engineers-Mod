"""J'ajoute uniquement les fichiers ISS et je travaille sur une copie isolée de Venera."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import xml.etree.ElementTree as ET

from game_prefab import ROOT, BUILD, FILE, SCRIPT, BLUEPRINT, TYPE, PREFAB

SOURCE = 'Monde vide - Venus Venera'
COPY = SOURCE + ' - ISS'
BASE = 'DonJThermalSurvival'
OLD = BASE + 'VenusVenera'
NEW = OLD + 'ISS'
SECTOR = 'SANDBOX_0_0_0_.sbs'
CORE = SCRIPT.parent / 'Core'
PARTS = (FILE, SCRIPT / 'IssCost.cs', SCRIPT / 'IssSession.cs', SCRIPT / 'IssBays.cs',
         SCRIPT / 'IssAirlocks.cs', CORE / 'IssDeployment.cs', CORE / 'IssLaunch.cs', CORE / 'IssEva.cs')


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def preserve_old_cache(target, source):
    # Le moteur préfère son .sbcB5 même s'il est antérieur à la correction XML.
    # Je garde l'ancien binaire à part, uniquement pour les plans ISS que j'ai installés.
    if target.suffix != '.sbc' or not target.is_file():
        return
    cache = target.with_name(target.name + 'B5')
    if not cache.is_file():
        return
    if sha(target) == sha(source) and cache.stat().st_mtime_ns >= target.stat().st_mtime_ns:
        return
    saved = BUILD / 'anciens-caches' / target.parent.parent.name / str(cache.stat().st_mtime_ns)
    saved.mkdir(parents=True, exist_ok=True)
    backup = saved / cache.name
    if backup.exists():
        raise FileExistsError(backup)
    cache.rename(backup)


def manifest(folder):
    return {f.relative_to(folder).as_posix(): sha(f) for f in folder.rglob('*') if f.is_file()}


def identify(save):
    player = ET.parse(save / 'Sandbox.sbc').getroot()
    sector = ET.parse(save / SECTOR).getroot()
    if player.findtext('SessionName') != SOURCE:
        raise ValueError('Partie source inattendue')
    pilots = list(player.findall('.//AllPlayersData//IdentityId'))
    char = [e for e in sector.find('SectorObjects') if e.get(TYPE) == 'MyObjectBuilder_Character'
            and e.findtext('EntityId') == player.findtext('ControlledObject')]
    if len(char) != 1 or len(pilots) != 1 or not pilots[0].text.isdecimal():
        raise ValueError('Un seul joueur hors cockpit est attendu')
    if not any((e.findtext('StorageName') or '').startswith('DonJVenusReliefs-')
               and e.findtext('Radius') == '60000' for e in sector.find('SectorObjects')):
        raise ValueError('Vénus de diamètre 120 km introuvable')
    for f in ['Sandbox.sbc', 'Sandbox_config.sbc']:
        root = ET.parse(save / f)
        mods = [e.findtext('Name') for e in root.findall('Mods/ModItem')]
        if mods.count(OLD) != 1 or not {'2547246713.sbm', '2570427696.sbm'} <= set(mods):
            raise ValueError('Vérifier la liste de mods de Venera')
        if root.findtext('Settings/EnableOxygenPressurization') != 'true':
            raise ValueError('La pressurisation est indispensable')
    return pilots[0].text


def copy_save(src, dest, owner):
    if dest.exists():
        raise FileExistsError(dest)
    shutil.copytree(src, dest, ignore=shutil.ignore_patterns('Backup'))
    for f in ['Sandbox.sbc', 'Sandbox_config.sbc']:
        out = dest / f
        contents = out.read_bytes()
        for before, after in ((f'<SessionName>{SOURCE}</SessionName>', f'<SessionName>{COPY}</SessionName>'),
                              (f'<Name>{OLD}</Name>', f'<Name>{NEW}</Name>'),
                              (f'FriendlyName="{OLD}"', f'FriendlyName="{NEW}"')):
            if contents.count(before.encode()) != 1:
                raise ValueError(f'Identifiant ambigu dans {f}')
            contents = contents.replace(before.encode(), after.encode())
        out.write_bytes(contents)
        ET.parse(out)
    storage = dest / 'Storage'
    scope = storage / (NEW + '_DonJThermal')
    (storage / (OLD + '_DonJThermal')).rename(scope)
    (scope / 'ISS-prepare.txt').write_text(owner, encoding='utf-8')
    for f in [src / SECTOR, src / (SECTOR + 'B5'), *src.glob('*.vx2')]:
        if sha(f) != sha(dest / f.name):
            raise ValueError(f'Copie de secteur non conforme {f.name}')


def install(home, write=False, previous_sector=None):
    saves = [s for s in (home / 'Saves').glob('*/' + SOURCE) if (s / SECTOR).is_file()]
    if len(saves) != 1:
        raise ValueError('La source doit être unique')
    src = saves[0]
    dest = src.with_name(COPY)
    owner = identify(src)
    mods = home / 'Mods'
    original = mods / OLD
    newmod = mods / NEW
    bp = home / 'Blueprints/local' / BLUEPRINT / 'bp.sbc'
    ledger = BUILD / 'installation.json'
    previous = json.loads(ledger.read_text(encoding='utf-8')) if ledger.is_file() else {}
    if not (original / SCRIPT.parent).is_dir() or not (mods / BASE / SCRIPT.parent).is_dir():
        raise FileNotFoundError('Mod thermique local absent')
    if (newmod.exists() or dest.exists()) and previous.get('save') != str(dest):
        raise FileExistsError('Une destination existe déjà et ne provient pas de cette installation.')
    if dest.exists() and (not newmod.exists() or ET.parse(dest / 'Sandbox.sbc').findtext('SessionName') != COPY):
        raise ValueError('Impossible de reconnaître la copie')
    if previous_sector:
        if not dest.is_dir() or dest.resolve() != src.parent.resolve() / COPY or sha(dest / SECTOR) != previous_sector:
            raise ValueError("Le secteur n'est pas celui de l'essai attendu")
        backup = BUILD / 'essais' / previous_sector
        if backup.exists() or BUILD.resolve() not in backup.resolve().parents:
            raise FileExistsError(backup)
    source_hash = manifest(src)
    base_hash = manifest(original)
    if previous and (previous['original'] != source_hash or previous['terrain'] != base_hash):
        raise ValueError('La référence Venera a changé depuis la première installation')
    payload = {bp: BUILD / BLUEPRINT / 'bp.sbc'}
    for rel in PARTS:
        payload[mods / BASE / rel] = ROOT / 'Mod' / rel
        payload[newmod / rel] = (BUILD / 'Venera' if rel in (FILE, SCRIPT / 'IssCost.cs') else ROOT / 'Mod') / rel
    for target, source in payload.items():
        new = sha(source)
        if target.exists() and sha(target) not in (new, previous.get('installed', {}).get(str(target))):
            raise FileExistsError(f'Fichier modifié à conserver {target}')
    for file in (payload[bp], payload[newmod / FILE], payload[mods / BASE / FILE]):
        doc = ET.parse(file)
        if len(doc.findall('.//CubeGrid')) != 4 or (file != payload[bp] and doc.findtext('.//SubtypeId') != PREFAB):
            raise ValueError('Plan incomplet ' + str(file))
    print(f'{len(payload)} fichiers ISS. Mod {NEW}. Partie {dest.name}.')
    if not write:
        print('Simulation, sans installation.')
        return
    if not newmod.exists():
        shutil.copytree(original, newmod)
    for target, source in payload.items():
        preserve_old_cache(target, source)
        if target.is_file() and sha(target) == sha(source):
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
        if sha(target) != sha(source):
            raise IOError(target)
    if not dest.exists() or previous_sector:
        pending = dest.with_name(COPY + '.preparation')
        copy_save(src, pending, owner)
        if previous_sector:
            backup.parent.mkdir(parents=True, exist_ok=True)
            dest.rename(backup)
        try:
            pending.rename(dest)
        except OSError:
            if previous_sector and not dest.exists():
                backup.rename(dest)
            raise
    if manifest(src) != source_hash or manifest(original) != base_hash:
        raise RuntimeError('La référence a évolué pendant la copie')
    record = dict(save=str(dest), original=source_hash, terrain=base_hash,
                  installed={str(k): sha(k) for k in payload})
    ledger.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding='utf-8')
    print('Hachages vérifiés. Partie et mod Venera sources intacts.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--install', action='store_true', help="Écrire dans les dossiers locaux du jeu.")
    parser.add_argument('--archive-trial', help="Conserver cet essai par SHA-256 avant de recréer la copie ISS.")
    args = parser.parse_args()
    install(Path(os.environ['APPDATA']) / 'SpaceEngineers', args.install, args.archive_trial)
