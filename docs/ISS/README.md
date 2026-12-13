# ISS habitable pour Space Engineers

**Station construite dans Space Engineers · R04 du 12 décembre 2026**

[Guide en jeu, commandes et procédures de bord](ISS-en-jeu.md) · [Préfabriqué standard du mod](../../Mod/Data/Prefabs/DonJ_ISS_R04.sbc)

La copie locale **Monde vide - Venus Venera - ISS** contient la station, Aurore, Boréale et Solstice. Le blueprint local s'appelle **ISS R04 - DonJ**. Le dossier de conception ci-dessous conserve les cotes initiales, avant ajout des écrans de circulation et des raccordements des cultures.

- [Manipuler la maquette 3D de la R04](ISS-maquette-R04.html) hors ligne. Faire glisser pour tourner, utiliser la molette ou deux doigts pour zoomer et maintenir le clic droit pour déplacer la vue. Choisir un module pour l’isoler. La commande **Vue complète** ramène à la vue initiale du mode.
- [Ouvrir l’atlas de pose](R04/ISS-atlas.html) dans un navigateur. La vue **Caméras** présente les six barres communes à Cupola et Zvezda. La vue **Capsules** montre les trois parcours d’évacuation et les deux circuits de chaque hangar. Elle permet de faire pivoter le vaisseau et de parcourir ses 32 coupes. L’atlas fonctionne hors ligne.
- [Lire le dossier A3 de 24 planches](R04/ISS-plan-A3.pdf). Les dix premières planches détaillent l’observation et l’évacuation. Les quatorze suivantes reprennent le plan de la station et ses circuits de survie.
- [Consulter le guide de pose et les calculs](R04/ISS-guide.md), [les 66 noms de caméra](R04/ISS-cameras.csv), [les commandes et les alertes](R04/ISS-consignes.csv) et [le modèle de coordonnées](R04/ISS-coordonnees.json).
- [Récupérer le dossier complet R04](ISS-R04.zip). Décompresser l’archive pour conserver ensemble les documents, les tableaux et les aperçus.

## Visiter la station en 3D

Sélectionner **Intérieur des modules** ou **Capsule en coupe** pour déplacer le plan de coupe selon les trois axes. Un clic sur un équipement affiche sa désignation. **Circuits d’air** suit les deux arrivées vers un évent. **Caméras** affiche les visées de la station et les raccourcis des deux postes.

Dans **Évacuation**, sélectionner Aurore, Boréale ou Solstice puis **Simuler le départ**. Le curseur permet de revoir chaque instant, même en pause. **Suivre** centre la vue sur le trajet puis sur la capsule. La charpente supérieure, les grandes voilures et les radiateurs sont masqués dans ce mode pour dégager la vue.

Le modèle utilise les coordonnées locales de la R04. La coque arrondie, les parements et le mobilier sont des représentations schématiques. Les temps d’embarquement et du sas sont illustratifs. Le mouvement après séparation suit les vitesses et accélérations du plan jusqu’au repère pilote de 185 m. Le [guide en jeu](ISS-en-jeu.md) distingue les mesures réelles de pressurisation et de largage terrestre des essais de vol en équipage qui restent à faire.

![Trois parcours distincts depuis Unity](R04/ISS-evacuation.png)

**Corrections de la R04.** Boréale rejoint Leonardo par Tranquility. Les trois parcours quittent Unity par des portes différentes. Les trappes des parachutes sont raccordées, les moteurs ioniques permettent désormais de freiner et le budget de descente atteint 15 minutes. Les [repères de sortie](R04/ISS-evacuation.csv) distinguent le cockpit de la poupe. La [descente de référence](R04/ISS-descente.csv) donne les vitesses et durées par étape.

Les trois véhicules Aurore, Boréale et Solstice offrent quatre places chacun, pilote compris. Deux véhicules peuvent embarquer les sept occupants de la station. Le dimensionnement vise 24 h d’autonomie, trajet inclus, et 500 km au plus vers un site habitable reconnu. La pressurisation et les trois amarrages ont été observés dans la copie Venera. La durée complète et la portée restent à qualifier.

## Révisions conservées

- [R03 · première implantation des secours](R03/ISS-guide.md) et [archive intégrale](ISS-R03.zip). La R04 remplace les ajouts de cette version. Utiliser uniquement les fichiers du dossier R04 pour préparer la construction.
- [R02 · ventilation et alimentation en gaz](R02/ISS-guide.md) et [archive de référence](ISS-R02.zip). Les 483 jonctions de R02 sont conservées. Ajouter les 72 nouvelles pour atteindre 555 jonctions de station. Les 194 jonctions de chaque capsule appartiennent à sa propre grille.
- [R01 · implantation initiale](ISS-dossier.zip). Les documents d’origine sont à la racine du dossier. Les 248 jonctions initiales sont déjà comprises dans la R02.

## Reproduire les documents

Les [sources de conception](../../tools/iss/) s’utilisent sur Windows avec Python, ReportLab, Pillow, pypdf, Poppler et les polices Segoe UI et Consolas. La R04 utilise les fichiers R02 livrés comme référence et les conserve en l’état.

- Depuis la racine du projet, `python -B tools/iss/build_r04.py` produit les documents, contrôle le modèle et assemble l’archive. La commande `python -B tools/iss/test_r04.py` vérifie les sorties déjà produites.
- Le complément 3D reste à côté du dossier R04. `python -B tools/iss/maquette/construire.py` le génère depuis `R04/ISS-coordonnees.json`. Exécuter `python -B tools/iss/maquette/test_modele.py` pour contrôler les données puis `node tools/iss/maquette/test.cjs` pour tester les commandes dans Edge avec Playwright.
- Avec Node.js, Playwright et Edge, `node tools/iss/test_r03.cjs --r04` vérifie les raccourcis, la maquette, les coupes, les conduites et l’affichage mobile.
- La commande `python -B tools/iss/check_ports_r04.py` compare les 42 raccordements aux repères des modèles de blocs installés localement. Le contrôle utilise en lecture seule le répertoire Steam de Space Engineers. La variable `DATADIR` peut indiquer son dossier `Content/Data` si le chemin diffère.
- Pour retrouver les étapes de conception du socle R02, consulter `tools/iss/build.py`, `checks.py`, `bundle.py` et `test.cjs`. Le premier essai de survie prévu réunit Unity et les deux volumes de Quest. Pour la R04, ajouter un essai d’embarquement et de départ avec une seule baie et sa capsule.
