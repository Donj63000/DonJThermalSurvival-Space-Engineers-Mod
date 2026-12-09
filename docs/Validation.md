# Validation de DonJ Thermal Survival

## Première publication GitHub

Contrôles du **9 décembre 2026** sur **Space Engineers 1.211.019**. La restauration verrouillée et la compilation Release avec MDK² ont réussi avec 0 erreur et 0 avertissement. Les **148 tests xUnit** et les **11 cas du filtre natif** ont réussi. Le test du générateur HUD a vérifié la suppression des 20 styles thermiques, la conservation des 12 styles d’oxygène et le rejet d’une définition incompatible. Les observations en jeu ci-dessous datent des essais des révisions locales.

## Panneau thermique compact

Contrôles du **7 décembre 2026** avec les références Steam de **Space Engineers 1.211.019**.

| Vérification | Résultat |
| --- | --- |
| Compilation du mod en Release, C# 6 et analyseurs MDK | Réussie, 0 erreur et 0 avertissement. |
| Tests ciblés sur le formateur et le cadrage | **49 réussis**. Les cas couvrent les degrés Celsius, la jauge et les seuils, les états indisponibles, le changement de personnage, le placement dans la zone sûre et l’ancrage à gauche aux formats standard et ultralarge. |
| Première itération du panneau en jeu, 1280 × 720 | Le client Steam a compilé le mod dans le profil isolé. Dans l’abri de la copie Terre, les mesures, le fond translucide et la jauge étaient visibles en même temps que les indicateurs natifs. |
| Panneau affiné en une colonne | Compilation et tests automatisés réussis. Son rendu en jeu, le masquage et les parcours au Soleil et dans le vide restent à vérifier, ainsi que l’affichage en 1920 × 1080. Le contrôle de l’ordinateur a été interrompu avec Échap avant la reprise des essais visuels. |
| Paquet local | **23 fichiers** identiques aux sources de `Mod`, vérifiés par SHA-256. L’archive locale `DonJThermalSurvival-v2-hud.zip` pèse **53 951 octets**. Son SHA-256 est `4226FCD07334FB6B6274165B69E299180AD6C917C08C70C594CFA6C1C2E02569`. |

## Révision v2 du climat

Contrôles du **7 décembre 2026** sur les DLL Steam de **Space Engineers 1.211.019**, build **26815036**. La base du projet provient de l’archive `DonJThermalSurvival-projet.zip` déposée dans Téléchargements.

### Diagnostic d’Europa

Le journal de la partie existante enregistre le chargement du mod Workshop **Europa**, identifiant 1194288057, puis la définition du générateur **`RSS_Europa`**. La même partie disposait d’un XML sans version avec les références historiques d’`Europa` (−150 et −80 °C pour la surface) et du profil générique (−50 et +50 °C). Le code de la révision précédente aurait sélectionné le générique pour un corps instancié sous `RSS_Europa`, car son identifiant diffère de `Europa`. La température relevée de +2 °C et la position précise du joueur à cet instant restent **NON VALIDÉES**.

L’alias exact `RSS_Europa` résout désormais le profil `Europa`. Un profil explicitement configuré sous `RSS_Europa` reste prioritaire. La migration versionne le XML, vérifie sa cohérence et sauvegarde l’original sous `ThermalConfiguration.pre-v2.xml` ou un nom numéroté disponible. Les réglages personnalisés restent groupés. Les deux fichiers d’état du personnage restent au format existant.

### Compilation et tests de la révision

```powershell
$jeu = 'C:\Program Files (x86)\Steam\steamapps\common\SpaceEngineers'
dotnet restore .\DonJThermalSurvival.sln --packages "$PWD\artifacts\nuget" --locked-mode --disable-parallel
dotnet build .\DonJThermalSurvival.sln -c Release --no-restore -m:1 -p:UseSharedCompilation=false "-p:SpaceEngineersBin=$jeu\Bin64"
dotnet test .\tests\DonJThermal.CoreTests\DonJThermal.CoreTests.csproj -c Release --no-build --no-restore
pwsh -NoProfile -File .\tests\Test-NativeThermalBridge.ps1 -GameRoot $jeu
pwsh -NoProfile -File .\tests\Test-HudOverride.ps1 -GameRoot $jeu
```

