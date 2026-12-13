from plans import *
for idx in range(2):
    keys=list(M)[idx*11:idx*11+11]
    header(5+idx,'05    Nomenclature des volumes    /    '+str(idx+1)+' sur 2','Implantation des modules'+(' et des laboratoires' if not idx else ' et des sas'),
    'Bornes incluses. Toutes les coordonnées sont en blocs, dans l’ordre X / Y / Z. La porte occupe la première cellule du module enfant.')
    xs=[55,245,368,445,523,605,747,886,1018]
    box2(42,128,1106,37,ink,r=3)
    for x,s in zip(xs,['VOLUME','RÉEL   m','X','Y','Z','PORTE / AXE','DÉCOUPE','ÉVENT','JONCTION']):txt(x,152,s,11,white,'mb')
    for j,k in enumerate(keys):
        m=M[k];y=165+j*47
        box2(42,y,1106,47,white if j%2==0 else '#EDF3F5')
        badge(55,y+12,k,23)
        txt(87,y+19,m['name'],12,ink,'b',limit=153)
        txt(87,y+35,m['role'],10,steel,limit=153)
        txt(245,y+27,m['real'],11.3,steel,'r',limit=113)
        for x,s in zip(xs[2:5],coord(m)):txt(x,y+27,s,12,ink,'m')
        if m['parent']:
            txt(xs[5],y+19,fmt(m['entry']),11.8,ink,'mb')
            txt(xs[5],y+35,'depuis '+m['parent']+'   '+m['normal'],10.3,teal,'mb')
            txt(xs[6],y+27,fmt(m['cut']),11.4,ink,'m')
        else:txt(xs[5],y+27,'ORIGINE',11,teal,'mb')
        for x,s in zip(xs[7:],('vent','tap')):txt(x,y+27,fmt(m[s]),11.4,ink,'m')
    ln(42,682,1148,682,grid)
    if idx==0:
        blurb(46,717,'01    Lire un volume','Destiny va de Y = 4 à Y = 13 inclus. Sa longueur est donc de 10 blocs, soit 25 m dans le jeu.',333)
        blurb(419,717,'02    Ouvrir la liaison','Retirer la cellule indiquée dans la paroi du parent. Installer la porte étanche dans le volume enfant, sur l’axe indiqué.',341)
        blurb(795,717,'03    Poser la ventilation','L’arrière de la bouche regarde la jonction. La face de soufflage donne sur une cellule intérieure libre.',345)
    else:
        blurb(46,717,'*    Quest en deux parties','Les 5,5 m concernent tout Quest. Le jeu sépare le vestiaire Q de la chambre S par une porte médiane.',333)
        blurb(419,717,'Choix de diamètre','La section de 5 × 5 est commune. Les petits volumes, en particulier Poisk et Cupola, sont volontairement surdimensionnés.',341)
        blurb(795,717,'Précision des mesures','La première cote est la longueur, ou la hauteur pour Cupola. Les adaptateurs et les formes complexes sont cotés en jeu seulement.',345,11.6)
    finish('05   /   Dimensions de référence arrondies. Les carénages et adaptateurs ne sont pas inclus de façon uniforme dans les publications. Sources 02, 05 à 11.')
header(7,'06    Vie à bord','Sept postes de repos et deux bancs de gaz','Priorité aux équipements de survie. Les rangements et postes de travail non fonctionnels peuvent être suggérés par des panneaux et des écrans.')
sect(42,143,'Section courante  /  laboratoire Destiny, Y = 8',513)
v=View(211,315,53,0,2)
for i in range(-2,3):
    for j in range(-2,3):
        p=i,8,j
        corner=abs(i)==abs(j)==2
        col='#C0D3DC' if corner else ('#31576E' if p in walls else white)
        if p in ducts:col=teal
        if p in gear:col=C['sas']
        a,b=v.xy(p);box2(a-26,b-26,52,52,col,'#C6D9E1',r=1,sw=.6)
        if corner and p not in ducts:
            ln(a-24,b-24*(1 if i*j>0 else -1),a+24,b+24*(1 if i*j>0 else -1),'#7999A8',2)
        if p in ducts:txt(a,b+5,'J',15,white,'mb','c')
        if p in gear:txt(a,b+5,'S1' if i<0 else 'V',15,white,'mb','c')
        if i==j==0:dot(a,b,10,lime);dot(a,b,5,teal)
dim(78.5,474,343.5,474,'5 bl.   /   12,5 m')
for i,(c,t) in enumerate([(ink,'Paroi pleine'),(teal,'J   Jonction étanche'),(C['sas'],'V   Évent'),(C['sas'],'S1  Kit de survie'),(lime,'Axe de passage')]):
    y=212+36*i;box2(369,y-11,13,13,c,r=3);txt(392,y,t,11.5,ink,'b')
