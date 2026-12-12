# Vénus

Dans le menu de création de planètes, choisissez **Venus**, sans accent, et un diamètre de **120 km**. Ce nom correspond à l’unique générateur public `DonJVenusReliefs`. Installez le [mod complet sur une copie de monde](../README.md#installer-sur-une-copie-de-monde), puis créez une nouvelle planète pour découvrir les cartes et la météo de cette version.

Les générateurs historiques `DonJVenus` et `DonJVenusRelief` sont masqués dans le menu. Leurs définitions et leurs cartes restent dans le mod pour les sauvegardes. Les textures et collections de rochers partagées peuvent changer d’apparence.

**Partie existante avec `DonJVenusReliefs`** — Le moteur relit les cartes du mod au chargement. Les remplacer directement peut déplacer le terrain sous une construction. Le [mode de copie protégée](#préparer-une-copie-protégée) conserve une seule Venus à sa position actuelle et laisse l’installation précédente en place.

## Explorer les dix sites

À proximité de **Venus**, saisissez `/djvenus` dans le chat. La commande ajoute des repères temporaires au GPS local. Chaque point vise le terrain de votre planète. Les positions des atterrisseurs sont approximatives et les repères servent à s’orienter, sans garantir une zone d’atterrissage plane.

| Repère | Paysage à rechercher |
| --- | --- |
| Maxwell Montes | Chaînes de montagnes d’Ishtar Terra |
| Devana Chasma | Fossé tectonique de Beta Regio |
| Maat Mons | Volcan bouclier, caldeira et convection renforcée |
| Ovda Regio | Plateaux fracturés d’Aphrodite Terra |
| Alpha Regio | Crêtes entrecroisées |
| Diana Chasma | Vallée tectonique |
| Lakshmi Planum | Plaine volcanique d’altitude |
| Cléopâtre | Cratère d’impact du massif de Maxwell |
| Venera 13 | Zone d’atterrissage estimée, dalles et régolithe |
| Venera 14 | Zone d’atterrissage estimée, plaine basaltique |

Sur l’ancienne **Vénus — Relief**, la même commande conserve les quatre repères d’origine.

## Du relief mesuré au sol sous les pieds

Les six faces du cube planétaire utilisent des cartes de hauteur sur 16 bits et des cartes de matériaux de **2 048 × 2 048 pixels**, avec un facteur vertical régional de **1**. À 120 km de diamètre, 1 km sur la vraie Vénus représente environ 9,9 m en jeu. Les grands reliefs gardent donc leurs proportions et les plaines restent étendues.

- Le [produit Magellan GTDR](https://pds-geosciences.wustl.edu/mgn/urn-nasa-pds-magellan_gxdr/data/sinusoidal/gtdr_sinus.xml) donne les altitudes à l’échelle de la planète. La [mosaïque stéréoscopique du PDS](https://pds-geosciences.wustl.edu/missions/magellan/stereo_topography.htm) complète les zones couvertes. Le générateur moyenne les échantillons valides par groupes de 3 × 3 sur la grille de 600 m et raccorde progressivement leurs bords au GTDR.
- La [mosaïque radar C3-MIDR à 2 025 m/pixel](https://astrogeology.usgs.gov/search/map/venus_magellan_global_c3_mdir_mosaic_2025m) permet d’orienter les rides. Les variations de luminosité du radar dépendent des conditions d’observation et des propriétés du sol. Le générateur utilise leurs directions locales et écarte les données absentes.
- Le catalogue [Venus GIS 1.1, Henrik Hargitai, 2026](https://zenodo.org/records/18943246), sous [licence CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), est reprojeté, filtré et combiné aux mesures Magellan. Les couches proviennent notamment d’Ivanov et Head pour les unités géologiques, de Price pour les coronae, de Hahn et Byrne pour 849 édifices volcaniques, de Crumpler pour 97 caldeiras et de Schaber et ses collègues pour 961 impacts. Ces 961 entrées sont celles du fichier utilisé. Le [catalogue USGS](https://www.usgs.gov/centers/astrogeology-science-center/science/venus-magellan-impact-crater-database) en décrit 967.
- Les [pentes radar GSDR](https://pds-geosciences.wustl.edu/missions/magellan/gxdr/) servent à estimer la rugosité. Le générateur les combine à l’altitude, à la pente locale et à la courbure pour répartir huit sols. Il distingue le basalte, le régolithe, les hautes terres, les coulées refroidies, les éboulis, les terrains plissés appelés tesserae, la caldeira et les escarpements.
- Les [panoramas Venera](https://ntrs.nasa.gov/citations/19840015391) inspirent les dalles polygonales, leurs cassures, les graviers et les dépôts de poussière. Ces petits détails sont procéduraux. Les données orbitales ne permettent pas de situer chaque pierre. Le moteur ajoute aussi un relief local dépendant de la pente, avec le motif `material_detail_4` sur 96 m et une amplitude maximale de 2,5 m.

### Comment lire les reliefs

Le générateur amplifie jusqu’à **2,5 fois** les écarts locaux à l’altitude du voisinage. La force dépend du contexte géologique et de la rugosité. Des détails procéduraux complètent les plis croisés des tesserae, les flancs des fossés et les fronts de lave. Les variations sont recentrées pour conserver les grandes altitudes. Dans les escarpements, les marches de plus de 45° entre deux échantillons sont réparties localement.

La taille d’un pixel au sol varie selon sa position sur le cube. Un édifice de moins de cinq pixels de diamètre influence les matériaux sans recevoir de profil géométrique individuel. Pour les autres, la dépression déjà mesurée est prise en compte. Les profondeurs et le dessin précis des éjectas restent des estimations. [Cléopâtre](https://science.nasa.gov/photojournal/venus-maxwell-montes-and-cleopatra-crater/) reçoit un double anneau et une profondeur cible de 2,5 km réels. La [caldeira de Maat](https://www.sciencedirect.com/science/article/pii/S0019103516301993) mesure environ 26 × 30 km. Son centre est placé à 0,9° N et 194,6° E, près du [sommet relevé par l’ESA](https://archives.esac.esa.int/psa/ftp/VENUS-EXPRESS/VRA/VEX-V-VRA-1-2-3-EXT2-0527-V1.0/DOCUMENT/VRA_DOC/VEX-VRA-IGM-MA-3005.PDF#page=163). Le repère GPS, les panaches et la chaleur locale utilisent ce même centre.

![Huit profils d’altitude de 1 600 m sur les cartes de Venus avant et après refonte](images/venus-magellan-profils.svg)

Ces coupes comparent les hauteurs des cartes à 120 km de diamètre. Le détail ajouté en jeu, les rochers et les modifications des joueurs sont exclus. L’axe vertical du graphique est amplifié pour faciliter la lecture.

Réglez la densité graphique des détails et de l’herbe au-dessus de zéro pour voir les galets décoratifs. Ils n’ont pas de collision individuelle. Les rochers physiques sont destructibles. Leur densité varie selon le matériau et la pente, avec environ 1,4 à 8,8 rochers par secteur de 200 × 200 m entièrement admissible.

## Quitter Venus

Le champ naturel conserve **0,904 g au sol**, soit environ **8,87 m/s²**. Sur une planète de 120 km, il s’arrête à environ **79 962 m du centre**, entre 19,84 et 19,99 km au-dessus du terrain naturel. C’est un réglage de jouabilité. La [loi de décroissance de Space Engineers](https://spaceengineers.wiki.gg/wiki/Modding/Reference/SBC/PlanetGenerator_Definition) utilise un exposant de **10,15**. Le rayon de coupure diminue avec le diamètre de la planète. Une autre source de gravité peut toujours agir au-delà de cette distance.

## Couleurs, météo et chaleur

De jour, la lumière vise un **jaune soufre** à l’horizon, plus clair en altitude. Les roches gris-brun sous une lampe blanche prennent des nuances brun olive. Le [panorama couleur de Venera 13](https://nssdc.gsfc.nasa.gov/imgcat/html/object_page/v13_vg261_262.html) aide à interpréter cet éclairage. La palette du mod est une restitution artistique. Les couleurs finales dépendent aussi de l’exposition et de la diffusion du moteur.

La météo persistante `DonJVenusReliefsHaze` adoucit les ombres. La brume varie lentement avec la position, l’heure et l’altitude. En plaine, le calcul vise moins de 5 % de voile à 25 m et environ 65 à 76 % à 1 km. Ces valeurs décrivent le mélange des couleurs, sans imposer de coupure de visibilité. La météo n’ajoute ni pluie, ni foudre, ni dégâts et laisse neutres les multiplicateurs d’oxygène, de température et de production électrique.

Depuis l’orbite, les trois nappes de couleur crème visent une couverture dense et peu contrastée, inspirée de [Venus Express en lumière visible](https://www.esa.int/Science_Exploration/Space_Science/Venus_Express/The_light_and_dark_of_Venus). Elles dérivent vers l’ouest à des vitesses différentes. Les altitudes de **48, 57 et 70 km** correspondent à environ **476, 565 et 694 m** au-dessus du rayon moyen d’une planète de 120 km. La brume locale prend le relais quand le moteur estompe les nappes à proximité de la caméra.

Les ondulations ordinaires sont des voiles animés visibles à angle rasant, jusqu’à 34 m de distance et à moins de 24 m au-dessus du terrain. L’effet se renforce près de Maat Mons, où quelques évents émettent des panaches diffus. Ces voiles laissent les contours de l’arrière-plan en place.

Pour essayer la **réfraction expérimentale**, tapez `/djvenus refraction` près de **Venus**. Répétez la commande pour la désactiver. Le prototype est désactivé au chargement du monde. Il utilise jusqu’à trois maillages locaux sans physique ni sauvegarde et vise à déformer le décor à travers l’air chaud. Son comportement derrière une vitre et la stabilité des contours restent à vérifier en jeu.

Les effets visuels ne modifient pas la consommation de la combinaison. Le modèle thermique conserve la variation physique de température et de pression avec l’altitude et l’anomalie locale de Maat Mons. La tenue renforcée peut ralentir la surchauffe tant que la batterie alimente le refroidissement.

## Taille des ressources

Les huit matériaux voxel et les deux ensembles de textures de survol partagés utilisent chacun trois textures DDS de **2 048 × 2 048 pixels** en BC7, avec douze niveaux de détail. Les cartes de couleur et d’occlusion utilisent le sRGB et les normales restent linéaires. Les neuf textures des nuages font **4 096 × 2 048 pixels** en BC3 avec treize niveaux. Ces deux ensembles occupent environ **160 Mio et 96 Mio sur disque**. La mémoire vidéo réellement utilisée dépend du moteur et des réglages. Les données brutes de la NASA ne servent qu’à la reconstruction.

## Reconstruire les ressources

Les ressources du dossier `Mod` sont prévues pour un usage direct. Pour les reconstruire depuis la racine du dépôt sous Windows avec Python 3.13, utilisez les commandes suivantes.

```powershell
py -3.13 -m pip install -r tools/venus-assets-requirements.txt
py -3.13 tools/venus_magellan.py --download
py -3.13 tools/venus_volcanic_surface.py --output Mod
py -3.13 tools/venus_reliefs_clouds.py
py -3.13 tools/build_venus_convection.py
```

Le premier téléchargement récupère environ **3,34 Go** dans `artifacts/venus-maps`. Le générateur vérifie les tailles et empreintes des cinq sources et réutilise les fichiers présents. Une fois le cache complet, omettez `--download` pour reconstruire hors ligne. Le manifeste `Mod/Data/PlanetDataFiles/DonJVenusReliefs/provenance.json` indique la résolution, les sources et les empreintes des cartes.

Le client 1.211.019 charge les faces de 4 096 pixels mais signale la désactivation de ses optimisations sur les six faces. La construction de l’arbre spatial exige une dimension de 8 × 4ⁿ. La version livrée utilise 2 048 pixels, soit 8 × 4⁴, avec les cinq sources. La simplification du maillage suit les trois niveaux de détail du profil de Mars installé. Cette contrainte concerne le terrain. Les nuages gardent leur définition de 4 096 × 2 048 pixels.

Pour vérifier les ressources et le modèle thermique hors moteur, lancez les tests depuis la racine du dépôt.

```powershell
py -3.13 -m unittest discover -s tests -p 'test_venus_*.py' -v
dotnet test tests/DonJThermal.CoreTests/DonJThermal.CoreTests.csproj -c Release -p:RestoreLockedMode=true --filter 'FullyQualifiedName~Venus'
```

Le test `dotnet run --project tests/DonJThermal.VenusGameContracts -c Release` vérifie aussi la gravité sur les bibliothèques du jeu installé. Pour régénérer le graphique à partir des deux versions, exécutez `py -3.13 tools/venus_profiles.py --before "chemin/vers/les/anciennes/cartes/DonJVenusReliefs"`.

## Préparer une copie protégée

Cette procédure concerne les mondes locaux contenant une seule Venus de 120 km du générateur `DonJVenusReliefs`. Sauvegardez la partie et quittez le jeu. **Conservez le dossier complet de l’ancien mod avant de le remplacer.** Le fichier voxel de la sauvegarde ne suffit pas pour retrouver le terrain sous les bases.

Dans le nouveau dossier extrait, [générez le HUD à l’étape 2](../README.md#installer-sur-une-copie-de-monde). Depuis la racine du projet, installez les dépendances et préparez la copie. Par défaut, l’outil lit les anciennes cartes dans `%APPDATA%\SpaceEngineers\Mods\DonJThermalSurvival`.

```powershell
py -3.13 -m pip install -r tools/venus-assets-requirements.txt
py -3.13 tools/venus_world.py --source "chemin/vers/la/sauvegarde"
```

Si vous avez déjà remplacé le mod, ajoutez `--legacy-mod "chemin/vers/la/copie/DonJThermalSurvival"` à la seconde commande. Les cartes doivent correspondre à leur manifeste. Quand des sites sont à protéger, l’outil refuse de poursuivre si les deux dossiers contiennent les mêmes cartes.

Le dossier de sortie `artifacts/venus-world` doit être inédit. Un autre emplacement peut être choisi avec `--output`. L’outil produit une sauvegarde **Monde vide - Venus Magellan**, son mod local **DonJThermalSurvivalVenusMagellan** et un rapport de migration. Copiez le contenu de `Mods` dans le dossier des mods locaux et celui de `Saves` dans le dossier des mondes du même profil. La copie référence déjà le bon mod. **N’activez pas les deux dossiers du mod simultanément dans un monde.**

Le fichier voxel original reste identique. Uniquement dans les cartes de cette installation, le sol et les indices de matériaux historiques sont conservés à 250 m autour des cellules travaillées et des blocs proches de la surface. Le raccord s’étend sur 500 m supplémentaires. Les hauteurs se fondent progressivement et les indices des matériaux restent discrets. L’identité de la planète, sa position, ses inventaires et les données de survie sont conservés. Le secteur de la copie reçoit la nouvelle décroissance de gravité. Si le cache binaire est absent ou incompatible, le premier chargement peut demander la lecture du secteur XML pour le reconstruire.

## Contrôler le rendu en jeu

La recette visuelle reste à faire sur le paquet exact. Les captures historiques du dépôt montrent la planète précédente.

1. Créez **Venus** à 120 km sur une copie de monde. En orbite, observez le disque de jour et en croissant. Descendez puis remontez en cherchant les raccords, les changements brusques de brume et les trous dans les nuages.
2. Saisissez `/djvenus`. Comparez à pied les dalles près de Venera, un escarpement de Devana et un panorama de Maxwell. Vérifiez la lisibilité du HUD, le premier plan sous une lampe blanche et la visibilité des reliefs lointains en journée puis de nuit.
3. À Maat Mons, visez le bord d’un rocher à quelques dizaines de mètres. Comparez les voiles seuls puis la réfraction expérimentale activée et désactivée. Contrôlez les contours, les vitres, le cockpit et la fluidité. En quittant la planète, vérifiez que la brume et les effets locaux disparaissent.
4. En sortie de vallée et au-dessus d’un sommet, vérifiez l’attraction à 19 km et son absence à 20 km, loin de toute autre source de gravité.
5. Comparez la fluidité sur le même trajet et avec les mêmes réglages graphiques. Les seuils de régression visés sont de 5 % sur le temps d’image médian et de 10 % au 95e centile. Contrôlez aussi les changements de niveau de détail, le forage et les collisions.
6. Sauvegardez et rechargez. Vérifiez aussi sur des copies d’anciens mondes que leurs constructions et excavations demeurent en place.

## Références techniques

- [Keen — Définition du générateur de planète](https://spaceengineers.wiki.gg/wiki/Modding/Reference/SBC/PlanetGenerator_Definition)
- [Keen — Définition des matériaux voxel et textures](https://spaceengineers.wiki.gg/wiki/Modding/Reference/SBC/VoxelMaterial_Definition)
- [Keen — Exigences des ressources graphiques](https://spaceengineers.wiki.gg/wiki/Modding/Reference/Assets)
