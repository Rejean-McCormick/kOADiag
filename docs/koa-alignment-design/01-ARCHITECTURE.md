# Architecture cible — PROPOSED

## 1. Résultat attendu
Une matrice répond à : version locale/distante/publiée/cible/qualifiée, dépendances consommées, écarts réels, preuves obsolètes, actions requises et ordre des travaux. La vue couvre le registre dynamique, même lorsqu'un dépôt est absent ou inaccessible. Ne pas confondre dépôt, application, package, contrat, profil, instance et déploiement. Un dépôt peut fournir plusieurs composants versionnés. Une version inconnue n'est jamais remplacée par une date, un SHA ou un tag supposé.

## 2. Autorités et flux
- C0 : inventaire, relations architecturales, identifiants et politiques de coordination proposées. Les contrats métier restent propriétaires. Ne pas ajouter les outils compagnons aux 55 rôles C0.
- Propriétaires : versions déclarées, contrats offerts/consommés, contraintes, profils effectivement adoptés, migrations, tests natifs et preuves. Aucun manifeste concurrent obligatoire; adaptateurs de lecture d'abord.
- kOADiag : acquisition passive, normalisation, comparaison, classification, plan, historique privé, orchestration explicite des validations. Ne décide ni admission, ni publication, ni activation.
- GitHub Audit : observation indépendante et ingestion privée minimale, sans relancer les tests. L'export actuel reste inchangé jusqu'à accord sur un nouveau contrat. Aucun contenu privé vers Pages, docs/data ou GitHub.

Flux : inventaire C0 + observations locales/metadata distantes autorisées + contrat propriétaire -> snapshot normalisé immuable -> comparaison baseline/observé/cible -> résultats par frontière -> plan d'action -> validation native volontaire -> proposition de baseline -> décision explicite. L'UI et la CLI consomment le même résultat, sans logique métier divergente.

## 3. Sources et réutilisation vérifiées
| Source | Fonction observée | Extension |
|---|---|---|
| C0 `docs/inventory/repositories.json` | 55 identités | lecture canonique, pas de recopie manuelle |
| C0 `docs/inventory/companion-tools.v1.json` | 3 outils distincts | vue supplémentaire |
| C0 `.../orchestration-c0/versions.json` | 14 entrées datées du 8 octobre, révisions non résolues | importer comme historique, pas comme HEAD |
| C0 `.../orchestration-c0/interfaces.json` | 10 entrées candidates | source de découverte non normative |
| C0 `docs/inventory/graph-registry.v1.json` (voir chemin exact dans PROVENANCE) | graphe logique 14 systèmes, 11 relations | lien topologique, pas preuve de dépendance exhaustive |
| `revisions.py` | HEAD Git classique / configuration, provenance et mismatch | worktrees, dirty, ref, remote séparés |
| `interrepo_core.py` | `_manifest_deps`, `inventory_surface`, `run`, `export` | versions observables, liens contractuels, collecte N01 réutilisée |
| `ik_diag_core.py` | collecte IK et références | empreintes, verrous, versions de profils |
| `coverage.py` | `delta`, `from_snapshot` | ne pas refaire une seconde collecte; ajouter comparaison spécifique |
| `boundary_registry.py` | `key_for`, `synchronize`, `decide`, APPROVED/REJECTED/DEFERRED/UNREVIEWED | conserver décisions humaines, identités historiques |
| `qualification.py` | `matrix` et preuves de frontière | adapter la fraîcheur, ne pas changer le verdict d'origine |
| `native_validations.py`, `ecosystem_campaign.py` | étapes propriétaires, campagnes | plan sélectif à partir des IDs existants, exécution opt-in |
| `validation_hub.py`, `runner.py` | coordination et rapports | intégration après collecte; ne pas changer N00–N14 |
| `Diagnostic-kOA-Digital-Ecosystem.pyw` | Tkinter, `make_ui`, `load_run` | onglet Alignement, worker annulable, pas de calcul UI |
| `audit_export.py` | export privé borné | futur adaptateur, contrat distinct |

N01 historique du 27 novembre : 55 présents, 55 références de révision, 67 relations, 540 schémas, 25 problèmes de schémas, 176 déclarations de dépendance dont 0 reconnues inter-repos, 21 fichiers surdimensionnés. Couverture incomplète malgré 55/55. Aucune qualification E2E globale. Le snapshot ne prouve pas les HEAD actuels. L'outil indique 6.0.3 dans `__init__.py`.

## 4. Modules cibles (noms proposés)
`version_inventory.py` (adaptateurs, sources, cohérence temporelle), `compatibility_engine.py` (évaluation pure des contraintes/profils et règles), `impact_analysis.py` (graphe, plan, explicabilité), `alignment_baseline.py` (historique, contrôle des preuves, stockage atomique), `alignment_ui.py` (présentation). Les serializers et validateurs peuvent être un sous-paquet interne si nécessaire. Pas de nouveau service ou DB imposé. Format stable JSON et CSV dérivé; cache local indexé optionnel seulement si mesure de performance le justifie.

## 5. Limites et sécurité
Par défaut offline, read-only sur les dépôts, aucun fetch, checkout, pull, install, démarrage, E2E, push ni appel API. Toute interrogation distante explicite, timeout, erreurs séparées, pas de token dans les logs, ne pas confondre ref de suivi locale avec HEAD distant. Toute validation native exige le profil et l'autorisation existants; profil Développement 6.0.3 sans verrous 6.0.2 ne doit pas être modifié par cette fonction. Les preuves d'alignement exactes sont des métadonnées distinctes, pas des nouveaux prérequis globaux au profil Développement. Aucun parcours N14 implicite. Ne jamais interpréter scripts provenant de manifestes non fiables. Lire sous racine autorisée, limites d'octets/temps, refuser chemins sortants et liens symboliques; enregistrer lacunes. Stockage privé sous répertoire de rapports existant, écritures atomiques; conserver historiques et provenance. Ne jamais exporter chemins absolus, endpoints, payloads, traces, secrets ni preuves privées. Afficher textes localisés; IDs, verdicts, codes et hashes invariants (FR/EN puis profils multilingues existants).
