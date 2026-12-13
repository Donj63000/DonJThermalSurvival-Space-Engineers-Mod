"""Contrôles de réception de la R03. Aucune sauvegarde du jeu n’est requise."""
import csv
import json
import hashlib
import math
import re
from collections import Counter
from zipfile import ZipFile
from PIL import Image
from pypdf import PdfReader

from station_r03 import (M,R,BASE,DOCS,OUT,box,near,flood,move,project,station)
from cameras_r03 import cameras,sight
from capsule_r03 import BLOCKS,LIMIT
from mission_r03 import budget


def rejects(fn):
    try:
        fn()
    except ValueError:
        return
    raise AssertionError('Ce cas devait être rejeté.')


def optics(grid, bays):
    cams=cameras(grid,bays)
    assert len(set(c['pos'] for c in cams))==len(set(c['nom'] for c in cams))==54
    assert {(c['page'],c['touche']) for c in cams}=={(p,t) for p in range(1,7) for t in range(1,10)}
    assert all(c['angle_deg']<30 and grid.get(c['support'])==c['ancrage'] for c in cams)
    assert {c['sens'] for c in cams[:6]}=={s+d for s in '+-' for d in 'XYZ'}
    bad={**grid,move(cams[0]['pos'],'+Y',3):'obstacle'}
    rejects(lambda:sight(cams[0],bad))
    rejects(lambda:sight({**cams[0],'sens':'-Y'},grid))
    glass=set(map(tuple,R['vitres']))
    assert not {c['support'] for c in cams}&glass
    for k,p,s in R['connecteurs']:
        assert all(move(p,s,i) not in grid for i in range(1,13))
    for k,p in R['issues'].items():
        assert all(move(p,'-X' if k=='I' else '+X',i) not in grid for i in range(1,8))


def corridor(b, obstacles):
    # Le rectangle de balayage inclut les demi-cellules, et non les seuls centres.
    # Les extrémités verticales vont de -1,1 à 1,9 et les côtés de -1,7 à +1,7.
    for t in range(3,84):
        for u in range(-2,3):
            for v in range(-1,3):
                p=project(b,t,u,v)
                if p in obstacles and not (t<=10 and obstacles[p]==b['id']):
                    raise ValueError(f'Couloir bloqué en {p}')


def hangar_tests(d):
    grid,bays,pipes=station()
    optics(grid,bays)
    assert len(pipes)==72 and len(bays)==3
    ducts=set(map(tuple,R['jonctions']))|pipes
    assert len(ducts)==555
    for p in ducts:
        left=ducts-{p}
        assert flood(min(left),left)==left,p
    # Déplacement depuis Unity, portes ouvertes et équipement R02 inchangé.
    traversable=set()
    for k,m in M.items():
        traversable.update(box([x+1 for x in m['lo']],[x-1 for x in m['hi']]))
        traversable.update(map(tuple,m['doors']))
        for item in R['equipements'][k]:
            traversable.difference_update(box(item['pos'],[a+b-1 for a,b in zip(item['pos'],item['size'])]))
    reachable=flood((0,0,0),traversable)
    assert reachable==traversable
    for b in bays:
        assert b['porte'] not in ducts and b['entree'] not in ducts
        assert project(b,-1,0,0) in reachable
        assert grid[b['porte']]==b['parent'] and grid[project(b,2,0,0)]==b['id']
        assert len(set(b['portail']))==10 and b['dos'] in ducts
        assert project(b,2,1,0)==b['connecteur']
        # La face de raccord i = -0,5 de la prise SG coïncide avec la face avant du connecteur LG.
        assert project(b,2.6-.5/5,5/5,.4-2/5)==move(b['connecteur'],b['direction'],.5)
        for e in b['air']:
            assert e['tap'] in ducts and e['vent']==move(e['tap'],'-Z')
            assert e['flow']==move(e['vent'],'-Z')
            paths=e['trajets']
            assert set(paths['A']) & set(paths['B'])=={e['tap']}
            for key,route in paths.items():
                assert route[0] in list(map(tuple,R['survie']['bancs'][key]))
                assert set(route)<=ducts and route[-1]==e['tap']
                assert all(n in set(near(p)) for p,n in zip(route,route[1:]))
        corridor(b,grid)
        rejects(lambda:corridor(b,{**grid,project(b,20,-2,2):'panneau'}))
        assert project(b,10,0,.4)==b['axe']
        assert project(b,78,0,.4)==b['sortie']
        assert not any(project(b,t,u,v) in pipes for t in range(2,10) for u in range(-2,3) for v in range(-1,3))
    assert 4*(len(bays)-1)>=7


