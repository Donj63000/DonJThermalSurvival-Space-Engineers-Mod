# Première publication Steam Workshop — DonJ Thermal Survival

## Fiche à préparer

**DonJ Thermal Survival — Températures, Vénus et survie**

Gérez la chaleur de votre combinaison et votre batterie entre le vide, le sol et les abris. Dans Space Engineers 1 sur PC, créez **Venus** à 120 km de diamètre et enfilez la combinaison renforcée. Tapez `/djvenus` à proximité pour repérer dix sites, des crêtes de Maxwell Montes aux plaines de Venera. La géographie vient des mesures de Magellan. Dalles fracturées, éboulis, brume jaune soufre, ondulations de chaleur et nuages sont des restitutions procédurales.

Pour les visuels, prendre de nouvelles captures en jeu du sol en journée, du HUD thermique et du disque depuis l’orbite. Les images historiques du dépôt concernent la version précédente. Indiquer le build utilisé et vérifier les droits de redistribution avant publication.

## Recette sur le candidat exact

1. Vérifier le commit et les empreintes du paquet. Le dossier local à installer contient directement `Data`, `Models` et `Textures`. Exclure les sources brutes Magellan, les archives de développement, `bin/obj`, les DLL du jeu, les sauvegardes et les configurations de monde. Vérifier séparément les droits de redistribution du HUD généré depuis le build Steam local.
2. Dans un profil de jeu isolé, créer un monde Survie et activer uniquement le candidat. Vérifier dans le journal que le script compile et que le HUD thermique et les indicateurs natifs d’oxygène cohabitent.
3. Vérifier que le menu affiche une seule entrée **Venus** (`DonJVenusReliefs`) pour le mod. Créer une planète de 120 km. Suivre le [parcours de contrôle](Venus.md#contrôler-le-rendu-en-jeu) en orbite, dans les trois couches nuageuses puis au sol. Comparer les ondulations par défaut et la réfraction expérimentale activée par `/djvenus refraction`.
4. Contrôler les restrictions de déplacement de la tenue renforcée, la batterie, le HUD, la sauvegarde, la reprise et la réapparition. Charger séparément des copies d’anciens mondes contenant `DonJVenus` et `DonJVenusRelief`. Vérifier les terrains existants, les excavations et les constructions malgré le masquage de ces générateurs dans le menu.
5. Si le multijoueur est annoncé, qualifier un hôte et un client distinct avec redémarrage et reconnexion. Vérifier que l’activation locale des effets et des GPS ne change rien chez l’autre joueur. Consigner les modes réellement testés.
6. Avec accord de publication, copier le candidat dans le dossier local Mods, ouvrir la configuration des mods d’un monde sans le lancer, sélectionner le mod local et choisir Publish puis Steam Workshop. Revérifier la visibilité sur Steam. Avant ouverture publique, s’abonner depuis un profil sans copie locale et refaire le parcours court ci-dessus. Pour les mises à jour, conserver l’identifiant du même item et ne pas supprimer son fichier modinfo.sbmi.

[Guide officiel de Keen Software House](https://www.spaceengineersgame.com/modding-guides/space-engineers-workshop-guide/)
