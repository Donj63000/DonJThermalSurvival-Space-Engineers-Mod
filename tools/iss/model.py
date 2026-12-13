"""Modèle de conception uniquement. Les coordonnées désignent les centres des cellules."""
from pathlib import Path
import itertools as it, math, json, csv, os, xml.etree.ElementTree as ET
from collections import defaultdict, deque,Counter
ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'docs/ISS/R02'
OUT.mkdir(exist_ok=True,parents=True)
C={'axe':'#22698A','recherche':'#077C74','vie':'#955320','russe':'#86485C','sas':'#514F93'}
N={'axe':'Nœuds et transit','recherche':'Laboratoires','vie':'Vie et logistique','russe':'Segment russe','sas':'Sas et interfaces'}
M={}
def module(k,name,kind,dim,spec,parent,terms,room,rule):
    a=spec[0]; i='XYZ'.index(a); p,q,b,c=map(int,spec[1:].split())
    lo=[b-2,c-2]; hi=[b+2,c+2]; lo.insert(i,p); hi.insert(i,q)
    cen=[(u+v)//2 for u,v in zip(lo,hi)]
    M[k]=dict(id=k,name=name,kind=kind,real=dim,axis=a,lo=lo,hi=hi,center=cen,
              parent=parent,role=terms,room=room,check=rule,length=q-p+1,doors=[])
module('U','Unity','axe','5,5 × 4,3','Y-3 3 0 0',None,'Carrefour central','Table de repas rabattue contre la paroi, plan de bord et réserves communes.','Garder libres les traversées X et Y. Z1 est une structure extérieure.')
module('D','Destiny','recherche','8,5 × 4,3','Y4 13 0 0','U','Laboratoire américain','Racks de recherche, pupitre de télémétrie, pharmacie et point de survie.','La selle de S0 porte sur la coque au zénith. Ne pas percer le plafond.')
module('H','Harmony','axe','6,71 × 4,48','Y14 21 0 0','D','Nœud des laboratoires','Quatre couchettes individuelles, accès aux deux laboratoires et aux deux adaptateurs.','Réserver la croisée Y = 18. Aucun lit devant les trappes.')
module('F','PMA-2 + IDA-2','sas','adaptateur','Y22 26 0 0','H','Accostage avant','Vestibule, témoin de pression, réserve de bouteilles et accès de transfert latéral.','Porte de service sur +X. Connecteur A1 en bout, sans traversée humaine.')
module('Z','PMA-3 + IDA-3','sas','adaptateur','Z3 7 0 18','H','Accostage zénith','Puits de transfert, repère vertical lumineux et panneau de cycle.','Orienter la porte intérieure vers Z. Sortie latérale indépendante de A2.')
module('K','Kibō • PM','recherche','11,2 × 4,4','X-15 -3 18 0','H','Laboratoire japonais','Deux files de racks, pupitre du bras japonais et hublot face à la palette.','Trappe du magasin sur le dessus. La plateforme EF reste dans le vide.')
module('E','Kibō • ELM-PS','vie','4,2 × 4,4','Z3 7 -6 18','K','Magasin japonais','Casiers d’expériences, échantillons et réserve de consommables.','Retour par le puits vers Kibō. Maintenir le centre dégagé.')
module('C','Columbus','recherche','6,87 × 4,48','X3 10 18 0','H','Laboratoire européen','Postes de biologie et de physique, écrans d’expérience et stockage sécurisé.','Aucun accès intérieur aux charges utiles fixées sur la coque.')
module('T','Tranquility','vie','6,71 × 4,48','X-10 -3 0 0','U','Support-vie bâbord','Banc de gaz A, hygiène, eau et exercice. Poste de surveillance des sas.','Croisée X = -7 vers Cupola, Leonardo et BEAM. Équipements en retrait.')
module('L','Leonardo • PMM','vie','6,6 × 4,6','Y3 9 -7 0','T','Magasin principal','Garde-manger, pièces détachées et caisses de glace identifiées.','Approvisionner les deux bancs. Accès unique depuis Tranquility.')
module('B','BEAM','vie','4,0 × 3,2','Y-7 -3 -7 0','T','Stockage souple','Sacs de fret, textiles et fournitures de secours. Bandeaux reproduisant la toile.','Isolable, sans lit permanent. Enveloppe rigide dans le jeu.')
module('V','Cupola','vie','1,50 × 2,96','Z-6 -3 -7 0','T','Observation nadir','Sept baies, siège décalé, contrôle des manœuvres et vue vers la planète.','Centre de la verrière et trappe alignés. Contrôler les joints vitrés.')
module('I','Bishop','sas','cloche','X-14 -11 0 0','T','Sas de charge','Caisson fixe de transfert des expériences avec support et porte externe.','Interdire le cycle avec un joueur dans la cloche. Charge utile uniquement.')
module('Q','Quest • équipement','sas','5,5 × 4,0 *','X3 6 0 0','U','Préparation des sorties','Vestiaire, deux panoplies de réserve et contrôle manuel des deux portes.','Le vestiaire doit rester pressurisé pendant le cycle de la chambre.')
module('S','Quest • équipage','sas','* suite Quest','X7 10 0 0','Q','Sas de sortie principal','Chambre pour un joueur à la fois, bouton intérieur, voyant et main courante externe.','Tester séparément les portes X = 7 et X = 10 avec le casque fermé.')
module('P','PMA-1','axe','adaptateur','Y-6 -4 0 0','U','Jonction intersegment','Couloir court, conduite d’air et balisage bilingue.','Laisser le centre libre entre les deux portes. Repli vers Unity ou Zarya.')
module('A','Zarya • FGB','russe','env. 12,6 × 4,1','Y-20 -7 0 0','P','Fret et distribution','Baies de puissance et de stockage, distribution de glace, étape de repli.','Trappe de Rassvet près de l’avant. Panneaux représentés repliés.')
module('R','Rassvet','russe','6,0 × 2,35','Z-9 -3 0 -9','A','Transit et fret','Arrivée des équipages, casiers et indicateur de pression.','Vestibule isolable avant toute sortie latérale. Connecteur A5 au nadir.')
module('W','Zvezda','russe','13,1 × 4,1','Y-35 -21 0 0','A','Poste de service russe','Deux couchettes, carré, navigation de secours, banc de gaz B et point de survie.','Préserver la verticale Poisk / Nauka et la interface arrière A6.')
module('O','Poisk','russe','4,05 × 2,55','Z3 7 0 -23','W','Sas russe au zénith','Préparation des sorties, écoutille latérale et réserve de bouteilles.','Conserver le sas indépendant du connecteur A7, extérieur au zénith.')
module('N','Nauka • MLM','russe','13,1 × 4,25','Z-17 -3 0 -23','W','Laboratoire russe','Expériences, poste du bras ERA, hygiène et septième couchage.','Puits continu vers Prichal. Prévoir des repères lumineux dans les deux sens.')
module('J','Prichal','russe','corps nodal','Z-22 -18 0 -23','N','Nœud russe au nadir','Volume sphérique suggéré, quatre colliers latéraux factices et un port axial.','Amarrage A8 en bas. Décaler l’issue du collier +X et accéder par Nauka.')
def box(lo,hi):return it.product(*(range(u,v+1) for u,v in zip(lo,hi)))
def shift(p,i,v=1):return tuple(n+(v if j==i else 0) for j,n in enumerate(p))
def add(p,v):return tuple(a+b for a,b in zip(p,v))
def xyz(p):return ' '.join(map(str,p))
def fmt(p):return '('+' / '.join(map(str,p))+')'
owner={}; void=set(); air={}; walls=set(); doors=[]; gear={}; nodes=defaultdict(list)
for k,m in M.items():
    inner=set()
    for p in box(m['lo'],m['hi']):
        assert p not in owner
        owner[p]=k
        if all(l<v<h for l,v,h in zip(m['lo'],p,m['hi'])):inner.add(p)
        else:walls.add(p)
    air[k]=inner
    void.update(inner)
    if not m['parent']:continue
    a=M[m['parent']]; i='XYZ'.index(m['axis'])
    sign=1 if m['lo'][i]>a['hi'][i] else -1
    d=list(m['center']);d[i]=m['lo'][i] if sign>0 else m['hi'][i];d=tuple(d)
    cut=shift(d,i,-sign)
    assert owner[cut]==a['id'] and shift(cut,i,-sign) in air[a['id']]
    assert shift(d,i,sign) in inner
    m['entry']=d;m['cut']=cut;m['normal']=('+' if sign>0 else '-')+m['axis']
    for p in [d,cut]:walls.remove(p);void.add(p)
    for code,pt in [(a['id'],cut),(k,d)]:M[code]['doors'].append(pt)
    doors.append((a['id'],k,cut,d,m['normal']))
def mount(k,typ,p,n=(1,1,1)):
    pts=list(box(p,tuple(a+b-1 for a,b in zip(p,n))))
    for q in pts:
        assert q in air[k] and q not in gear,(k,typ,q)
        gear[q]=(k,typ)
    nodes[k].append(dict(item=typ,pos=p,size=n))
for i,(k,p) in enumerate([('H',(-1,15,0)),('H',(1,15,0)),('H',(-1,16,0)),('H',(1,16,0)),('W',(-1,-33,0)),('W',(-1,-31,0)),('N',(-1,-23,-14))]):
    mount(k,'Lit '+str(i+1),p)
for i,(k,p) in enumerate([('T',(-9,1,-1)),('T',(-5,1,-1)),('W',(1,-33,-1)),('W',(1,-27,-1))]):
    mount(k,'O2 '+str(i+1),p,(1,1,2))
for k,p,p2 in [('T',(-8,1,-1),(-6,1,-1)),('W',(1,-30,-1),(1,-28,-1))]:
    mount(k,'Générateur',p,(1,1,2)); mount(k,'H2',p2,(1,1,2))
for k,p,t in [('D',(-1,8,0),'Survie 1'),('W',(-1,-28,0),'Survie 2'),('V',(-8,0,-5),'Siège'),('D',(1,10,0),'Commande'),('K',(-11,19,0),'Pupitre'),('W',(-1,-26,0),'Commande'),('L',(-8,6,0),'Vivres'),('A',(-1,-14,0),'Glace'),('U',(-1,2,0),'Repas'),('Q',(4,-1,0),'Vestiaire'),('T',(-4,-1,0),'Hygiène'),('N',(-1,-24,-10),'Hygiène'),('T',(-9,-1,0),'Exercice'),('L',(-6,5,0),'Pièces'),('E',(-5,17,5),'Stocks'),('B',(-8,-5,0),'Textiles'),('C',(7,17,0),'Biologie'),('C',(5,19,0),'Physique'),('K',(-9,17,0),'Racks'),('D',(1,6,0),'Sciences'),('N',(1,-23,-7),'ERA'),('A',(1,-17,0),'Fret')]:
    mount(k,t,p)
ports=[('F',(0,27,0),'+Y'),('Z',(0,18,8),'+Z'),('H',(0,18,-3),'-Z'),('U',(0,0,-3),'-Z'),('R',(0,-9,-10),'-Z'),('W',(0,-36,0),'-Y'),('O',(0,-23,8),'+Z'),('J',(0,-23,-23),'-Z')]
outer={'F':(2,24,0),'Z':(2,18,5),'R':(2,-9,-6),'O':(2,-23,5),'J':(2,-22,-20),'I':(-14,0,0),'S':(10,0,0)}
# Les pièces de service restent accessibles par le couloir central. Je réserve
# une gaine décalée, au revers de chaque bouche, jusqu’à une jonction de coque.
joins=set()
for k,m in M.items():
    i='XYZ'.index(m['axis'])
    ax,ay=[j for j in range(3) if j!=i]
    c=m['center']
    opts=[]
    for p in air[k]:
        if p in gear or abs(p[ax]-c[ax])!=1 or abs(p[ay]-c[ay])!=1:continue
        for b in (ay,ax):
            back=shift(p,b,p[b]-c[b]);front=shift(p,b,c[b]-p[b])
            if back in walls and back not in joins and back not in outer.values() and front in air[k] and front not in gear:
                opts.append((int(b!=ay),int(p[b]<c[b]),abs(p[i]-c[i]),p,back,front))
    _,_,_,p,back,front=min(opts)
    mount(k,'Évent',p);m['vent']=p;m['tap']=back;m['flow']=front;joins.add(back)

glass=[(-7,0,-6),(-9,-1,-5),(-9,1,-5),(-5,-1,-5),(-5,1,-5),(-7,2,-5),(-7,-2,-5)]
def neighbors(p):
    for i in range(3):
        for d in (-1,1): yield shift(p,i,d)
def connect(start,targets,allowed):
    seen={start:None}; Q=deque([start])
    while Q:
        p=Q.popleft()
        if p in targets:
            path=[]
            while p is not None:path.append(p);p=seen[p]
            return path[::-1]
        for n in neighbors(p):
            if n not in seen and n in allowed:seen[n]=p;Q.append(n)
    raise ValueError((start,'pas de passage',len(seen)))
for p in glass+list(outer.values()):
    assert p in walls and p not in joins,p
for k,p,s in ports:
    i='XYZ'.index(s[1]);q=shift(p,i,-1 if s[0]=='+' else 1)
    assert p not in owner and q in walls and owner[q]==k
    joins.add(q)
for k,items in nodes.items():
    for obj in items:
        if obj['item'].split()[0] in ('O2','H2','Générateur','Survie','Vivres','Glace','Pièces'):
            p=obj['pos']
            opts=[n for n in neighbors(p) if n in walls and n not in outer.values() and n not in glass]
            assert opts,obj
            q=min(opts,key=lambda n:n[2]);obj['tap']=q;joins.add(q)
# Je raccorde les points de distribution sur la peau étanche, jamais en travers du couloir.
ducts={M['U']['tap']}
for target in sorted(joins,key=lambda q:(sum(abs(i) for i in q),q)):
    ducts.update(connect(target,ducts,walls-set(glass)-set(outer.values())))
# Les centres et les cellules d'entrée restent libres, sans traverser de meubles.
def flood(seed,area):
    used={seed};q=deque([seed])
    while q:
        for n in neighbors(q.popleft()):
            if n in area and n not in used:used.add(n);q.append(n)
    return used
# Les équipements ajoutés en R02 conservent les 248 jonctions et les 22 évents de R01.
from redundancy import cuts, loop
base_ducts = frozenset(ducts)
available = walls - set(glass) - set(outer.values())
for k, label, p, tap in [
    ('T', 'Glace A', (-4,1,-1), (-4,1,-2)),
    ('W', 'Glace B', (1,-31,-1), (1,-31,-2)),
    ('Q', 'Bouteilles Quest', (5,1,0), (5,2,0)),
    ('O', 'Bouteilles Poisk', (1,-24,4), (1,-25,4))
]:
    assert tap in available and tap in set(neighbors(p))
    mount(k, label, p)
    nodes[k][-1]['tap'] = tap
    joins.add(tap)
    ducts.update(connect(tap, ducts, available))
initial = frozenset(ducts)
ducts = loop(initial, available, neighbors, flood)

free=void-set(gear)
for k,m in M.items():
    assert tuple(m['center']) in free
    assert m['flow'] in free
    assert all(any(n in free for n in neighbors(o['pos'])) for o in nodes[k]),k
for k,p in outer.items():
    assert any(q in air[k] and q in free for q in neighbors(p)),k
assert flood((0,0,0),free)==free
for k,m in M.items():
    path=connect((0,0,0),{tuple(m['center'])},free)
    m['walk']=[a for a,_ in it.groupby(owner[p] for p in path)]
    assert m['walk'][-1]==k
# Calcul du graphe pneumatique avec toutes les portes intérieures fermées.
sealed=void-{d[3] for d in doors}
zones=[]
while sealed:
    comp=flood(min(sealed),sealed)
    assert sum(1 for m in M.values() if m['vent'] in comp)==1
    assert not any(n not in owner for p in comp for n in neighbors(p))
    zones.append(len(comp));sealed-=comp
assert len(zones)==len(M)
assert len(set(outer.values()))==len(outer) and len(joins-ducts)==0
if __name__=='__main__':
    print(len(M),'zones',len(free),'cellules libres',len(ducts),'jonctions',len(doors),'portes',len(gear),'equipements')
    for k,m in M.items():print(k,xyz(m['vent']),xyz(m['tap']),' '.join(m['walk']))

