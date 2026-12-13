# ISS habitable · R04 · Veille extérieure et capsules de retour

**Plan de conception du 12 décembre 2026 pour Space Engineers 1.** Les trois véhicules et leurs hangars sont des extensions de jeu imaginées pour l’ISS. La station de départ est fixe, hors gravité naturelle. Aucun monde, mod ou blueprint n’est installé par le dossier.

## Ouvrir la maquette

Ouvrir [ISS-atlas.html](ISS-atlas.html) dans un navigateur. Aucun serveur n’est nécessaire. La page s’ouvre sur **Capsules** et Boréale à Leonardo. Au-dessous du plan, choisir **Trajet à pied**, **Air · Tranquility** ou **Air · Zvezda**. Les lignes suivent les cellules de circulation ou de convoyeurs. Les coordonnées des étapes sont dépliables. Pour la surveillance, ouvrir **Caméras**. Sélectionner une barre de raccourcis et une touche ou rechercher une vue dans la liste. Une vue de profil est utilisée pour le zénith et le nadir. Les faisceaux visualisent une direction dans une projection et ne reproduisent pas une image du jeu.

Dans **Capsules**, les trois hangars donnent accès à leurs vues d’embarquement, de sortie et de dégagement. Choisir **Vaisseau 3D** pour tourner le modèle et examiner les patins, puis **Dessus** ou **Profil** pour parcourir les 32 coupes. Cliquer sur un élément pour lire son numéro de pose. Les vues **Intérieur** et **Réseau de survie** conservent le détail des 22 volumes d’origine. Les hangars ajoutés sont cotés en planche 04 et dans les nouveaux tableaux.

Le [dossier A3](ISS-plan-A3.pdf) contient dix planches de révision et les quatorze planches R02 en annexe, avec leurs numéros d’origine. Les extensions R04 précisent les modifications à apporter lors d’une construction ultérieure.

## Ce qui change depuis la R03

La R04 remplace toute l’extension de la R03. Conserver le socle R02, sans cumuler les ajouts des deux révisions. Utiliser uniquement les tableaux de ce dossier pour les hangars, les capsules et les caméras. Les coordonnées sont locales à la maquette. La révision corrige notamment les points suivants.

| Défaut relevé | Correction à retenir |
|---|---|
| Zarya ou PMA-1 pouvait couper deux départs | Boréale rejoint Leonardo, avec un accès par Tranquility. Reprendre ses deux circuits et les nouveaux repères. |
| Le nouveau hangar coupe la vue de Kibō depuis X = −19 | Déplacer CAM-26 à X = −23. Les vues CAM-49 à CAM-51 suivent H02. |
| Port unique des dix trappes plaqué contre la coque | Deux collecteurs et dix raccords sous les trappes. Vérifier les dix inventaires avant vol. |
| Orientation du kit et du casier peu précise | Reculer le siège 2, orienter les services vers l’allée et préciser pour chaque bloc les trois axes de montage. |
| Absence de freinage autorisé en baie | Ajouter une seconde paire d’ions en sens opposé, commander les quatre ensemble. |
| Confusion possible entre le repère du pilote et celui de la poupe | Un repère de pilotage à 185 m, avec contrôle de la poupe au-delà de 170 m. |
| Temps sous gravité et consommations sous-évalués | Quinze minutes de propulsion, plein initial du cockpit, alimentation de quatre moteurs ioniques, pertes de recharge à quai. |

## 1. Postes d’observation

