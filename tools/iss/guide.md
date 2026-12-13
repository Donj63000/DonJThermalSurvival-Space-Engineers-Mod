# ISS habitable pour Space Engineers

**Étude de conception du 12 décembre 2026 · Révision 02**

Ce dossier contient uniquement les plans. Il ne contient aucun fichier d’installation, blueprint ou sauvegarde de jeu. Tout le nécessaire pour consulter les vues est disponible hors ligne. Les liens sources du PDF demandent une connexion.

## Visiter le projet

1. Ouvrir `ISS-atlas.html` dans un navigateur. Choisir **Station entière**, puis **Voir du dessous** pour repérer les modules sous la poutre.
2. Choisir **Modules 3D** et cliquer sur un code. Les pastilles repèrent les centres projetés, y compris les modules masqués. Une rotation de 90° permet de distinguer deux modules superposés. La liste donne directement accès aux 22 fiches.
3. Pour examiner les couchettes, sélectionner **H · Harmony**, puis **Intérieur** et **Z 0**. Chaque case donne sa position au clic. Les cinq boutons permettent de balayer la section de paroi à paroi. Le premier axe affiché dans l’angle est vertical, le second horizontal.
4. Pour vérifier le trajet le plus long du segment russe, choisir **J · Prichal**. Le chemin part de Unity, passe par PMA-1, Zarya, Zvezda et Nauka avant d’atteindre Prichal. Cliquer sur une étape pour consulter ses accès.
5. Le document `ISS-plan-A3.pdf` comporte quatorze planches A3 paysage. Les pages 01 à 04 montrent l’ensemble et les coupes, 05 et 06 donnent les cotes, 07 à 09 détaillent les systèmes et le montage. La page 10 renvoie aux sources spatiales. Les pages 11 à 14 détaillent les conduites, la ventilation, le ravitaillement et les modes dégradés.

## Explorer le réseau de survie

Dans **Réseau de survie**, sélectionner un module, puis **A et B** pour afficher ses deux chemins. Les commandes de chaque banc permettent de les examiner séparément. Chaque tracé va de la jonction d’un réservoir O₂ à la jonction arrière de l’évent de la zone. La projection oblique aide à voir les écarts de profondeur. Les deux listes sous le dessin indiquent les coordonnées exactes, pas par pas. Le mode **Intérieur** précise l’occupation de chaque cellule.

| Fichier | Lecture |
|---|---|
| `ISS-conduites.csv` | 483 lignes de pose sans doublon. Utiliser une jonction étanche par ligne. Les directions indiquent les voisins connectés. R01 et R02 indiquent quand la jonction a été ajoutée. |
| `ISS-raccords.csv` | 47 interfaces avec coordonnées du bloc et de son raccord. Pour un équipement de deux cases verticales, la première case est celle du bas. |
| `ISS-circuits.csv` | 44 chemins triés par zone, banc et numéro de pas. Une jonction peut servir à de nombreux chemins. Ne pas ajouter les lignes de ce fichier à la liste des blocs physiques. |
| `ISS-coordonnees.json` | Le champ `survie` conserve les bancs, l’ensemble des raccords, les trajets, les volumes et les hypothèses initiales. |

Les 248 jonctions initiales sont conservées. Dix nouvelles cellules raccordent les deux conteneurs de glace et les deux casiers à bouteilles. Les 225 autres ferment des boucles de secours. Le réseau utilise donc 235 jonctions de plus, soit 2 350 PCU supplémentaires pour la tuyauterie. Les seuls panneaux et jonctions totalisent 32 660 PCU. La capacité du monde, les coûts des autres équipements et les modifications de blocs restent à contrôler. Les conduites traversant les parois sont des blocs pleins `LargeBlockConveyor`. Éviter les tubes ordinaires dans une frontière entre air et vide. Une jonction dans un angle ne doit pas être biseautée.

## Dimensionnement retenu

- Tranquility A et Zvezda B portent chacun deux réservoirs d’oxygène de 100 000 L, un réservoir d’hydrogène de 1 000 000 L, un générateur et un coffre de glace. Les réservoirs sont installés dans le volume intérieur. Le H₂ alimente les bouteilles et véhicules compatibles. Les bouches des pièces utilisent l’O₂.
- Les sept sas sont inclus dans le total des 22 zones. La section de Quest qui contient les combinaisons reste pressurisée. La chambre voisine est isolée et cyclée. L’ouverture du sas de fret Bishop n’est pas prévue pour le passage des joueurs.
- Portes fermées, le calcul compte 1 003 cellules libres et 71 emplacements d’appareils. L’estimation va de 15 671,875 L pour les cases libres à 16 781,25 L en incluant tous les appareils. Portes intérieures ouvertes, les 21 cases libérées portent ces estimations à 16 000 L et 17 109,375 L. Les volumes partiels, les portes et les modèles choisis peuvent modifier les chiffres. La référence de 15,625 L par case provient de la convention de calcul du jeu de base citée en planche 14.
- Les consignes initiales choisies sont de 320 000 L d’O₂ et de 1 000 000 L de H₂ en réservoir. Laisser de la capacité disponible pour récupérer l’air en dépressurisation. L’estimation de glace est un scénario de dimensionnement avec deux productions séparées, à vérifier dans le monde final. Il ne faut pas compter deux fois la production simultanée des deux gaz. La glace est livrée par lots.
- Le seuil par défaut de `MinimumShelterPressure` est 0,7 dans `ThermalConfiguration.cs`. Le détecteur `ShelterDetector.cs` exige une pièce étanche et utilise la position réelle de la sortie `vent_001` d’un évent alimenté hors dépressurisation. La cible de conception est 100 %. Une zone en cours de vidange ne remplit plus les conditions d’un abri entretenu. Ce seuil est configurable par monde.

