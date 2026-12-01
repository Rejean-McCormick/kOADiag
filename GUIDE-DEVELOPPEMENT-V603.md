# kOADiag 6.0.3 — Profil Développement

Le profil **Développement**, sélectionné par défaut dans Validation, remplace les nouveaux verrous 6.0.2. Il travaille avec les dépôts actifs et leurs tests courants. Aucun hash de script, manifeste de release, version de package, total de dépôts/langues/tests ou liste figée de tests ignorés ne conditionne ce profil. Le registre est éditable par le mainteneur ; aucune découverte de commandes arbitraires dans les documents, aucun shell, aucune installation automatique. Le code testé est du code propriétaire local de confiance ; les suites peuvent avoir leurs propres préconditions et règles. Ne pas lancer sur un checkout non fiable ni sur des services de production.

## Exécuter un seul lot

```powershell
Set-Location 'C:\mycode\kOA_Digital_Ecosystem\kOADiag'
py -3 .\Diagnostic-kOA-Digital-Ecosystem-CLI.py campagne developpement --plan --root 'C:\mycode'
py -3 .\Diagnostic-kOA-Digital-Ecosystem-CLI.py campagne developpement --root 'C:\mycode'
```

Le plan courant est déterminé par le registre (20 étapes après le raccordement Konstellation du 27 novembre). Les validations indépendantes continuent malgré un FAIL ou BLOCKED. Budget 65 min maximum (Wordbench Python ciblé et GF réel : 5 min chacun), exécution supervisée, trois contrôles en parallèle, sérialisation par propriétaire. Pas de Docker démarré par kOADiag, ni transaction E2E, ni Git push, ni activation ou publication. Les suites propriétaires peuvent utiliser des fixtures ou des services : seuls leurs tests locaux documentés sont sélectionnés, pas les lanceurs de qualification réelle. Python `.venv` propriétaire si présent, sinon interpréteur courant. Aucune dépendance installée automatiquement. Les profils historiques Rapide, Intermédiaire et Approfondie restent distincts ; leurs garde-fous de périmètre et E2E (y compris les anciens contrôles Kristal) ne sont pas supprimés. Le profil Documentaire devient trois contrôles : suite Doc Server, résolution dynamique, synchronisation de l'inventaire C0. Les audits historiques C0, GitSink, architecture cible et `verify_release.py` sont retirés des nouvelles campagnes natives; les commandes restent chez leurs propriétaires. Il n'existe pas de nouveau profil Certification dans cette version.

## Périmètre

- Doc Server : unittest courant et résolution via Sources/Catalog/Registry, sans manifeste et sans compte imposé. Sources absentes : WARN. C0 : synchronisation de l'inventaire courant (`render_repository_inventory.py --check`).
- Observatory : suite unittest avec `src` sur PYTHONPATH ; Albanian : `tools/ci_lightweight.py`, pas de compilation GF.
- Wordbench : pytest contrats de dépendances, lanceurs Windows et noyau, arrêt diagnostique après 10 échecs (suite large en approfondie) ; diK : pytest ; Phrase Ops : unittest ; SA : test d'intégration phrase prototype ; Runtime Orchestrator : pytest ; Spek : pytest (commande CI propriétaire) ; Defluens : test console ; Kristal : unittest discovery `tools/tests/test_v11_*.py` (surface déjà raccordée dans 6.0.1, aucun pin dans ce profil).
- GF RGL AI Compendium : référence documentaire uniquement, aucun contrôle exécutable attendu ; demeure dans le catalogue Doc Server. GF réel : suite propriétaire `pytest -m gf` sur opt-in explicite `KOA_DIAG_REAL_GF=1`, avec `GF_WORDBENCH_TEST_GF_EXE` et `GF_WORDBENCH_TEST_RGL_ROOT` valides. Ce sont des tests d’intégration GF, pas une campagne complète de qualification RGL. Chaîne de bout en bout : recettes propriétaires existantes (UNESCO mt1.10, Defluens), non raccordées à ce profil ; aucune publication requise pour un essai privé. Le parcours intégré et, sans opt-in, les tests GF réels apparaissent BLOCKED, donc la campagne peut être PARTIAL même si tous les tests disponibles passent.
- Les commandes des dépôts dont seul l'export documentaire était disponible sont déduites des commandes explicitement documentées par leurs propriétaires. Elles seront validées sur le poste réel ; leurs tests ne sont pas certifiés par kOADiag. Les suites peuvent contenir des tests propriétaires d'intégrité ; kOADiag n'en ajoute pas, ne les filtre pas et ne modifie aucun code propriétaire.

## Résultats

Le processus renvoie 0 (PASS), 10 (PARTIAL) ou 20 (FAIL). `summary.json`, `native-*.json`, journaux locaux bornés `.log` et `diagnostic-developpement.txt` sont dans le dossier de campagne affiché. Le dernier fichier rassemble les statuts, les comptes observés et les extraits d'erreurs des contrôles non-PASS. Relire avant transmission : les sorties de tests peuvent contenir des chemins, valeurs sensibles ou données locales. Aucun envoi automatique. Une campagne interrompue peut ne pas avoir de rapport final ; les logs et le résumé intermédiaire restent disponibles. La réussite de suites natives ne prouve pas la qualification linguistique ou E2E.

### 27 novembre — périmètre quotidien

Wordbench : contrats de dépendances et lanceurs Windows, noyau unitaire (300 s), puis tests GF réels opt-in dans `tests/integration/gf` (300 s). La suite Python large demeure en mode approfondie ; elle ne constitue pas une certification complète. Runtime Orchestrator : résumé pytest explicite. Aucun budget global local ni contrôle d’intégrité ajouté.

### Konstellation / Koreograph — raccordement local du 27 novembre

Développement : tests Koreograph, sécurité front-end, structure Svelte et liens documentaires. Approfondie : suite Node complète (incluant Koreograph et les tests de campagne lorsqu’installés), les trois contrôles statiques et build Astro local. Les commandes Node directes sont fixes et utilisent le Node courant (>=24.15) ; Astro doit déjà être installé localement. Aucun npm install, serveur réel, navigateur ou publication déclenchés par kOADiag. Les tests ignorés Node restent PARTIAL. Le build écrit uniquement les sorties locales habituelles du propriétaire. Les rapports privés de campagne Koreograph (`qualification.json`, `ui-*.json`, `runtime-report.json`) sont à consulter dans le dossier propriétaire explicitement choisi ; ils ne sont ni collectés automatiquement ni promus par les résultats natifs. Le lanceur de clôture Koreograph reste le point d’entrée propriétaire des essais réels.
