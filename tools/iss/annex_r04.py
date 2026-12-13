"""Planches A3 de correction, calculs et tracés tirés du même modèle que l’atlas."""
from io import BytesIO
from pypdf import PdfReader, PdfWriter
from reportlab.pdfgen import canvas

import draw as pen
from draw import (box2,ln,dot,txt,wrap,sect,bullets,gridbox,View,W,H,
                  ink,teal,steel,pale,white,orange,night,lime,grid)
from annex_r03 import cover,catalog,hangars,pod,references,header,foot,xyz
from build_r04 import OUT
from station_r03 import BASE,R,M


def num(x):
    return f'{x:,}'.replace(',',' ').replace('.',',')


def resources(d):
    z,s = d['calcul'],d['capsule']
    header(6,'Bilan par capsule','24 heures de survie, vol compris',
           'Quatre personnes à bord. Charge maximale de 75 t. Vérifier séparément chaque réservoir et batterie à 90 % minimum. Aucun apport solaire ou ravitaillement en route.')
    for i,(name,used,total,unit) in enumerate([
        ('Oxygène',z['O2_budget_L'],z['O2_depart_L'],'L'),
        ('Hydrogène',z['H2_budget_L'],z['H2_depart_L'],'L'),
        ('Électricité',z['consommation_kWh'],z['batterie_depart_kWh'],'kWh')]):
        x=42+i*375
        box2(x,126,356,135,ink,r=6)
        txt(x+16,152,name,14,lime,'b')
        txt(x+16,185,f'{num(used)} / {num(total)} {unit}',20,white,'b')
        box2(x+16,199,322,10,'#436275',r=3)
        box2(x+16,199,322*used/total,10,orange,r=3)
        txt(x+16,233,f'Reste calculé    + {num(total-used)} {unit}',11.6,white,'mb')
    sect(42,305,'Habitat et chargement',529)
    sect(610,305,'Masse et retour au sol',535)
    bullets(42,343,[
        ('Air du cockpit et des volumes pressurisés','4 × 86 400 s × 0,063 L/s donnent 21 772,8 L. Ajouter 60 L pour le cockpit, 93,5 L pour le sas et la cabine, puis 250 L pour vingt cycles de sas. Réserve de calcul de 25 % incluse.'),
        ('Alimentation à consommation rapide','Embarquer 240 portions de lasagnes, soit 360 kg et 300 L. Compter une jauge toutes les 45 min et 60 % utiles par portion. Arrondir par personne à 54 portions, soit 216 pour quatre. Il en reste 24.'),
        ('Six batteries et quatre propulseurs ioniques','118 kW continus pendant 24 h donnent 2 832 kWh. Ajouter 400 kWh pour les générateurs, 185 pour le kit, 200 pour quatre ions pendant 15 min et 250 pour les pointes et les commandes.'),
        ('Réserve à bord','Deux panneaux de 40 kW exclus du calcul. Embarquer 1 t de glace, huit bouteilles pleines de chaque gaz et vingt toiles. Charger les dix trappes séparément. Tester la distribution depuis le casier.'),
        ('Charger les trois véhicules depuis le vide','Pour stocker 18 MWh à 80 % de rendement, fournir 22,5 MWh. Compter 3 millions de litres de H₂ et 300 000 L d’O₂ pour les pleins. Prévoir 180 t de glace en production séparée, hors stocks de vol.')],524,87)
    bullets(610,343,[
        ('Masse nue de '+num(s['masse_nue'])+' kg par véhicule',
         'La limite de calcul laisse '+num(z['marge_kg'])+' kg pour le chargement, l’équipage et les finitions. Peser chaque capsule prête au vol. Masse calculée à partir des composants du jeu.'),
        ('Portance motorisée','Quatre moteurs de 480 kN donnent 1,92 MN contre 735,75 kN de poids à 1 g. Rapport de 2,61 à pleine puissance ou 1,96 avec un moteur en moins à assiette horizontale.'),
        ('Budget de propulsion','Retenir 1 220 N·s/L. Les 900 s à 1 g couvrent le profil détaillé en planche 10. Ajouter 650 m/s cumulés de manœuvres, freinages et corrections. Aucune économie liée aux parachutes.'),
        ('Consommation majorée','75 000 × (900 × 9,81 + 650) × 1,15 ÷ 1 220 donne '+num(z['H2_budget_L'])+' L arrondis au litre supérieur. Conserver 200 000 L en réserve à l’arrivée. Toute attente supplémentaire exige un nouveau bilan.'),
        ('Domaine prévu','Au plus 500 km de trajet total, dont 455 km en espace libre et 45 km en gravité dans le scénario de référence. Observer le terrain et préparer un repli avant le dernier freinage.')],530,87)
    foot('Les barres comparent la dépense de calcul au stock minimal au départ. Les besoins réels à pleine charge seront mesurés sur prototype.')


