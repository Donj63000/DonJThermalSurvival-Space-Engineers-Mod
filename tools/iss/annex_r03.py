"""Huit nouvelles planches A3 et fac-similé du plan R02 en annexe."""
from io import BytesIO

from pypdf import PdfReader, PdfWriter
from reportlab.pdfgen import canvas
import draw as pen
from draw import (box2,ln,dot,txt,measure,wrap,sect,blurb,bullets,gridbox,dim,
                  View,W,H,ink,teal,steel,pale,white,orange,night,mist,lime,grid)
from station_r03 import R,M,OUT,BASE


def xyz(p):
    return ' / '.join(str(x).replace('.',',') for x in p)


def header(n,topic,title,body,dark=False):
    bg,fg,sub,accent=(night,white,mist,lime) if dark else ('#f7fafb',ink,steel,teal)
    rev = getattr(pen.cv,'revision_iss','R03')
    total = getattr(pen.cv,'planches_iss',8)
    pen.cv.bookmarkPage(rev.lower()+'-'+str(n))
    pen.cv.addOutlineEntry(title,rev.lower()+'-'+str(n))
    box2(0,0,W,H,bg)
    txt(41,34,f'ISS   /   SPACE ENGINEERS      •      {rev}    /    '+topic.upper(),11,accent,'mb')
    txt(W-42,34,f'EXTENSION   {n:02}   /   {total:02}',11,sub,'mb','r')
    txt(40,76,title,33,fg,'b',limit=1104)
    txt(42,102,body,13,sub,limit=1104)


def foot(text,dark=False):
    sel=mist if dark else steel
    ln(42,794,W-42,794,'#35566b' if dark else grid)
    txt(42,815,text,10.2,sel,limit=900)
    txt(W-42,815,'A3   /   12.12.2026    +    '+getattr(pen.cv,'revision_iss','R03'),10,lime if dark else teal,'mb','r')
    pen.cv.showPage()


