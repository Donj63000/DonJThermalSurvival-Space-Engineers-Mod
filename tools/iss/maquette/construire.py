"""Production hors ligne de la vue 3D, à partir de la révision déjà contrôlée."""
import argparse
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
DOCS = HERE.parents[2] / 'docs' / 'ISS'
SOURCE = DOCS / 'R04' / 'ISS-coordonnees.json'
PAGE = DOCS / 'ISS-maquette-R04.html'


def lire(nom):
    return (HERE / nom).read_text(encoding='utf-8-sig')


def modele():
    source = json.loads(SOURCE.read_text(encoding='utf-8-sig'))
    if source['revision'] != 'R04':
        raise ValueError('Révision de station inattendue')
    ext = source['extensions']
    data = {k:source[k] for k in ('modules','equipements','vitres','jonctions','issues',
                                  'connecteurs','panneaux','exterieur','bras')}
    for k in ('hangars','cameras','conduites'):
        data[k] = ext[k]
    data['acceleration'] = ext['calcul']['acceleration_ions']
    data['zones'] = source['survie']['zones']
    data['pieces'] = [{k:bloc[k] for k in ('nom','ref','bloc','lo','hi','categorie','sens','tap')}
                      for bloc in ext['capsule']['pieces']]
    return data


def assembler(data):
    texte = json.dumps(data,ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c')
    scene = lire('scene.html').replace('/*DONNEES*/',texte)
    for cle,nom in [('MOTEUR','moteur.js'),('MODELE','geometrie.js'),('INTERACTIONS','pilotage.js')]:
        scene = scene.replace('// '+cle,lire(nom))
    assert len(scene.encode('utf-8'))<1000000
    return scene


def construire(affichage=None):
    scene = assembler(modele())
    PAGE.write_text(lire('page.html').replace('<!--MAQUETTE-->',scene),encoding='utf-8')
    if affichage:
        cible = Path(affichage) / 'iss-maquette-r04.html'
        cible.write_text(scene,encoding='utf-8')
        assert cible.read_text(encoding='utf-8') == scene
    print(PAGE.name, PAGE.stat().st_size, 'octets')


if __name__ == '__main__':
    args=argparse.ArgumentParser()
    args.add_argument('--affichage',type=Path)
    construire(args.parse_args().affichage)
