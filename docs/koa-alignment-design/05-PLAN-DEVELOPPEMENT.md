# Roadmap et critères de recette

Tous les lots ci-dessous sont PROPOSED et doivent avoir owner, preuves exactes et gate. Aucun résultat de recette réel n'est revendiqué.

| Lot | Owner principal | Dépend de | Livrable/gate |
|---|---|---|---|
| A0 | C0 + kOADiag | — | revue des contrats candidats, identité et périmètres approuvés |
| A1 | kOADiag | A0 | inventaire read-only, 55+3 dérivé dynamiquement, versions et provenance, worktree/dirty, lacunes |
| A2 | kOADiag + owners | A1 | normalisation des frontières, dialectes, règles d'adoption, pas de doublons historiques |
| A3 | kOADiag | A2 | moteur pur, preuves, impacts directs/transitifs, plan et SCC |
| A4 | kOADiag | A3 | onglet, CLI et exports privés, annulation, localisations |
| A5 | kOADiag + owners | A3/A4 | simulation, revalidation sélective, baselines, revue et stockage |
| A6 | Audit + C0 | A5 | contrat d'export privé minimal accepté; aucune publication |
| A7 | kOADiag + owners | A5/A6 | tests Windows réels, non-régression, release proposée après revue |

Déployer incrémentalement : A1/A2 en lecture seule sans changer profils de validation; A3/A4 pour première valeur opérateur; A5 pour qualification; A6 non bloquant pour usage local. Version 7.0 réservée à une décision de release, pas à la rédaction de ce dossier. Garder retour à version précédente possible sans modifier preuves.

## Tests d'acceptation (attendus, pas exécutés)
| ID | Cas | Résultat attendu |
|---|---|---|
| T01 | Inventaire C0 + compagnons; dépôt absent | 58 entrées dans fixture datée, absence signalée, catégorie conservée; aucun compte imposé en runtime |
| T02 | Repo multi-package / version manquante | pas d'écrasement; null et source explicite |
| T03 | HEAD worktree / detached / packed refs / dirty / inaccessible | états séparés, aucun commit inventé, pas de mutation |
| T04 | Local ahead / remote ahead / divergence / offline | relation d'ancêtres ou UNKNOWN; pas de fetch par défaut |
| T05 | Nouvelle release non adoptée | disponibilité jaune, pas d'ADAPT |
| T06 | SemVer préversion, ranges npm, PEP440, marqueurs, opaque | dialectes séparés; indécidable = UNKNOWN |
| T07 | Même version mais pin SHA256 différent | MISALIGNED seulement si pin obligatoire violé |
| T08 | Schéma différent mais compatible selon owner | revalidation, pas rupture automatique |
| T09 | Documentation sans impact démontré | preuve réutilisable seulement si règle d'invariance satisfait |
| T10 | Changement pertinent ou dirty sans digest | preuve obsolète/inconnue; pas vert |
| T11 | A fournisseur B fournisseur C, deux capacités | propagation ciblée, autres obligations non touchées justifiées |
| T12 | Cycle A/B, deux changements | SCC et plan dédupliqué, termine |
| T13 | Relation non approuvée ou alias ambigu | UNKNOWN/review, jamais adaptation automatique |
| T14 | Dépendance optionnelle explicitement non adoptée | NOT_APPLICABLE, pas de rouge |
| T15 | Prérequis absent, test FAIL indépendant | BLOCKED ciblé; autres actions continuent |
| T16 | PASS statique sans preuve native requise | REVALIDATE, pas ALIGNED |
| T17 | Baseline partielle ou preuve stale | candidate uniquement; qualification refusée |
| T18 | Simulation de mise à jour | résultats isolés, sources et latest réel inchangés |
| T19 | Scan interrompu/changement HEAD pendant scan | résultat incomplet explicite, pas de publication latest qualifié |
| T20 | Chemins sortants/symlink, JSON invalide ou volumineux | refus borné, lacune explicite |
| T21 | Export privé et injection de champ sensible | whitelist, refus, aucun GitHub Pages |
| T22 | Interface FR/EN + écran sans couleurs | identifiants inchangés, statuts lisibles |
| T23 | UI et CLI sur même entrée | résultats identiques, aucun double scan |
| T24 | Campagne 6.0.3 existante | comportement, contrats et garde-fous historiques conservés |
| T25 | Qualification d'une baseline complète | preuves exactes + revue explicite, aucun verdict production ou activation |
| T26 | Règle ou environnement de test change | invalidation ciblée, ancienne preuve immuable |

Tests unitaires avec fixtures synthétiques, tests de contrat des schémas, tests intégration locale Git sur repos temporaires, tests de parité CLI/GUI, tests de sécurité stockage, puis recettes Windows sous contrôle utilisateur. Exécuter la suite kOADiag `python -m unittest discover -s tests -v` après mise en oeuvre, puis tests C0 prescrits par AGENTS (voir mandat). Ne pas lancer aveuglément des tests propriétaires, E2E, réseau ou installation. Conserver versions, commandes, résultats, limites, SHA exacts des travaux.