| Vérification | Résultat |
| --- | --- |
| Restauration verrouillée et compilation Release avec MDK² | Réussies, 0 erreur et 0 avertissement. |
| Tests xUnit | **115 réussis**, aucun échec ou test ignoré. |
| Filtre natif | **11 cas réussis** contre les types des DLL installées. |
| Définition du HUD standard | Le diff des 20 suppressions thermiques a été rejoué. Les 12 styles d’oxygène ont été conservés. Une structure incompatible a été rejetée. |
| Équilibre passif | 208,09378 K au Soleil dans le vide idéal et 3 K à l’ombre. Le bilan environnemental évalué à l’équilibre est nul à la tolérance testée. L’extrême de 1 203,96690 K reste dans la plage du protocole v2. |
| Terrain, atmosphère et orbite | Bornes d’Europa et de Triton, convection sans vent, altitude du personnage séparée du terrain, vue de 0,2 à 15 km d’altitude pour un rayon de 60 km et masquage intégral d’un disque vérifiés. |
| Énergie et états | Conservation, batterie vide et quasi vide, convergence, restauration du même corps et rejet des paquets anciens, corrompus ou v1 vérifiés. |

### Fichiers changés depuis l’archive de départ

- Configuration et migration dans `ThermalConfiguration.cs`, `ThermalConfigurationMigration.cs`, `ThermalStateStore.cs` et `ThermalConfiguration.example.xml`.
- Climat, géométrie et bilan énergétique dans `ClimateModel.cs`, `EnvironmentGeometry.cs`, `EnvironmentSampler.cs`, `RadiativeEnvironment.cs` et `ThermalKernel.cs`.
- Réseau et affichage dans `ThermalSnapshot.cs`, `ThermalSession.cs`, `ThermalHud.cs` et `ThermalHudFormatter.cs`.
- Tests dans `ClimateModelTests.cs`, `EnvironmentGeometryTests.cs`, `SessionContractTests.cs`, `ThermalConfigurationMigrationTests.cs`, `ThermalExposureTests.cs` et `ThermalHudFormatterTests.cs`.
- Documentation dans le README et `docs/Validation.md`.

### Essai avec le client Steam

Le client 1.211.019 a démarré en **1280 × 720** dans le profil de test, avec 22 fichiers de mod identiques aux sources de la livraison. Le compilateur du jeu a chargé la v2 sur la copie Europa standard. Le premier chargement a échoué dans le traitement du réglage vocal importé. Le second chargement, dans la même instance, a abouti et la simulation a produit des mesures. Les journaux de partie ont été conservés localement.

| Parcours sur copie | État |
| --- | --- |
| `DonJ V2 A Europa standard` | **Validé localement à 1280 × 720.** Générateur `Europa`, configuration v2 neuve, densité positive (0,469). Le HUD a affiché air −185 °C, surface −225 °C, équilibre passif −182 °C et corps 37,0 °C. Le journal a relevé 47,33 W/m² de flux direct pendant l’approche et aucun contact à cet instant. La collision ultérieure à l’atterrissage a déclenché la réapparition native. |
| `DonJ V2 B Europa heritage` | **Migration et résolution validées en jeu.** Le générateur Workshop instancié `RSS_Europa` a été associé au profil Europa. La migration 0 → 2 a conservé le groupe surface (−150/−72 °C, corrections comprises), appliqué le nouveau groupe air et remplacé le flux par 50 W/m². Le fichier sauvegardé reconstitue exactement l’empreinte de l’original après ajout du marqueur UTF-8 d’origine. La mesure en jeu donne **−185,00 °C d’air**, **−155,49 °C de surface**, une densité positive (0,375) et 48,32 W/m² reçus. |
| Inertie et sauvegarde sur Europa Workshop | Entre deux enregistrements à une minute d’intervalle, l’enveloppe est passée de **290,3323 K à 285,7104 K** (17,2 à 12,6 °C), avec le corps à **310,15 K**. Le second enregistrement indique environ **96 % de charge**. Le débit propre à la régulation n’a pas été isolé dans ce parcours. |
| Orbite et vide libre | Essai réalisé près de Mars dans la copie A après une réapparition. Hors de l’atmosphère et de la portée de tout terrain, Mars reste le disque dominant. En vol libre, le HUD a affiché **Air : absent · Vide**, un équilibre de **−61 °C au Soleil**, une combinaison à +19 °C et un corps à 37,0 °C. La ligne de surface disparaît. Les copies C et D restent disponibles pour un essai dédié près d’Europa et plus loin dans le vide. |
| Terre tempérée et sortie d’abri | Après réapparition dans la même copie, l’abri terrestre a affiché **20 °C** et un équilibre de **20 °C**. À l’extérieur, le HUD a affiché environ **+12 °C** d’air et **+29 °C** de terrain. Le journal a relevé un contact de **3 W/K** lors du changement de contexte, puis le HUD a affiché le terrain à distance. Le corps est resté à 37,0 °C lors de cette observation. |
| Vide et contact sur une grille | Dans un vaisseau en espace ouvert après une seconde réapparition, le HUD a affiché **Air : absent · Vide**, une surface de contact de **−43 °C** et un équilibre de **−43 °C** à l’ombre. Le journal confirme **3 W/K** au contact de la grille, puis **0 W/K** en vol libre. Des passages successifs entre l’intérieur entretenu à 20 °C et le vide avec contact ont aussi été enregistrés. |
| Mars, Lune, Titan, Triton, Pertam et Alien | Les profils et leurs bornes sont couverts par les tests du modèle. Parcours **NON VALIDÉS en jeu pour v2**. |
| Passage contrôlé à l’ombre d’une construction et contact avec un astéroïde | **NON VALIDÉS en jeu pour v2**. L’exposition et l’ombre ont été observées dans le vide lors de phases différentes. |
| Batterie épuisée, planète inconnue et client distant | **NON VALIDÉS en jeu pour v2**. |
| HUD demandé en 1280 × 720 et 1920 × 1080 | Quatre lignes lisibles avec les indicateurs natifs d’oxygène à **1280 × 720** sur Europa. Le rendu en **1920 × 1080** est confirmé par le journal DirectX pendant l’essai Workshop. Le contrôle visuel du HUD à cette résolution reste **NON VALIDÉ**. |