wrap(369,405,'Trois cellules libres en largeur avant les racks. Conserver au moins une cellule de passage.',180,11.5,steel)
sect(584,143,'Implantation du mobilier prioritaire',560)
for i,(t,s) in enumerate([('Lits 1 à 4  /  Harmony','X = ±1, Y = 15 et 16, Z = 0. Accès par le centre.'),('Lits 5 et 6  /  Zvezda','X = -1, Y = -33 et -31, Z = 0. Pas de lit sur l’axe.'),('Lit 7  /  Nauka','(-1 / -23 / -14). Entrée orientée vers le puits.'),('Survie 1 et 2','(-1 / 8 / 0) et (-1 / -28 / 0), raccordés côté -X.'),('Banc A  /  Tranquility','Y = 1. O2 à X = -9 et -5, générateur à -8, H2 à -6.'),('Banc B  /  Zvezda','X = 1. O2 à Y = -33 et -27, générateur à -30, H2 à -28.')]):
    y=179+i*48
    txt(585,y,t,13,ink,'b');txt(585,y+18,s,12,steel)
wrap(585,466,'Les générateurs et les réservoirs occupent Z = -1 et 0. Réserver la jonction en Z = -2. Confirmer l’orientation des ports de chaque modèle à la pose.',547,11.6,teal,'b')
sect(42,539,'Atmosphère et ravitaillement',517)
sect(584,539,'Énergie et autonomie de conception',560)
bullets(43,575,[('22 bouches et 483 jonctions étanches','Une bouche par zone. Deux trajets pour chaque arrivée, dans les parois. Les jonctions au droit des angles restent pleines. Voir les planches 11 à 14.'),('4 réserves O2 et 2 réserves H2','Capacité nominale totale de 400 000 L d’oxygène et 2 000 000 L d’hydrogène. Laisser de la place pour récupérer l’air des sas.'),('Eau, repas et hygiène','Glace dans Zarya et près de chaque générateur. Vivres dans Leonardo. Vérifier les besoins des mods de survie. Les sanitaires sont scénographiques en jeu de base.')],505,68)
bullets(585,575,[('12 batteries de 3 MWh, réparties en trois groupes','Y = 8 et Z = 8. Quatre unités par intervalle X, de -13 à -10, de -5 à -2 et de 10 à 13. Réserver un couloir de maintenance dans le treillis.'),('36 MWh nominaux, dont 25,2 MWh utilisables à 70 %','À charge constante de 2 MW, l’exemple donne 12,6 h sans apport solaire. Mesurer la consommation des mods avant de promettre une autonomie.'),('Mode de repli','Délester les expériences et l’éclairage décoratif. Conserver ventilation, sas, commandes et kits de survie. Tester chaque banc de gaz seul.')],552,68)
finish('06   /   Lorsqu’un angle contient une jonction J, conserver sa section pleine. Les capacités et les débits figurent sur les planches 12 et 13.')
header(8,'07    Structure et énergie','Treillis, production et équipements extérieurs','Pose fixe pour une première version sur une seule grille. Les positions des bras et des panneaux sont des choix de construction.')
sect(42,141,'Décomposition de la poutre principale  /  vue du zénith',1104)
u=9.2
for i,e in enumerate(v for v in X if v['type']=='Treillis' and v['id']!='Z1'):
    a=e['lo'][0];b=e['hi'][0];x=W/2+u*(a-.5);w=u*(b-a+1)
    box2(x+.8,192,w-1.6,48,ink if i==0 else (teal if a<0 else C['axe']),r=2)
    txt(x+w/2,222,e['id'],16,white,'mb','c')
    txt(x+w/2,181,str(b-a+1)+' bl.',10,steel,'mb','c')
    txt(x+w/2,258,f'{a}…{b}',9.7,ink,'m','c',w-2)
