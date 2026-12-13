"""Réception du plan R04 sans lancer Space Engineers."""
import csv
import hashlib
import json
import re
from collections import Counter
from itertools import combinations
from zipfile import ZipFile

from PIL import Image
from pypdf import PdfReader

from build_r04 import EMPLACEMENTS, OUT, walkable
from cameras_r03 import cameras, sight
from capsule_r03 import BLOCKS, LIMIT
from mission_r04 import approve, fuel, profile
from station_r03 import (DOCS, R, M, box, flood, move, near, project, station)
from test_r03 import rejects


def clear_axis(grid,b):
    # Le volume balayé couvre la largeur réelle, les patins, le toit et le nez
    # au passage du repère pilote. Le portail est supposé entièrement ouvert.
    for t,u,v in box((3,-2,-1),(88,2,2)):
        p = project(b,t,u,v)
        if p in grid and (grid[p]!=b['id'] or t>10):
            raise ValueError(f'Obstruction en {p}')


def station_tests(d):
    grid,bays,pipes=station(EMPLACEMENTS)
    assert len(pipes)==72
    # L’ancienne visée de la caméra 26 est désormais masquée par H02.
    rejects(lambda:cameras(grid.copy(),bays))
    cams=cameras(grid,bays,x_manutention=-23)
    assert cams==d['cameras'] and len({c['pos'] for c in cams})==54
    assert {(c['page'],c['touche']) for c in cams}=={(p,t) for p in range(1,7) for t in range(1,10)}
    assert all(c['angle_deg']<30 and grid[c['support']]==c['ancrage'] for c in cams)
    assert {c['sens'] for c in cams[:6]}=={s+d for s in '+-' for d in 'XYZ'}
    assert not {c['support'] for c in cams}&set(map(tuple,R['vitres']))
    rejects(lambda:sight(cams[0],{**grid,move(cams[0]['pos'],'+Y',3):'obstacle'}))
    for k,p,s in R['connecteurs']:
        assert all(move(p,s,i) not in grid for i in range(1,13))
    for k,p in R['issues'].items():
        assert all(move(p,'-X' if k=='I' else '+X',i) not in grid for i in range(1,8))

    # Je retire physiquement les cellules de chaque module à tour de rôle.
    paths=d['hangars']
    free=walkable()
    assert flood((0,0,0),free)==free
    for a,b in combinations(paths,2):
        assert set(a['trajet']) & set(b['trajet'])=={'U'}
        assert set(a['marche']) & set(b['marche'])=={(0,0,0)}
    for k,m in M.items():
        if k=='U':
            continue
        reachable=flood((0,0,0), free-set(box(m['lo'],m['hi'])))
        assert 4*sum(project(b,-1,0,0) in reachable for b in bays)>=7,k
    ducts=set(map(tuple,R['jonctions']))|pipes
    assert len(ducts)==555
    for p in ducts:
        left=ducts-{p}
        assert flood(min(left),left)==left,p

    def routes(items,tap):
        assert set(items['A'])&set(items['B'])=={tuple(tap)}
        for bank,path in items.items():
            assert list(path[0]) in R['survie']['bancs'][bank]
            assert set(path)<=ducts and path[-1]==tuple(tap)
            assert all(q in set(near(p)) for p,q in zip(path,path[1:]))

    for k,m in M.items():
        z=R['survie']['zones'][k]
        assert tuple(m['flow']) in free
        routes({key:list(map(tuple,r)) for key,r in z['trajets'].items()},m['tap'])
    for b in paths:
        clear_axis(grid,b)
        rejects(lambda:clear_axis({**grid,project(b,86,-2,2):'obstacle'},b))
        assert b['porte'] not in ducts and b['entree'] not in ducts
        assert b['marche'][0]==(0,0,0) and set(b['marche'][:-3])<=free
        assert all(q in set(near(p)) for p,q in zip(b['marche'],b['marche'][1:]))
        assert b['marche'][-1]==project(b,2,0,0)
        assert not {p for _,p in b['equipement']}&set(b['marche'])
        assert len(set(b['portail']))==10 and b['dos'] in ducts
        assert project(b,2.6-.5/5,5/5,.4-2/5)==move(b['connecteur'],b['direction'],.5)
        assert b['gps']==project(b,84,0,.2)
        assert b['sortie']==project(b,78,0,.4)
        assert abs(b['gps'][0]-b['axe'][0])*2.5-(17+.5)*.5==176.25
        for e in b['air']:
            assert e['vent']==move(e['tap'],'-Z') and e['flow']==move(e['vent'],'-Z')
            assert grid[e['flow']]==b['id']
            routes(e['trajets'],e['tap'])
        assert not {project(b,*p) for p in box((2,-2,-1),(9,2,2))}&ducts
    print('21 modules isolés à tour de rôle, 3 accès et sorties, 54 caméras, 28 évents, 555 coupures vérifiés.')