def flight(d):
    header(7,'Navigation manuelle et assistance','Du sas à la surface',
           'Départ hors gravité naturelle. Arrivée sur une planète respirable, de température compatible, avec atmosphère et gravité de 1 g au plus.')
    box2(42,126,1105,98,ink,r=6)
    points=[('BAIE','1 m/s au portail'),('FREINAGE','45 m libres à 5 m/s'),
            ('DÉGAGEMENT','185 m au poste pilote'),('CROISIÈRE','90 m/s sur inertie'),('CONTACT','1 m/s visé')]
    ln(90,158,1098,158,'#467388',2)
    for i,(label,note) in enumerate(points):
        x=152+i*221
        dot(x,158,14,lime)
        txt(x,162,'0'+str(i+1),11.8,night,'mb','c')
        txt(x,190,label,11,orange,'mb','c')
        txt(x,208,note,11.8,white,'b','c')
    sect(42,260,'Préparation à bord de l’ISS',530)
    sect(608,260,'Sortie et navigation du pilote',536)
    bullets(42,295,[
        ('01    Choisir la destination','Vérifier la planète habitable la plus proche, les GPS de dégagement, d’approche, de terrain principal et de repli. Trajet total de 500 km au plus, détours compris.'),
        ('02    Embarquer par la baie pressurisée','Conserver le casque fermé durant le passage. Fermer la porte extérieure de la capsule, pressuriser son sas, puis ouvrir sa porte intérieure. Répéter par petits groupes. Quatre personnes au plus.'),
        ('03    Isoler le hangar','Confirmer les quatre fermetures, la cabine à 100 % et les réserves. Tester la commande du portail depuis le cockpit raccordé. Si la liaison ne fonctionne pas, garder un opérateur à bord ou changer de baie.'),
        ('04    Récupérer l’air','À 0 % sur les deux évents, ouvrir les dix portes du portail. Vérifier chaque élément, les trois caméras et le seuil. Si un état manque, rester connecté. Ne jamais valider le cycle sur minuterie.'),
        ('05    Détacher','Batteries Auto, gaz en distribution, poussée et amortisseurs coupés. Libérer uniquement le connecteur local. Laisser le portail ouvert, portes vers la station condamnées pour le dernier départ.')],524,89)
    bullets(608,295,[
        ('06    Pouvoir s’arrêter','Activer les deux ions de sortie et les deux freins. Essai à très faible vitesse. Dans le portail, limiter à 1 m/s. Une fois la poupe sortie, aller à 5 m/s maximum et maintenir 45 m libres devant le nez.'),
        ('07    Dégager l’axe','Contrôler le repère pilote et la poupe suivant la planche 09. Vérifier le secteur avant d’activer le H₂ et les amortisseurs. Un seul départ à la fois. Croisière sur inertie en espace dégagé.'),
        ('08    Descendre','Patins vers le sol, 80 m/s à l’entrée. Appliquer le profil de la planche 10. Avant 1 000 m, aligner la trajectoire, annuler la dérive et vérifier les dix trappes armées. Ouverture manuelle de secours.'),
        ('09    Poser la capsule','Garder la portance motorisée jusqu’au contact. Verrouiller les patins, couper les propulseurs, maintenir l’air et vérifier les conditions extérieures. Prévoir la sortie en combinaison par la poupe.'),
        ('10    Avertissements','H₂ à 35 %, O₂ à 40 % et énergie à 30 %. Le seuil H₂ peut être atteint en descente normale. Surveiller la marge dès l’approche et la réserve de 200 000 L. La radio ne couvre pas forcément le trajet.')],533,89)
    box2(42,734,1105,40,'#dcefeb',r=4)
    txt(56,758,'La sauvegarde examinée ne contient que Vénus. Aucun site respirable vérifié ni GPS terrestre n’est fourni. Le choix du refuge précède le départ.',12.2,ink,'b',limit=1070)
    foot('Séquence manuelle assistée. Consulter ISS-consignes.csv pour les alertes et la conduite à tenir en cas d’annulation.')

