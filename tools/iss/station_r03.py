"""Révision R03. Les coordonnées de station sont en blocs de 2,50 m, celles des capsules en 0,50 m."""
from collections import deque, Counter
from itertools import product
from pathlib import Path
import math
import json

from redundancy import loop
from airflow import two_routes

HERE = Path(__file__).resolve().parent
DOCS = HERE.parents[1] / 'docs' / 'ISS'
BASE = DOCS / 'R02'
OUT = DOCS / 'R03'
R = json.loads((BASE / 'ISS-coordonnees.json').read_text(encoding='utf-8'))
M = R['modules']
DIR = {s+a:tuple(v if n==i else 0 for n in range(3))
       for i,a in enumerate('XYZ') for s,v in (('+',1),('-',-1))}


def box(lo, hi):
    return product(*(range(a,b+1) for a,b in zip(lo,hi)))


def move(p, d, n=1):
    if isinstance(d, str):
        d = DIR[d]
    return tuple(a+n*b for a,b in zip(p,d))


def near(p):
    for d in DIR.values():
        yield move(p,d)


def flood(start, allowed):
    reach = {start}
    q = deque(reach)
    while q:
        for p in near(q.popleft()):
            if p in allowed and p not in reach:
                q.append(p)
                reach.add(p)
    return reach


def join(start, goal, allowed):
    queue = deque([start])
    prev = {start:None}
    while queue:
        p = queue.popleft()
        if p in goal:
            path = []
            while p is not None:
                path.append(p)
                p = prev[p]
            return path[::-1]
        for q in near(p):
            if q not in prev and q in allowed:
                prev[q] = p
                queue.append(q)
    raise ValueError(f'Pas de liaison pour {start}')


def initial_grid():
    occupied, hull = {}, set()
    for k,m in M.items():
        for p in box(m['lo'],m['hi']):
            occupied[p] = k
            if any(a in (lo,hi) for a,lo,hi in zip(p,m['lo'],m['hi'])):
                hull.add(p)
    for x in R['exterieur']:
        for p in box(x['lo'],x['hi']):
            occupied[p] = x['id']
    for name,points in R['bras'].items():
        for a,b in zip(points,points[1:]):
            for p in box(map(min,a,b),map(max,a,b)):
                occupied[p] = name
    for p in R['vitres']+list(R['issues'].values())+[p for m in M.values() for p in m['doors']]:
        hull.remove(tuple(p))
    return occupied,hull


def project(bay, t, u, v):
    # Le repère de la baie bâbord est tourné de 180° autour du zénith.
    s = bay['signe']
    x,y,z = bay['porte']
    return x+s*t, y+s*u, z+v


def station(emplacements=None):
    grid,hull = initial_grid()
    prior = set(map(tuple,R['jonctions']))
    pipes = set(prior)
    bays = []
    if emplacements is None:
        emplacements = [
        ('C','Aurore',(10,18,0),1), ('A','Boréale',(-2,-15,0),-1),
        ('W','Solstice',(2,-24,0),1)]
    for i,(k,name,door,s) in enumerate(emplacements,1):
        tag = 'H0'+str(i)
        b = dict(id=tag, vaisseau=f'CS0{i}', nom=name, parent=k,
                 signe=s, porte=door, direction='+X' if s==1 else '-X')
        def pt(t,u,v):
            return project(b,t,u,v)
        assert door in hull and door not in prior
        hull.remove(door)
        low,high=pt(1,-3,-2),pt(10,3,3)
        b.update(lo=tuple(map(min,low,high)),hi=tuple(map(max,low,high)),
                 entree=pt(1,0,0), connecteur=pt(2,1,0), dos=pt(1,1,0),
                 portail=[pt(10,u,z) for z in (-2,3) for u in range(-2,3)],
                 axe=pt(10,0,.4), sortie=pt(78,0,.4),
                 trajet=M[k]['walk']+[tag], air=[], equipement=[])
        for t,u,v in box((1,-3,-2),(10,3,3)):
            p=pt(t,u,v)
            assert p not in grid, (p,grid.get(p))
            grid[p]=tag
            if (t==1 or abs(u)==3 or v in (-2,3)) and p!=b['entree'] and t!=10:
                hull.add(p)
        # Deux évents sous la voûte, hors du volume balayé par la capsule.
        for u in (-2,2):
            b['air'].append(dict(vent=pt(2,u,2),tap=pt(2,u,3),flow=pt(2,u,1)))
        b['equipement']=[
            ['Contrôle du cycle',pt(2,-2,0)], ['Feu intérieur',pt(2,0,2)],
            ['Feu extérieur',pt(11,3,2)], ['Détection du seuil',pt(11,-3,1)],
            ['Commande de secours',pt(2,-2,-1)]]
        for title,pos in b['equipement']:
            assert pos not in grid or grid[pos]==tag
            grid[pos]=title
        for p in [b['dos']]+[a['tap'] for a in b['air']]:
            assert p in hull
            pipes.update(join(p,pipes,hull))
        bays.append(b)
    # J’intègre les nouveaux évents au réseau existant en conservant toutes ses jonctions.
    pipes=loop(pipes,hull,near,flood)
    sources={k:list(map(tuple,rows)) for k,rows in R['survie']['bancs'].items()}
    for b in bays:
        for e in b['air']:
            e['trajets']=two_routes(pipes,near,sources,e['tap'])
        b['cycles_L']=8*5*4*15.625
    return grid,bays,pipes-prior
