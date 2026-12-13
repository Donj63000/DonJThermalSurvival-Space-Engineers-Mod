from draw import *

source_a='#6DE6D4'
source_b='#FFB969'

def num(n, precision=0):
    return f'{n:,.{precision}f}'.replace(',', ' ').replace('.', ',')

def profile(k, x, y, w, h, ids, axes, caption):
    # La projection sert à localiser les branches. Les trajets exacts restent en trois dimensions.
    a,b=axes
    box2(x,y,w,h,'#112E43','#33546A',r=6)
    txt(x+16,y+25,caption,13,white,'b')
    pts=[m[n] for l,m in M.items() if l in ids for n in ('lo','hi')]
    xl,xh=min(p[a] for p in pts),max(p[a] for p in pts)
    yl,yh=min(p[b] for p in pts),max(p[b] for p in pts)
    u=min((w-58)/(xh-xl+1),(h-103)/(yh-yl+1))
    v=View(x+w/2-u*(xl+xh)/2,y+(h-18)/2+u*(yl+yh)/2,u,a,b)
    for code in ids:
        m=M[code]
        l,t,ww,hh=v.bounds(m['lo'],m['hi'])
        box2(l+.7,t+.7,ww-1.4,hh-1.4,'#1F4359','#587689',r=4,sw=.75)
    for p in ducts:
        if owner[p] in ids:
            dot(*v.xy(p),.85,'#628395')
    z=support['zones'][k]
    for j,(bc,col) in enumerate([('A',source_a),('B',source_b)]):
        path=z['trajets'][bc]
        v.link(path,col,2.4)
        dot(*v.xy(path[0]),4.5,col,night,1.3)
        txt(x+17+j*243,y+h-40,bc+'   '+fmt(path[0]),11,col,'mb')
        txt(x+17+j*243,y+h-20,str(len(path)-1)+' pas   /   '+num((len(path)-1)*2.5,1)+' m',11.5,white,'m')
    for code in ids:
        xx,yy=v.xy(M[code]['center'])
        if code in ('U','W','H','N','K','J','D','T','A'):
            dot(xx,yy,7.3,ink)
            txt(xx,yy+3.3,code,10.6,white,'mb','c')
    dot(*v.xy(M[k]['tap']),4.3,white,night,1.4)

def routes_page():
    header(11,'10    Distribution des gaz','Deux trajets vers chaque évent',
           'Le réseau commun transporte l’oxygène, l’hydrogène et les ressources. Chaque paire de tracés illustre deux itinéraires possibles pour l’oxygène.',True)
    for x,n,d in [(45,'483','jonctions étanches'),(318,'47','raccords techniques'),(591,'44','trajets calculés'),(862,'22','évents dédiés')]:
        txt(x,162,n,30,white,'b');txt(x+72,160,d,13,mist,'r')
    for x,col,s in [(44,source_a,'A   /   Tranquility'),(260,source_b,'B   /   Zvezda'),(469,white,'Arrivée de l’évent'),(695,'#7395AC','Autres jonctions projetées')]:
        dot(x+5,201,4.2,col)
        txt(x+18,205,s,12,white,'b')
    profile('K',42,228,540,370,'WAPUTDHKC',(1,0),'01    Vers Kibō    /    +Y à droite, +X en haut')
    profile('J',606,228,540,370,'TU PAWRONJ'.replace(' ',''),(1,2),'02    Vers Prichal    /    +Y à droite, +Z en haut')
    for x,t,s in [(43,'Pourquoi doubler le trajet','Une jonction intermédiaire indisponible laisse un autre accès au réservoir opposé. Le point d’arrivée et la bouche du module restent des points uniques.'),
                  (420,'Comment lire les traits','Les deux tracés peuvent se superposer dans cette projection. Un pas relie deux centres de jonctions distants de 2,50 m. Le fichier ISS-circuits.csv donne chaque pas en 3D.'),
                  (795,'Comment préserver la pression','En paroi, poser des jonctions pleines LargeBlockConveyor. Un tube ordinaire est non étanche. Ne jamais le substituer à une paroi sans deuxième enveloppe fermée.')]:
        txt(x,638,t,14,lime,'b')
        wrap(x,664,s,343,12.4,white,step=18.5)
    finish('10   /   Les itinéraires sont des preuves de raccordement. Le moteur du jeu choisit la circulation réelle des ressources. Les couleurs distinguent les deux bancs.')

