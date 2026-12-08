# A14 — Navigation transversale et reprise des observations

Périmètre : interface kOADiag uniquement, base A13. Version produit inchangée (6.0.3).

## Intentions et points d'accès

- Vue d'ensemble : dernier inventaire archivé de la racine (lecture et validation des SHA-256 par `load_run`), priorités chiffrées, tableau des états archivés et accès direct à la matrice historique. La date et la nature historique sont toujours affichées ; aucun résultat archivé ne devient un résultat de session, une preuve ou une qualification. L'archive la plus récente invalide n'est pas remplacée silencieusement par une ancienne. Un changement de racine efface l'affichage ; Actualiser les archives relit le stockage privé, sans observer les dépôts.
- Alignement : observation volontaire, annulation, filtres, tests et priorités. Actions secondaires dans « Actions et exports » ; colonnes facultatives sélectionnables pour la session. Un changement de racine annule le scan en cours et invalide les résultats et références de session de l'ancienne racine.
- Contrats : même espace A13 ; accès latéraux directs à Mandats IA et Matrices contractuelles, sans scan implicite. Le raccourci explicite Découvrir les contrats lance la découverte avec les garde-fous A13. Une nouvelle racine doit être chargée explicitement dans l'espace de contrats.
- Rapports privés : accès au dernier export de découverte et au dernier catalogue C0, avec les actions sécurisées A13 (dossier, rapport, chemin, ZIP ciblé). Rapport de validation : ouverture du dossier via la commande existante. Les exports ne sont pas interprétés comme des observations nouvelles.
- Paramètres / Synchronisation : deux sous-vues dans le même espace ; variables et fonctions d'origine partagées, consentements distincts, aucune modification des réglages au moment de la navigation. Les anciens réglages automatiques explicitement autorisés restent en vigueur. Pour le mode manuel : démarrage décoché, intervalle 0, veille désactivée, synchronisation automatique décochée. L'autorisation de transfert privé est distincte.
- Validation et historique : espaces A13 préservés. Outils avancés : sélecteur des douze vues préexistantes au lieu d'une rangée d'onglets débordante. La matrice des dépendances et les comparaisons historiques conservent leurs fenêtres existantes, mais sont accessibles directement.

## Principes et limites

Guide fourni `guide-architecture-interfaces-ia-v2(1).zip` : UX-08 (vue d'ensemble utile), UX-09 (administration distincte), UX-11 (contexte), UX-12 (complexité progressive), UX-18 (préserver les capacités). Les moteurs de contrats, d'alignement, de qualification et de synchronisation ne sont pas réécrits. A14 ne consolide pas les candidats A12 et ne modifie pas les autres dépôts. Les résultats de découverte non exportés ne sont pas restaurés au redémarrage ; l'espace Rapports permet la consultation des exports existants. La personnalisation des colonnes n'est pas persistante. La localisation exhaustive FR/EN reste à faire.

## Recette Windows

1. Démarrer en mode manuel : page d'accueil, archive datée si présente, aucune observation nouvelle. Vérifier les états de l'archive et l'ouverture de son dossier.
2. Passer à Alignement, lancer volontairement une observation ; vérifier annulation et filtre, choix des colonnes, menu des actions. Revenir à l'accueil pour relire l'archive.
3. Ouvrir Mandats IA et Matrices contractuelles par la navigation latérale. Cliquer volontairement sur Découvrir les contrats si nécessaire. Exporter revue et ZIP, ouvrir le dossier et consulter le rapport.
4. Ouvrir Paramètres et Synchronisation ; vérifier les réglages déjà enregistrés. Autoriser le transfert privé si souhaité, sans activer sa planification. Synchronisation volontaire uniquement.
5. Ouvrir Validation, Historique validation, Outils avancés (les douze entrées). Aucun test ou redémarrage lancé par la navigation.
6. Changer de racine : aucune donnée de l'ancienne racine présentée comme celle de la nouvelle.

Tests ciblés : `python -m unittest discover -s tests -p 'test_alignment*.py' -v`, `test_hub_session.py`, `test_c0_reboot_v553.py`. La recette Windows et le comportement à différentes mises à l'échelle DPI restent à confirmer.
