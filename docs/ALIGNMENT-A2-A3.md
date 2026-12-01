# Alignment A2–A3 — première livraison locale (sur 6.0.3 + A1 Fix1)

**Statut : implémentation partielle, non qualifiante.** Ce lot ne change ni C0, ni les contrats propriétaires, ni les validations natives, ni la version applicative. Il ne lance aucun test métier, service ou accès réseau; les observations Git sont locales. Il ne publie ni ne synchronise vers Audit.

## Utilisation

1. Ouvrir Alignement et Observer. L'inventaire (0–70 %), les déclarations (70–85 %), la vérification des entrées/révisions (85–99 %) sont des phases pondérées, pas une estimation temporelle. 100 % uniquement après vérification des formats. Annulation coopérative.
2. Exporter JSON privé dans un dossier de ton choix. Le sous-dossier horodaté est immuable pour l'outil; il contient `SHA256SUMS.json` et cinq JSON.
3. Après une mise à jour, relancer Observer. Par défaut la dernière observation réussie dans cette session devient la référence suivante. Pour une comparaison durable, choisir explicitement le sous-dossier d'un ancien export contenant `inventory.json` et `SHA256SUMS.json` avec **Choisir référence…**. Cette référence reste fixée jusqu'à Effacer. Les anciens exports A1 sont acceptés (sans historiques des pins). Ne pas choisir le dossier parent des runs. La référence n'est pas une baseline qualifiée. Le rapprochement compare les IDs; une disparition n'est pas une preuve de suppression.
4. Les filtres CHANGED, IMPACT, CANDIDATE, REVALIDATE, MISALIGNED et BLOCKED sont indépendants du périmètre. La couleur de la ligne résume le dépôt (pas une qualification de chacun de ses packages). Sélectionner une ligne pour les raisons, contrats, empreintes, chemins d'impact et actions. Le bouton Plan d'action montre l'ordre indicatif, les cycles et les flux à revoir. Le rapport privé contient les IDs exacts.

### Signification

- CHANGED : différence de version, SHA de commit, empreinte d'un manifeste ou d'un pin observée par rapport à une référence. Un arbre dirty sans empreinte complète est une incertitude, pas la preuve d'un nouveau changement.
- IMPACT : chemin possible de dépendances déclarées, du fournisseur vers les consommateurs; propagation prudente au niveau du dépôt, sans déduction d'une rupture de capacité. La couverture est toujours PARTIAL.
- CANDIDATE : écart de contrainte ou de copie épinglée non approuvé pour l'alignement local. Revue, pas migration obligatoire.
- MISALIGNED : contrainte locale obligatoire explicitement approuvée, violation observée avec identité vérifiée; ou copie DaaT non conforme à son inventaire SHA explicitement approuvé. Ne signifie pas panne runtime.
- REVALIDATE : preuve courante absente ou impact/écart nécessitant revue/validation; un pin fournisseur différent n'impose pas de migrer une copie offline historique.
- BLOCKED : dépôt obligatoire absent pour une exigence approuvée ou pour un flux historique obligatoire approuvé (blocage de la revue locale, pas preuve de panne du déploiement).
- UNKNOWN : couverture, identité, dialecte, décision ou preuve insuffisante. Aucun ALIGNED dans ce lot.

## Sources et règles