def evacuation(d):
    header(9,'Correction des accès','Trois chemins distincts depuis Unity',
           'La baie H02 rejoint Leonardo. La perte d’un module de transit hors Unity ne supprime plus deux départs à la fois pour les personnes rassemblées au centre.')
    box2(42,122,530,501,night,r=7)
    gridbox(54,133,505,478,16,True)
    # La projection ne représente que les itinéraires d’évacuation et les modules concernés.
    scale=7.65
    def pos(p):
        return 301+p[0]*scale,338-p[1]*scale
    def rect(o,col):
        a,b=pos(o['lo'])
        c,e=pos(o['hi'])
        box2(a-scale/2,e-scale/2,c-a+scale,b-e+scale,col,'#89aabe',r=3,sw=.7)
    colors=['#68edd1','#ffbc66','#9dbdfc']
    for k in 'UDHCTLPAW':
        rect(M[k],'#2d4d62')
    for b,col in zip(d['hangars'],colors):
        rect(b,'#224459')
        points=[pos(p) for p in b['marche']]
        for source,target in zip(points,points[1:]):
            ln(*source,*target,col,3)
        dot(*points[-1],4,col,night,.8)
        x,y=pos(b['axe'])
        sign=b['signe']
        txt(x-sign*27,y+4,b['id'],12.5,col,'mb','c')
        ln(x+sign*5,y,x+sign*53,y,col,1.8)
        for v in [-6,6]:
            ln(x+sign*53,y,x+sign*44,y+v,col,1.8)
    dot(*pos((0,0,0)),5,white,night)
    for k,x,y,align in [('U',338,346,'l'),('D',338,277,'l'),('H',260,202,'r'),
                       ('C',356,161,'c'),('T',211,346,'r'),('L',239,237,'c'),('P',339,387,'l'),
                       ('A',338,446,'l'),('W',258,553,'r')]:
        txt(x,y,M[k]['name'].split(' •')[0],11.5,white,'b',align)
    txt(71,158,'TRAJETS INTÉRIEURS   /   X, Y',10.7,lime,'mb')
    txt(70,601,'Détail des pas dans ISS-evacuation.csv',10.8,white)
    sect(598,149,'Équipage et départs',548)
    for i,b in enumerate(d['hangars']):
        y=168+i*81
        box2(598,y,548,70,pale,r=5)
        box2(598,y,7,70,colors[i],r=3)
        txt(620,y+24,b['id']+'     '+b['vaisseau']+'   /   '+b['nom'],13.6,ink,'b')
        path='   →   '.join(M[k]['name'].split(' •')[0] for k in b['trajet'][:-1])
        txt(620,y+49,path,12.4,teal,'b',limit=493)
    bullets(598,451,[
        ('Sept personnes, deux baies disponibles','Répartir quatre personnes et trois personnes, avec un pilote par cabine. Une panne de Unity ou une zone déjà isolée peut empêcher le rassemblement. Vérifier la position de chacun.'),
        ('Caméra et réseau modifiés','CAM-26 passe à X = −23, hors du nouveau hangar. Les deux évents de Leonardo H02 sont reliés aux deux bancs par les tracés de la R04. Remplacer les ajouts R03 en totalité.')],540,87)
    columns=[56,215,439,671,929]
    box2(42,640,1105,30,ink,r=4)
    for x,label in zip(columns,['HANGAR','PORTE MODULE','CENTRE PORTAIL','POUPE À 170 m','PILOTE À 185 m']):
        txt(x,660,label,11,white,'mb')
    for i,b in enumerate(d['hangars']):
        y=670+i*32
        box2(42,y,1105,32,pale if i%2==0 else white)
        for x,t in zip(columns,[b['id'],xyz(b['porte']),xyz(b['axe']),xyz(b['sortie']),xyz(b['gps'])]):
            txt(x,y+21,t,12,teal if x in (56,929) else ink,'mb')
    foot('Coordonnées locales, en grandes cellules de 2,50 m. Le pilote franchit son point et confirme la poupe au-delà des 170 m avant toute rotation.')


