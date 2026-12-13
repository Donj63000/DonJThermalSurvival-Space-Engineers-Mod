"""Contrôles du plan, sans charger le jeu ni lire de sauvegarde."""
from pathlib import Path
import json
from zipfile import ZipFile
from collections import Counter
import csv
import hashlib
from airflow import two_routes
from redundancy import cuts, loop
from layout import *
from pypdf import PdfReader

def network():
    # Je compare la révision aux données réellement conservées en R01.
    base = OUT.parent/'ISS-dossier.zip'
    assert hashlib.sha256(base.read_bytes()).hexdigest() == 'c920bbc1a458c8ee73d19a428738f876d10a666bf5b0bb015f012874eb6c02eb'
    with ZipFile(base) as z:
        old=json.loads(z.read('ISS-coordonnees.json'))
        assert not z.testzip()
    assert {tuple(row) for row in old['jonctions']} == base_ducts
    for k,m in M.items():
        for key in ('lo','hi','entry','tap','vent','walk','flow'):
            assert json.loads(json.dumps(m.get(key))) == old['modules'][k].get(key)
    assert len(base_ducts)==248 and len(ducts)==483
    assert len(cuts(base_ducts,neighbors))==226
    assert not cuts(ducts,neighbors)
    assert not ducts - available and not joins - ducts
    assert all(tap in ducts for group in support['bancs'].values() for tap in group)
    assert len(support['raccords'])==47
    # Simulation indépendante du calcul de Tarjan, pour chaque disparition de jonction.
    for p in ducts:
        left=ducts-{p}
        assert flood(min(left),left)==left,p
    for row in support['raccords']:
        assert row['jonction'] in ducts and row['pos'] in set(neighbors(row['jonction']))
    for k,m in M.items():
        assert m['flow'] in free and m['flow']==add(m['vent'],tuple(a-b for a,b in zip(m['vent'],m['tap'])))
        paths=support['zones'][k]['trajets']
        assert set(paths['A']) & set(paths['B'])=={m['tap']}
        for b,path in paths.items():
            assert path[0] in support['bancs'][b] and path[-1]==m['tap']
            assert len(set(path))==len(path) and set(path)<=ducts
            assert all(q in set(neighbors(p)) for p,q in zip(path,path[1:]))
        for obj in nodes[k]:
            if obj['size'][2]==2:
                assert shift(obj['pos'],2,2) in free
                assert obj['tap']==shift(obj['pos'],2,-1)
    assert len(free)==1024 and len(owner)==4025
    assert sum(z['cellules'] for z in support['zones'].values())==1003
    assert sum(z['oxygene_L'] for z in support['zones'].values())==15671.875
    assert sum(z['oxygene_L'] for z in support['zones'].values() if z['sas'])==2828.125
    for s,t,cut,p,d in doors:
        accessible=flood((0,0,0),free-{p})
        assert all((tuple(m['center']) in accessible)==(t not in m['walk']) for m in M.values())
    for k,p in outer.items():
        assert shift(p,0,-1 if k=='I' else 1) not in set(owner)|set(ext)
        assert shift(p,0,1 if k=='I' else -1) in free
    for k,p,s in ports:
        assert all(shift(p,'XYZ'.index(s[1]),i*(1 if s[0]=='+' else -1)) not in owner.keys()|ext.keys() for i in range(1,13))
    # Un simple embranchement obligatoire en forme de T ne passe pas le contrôle.
    a,b,p,q=(0,0,0),(2,0,0),(1,0,0),(1,1,0)
    fork={a,b,p,q}
    assert cuts(fork,neighbors)=={p}
    for fail in (lambda:two_routes(fork,neighbors,{'A':[a],'B':[b]},q),
                 lambda:loop(fork,fork,neighbors,flood),
                 lambda:cuts(fork-{p},neighbors)):
        try:
            fail()
        except ValueError:
            continue
        raise AssertionError('Une coupure sans contournement doit être refusée.')
    print('R01 intacte. 483 pannes unitaires, 44 tracés, 47 raccords, 21 portes, 7 sas, 8 amarrages et 3 cas impossibles vérifiés.')

if __name__ == '__main__':
    network()

