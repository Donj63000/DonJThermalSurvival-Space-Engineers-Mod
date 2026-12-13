# ISS R04 dans Space Engineers

Pour reprendre la partie, ouvrir **Monde vide - Venus Venera - ISS**. Unity est le carrefour central. La station de 302,5 m est fixe, à 30 km au-dessus du rayon de référence de Vénus. Elle n'a pas de gravité artificielle. Utiliser le jetpack et les amortisseurs pour circuler, notamment dans les puits de Cupola et Nauka.

Le GPS **ISS R04 • Départ** donne le point de départ de Val. **ISS R04 • Unity** permet de retrouver la station. Les deux positions sont éloignées d'environ 30 km. Vénus reste la seule planète du monde Venera. La Terre du banc d'essai appartient à une autre partie.

## Premiers repères

| Destination | Itinéraire depuis Unity |
|---|---|
| Kit de survie et atelier | Avancer vers Destiny. L'autre kit est à Zvezda. |
| Eau, repas et cultures | Rejoindre Tranquility puis Leonardo. Cuisine à chargement manuel près du garde-manger. |
| Glace et bouteilles | Bancs de Tranquility et de Zvezda, soute de Zarya |
| Sept lits | Quatre à Harmony, deux à Zvezda et un à Nauka |
| Observation | Descendre de Tranquility vers Cupola ou rejoindre le poste de Zvezda par PMA-1 et Zarya. |
| H01 · Aurore | Destiny, Harmony, Columbus |
| H02 · Boréale | Tranquility, Leonardo |
| H03 · Solstice | PMA-1, Zarya, Zvezda |

Les deux postes ont les mêmes six pages de neuf vues. La première couvre les axes de la station, la deuxième les approches, la troisième les sorties, la quatrième les voilures, la cinquième les radiateurs et les bras, la sixième les trois hangars. La [liste des vues](R04/ISS-cameras.csv) donne les touches exactes. Les bras sont fixes et les radiateurs décoratifs.

La station charge 320 000 L d'O₂ avant de remplir les compartiments. Une partie reste donc dans l'air des pièces. Les générateurs sont initialement éteints pour réserver de la capacité de récupération. Les mettre en marche lorsque les réserves baissent, surveiller la glace et conserver au moins 3 000 L libres pour le cycle d'un hangar. Les deux bancs partagent les mêmes convoyeurs. Les modules pressurisés sont isolables par fermeture des portes.

Les 420 repas du jeu de base sont complétés dans Venera par 1 008 boissons et 1 344 pains. Les recettes des mods de survie utilisent notamment la glace, les boîtes métalliques, les graines de blé, le gravier et la matière organique du fret. Vérifier la jauge de faim du jeu et celles des mods. Manger et boire dans un espace pressurisé. Le mod de consommation peut ouvrir le casque.

## Commandes de bord

| Commande dans le chat | Effet |
|---|---|
| `/iss help` | Rappeler les commandes |
| `/iss status` | Lire la pression des évents, l'énergie, les gaz et les amarrages |
| `/iss gps` | Ajouter ou réafficher le repère Unity |
| `/iss deploy` | Déployer une seule station en tant qu'hôte ou administrateur dans un monde compatible. Inutile dans la copie déjà équipée. |

**Sas EVA.** Dans la chambre de Quest, seul, casque fermé et portes dégagées, saisir `/iss eva s out`. Attendre la fin de la récupération et l'ouverture extérieure. Depuis l'extérieur, utiliser aussi `out` à moins de 8 m de la porte pour demander l'accès, puis `/iss eva s in` une fois dans la chambre. Les actions `check` et `cancel` contrôlent l'état et demandent le retour en pression. Les autres codes sont `f` pour IDA-2, `z` pour IDA-3, `r` pour Rassvet, `o` pour Poisk, `j` pour Prichal et `i` pour Bishop.

**Capsules.** Remplacer le chiffre 1 par 2 ou 3 pour les autres baies. Le pupitre de chaque hangar propose, dans l'ordre, l'entrée, la fermeture du petit sas, l'annulation et le contrôle d'état.

1. Depuis le module voisin, utiliser `/iss bay 1 check` puis `/iss bay 1 enter`. Conserver le casque fermé en traversant les deux grilles.
2. Dans le petit sas, demander `/iss bay 1 seal`. Attendre l'ouverture vers la cabine. Répéter pour chaque occupant, quatre maximum. Le pilote entre en dernier.
3. Au poste de pilotage, demander `/iss bay 1 launch`. La baie doit être libre de personnages à pied. Vérifier la cabine, les réserves, la masse inférieure ou égale à 75 t, le GPS et les vues de sortie. La deuxième barre du pilote donne les quatre caméras. En cas de doute avant séparation, utiliser `/iss bay 1 cancel`.
4. Au feu vert et après contrôle visuel, demander `/iss bay 1 release`. Attendre la confirmation des ions. Sortir à 1 m/s au plus, puis 5 m/s au plus avec 45 m libres pour freiner.
5. Contrôler la distance par `/iss bay 1 check`. Lorsque le pilote dépasse 185 m et la poupe 170 m, demander `/iss bay 1 flight` pour activer la propulsion hydrogène et les amortisseurs.
6. La descente est manuelle. Freiner avant l'entrée, puis jusqu'au contact. Les voiles automatiques sont réglées à 1 000 m. La commande de secours `/iss bay 1 chutes` demande l'ouverture manuelle en vol.