def register():
    header(12,'11    Aération par zone','Implantation des 22 évents','Portes fermées. Une bouche par volume. Orienter la face avant vers la cellule de soufflage et la face arrière vers la jonction dans la coque.')
    xs=[53,236,362,496,618,687,779,859,941,1017,1082]
    box2(42,126,1105,33,ink,r=3)
    for x,t in zip(xs,['ZONE','ÉVENT','JONCTION','SOUFFLAGE','SENS','CELLULES','O₂  L','PAS A','PAS B','JONCT.','SAS']):
        txt(x,147,t,10.65,white,'mb')
    for i,(k,m) in enumerate(M.items()):
        yy=159+i*24
        z=support['zones'][k]
        box2(42,yy,1105,24,white if i%2==0 else pale)
        badge(53,yy+3,k,18)
        txt(78,yy+16,m['name'],11.6,ink,'b',limit=153)
        vals=[fmt(m[n]) for n in ('vent','tap','flow')]+[z['soufflage'],str(z['cellules']),num(z['oxygene_L'],1),
             str(len(z['trajets']['A'])-1),str(len(z['trajets']['B'])-1),str(z['jonctions']),'fret' if k=='I' else 'oui' if z['sas'] else '–']
        for j,(x,s) in enumerate(zip(xs[1:],vals)):
            txt(x,yy+16,s,11.3,teal if j in (3,6) else C['vie'] if j==7 else ink,'mb' if j in (3,6,7) else 'm')
    box2(42,695,1105,80,'#DDEFEA',r=5)
    txt(56,718,'1 003 cellules libres    /    15 671,9 L estimés à pleine pression    /    2 828,1 L pour les sept sas réunis',14,ink,'b')
    wrap(56,740,'Le calcul emploie 15,625 L par cellule libre et exclut le mobilier. En comptant aussi les emplacements des appareils, on obtient 16 781,3 L, portes fermées. Les volumes des blocs partiels restent à confirmer en jeu. JONCT. compte les jonctions physiques par zone.',1075,11.8,steel,step=16)
    finish('11   /   Les totaux utilisent les valeurs non arrondies. Les pas sont comptés de la première jonction sous le réservoir à la dernière derrière la bouche. Sources en page 14.')