def ship_tests(ship):
    cells={}
    for e in ship['pieces']:
        assert tuple(sorted(y-x+1 for x,y in zip(e['lo'],e['hi'])))==BLOCKS[e['bloc']][2]
        for p in box(e['lo'],e['hi']):
            assert p not in cells,p
            cells[p]=e
    assert len(cells)==ship['cellules']==2211 and set(cells)<=set(box(*LIMIT))
    assert flood((0,0,0),set(cells))==set(cells)
    assert len({e['ref'] for e in ship['pieces']})==len(ship['pieces'])==1313
    pipes={p for p,e in cells.items() if e['categorie']=='Conduite'}
    assert len(pipes)==194 and flood(min(pipes),pipes)==pipes
    assert sum(bool(e['tap']) for e in ship['pieces'])==42
    for e in ship['pieces']:
        if e['tap'] is not None:
            assert e['tap'] in pipes
            assert set(near(e['tap'])) & set(box(e['lo'],e['hi']))
        if e['categorie']=='Caméra':
            direction=e['sens'][0]+'XYZ'['ijk'.index(e['sens'][1])]
            assert move(e['lo'],direction,-1) in cells
            assert all(move(e['lo'],direction,j) not in cells for j in range(1,26))
        if e['bloc']=='SmParachute':
            assert e['tap']==move(e['lo'],'-Z') and e['tap'] in pipes
            assert all(move(e['lo'],'+Z',j) not in cells for j in range(1,4))
    assert all(cells[p]['nom']=='Verrière' for p in box((19,-1,-1),(19,1,1)))
    assert not set(box((20,-1,-1),(24,1,1)))&set(cells)
    assert [e['bloc'] for p,e in cells.items() if p[2]==-7]==['SmallBlockSmallMagneticPlate']*4
    ions=Counter(e['sens'] for e in ship['pieces'] if e['bloc']=='SmallBlockSmallThrust')
    assert ions=={'+i':2,'-i':2}
    for side in (-1,1):
        assert not any((i,side*8,3) in cells for i in range(22))
        assert (24,side*8,4) not in cells
        for i in (4,20):
            assert not any((x,y,-7) in cells for x in range(i-1,i+2) for y in range(5*side-1,5*side+2))
    empty=set(box((-1,-10,-9),(25,10,9)))-set(cells)
    sas=flood((3,0,0),empty)
    living=flood((8,0,0),empty)
    assert len(sas)==99 and len(living)==471 and not living&sas
    assert (3,-1,0) in sas and {(11,-3,2),(14,3,2)}<=living
    assert (-1,0,0) not in living|sas
    assert all(p not in cells or cells[p]['bloc']=='SmallDoor' for p in box((0,-1,-2),(15,1,1)))
    # Retirer une jonction pleine du flanc ouvre une fuite de cabine vers le vide.
    assert (-1,0,0) in flood((8,0,0),empty|{(10,-5,1)})
    assert sum(p['bloc'] in ('PassengerSeatSmall','SmallBlockCockpit') for p in ship['pieces'])==4
    assert sum(p['bloc']=='SmParachute' for p in ship['pieces'])==10
    assert ship['masse_nue']==63662.8 and ship['pcu']==5546
    print('1 313 blocs, 194 jonctions, 42 raccords, 10 trappes, 4 ions, sas et cabine vérifiés sur le modèle.')


def mission_tests(z):
    assert z['O2_budget_L']==27721<z['O2_depart_L']
    assert z['consommation_kWh']==3867<z['batterie_depart_kWh']
    assert z['H2_budget_L']==670135 and z['H2_marge_L']>=200000
    assert z['marge_kg']==11337.2
    assert z['ration_utilisable']*54>=32>z['ration_utilisable']*53
    assert 4*54<=z['vivres']
    assert z['arret_ions_m']=={'1':3.4,'5':42.6}
    assert z['profil_s']>720 and z['marge_s']==144.5
    assert z['duree_avec_marge_min']<1440
    assert max(r['freinage'] for r in z['profil'])<3*480000/75000-9.81
    assert sum(r['debut_m']-r['fin_m'] for r in z['profil'])==45000
    for r in z['profil']:
        distance=(r['entree_m_s']+r['sortie_m_s'])*r['secondes']/2
        assert abs(r['debut_m']-r['fin_m']-distance)<.05
    rejects(lambda:profile([(100,10),(120,5),(0,1)]))
    rejects(lambda:profile([(100,10),(50,5)]))
    rejects(lambda:fuel(75000,-2,5))
    valid=dict(mass=75000,km=500,gravity=1,time=900,energy=.9,o2=.9,h2=.9,
               inhabitable=True,canvas=[1]*10,power=True,access=True)
    assert approve(**valid)
    for k,v in dict(mass=75001,km=501,gravity=1.1,time=901,energy=.899,o2=.899,h2=.899,
                    inhabitable=False,canvas=[2]*9+[0],power=False,access=False).items():
        assert not approve(**{**valid,k:v}),k
    print('Profil de descente et réserves conformes au dimensionnement. Onze refus de départ attendus.')


