# Vénus

Le générateur de planète est `DonJVenus`. Les grands reliefs proviennent du produit Magellan GTDR de la NASA. Les matériaux, les petites fractures et l'apparence du ciel sont des restitutions graphiques procédurales inspirées des observations. Ils ne constituent pas une carte mesurée des couleurs ou des pierres de toute la planète.

## Utiliser les ressources

1. Copiez le dossier `Mod` complet dans votre mod local après application du patch. Les neuf textures DDS de `Textures/DonJVenus/Surface` font partie de la livraison.
2. Chargez une copie du monde avec le mod activé et créez une nouvelle planète `DonJVenus` depuis le menu de création de planètes. Le diamètre de référence conseillé est 120 km.
3. Gardez une densité graphique de détails/de l'herbe supérieure à zéro pour afficher les petits galets. Ce réglage commande aussi les cailloux générés par le moteur.
4. Vérifiez le sol à pied, les rochers à moyenne distance, puis les nuages depuis l'espace. Le test doit porter sur une planète nouvellement créée : les voxels et la météo d'une ancienne instance peuvent être conservés dans la sauvegarde.

Le mod ne supprime, ne remplace et ne régénère aucune planète déjà présente. Il ne modifie pas les météos des autres générateurs. Il ne nécessite aucun autre mod de planète ou de textures.

## Surface et géométrie

| Échelle | Ressource | Nature |
| --- | --- | --- |
| Grands reliefs | Six cartes de hauteur de 2048 × 2048 pixels, 16 bits | Altimétrie Magellan reprojetée sur le cube du moteur, sans exagération verticale |
| Relief local | `SurfaceDetail`, motif natif `material_detail_4`, taille 96 m, amplitude maximale 2,5 m | Géométrie procédurale ajoutée par le moteur |
| Matériaux | `DonJVenusBasalt`, `DonJVenusRegolith`, `DonJVenusHighlands` | Dalles polygonales, grains et fractures ; teintes minérales sombres |
| Petits galets | `FoliageType=1`, textures du matériau correspondant | Géométrie décorative native dépendant des réglages graphiques, sans collision individuelle |
| Rochers | Six collections de volumes voxel pierre/lune, retexturés | Rochers physiques, destructibles et exploitables comme pierre |

Les rochers physiques sont distribués par les secteurs natifs de 200 m. Leur nombre nominal varie selon le matériau : environ 2,4 à 6,7 par secteur de 200 × 200 m. Les grands blocs sont beaucoup plus rares que les petits. Les cailloux décoratifs proches complètent cette répartition sans ajouter autant d'entités physiques.

Les neuf textures de surface font chacune 2048 × 2048 pixels et comprennent douze niveaux de détail jusqu'à 1 × 1 pixel. Les couleurs et l'occlusion sont stockées en BC7 sRGB, les normales en BC7 linéaire. Les canaux de métal et d'émission sont nuls. Les mipmaps sont calculées sans prémultiplication des canaux physiques par l'alpha, en lumière linéaire pour les couleurs et avec renormalisation des normales.

La résolution du produit Magellan source est d'environ 4,64 km sur Vénus réelle. Il ne permet pas de localiser des cailloux ou des cassures centimétriques. Les structures fines sont donc explicitement procédurales. Le détail natif est périodique et dépend de la pente ; un plan mathématiquement horizontal ne reçoit pas ce déplacement particulier. Les textures et les galets couvrent aussi les plaines.

## Atmosphère et lumière

`DonJVenusHaze` est une météo native persistante propre au générateur. Elle donne une brume ambrée, réduit la lumière directe et atténue le fond du ciel. Elle n'ajoute ni pluie, ni foudre, ni dégâts météorologiques. Ses multiplicateurs de température et d'oxygène restent neutres pour le modèle thermique du mod.

Les deux couches nuageuses correspondent aux hauteurs physiques de 50 et 70 km à l'échelle de la planète. Le shader natif atténue les nuages près de la caméra ; la météo persistante complète donc la couverture visuelle au sol. Les couleurs et coefficients du rendu constituent un étalonnage graphique à vérifier en jeu, pas une simulation spectrale complète de l'atmosphère vénusienne.

Les panoramas Venera montrent des dalles et des sols basaltiques sous un éclairage qui filtre fortement le bleu. Une teinte du sol observée sur une image ne correspond pas directement à sa couleur sous une lumière blanche. Cette restitution utilise des matériaux sombres et une illumination jaune ambrée.

## Reconstruire et contrôler

Les ressources prêtes à utiliser sont incluses. Python et les dépendances suivantes servent seulement à les reconstruire ou à exécuter leurs tests.

```bash
python -m pip install -r tools/venus-assets-requirements.txt
python tools/build_venus_assets.py --source artifacts/venus/gtdr_sinus.img --download
python -m unittest discover -s tests -p 'test_venus_*.py' -v
dotnet test tests/DonJThermal.CoreTests/DonJThermal.CoreTests.csproj -c Release -p:RestoreLockedMode=true
```

Le générateur vérifie la taille et l'empreinte SHA-256 du produit NASA avant de l'utiliser. Le fichier `Mod/Data/PlanetDataFiles/DonJVenus/provenance.json` décrit les données d'origine, les procédés de restitution et l'empreinte de chaque ressource produite. Les tests hors moteur ne remplacent pas un chargement et un contrôle visuel dans Space Engineers.

## Références

- [NASA PDS : produit Magellan GTDR](https://pds-geosciences.wustl.edu/mgn/urn-nasa-pds-magellan_gxdr/data/sinusoidal/gtdr_sinus.xml)
- [NASA : nature de la surface dans les panoramas Venera](https://ntrs.nasa.gov/citations/19840015391)
- [NASA : panorama couleur de Venera 13 et limites de restitution](https://nssdc.gsfc.nasa.gov/imgcat/html/object_page/v13_vg261_262.html)
- [Keen : définitions des matériaux voxel et textures](https://spaceengineers.wiki.gg/wiki/Modding/Reference/SBC/VoxelMaterial_Definition)
- [Keen : exigences des ressources graphiques](https://spaceengineers.wiki.gg/wiki/Modding/Reference/Assets)
- [Keen : définition du générateur de planète](https://spaceengineers.wiki.gg/wiki/Modding/Reference/SBC/PlanetGenerator_Definition)
