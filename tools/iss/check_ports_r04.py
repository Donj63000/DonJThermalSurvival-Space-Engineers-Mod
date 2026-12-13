"""Contrôle facultatif en lecture seule des points de raccordement du jeu installé."""
from io import BytesIO
from pathlib import Path
import struct
import os
import xml.etree.ElementTree as ET

from capsule_r04 import capsule
from station_r03 import box

# Le calcul lit seulement les repères utiles au montage des blocs civils.
SOURCES = ('Control', 'Production', 'Doors', 'Energy', 'Logistics', 'Medical',
           'Thrusters', 'Utility', 'Automation', 'Extras', 'Communications', 'Interiors')


def ports(path):
    f = BytesIO(path.read_bytes())
    # Dans l’index du modèle, la rubrique Dummies pointe sur les repères locaux.
    def count():
        return struct.unpack('<I', f.read(4))[0]

    def name():
        n = shift = 0
        while True:
            x = f.read(1)[0]
            n |= (x & 127) << shift
            if x < 128:
                return f.read(n).decode()
            shift += 7

    assert name()=='Debug'
    for _ in range(count()):
        name()
    index = {name():count() for _ in range(count())}
    f.seek(index['Dummies'])
    assert name()=='Dummies'
    for _ in range(count()):
        key = name()
        matrix = struct.unpack('<16f',f.read(64))
        if key.startswith('detector_conveyor') and '_small' in key:
            yield matrix[12:15]
        for _ in range(count()):
            name()
            name()


def transform(e, local):
    # Le repère métrique est centré sur le bloc. Je cherche la cellule juste
    # au-delà du plan du port, même si le modèle décale son centre de quelques mm.
    p = [(a+b)/2 for a,b in zip(e['lo'],e['hi'])]
    for axis,value in zip(e['axes'].split(),local):
        p['ijk'.index(axis[1])] += (2 if axis[0]=='+' else -2)*value
    q = [round(x) for x in p]
    i = max(range(3),key=lambda j:max(e['lo'][j]-p[j],p[j]-e['hi'][j]))
    bound = e['lo'][i] if p[i]<e['lo'][i] else e['hi'][i]
    assert .35 < abs(p[i]-bound) < .7
    q[i] = bound+(-1 if p[i]<bound else 1)
    return tuple(q)


def match(ship, definitions):
    for e in ship['pieces']:
        if not e['tap']:
            continue
        options = {transform(e,p) for p in definitions[e['bloc']]}
        if tuple(e['tap']) not in options:
            raise ValueError(f"{e['nom']} prise incompatible en {e['tap']}, attentes {options}")


def local_check(base):
    ship = capsule()
    needed = {e['bloc'] for e in ship['pieces'] if e['tap']}
    info = {}
    for family in SOURCES:
        path = base/'CubeBlocks'/f'CubeBlocks_{family}.sbc'
        for b in ET.parse(path).findall('.//Definition'):
            key = b.findtext('Id/SubtypeId')
            if key not in needed:
                continue
            assert b.findtext('CubeSize')=='Small'
            assert all(float(v)==0 for v in b.find('ModelOffset').attrib.values())
            info[key] = list(ports(base.parent/b.findtext('Model').replace(chr(92),'/')))
            for e in ship['pieces']:
                if e['bloc']==key:
                    for axis,local in zip(e['axes'].split(),'xyz'):
                        i = 'ijk'.index(axis[1])
                        assert e['hi'][i]-e['lo'][i]+1 == int(b.find('Size').get(local)),key
    assert needed == set(info), needed-set(info)
    match(ship,info)
    # Une prise simplement adjacente, mais sur la mauvaise face, doit échouer.
    for e in ship['pieces']:
        if e['bloc'] in ('SmParachute','SurvivalKit','SmallBlockMediumContainer'):
            old = e['tap']
            e['tap'] = (e['lo'][0],e['lo'][1]-1,e['lo'][2])
            try:
                match(ship,info)
            except ValueError:
                pass
            else:
                raise AssertionError(e['nom'])
            e['tap'] = old
    print(f"{ship['raccords']} raccords compatibles sur {len(info)} types de blocs, test des mauvaises faces réussi.")


if __name__=='__main__':
    base = Path(os.environ.get('DATADIR',r'C:\Program Files (x86)\Steam\steamapps\common\SpaceEngineers\Content\Data'))
    local_check(base)
