"""Champ natif sans zoom. Je contrôle par échantillonnage les rayons vers les repères."""
import math
from station_r03 import R, M, DIR, move, project

PAGES = ['Horizons','Amarrages','Sorties','Voilures','Maintenance','Évacuation']


def cells(a,b):
    # Échantillonnage fin des cellules traversées. Les centres des blocs ont des indices entiers.
    n=math.ceil(math.dist(a,b)*24)
    return {tuple(math.floor(x+(y-x)*j/n+.5) for x,y in zip(a,b)) for j in range(1,n)}-{tuple(a),tuple(b)}


def sight(c, grid):
    a,d,b=c['pos'],DIR[c['sens']],c['cible']
    u=[y-x for x,y in zip(a,b)]
    angle=math.degrees(math.acos(min(1,sum(x*y for x,y in zip(d,u))/math.dist(a,b))))
    if angle>29.9:
        raise ValueError(f"{c['id']} • hors champ {angle:.1f}°")
    hit=cells(a,b).intersection(grid)
    if hit:
        raise ValueError((c['id'],[(p,grid[p]) for p in hit]))
    return round(angle,2)


def cameras(grid, bays, x_manutention=-19):
    cams=[]
    def add(title, pos, direction, target=None, mission='Observer le secteur extérieur.', bay=None):
        pg,slot=divmod(len(cams),9)
        ident=f'CAM-{1+len(cams):02}'
        if target is None:
            target=move(pos,direction,68)
        anchor=move(pos,direction,-1)
        if pos in grid and (not bay or grid[pos]!=bay):
            raise ValueError((ident,'Emplacement pris',pos,grid[pos]))
        if anchor not in grid:
            raise ValueError((ident,'Pas de support',anchor))
        cams.append(dict(id=ident,nom=f'ISS {ident} | {title} | {direction}',secteur=title,
                         page=pg+1,touche=slot+1,groupe=PAGES[pg],pos=pos,sens=direction,
                         support=anchor,ancrage=grid[anchor],cible=target,mission=mission,interieur=bay))
        grid[pos]=ident
    for name,p,d in [
        ('Avant',(-2,27,2),'+Y'),('Arrière',(-2,-36,2),'-Y'),
        ('Bâbord',(-55,8,8),'-X'),('Tribord',(55,8,8),'+X'),
        ('Zénith',(-4,8,10),'+Z'),('Nadir',(-2,-23,-23),'-Z'),
        ('Horizon Cupola',(-7,-1,-7),'-Z'),
        ('Horizon Kibō',(-28,18,0),'-X'),('Horizon Columbus',(8,21,0),'+Y')]:
        add(name,p,d,mission='Champ lointain, axe dégagé sur 170 m.')
    for j,((k,p,d),offset) in enumerate(zip(R['connecteurs'],[
            (1,0,1),(-1,1,0),(-1,1,0),(1,1,0),(-1,-1,0),(1,0,-1),(1,1,0),(1,1,0)]),1):
        add('A'+str(j)+' '+M[k]['name'].split(' •')[0],move(p,offset),d,move(p,d,7),
            'Alignement de la zone d’approche à 17,5 m de la prise A'+str(j)+'.')
    add('EF transfert',(-24,17,1),'+Z',mission='Veille au-dessus de la palette japonaise.')
    for k,offset in zip('FZROJIS',[(0,1,1),(0,1,1),(0,1,-1),(0,-1,1),(0,-1,1),(0,1,1),(0,1,1)]):
        p=R['issues'][k]
        d='-X' if k=='I' else '+X'
        add('Sas '+M[k]['name'].split(' •')[0],move(move(p,d),offset),d,move(p,d,7),
            'Repère à 17,5 m du sas. Contrôler aussi le seuil avant ouverture.')
    add('Kibō manutention',(x_manutention,13,0),'-Y',(x_manutention,-8,0),'Contrôle du couloir à l’arrière de la palette EF.')
    add('Survol Z1',(-2,0,7),'+Z',mission='Dégagement vertical au-dessus de Unity.')
    for side,sign in [('P',-1),('S',1)]:
        for index,x in [('4',36),('6',52)]:
            for d,tag,y,t in [('+Y','avant',10,35),('-Y','arrière',6,-20)]:
                add(side+index+' '+tag,(sign*x,y,9),d,(sign*(x+1),t,8.6),
                    'Contrôler la ligne des panneaux et le mât, au-dessus du plan solaire.')
    add('Ailes Zvezda',(-3,-34,1),'-X',(-15,-31,.6),'Inspection du flanc bâbord de Zvezda.')
    for side,s in [('P',-1),('S',1)]:
        for i,x in enumerate((10,15,20),1):
            add(f'Radiateur {side}{i}',(s*x,6,9),'-Y',(s*x,-2,8.6),
                'Surveillance du départ de la rangée de radiateurs.')
    add('Ailes Nauka',(3,-23,-11),'+X',(12,-23,-11.4),'Générateurs photovoltaïques de Nauka.')
    add('ERA extérieur',(7,-19,-8),'+X',mission='Veille latérale au repos du bras européen.')
    add('Transporteur',(-1,8,10),'+Z',mission='Axe supérieur côté transporteur MBS.')
    for b in bays:
        tag,d=b['id'],b['direction']
        def at(t,u,v):
            return project(b,t,u,v)
        add(tag+' embarquement',at(2,0,1),d,at(2.55,0,.7),
            'Contrôle rapproché de la poupe, côté accès. Vérifier aussi la cabine au terminal.',tag)
        add(tag+' sortie',at(11,3,0),d,at(21,0,.4),'Surveillance du couloir à 27,5 m du portail.')
        add(tag+' dégagement',at(11,-3,2),d,at(37,0,.4),'Vérification de la séparation à 67,5 m du portail.')
    # Une caméra intérieure vise la capsule de sa propre baie. Je retire le volume d’air de
    # la grille d’obstacles, tout en conservant les murs, les autres caméras et les portes.
    visible=grid.copy()
    for b in bays:
        for t in range(2,10):
            for u in range(-2,3):
                for v in range(-1,3):
                    p=project(b,t,u,v)
                    if visible.get(p)==b['id']:
                        visible.pop(p)
    for c in cams:
        c['angle_deg']=sight(c,visible)
    return cams
