<div align="center">
  <h1>DonJ Thermal Survival</h1>
  <p><strong>La survie thermique dans Space Engineers 1</strong></p>
  <img src="docs/images/venus-cover.webp" width="100%" alt="Un astronaute domine une plaine de basalte sous la brume ambrée de Vénus.">
  <p><sub>Illustration conceptuelle de Vénus</sub></p>
  <p>
    <strong><a href="https://github.com/Donj63000/DonJThermalSurvival-Space-Engineers-Mod/archive/refs/heads/main.zip">Télécharger le mod</a></strong>
    · <a href="#installer-sur-une-copie-de-monde">Installation</a>
    · <a href="#v%C3%A9nus">Vénus</a>
    · <a href="#r%C3%A9gler-un-monde">Réglages</a>
  </p>
</div>

## En jeu

- **Surveillez votre température.** Le HUD affiche en °C l’air, la surface estimée, l’équilibre passif, la combinaison et le corps.
- **Gérez la batterie de la combinaison.** Elle alimente le chauffage et le refroidissement. Une fois la charge épuisée, les échanges passifs continuent et la température corporelle évolue progressivement.
- **Explorez Vénus.** Choisissez **Venus** dans le menu des planètes puis tapez `/djvenus` à proximité pour situer treize sites, des plaines de Venera aux crêtes de Maxwell Montes. Utilisez `/djvenus volcans` pour trouver les fumerolles proches et un grand panache.

## Installer sur une copie de monde

La version de référence est **Space Engineers 1.211.019 sur Steam (build 26815036)**, en **Survie locale** avec le HUD standard. Le multijoueur et le serveur dédié restent à valider. [Relevé de validation](docs/Validation.md)