def cover(d):
    header(1,'Observation et évacuation','ISS   /   Veille extérieure et capsules de retour',
           'La station conserve ses huit amarrages. Trois hangars pressurisés ouvrent sur des trajectoires latérales distinctes. Les capsules sont autonomes après séparation.',True)
    gridbox(40,125,786,648,17,True)
    v=View(432,477,5.62)
    for e in R['exterieur']:
        if e['type'] not in ('Treillis','Selle','Transporteur','Spectromètre') and not e['type'].startswith('Accostage'):
            v.ext(e)
    for k in 'UDHFKCTLB IQSPAW'.replace(' ',''):
        v.hood(k,code=False)
    for e in R['exterieur']:
        if e['type']=='Treillis' or e['id'] in ('AMS','MBS'):
            v.ext(e)
    for k in 'EZO':
        v.hood(k,code=False)
    for name in ('Canadarm2','JEMRMS'):
        pts=R['bras'][name]
        v.link(pts,'#c7dee5',2.4)
        for p in pts:dot(*v.xy(p),2,orange)
    for b in d['hangars']:
        a,t,w,h=v.bounds(b['lo'],b['hi'])
        box2(a,t,w,h,'#AE562E',orange,r=4,sw=1.2)
        box2(a+6,t+8,w-12,h-16,'#633F36',r=3)
        txt(a+w/2,t+h/2+4,b['id'],12.5,white,'mb','c')
        x,y=v.xy(b['axe'])
        s=b['signe']
        f=432+365*s
        ln(x,y,f,y,night,3.8)
        ln(x,y,f,y,orange,1.3)
        for j in [-1,1]:
            ln(f,y,f-s*9,y+j*5,orange,1.6)
        center=x+s*101
        box2(center-47,y-26,94,21,night,'#b27550',r=3,sw=.7)
        txt(center,y-12,b['vaisseau']+'  '+b['nom'].upper(),10.2,white,'mb','c',87)
    for c in d['cameras']:
        dot(*v.xy(c['pos']),2.7,lime,night,.8)
    txt(61,154,'−X   /   BÂBORD',11,mist,'mb')
    txt(432,154,'+Y    /    AVANT',11,white,'mb','c')
    txt(801,154,'TRIBORD   /   +X',11,mist,'mb','r')
    dim(92,713,772,713,'121 BLOCS   /   302,5 m',lime)
    dot(100,746,3.6,lime)
    txt(111,750,'Caméra fixe, projection X / Y',11.5,mist)
    box2(370,740,16,10,orange,r=2)
    txt(397,750,'Hangar et direction de départ',11.5,mist)
    txt(853,148,'ÉQUIPEMENT DE LA STATION',11,lime,'mb')
    for i,(n,title,small) in enumerate([('54','caméras','6 barres de 9 vues aux deux postes'),
          ('03','capsules','4 places chacune, pilote compris'),
          ('24 h','de survie','Temps de navigation inclus'),
          ('500','km de trajet','Vers une destination habitable à 1 g au plus')]):
        y=200+86*i
        txt(850,y,n,34,white,'b')
        txt(945,y-2,title,16,orange,'b')
        txt(853,y+21,small,12.1,mist,limit=285)
        ln(852,y+35,1147,y+35,'#315269')
    txt(853,525,'LIRE LE DOSSIER',11,lime,'mb')
    annexes = [('09–10','Accès et profil de descente'),('11–24','Station R02 en annexe')] if 'profil' in d['calcul'] else [('09–22','Socle R02 conservé en annexe')]
    for i,(n,t) in enumerate([('02–03','Caméras et raccourcis'),('04–05','Hangars et coupe de la capsule'),('06–07','Réserves et conduite du retour'),('08','Réception et sources'),*annexes]):
        txt(853,550+i*23,n,11.3,orange,'mb')
        txt(911,550+i*23,t,12,white)
    box2(849,679,298,91,'#16384E',r=7)
    wrap(863,702,'Plan hors jeu. Les trois hangars sont des extensions pour les joueurs. Les dimensions, la pression et les trajectoires restent à qualifier sur un prototype.',267,11.9,white,step=16.5)
    foot('Les couloirs orange passent sous les ailes, à une hauteur différente. Les 170 m de dégagement sont détaillés en planche 04. Les points superposés se lisent dans l’atlas.',True)


def catalog(d,index):
    header(index+2,'Postes de Cupola et de Zvezda',
           ('Caméras 01 à 27   /   Observation et accostage' if index==0 else 'Caméras 28 à 54   /   Inspection et départ'),
           'Même programmation aux deux postes. Utiliser l’action « Voir » sur la barre et la touche indiquées. Les coordonnées sont celles des centres des blocs, en X / Y / Z.')
    xs=[55,151,519,691,865,1056]
    for i in range(3):
        page=3*index+i
        top=123+i*205
        box2(42,top,1106,26,ink,r=3)
        for x,t in zip(xs,['BARRE '+str(page+1),d['pages'][page].upper()+'    /    NOM DU TERMINAL','POSITION','SUPPORT','POINT VISÉ','ÉCART']):
            txt(x,top+17,t,10.8,white if x!=151 else lime,'mb')
        for j,c in enumerate(d['cameras'][9*page:9*page+9]):
            y=top+26+19*j
            box2(42,y,1106,19,white if j%2==0 else pale)
            txt(55,y+13.5,str(c['page'])+'   /   '+str(c['touche']),11.2,teal,'mb')
            txt(151,y+13.5,c['nom'],11.6,ink,'mb',limit=361)
            for x,k in zip(xs[2:5],('pos','support','cible')):
                txt(x,y+13.5,xyz(c[k]),11.4,ink,'m',limit=165)
            txt(1056,y+13.5,str(c['angle_deg']).replace('.',',')+'°',11.4,steel,'m')
    note=('Cupola (−8 / 0 / −5) et Zvezda (−1 / −26 / 0) reçoivent chacun un poste de pilotage avec six barres identiques. Une vue à la fois par joueur. Les caméras de coque sont montées sur une paroi existante. Leur volume ne remplace jamais l’étanchéité de cette paroi.' if not index else
        'Les vues 46 à 54 couvrent les trois départs. La première caméra de chaque trio est dans la baie, près de la poupe. Les deux autres visent le couloir devant le portail. Les caméras embarquées sont indépendantes des 54 vues de la station et se trouvent sur la planche 05.')
    wrap(44,754,note,1098,11.8,steel,step=16)
    foot('Cône de calcul de 60°. L’écart mesure l’angle entre l’axe et le point visé. Les obstacles mobiles, les optiques et les volumes de collision se contrôleront dans le jeu.')
