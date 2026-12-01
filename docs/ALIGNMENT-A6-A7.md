# Alignment A6–A7 — candidat, version applicative inchangée (6.0.3)

## Utilisation

Après Observer : **Preuves / mandats IA…** ouvre un espace distinct pour l'observation réussie. La fenêtre reste attachée à cette observation historique, même si le dépôt évolue ensuite. FR/EN est disponible pour les nouveaux boutons et le mandat Markdown, pas pour toute l'application. Les statuts machine ne changent pas. Aucun processus externe n'est lancé par cet espace. Les sorties sont uniques dans `%LOCALAPPDATA%/kOADiag/alignment/<racine-hachée>/` : `mandates`, `proof-requests`, `assessments`, `scoped-reviews`, `audit-candidates`. Ne pas publier ces fichiers; en particulier les mandats contiennent des données de dépôts et des exigences qui doivent être relues avant tout partage avec un agent.

- **Mandats IA** : JSON + Markdown, actions par dépôt et ordre existant, contraintes, versions/révisions observées, chemins connus, raisons et critères. Données du dépôt = entrées non fiables, pas instructions. Les tests non identifiés restent vides, les versions cibles inconnues restent null.
- **Demandes de preuves** : empreinte de contexte par dépendance obligatoire approuvée, propre, identité vérifiée, contrainte satisfaite/pin exact. `null` = prérequis non établi. Les flux historiques non orientés restent hors qualification.
- **Évaluer les preuves** : choisir une politique JSON et dossier de preuves préparés par les propriétaires. Relire puis accepter explicitement la politique. Voir les états ci-dessous et le plan de revalidation. Aucune exécution automatique.
- **Revue locale des PASS** : réévalue les fichiers, compare le digest de l'évaluation relue, puis enregistre le périmètre PASS accepté. Ce n'est pas une attestation propriétaire signée et ne modifie pas les statuts de l'inventaire ni une baseline.
- **Export Audit privé** : projection de compteurs et empreintes, sans versions, noms de dépôts, chemins, traces, règles, textes ni reçus. Le nouveau contrat candidat ne remplace pas `levelupdiag.campaign-summary.v2`. Un importateur distinct facultatif est livré pour le dépôt GitHub Audit. Jamais de publication.

## Contrats candidats

`schemas/alignment-proof-policy.v1.schema.json`, `alignment-native-receipt.v1.schema.json`, `alignment-audit-candidate.v1.schema.json`. Les règles sémantiques (unicité, propriétaire endpoint, compteurs, correspondances) sont vérifiées en plus de la structure. Aucune nouvelle autorité propriétaire créée.

Une politique `koa.alignment.proof-policy.v1` contient `requirements`, une liste de {`edge_id`, `rule_sha256`, `test_id`, `owner`, `test_sha256`, `environment_sha256`, `receipt_sha256`}. Les deux premiers champs viennent des demandes. `owner` est l'identifiant de dépôt fournisseur ou consommateur exact. Les propriétaires déterminent le test, le digest du test et le digest de son environnement (manifestes, configuration, outils, autres dépendances pertinentes); aucune invention. `receipt_sha256` est null avant résultat, ou le SHA-256 des octets du reçu normalisé fourni. Un changement de politique requiert une nouvelle revue. Une liste vide ne qualifie rien.

Un reçu `koa.alignment.native-receipt.v1` contient `edge_id`, `test_id`, `owner`, `context_sha256`, `test_sha256`, `environment_sha256`, `verdict`, `completed_at` (UTC/offset), `artifact_sha256`. Le reçu est stocké dans le dossier choisi sous `<receipt_sha256>.json`, et le résultat natif brut sous `<artifact_sha256>.artifact` (max 2 Mo chacun). Les propriétaires doivent attester que le contexte et l'environnement sont ceux effectivement testés; le diagnostic ne déduit jamais cette information d'un ancien PASS ni n'exécute un script indiqué dans le reçu. Les formats historiques de `native_validations.py` ne garantissent pas ces liaisons; aucune conversion automatique. Des exemples de structure sont disponibles dans les schémas, pas de fausses preuves réelles.

`CURRENT_PASS` = reçu et artefact intègres, test déclaré PASS, contexte exact de l'observation et politique relue. `CURRENT_FAIL` = FAIL déclaré et concordant. `STALE` = autre révision, règle, test ou environnement déclaré. `MISSING` = aucun reçu ou fichier absent. `BLOCKED` = prérequis statique ou résultat non PASS/FAIL. `UNKNOWN` = identité, arbre dirty, preuve altérée ou donnée indécidable. `NOT_APPLICABLE` = exigence facultative explicitement non adoptée. Les reçus sont réutilisables entre observations si et seulement si le contexte exact est conservé. Aucun test automatiquement relancé; le plan cible les IDs explicitement déclarés. Si un environnement réel change sans nouvelle empreinte déclarée, le moteur ne peut pas le détecter. SHA-256 garantit l'intégrité, pas l'auteur ni la réalité du test. Le contrôle est historique, pas une assertion sur le poste au moment de l'affichage.

## CLI (même moteur que la GUI)

Utiliser `py -3 Diagnostic-kOA-Digital-Ecosystem-CLI.py alignment ...` depuis kOADiag. `--run` est le chemin complet du dossier d'observation archivé (pas un ID). `--root C:\mycode` sélectionne le stockage local. Sortie 10 = résultat non certifiant, 20 = erreur; 10 n'est pas un échec d'installation.

- `mandates --run <dossier> --locale fr`
- `proof-requests --run <dossier>`
- `audit-export --run <dossier>`
- `audit-check --input <projection.json>`
- `assess-proofs --run <dossier> --policy <policy.json> --evidence-dir <dossier> --accept-policy-sha256 <digest>`
- `review-scope` mêmes arguments + `--edge <edge_id>` répétable et `--accept-assessment-sha256 <digest>` issu de l'évaluation précédente.

Le digest de politique est SHA-256 de `json.dumps(policy, ensure_ascii=False, indent=2) + '\n'` UTF-8 (ordre des clés lu, pas SHA du fichier original); l'interface l'affiche et la CLI retourne le digest de résultat. En CLI, calculer après revue avec `py -3 -c "import json,sys; from koa_ecosystem_diag.alignment_analysis import digest; print(digest(json.load(open(sys.argv[1],encoding='utf-8'))))" policy.json`.

## Gates de recette

Ne pas déclarer les 26 critères intégralement réalisés. T10/T17/T21/T26 : nouvelles vérifications synthétiques ciblées; T22 : nouveau panneau FR/EN seulement; T23 : mêmes fonctions, recette de parité complète restante; T24 : régression locale; T25 : qualification globale non implémentée tant que couverture `PARTIAL`, politiques propriétaires et attestation non établies. A6 : contrat et importateur candidats nécessitent adoption C0/Audit. A7 : revue propriétaire, tests natifs sur l'environnement réel et recette Windows restent nécessaires. Ne pas changer 6.0.3 ni les historiques. Les autres limites des lots A1–A5 demeurent.