def verify(d):
    station_tests(d)
    ship_tests(d['capsule'])
    mission_tests(d['calcul'])
    old=DOCS/'ISS-R03.zip'
    assert hashlib.sha256(old.read_bytes()).hexdigest()=='030ffee05d3e6436ebe4c31ce380898d599dfde05fa33320107b030e851c99c2'
    with ZipFile(old) as z:
        for name in z.namelist():
            assert z.read(name)==(DOCS/'R03'/name).read_bytes(),name
            if name.startswith('R02-'):
                assert (OUT/name).read_bytes()==z.read(name),name
    payload=json.loads((OUT/'ISS-coordonnees.json').read_text(encoding='utf-8'))
    raw=(OUT/'ISS-atlas.html').read_text(encoding='utf-8')
    data=json.loads(raw.split('const rescue=',1)[1].split(';\n',1)[0])
    assert payload['revision']=='R04'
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
    assert sum(r[2]=='Jonction additionnelle' and r[0]=='R04' for r in stations)==72
    assert sum(r[2]=='Portail' for r in stations)==30
    routes=table('liaisons-hangars',7)
    assert len({tuple(r[:3]) for r in routes})==12
    assert sum(len(path) for b in d['hangars'] for vent in b['air'] for path in vent['trajets'].values())==len(routes)
    blocks=table('capsule',13)
    assert len(blocks)==1313 and sum(bool(r[-2]) for r in blocks)==42
    for row,p in zip(blocks,d['capsule']['pieces']):
        assert row[0]==p['ref'] and row[-1]==p['axes']
        assert tuple(map(int,row[-2].split()))==tuple(p['tap'] or ())
    mass=table('masses',7)
    assert sum(int(r[2]) for r in mass)==3939
    assert round(sum(float(r[5]) for r in mass),1)==63662.8
    assert sum(int(r[6]) for r in mass)==5546
    assert len(table('consignes',4))==len(d['procedures'])+len(d['alertes'])==22
    assert len(table('descente',6))==6
    evacuation=table('evacuation',7)
    for b in d['hangars']:
        rows=[tuple(map(float,r[4:])) for r in evacuation if r[0]==b['id']]
        assert rows==b['marche']+[b['axe'],b['sortie'],b['gps']]
    pdf=PdfReader(str(OUT/'ISS-plan-A3.pdf'))
    assert len(pdf.pages)==24
    assert all(abs(float(p.mediabox.width)-1190.55)<.1 and abs(float(p.mediabox.height)-841.89)<.1 for p in pdf.pages)
    assert sum(len(p.get('/Annots',[])) for p in pdf.pages)==36
    pages=[page.extract_text() for page in pdf.pages]
    assert all(txt.strip() and '\ufffd' not in txt for txt in pages)
    text=' '.join(' '.join(pages[:10]).split())
    guide=(OUT/'ISS-guide.md').read_text(encoding='utf-8-sig')
    for item in ['63 662,8','1 313','5 546','670 135','27 721','3 867','755,5','Leonardo']:
        assert item in text and item in guide,item
    for stale in ['61 336','545 298','27 646','3 767','151 jonctions','1 310 blocs']:
        assert stale not in text and stale not in guide,stale
    for name,*_ in cams[:54]:
        assert name in pages[1]+pages[2],name
    for name in ('ISS-apercu.png','ISS-coupe-capsule.png','ISS-evacuation.png'):
        with Image.open(OUT/name) as img:
            assert img.width==1560 and abs(img.height-1103)<=1
            img.verify()
    for b in d['hangars']:
        for kind in ('PIL','DEG'):
            assert 'ISS-'+b['id']+'-'+kind in guide
    for link in re.findall(r'\]\(([^)]+)\)',guide):
        assert link.startswith('https://') or (OUT/link).is_file(),link
    print('R03 inchangée. R04 validée sur 24 planches, 36 références PDF, 66 noms, 13 CSV, atlas et JSON.')


if __name__=='__main__':
    from build_r04 import model
    verify(model())