def hangars(d):
    header(4,'Embarquement et mise à l’abri','Trois hangars sous pression',
           'Même géométrie locale pour les trois baies. Dans H02, tourner l’ensemble de 180° autour de Z. Les sas de la station et de la capsule restent indépendants.')
    sect(42,142,'Vue de dessus    /    exemple H01 à Columbus',556)
    x,y,u=85,178,44
    for i in range(10):
        for j in range(7):
            a=x+i*u;t=y+j*u
            c=ink if i in (0,9) or j in (0,6) else pale
            if i==0 and j==3:c=teal
            if i==9 and 0<j<6:c='#bae9df'
            box2(a,t,u-.7,u-.7,c,grid,r=1,sw=.4)
            if j==0:txt(a+22,t-5,str(i+1),10,steel,'mb','c')
            if i==0:txt(a-10,t+26,str(3-j),10,steel,'mb','r')
    # Gabarit de 25 × 17 petites cellules, l’origine longitudinale est la face arrière.
    t=y+3.5*u
    box2(x+u,t-1.5*u,u,u,teal,r=2)
    txt(x+1.5*u,t-u+4,'R',13,white,'mb','c')
    box2(x+2*u,t-1.7*u,5*u,3.4*u,'#f8ddc6','#c2703e',r=14,sw=1.5)
    box2(x+2*u,t-.26*u,1.35*u,.52*u,teal,r=3)
    txt(x+2.67*u,t+4,'SAS',11,white,'mb','c')
    txt(x+4.9*u,t-11,'CS01  /  AURORE',14,ink,'mb','c')
    txt(x+4.9*u,t+10,'12,5 × 8,5 m',12,steel,'b','c')
    ln(x-14,t,x+2*u,t,teal,3)
    for k in (-1,1):
        dot(x+1.5*u,t+2*k*u,7,'#45b8b2',ink,.8)
        ln(x+2*u,t,x+2*u-8,t+k*5,teal,2)
    ln(x+7*u+6,t,585,t,orange,3)
    for sign in (-1,1):ln(585,t,573,t+sign*7,orange,3)
    txt(583,t-13,'+t',12,ink,'mb','r')
    txt(x+9.5*u,t+80,'SEUIL',10,teal,'mb','c')
    dim(x,505,x+10*u,505,'10 blocs   /   25 m')
    wrap(45,535,'R = prise de recharge décalée. Les deux points turquoise marquent les évents au plafond. Le trajet intérieur reste dans l’axe, distinct de la prise.',541,11.8,steel,step=16)
    sect(623,142,'Passage et séparation',522)
    bullets(624,178,[
        ('Enveloppe et accès','Chaque baie mesure 10 × 7 × 6 blocs. Poser deux portes étanches à la suite, l’une dans la paroi du module, l’autre dans la paroi arrière de la baie.'),
        ('Portail natif et marges','Cinq paires de portes de hangar face à face dégagent 12,5 × 10 m. Le gabarit laisse 2 m de chaque côté, 1 m sous les patins et 1,5 m au-dessus.'),
        ('Réseau et récupération d’air','Deux bouches par hangar, chacune desservie depuis les deux bancs. Les 160 cellules intérieures représentent au plus 2 500 L avant équipement. Garder 3 000 L d’espace libre pour un cycle.'),
        ('Trois volumes à distinguer','Le hangar est pressurisé pendant l’embarquement. Le petit sas du véhicule est cyclé séparément. La cabine reste fermée et alimentée. Garder le casque fermé durant la transition de grille.'),
        ('Alignement de départ','Dans le repère du hangar, la poupe commence à t = 2,5 et le nez finit à t = 7,5. L’axe de sortie est à Z = 0,4 bloc. S’éloigner en ligne droite, une capsule à la fois.')],514,79)
    xs=[53,203,342,518,690,844,999]
    box2(42,580,1105,31,ink,r=3)
    for a,h in zip(xs,['BAIE / CAPSULE','MODULE','PORTE MODULE','PRISE','PORTAIL','FIN D’AXE','DÉPART']):
        txt(a,600,h,11,white,'mb')
    for i,b in enumerate(d['hangars']):
        yy=611+i*32
        box2(42,yy,1105,32,pale if i%2 else white)
        for a,v in zip(xs,[b['id']+' / '+b['vaisseau'],M[b['parent']]['name'].split(' •')[0],xyz(b['porte']),xyz(b['connecteur']),xyz(b['axe']),xyz(b['sortie']),b['direction']]):
            txt(a,yy+21,v,12,teal if a in (53,999) else ink,'mb')
    blurb(43,735,'Exemple de répartition    /    7 occupants','Départ nominal par groupes de 3, 2 et 2. Si une capsule manque, répartir les sept personnes sur les deux restantes, par groupes de 4 et 3. Prévoir un pilote dans chaque groupe et vérifier que les deux chemins restent accessibles.',1098,11.8)
    foot('Le repère de fin se trouve à 170 m du centre du portail. Attendre le franchissement par la poupe avant de pivoter ou d’activer les propulseurs à hydrogène.')