def ship_tests(ship):
    cells={}
    for e in ship['pieces']:
        assert tuple(sorted(y-x+1 for x,y in zip(e['lo'],e['hi'])))==BLOCKS[e['bloc']][2]
        for p in box(e['lo'],e['hi']):
            assert p not in cells,p
            cells[p]=e
    assert len(cells)==ship['cellules']==2206
    assert set(cells)<=set(box(*LIMIT)) and len(ship['pieces'])==1310
    assert flood((0,0,0),set(cells))==set(cells)
    assert len(set(e['ref'] for e in ship['pieces']))==1310
    pipes={p for p,e in cells.items() if e['categorie']=='Conduite'}
    assert len(pipes)==151 and flood(min(pipes),pipes)==pipes
    assert sum(bool(e['tap']) for e in ship['pieces'])==32
    for e in ship['pieces']:
        if e['tap'] is not None:
            assert e['tap'] in pipes
            assert set(near(e['tap'])) & set(box(e['lo'],e['hi']))
        if e['categorie']=='Caméra':
            direction=e['sens'][0]+'XYZ'['ijk'.index(e['sens'][1])]
            assert move(e['lo'],direction,-1) in cells
            assert all(move(e['lo'],direction,j) not in cells for j in range(1,16))
        if e['bloc']=='SmParachute':
            assert all(move(e['lo'],'+Z',j) not in cells for j in range(1,4))
    # Contrôles de la ligne de vue, des quatre pieds et des axes de souffle.
    assert all(cells[p]['nom']=='Verrière' for p in box((19,-1,-1),(19,1,1)))
    assert not set(box((20,-1,-1),(24,1,1)))&set(cells)
    ground=[e['bloc'] for p,e in cells.items() if p[2]==-7]
    assert ground==['SmallBlockSmallMagneticPlate']*4,ground
    for sign in (-1,1):
        assert not any((i,sign*8,3) in cells for i in range(22))
        for i in (4,20):
            assert not any((x,y,-7) in cells for x in range(i-1,i+2) for y in range(5*sign-1,5*sign+2))
    empty=set(box((-1,-10,-9),(25,10,9)))-set(cells)
    sas=flood((3,0,0),empty)
    living=flood((8,0,0),empty)
    assert len(sas)==99 and len(living)==470 and not living&sas
    assert (3,-1,0) in sas and {(11,-3,2),(14,3,2)}<=living
    assert (-1,0,0) not in living|sas
    walking={p for p in box((0,-1,-2),(15,1,1))}
    assert all(p not in cells or cells[p]['bloc']=='SmallDoor' for p in walking)
    # Retirer une cellule de la coque doit suffire à détecter une fuite.
    assert (-1,0,0) in flood((8,0,0),empty|{(7,-2,4)})
    assert len([e for e in ship['pieces'] if e['bloc'] in ('PassengerSeatSmall','SmallBlockCockpit')])==4
    z=budget(ship)
    assert ship['masse_nue']==61336.8 and ship['pcu']==5134
    assert z['O2_budget_L']==27646<z['O2_depart_L']
    assert z['consommation_kWh']==3767<z['batterie_depart_kWh']
    assert z['H2_budget_L']==545298<z['H2_depart_L']
    assert z['vivres']*z['ration_utilisable']>=z['demande_alimentaire_max']
    portions=math.ceil(z['demande_alimentaire_max']/z['passagers']/z['ration_utilisable'])
    assert portions==54 and z['vivres']-z['passagers']*portions==24
    assert z['ratio_degrade']>1.5 and z['marge_kg']>13000
    assert sum(z['continu_kW'].values())==118
    assert round(sum(z['pointes_MWh'].values())*1000)==935
    assert z['temps_gravite_s']*80>45000
    assert z['duree_reference_min']<24*60
    assert sum(p['bloc']=='SmParachute' for p in ship['pieces'])==10


def technical(d):
    hangar_tests(d)
    ship_tests(d['capsule'])
    print('54 vues de station, 3 sorties, 555 coupures, 32 raccords, 2 volumes SG, coque et bilans validés sur plan.')