Après rechargement d'un cycle interrompu à quai, consulter `check` puis `cancel`. Ne pas forcer les portes ni séparer manuellement les connecteurs. Les 24 h et 500 km sont des objectifs de dimensionnement pour un trajet reconnu compatible. Les [hypothèses de la R04](R04/ISS-guide.md) ne garantissent pas la survie sur Vénus.

## Vérifications en jeu du 12 décembre 2026

Space Engineers 1.211.019 a créé les quatre grilles de la copie Venera. Le premier relevé, après remplissage des pièces, a donné les résultats suivants.

| Mesure | Observation |
|---|---|
| Air | 28 évents sur 28 à au moins 99 % dans la station. Les neuf évents des capsules indiquaient 100 %. |
| Réserves de station | 295 243 L d'O₂, 1 000 000 L d'H₂ et 36 MWh. |
| Production solaire | 506 panneaux fonctionnels, 69,49 MW disponibles à cet instant. La puissance varie avec l'éclairage. |
| Caméras | 54 actives sur la station. Les deux postes ont conservé leurs 54 raccourcis et les trois pilotes leurs quatre vues chacun. |
| Capsules Venera | Trois amarrages vérifiés dans les deux sens, quatre boutons par baie, 66 322 kg par capsule chargée sans occupant. |

Le secteur écrit par le jeu conserve Val dans Unity, avec son inventaire et les deux repères GPS. Au rechargement, le mod a retrouvé les quatre grilles et les trois amarrages. Unity était étanche à 97,1 % d'O₂ et 20 °C, les 27 autres évents de station indiquaient au moins 99 %. La combinaison avait environ la moitié de sa charge. Rejoindre le kit de survie de Destiny pour la recharger.

Les jauges supplémentaires de sommeil, de nourriture et d'eau affichaient zéro, y compris avant le transfert. Le stock a été contrôlé dans les conteneurs. La consommation réelle à sept, le départ en équipage et les 24 h de survie restent à éprouver.

**Largage terrestre.** Une copie d'Aurore en configuration standard, de 65 548 kg sans équipage, a été lâchée à 1 100 m sur EarthLike, moteurs coupés. Les dix voiles se sont déployées automatiquement autour de 1 000 m. Après environ 130 s, la grille était immobile avec 1 313 blocs sur 1 313, sans dégâts signalés. Les quatre patins détectaient le sol. La descente atteignait encore 7,35 m/s entre 15 et 4 m. Pour une descente pilotée, conserver le freinage à l'hydrogène et viser 1 m/s au contact, en particulier avec les passagers et le fret de Venera. Le test ne couvre ni l'approche depuis l'espace ni un sol incliné.

## Construction et vérifications reproductibles

Le générateur lit les coordonnées locales R04 en mètres et les définitions installées. L'ensemble compte 6 385 blocs sur la grande grille et 1 313 sur chacune des petites. Les 555 jonctions de base et des hangars sont complétées par neuf jonctions de service. Les 21 écrans de circulation complètent les trois écrans des laboratoires. Les panneaux solaires sont fixes.

Le préfabriqué standard du dépôt et le blueprint **ISS R04 - DonJ** utilisent les blocs natifs. Pour la copie Venera, quatre emplacements sont affectés à Plant and Cook et les provisions sont complétées pour Eat. Drink. Sleep. Repeat!. Les interverrouillages et la programmation des écrans nécessitent le mod DonJ. La commande de déploiement ajoute les quatre grilles ensemble et vérifie chaque paire de prises. Un collage manuel en mode créatif peut demander de reconnecter des vaisseaux.

Depuis la racine du dépôt, sur le PC équipé du jeu et des deux mods alimentaires, les commandes suivantes préparent les fichiers et les contrôles.

```powershell
python -B tools/iss/game_prefab.py --mod
python -B tools/iss/earth_test.py
python -B -m unittest discover -s tools/iss -p "test_*game*.py"
python -B tools/iss/test_bay_controls.py
python -B tools/iss/test_earth_test.py
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File tools/iss/validate_sbc.ps1
dotnet test tests/DonJThermal.CoreTests -c Release --filter "FullyQualifiedName~Iss"
dotnet build DonJThermalSurvival.csproj -c Release
python -B tools/iss/install_game.py
```

La dernière commande simule l'installation. L'option `--install` installe les fichiers ISS et prépare la copie si elle n'existe pas. Les manifestes restent dans `artifacts/iss`. Le script refuse de remplacer un monde existant non reconnu. Pour vérifier le premier enregistrement à bord d'Unity, utiliser `python -B tools/iss/check_save.py` avant tout déplacement ou modification du chargement. Les traces du moteur portent le préfixe `[DonJ ISS]`. Les mesures de largage utilisent le préfixe `[DonJ ISS DROP]` dans un monde distinct.
