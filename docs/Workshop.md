# Première publication Steam Workshop — DonJ Thermal Survival

## Fiche à préparer

**Titre :** DonJ Thermal Survival — Températures, Vénus et survie

**Description :** La température fait partie de votre survie. Gérez la chaleur de votre combinaison, votre batterie et les passages entre le vide, le sol et les abris. Explorez Vénus et sa variante Vénus Relief, deux planètes distinctes, et équipez la combinaison renforcée pour supporter plus longtemps les conditions extrêmes. Les reliefs à grande échelle s’inspirent du produit Magellan GTDR ; les détails de surface et de nuages sont des créations procédurales. Mod pour Space Engineers 1 sur PC.

**Visuels :** utiliser une capture en jeu du sol de Vénus Relief et une capture qui montre le HUD thermique. Préciser le build et vérifier les droits sur les ressources incluses avant la publication.

## Recette sur le candidat exact

1. Vérifier le commit et les empreintes du paquet. Le dossier local à installer contient directement Data, Models et Textures. Ne publier ni archive de développement, ni bin/obj, ni DLL du jeu, ni sauvegarde ou configuration de monde. Le HUD de ce candidat est généré à partir du build Steam local ; vérifier séparément que sa redistribution est autorisée avant de le mettre en ligne.
2. Dans un profil de jeu isolé, créer un monde Survie et activer uniquement le candidat. Vérifier dans le journal que le script compile et que le HUD thermique et les indicateurs natifs d’oxygène cohabitent.
3. Générer une nouvelle DonJVenus **et** une nouvelle DonJVenusRelief (120 km, deux instances séparées). Vérifier depuis l’orbite, à la traversée des nuages et au sol. Contrôler que la tenue renforcée garde son modèle et son rôle, que les transitions n’altèrent pas indûment la batterie, et que saut, HUD, sauvegarde/reprise et respawn fonctionnent.
4. Si le multijoueur est annoncé, qualifier en plus un hôte et un client distinct, avec redémarrage/reconnexion ; ne pas annoncer un mode non testé. Les tests hors moteur ne suffisent pas à eux seuls.
5. Avec accord de publication, copier le candidat dans le dossier local Mods, ouvrir la configuration des mods d’un monde sans le lancer, sélectionner le mod local et choisir Publish puis Steam Workshop. Revérifier la visibilité sur Steam. Avant ouverture publique, s’abonner depuis un profil sans copie locale et refaire le parcours court ci-dessus. Pour les mises à jour, conserver l’identifiant du même item et ne pas supprimer son fichier modinfo.sbmi.

[Guide officiel de Keen Software House](https://www.spaceengineersgame.com/modding-guides/space-engineers-workshop-guide/)