def verify(d):
    technical(d)
    old=DOCS/'ISS-R02.zip'
    assert hashlib.sha256(old.read_bytes()).hexdigest()=='dd1a1a63c6cd1011a214a479388b562137406dac3d81a14973b92838f5a9d7da'
    with ZipFile(old) as z:
        for name in z.namelist():
            assert z.read(name)==(BASE/name).read_bytes(),name
            if name.endswith('.csv'):
                assert (OUT/('R02-'+name)).read_bytes()==z.read(name),name
    payload=json.loads((OUT/'ISS-coordonnees.json').read_text(encoding='utf-8'))
    raw=(OUT/'ISS-atlas.html').read_text(encoding='utf-8')
    data=json.loads(raw.split('const rescue=',1)[1].split(';\n',1)[0])
    assert payload['revision']=='R03'
    assert payload['extensions']==data==json.loads(json.dumps(d))

    def table(name,width):
        with (OUT/f'ISS-{name}.csv').open(encoding='utf-8-sig',newline='') as f:
            rows=list(csv.reader(f,delimiter=';',strict=True))
        assert rows and all(len(row)==width for row in rows),name
        return rows[1:]

    cams=table('cameras',14)
    assert len(cams)==len({r[0] for r in cams})==len({(r[1],r[3],r[4]) for r in cams})==66
    assert Counter(r[1] for r in cams)=={'ISS':54,'CS01':4,'CS02':4,'CS03':4}
    for r,c in zip(cams,d['cameras']):
        assert r[0]==c['nom'] and tuple(map(int,r[6:9]))==c['pos'] and r[9]==c['sens']
    stations=table('hangars',11)
    assert sum(r[2]=='Jonction additionnelle' for r in stations)==72
    assert sum(r[2]=='Portail' for r in stations)==30
    routes=table('liaisons-hangars',7)
    assert len({tuple(r[:3]) for r in routes})==12
    assert sum(len(path) for b in d['hangars'] for vent in b['air'] for path in vent['trajets'].values())==len(routes)
    blocks=table('capsule',12)
    assert len(blocks)==1310 and sum(bool(r[-1]) for r in blocks)==32
    assert [r[0] for r in blocks]==[p['ref'] for p in d['capsule']['pieces']]
    mass=table('masses',7)
    assert sum(int(r[2]) for r in mass)==3930
    assert round(sum(float(r[5]) for r in mass),1)==61336.8
    assert sum(int(r[6]) for r in mass)==5134
    tasks=table('consignes',4)
    assert len(tasks)==len(d['procedures'])+len(d['alertes'])==20
    pdf=PdfReader(str(OUT/'ISS-plan-A3.pdf'))
    assert len(pdf.pages)==22
    assert all(abs(float(p.mediabox.width)-1190.55)<.1 and abs(float(p.mediabox.height)-841.89)<.1 for p in pdf.pages)
    assert sum(len(p.get('/Annots',[])) for p in pdf.pages)==36
    pages=[page.extract_text() for page in pdf.pages]
    assert all(txt.strip() and '\ufffd' not in txt for txt in pages)
    text=' '.join(' '.join(pages[:8]).split())
    for item in ['61 336,8','1 310','5 134','545 298','27 646','3 767']:
        assert item in text,item
    for name,*_ in cams[:54]:
        assert name in pages[1]+pages[2],name
    for name in ('ISS-apercu.png','ISS-coupe-capsule.png'):
        with Image.open(OUT/name) as img:
            assert img.width==1560 and abs(img.height-1103)<=1
            img.verify()
    guide=(OUT/'ISS-guide.md').read_text(encoding='utf-8-sig')
    for b in d['hangars']:
        assert 'ISS-'+b['id']+'-DEG' in guide
    assert '54 par personne' in guide and '24 portions' in guide
    assert 'Départ du dernier équipage' in guide
    for link in re.findall(r'\]\(([^)]+)\)',guide):
        assert link.startswith('https://') or (OUT/link).is_file(),link
    assert '24 h' in guide and '500 km' in guide and '61 336,8' in guide
    print('Dossier R03 valide. R02 intacte, 22 planches A3, 36 références, 66 noms, 11 CSV, atlas et JSON concordants.')


if __name__=='__main__':
    from build_r03 import model
    verify(model())
