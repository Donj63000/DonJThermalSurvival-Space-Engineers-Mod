"""Je regroupe les plans vérifiés et les données de construction, sans fichier de jeu."""
from pathlib import Path
import csv
import json
from zipfile import ZipFile, ZIP_DEFLATED
from PIL import Image
from pypdf import PdfReader

OUT = Path(__file__).resolve().parents[2] / 'docs' / 'ISS' / 'R02'
FILES = ['ISS-plan-A3.pdf', 'ISS-atlas.html', 'ISS-guide.md', 'ISS-apercu.png',
         'ISS-reseau.png', 'ISS-coordonnees.json', 'ISS-implantation.csv',
         'ISS-modules.csv', 'ISS-conduites.csv', 'ISS-raccords.csv', 'ISS-circuits.csv']


def read_rows(name):
    with (OUT/name).open(encoding='utf-8-sig', newline='') as f:
        rows = list(csv.reader(f, delimiter=';'))
    assert all(len(row) == len(rows[0]) for row in rows)
    return rows[1:]


def verify():
    raw = (OUT/'ISS-atlas.html').read_text(encoding='utf-8')
    data = json.loads((OUT/'ISS-coordonnees.json').read_text(encoding='utf-8'))
    assert data['revision'] == 'R02'
    payload = json.loads(raw.split('const data=', 1)[1].split(',M=data.modules', 1)[0])
    for key in data.keys() & payload.keys():
        assert data[key] == payload[key], key
    assert 'survie' in payload
    net = data['survie']
    assert len(net['zones']) == len(read_rows('ISS-modules.csv')) == 22
    assert len(read_rows('ISS-raccords.csv')) == len(net['raccords']) == 47
    pipes = read_rows('ISS-conduites.csv')
    assert len(pipes) == len(data['jonctions']) == 483
    assert [list(map(int, row[1:4])) for row in pipes] == data['jonctions']
    routes = read_rows('ISS-circuits.csv')
    assert len(routes) == sum(len(r) for z in net['zones'].values() for r in z['trajets'].values())
    for k,b,i,x,y,z,owner,why in routes:
        assert net['zones'][k]['trajets'][b][int(i)] == list(map(int,(x,y,z)))
    units = read_rows('ISS-implantation.csv')
    assert sum(r[1]=='Jonction étanche' for r in units) == 483
    assert sum(r[1]=='Panneau solaire' for r in units) == 506
    assert sum(r[1]=='Évent' for r in units) == 22
    assert sum(r[1].startswith('Lit ') for r in units) == 7
    pdf = PdfReader(str(OUT/'ISS-plan-A3.pdf'))
    assert len(pdf.pages) == len(pdf.outline) == 14
    pages = [p.extract_text() for p in pdf.pages]
    assert all('R02' in p and '�' not in p for p in pages)
    assert all(abs(float(p.mediabox.width)-1190.55)<.2 for p in pdf.pages)
    assert sum(len(p.get('/Annots', [])) for p in pdf.pages) == 28
    assert '483 jonctions' in pages[6] and '4 830 PCU' in pages[7]
    assert '15 671,9' in pages[11] and '70 %' in pages[13]
    for m in data['modules'].values():
        assert m['name'] in pages[11]
        for field in ('vent','tap','flow'):
            assert '('+' / '.join(map(str,m[field]))+')' in pages[11]
    for file,w in [('ISS-apercu.png',1680), ('ISS-reseau.png',1440)]:
        with Image.open(OUT/file) as im:
            assert im.width == w
            im.verify()
    print('14 planches A3, 28 liens, 22 fiches, 5 CSV, atlas et JSON concordants.')


def package():
    verify()
    path = OUT.parent / 'ISS-R02.zip'
    with ZipFile(path,'w',compression=ZIP_DEFLATED,compresslevel=8) as z:
        for name in FILES:
            z.write(OUT/name,name)
    with ZipFile(path) as z:
        assert z.testzip() is None and z.namelist()==FILES
        for name in FILES:
            assert z.read(name)==(OUT/name).read_bytes()
    print('Archive R02 vérifiée octet par octet,', len(FILES), 'fichiers.')


if __name__ == '__main__':
    package()
