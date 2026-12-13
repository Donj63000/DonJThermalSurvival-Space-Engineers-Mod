"""Assemblage R03, sans régénérer les données historiques ni ouvrir le jeu."""
import csv
import json
import shutil
import subprocess
from functools import partial
from zipfile import ZipFile, ZIP_DEFLATED

from station_r03 import BASE, HERE, DOCS, OUT, R, M, project, station
from cameras_r03 import cameras, PAGES
from capsule_r03 import design
from mission_r03 import budget, CHECKS, ALERTS


def model():
    g,bays,pipes=station()
    cams=cameras(g,bays)
    ship=design()
    addon=dict(hangars=bays, cameras=cams, pages=PAGES, conduites=sorted(pipes),
               capsule=ship, calcul=budget(ship), procedures=CHECKS, alertes=ALERTS,
               postes=[dict(nom='Cupola',pos=(-8,0,-5)),dict(nom='Zvezda',pos=(-1,-26,0))])
    return addon


def cells(p):
    return ' '.join(map(str,p)) if p else ''


def export_table(folder, title, cols, rows):
    with (folder/f'ISS-{title}.csv').open('w',encoding='utf-8-sig',newline='') as f:
        writer=csv.writer(f,delimiter=';')
        writer.writerow(cols)
        writer.writerows(rows)


def save(d, folder=OUT, revision='R03'):
    table = partial(export_table,folder)
    folder.mkdir(exist_ok=True,parents=True)
    # Le socle est indépendant des modifications de projection. Les ajouts ont leur propre clé.
    payload={**R,'revision':revision,'extensions':d}
    (folder/'ISS-coordonnees.json').write_text(json.dumps(payload,ensure_ascii=False,indent=2),encoding='utf-8')
    for fn in BASE.glob('*.csv'):
        shutil.copyfile(fn,folder/('R02-'+fn.name))
    rows=[[c['nom'],'ISS','Cupola et Zvezda',c['page'],c['touche'],c['groupe'],
           *c['pos'],c['sens'],cells(c['support']),cells(c['cible']),c['angle_deg'],c['mission']]
          for c in d['cameras']]
    for bay in d['hangars']:
        for i,cam in enumerate((v for v in d['capsule']['pieces'] if v['categorie']=='Caméra'),1):
            ident=bay['vaisseau']
            rows.append([ident+' '+cam['nom']+' | '+cam['sens'],ident,'Pilotage',2,i,'Capsule',
                         *cam['lo'],cam['sens'],'Dossier de la capsule','','','Vue locale de la capsule'])
    table('cameras',['Nom terminal','Grille','Poste','Barre','Touche','Groupe','X ou i','Y ou j',
                     'Z ou k','Axe','Support XYZ','Repère XYZ','Écart angulaire degrés','Usage'],rows)
    rows=[]
    for b in d['hangars']:
        key=b['id']
        rows.append([key,b['vaisseau'],'Enveloppe',*b['lo'],*b['hi'],b['direction'],b['parent']])
        for title,pos in [('Porte module',b['porte']),('Porte baie',b['entree']),
                          ('Connecteur',b['connecteur']),('Dos prise',b['dos']),*b['equipement']]:
            rows.append([key,b['vaisseau'],title,*pos,*pos,b['direction'],''])
        for p in b['portail']:
            z=p[2]+(2 if p[2]<0 else -2)
            rows.append([key,b['vaisseau'],'Portail',*p[:2],min(p[2],z),*p[:2],max(p[2],z),
                         '+Z' if p[2]<0 else '-Z','Ouverture par paire'])
        for e in b['air']:
            rows.append([key,b['vaisseau'],'Évent',*e['vent'],*e['vent'],'-Z',cells(e['tap'])])
    for p in d['conduites']:
        rows.append([revision,'','Jonction additionnelle',*p,*p,'','LargeBlockConveyor'])
    table('hangars',['Baie','Vaisseau','Objet','X min','Y min','Z min','X max','Y max','Z max','Sens','Note'],rows)
    table('liaisons-hangars',['Baie','Bouche','Banc','Pas','X','Y','Z'],
          [[b['id'],i,bank,j,*p] for b in d['hangars'] for i,e in enumerate(b['air'],1)
           for bank,path in e['trajets'].items() for j,p in enumerate(path)])
    with_axes = revision != 'R03'
    table('capsule',['Repère','Désignation','Fonction','Bloc','i min','j min','k min','i max','j max','k max',
                     'Sens','Raccord i j k']+(['Axes locaux X Y Z'] if with_axes else []),
          [[e['ref'],e['nom'],e['categorie'],e['bloc'],*e['lo'],*e['hi'],e['sens'],cells(e['tap'])]
           + ([e['axes']] if with_axes else [])
           for e in d['capsule']['pieces']])
    table('masses',['Bloc','Nombre par capsule','Nombre pour trois','Masse unitaire kg','PCU unité',
                    'Masse par capsule kg','PCU par capsule'],
          [[k,n,n*3,kg,pcu,round(n*kg,2),n*pcu] for k,(n,kg,pcu) in d['capsule']['nomenclature'].items()])
    table('consignes',['Phase','Fonction','Lieu ou seuil','Consigne'],
          d['procedures']+[['Alerte '+a,b,c,t] for a,b,c,t in d['alertes']])
    shutil.copyfile(HERE/f'guide_{revision.lower()}.md',folder/'ISS-guide.md')