Les limites du modèle incluent un terrain macroscopique sans inertie propre, des parois estimées, une température uniforme par disque rayonnant et une occultation partielle approximative. Le flux solaire local suit une convention liée aux régions de la carte. L’affichage est dérivé de la simulation autoritaire.

L’archive `artifacts/DonJThermalSurvival-v2.zip` contient **22 fichiers** vérifiés octet pour octet avec `Mod`. Taille de 50 474 octets et SHA-256 `563DABEB33C5D4882B994B7486B6CE4B9D4EC6274FEA98E58F6C874CEB6E2E8A`.

## Historique de la révision v1

Essais du **7 décembre 2026** sur **Space Engineers 1.211.019**, build Steam **26815036**, client Windows. La version a été relevée dans le journal du démarrage effectué pour cet essai. Les références de compilation proviennent de `C:\Program Files (x86)\Steam\steamapps\common\SpaceEngineers\Bin64`.

| Assemblies locales | Versions d’assembly |
| --- | --- |
| `Sandbox.Game.dll` | `0.1.1.0` |
| `Sandbox.Common.dll`, `VRage.Game.dll`, `VRage.dll`, `VRage.Math.dll`, `VRage.Library.dll`, `VRage.Input.dll`, `VRage.Render.dll`, `VRage.Scripting.dll` | `1.0.0.0` |

Les DLL exposent `MySessionComponentBase`, `IMyCharacter`, `MyPlanet`, `IMyWeatherEffects` et `Sandbox.ModAPI.MyScreenSpaceText`. Les huit identifiants planétaires du plan ont été retrouvés dans `Content/Data/PlanetGeneratorDefinitions.sbc`. Le moteur fait avancer `GameplayFrameCounter` lorsqu’il simule et expose 60 pas par seconde. L’échantillonnage s’effectue tous les 30 pas, avec deux sous-pas thermiques de 0,25 s.

## Compilation et tests automatisés

Commandes exécutées depuis la racine du projet.

```powershell
dotnet restore .\DonJThermalSurvival.sln --packages "$PWD\artifacts\nuget" --locked-mode --disable-parallel
dotnet build .\DonJThermalSurvival.sln -c Release --no-restore -m:1 -p:UseSharedCompilation=false
dotnet test .\tests\DonJThermal.CoreTests\DonJThermal.CoreTests.csproj -c Release --no-build --no-restore
pwsh -NoLogo -NoProfile -File .\tests\Test-NativeThermalBridge.ps1
$jeu = 'C:\Program Files (x86)\Steam\steamapps\common\SpaceEngineers'
pwsh -NoLogo -NoProfile -File .\tools\Build-HudOverride.ps1 -GameRoot $jeu -GameVersion '1.211.019'
pwsh -NoLogo -NoProfile -File .\tests\Test-HudOverride.ps1 -GameRoot $jeu
```

| Contrôle | Résultat |
| --- | --- |
| Restauration verrouillée, C# 6 et .NET Framework 4.8, analyseur MDK² 2.2.0 | **Réussi**, 0 erreur, 0 avertissement. |
| xUnit 2.9.3 et runner 2.8.2, tests hors moteur | **71 réussis**, aucun échec ou test ignoré. Conservation, batterie vide et quasi vide, climat, inertie, géométrie solaire, dommage progressif, reprise par identifiant de corps, paquets et HUD. |
| Convergence sur une heure simulée | Écarts maximaux entre 0,25 et 0,125 s de **0,00064 K** pour l’enveloppe et **0,0000052 K** pour le corps sur les trois scénarios testés. Objectif de 0,02 K atteint. |
| Filtre de dégâts assemblé avec les types réels du jeu | **11 cas réussis**. Les dégâts natifs `Temperature` sont annulés uniquement pour le corps suivi. La chute, l’asphyxie, les tirs, la faim, la radiation et `DonJ_Thermal` passent. La suppression cesse au retrait du suivi ou à l’arrêt du filtre. Le test appelle le filtre hors partie. |
| Définition du HUD standard | **Réussi**. Le test rejoue les 20 suppressions thermiques et compare toute la définition générée. Les 12 styles d’oxygène sont conservés. Une structure incompatible déclenche un échec en conservant la sortie précédente. [Diff sémantique et signatures](HudOverride.diff.json) |

