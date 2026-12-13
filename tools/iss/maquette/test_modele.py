"""Contrôles du modèle publié et de sa correspondance avec les données R04."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import construire


class Maquette(unittest.TestCase):
    def setUp(self):
        self.data = construire.modele()

    def test_integration(self):
        scene = construire.assembler(self.data)
        self.assertIn(scene,construire.PAGE.read_text(encoding='utf-8'))
        self.assertNotIn('/*DONNEES*/',scene)
        self.assertNotIn('http://',scene)
        self.assertNotIn('https://',scene)
        self.assertNotIn('fetch(',scene)
        self.assertNotIn(chr(92)+'"',scene)
        self.assertNotIn(chr(92)+'n',scene)
        self.assertLess(len(scene.encode('utf-8')),1_000_000)

    def test_plan(self):
        data = self.data
        self.assertEqual(len(data['modules']),22)
        self.assertEqual(set(data['zones']),set(data['modules']))
        self.assertEqual(len(data['panneaux']),506)
        self.assertEqual(len(data['cameras']),54)
        self.assertEqual(len(set(p['ref'] for p in data['pieces'])),1313)
        self.assertEqual(sum(p['categorie']=='Conduite' for p in data['pieces']),194)
        nodes = set(map(tuple,data['jonctions']+data['conduites']))
        self.assertEqual(len(nodes),555)
        mouths = list(data['zones'].values())+[a for b in data['hangars'] for a in b['air']]
        self.assertEqual(len(mouths),28)
        for vent in mouths:
            for bank in ('A','B'):
                self.assertTrue(set(map(tuple,vent['trajets'][bank]))<=nodes)

    def test_trajectoires(self):
        data = self.data
        self.assertEqual([b['parent'] for b in data['hangars']],['C','L','W'])
        self.assertEqual(data['acceleration'],.384)
        pilote = next(p for p in data['pieces'] if p['nom']=='Pilotage')
        i = (pilote['lo'][0]+pilote['hi'][0])/2
        for b in data['hangars']:
            self.assertEqual(b['marche'][0],[0,0,0])
            self.assertTrue(all(sum(abs(x-y) for x,y in zip(p,q))==1
                                for p,q in zip(b['marche'],b['marche'][1:])))
            def distance(x):
                return b['signe']*(x-b['axe'][0])*2.5
            x0 = b['porte'][0]+b['signe']*(2.6+i/5)
            self.assertEqual(distance(x0),-10)
            self.assertEqual(distance(b['gps'][0]),185)
            self.assertGreater(distance(b['gps'][0])-(i+.5)*.5,distance(b['sortie'][0]))

    def test_refus_ancienne_revision(self):
        with tempfile.TemporaryDirectory() as dossier:
            source = Path(dossier)/'ancien.json'
            source.write_text(json.dumps(dict(revision='R03')),encoding='utf-8')
            with patch.object(construire,'SOURCE',source):
                with self.assertRaises(ValueError):
                    construire.modele()


if __name__=='__main__':
    unittest.main()