def section(ship,x,y,u,axis,cut):
    other=1 if axis==2 else 2
    mid=7 if axis==2 else 8
    for i in range(25):
        if i%2==0:txt(x+(i+.5)*u,y-6,str(i),9.2,steel,'m','c')
        for j in range(-mid,mid+1):
            box2(x+i*u,y+(mid-j)*u,u-.3,u-.3,'#e6eef1')
            if i==0 and not j%2:txt(x-7,y+(mid-j+.65)*u,str(j),9.2,steel,'m','r')
    tags={'Pilotage':'PIL','Kit de survie':'KIT','Siège 1':'1','Siège 2':'2','Siège 3':'3',
          'Vivres et secours':'REP','Glace et pièces':'GL','Prise de recharge':'R'}
    for e in ship['pieces']:
        if not e['lo'][other]<=cut<=e['hi'][other]:continue
        lo,hi=e['lo'],e['hi']
        a=x+lo[0]*u;b=y+(mid-hi[axis])*u
        w=(hi[0]-lo[0]+1)*u;h=(hi[axis]-lo[axis]+1)*u
        box2(a+.2,b+.2,w-.45,h-.45,ship['couleurs'][e['categorie']],r=1)
        n=e['nom']
        tag=tags.get(n,'')
        for root,t in [('H₂','H₂'),('Porte','S'),('Batterie','B'),('Évent','V'),('Parachute','T'),('O₂','O₂'),('Portance','↑'),('Générateur','G')]:
            if n.startswith(root):tag=t
        if tag:txt(a+w/2,b+h/2+3.7,tag,11.2,white,'b','c',w-2)