def banks_page():
    header(13,'12    Production et stockage','Tranquility et Zvezda, deux bancs de gaz','Chaque groupe dispose d’un générateur O₂/H₂, de deux réservoirs d’oxygène, d’un réservoir d’hydrogène et d’un conteneur de glace. Les capacités indiquées sont nominales.')
    for j,(k,origin,axis,base,n) in enumerate([('T',42,0,-9,6),('W',606,1,-33,7)]):
        sect(origin,140,('A    /    Tranquility     •     Y = 1' if j==0 else 'B    /    Zvezda     •     X = 1'),540)
        u=44
        x=origin+110
        for i in range(n):
            pos=(base+i,1,-2) if k=='T' else (1,base+i,-2)
            txt(x+i*u+21,177,str(base+i),11.5,ink,'mb','c')
            for z in range(-2,2):
                p=pos[:2]+(z,)
                name=gear[p][1] if p in gear else ''
                ix=x+i*u;iy=185+u*(1-z)
                col,label=('#EAF1F3','')
                if p in ducts:col,label=teal,'J'
                if name.startswith('O2'):col,label=C['axe'],'O₂ '+name[-1]
                if name=='H2':col,label=C['sas'],'H₂'
                if name=='Générateur':col,label=C['vie'],'G'
                if name.startswith('Glace'):col,label='#426579','GL'
                box2(ix,iy,u-1,u-1,col,'#DAE6EB',2,.4)
                if z==1 and shift(p,2,-1) in gear:txt(ix+21,iy+25,'accès',10.5,steel,'r','c')
                if label:txt(ix+21,iy+26,label,12.5,white,'mb','c')
        for z in range(-2,2):txt(x-13,211+u*(1-z),'Z = '+str(z),11.5,steel,'m','r')
        txt(x-13,177,'XY'[axis],12,teal,'mb','r')
        txt(origin+14,389,'O₂    200 000 L           H₂    1 000 000 L           GL    glace',12,ink,'mb')
    box2(42,410,1105,67,'#DDEFEA',r=6)
    wrap(57,433,'Les cases identiques superposées forment un seul bloc de deux cellules. Monter le grand axe de chaque appareil selon Z. Face inférieure vers la jonction J en Z = −2. Laisser le dessus accessible en Z = +1. Le conteneur GL occupe seulement Z = −1. Les réservoirs restent à l’intérieur de la coque.',1068,12.2,ink,step=17)
    sect(42,513,'Reconstitution des stocks',526)
    sect(606,513,'Ravitaillement et bouteilles',540)
    bullets(42,547,[
     ('Cible de départ choisie pour la maquette','320 000 L d’O₂ sur 400 000 L et 1 000 000 L de H₂ sur 2 000 000 L. Les 80 000 L libres côté oxygène dépassent le besoin estimé des sept sas réunis.'),
     ('Glace pour un premier remplissage depuis le vide','Hypothèse de production séparée, 10 L d’O₂ ou 20 L de H₂ par kg. Pour les deux stocks et les pièces fermées, compter (320 000 + 15 672) ÷ 10 + 1 000 000 ÷ 20, soit environ 83,6 t.'),
     ('Débit de calcul pour les deux générateurs','2 × 25 kg/s de glace à pleine charge. Le scénario séparé donne environ 28 min en continu. Vérifier la répartition des deux gaz et les limites du monde. Prévoir plusieurs livraisons.')],522,81)
    bullets(606,547,[
     ('Alimentation locale et dépôt central','Glace A (−4 / 1 / −1), glace B (1 / −31 / −1). Dépôt central dans Zarya (−1 / −14 / 0). Répartir les arrivages entre ces points selon leur place disponible.'),
     ('Bouteilles de secours pour les combinaisons','Quest Q (5 / 1 / 0) et Poisk O (1 / −24 / 4). Prévoir des bouteilles remplies des deux gaz. Les remplir au réservoir ou au générateur, puis les ranger dans les casiers.'),
     ('Réserves et mode de distribution','Garder les réservoirs de service en distribution normale. La cible de 80 % est une consigne manuelle. Surveiller la production, qui peut supprimer la réserve de volume libre.')],537,81)
    finish('12   /   Le H₂ alimente les réserves de combinaison et les véhicules compatibles. Seul l’O₂ est envoyé dans les locaux. Les stocks visés relèvent du dimensionnement.')