## Résistance aux coupures

Deux itinéraires relient les réserves à chaque évent. Ils ne partagent que leur dernière jonction. Le calcul choisit pour chaque destination un réservoir par banc et minimise la somme des deux longueurs dans le réseau retenu. Il ne s’agit pas de deux réseaux physiquement isolés. Les trajets servent à vérifier les raccordements. Il n’y a pas de commande qui impose ces chemins au moteur du jeu.

La perte de liaison de chacune des 483 jonctions a été testée séparément sur le graphe du plan. Toutes les autres restent reliées. Une panne de la bouche, de sa jonction terminale ou de l’alimentation commune peut toujours interrompre le service. Une destruction en paroi peut ouvrir une fuite. Le test de graphe ne simule ni la pression ni les dégâts physiques.

## Lire les coordonnées

L’origine (0, 0, 0) est au centre de Unity. X croît vers tribord, Y vers l’avant et Z vers le zénith. Les positions sont locales à la maquette. Un bloc vaut 2,50 m. Les deux extrémités d’un intervalle sont incluses. Une paroi à X = −2 et une autre à X = 2 donnent cinq cellules au total. Les codes correspondent aux repères du plan, sans prétendre reproduire la nomenclature officielle des agences.

- `ISS-modules.csv` donne une ligne par zone. La découpe est une ouverture dans le module parent. La porte est posée dans la cellule voisine du module enfant. Unity sert d’origine et n’a pas de porte parente.
- `ISS-implantation.csv` détaille les emplacements du matériel prioritaire, des liaisons et des structures extérieures. Les volumes réservés aux voilures et aux treillis englobent leurs panneaux et leurs batteries. Il ne faut donc pas additionner toutes les lignes comme des blocs à poser. Les deux CSV s’ouvrent en UTF-8 avec le point-virgule comme séparateur.
- `ISS-coordonnees.json` conserve le modèle géométrique complet. Les tableaux de positions suivent toujours l’ordre X, Y, Z. Les indices d’amarrage A1 à A8 suivent l’ordre des entrées dans `connecteurs`.

| Champ du modèle | Contenu |
|---|---|
| `modules` | `lo` et `hi` délimitent la coque. `axis` et `length` donnent l’axe et la longueur en blocs. `real` indique la cote physique de référence quand elle est disponible. |
| `walk`, `normal` | Suite de zones depuis Unity et sens d’entrée depuis le parent. |
| `vent`, `tap`, `flow` | Position de la bouche, jonction derrière elle et cellule libre devant elle. |
| `equipements` | `pos` est le coin de coordonnées minimales, `size` le nombre de cellules par axe. Le champ `tap` éventuel désigne une jonction. |
| `liaisons` | Parent, enfant, découpe, porte et direction de traversée. |
| `issues`, `connecteurs` | Les sorties donnent sur le vide. Chaque connecteur comprend un code de module, sa position et la direction d’approche libre. Les sas accueillent les joueurs en combinaison. Bishop est réservé au fret. |
| `vitres`, `jonctions`, `batteries` | Listes des positions unitaires. |
| `exterieur`, `bras` | Enveloppes des structures et suites de points reliés par tronçons droits. |
| `panneaux` | X minimal, Y minimal, Z, largeur en X, longueur en Y et nom de la voilure. Les iROSA sont schématisées par la couleur des bandes. |

## Interpréter le niveau de détail

Les cotes de la réplique sont calculées pour une grande grille fixe en apesanteur. L’agrandissement général est voisin de 2,8. Les petites annexes ont été élargies pour préserver un espace de circulation. Les extrémités de modules, les fenêtres, les radiateurs et les bras sont simplifiés. Le modèle 3D restitue les volumes, tandis que les coupes intérieures et les tableaux priment pour l’implantation.

Le tracé géométrique réserve les cellules des équipements prioritaires. Les écrans, textiles, mains courantes, objets décoratifs et instruments scientifiques secondaires restent à détailler. Les faces de fixation, la rotation des ports, l’étanchéité des blocs, l’accès effectif aux lits, la production électrique et le coût complet en PCU nécessiteront un prototype ultérieur. Les performances décrites sont des hypothèses de conception.
