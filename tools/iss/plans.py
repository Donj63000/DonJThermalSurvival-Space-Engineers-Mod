from draw import *
header(1,'01    Implantation générale','Station spatiale internationale','Vue du zénith vers la Terre. Avant en haut, bâbord à gauche. Configuration de référence de décembre 2026, sans les véhicules visiteurs.',True)
gridbox(40,127,815,646,16,True)
v=View(447,480,6.35)
for e in X:
    if e['type'] not in ('Treillis','Selle','Transporteur','Spectromètre') and not e['type'].startswith('Accostage'):v.ext(e)
for k in 'UDHFKCTLBVIQSPAW':
    if k!='V':v.hood(k,code=False)
for e in X:
    if e['type']=='Treillis' or e['id'] in ('AMS','MBS'):v.ext(e)
for k in ('E','Z','O'):v.hood(k,code=False)
for n in ('Canadarm2','JEMRMS'):
    pts=arms[n];v.link(pts,'#E6F3F4',3)
    for p in pts:dot(*v.xy(p),2.6,orange)
for (x1,y1),(x2,y2),s,a in [((386,364),(317,265),'KIBŌ','r'),((494,366),(575,304),'COLUMBUS','l'),((444,542),(290,602),'ZARYA','r'),((452,656),(573,684),'ZVEZDA','l'),((403,480),(300,510),'TRANQUILITY','r'),((494,480),(590,553),'QUEST','l'),((457,363),(484,244),'HARMONY','l'),((442,454),(342,414),'DESTINY','r'),((447,480),(505,541),'UNITY','l')]:
    ln(x1,y1,x2,y2,lime,.85);dot(x1,y1,2.1,lime)
    wid=measure(s,11.3,'mb')+14
    box2(x2-wid if a=='r' else x2,y2-10,wid,19,night,'#37657A',r=3,sw=.65)
    txt(x2+(-7 if a=='r' else 7),y2+3.5,s,11.3,white,'mb',a)
dim(63,154,831,154,'121 BLOCS   /   302,5 m',lime)
dim(56,166,56,712,'86 BLOCS   /   215 m',lime)
txt(447,751,'ARRIÈRE    /    -Y',11,mist,'mb','c')
txt(884,150,'ISS    /    ÉTUDE DE CONSTRUCTION',11,lime,'mb')
txt(882,205,'7',48,white,'b');txt(922,202,'occupants',15,mist)
txt(1027,205,'22',46,white,'b');txt(1093,202,'zones',15,mist)
wrap(883,240,'Une grille fixe et pressurisée. Les déplacements se font en combinaison, par couloirs et puits, en apesanteur.',259,13,white,step=19)
for i,(a,b) in enumerate([('Envergure','121 bl.  /  302,5 m'),('Longueur','86 bl.  /  215 m'),('Hauteur','39 bl.  /  97,5 m'),('Squelette P6 à S6','105 bl.  /  262,5 m'),('Échelle visée','environ × 2,8')]):
    y=327+i*30;ln(884,y-17,1146,y-17,'#2E4B60');txt(884,y,a,11.5,mist);txt(1146,y,b,11.5,white,'mb','r')
txt(884,493,'LÉGENDE',11,lime,'mb')
for i,(c,t) in enumerate([('#547DA9','Ailes photovoltaïques'),('#137B88','Bandes iROSA schématisées'),('#C8D9DF','Radiateurs principaux'),('#B28B53','Palettes et charges utiles')]):
    box2(884,512+i*25,15,12,c,r=2);txt(911,523+i*25,t,12,white)