def landing(d):
    z=d['calcul']
    header(10,'Profil et contrôles','De la sortie du hangar au poser',
           'Toutes les distances sont mesurées le long de la trajectoire prévue. La descente représente un cas vertical à vitesse interpolée par segment, sans crédit de portance des toiles.')
    for i,(tag,value,label) in enumerate([
        ('FREINAGE IONIQUE',num(z['arret_ions_m']['5'])+' m','à 5 m/s, délai de 2 s compris'),
        ('DESCENTE TYPE',num(z['profil_s'])+' s','sur 900 s provisionnées'),
        ('MARGE EN GRAVITÉ',num(z['marge_s'])+' s','hors dépassement des 650 m/s')]):
        x=42+i*375
        box2(x,126,356,104,ink,r=5)
        txt(x+16,149,tag,11,lime,'mb')
        txt(x+16,185,value,24,white,'b')
        txt(x+16,211,label,12,white)
    sect(42,265,'Vitesses visées et durée par étape',1104)
    box2(42,282,1105,31,ink,r=4)
    columns=[56,212,354,520,694,932]
    for x,label in zip(columns,['ALTITUDE INITIALE','ALTITUDE FINALE','VITESSE INITIALE','VITESSE FINALE','DURÉE DE L’ÉTAPE','FREINAGE NET']):
        txt(x,302,label,10.8,white,'mb')
    for i,r in enumerate(z['profil']):
        y=313+i*34
        box2(42,y,1105,34,pale if i%2==0 else white)
        vals=[num(r['debut_m'])+' m',num(r['fin_m'])+' m',num(r['entree_m_s'])+' m/s',
              num(r['sortie_m_s'])+' m/s',num(round(r['secondes'],2))+' s',num(r['freinage'])+' m/s²']
        for x,t in zip(columns,vals):
            txt(x,y+22,t,12,teal if x in (212,520) else ink,'mb')
        box2(799,y+13,119*r['secondes']/525,8,teal,r=0)
    bullets(42,555,[
        ('Freinage dans le vide','Deux ions de 14,4 kN donnent 0,384 m/s² à 75 t. Avec 2 s de réaction, réserver 3,4 m à 1 m/s ou 42,6 m à 5 m/s. La paire inverse doit être disponible avant séparation.'),
        ('Approche et autonomie','Les 455 km à 90 m/s, les cinq minutes de manœuvres et la descente donnent environ 102 min de vol. Les 24 h incluent ce temps. Le profil de 45 km est à adapter au champ réel de la planète.')],518,108)
    bullets(611,555,[
        ('Trappes et trajectoire','Chacune des dix trappes reçoit une jonction sous sa prise. Vérifier les inventaires, le réglage de 1 000 m et la densité locale. Stabiliser la trajectoire avant ouverture. Le pilotage peut être limité sous voile.'),
        ('Seuil de décision','À 1 g avec trois moteurs, il reste 9,39 m/s² de freinage vertical idéal. Refaire le calcul si le site, la charge ou la vitesse d’entrée changent. La géométrie seule ne certifie pas l’atterrissage.')],520,108)
    foot('Les mesures des ports proviennent des repères locaux des blocs du jeu. Tous les seuils et les durées sont à valider en mode Survie.')


def pdf(d):
    mem=BytesIO()
    pen.cv=canvas.Canvas(mem,pagesize=(W,H))
    pen.cv.revision_iss='R04'
    pen.cv.planches_iss=10
    cover(d)
    catalog(d,0)
    catalog(d,1)
    for page in (hangars,pod,resources,flight,references,evacuation,landing):
        page(d)
    pen.cv.save()
    writer=PdfWriter()
    writer.append(PdfReader(BytesIO(mem.getvalue())),outline_item='R04 • Évacuation et observation')
    writer.append(PdfReader(str(BASE/'ISS-plan-A3.pdf')),outline_item='R02 • Géométrie de la station')
    writer.add_metadata({'/Title':'ISS habitable • R04 • Évacuation et observation','/Author':'Dossier Space Engineers'})
    with (OUT/'ISS-plan-A3.pdf').open('wb') as f:
        writer.write(f)