def pod(d):
    header(5,'Petite grille    /    modèle commun CS01 à CS03','Capsule de retour   /   quatre places',
           'Un bloc vaut 0,50 m. Les 25 positions de la poupe au nez suivent i. L’axe j est transversal et k monte vers le toit. Les trois vaisseaux partagent les mêmes cotes.')
    ship=d['capsule']
    sect(42,143,'Coupe horizontale    /    k = 0',530)
    sect(610,143,'Profil longitudinal    /    j = 0',536)
    section(ship,68,181,19.5,1,0)
    section(ship,636,181,19.5,2,0)
    dim(68,536,555.5,536,'25 × 0,50 m   /   12,5 m')
    txt(638,506,'S   Porte     PIL   Pilotage     KIT   Survie     REP   Vivres',11,steel,'mb')
    txt(638,526,'1–3   Passagers      V   Évent      B   Batterie      H₂   Réservoir',11,steel,'mb')
    x=44
    for label,c in ship['couleurs'].items():
        box2(x,555,12,12,c,r=2)
        txt(x+16,565,label,10.6,ink,'b')
        x+=measure(label,10.6,'b')+44
    sect(42,602,'Équipements de chaque capsule',532)
    wrap(42,629,'Deux réservoirs H₂ de 500 000 L, deux réservoirs O₂ de 50 000 L, deux générateurs, six batteries de 1 MWh, deux panneaux solaires, deux gyroscopes, une baie frontale, une balise, une antenne et un kit de survie.',522,12,steel,step=16)
    wrap(42,693,f'Trois évents desservent le sas et la cabine. Les {ship["conduites"]} jonctions relient les équipements et la prise de recharge. Laisser libre le couloir central. Prévoir dix trappes à parachute sur le toit et quatre patins sous la coque.',522,12,steel,step=16)
    txt(42,763,f'{len(ship["pieces"])} blocs  /  {ship["cellules"]} cellules  /  {ship["pcu"]:,} PCU hors finitions'.replace(',',' '),12,teal,'mb')
    sect(610,602,'Vues du pilote   /   barre 2 de chaque capsule',536)
    for j,e in enumerate(v for v in ship['pieces'] if v['categorie']=='Caméra'):
        t=620+j*29
        box2(610,t,534,28,white if j%2==0 else pale)
        for a,s in zip([621,665,905,1090],[str(j+1),'CS01 '+e['nom'],xyz(e['lo']),e['sens']]):
            txt(a,t+19,s,11.3,ink,'mb')
    txt(610,758,'Remplacer CS01 par CS02 ou CS03 selon la grille de pilotage.',11.6,steel)
    foot('Les coupes montrent les blocs traversés par le plan. Les 32 couches et les coordonnées de pose sont disponibles dans l’atlas et le tableau ISS-capsule.csv.')
