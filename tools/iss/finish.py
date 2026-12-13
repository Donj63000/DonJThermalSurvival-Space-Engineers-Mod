from details import *
header(10,'09    Dossier de référence','Repères réels et choix de modélisation','Les liens soulignés ouvrent les sources. La géométrie des blocs, les accès de service et la disposition du mobilier relèvent de la conception du jeu.')
nasa='https://www.nasa.gov/'
iss=nasa+'international-space-station/'
blog=nasa+'blogs/spacestation/'
esa='https://www.esa.int/Science_Exploration/Human_and_Robotic_Exploration/International_Space_Station/'
wk='https://spaceengineers.wiki.gg/wiki/'
sources=[
('NASA   /   Chiffres de la station','109 m d’envergure, 94 m de treillis nu et 73 m pour une paire d’ailes.',[('Fiche générale',iss+'space-station-facts-and-figures/')]),
('NASA   /   Assemblage','Disposition des modules, des adaptateurs et des équipements permanents.',[('Éléments d’assemblage',iss+'international-space-station-assembly-elements/')]),
('NASA   /   Structure porteuse','Ordre des tronçons P et S, jonction avec Destiny et treillis Z1.',[('Poutre intégrée',iss+'integrated-truss-structure/')]),
('NASA   /   Extension photovoltaïque','Huitième iROSA déployée le 5 novembre 2026. La bande de couleur en rappelle la position, sans ajouter une deuxième surface active.',[('Achèvement du déploiement',blog+'2026/11/05/spacewalkers-install-final-roll-out-solar-array/'),('Dimensions des ailes',blog+'2023/06/15/nasa-spacewalkers-finish-installing-roll-out-solar-array/')]),
('ESA   /   Harmony et Columbus','Longueur et diamètre de référence du nœud et du laboratoire européen.',[('Nœud 2',esa+'Node_2_Connecting_Module'),('Fiche Columbus', 'https://wsn.spaceflight.esa.int/docs/Factsheets/2%20Columbus%20LR.pdf#page=3')]),
('ESA   /   Cupola','Six baies latérales, un hublot axial et un poste d’observation.',[('Observatoire',esa+'Cupola')]),
('NASA   /   Tranquility et stockage','Implantation de Bishop et des annexes sur le nœud 3. Schéma secondaire de contrôle des raccordements.',[('Nœud 3',iss+'tranquility-module/'),('Bishop',blog+'2020/12/21/new-science-airlock-expands-stations-research-capacity/'),('Schéma des nœuds','https://rdataspace.github.io/station_iss/tech/nodes.html')]),
('JAXA   /   Complexe japonais','Dimensions du laboratoire pressurisé, du magasin supérieur et de la plateforme exposée. Le bras est représenté replié.',[('Manuel de Kibō','https://humans-in-space.jaxa.jp/kibouser/library/item/kibo_handbook_en.pdf#page=21')]),
('RuSpace   /   Segment russe','Recoupement des dimensions et des branchements de Poisk, Nauka et Prichal. Synthèse documentaire indépendante.',[('Modules russes','https://suzymchale.com/ruspace/issruseg.html')]),
('NASA   /   Modules de service','Vérification du bloc fonctionnel, du module de service et de Rassvet.',[('Zarya',iss+'zarya-module/'),('Zvezda',iss+'zvezda-service-module/'),('Rassvet',iss+'rassvet-mini-research-module/')]),
('NASA   /   Modules américains','Cotes de Quest et de Destiny. Le guide de 2015 sert pour les dimensions historiques. La configuration suit les données récentes.',[('Guide de référence',nasa+'wp-content/uploads/2017/09/np-2015-05-022-jsc-iss-guide-2015-update-111015-508c.pdf#page=30'),('Destiny',iss+'destiny-laboratory-module/')]),
('NASA et ESA   /   Thermique et robotique','Organisation des radiateurs et rôle du bras européen sur Nauka.',[('Refroidissement actif',nasa+'wp-content/uploads/2021/02/473486main_iss_atcs_overview.pdf#page=14'),('Bras ERA',esa+'European_Robotic_Arm')]),
('Space Engineers   /   Documentation communautaire','Principes de fonctionnement des pièces pressurisées et de la production solaire. Vérifier les réglages du monde cible.',[('Évents',wk+'Air_Vent'),('Étanchéité',wk+'Airtightness'),('Panneaux solaires',wk+'Solar_Panel')]),
('Space Engineers   /   Définitions locales du jeu de base','Grande grille et blocs relevés dans Configuration.sbc, BlockVariantGroups.sbc et CubeBlocks (Energy, Medical, Production, Logistics et Doors). Les mods peuvent modifier ces valeurs.',[])]
for i,(t,b,links) in enumerate(sources):
    x=42+(i//7)*564;y=145+(i%7)*78
    txt(x,y,f'{i+1:02}',12,teal,'mb')
    txt(x+32,y,t,13,ink,'b')
    bot=wrap(x+32,y+18,b,496,11.3,steel,step=14.5)
    assert bot-y<= (48 if links else 70),(t,bot-y)
    off=x+32
    for label,url in links:
        w=measure(label,11.2,'b')
        txt(off,bot+1,label,11.2,teal,'b')
        ln(off,bot+3,off+w,bot+3,teal,.5)
        cv.linkURL(url,(off,H-bot-5,off+w,H-bot+11),relative=0,thickness=0)
        off+=w+20
    ln(x,y+60,x+533,y+60,grid,.7)
box2(42,690,1106,87,ink,r=6)
txt(59,714,'MÉTHODE    /    109 m × 2,8 ÷ 2,5 m ≈ 122 cellules',13,lime,'mb')
wrap(59,737,'Le plan retient 121 cellules pour garder un axe de symétrie central. La section de 5 blocs donne 3 cellules intérieures. Ce choix agrandit les annexes. Les 22 zones comptent les deux parties de Quest séparément et incluent les sas. Le volume habitable réel de la station ne se déduit donc pas de cette maquette.',1065,12,white,step=17)
finish('09   /   État de conception au 12 décembre 2026. Les essais physiques dans Space Engineers et la production du blueprint restent à réaliser.')
from survival_pages import render
render()
cv.save()

