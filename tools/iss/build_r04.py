"""Assemblage R04. Les versions antérieures sont ouvertes en lecture seule."""
import subprocess

from build_r03 import save, export_table, atlas, package
from station_r03 import R, M, DOCS, box, project, station, join
from cameras_r03 import cameras, PAGES
from capsule_r04 import capsule
from mission_r04 import budget, CHECKS, ALERTS

OUT = DOCS/'R04'
EMPLACEMENTS = [
    ('C','Aurore',(10,18,0),1),
    ('L','Boréale',(-9,7,0),-1),
    ('W','Solstice',(2,-24,0),1),
]


def walkable():
    free = set()
    for k,m in M.items():
        free.update(box([x+1 for x in m['lo']],[x-1 for x in m['hi']]))
        free.update(map(tuple,m['doors']))
        for item in R['equipements'][k]:
            hi = [a+n-1 for a,n in zip(item['pos'],item['size'])]
            free.difference_update(box(item['pos'],hi))
    return free


def model():
    grid,bays,pipes = station(EMPLACEMENTS)
    cams = cameras(grid,bays,x_manutention=-23)
    free = walkable()
    for b in bays:
        # Ces trois cotes ont des usages distincts. La dernière vise le poste pilote.
        b['gps'] = project(b,84,0,.2)
        b['marche'] = join((0,0,0),{project(b,-1,0,0)},free) + [
            b['porte'],b['entree'],project(b,2,0,0)]
    ship = capsule()
    return dict(hangars=bays,cameras=cams,pages=PAGES,conduites=sorted(pipes),
                capsule=ship,calcul=budget(ship),procedures=CHECKS,alertes=ALERTS,
                postes=[dict(nom='Cupola',pos=(-8,0,-5)),dict(nom='Zvezda',pos=(-1,-26,0))])


def export(d):
    save(d,OUT,'R04')
    export_table(OUT,'evacuation',['Baie','Vaisseau','Usage','Pas','X','Y','Z'],
        [[b['id'],b['vaisseau'],label,i,*p] for b in d['hangars']
         for label,path in [('Accès',b['marche']),('Portail',[b['axe']]),
                            ('Poupe à 170 m',[b['sortie']]),('Pilote à 185 m',[b['gps']])]
         for i,p in enumerate(path)])
    export_table(OUT,'descente',['Départ m','Arrivée m','Entrée m/s','Sortie m/s','Durée s','Freinage m/s²'],
        [[r[key] for key in ('debut_m','fin_m','entree_m_s','sortie_m_s','secondes','freinage')]
          for r in d['calcul']['profil']])
    atlas(d,OUT,'R04',start=9)


if __name__=='__main__':
    from annex_r04 import pdf
    from test_r04 import verify
    d = model()
    export(d)
    pdf(d)
    for page,name in [(1,'ISS-apercu'),(5,'ISS-coupe-capsule'),(9,'ISS-evacuation')]:
        subprocess.run(['pdftoppm','-singlefile','-f',str(page),'-l',str(page),'-scale-to','1560',
                        '-png',str(OUT/'ISS-plan-A3.pdf'),str(OUT/name)],check=True)
    verify(d)
    package(OUT,'R04')