def procedures():
    header(14,'13    Mise en service des systèmes de survie','Sas, alimentation et panne de réseau','Protocole prévu pour la future construction dans Space Engineers. Activer l’oxygène et l’étanchéité du monde. Aucune automatisation n’est installée.')
    sect(42,142,'Cycle de dépressurisation • un seul sas à la fois',527)
    sect(604,142,'Puissance et contrôles de réception',542)
    bullets(42,178,[
      ('01    Isoler le volume','Casque fermé. Vérifier l’alimentation et la place dans les réservoirs d’O₂. Fermer et verrouiller la porte intérieure. Pour Quest, seul S est cyclé. Q reste en pression.'),
      ('02    Récupérer l’oxygène','Commander la dépressurisation de la bouche du sas. Les deux portes restent fermées. Attendre la confirmation de pression nulle. Un délai fixe ne suffit pas.'),
      ('03    Si le niveau ne descend pas','Garder les portes fermées. Vérifier le volume de stockage libre, les convoyeurs et le courant. Arrêter la production qui remplit les réserves et rétablir un chemin de récupération.'),
      ('04    Sortir, puis remettre en pression','Ouvrir côté vide après confirmation. Au retour, fermer la sortie et passer la bouche en pressurisation. Attendre que le volume soit étanche et à la pression du module voisin avant d’ouvrir côté intérieur.'),
      ('05    Limites par chambre','Rassvet est le plus grand sas, avec 687,5 L estimés. Prévoir au moins 1 000 L de capacité O₂ libre avant un cycle individuel et le confirmer à l’essai. Bishop reste un sas de fret.'),
      ('06    Fuite ou panne prolongée','Fermer les portes voisines et couper l’évent de la zone percée. Conserver les volumes sains sous pression. Contrôler les bouteilles de la combinaison avant la traversée de secours.')],523,80)
    bullets(604,178,[
      ('22 évents de grande grille','Capacité nominale unitaire de 300 L/s. Appel de 100 kW en fonctionnement ou 1 kW au repos. Les 22 bouches actives appellent 2,2 MW à elles seules.'),
      ('Pointe partielle de 3,606 MW','Ajouter deux générateurs de 500 kW, deux kits de 200 kW et six réservoirs de 1 kW. Hors commandes, portes et autres usages. Sur 25,2 MWh, cette charge seule représente environ 7 h.'),
      ('Contrôle 1    /    Mod thermique DonJ','Viser 100 % de pression. Par défaut, le mod exige au moins 70 %, un local étanche et un évent actif en pressurisation dont la bouche dessert ce même local. Vérifier le statut d’abri dans les 22 zones.'),
      ('Contrôle 2    /    Réseau','Tester les bancs A et B séparément, puis la coupure d’une liaison de transit. Les 483 suppressions simulées une par une laissent les autres jonctions reliées dans le plan.'),
      ('Contrôle 3    /    Risques restants','Une jonction d’arrivée perdue peut priver son appareil de gaz. Un bloc détruit dans une paroi peut créer une fuite. Le réseau est commun aux deux bancs et partage l’alimentation électrique.'),
      ('Contrôle 4    /    Situation dégradée','Essayer un sas avec stockage plein puis alimentation coupée. La porte opposée doit rester fermée. Mesurer les temps, les stocks et les besoins réels avant de fixer les seuils.')],537,80)
    box2(42,661,1105,112,ink,r=6)
    txt(58,685,'BASE DE CALCUL   /   FICHIERS LOCAUX ET DOCUMENTATION',12,lime,'mb')
    wrap(58,706,'CubeBlocks_Logistics.sbc et CubeBlocks_Production.sbc pour les capacités, les débits, les consommations et les ratios. L’estimation de gaz par cellule emploie la convention de jeu de la version 1.210.014. Elle reste à contrôler dans le monde cible. Les puissances ne constituent pas une mesure de la station complète.',1061,11.8,white,step=16)
    links=[('O₂ / H₂ et glace','https://spaceengineers.wiki.gg/wiki/02/H2_Generator'),('Bouches d’air','https://spaceengineers.wiki.gg/wiki/Air_Vent'),('Convoyeurs','https://spaceengineers.wiki.gg/wiki/Conveyor_system'),('Réserves O₂','https://spaceengineers.wiki.gg/wiki/Oxygen_Tank'),('Volumes par cellule • Gamers.Wiki','https://gamers.wiki/en/games/space-engineers/guides/space-engineers-pressurization-refill-time-and-vent-count')]
    x=58
    for label,url in links:
        w=measure(label,11.5,'b')
        txt(x,753,label,11.5,lime,'b')
        ln(x,755,x+w,755,lime,.55)
        cv.linkURL(url,(x,H-759,x+w,H-740),relative=0,thickness=0)
        x+=w+42
    finish('13   /   Révision R02. Calculs de conception et contrôles géométriques effectués hors jeu. L’étanchéité, les cycles et les débits restent à qualifier sur le prototype.')

def render():
    routes_page()
    register()
    banks_page()
    procedures()