def resources(d):
    header(6,'Bilan par capsule','24 heures de survie, vol compris','Calcul sur quatre personnes, 75 tonnes en charge et un trajet de 500 km au plus. Les seuils de départ sont fixés à 90 % des capacités. Les valeurs sont des estimations.')
    z=d['calcul']
    for i,(name,used,total,unit,base) in enumerate([
        ('Oxygène',z['O2_budget_L'],90000,'L',100000),
        ('Hydrogène',z['H2_budget_L'],900000,'L',1000000),
        ('Électricité',z['consommation_kWh'],5400,'kWh',6000)]):
        x=42+i*375
        box2(x,126,356,135,ink,r=6)
        txt(x+16,152,name,14,lime,'b')
        txt(x+16,185,f'{used:,} / {total:,} {unit}'.replace(',',' '),20,white,'b')
        box2(x+16,199,322,10,'#436275',r=3)
        box2(x+16,199,322*used/total,10,orange,r=3)
        txt(x+16,233,f'Marge au départ minimal    + {total-used:,} {unit}'.replace(',',' '),11.6,white,'mb')
    sect(42,305,'Habitat et vivres',529)
    sect(610,305,'Masse, portance et hydrogène',535)
    bullets(42,343,[
      ('Air respirable','4 × 86 400 s × 0,063 L/s donnent 21 772,8 L. Ajouter 93,5 L pour la mise en pression et 250 L pour vingt cycles complets du sas. Le budget inclut 25 % de marge supplémentaire.'),
      ('Alimentation','Embarquer 240 repas de type lasagnes, soit 360 kg et 300 L. En retenant 60 % de jauge utilisable par portion, cela fournit 144 jauges pour 128 requises à la vitesse de consommation rapide.'),
      ('Électricité sur 24 h','118 kW continus pendant 24 h donnent 2 832 kWh. Ajouter 400 kWh de production de gaz, 185 kWh pour le kit de survie, 100 kWh de propulsion ionique et 250 kWh pour les autres usages.'),
      ('Réserve après séparation','Les deux panneaux solaires de 40 kW chacun ne sont pas crédités. Emporter 1 t de glace, huit bouteilles pleines de chaque gaz et dix toiles supplémentaires. Distribuer les bouteilles avant le départ.'),
      ('Recharger les trois capsules','Pour trois pleins depuis le vide, fournir 3 millions de litres de H₂ et 300 000 L d’O₂. En production séparée, compter 180 t de glace hors stocks de la station. Charger par lots et contrôler la réserve des sas.')],524,87)
    bullets(610,343,[
      ('Masse nue de 61 336,8 kg par unité','La limite de calcul laisse 13 663,2 kg pour le chargement, l’équipage et les finitions. Peser la capsule prête au vol. Ne pas partir au-dessus de 75 000 kg.'),
      ('Portance motorisée','Quatre propulseurs de 480 kN donnent 1,92 MN contre 735,75 kN de poids à 1 g. Rapport de 2,61 à pleine puissance ou 1,96 avec un moteur en moins, à assiette horizontale.'),
      ('Budget propulsif','Rendement minoré à 1 220 N·s/L. Hypothèse de 720 s à 1 g et de 650 m/s cumulés de manœuvres en plus de la compensation du poids. Majoration de 15 % incluse.'),
      ('Calcul conservateur','75 000 × (720 × 9,81 + 650) × 1,15 ÷ 1 220 donne 545 298 L arrondis au litre supérieur. Les parachutes ne réduisent pas le budget théorique. Le vol stationnaire prolongé le dépasse.'),
      ('Limites du modèle','Les 500 km supposent une croisière dans le vide sur inertie. Le profil de référence prévoit 455 km en espace libre et 45 km d’approche. La planète, sa gravité et les obstacles doivent être reconnus avant départ.')],530,87)
    foot('Les barres comparent la dépense prévue au stock minimal au départ. Les stocks de bord ont leurs propres réservoirs. Les 24 h ne constituent pas une autonomie illimitée.')