box2(880,625,270,131,'#16384E',r=7)
txt(895,649,'ÉCHELLE DU JEU',11,orange,'mb')
wrap(895,674,'Un bloc mesure 2,50 m. Les 109 m d’envergure réelle servent de repère. Les petites annexes sont élargies pour préserver un passage continu.',237,12,white,step=17)
finish('01   /   R02   •   Coupes 02 à 04. Implantation 05 à 09. Références 10. Distribution de gaz, calculs et tests 11 à 14.')
header(2,'02    Plan des circulations','De Quest aux laboratoires','Coupe horizontale Z = 0. La trame indique une cellule de grande grille. Les pastilles orange repèrent les passages vers un autre niveau.')
gridbox(42,123,620,650,17)
v=View(380,593,16.9)
for k in 'UDHFKCTLB IQSP'.replace(' ',''):v.hood(k,True)
for k in 'UDHFKCTLB IQSP'.replace(' ',''):
    for o in nodes[k]:
        if o['pos'][2]<=0<o['pos'][2]+o['size'][2]:
            t=o['item'];v.item(o['pos'],C['vie'] if t.startswith('Lit') else C['sas'],t[-1] if t.startswith('Lit') else '•')
for k in 'FIS':v.item(outer[k],ink,'E')
for x,y,t in [(0,18,'Z'),(-6,18,'E'),(-7,0,'V')]:
    a,b=v.xy((x,y,0));txt(a,b+3,t,9,ink,'mb','c')
txt(60,151,'BÂBORD   -X',11,steel,'mb');txt(642,151,'TRIBORD   +X',11,steel,'mb','r')
dim(118,218,338,218,'13 bl.  /  32,5 m')
txt(61,294,'EF',11,teal,'mb');txt(61,309,'dehors',10,teal)
txt(380,733,'VERS ZARYA   /   -Y',11,teal,'mb','c')
key(68,754)
sect(690,145,'Axe de circulation',451)
labels(690,166,'UDHFKCTLB IQSP'.replace(' ',''),451,43)
box2(688,730,455,44,'#DDEFEA',r=5)
txt(700,748,'La lettre E sur fond sombre signale une sortie. Les lits 1 à 4 sont',11.4,ink)
txt(700,764,'dans Harmony. Les repères de zone figurent dans les angles.',11.4,ink)
finish('02   /   Les ouvertures au nadir réservées à un connecteur conservent une cloison de fond. Les sas de visite sont dessinés en position fermée.')
header(3,'03    Segment russe','De Zarya à Prichal','Coupe X = 0, vue de tribord. Le zénith est en haut. La gauche mène vers l’arrière et la droite vers Unity.')
gridbox(42,126,684,647,18)
v=View(746,315,18,1,2)
for k in 'PAWRO NJ'.replace(' ',''):v.hood(k,True)
for j,(k,p,s) in enumerate(ports,1):
    if k in 'WROJ':
        v.item(p,ink,'');x,y=v.xy(p);txt(x+(-15 if k=='W' else 16),y+4,'A'+str(j),11,ink,'mb','r' if k=='W' else 'l')
for k in 'RONJ':
    if k in outer:
        x,y=v.xy(outer[k]);dot(x,y,5,orange)
for k in 'WN':
    for obj in nodes[k]:
        if obj['item'].startswith('Lit'):
            x,y=v.xy(obj['pos']);dot(x,y,6,C['vie']);txt(x,y+3,obj['item'][-1],8,white,'mb','c')