> [!IMPORTANT]
> Votre monde contient déjà une planète `DonJVenusReliefs` ? Conservez le dossier complet de l’ancien mod. Après l’étape 2, suivez le [guide de copie protégée](docs/Venus.md#préparer-une-copie-protégée) avant de remplacer les cartes installées.

1. **Téléchargez et extrayez [l’archive ZIP de main](https://github.com/Donj63000/DonJThermalSurvival-Space-Engineers-Mod/archive/refs/heads/main.zip).** Elle contient les cartes de Venus dans `Mod/Data/PlanetDataFiles/DonJVenusReliefs`. Les [versions numérotées](https://github.com/Donj63000/DonJThermalSurvival-Space-Engineers-Mod/releases) peuvent être plus anciennes.
2. **Générez le HUD** depuis PowerShell 7, à la racine du dossier extrait. Ajustez `$jeu` si votre bibliothèque Steam se trouve ailleurs.

   ```powershell
   $jeu = 'C:\Program Files (x86)\Steam\steamapps\common\SpaceEngineers'
   pwsh -NoProfile -File .\tools\Build-HudOverride.ps1 -GameRoot $jeu -GameVersion '1.211.019'
   ```

3. **Installez le mod.** Copiez le contenu du dossier `Mod` dans `%APPDATA%\SpaceEngineers\Mods\DonJThermalSurvival`. Vérifiez que `Data\Hud\Default.sbc` et `Data\Scripts` se trouvent sous `DonJThermalSurvival`. Le jeu compile les scripts C# au chargement. [Guide des mods locaux de Keen](https://www.spaceengineersgame.com/modding-guides/modding/)
4. **Activez le mod en Survie.** Créez un monde de test ou utilisez **Enregistrer sous** pour créer une copie d’une sauvegarde. Sélectionnez **Survie**, ajoutez `DonJThermalSurvival` aux **Mods** actifs et chargez le monde. [Écran de chargement dans le wiki officiel](https://spaceengineers.wiki.gg/wiki/Load_screen)
5. **Vérifiez le HUD.** Le panneau thermique et l’indicateur d’oxygène doivent apparaître. Passez du Soleil à l’ombre pour observer la variation du rayonnement direct et la réaction progressive de la combinaison et du corps.

DonJ Thermal Survival est un mod indépendant pour *Space Engineers*, jeu de Keen Software House. Le générateur adapte localement la définition du HUD standard de Keen. [Conditions de Keen](https://www.spaceengineersgame.com/eula/)

## Vénus

Dans une copie de monde, créez **Venus** avec un diamètre de **120 km**. C’est la seule entrée publique du mod pour cette planète. Son identifiant interne est `DonJVenusReliefs`. Les anciens générateurs `DonJVenus` et `DonJVenusRelief` restent disponibles pour charger les sauvegardes. Le mod conserve leurs terrains et peut actualiser l’apparence de leurs matériaux partagés.

Les grandes altitudes suivent les mesures de Magellan. Les crêtes de Maxwell, les failles de Devana et les plis des tesserae sont accentués localement. Les tracés de Venus GIS guident les rides de compression, les vallées, les coulées et les cratères. Au sol, des dalles de basalte fissurées et des éclats anguleux se détachent sous une lumière jaune doré. Plus dense dans les fossés, la brume révèle plusieurs lignes de crêtes avant de s’éclaircir sur les hauts plateaux.

La gravité vaut **0,904 g au sol** et cesse avant **20 km d’altitude** pour une Venus de 120 km. Si votre monde contient déjà `DonJVenusReliefs`, utilisez la [copie protégée](docs/Venus.md#préparer-une-copie-protégée) pour appliquer la nouvelle gravité et préserver le terrain autour des bases et des excavations. Le remplacement direct du mod peut déplacer le sol et laisser l’ancienne gravité en mémoire dans la sauvegarde.

> [!TIP]
> Pour voir les petits galets, réglez la densité graphique des détails et de l’herbe au-dessus de zéro. Près de Maat Mons, regardez le sol à angle rasant pour observer les ondulations de chaleur. La commande locale `/djvenus refraction` active ou désactive un essai de déformation du décor, désactivé par défaut.

[Guide de Vénus, sources et limites du rendu](docs/Venus.md) · [Comparer huit profils de terrain avant et après la refonte](docs/images/venus-magellan-profils.svg)

### Combinaison renforcée Vénus

En mode Survie, ouvrez le vestiaire d’une salle médicale et sélectionnez **Combinaison renforcée Vénus** dans la liste des modèles de personnage. [Vestiaire de la salle médicale](https://spaceengineers.wiki.gg/wiki/Modding/Reference/Blocks/MedicalRoom)

![Nouvelle combinaison renforcée Vénus, vue de face et de dos dans Blender.](docs/images/tenue-venus-studio.webp)

Le rendu Blender montre la nouvelle visière panoramique dorée, les coques en céramique et le double radiateur dorsal. Les voyants du sac et l’écran au poignet sont décoratifs. Consultez le HUD pour suivre la batterie et les températures.

La [photo](docs/images/tenue-renforcee-venus.webp) et la [vidéo en jeu (MP4, 20 s)](docs/videos/tenue-renforcee-venus.mp4) montrent l’ancienne tenue. Ces images et les captures ci-dessous datent d’une version antérieure de la planète. Le rendu de la nouvelle tenue et de **Venus** reste à vérifier dans Space Engineers.

- **Protection thermique.** La coque chauffe plus lentement et transmet moins de chaleur au corps. Le refroidissement actif peut retirer jusqu’à **800 W** de chaleur corporelle. Quand la batterie est vide, le refroidissement s’arrête et la surchauffe reste possible.
- **Batterie.** La réserve simulée vaut **800 Wh par défaut**, soit huit fois celle de la tenue standard. Un changement de tenue conserve l’énergie disponible dans la limite de la nouvelle capacité, ce qui peut modifier le pourcentage affiché.
- **Déplacements.** La marche avant est limitée à **1,8 m/s**. La course, le sprint, le saut et le jetpack sont désactivés.

### Captures en jeu

| À pied et en vue subjective | À pied et en vue extérieure |
| :---: | :---: |
| ![Le HUD affiche 39,5 °C pour le corps et une alerte de surchauffe sur Vénus.](docs/images/venus-hud.webp) | ![Un astronaute en combinaison se tient sur le terrain rocheux de Vénus.](docs/images/venus-surface.webp) |
| **Vénus depuis l’espace** | **Croissant de Vénus face au Soleil** |
| ![Le disque de Vénus, éclairé à gauche, se détache sur le ciel étoilé.](docs/images/venus-espace.webp) | ![Vénus en croissant à droite et le Soleil à gauche.](docs/images/venus-croissant.webp) |

## HUD et combinaison

### Lire le HUD

Dans la position par défaut, le panneau est ancré près du bord gauche avec les mesures sur une seule colonne. La température corporelle et sa tendance sont en tête. La jauge couvre **34 à 40 °C**, avec une zone normale de **36 à 38 °C**. Son curseur s’arrête aux extrémités, tandis que le chiffre continue à afficher la température mesurée. Le fond est plus marqué lors d’une alerte. L’accent est cyan en situation normale, ambre pour une alerte ou une batterie vide et rouge en cas de danger. Le texte en bas précise l’état de régulation et l’alerte éventuelle.

| Indication | Signification |
| --- | --- |
| Air | Température du gaz présent, qu’il soit respirable ou non. Dans le vide, le panneau indique `Air : absent · Vide`. |
| Surface | Température estimée de la surface touchée en priorité, sinon du terrain planétaire proche. |
| Équilibre passif | Température estimée à laquelle une enveloppe ayant les propriétés extérieures de la combinaison équilibrerait les échanges avec l’environnement. |
| Combinaison | Température moyenne de l’enveloppe extérieure. |
| Corps | Température interne simulée, affichée au dixième de degré. |
| Intérieur | Température de la pièce ou de la cabine reconnue comme entretenue. |

La combinaison réelle peut rester éloignée de cet équilibre théorique grâce à son inertie, à ses échanges avec le corps et à la régulation électrique. Le panneau indique aussi l’exposition au Soleil, la tendance du corps et l’état de régulation. Une alerte signale un refroidissement sous 36 °C ou une surchauffe au-dessus de 38 °C. Les dégâts augmentent progressivement sous 35 °C ou au-dessus de 39 °C, avec un plafond de 2 points par seconde de simulation. Ces seuils sont des règles de jeu.

### Changer de tenue à l'intérieur

Un changement effectif de modèle de combinaison dans un abri entretenu remplace la température de l'ancienne enveloppe par celle de la pièce, soit **20 °C par défaut** selon `ShelterTemperatureC`. La température du corps, les dégâts accumulés et la batterie restent suivis normalement. Sans changement de modèle, la combinaison conserve sa chaleur et refroidit progressivement.

Le contrôle utilise les deux observations serveur encadrant le changement, espacées de 0,5 seconde. Toutes deux doivent confirmer une pièce étanche et suffisamment pressurisée avec une ventilation en fonctionnement, ou une cabine reconnue comme entretenue. Un état d'abri provisoirement conservé en cache ne suffit pas. Changer de modèle dehors puis rentrer ne déclenche pas de remise à température différée.

Une couleur différente ne constitue pas un nouveau modèle. Les skins Steam qui conservent le même modèle de personnage ne déclenchent pas ce remplacement. Le premier relevé après chargement, reconnexion ou réapparition sert uniquement de référence et ne remet pas les températures restaurées à zéro. Le contrôle réutilise la simulation autoritaire et le réseau existants ; le comportement complet du vestiaire et du multijoueur reste à vérifier dans le jeu.

## Profils climatiques

Les valeurs du tableau sont des références de jeu à l’équateur, au niveau du rayon moyen et sans correction météorologique. Hors Vénus, la température du terrain suit l’éclairement en quatrième puissance des kelvins. Celle de l’air suit une interpolation plus douce. Le gradient du sol dépend de l’élévation du terrain et celui de l’air de l’altitude du personnage. Une ombre locale coupe aussitôt le flux direct sur la combinaison.

| `SubtypeId` | Air nuit / jour (°C) | Surface nuit / jour (°C) | Flux local (W/m²) |
| --- | ---: | ---: | --- |
| `EarthLike` | +5 / +25 | 0 / +45 | 1 361 |
| `Mars` | −83 / −13 | −93 / +17 | 586 |
| `Moon` | Calibration gazeuse générique si localement présent | −173 / +127 | 1 361 |
| `Europa` | −200 / −160 | −220 / −140 | 50 |
| `Titan` | −183 / −177 | −185 / −175 | 15 |
| `Triton` | −238 / −233 | −240 / −230 | 1,5 |
| `Pertam` | +15 / +50 | +5 / +80 | 1 361 |
| `Alien` | +5 / +40 | −5 / +65 | 1 361 |
| `DonJVenusReliefs` | ≈ +466 / +466 | ≈ +466 / +466 hors évent | 2 601,3 avant atténuation |
| Profil générique | −30 / +25 | −50 / +50 | 1 361 |

**Venus** utilise par défaut le profil `DonJVenus`. L’altitude détermine la température de l’air, sa pression et sa densité. La température du terrain suit son élévation, avec une anomalie thermique locale à Maat Mons. En survie, les évents actifs chauffent aussi l’air et le sol à courte distance. La ligne **Évent actif** du panneau signale l’exposition. L’assombrissement visuel de la nuit laisse ce profil inchangé.

Une densité positive renvoyée par le jeu suffit à indiquer le gaz. Un identifiant de générateur inconnu utilise `GenericProfile` et affiche « Profil générique ». Le générateur Workshop observé `RSS_Europa` utilise le profil `Europa` en l’absence d’un profil défini sous son propre identifiant. Les références physiques inspirent la calibration de jeu, avec des observations de surface pour Mars, la Lune et Europa. [Mars, relevés autour de Perseverance](https://science.nasa.gov/solar-system/temperatures-across-our-solar-system/) · [Lune, températures de surface](https://science.nasa.gov/moon/facts/) · [Europa, fiche du JPL](https://www.jpl.nasa.gov/press-kits/europa-clipper/quick-facts/)

## Régler un monde

Le mod crée `Storage\DonJThermalSurvival_DonJThermal\ThermalConfiguration.xml` dans le dossier du monde au premier démarrage en Survie. Quittez la partie avant de modifier ce fichier, puis rechargez le monde. Utilisez le point dans les valeurs décimales du XML. Les températures de référence des profils sont en degrés Celsius. Les écarts, les températures suffixées `K` et les coefficients de transfert utilisent les unités indiquées par les noms des champs.

Le paquet contient un [exemple des valeurs initiales](Mod/ThermalConfiguration.example.xml). Pour repartir de ces valeurs, conservez une copie de votre fichier actuel et copiez l’exemple sous le nom `ThermalConfiguration.xml` dans le stockage du monde.

Au premier chargement avec la version 2, le mod vérifie la configuration migrée puis conserve une copie du XML original. Il met à jour les groupes de réglages encore conformes aux paramètres historiques et conserve chaque groupe personnalisé dans son ensemble. Les profils standard manquants sont ajoutés. Le journal indique l’origine de la configuration, les identifiants de générateur rencontrés et les réglages réellement utilisés. `DisableAtmosphericExchange` permet de désactiver les échanges atmosphériques tout en conservant l’indication d’un gaz présent. Ce réglage reprend l’intention des anciens profils personnalisés à `HasAir=false`.

| Paramètres | Valeurs initiales | Effet |
| --- | --- | --- |
| `SuitEnergyEquivalentWh` | 100 Wh | Équivalent choisi pour une barre pleine. Les dépenses réelles du modèle sont converties en fraction de charge. |
| `ShelterTemperatureC`, `ShelterConvectionWm2K` | 20 °C, 5 W/m²/K | Température et coefficient de convection d’un abri entretenu. |
| `MinimumShelterPressure`, `ShelterMemorySeconds` | 0,7, 3 s | Seuil de pression normalisée et durée de conservation du dernier état fiable pendant un recalcul. |
| `MaximumWeatherCorrectionK`, `WeatherAdjustmentScaleK` | 30 K, 25 K par profil | Borne de correction et conversion de l’indice météorologique en écart de température. |
| `ClimateAxisX`, `ClimateAxisY`, `ClimateAxisZ` | `(0, 1, 0)` | Axe climatique utilisé pour calculer la latitude. |
| `UseProfileSolarFlux`, `SolarFluxWm2` | `true`, valeurs locales indiquées pour chaque profil | Les régions d’influence se mélangent continûment. Hors de ces régions, le flux de référence vaut 1 361 W/m². |
| `ConvectionReferenceWm2K`, `DensityReference` | EarthLike 5 W/m²/K, Mars 0,5 W/m²/K. Densité de référence 1 par défaut, 1,2 pour Alien. | La convection naturelle dépend de la racine de la densité relative. Le vent peut renforcer cet échange. |
| `RaycastDistanceMeters`, `PlanetInfluenceFalloffMeters` | 2 000 m, 15 000 m | Portée de référence du terrain affiché et transition du flux solaire local. Le rayonnement d’un corps géométriquement visible reste pris en compte au-delà. |
| `UnconditionedSpaceWallK` | 230 K | Température radiative estimée des parois exposées au vide profond. |
| `HudX`, `HudY`, `HudScale` | 0,02, 0,72, 0,8 | Position et taille. La position par défaut ancre le panneau au bord gauche de la fenêtre, au-dessus des commandes de combinaison. Une position personnalisée indique le coin supérieur gauche souhaité dans la zone sûre du jeu. X et Y sont compris entre 0 et 0,95. La taille est comprise entre 0,35 et 1,5. |

Les profils sont modifiables dans `Profiles` et `GenericProfile`. `AirNightC`, `AirDayC`, `SurfaceNightC` et `SurfaceDayC` fixent les références. Les champs `LatitudeCoolingK`, `LapseKPerKm`, `Max…AltitudeCoolingK` et `WeatherWeight`, déclinés pour l’air et le sol, modulent la réponse locale. `AtmosphericSolarTransmission` et `SkyCoolingK` règlent la transmission solaire et la température radiative du ciel. Gardez les `SubtypeId` uniques et les températures calculées dans les limites du modèle. La [validation de la configuration](Mod/Data/Scripts/DonJThermal/Configuration/ThermalConfiguration.cs) précise les plages autorisées.

`ThermalState0.xml` et `ThermalState1.xml` conservent deux générations de l’état du monde. Chaque entrée associe l’identité du joueur, l’identifiant du personnage et ses deux températures. Quand le corps correspond encore, le mod reprend ses températures enregistrées. Un nouveau corps commence à 37 °C avec une combinaison à 20 °C. Le temps passé hors simulation est ignoré. Si la dernière génération est illisible, le mod peut reprendre la précédente. Si aucune génération n’est exploitable ou si la configuration est invalide, il suspend le suivi et journalise la cause afin de conserver les fichiers disponibles pour récupération.

## Approximations du modèle

- Le terrain suit une estimation macroscopique de l’éclairement. Le calcul actuel omet le retard thermique après le coucher du Soleil. Les températures des grilles et des parois proviennent d’une approximation par le climat local ou par une référence pour les structures dans le vide. Le contact utilise une conductance de 3 W/K.
- En orbite, les planètes contribuent au rayonnement selon leur taille apparente. Une planète entièrement masquée par un corps plus proche est retirée du calcul. Chaque disque visible reçoit une température représentative uniforme et le modèle omet l’occultation partielle entre disques.
- Le flux solaire combine les profils d’influence et la référence spatiale par une convention adaptée à l’échelle de la carte. La transmission du gaz, la météo et l’ombre modulent ensuite le flux reçu.
- Une pièce étanche et suffisamment pressurisée est entretenue si une ventilation en fonctionnement alimente cette même pièce. Une cabine fermée doit être fonctionnelle et suffisamment pressurisée. Une grotte ou une construction ouverte peut faire de l’ombre. Le modèle n’attribue la température intérieure qu’après vérification des conditions d’abri.
- Le corps a une capacité thermique de 245 000 J/K. Pour la combinaison standard, l’enveloppe a une capacité de 12 000 J/K et la régulation prélève jusqu’à 200 W électriques. Le refroidissement rejette vers l’enveloppe la chaleur extraite du corps. À titre d’échelle, une perte corporelle nette et constante de 300 W demande environ 27 minutes pour abaisser le corps de 2 K.
- Le calcul fonctionne côté autoritaire à 2 Hz, avec des sous-pas d’au plus 0,25 seconde. Ce lot couvre le personnage et son environnement immédiat. La thermique détaillée des blocs et bâtiments, les incendies et les saisons orbitales restent hors périmètre.
- Le HUD reçoit ses températures et son flux solaire du serveur. Le protocole v3 exige la même révision des deux côtés.

## Compatibilité et désinstallation

- Le paquet remplace les contrôles thermiques de la définition `HudDefinition/Default`. Un autre mod qui remplace cette même définition peut entrer en conflit. Après une mise à jour du jeu, contrôlez la définition source et régénérez le remplacement avant de réutiliser le paquet. [Diff sémantique du HUD](docs/HudOverride.diff.json)
- Le suivi concerne les personnages compatibles avec le remplacement thermique. Le mod filtre les dégâts natifs de type `Temperature` pour les corps suivis et remplace le facteur de consommation thermique de leur définition. Les dégâts liés à l’oxygène, à la chute ou au combat continuent d’être gérés par le jeu. Une définition partagée peut concerner plusieurs personnages. En cas de facteur inattendu, le mod journalise un conflit et suspend le suivi concerné.
- Pour désinstaller, quittez le monde, retirez `DonJThermalSurvival` de ses mods actifs puis rechargez. Vérifiez le retour de l’indicateur et des mécanismes thermiques natifs. Au déchargement, le mod désactive son filtre et restaure le facteur de consommation si la valeur est encore celle qu’il avait installée. Les fichiers XML du monde peuvent être conservés pour une réinstallation.

## Compiler et vérifier

Le projet de développement utilise **C# 6**, **.NET Framework 4.8** et les analyseurs de mod MDK². Les DLL de référence proviennent du dossier `Bin64` de l’installation Steam. Le projet de tests indépendant du moteur s’exécute sous .NET 8. Depuis la racine du dépôt, avec l’installation Steam par défaut, lancez les commandes suivantes.

```powershell
dotnet build .\DonJThermalSurvival.sln -c Release
dotnet test .\tests\DonJThermal.CoreTests\DonJThermal.CoreTests.csproj -c Release
```

Pour une bibliothèque Steam située ailleurs, transmettez `-p:SpaceEngineersBin='D:\SteamLibrary\steamapps\common\SpaceEngineers\Bin64'` à `dotnet build`. Pour vérifier ou régénérer le HUD, utilisez le chemin réel et la version relevée dans le jeu.

```powershell
$jeu = 'C:\Program Files (x86)\Steam\steamapps\common\SpaceEngineers'
pwsh -NoProfile -File .\tests\Test-NativeThermalBridge.ps1 -GameRoot $jeu
powershell -NoProfile -File .\tests\Test-HudOverride.ps1 -GameRoot $jeu
powershell -NoProfile -File .\tools\Build-HudOverride.ps1 -GameRoot $jeu -GameVersion '1.211.019'
```

Le générateur lit les données d’origine et écrit le résultat dans le projet. Le contrôle final des scripts se fait dans Space Engineers, en chargeant la copie de monde avec les scripts du paquet. [Relevé de validation](docs/Validation.md)