def atlas(d, folder=OUT, revision='R03', start=8):
    # J’utilise l’atlas R02 déjà livré, y compris ses routes et son mobilier.
    raw=(BASE/'ISS-atlas.html').read_text(encoding='utf-8')
    def replace(src,a,b):
        if src.count(a)!=1:
            raise RuntimeError('Gabarit R02 inattendu '+a)
        return src.replace(a,b)
    raw=replace(raw,'Plan R02','Plan '+revision)
    raw=replace(raw,'<b>22</b> zones','<b>22</b> zones + <b>3</b> hangars')
    raw=replace(raw,"['Réseau de survie','VENTILATION','',null]",
                    "['Réseau de survie','VENTILATION','',null],['Caméras','EXTÉRIEUR','',null],['Capsules','RETOUR','',null]")
    raw=replace(raw,'<div id="stage">','<div id="rTools" hidden></div><div id="stage">')
    raw=replace(raw,'<div id="key"></div>','<div id="key"></div><div id="rInfo" hidden></div>')
    raw=replace(raw,'<aside class="panel">','<aside id="rPanel" class="panel" hidden></aside><aside id="base" class="panel">')
    raw=replace(raw,'Sources détaillées sur les planches 10 et 14 du dossier imprimable.',
                f'Sources sur la planche 08 de la {revision} et les planches 10 et 14 du socle R02. Les fonctions de secours sont des objectifs de conception.')
    raw=replace(raw,'if(all){\n  for(let u of data.exterieur){',"""if(all){
  for(const h of rescue.hangars){
   block(h.lo.map(v=>v-.5),h.hi.map(v=>v+.5),'#d58048',true);
  }
  for(const c of rescue.cameras.filter(o=>!o.interieur))block(c.pos.map(v=>v-.32),c.pos.map(v=>v+.32),'#7aead4');
  for(let u of data.exterieur){""")
    raw=replace(raw,"$('fig').innerHTML=view===7?","if(rescueView())return;\n $('fig').innerHTML=view===7?")
    raw=replace(raw,'</style>',(HERE/'rescue_r03.css').read_text(encoding='utf-8-sig')+'\n</style>')
    script=(HERE/'rescue_r03.js').read_text(encoding='utf-8-sig')
    if revision != 'R03':
        script += '\n'+(HERE/f'rescue_{revision.lower()}.js').read_text(encoding='utf-8-sig')
    script='const rescue='+json.dumps(d,ensure_ascii=False,separators=(',',':'))+';\n'+script
    raw=replace(raw,'\ndraw();\n</script>', '\n'+script+f'\nview={start};draw();\n</script>')
    (folder/'ISS-atlas.html').write_text(raw,encoding='utf-8')


def package(folder=OUT, revision='R03'):
    package_path=DOCS/f'ISS-{revision}.zip'
    members=sorted(p for p in folder.iterdir() if p.is_file() and (p.name.startswith(('ISS-','R02-ISS-'))))
    with ZipFile(package_path,'w',compression=ZIP_DEFLATED,compresslevel=8) as z:
        for path in members:
            z.write(path,path.name)
    with ZipFile(package_path) as z:
        assert not z.testzip()
        assert all(z.read(path.name)==path.read_bytes() for path in members)
    print(f'Archive {revision} contrôlée',len(members),'fichiers')


if __name__=='__main__':
    from annex_r03 import pdf
    from test_r03 import verify
    d=model()
    save(d)
    atlas(d)
    pdf(d)
    for page,name in [(1,'ISS-apercu'),(5,'ISS-coupe-capsule')]:
        subprocess.run(['pdftoppm','-singlefile','-f',str(page),'-l',str(page),'-scale-to','1560',
                        '-png',str(OUT/'ISS-plan-A3.pdf'),str(OUT/name)],check=True)
    verify(d)
    package()
