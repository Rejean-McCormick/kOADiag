# Registre de recette — candidat A8

Référence : 05-PLAN-DEVELOPPEMENT.md, T01–T26. États ci-dessous : preuves locales synthétiques ou limites, jamais une recette opérationnelle du poste. Les 59 tests A1–A7 et 6 Audit réussis sous Windows ont été rapportés par l'utilisateur; A8 n'a pas été exécuté sous Windows dans l'environnement de construction. Chaque ligne doit être revue avec les preuves exactes et les propriétaires avant décision de release.

| ID | État technique candidat / travail restant |
|---|---|
| T01 | Fixture inventaire et absence testées; réel à contrôler |
| T02 | Multi-package et digest testés |
| T03 | Worktree, detached, dirty, changements HEAD testés; couverture des variantes à confirmer |
| T04 | Tracking local; pas de fetch automatique; qualification complète divergence/offline restante |
| T05 | Version publiée / adoption distante non implémentées |
| T06 | PEP440 et exact npm; ranges npm complexes non implémentés |
| T07 | Comparaison pins et règle approuvée testées |
| T08 | Écart candidat distinct d'une rupture; règles propriétaires à adopter |
| T09 | Pas de réutilisation sans contexte exact; invariance documentaire non démontrée |
| T10 | Changement de commit/dirty invalide preuve; fixtures testées |
| T11 | Propagation transitive testée; précision par capacité et couverture réelle à étendre |
| T12 | Cycles et plan testés |
| T13 | Ambiguïté/non approbation testées |
| T14 | Statut optionnel supporté; revue des cas propriétaires nécessaire |
| T15 | Préconditions bloquées et états de preuve distincts; recette intégrale restante |
| T16 | Accord statique non vert testé |
| T17 | Baseline candidate uniquement; refus des promotions testé |
| T18 | Simulation isolée testée |
| T19 | Annulation et HEAD change testés; recette de concurrence Windows restante |
| T20 | Liens, données invalides, empreintes et archives testés; durcissement continu |
| T21 | Projection minimale, allowlist et import local testés; adoption Audit/C0 restante |
| T22 | FR/EN partiel A6; A8 FR; recette sans couleurs et localisation complète restante |
| T23 | Fonctions partagées existantes; parité CLI A8 restante |
| T24 | Suite locale kOADiag : 222 tests, 219 PASS, 3 ignorés; recette Windows A8 restante |
| T25 | Qualification globale bloquée : couverture partielle, propriétaires et preuves exactes manquants |
| T26 | Modification d'environnement déclaré / politique / reçu détectée; empreintes d'environnement propriétaires à fournir |

## Recette Windows à effectuer après installation

1. Observer manuellement, vérifier progression 0–100 %, annulation et absence de clignotement CMD. Contrôler le périmètre réel et les états inconnus.
2. Choisir intervalle 5 min, activer démarrage, fermer puis relancer kOADiag; observer une seule campagne au démarrage, puis la périodicité. Tester désactivation 0 et changement de racine. Vérifier que les campagnes existantes ne déclenchent pas un second scan automatique simultané.
3. Avec politique et reçus effectivement fournis par les propriétaires, activer veille; vérifier PASS/STALE/MISSING. Modifier une copie de la politique : refus jusqu'à revue. Tester les contrôles natifs ciblés après autorisation et annulation; comparer les rapports propriétaires sans les transformer en reçus.
4. Transférer deux fois une observation à Audit : import puis ALREADY_IMPORTED. Vérifier stockage privé et absence de publication. Consulter `docs/ALIGNMENT-A6-A7.md` pour les contrats.
5. Revue des critères non satisfaits, couverture C0 et preuves, recette GUI/CLI, langues et décisions de release. Ne pas publier 7.0 sur la seule réussite de l'installation.