def flight(d):
    header(7,'Navigation manuelle et assistance','Du sas à la surface','Mission de référence vers une planète habitable et respirable, avec atmosphère et gravité de 1 g au plus. La station de départ se trouve hors gravité naturelle.')
    box2(42,126,1105,98,ink,r=6)
    points=[('01','BAIE','1 m/s au portail'),('02','DÉGAGEMENT','170 m en ligne droite'),
            ('03','CROISIÈRE','90 m/s sur inertie'),('04','APPROCHE','80 m/s à l’entrée'),('05','CONTACT','moins de 2 m/s')]
    ln(90,158,1098,158,'#467388',2)
    for i,(n,title,t) in enumerate(points):
        x=152+i*221
        dot(x,158,14,lime)
        txt(x,162,n,11.8,night,'mb','c')
        txt(x,190,title,11,orange,'mb','c')
        txt(x,208,t,11.8,white,'b','c')
    sect(42,260,'Départ sous contrôle du pilote',530)
    sect(608,260,'Approche de la planète',536)
    bullets(42,295,[
     ('01    Choisir la destination','Préparer les GPS de dégagement, d’approche, de terrain principal et de repli. Retenir la route praticable la plus courte sous 500 km. Sans destination vérifiée, rester à bord si la situation le permet.'),
     ('02    Embarquer','Entrer par la baie pressurisée. Fermer la porte extérieure de la capsule, pressuriser son sas, puis ouvrir sa porte intérieure. Répéter par petits groupes. Quatre personnes attachées au maximum.'),
     ('03    Isoler le hangar','Confirmer les fermetures et la pression de la cabine. Vider la baie. En cas d’anomalie, portail fermé. Après confirmation de 0 %, ouvrir et vérifier les dix éléments, le seuil et les trois caméras.'),
     ('04    Détacher','Batteries en Auto, stockage des gaz désactivé, poussée et amortisseurs coupés. Libérer uniquement le connecteur du véhicule. Vérifier la séparation avant d’activer les deux propulseurs ioniques.'),
     ('05    Dégager l’axe','Jusqu’à 1 m/s dans le portail. Une fois la poupe sortie, aller à 5 m/s au plus. Après 170 m, autoriser la propulsion H₂ et la rotation. Vérifier les obstacles. En croisière, couper les amortisseurs sur une trajectoire libre.')],524,89)
    bullets(608,295,[
     ('06    Préparer la descente','Orienter les patins vers le sol, réactiver les amortisseurs au freinage et surveiller la gravité. Temps de référence proche de 101 min avec manœuvres. Le pilote reste responsable du relief et de la vitesse.'),
     ('07    Réduire la vitesse','Alerte à 3 000 m. Viser moins de 40 m/s avant 1 500 m. Avec trois moteurs, le freinage théorique de 90 m/s à zéro demande déjà 431 m à 1 g, hors délai et inclinaison. Commencer largement avant.'),
     ('08    Parachutes en secours','Prévoir dix trappes symétriques armées à 1 000 m et une toile chargée dans chacune. Garder la commande de secours accessible. Vérifier le réglage disponible dans le terminal. Maintenir le freinage motorisé.'),
     ('09    Poser la capsule','À 200 m, viser moins de 8 m/s. Finir à moins de 2 m/s sur un terrain dégagé. Immobiliser la capsule avant de couper les propulseurs. Garder les circuits vitaux actifs. Vérifier l’environnement extérieur.'),
     ('10    Alerter ou renoncer','Prévoir alertes de H₂ à 35 %, O₂ à 40 % et énergie à 30 %. Anticiper la consommation avant ces seuils. Activer la balise en cas de détresse. Ne pas supposer que la radio porte à 500 km.')],533,89)
    box2(42,734,1105,40,'#dcefeb',r=4)
    txt(56,758,'La sauvegarde examinée ne contient que Vénus. Aucun GPS terrestre fictif n’est fourni. Le plan ne suppose ni Terre présente ni pilotage automatique.',12.2,ink,'b',limit=1070)
    foot('Les consignes détaillées et les six contrôleurs de chaque capsule sont référencés dans ISS-consignes.csv. Le réglage des seuils reste à qualifier en mode Survie.')