Placer un siège de pilotage en Cupola (−8 / 0 / −5) et un autre en Zvezda (−1 / −26 / 0), tous deux sur la grille fixe. Reproduire sur chacun les mêmes six barres de neuf actions **Voir**. La sélection des caméras utilise les [commandes du jeu de base](https://spaceengineers.wiki.gg/wiki/Camera). Une personne peut consulter une vue à la fois. Les écrans ordinaires ne sont pas utilisés pour de la vidéo en direct.

| Barre | Identifiants | Fonction |
|---|---|---|
| 1 | ISS CAM-01 à 09 | Six directions principales et trois horizons complémentaires |
| 2 | ISS CAM-10 à 18 | Approches A1 à A8 et plateforme EF |
| 3 | ISS CAM-19 à 27 | Sept issues, manutention japonaise et survol de Z1 |
| 4 | ISS CAM-28 à 36 | Huit ailes photovoltaïques et panneaux de Zvezda |
| 5 | ISS CAM-37 à 45 | Six radiateurs, panneaux de Nauka, bras ERA et transporteur |
| 6 | ISS CAM-46 à 54 | Trois vues par hangar, dans l’ordre H01, H02, H03 |

Le tableau [ISS-cameras.csv](ISS-cameras.csv) fixe les 66 noms à recopier dans le terminal, les emplacements et les axes. Pour les caméras de la station, la face arrière est fixée au support indiqué. Conserver celui-ci en bloc plein si c’est une paroi. Les caméras ne rendent pas étanche un percement. Pour les axes horizontaux, orienter le haut de l’image vers +Z. Pour les axes verticaux, orienter le haut vers +Y. Les vues 46, 49 et 52 sont intérieures aux hangars. Les 51 autres sont extérieures. Les 54 caméras fixes représentent 1 350 PCU, les 12 embarquées sont déjà comptées dans les véhicules.

Chaque ligne de visée a été comparée à l’enveloppe des volumes fixes, bras repliés et portail fermé. Le demi-angle retenu est de 30° sans zoom. Une cible se trouvant dans le cône et un rayon central libre ne prouvent pas une visibilité complète de chaque surface. Tester en particulier les caméras de poupe très proches de la porte, les véhicules visiteurs et les masques entre panneaux. Prévoir des attaches pleines pour les caméras sur les poutres et bras décoratifs.

## 2. Implantation des hangars

| Baie | Appareil | Embarquement depuis Unity | Départ |
|---|---|---|---|
| H01 | CS01 Aurore | Unity → Destiny → Harmony → Columbus | +X |
| H02 | CS02 Boréale | Unity → Tranquility → Leonardo | −X |
| H03 | CS03 Solstice | Unity → PMA-1 → Zarya → Zvezda | +X |

Les sept occupants peuvent se répartir en 3 + 2 + 2, ou 4 + 3 si une capsule est indisponible. Garder un pilote pour chaque véhicule employé. Vérifier aussi les chemins d’accès avant le départ. Les [trois chemins depuis Unity](ISS-evacuation.csv) n’ont aucun autre module en commun. Une coupure de n’importe quel autre module laisse deux départs depuis Unity. Cette propriété ne protège ni les personnes déjà isolées, ni le nœud Unity, ni la perte simultanée de deux branches.

Les coordonnées de station sont locales à Unity, en grandes cellules de 2,50 m. Les axes X, Y, Z pointent vers tribord, l’avant et le zénith. Les deux bornes de chaque intervalle sont incluses. Soit P la position de la porte du module parent et s le signe de sortie (+1 pour H01 et H03, −1 pour H02). Dans le repère du hangar, la position d’une case (t, u, v) est **P + (s × t, s × u, v)**.

- Fermer la boîte t = 1 à 10, u = −3 à +3, v = −2 à +3 par une coque de blocs pleins. L’intérieur libre avant équipement va de t = 2 à 9, u = −2 à +2 et v = −1 à +2.
- Remplacer le bloc du module en P et la case (1, 0, 0) de la baie par des portes étanches en série. Garder le trajet (2, 0, 0) dégagé. Les deux portes sont contiguës, sans chambre intermédiaire. Les ouvrir ensemble uniquement quand le portail est fermé et la baie à pression nominale. Les deux portes du petit sas de la capsule, elles, s’ouvrent en alternance. La baie entière sert de sas de lancement.
- Sur la face t = 10, installer cinq paires de [portes de hangar](https://spaceengineers.wiki.gg/wiki/Airtight_Hangar_Door). Les bases sont en v = −2 et +3. Chaque paire dégage quatre blocs verticaux et la rangée couvre cinq blocs de largeur.
- Réserver (2, 1, 0) au [connecteur](https://spaceengineers.wiki.gg/wiki/Connector) de recharge et (1, 1, 0) à sa jonction. La prise de la capsule est le connecteur compatible de 3 × 3 × 2 petites cellules. Le trajet des personnes est distinct.
- Raccorder deux bouches de plafond par hangar. Les six bouches ont chacune deux trajets calculés vers les bancs de Tranquility et Zvezda. Les 72 nouvelles jonctions et les 483 initiales forment un réseau de 555 cases. Les six bouches portent le total fixe à 28 pour les 25 zones.
- La pression d’une [petite grille reste indépendante](https://spaceengineers.wiki.gg/wiki/Pressurization) de celle du hangar. Garder la cabine isolée. Avec le portail fermé et la baie pressurisée, entrer dans le petit sas en combinaison, fermer la porte extérieure, pressuriser et franchir la seconde. La transition sans perte de pression doit être vérifiée sur le prototype. Aucun transfert extérieur en jetpack n’est prévu.

### Alignement

La capsule se dessine en petites cellules de 0,50 m. L’axe i croît vers le nez, j est transversal et k croît vers le toit. Pour le centre d’une cellule, appliquer t = 2,6 + i/5, u = j/5, v = 0,4 + k/5 puis la transformation du hangar. La face arrière de connexion est à t = 2,5. Vérifier la distance réelle de capture avant de figer les supports.

Le véhicule occupe 12,5 × 8,5 × 7,5 m. Sa trajectoire projetée sur le plan X/Y peut croiser les panneaux mais la capsule reste sous les voilures en Z. Les corridors sont calculés pour une translation rectiligne, sans roulis, jusqu’au passage du repère de pilotage à 185 m au-delà du portail. Les marges minimales sont 2 m sur chaque flanc, 1 m sous les patins et 1,5 m au-dessus. Le contrôle porte sur les volumes fixes. Aucun visiteur ne doit traverser ce couloir pendant un départ.

## 3. Capsule commune aux trois emplacements

Le tableau [ISS-capsule.csv](ISS-capsule.csv) est un modèle à reproduire trois fois. Chaque ligne décrit un bloc. Un appareil peut occuper plusieurs cellules. Les 1 313 blocs incluent la verrière avant, les panneaux solaires, les jonctions et les carénages. La couleur de la maquette classe les fonctions. Les formes exactes du jeu et les faces de fixation restent à vérifier.

| Fonction | Dotation par véhicule |
|---|---|
| Habitabilité | Un cockpit pressurisé, trois sièges en cabine, deux évents de cabine et un de sas, deux portes, un kit de survie |
| Gaz | Deux réserves O₂ de 50 000 L, deux réserves H₂ de 500 000 L, deux générateurs alimentés en glace, 194 jonctions et 42 raccords |
| Électricité | Six batteries de 1 MWh et deux panneaux latéraux de 40 kW chacun |
| Vol | Deux propulseurs ioniques pour la sortie, deux pour freiner, quatre propulseurs H₂ de 480 kN pour la portance, quatorze de 98,4 kN pour les cinq autres sens, deux gyroscopes |
| Retour | Dix parachutes à déclenchement automatique, quatre patins, quatre caméras, une antenne et une balise |
| Alertes | Six contrôleurs d’événement, deux minuteurs, un avertisseur et deux plafonniers |
| Inventaire | 240 repas, 1 000 kg de glace, huit bouteilles pleines de chaque gaz et dix toiles de secours en plus des dix chargées |

Monter chaque petit raccord indiqué face au port compatible. Les jonctions de distribution sont de type SmallBlockConveyor. Les conduites de petit diamètre ne transportent pas tous les objets. Remplir les casiers et les bouteilles par leurs accès compatibles. Chaque [trappe de parachute](https://spaceengineers.wiki.gg/wiki/Parachute_Hatch) reçoit sa [toile](https://spaceengineers.wiki.gg/wiki/Parachute_Canvas) par son port inférieur relié au réseau de petite section. Utiliser les ports des réservoirs ou des générateurs pour remplir les bouteilles. Les deux conteneurs séparent les vivres de la glace et des pièces. Les six batteries et les réservoirs doivent être vérifiés individuellement à quai.

### Montage et alimentation

La colonne « Axes locaux X Y Z » indique les directions prises par les trois axes positifs du modèle dans le repère de la capsule. Par exemple, pour le kit, −i +k +j oriente son accès vers l’allée (+j) et son haut vers le toit (+k). La colonne « Sens » précise la face fonctionnelle ou le sens de poussée. Les 42 prises ont été comparées aux repères de convoyeurs de onze modèles du jeu installé. La vérification porte sur la face et la taille du port. La tenue mécanique des attaches reste à essayer.

- Les collecteurs passent à k = 4, j = ±5, entre i = 4 et 20, avec des retours vers le réseau à i = 8 et 16. Les jonctions [pleines](https://spaceengineers.wiki.gg/wiki/Conveyor) remplacent les cellules de coque correspondantes. Les trappes sont à k = 5, orientées vers le toit.
- Le siège 2 recule à i = 7…9 pour dégager la jonction (10, −4, −1) du kit. Le casier des vivres utilise la jonction (19, 3, −1) et présente un grand port vers l’allée. Les références B d’origine des pièces conservées peuvent présenter des interruptions dans leur numérotation.
- Les deux freins se trouvent en i = 22…23, j = ±8, k = 4. Leurs échappements sont dirigés vers le nez. La paire précédente à k = 3 souffle vers la poupe. Contrôler les supports, le [souffle des moteurs](https://spaceengineers.wiki.gg/wiki/Small_Thruster) et la tenue des patins. Réserver un terrain sans construction sous les jets.
- Les bouteilles sont à répartir avant le départ. Prévoir le jetpack pour le déplacement en apesanteur et le dernier dénivelé de 2,5 m entre le bas de la porte et le terrain. Vérifier une remontée à bord avec le matériel de chaque occupant.

### Commandes du pilote

Pour les trois véhicules, préfixer les noms par CS01, CS02 ou CS03. Lier les actions à la grille locale concernée. Prévoir les barres suivantes dans le cockpit.

| Barre | Touches 1 à 9, dans l’ordre |
|---|---|
| 1 · vol | Connecteur local, quatre ions de manœuvre, propulsion H₂, batteries Auto, stockage H₂, stockage O₂, patins, balise, avertisseur |
| 2 · vision | Nez, embarquement, sol et toit sur les touches 1 à 4. Conserver les autres touches libres. |
| 3 · survie | Porte extérieure, porte intérieure, évent du sas, bouches cabine, générateurs, plafonniers, armement des toiles, ouverture manuelle des parachutes, antenne |

Les [contrôleurs d’événement](https://spaceengineers.wiki.gg/wiki/Event_Controller) alimentent des avertissements. Le pilote garde la main sur le départ et le retour. Prévoir une signalisation rouge et sonore en cas de réserve basse ou d’accès ouvert. Les minuteurs sont réservés au rappel sonore et à sa remise au repos. Aucun délai fixe ne doit servir de confirmation de fermeture ou de pression.

Utiliser l’action de changement d’état des évents du hangar pour signaler le niveau atteint. La commande de secours reste disponible à l’intérieur. Commander le cycle depuis le poste de station ou à distance par liaison radio avant séparation. En l’absence de retour d’état, conserver le portail fermé. Vérifier l’interdiction d’ouverture simultanée sur le prototype avant de permettre une utilisation sans opérateur de station. Le tableau [ISS-consignes.csv](ISS-consignes.csv) décrit la séquence et les alertes.

### Départ du dernier équipage

Identifier les commandes de chaque baie au terminal avec un préfixe distinct. Pour H01, nommer les groupes **H01 Accès** (deux portes), **H01 Air** (deux évents), **H01 Portail** (dix éléments) et **H01 Seuil** (détecteur et feux). Remplacer H01 par H02 ou H03 pour les autres baies. Ne jamais réunir plusieurs portails dans le même groupe.

1. Avant d’embarquer, vérifier depuis le cockpit raccordé que le pilote peut lire et commander les groupes de sa baie. Essayer aussi le retour à l’état initial. Si cet accès n’est pas opérationnel, garder un opérateur à la station et réserver une autre baie qualifiée pour son propre départ.
2. Après embarquement, fermer les deux portes de la capsule et les deux portes côté station. Bloquer les accès fermés. Valider les 100 % de pression de la cabine et le fonctionnement des réserves propres. Le pilote reste relié à la station pour tout le cycle du portail.
3. Demander la récupération de l’air du hangar. Tant qu’un évent reste au-dessus de 0 %, que l’alimentation est incertaine ou que la pression de la cabine baisse, laisser le portail fermé et la prise verrouillée. Pour annuler, confirmer les dix éléments fermés, remettre les évents en pression et rétablir les accès seulement après retour à 100 % dans la baie.
4. À 0 % confirmé, ouvrir tout le portail. Croiser le détecteur, les trois vues de baie et la vue du nez. En cas d’obstacle ou d’ouverture partielle, garder la capsule immobilisée et dégager le seuil avant toute fermeture. Ne jamais déconnecter pour essayer de forcer le passage.
5. Pour le dernier départ, laisser le portail ouvert et les portes vers la station condamnées après la séparation. Aucune commande de la station n’est alors requise pour s’éloigner. La fermeture se fera au retour, après vérification du seuil. Les confirmations du pilote restent obligatoires, même si les feux sont au vert.

## 4. Autonomie pour quatre personnes

Les 24 h commencent à la séparation et comprennent le voyage. La planche 06 détaille les calculs. Pour chaque départ, peser le véhicule chargé avec ses occupants, vérifier un maximum de **75 000 kg**, contrôler chaque réserve à **90 % ou plus** et tester le passage des gaz en distribution. La construction seule est estimée à 63 662,8 kg et 5 546 PCU. La marge de 11 337,2 kg inclut le contenu, les occupants et toute modification.

| Ressource | À bord au départ minimal | Dépense prévue | Reste calculé |
|---|---:|---:|---:|
| O₂ | 90 000 L | 27 721 L | 62 279 L |
| H₂ | 900 000 L | 670 135 L | 229 865 L |
| Batteries | 5 400 kWh | 3 867 kWh | 1 533 kWh |
| Vivres | 240 portions | 216 portions, soit 54 par personne | 24 portions |

- L’air couvre la respiration à 0,063 L/s par personne, le plein de 60 L du cockpit, une mise en pression de 93,5 L et vingt cycles de sas de 12,5 L, avec 25 % de marge. Le calcul prend le volume intérieur brut. Viser 100 % en cabine. Confirmer l’indication d’abri du mod thermique avant d’ôter le casque.
- Les six batteries assurent l’alimentation. Le budget de 118 kW continus pendant 24 h est augmenté de 1 035 kWh pour les opérations intermittentes, dont 200 kWh pour les quatre ions à pleine puissance pendant 15 min. Aucune production solaire, récupération d’air, bouteille ou production de gaz n’est déduite des besoins.
- Les 240 portions de lasagnes représentent 300 L et 360 kg. Le scénario de [consommation rapide du jeu](https://www.spaceengineersgame.com/new-players/survival-guide-food/) emploie une jauge par personne toutes les 45 min. Créditer 60 % par repas consommé au bon moment permet de couvrir les 128 jauges nécessaires. Vérifier le réglage de faim et l’accès au casier en mode Survie.
- Pour charger les trois capsules depuis le vide, prévoir au total 3 000 000 L de H₂, 300 000 L d’O₂ et jusqu’à 18 MWh stockés, hors bouteilles. À 80 % de rendement, cela représente 22,5 MWh fournis. En l’absence de production, partir des 36 MWh de la station entièrement chargés laisserait au mieux 13,5 MWh avant déduction des usages de bord. Suspendre la recharge si elle entame la réserve de survie. Les deux bancs fixes n’emmagasinent ensemble que 2 000 000 L de H₂. Échelonner les pleins et reconstituer le stock de service R02 entre les opérations. Au rendement de 20 L de H₂ ou 10 L d’O₂ par kg, une production séparée pour les trois pleins demande 180 t de glace, auxquelles s’ajoutent les 3 t de réserve embarquées.
- La baie vide représente au plus 2 500 L. Réserver au moins 3 000 L de capacité libre côté station par cycle de dépressurisation. Procéder baie par baie. Si la récupération est bloquée, interrompre le départ, rétablir la capacité et recommencer le contrôle.

## 5. Trajet manuel et assistance à l’atterrissage

**Choix du refuge.** La version examinée de « Monde vide - Venus Venera » contient uniquement Vénus. Aucun site respirable n’y est identifié. Le retour vers une Terre ou une planète équivalente suppose sa présence dans le monde retenu pour la construction. Sélectionner la planète habitable accessible par le plus court trajet dégagé. Vérifier sa gravité (1 g au plus), sa température, l’air respirable, le relief, la densité atmosphérique et un terrain de repli. La route réellement suivie doit rester dans les 500 km, contournements compris.

**Création des GPS.** Les six points suivants sont des repères locaux, en grandes cellules par rapport au centre de Unity. Pour obtenir un GPS du monde, multiplier chaque coordonnée par 2,50 m, reporter ces distances le long des axes orientés de la station et ajouter la position mondiale de Unity. Ne pas copier les triplets locaux comme des GPS absolus.

| Repère à créer | X | Y | Z | Condition de franchissement |
|---|---:|---:|---:|---|
| ISS-H01-DEG | 88 | 18 | 0,4 | Poupe de CS01 à 170 m du portail |
| ISS-H02-DEG | −87 | 7 | 0,4 | Poupe de CS02 à 170 m du portail |
| ISS-H03-DEG | 80 | −24 | 0,4 | Poupe de CS03 à 170 m du portail |
| ISS-H01-PIL | 94 | 18 | 0,2 | Poste pilote de CS01 à 185 m |
| ISS-H02-PIL | −93 | 7 | 0,2 | Poste pilote de CS02 à 185 m |
| ISS-H03-PIL | 86 | −24 | 0,2 | Poste pilote de CS03 à 185 m |

**Translation.** Après séparation confirmée, activer les quatre ions. Le freinage disponible dans le vide à 75 t vaut 28 800 N ÷ 75 000 kg, soit 0,384 m/s². Avec 2 s de réaction, la distance d’arrêt se calcule par 2 × v + v² ÷ (2 × 0,384). Elle atteint 3,4 m à 1 m/s ou 42,6 m à 5 m/s, valeurs arrondies par excès. Limiter la vitesse à 1 m/s jusqu’à sortie complète, puis à 5 m/s avec au moins 45 m dégagés devant le nez. Si un frein manque, ne pas autoriser le départ.

**Rotation.** Le pilote vise le point PIL. Le centre du cockpit se trouve à 8,75 m de la poupe et 0,50 m sous l’axe de référence. Au passage des 185 m, la poupe se trouve donc à 176,25 m du portail, soit 6,25 m après DEG. En jeu, contrôler aussi le franchissement réel avec les caméras. Attendre la confirmation des deux repères avant de pivoter ou d’activer le H₂. Créer ensuite REFUGE-APP avant l’entrée dans le champ de gravité, REFUGE-SOL au terrain reconnu et REFUGE-REPLI au site de secours. Partager ces points avec les trois pilotes avant de partir.

**Profil de référence.** Sur les 500 km, compter 455 km en espace libre à 90 m/s, manœuvres comprises dans la distance, avec cinq minutes de temps supplémentaire. Les 45 km restants sont décomposés en [six segments de descente](ISS-descente.csv). Le temps d’un segment vaut deux fois la distance divisée par la somme des vitesses initiale et finale. La descente dure ainsi 755,5 s en théorie, pour une enveloppe de 900 s. Compter environ 102 min pour le trajet complet de référence.

**Consommation H₂.** La poussée et la consommation des deux modèles donnent au moins 1 220 N·s par litre. À 75 t, avec 650 m/s cumulés de manœuvres et de freinages en plus de la compensation du poids, le calcul est 1,15 × 75 000 × (9,81 × 900 + 650) ÷ 1 220 = 670 135 L au litre supérieur. L’alerte à 35 % peut survenir en descente normale. À tout moment conserver au moins 200 000 L après les besoins restants. Vérifier cette marge avant l’entrée, au changement de terrain et à chaque alerte. Recalculer si les conditions réelles diffèrent.

**Approche.** Stabiliser les patins vers le sol et limiter l’entrée à 80 m/s. Contrôler le relief à 3 000 m, viser 36 m/s à 1 500 m et 7 m/s à 1 000 m. Cette dernière altitude commande l’ouverture automatique des dix parachutes, avec déclenchement manuel de secours. Stabiliser la trajectoire avant ouverture, car la direction peut devenir très limitée. Viser 6 m/s à 200 m, 2 m/s à 20 m et 1 m/s au contact. La [portance motorisée](https://spaceengineers.wiki.gg/wiki/Hydrogen_Thrusters) reste disponible. Aucune aide des toiles n’entre dans les calculs. Vérifier la vitesse sous voiles, le déclenchement et la durée de descente dans l’atmosphère de destination.

## 6. Dossier de pose et essais différés

Le [modèle de coordonnées](ISS-coordonnees.json) conserve le socle de la R02 et regroupe les ajouts sous la clé `extensions`. Les cinq tableaux préfixés `R02-` sont conservés sans changement. Ajouter les 72 jonctions de [l’implantation des hangars](ISS-hangars.csv) aux 483 jonctions de base. Les douze [chemins d’alimentation](ISS-liaisons-hangars.csv) peuvent partager des jonctions entre bouches. Ne compter chaque cellule qu’une fois. Pour les trois véhicules, utiliser la colonne « Nombre pour trois » de la [nomenclature](ISS-masses.csv).

Les tests de conception vérifient les volumes réservés, les trajectoires droites, les visées vers les cibles et la continuité des conduites. Ils ne simulent ni les attaches des modèles de blocs, ni la pression du moteur physique, ni les dommages des propulseurs. La planche 08 fixe les essais futurs sur prototype. Valider notamment un transit complet en pression, le départ sans opérateur restant à bord de la station, la descente à pleine masse, l’autonomie réelle et les vues aux deux postes de commande.
