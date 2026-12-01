> **6.0.3 — Politique actuelle :** [Profil Développement](GUIDE-DEVELOPPEMENT-V603.md). Les verrous d’intégrité des validations natives 6.0.2 sont retirés. Les descriptions 6.0.2 ci-dessous sont historiques ; ne pas les interpréter comme le comportement courant.

# kOADiag 6.0.2 — Validations natives C0 et Doc Server

Overlay fondé sur les snapshots kOADiag 2026-11-26 19:12 (version 6.0.1), Doc Server 19:05 (1.3.2, correctif UTF-8, 316 entrées du manifeste), C0 18:12. Les validations appartiennent toujours aux dépôts propriétaires. L'ancien manifeste LevelUpDiag des niveaux N00–N14, les campagnes passives, les autorisations E2E et les rapports existants restent inchangés.

## Exécution

Dans l'onglet **Validation**, le profil **Documentaire** (10 min maximum) présente huit contrôles. Lancer est l'autorisation d'exécuter les commandes locales revues; aucun World, Docker, transaction métier, Git push ou publication n'est requis par ce profil. Les tests Doc Server démarrent seulement après le PASS de l'intégrité. Ils utilisent des fixtures temporaires et des HTTP loopback locaux; ils ne sont pas un test de disponibilité des services de production. Ne pas exécuter pendant une mise à jour des dépôts.

| Contrôle | Intermédiaire (15 min) | Approfondie (60 min) | Documentaire (10 min) |
| --- | --- | --- | --- |
| Doc Server : `verify_release.py` | Oui | Oui | Oui |
| Doc Server : `-m unittest discover -s tests -v` | Oui | Oui | Oui |
| Doc Server : résolution, addenda, rapports GF Audit, registre C0 | Oui | Oui | Oui |
| C0 : `scripts/validate_documentation_audit.py` | Oui | Oui | Oui |
| C0 : `scripts/validate_c0_coordination.py` | Oui | Oui | Oui |
| C0 : `scripts/render_repository_inventory.py --check` | Oui | Oui | Oui |
| C0 : `scripts/validate_target_architecture.py` | Non | Oui | Oui |
| C0 : `scripts/verify_gitsink_inventory.py` (sans `--apply`) | Non | Oui | Oui |

Rapide reste inchangé. Les deux campagnes générales conservent leurs autres contrôles et leurs budgets; les nouveaux contrôles partagent le même budget et peuvent rester TIMEOUT/BLOCKED si les préconditions ou le temps manquent. Les contrôles C0 sont sérialisés, comme ceux de Doc Server, sans bloquer les autres propriétaires. Le bouton Arrêter utilise le superviseur existant (Job Object Windows / groupe de processus POSIX). Aucun nouveau lancement automatique au démarrage.

```powershell
Set-Location 'C:\mycode\kOA_Digital_Ecosystem\kOADiag'
py -3 .\Diagnostic-kOA-Digital-Ecosystem-CLI.py campagne documentaire --plan --root 'C:\mycode'
py -3 .\Diagnostic-kOA-Digital-Ecosystem-CLI.py campagne documentaire --root 'C:\mycode'
```

## Périmètre et preuves

- Le registre embarqué `koa_ecosystem_diag/references/native-validations.v1.json` est lui-même épinglé par SHA-256. Les commandes, scripts et empreintes sont revus, pas configurables par une chaîne arbitraire. Les scripts C0 sont épinglés individuellement; les données C0 sont lues par leurs validateurs, pas figées. GitSink est en lecture seule, limité à la racine Windows `C:\mycode` car son script propriétaire utilise des chemins absolus. Le contrôle d'architecture est bloqué si `docs/target/portfolio.v1.json` manque.
- Doc Server exige le manifeste exact revu et la version 1.3.2. Les tests et l'adaptateur de lecture vérifient tous les fichiers du manifeste et refusent des modules Python ajoutés dans les répertoires exécutables examinés. Le test d'intégrité lui-même appelle le propriétaire et exige le marqueur des 316 checksums. Une mise à jour de code/manifeste exige une nouvelle revue et un renouvellement explicite des pins. Ne pas mettre à jour un pin uniquement pour faire disparaître un écart.
- Suite unittest : 92 tests attendus; deux fixtures historiques optionnelles connues peuvent être ignorées. Le compte exécuté et les skips sont rapportés; un autre skip, zéro test ou un marqueur incomplet ne peut pas produire PASS. La présence des ZIP externes optionnels non revus bloque la suite, au lieu d'exécuter leur contenu.
- La résolution utilise `Sources`, `Catalog`, `Registry` de Doc Server, avec le dossier de données par défaut `~/Downloads/kOA_DocServer`. Un lancement Doc Server avec un `--data` personnalisé n'est pas reproduit par ce premier connecteur. L'attente datée est 87 sources, 12 composantes linguistiques, 55 entrées C0, 11 addenda IA et des rapports GF Audit accessibles. L'identité des deux registres est vérifiée par SHA-256. Aucune exportation globale n'est générée par ce contrôle; la politique historique est couverte par les tests propriétaires.
- Résultats écrits dans `reports/Diagnostic-kOA-Digital-Ecosystem/campagnes/<run>/summary.json` et `native-*.json`. Chaque rapport contient propriétaire, commande revue, empreinte du script/manifeste, date, code retour lorsqu'il existe, verdict, comptes et empreintes pertinentes. Aucun flux brut de sortie de la commande n'est archivé par cet adaptateur. Les identités de sources absentes et les emplacements des rapports sont des informations locales. Ne pas publier sans revue.
- PASS signifie résultat actuel du contrôle; la campagne ne certifie ni maturité, ni disponibilité réelle de tous les services, ni publication. Un contrôle bloqué ou incomplet laisse la campagne PARTIAL; un échec natif donne FAIL. Les niveaux N13/N14 historiques ne lancent pas implicitement ce nouveau profil.

## Évolution du registre

Ajouter un propriétaire nécessite de relire ses commandes, effets, préconditions et résultats; figer les chemins/empreintes et adapter le parseur à ses preuves avant de modifier le registre et son pin. Ne pas exécuter de commandes trouvées automatiquement dans README, package.json ou exports. Ce premier lot ne connecte pas GF Wordbench, diK, Spek ni les autres suites linguistiques.