dim(W/2-52.5*u,291,W/2+52.5*u,291,'105 blocs   /   262,5 m')
for side,t in [(42,'P'),(W-71,'S')]:txt(side,224,t,25,teal,'b')
sect(42,332,'Coque porteuse et capteurs',525)
sect(599,332,'Voilures fixes et radiateurs',545)
bullets(42,367,[('S0 au-dessus de Destiny','Les onze tronçons occupent Y = 7 à 9 et Z = 7 à 9. Relier la selle X = -1 à 1, Y = 7 à 9, Z = 3 à 6. Le treillis Z1 reste sur Unity.'),('Bras et transporteur','MBS au-dessus de S0. Reproduire Canadarm2 replié, son extrémité Dextre, le bras de Kibō et ERA sur Nauka. Tracés articulés fixes dans le fichier de coordonnées.'),('Charges externes','Réserver quatre palettes ELC, le spectromètre AMS-2 côté S1 et la plateforme japonaise EF. Les instruments, volets et antennes restent décoratifs.'),('Silhouette et matériaux','Peau blanche cassée, anneaux gris, treillis aluminium, liserés cuivre. Garder les arêtes biseautées hors du volume d’air. Replier les panneaux de Zarya.'),('Budget avant les finitions','Les seuls panneaux standard représentent 27 830 PCU, les 483 jonctions 4 830 PCU. Relever la limite du monde avant de bâtir. La coque et les autres systèmes s’ajoutent.')],510,83)
bullets(599,367,[('8 ailes principales  /  480 panneaux','Mâts X = ±36 et ±54, Z = 8. Y de 10 à 49 puis de -33 à 6. Sur chaque flanc du mât, 3 colonnes de 10 panneaux tournés en 2 × 4. Ajouter les chapes aux extrémités.'),('8 bandes iROSA','Identifier la moitié intérieure de chaque aile sur les 20 blocs proches de sa racine. Différencier les bordures. Aucune seconde rangée opaque au-dessus des cellules.'),('26 panneaux russes','Zvezda reçoit 7 panneaux par côté à Y = -32…-29, Z = 0. Nauka en reçoit 6 par côté à Y = -25…-22, Z = -12. Départ en X = ±3.'),('6 radiateurs à 8 volets','Sur P1 et S1, réserver les bandes |X| = 9…12, 14…17 et 19…22, Y = -17…6 à Z = 8. Déployer vers l’arrière. Fonction thermique à développer séparément.'),('506 panneaux  /  80,96 MW crête théorique','La puissance nominale suppose un éclairage optimal de toutes les faces. Tester les ombres mutuelles et l’alternance jour / nuit. Les iROSA ne sont pas comptées deux fois.')],544,83)
finish('07   /   Sources 01 à 04 et 12 à 14. Les enveloppes des treillis représentent des volumes réservés, à remplir par des longerons et des diagonales.')
header(9,'08    Interfaces et séquence de chantier','Amarrages et mise en service','Les connecteurs assurent les échanges de ressources. Pour rejoindre la station, les visiteurs passent en combinaison par une porte de sas.')
sect(42,143,'Huit réservations d’amarrage',523)
for i,(k,p,s) in enumerate(ports,1):
    y=163+(i-1)*32
    box2(42,y,523,32,white if i%2 else pale)
    txt(54,y+21,'A'+str(i),12,teal,'mb')
    txt(98,y+21,M[k]['name'],12,ink,'b')
    txt(307,y+21,fmt(p),12,ink,'m');txt(505,y+21,s,12,ink,'mb')
wrap(42,445,'Garder un axe libre d’au moins 12 blocs dans le sens indiqué. Vérifier le gabarit complet de chaque véhicule. Les huit réservations ne garantissent pas huit visites simultanées.',516,12,steel)
sect(42,527,'Sept issues donnant sur le vide',523)
for i,(k,p) in enumerate(outer.items()):
    x=42+(i//4)*265;y=548+(i%4)*38;badge(x,y,k)
    txt(x+30,y+14,fmt(p),11.5,ink,'mb')
    txt(x+164,y+14,'Fret' if k=='I' else 'Équipage',10.7,steel)
wrap(42,730,'Garder le casque fermé avant dépressurisation. Fermer puis vérifier la porte intérieure, vider la chambre et ouvrir la sortie. Au retour, inverser le cycle et attendre la pression nominale.',519,12.2,steel,step=17)
sect(602,143,'Ordre de montage recommandé',542)
steps=[('01','Valider le prototype','Monter Quest Q et S avec un tronçon de Unity. Vérifier l’orientation des portes, les faces des évents et la récupération d’air avant de dupliquer la section.'),('02','Construire l’ossature pressurisée','Poser Unity à l’origine, puis Destiny, Harmony, PMA-1, Zarya et Zvezda. Vérifier chaque passage et chaque cloison avant les branches.'),('03','Fermer les branches habitables','Raccorder les laboratoires et Tranquility, puis leurs annexes. Poser Rassvet, Poisk, Nauka et Prichal. Terminer Cupola et ses baies.'),('04','Équiper la station','Installer les jonctions, les bouches, les deux bancs de gaz et les sept lits. Réserver les 21 portes intérieures et les sept sorties. Alimenter les deux kits de survie.'),('05','Déployer les structures extérieures','Monter Z1, la selle et S0. Progresser symétriquement jusqu’à P6 et S6. Poser les batteries, les panneaux, les radiateurs et les bras en dernier.'),('06','Contrôler la jouabilité','Tester les 22 volumes un par un, les sas, la traversée de bout en bout, l’accès aux lits et les coupures de courant. Mesurer PCU et temps de simulation avec les mods actifs.')]
for i,(n,t,s) in enumerate(steps):
    y=182+i*95;dot(620,y-2,15,teal);txt(620,y+2,n,11,white,'mb','c')
    txt(648,y+2,t,14,ink,'b');wrap(648,y+22,s,493,12,steel,step=16.5)
box2(603,731,541,45,ink,r=4)
txt(617,749,'Prévoir une station fixe, hors de tout champ de gravité naturelle.',11.5,white,'b')
txt(617,765,'Aucune orbite automatique, aucun générateur de gravité prévu.',11.5,white)
finish('08   /   Le plan réserve une sortie manuelle pour chaque chambre. N’autoriser qu’une porte ouverte à la fois. Aucun script de sas livré à ce stade.')