def references(d):
    header(8,'Contrôles et références','Validation avant la construction','Les calculs portent sur les cellules du plan. Les essais en jeu sont à réaliser ultérieurement sur une copie de travail. Aucune sauvegarde n’a été modifiée.')
    ship = d['capsule']
    ports = sum(e['tap'] is not None for e in ship['pieces'])
    parents = ', '.join(b['parent'] for b in d['hangars'])
    sect(42,148,'Contrôles géométriques de la révision',532)
    sect(610,148,'Essais à faire dans Space Engineers',534)
    bullets(42,186,[
     ('Évacuation et accès',f'Les trois nouvelles portes débouchent sur un espace libre des modules {parents}. Les huit axes d’approche et sept issues de la R02 restent disponibles. Les hangars ajoutent 72 jonctions et six bouches.'),
     ('Vision','Les 54 emplacements sont uniques. Contrôle du support, de l’orientation et du rayon vers le point indiqué avec un demi-angle de 30°. Les faisceaux ne garantissent pas la visibilité de chaque recoin.'),
     ('Capsules',f'Les {len(ship["pieces"]):,} blocs par capsule occupent {ship["cellules"]:,} cellules distinctes. Les schémas sont des coupes. Utiliser le tableau de pose pour situer les {ship["conduites"]} jonctions et les {ports} raccordements techniques.'.replace(',',' ')),
     ('Lecture des fichiers','Les coordonnées mondiales restent à définir. ISS-hangars.csv et ISS-cameras.csv emploient le repère local de la station. Le repère i / j / k des véhicules est distinct. Reproduire le modèle trois fois.')],524,81)
    bullets(610,186,[
     ('Premier prototype','Monter une baie et une capsule isolées. Tester les faces de fixation, les embouts des petites conduites, l’accès depuis le sas et les deux grilles de pression. Le mod thermique doit reconnaître la cabine.'),
     ('Blocages et fuites','Essayer un réservoir plein, un portail partiellement ouvert, une coupure d’alimentation et un sas occupé. Garder les issues fermées en cas de doute. Contrôler le seuil et le souffle des propulseurs.'),
     ('Essais en charge','Peser à quatre places occupées. Qualifier freinage et stabilité à 75 t, puis les parachutes avec leurs toiles en mode Survie. Tester la perte d’un moteur et le troisième départ après deux évacuations.'),
     ('Réception finale','Mesurer l’endurance sur 24 h, les gaz, les vivres et la consommation de pointe. Relever les angles morts et le coût complet en PCU. Contrôler les raccourcis sur les deux postes et sur les trois véhicules.')],531,81)
    box2(42,513,1105,260,ink,r=7)
    txt(60,540,'RÉFÉRENCES    /    DOCUMENTATION CLIQUABLE',12,lime,'mb')
    wrap(60,562,'Données locales du jeu de base relevées dans CubeBlocks, Components.sbc, GasProperties.sbc, Characters.sbc, PhysicalItems_Food.sbc et Environment.sbc. La masse résulte des composants. Les réserves de vol et les seuils de départ sont des choix de conception.',1065,12,white,step=16)
    wiki='https://spaceengineers.wiki.gg/wiki/'
    links=[('Caméras et affichage','Camera'),('Raccordement des grilles','Connector'),('Pression indépendante des grilles','Pressurization'),('Portes de hangar','Airtight_Hangar_Door'),
           ('Contrôleurs d’événements','Event_Controller'),('Propulsion à hydrogène','Hydrogen_Thrusters'),('Parachutes et toiles','Parachute_Hatch'),('Alimentation • Keen Software House','https://www.spaceengineersgame.com/new-players/survival-guide-food/')]
    for j,(label,url) in enumerate(links):
        x=61+540*(j//4);y=617+(j%4)*26
        txt(x,y,f'{j+1:02}',11.4,mist,'mb')
        txt(x+29,y,label,12.2,lime,'b')
        last=x+29+measure(label,12.2,'b')
        ln(x+29,y+2,last,y+2,lime,.55)
        pen.cv.linkURL(url if url.startswith('https') else wiki+url,(x,H-y-5,last,H-y+14),relative=0,thickness=0)
    wrap(60,732,'Les quatorze planches en annexe reproduisent la R02, avec sa propre numérotation. Pour la pose, ajouter uniquement les 72 jonctions de la révision courante aux 483 jonctions du socle.',1062,12.2,white,step=17)
    foot('Dossier local de conception. Les maquettes et tableaux de cette révision ne contiennent ni fichier de sauvegarde ni blueprint implanté.')


def pdf(d):
    out=BytesIO()
    pen.cv=canvas.Canvas(out,pagesize=(W,H))
    cover(d)
    catalog(d,0)
    catalog(d,1)
    hangars(d)
    pod(d)
    resources(d)
    flight(d)
    references(d)
    pen.cv.save()
    writer=PdfWriter()
    writer.append(PdfReader(BytesIO(out.getvalue())),outline_item='R03 • Observation et secours')
    writer.append(PdfReader(str(BASE/'ISS-plan-A3.pdf')),outline_item='R02 • Plan de référence')
    writer.add_metadata({'/Title':'ISS • Station et capsules de retour • R03',
                         '/Author':'Dossier de conception pour Space Engineers'})
    with (OUT/'ISS-plan-A3.pdf').open('wb') as stream:
        writer.write(stream)
