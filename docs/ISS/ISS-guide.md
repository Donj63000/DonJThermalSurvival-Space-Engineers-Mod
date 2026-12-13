# ISS habitable pour Space Engineers

**Étude de conception du 12 décembre 2026 · Révision 01**

Ce dossier contient uniquement les plans. Il ne contient aucun fichier d’installation, blueprint ou sauvegarde de jeu. Tout le nécessaire pour consulter les vues est disponible hors ligne. Les liens sources du PDF demandent une connexion.

## Visiter le projet

1. Ouvrir `ISS-atlas.html` dans un navigateur. Choisir **Station entière**, puis **Voir du dessous** pour repérer les modules sous la poutre.
2. Choisir **Modules 3D** et cliquer sur un code. Les pastilles repèrent les centres projetés, y compris les modules masqués. Une rotation de 90° permet de distinguer deux modules superposés. La liste donne directement accès aux 22 fiches.
3. Pour examiner les couchettes, sélectionner **H · Harmony**, puis **Intérieur** et **Z 0**. Chaque case donne sa position au clic. Les cinq boutons permettent de balayer la section de paroi à paroi. Le premier axe affiché dans l’angle est vertical, le second horizontal.
4. Pour vérifier le trajet le plus long du segment russe, choisir **J · Prichal**. Le chemin part de Unity, passe par PMA-1, Zarya, Zvezda et Nauka avant d’atteindre Prichal. Cliquer sur une étape pour consulter ses accès.
5. Le document `ISS-plan-A3.pdf` comporte dix planches A3 paysage. Les pages 01 à 04 montrent l’ensemble et les coupes, 05 et 06 donnent les cotes, 07 à 09 détaillent les systèmes et le montage. La page 10 renvoie aux sources.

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
