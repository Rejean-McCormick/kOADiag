> **6.0.3 — Politique actuelle :** [Profil Développement](GUIDE-DEVELOPPEMENT-V603.md). Les verrous d’intégrité des validations natives 6.0.2 sont retirés. Les descriptions 6.0.2 ci-dessous sont historiques ; ne pas les interpréter comme le comportement courant.

# kOADiag 6.0

**Mise à jour 6.0.2 :** voir [validations natives C0 et Doc Server](GUIDE-VALIDATIONS-NATIVES-V602.md). Le profil Documentaire est désormais disponible; Intermédiaire et Approfondie intègrent ces validations. Le guide ci-dessous conserve le périmètre historique 6.0.

## Valider l’écosystème

L’onglet **Validation** permet de choisir le niveau et de lire le plan avant de lancer. Sélectionner une ligne donne la commande propriétaire quand les chemins locaux sont disponibles. La progression indique les contrôles traités et actifs, le temps écoulé et la dernière activité. **Arrêter** interrompt les processus de la campagne et conserve le bilan partiel. Un test métier déjà envoyé à Docker peut avoir produit des données dans les bases de test.

**Historique** reprend les campagnes et les exécutions IK, y compris les résultats importés. **Outils avancés** conserve les analyses spécialisées de kOADiag, les rapports existants, les imports et les opérations sur les ports C0.

| Niveau | Budget | Contrôles |
| --- | --- | --- |
| Rapide | 2 min | Ports et santé des services essentiels, configuration Docker et authentification IK |
| Intermédiaire | 15 min | Campagne inter-applications bornée, OrgoDiag baseline et commandes métier courtes dont PGlite, KonnaxionDiag health-quick et contrats IK, Koali koali-system, SemantiK semantik, Kristal K32 |
| Approfondie | 60 min | Campagne inter-applications N00 à N13, OrgoDiag database, KonnaxionDiag backend, Koali koali-final, SemantiK standard, Kristal V10-Standard et parcours officiels disponibles |

Les temps indiqués sont des plafonds. Les niveaux exacts des profils propriétaires ont été revus dans les snapshots locaux. Une modification du profil ou de ses dépendances requiert une nouvelle revue avant exécution. Les campagnes navigateur, les captures d’écran, les émulateurs et les qualifications de livraison restent dans les diagnostics propriétaires. MediKristal est hors périmètre.

## Prérequis qui concernent la validation approfondie

- Démarrer les services de test nécessaires. Pour IK, utiliser le projet Orgo isolé déjà préparé, la pile Konnaxion Docker E2E avec Worlds et le fichier dotenv local existant `backend/.envs/.local/.django`. Le jeton et les autres valeurs privées restent dans la configuration locale.
- Indiquer un World composé de données de test. La campagne Approfondie demande une confirmation pour le test métier et utilise l’attestation temporaire de kOADiag. En l’absence de World, le contrôle est signalé bloqué et les autres contrôles continuent.
- OrgoDiag applique sa propre politique d’exécution pour le PostgreSQL natif. Le moteur vérifie le conteneur de test et sa publication locale avant d’appeler le profil `database`. Les contrôles propriétaires qui exigent une autorisation locale la signalent dans leur rapport.
- Le catalogue utilise les chemins recensés dans les snapshots. Une installation ou dépendance introuvable apparaît dans le bilan. Ce profil KristalDiag est celui du Framework v10 draft.3.1 fourni. Il ne migre aucun dépôt.

## Ce que le bilan établit

Les rapports de campagne sont enregistrés sous `reports/Diagnostic-kOA-Digital-Ecosystem/campagnes/`. Les résumés propriétaires produits pendant la campagne restent accessibles depuis le bilan. La présence d’un PASS importé renseigne l’historique. Un PASS de campagne exige des résultats issus de la campagne en cours pour les contrôles prévus.

Le parcours officiel Konnaxion → Orgo → Konnaxion couvre les deux frontières IK correspondantes. Avec le registre du snapshot de départ, **EncyKlopedia → Daat** et **Daat → Kristal-Framework** restent signalées comme bloquées faute de parcours officiel raccordé. Ces deux lignes empêchent un PASS global approfondi. La campagne ne transforme pas un succès métier local en certification de livraison.

## Ligne de commande

Depuis le dossier kOADiag dans PowerShell 7.

```powershell
python .\Diagnostic-kOA-Digital-Ecosystem-CLI.py campagne intermediaire --plan
python .\Diagnostic-kOA-Digital-Ecosystem-CLI.py campagne intermediaire --root 'C:\mycode'
python .\Diagnostic-kOA-Digital-Ecosystem-CLI.py campagne approfondie --root 'C:\mycode' --world 'fp-electromecanique-informatique' --confirm-e2e 'TEST E2E'
```

La commande approfondie avec E2E exige une attestation encore valide pour le World choisi. La CLI utilise le même moteur, les mêmes budgets et les mêmes rapports que l’interface.