txt(62,151,'+Z   /   ZÉNITH',11,steel,'mb')
txt(62,753,'-Z   /   NADIR',11,steel,'mb')
dim(377,361,377,630,'15 bl.  /  37,5 m')
txt(68,466,'N A U K A',16,teal,'mb')
wrap(68,490,'Le puits longe les racks. La cabine 7 se trouve à Z = -14. Le laboratoire débouche en bas sur le nœud Prichal.',174,12,steel)
txt(427,584,'R A S S V E T',16,teal,'mb')
wrap(427,606,'La dérivation part de Zarya à Y = -9. Ne pas la raccorder au milieu de Nauka. Il n’existe pas de passage direct entre les deux branches.',250,12,steel)
txt(427,699,'Les lits en brun et les issues orange sont projetés',11.4,steel)
txt(427,715,'sur la coupe depuis leurs parois latérales.',11.4,steel)
sect(753,146,'Liaisons et fonctions',391)
labels(753,173,'PAWRONJ',391,53)
sect(753,565,'Exploitation dans le jeu',391)
bullets(753,598,[('Poisk • sortie de secours','Fermer la trappe de Zvezda, récupérer l’air et ouvrir la porte latérale. Le port A7 reste séparé.'),('Zvezda • zone de repli','Deux lits et un point de survie indépendant. Le banc B alimente le réseau en cas de panne du banc A.'),('Prichal • accès axial','Un port vers Nauka, un connecteur A8 et quatre colliers latéraux fermés. Aucun véhicule visiteur inclus.')],390,62)
finish('03   /   Pirs est absent de la configuration retenue. Le corps de Nauka se trouve sous Zvezda, face à Poisk. Sources 02, 09 et 10.')
header(4,'04    Coupes transversales','Les annexes au zénith et au nadir','Deux coupes X-Z, vues de l’arrière vers l’avant. Bâbord à gauche, Terre en bas. Chaque coupe a sa propre échelle graphique.')
gridbox(42,128,672,296,16);gridbox(42,441,672,331,16)
for j,(v,ks) in enumerate([(View(424,323,21,0,2),'KHEZC'),(View(428,558,23,0,2),'ITVUQS')]):
    for k in ks:v.hood(k,True)
    p=ports[1 if j==0 else 3][1];v.item(p,ink);x,y=v.xy(p);txt(x+17,y+4,'A2' if j==0 else 'A4',11,ink,'mb')
    if not j:
        txt(62,154,'Y = +18   /   HARMONY',12,steel,'mb')
        v.item(ports[2][1],ink);txt(441,391,'A3',11,ink,'mb')
        txt(200,186,'STOCK',10,steel,'mb','r');txt(524,187,'ZÉNITH',10,steel,'mb')
    else:
        txt(62,468,'Y = 0   /   UNITY',12,steel,'mb')
        v.item((-7,0,-6),teal,'7');v.item((-8,0,-5),C['sas'],'S')
        txt(361,690,'COUPOLE',13,teal,'mb')
        txt(361,709,'S   Siège décalé',11.5,steel,'m')
        txt(361,727,'7   Hublot central vers la Terre',11.5,steel,'m')
sect(740,152,'Au-dessus d’Harmony et de Kibō',404)
labels(740,179,'ZE',404,53)
wrap(740,306,'Harmony distribue aussi les laboratoires. Le vestibule Z conduit à l’interface zénithale. Les visiteurs sortent par une porte latérale, puis franchissent le vide en combinaison.',406,12.4,steel,step=19)
wrap(740,390,'Le magasin E est relié au plafond de Kibō, à six blocs de l’axe central.',406,12.4,steel,step=19)
sect(740,469,'Sous Tranquility',404)
labels(740,494,'V',404)
wrap(740,551,'Cupola reprend les sept baies de l’original sous une forme facettée. Le siège est placé à gauche de l’axe de descente. Le hublot central reste libre.',400,12.4,steel,step=18)
for j,(t,s) in enumerate([('1','Nadir   (-7 / 0 / -6)'),('4','X = -9 ou -5, Y = ±1, Z = -5'),('2','X = -7, Y = ±2, Z = -5')]):
    y=625+j*27;txt(740,y,t,13,teal,'mb');txt(769,y,s,12,ink,'m')
wrap(740,719,'Bishop, Leonardo et BEAM sont distincts. Les deux derniers sont hors de la coupe, vers l’avant et l’arrière.',402,12.4,steel,step=18)
finish('04   /   Les volumes de service courts sont élargis pour le jeu. Les fenêtres sont des réservations de blocs vitrés étanches. Sources 05 à 08.')