Le moteur et l’analyseur autorisent `ArgumentException`. L’analyseur rejette `ArgumentOutOfRangeException` avec MDK01. Les deux fonctions fournies dans le plan emploient donc `ArgumentException` avec le nom du paramètre concerné. Le test de conservation fourni est repris à l’identique. VSTest a échoué à joindre son processus de tests sous bac à sable. L’exécution hors de ce bac à sable a abouti.

L’inspection du code compilé de `MyCharacter.ComputeRequiredPower` identifie `SuitConsumptionInTemperatureExtreme` comme le coefficient du terme électrique thermique ajouté aux autres besoins. `SuitEnergyLevel` et `SetPlayersEnergyLevel` utilisent le même facteur interne pour convertir la fraction lue et écrite. Le mod applique le coefficient thermique nul aux définitions prises en charge pendant le suivi. `100 Wh` correspond à son budget de jeu pour une barre pleine. L’absence de cumul entre les deux consommations reste à mesurer en jeu dans un environnement extrême.

## Essais en partie Survie locale

Space Engineers a été lancé avec un profil dédié dans `artifacts/validation/profile` via `-appdata`. Les mondes d’essai sont des copies des scénarios installés. Sur la copie Terre, le journal contient `Script loaded: DonJThermalSurvival_DonJThermal`, puis `[DonJ Thermal Survival] Simulation thermique de Survie prête.`. Le contrôle de la fenêtre a été arrêté par l’utilisateur pendant la validation. Le journal enregistre ensuite la fin du déchargement du monde.

| Essai | Résultat observé |
| --- | --- |
| Chargement solo en Survie | Le compilateur du jeu a chargé le script. La simulation et le HUD apparaissent sur la copie Terre. |
| Terre tempérée et abri | Dans la pièce, le HUD affichait `Intérieur : +20 °C · Ombre`, combinaison à 20 °C, corps à 37,0 °C et refroidissement actif. |
| Passage à l’extérieur | Air à +7 °C et sol à +33 °C au Soleil, avec le corps à 37,0 °C. Plus tard en altitude, air à −26 °C, sol à +23 °C et combinaison à +19 °C, toujours avec le corps à 37,0 °C. |
| HUD standard | Le panneau numérique et les indications natives d’oxygène étaient visibles ensemble. L’ancien libellé thermique n’apparaissait ni dans l’abri ni à l’extérieur. |
| Batterie pendant la régulation | La régulation active et la baisse de la jauge de 100 à 99 ont été observées. Cet essai ne mesure pas la part respective des consommations pendant le vol. |
| Sauvegarde | Le moteur a écrit deux générations. Le corps est resté à 310,15 K. L’enveloppe est passée de 293,50468 K à 292,63553 K. Le chargement de ces fichiers dans une autre session reste à vérifier en jeu. |

La révision essayée en jeu précède les derniers ajustements de détection des conflits, de contact dans le vide, de rejet des entrées invalides et d’encodage des XML. Le paquet final a passé la compilation Release, l’analyse MDK² et les tests ci-dessus. Il reste à faire compiler cette archive par le jeu.

### Contrôles en jeu encore NON VALIDÉS

- Mars de nuit et les deux extrêmes lunaires. Les références ont été reproduites dans les tests de climat.
- Le vide de l’espace, l’ombre d’un vaisseau, le cas d’un hangar dépressurisé et la distinction entre cockpit ouvert et cockpit pressurisé.
- Le cycle de porte, la perte de protection, le retour en abri et la récupération après une exposition prolongée.
- La batterie réellement vide, le comptage isolé du débit de régulation et la mesure d’absence de cumul en ambiance extrême.
- Le chargement du même corps après sauvegarde, le respawn, le masquage du HUD et le retour effectif des mécanismes natifs après retrait du mod.
- Le client distant et le serveur dédié entre instances réelles.

## Paquet local

L’archive `artifacts/DonJThermalSurvival.zip` contient le dossier `DonJThermalSurvival` avec `Data` et un exemple de configuration. Les 20 fichiers ont été comparés octet pour octet avec `Mod`. L’archive compte 42 785 octets et ne contient aucune DLL.

```text
SHA-256  56755F87E0B089498B66B5ABAABE20F8E3AE5C16AE187FA67FBE50C8424455BA
```

La procédure d’activation sur une copie de monde et de désinstallation figure dans le [README](../README.md).