- Réutilise les registres canoniques A1, les manifestes déjà recensés (y compris packages imbriqués), et le registre de frontières `koa-ecosystem-diag.boundaries.local.json` en lecture seule.
- Python PEP 621 : noms normalisés selon PEP 503, contraintes PEP 440 via `packaging`. Marqueurs/extras/groupes optionnels : non résolus. npm : noms exacts, versions SemVer exactes uniquement; ranges npm, tags, URLs, workspace et autres dialectes non évalués. Poetry/Cargo : déclarations candidates opaques. Pas de résolution de lockfiles ou d'installation. Une correspondance de nom unique est un candidat, jamais une preuve de résolution effective. Un nom ambigu est une lacune.
- DaaT : `contracts/owners/ik/SHA256SUMS.json` et `src/daat/resources/contracts/owners/ik/SHA256SUMS.json`, comparés à leurs copies locales et à l'arborescence propriétaire IK (`contracts/schemas`, `contracts/profiles/kristal`, `adapters/daat/kristal.lock.json`). Ces deux copies sont distinctes, pas 18 contrats uniques. Mapping limité aux chemins vérifiés dans les snapshots. Aucune migration implicite vers un standard Kristal plus récent.
- Les anciennes frontières décrivent souvent un flux producteur → destinataire. Elles gardent leur `boundary_key`, décisions et provenance; elles ne sont pas renversées silencieusement en dépendances. Les flux approuvés obligatoires affectés sont visibles pour revalidation; les autres restent candidats/inactifs. Aucun statut de qualification historique ne devient une preuve actuelle. Les 9 noms non résolus du snapshot restent des lacunes plutôt que des alias supposés.
- Le graphe C0 d'architecture et les interfaces historiques ne sont pas intégrés comme dépendances prouvées dans ce lot. La couverture exhaustive des contrats propriétaires, les références de schéma transitives, la classification par capacité et le moteur complet SemVer restent à faire.
- Les registres/manifeste lus sont vérifiés par empreinte, les révisions Git des extrémités des dépendances sont relues via le lanceur A1 Fix1 sans fenêtre Windows. Il ne s'agit pas d'un snapshot atomique du disque. Aucun arbre dirty n'est qualifié. L'empreinte de fichier prouve des octets, pas un comportement. Les écarts d'identité/révisions sont visibles dans les lacunes.
- Les actions de revue de candidats et de correction des exigences approuvées sont ordonnées fournisseur avant consommateur lorsque possible; les cycles sont regroupés sans dépendances internes artificielles. Tous les tests natifs restent manuels : `test_ids=[]` signifie qu'aucun test propriétaire n'a été autorisé dans ce lot.

## Revue locale explicite (facultative)

Ne créer ce fichier qu'après avoir vérifié avec le propriétaire que la contrainte déclarée est bien une obligation de **compatibilité des checkouts locaux**, pas seulement une dépendance d'un package publié. Il n'est ni livré ni modifié par l'installateur. Une approbation n'est pas une qualification.

Dans `kOADiag/koa-alignment-reviews.local.json` :

```json
{"format":"koa.alignment.local-reviews.v1","reviews":[{"edge_id":"COPIER_ID_DE_dependencies.json","rule_sha256":"COPIER_RULE_SHA256_DE_alignment-details.json","review":"APPROVED","required":true}]}
```

Les placeholders doivent être remplacés par les valeurs exactes exportées. Une entrée n'est active que si l'ID et l'empreinte de la règle candidate correspondent à l'observation actuelle. Cette empreinte exclut l'horodatage mais inclut le SHA de la déclaration source; une déclaration modifiée nécessite revue. `required:false` ne prouve pas une non-adoption. Les contraintes non interprétées restent UNKNOWN. Les décisions du registre historique ne sont jamais réécrites. Ne pas publier ce fichier ou les rapports privés automatiquement.

## CLI (depuis kOADiag)

`py -3 Diagnostic-kOA-Digital-Ecosystem-CLI.py alignment analyze --root C:\mycode --out C:\temp\koa-private-alignment`

`py -3 Diagnostic-kOA-Digital-Ecosystem-CLI.py alignment analyze --root C:\mycode --reference C:\temp\koa-private-alignment\<run_id> --json`

`alignment observe` conserve son contrat A1. Codes retour : 10 = observation non qualifiée (normal), 20 = erreur, 130 = annulé. `--reference` uniquement avec `analyze`. Les digests inventory/dependencies portent sur les octets JSON UTF-8 avec indent=2 et LF final (pas JCS). Le rapport utilise les schémas candidats du dossier de conception, plus un sidecar privé `alignment-details.json` versionné. Validation des IDs, liens, digests, ordre des actions; aucun résultat ALIGNED ni preuve native importée. Pas de promotion de référence en baseline qualifiée.

## Recette et limites

Tests A1/A2/A3 et suite historique exécutés sur Linux, smoke Tkinter via Xvfb. Windows : installer, relancer Observer, vérifier progression, absence de consoles parasites, comparaison d'un export, filtre IMPACT et plan d'action. Pas de modification de C0/Audit ni migration générale des contrats. A3 reste partiel : preuves natives exactes, invalidation fine, classification par capacité, qualification et baselines A5, intégration Audit A6 à réaliser. Libellés d'interface actuels FR, IDs et codes indépendants de la langue; ressources de localisation à compléter en A4.
