# Règles de calcul — PROPOSED

## 1. Axes indépendants
Version/dérive: `SAME`, `LOCAL_CHANGED`, `REMOTE_AHEAD`, `LOCAL_AHEAD`, `DIVERGED`, `UNKNOWN`; comparaison Git par relation d'ancêtres quand objets disponibles, pas par lexicographie de SHA. Version de release disponible séparée de la relation Git. Dirty `CLEAN`, `DIRTY`, `UNKNOWN`; empreinte exacte du diff/arbre pour une preuve de travail ou à défaut ne pas qualifier. Pas de fetch implicite. Les 5 positions (local, remote, release, target, qualified) ont chacune source et date; absence = null. Les versions de chaque package/profil sont indépendantes.

Compatibilité d'une frontière :
| Code | Couleur | Condition |
|---|---|---|
| ALIGNED | Vert | exigences approuvées satisfaites, preuve exacte fraîche et couverture suffisante |
| REVALIDATE | Orange | impact pertinent ou preuve expirée, sans incompatibilité prouvée |
| MISALIGNED | Rouge | violation démontrée d'une exigence approuvée (contrat/contrainte/sécurité) |
| BLOCKED | Violet | prérequis obligatoire identifié indisponible |
| UNKNOWN | Gris | relation/contrat/identité/observations insuffisants |
| NOT_APPLICABLE | Gris clair | absence de dépendance explicitement établie pour la portée (pas seulement non observée) |

`UPDATED` (bleu), `UPDATE_AVAILABLE` (jaune) sont des badges de version et non des verdicts de compatibilité. Preuves : `CURRENT`, `STALE`, `MISSING`, `FAILED`, `UNKNOWN`; conserver verdict natif PASS/FAIL/WARN/etc séparé. Un FAIL non interprétable comme rupture de contrat déclenche revalidation/investigation, pas rouge automatique. Une preuve stale conserve son verdict historique.

## 2. Évaluation ordonnée par frontière
1. Résoudre identités C0 et aliases de manière explicite. Alias ambigu -> UNKNOWN, ne pas fusionner. L'identité historique `boundary_key` reste inchangée; ajouter `edge_id` stable et lien vers elle si résolu. Dépendance = consumer -> provider; pour l'impact, parcourir l'inverse. Nœud = composant, pas simple nom de repo.
2. Distinguer déclarée par owner, approuvée humainement, observée statiquement, hypothèse. Une relation candidate n'impose aucune migration, aucun ALIGNED; ouvrir une revue. Rejetée/différée reste visible hors des obligations actives. Exigence optionnelle non adoptée = NOT_APPLICABLE seulement si non-adoption démontrée.
3. Évaluer contrainte par dialecte (`PEP440`, `SEMVER`, `EXACT`, `GIT_REF`, `OPAQUE`). Bibliothèques natives validées (packaging / moteur npm semver conforme), jamais comparaison lexicale ni conversion PEP440 en semver. Préversions, ranges, marqueurs d'environnement, peer/optional, workspace, git pins; si dialecte non supporté, résolution inconnue, pas d'installation. Les pins exacts SHA256, profil, version de contrat et révision propriétaire priment sur version de l'app. Vérifier références transitives de schéma. Même hash n'établit pas comportement; hash différent n'établit pas rupture sans règle explicite ou test.
4. Si prérequis d'analyse manquant -> UNKNOWN, sauf incompatibilité déjà démontrée. Si prérequis obligatoire d'exécution absent -> BLOCKED. Si violation prouvée -> MISALIGNED (garder les autres raisons). Si preuve manque/expire sur frontière évaluée -> REVALIDATE. ALIGNED uniquement si toutes exigences et preuves requises exactes. NOT_APPLICABLE requiert justification. Priorité agrégée pour la vue: MISALIGNED > BLOCKED > REVALIDATE > UNKNOWN > ALIGNED; NOT_APPLICABLE exclu. Afficher aussi compteurs, périmètre et incertitudes; pas de vert global si couverture partielle.

## 3. Changement et propagation
Comparer baseline immuable, observation réelle, cible hypothétique. Classifier chemins par règles propriétaires documentées : documentation seule (pas automatiquement sans impact si norme/config de contrat), interface, code interne, dépendance, schéma, runtime, sécurité, inconnu. Conserver old/new digest et IDs de capacité affectés. Le diff git local est indicatif, jamais autorisation. Pour chaque capacité modifiée, parcourir inverse des dépendances typées; les frontières d'un consommateur ne sont propagées plus loin que si leurs entrées/preuves peuvent changer, sinon arrêt justifié. Inconnu -> revalidation prudente des consommateurs plausibles et indicateur de couverture; ne pas déclarer toutes les autres compatibles. Changements multiples : union stable par edge/action, motifs conservés. Cycles : SCC, lot à coordonner; ordre topologique des lots fournisseur avant consommateur; aucune boucle infinie. Une nouvelle version disponible sans cible choisie = pas de travaux obligatoires.

Plan : action `REVIEW`, `ADAPT`, `REVALIDATE`, `RESOLVE_BLOCKER` ou `QUALIFY`; propriétaire, frontière/capacité, raisons, sources, prérequis, IDs de tests propriétaires, état et condition d'acceptation. Seuls les tests explicitement autorisés sont exécutables; une commande dans une fixture n'est jamais un ordre. Si obligation sans test enregistré, revue manuelle. Si un test échoue, bloquer ses dépendants, laisser les indépendants poursuivre.

## 4. Preuves et baseline
Une preuve actuelle doit référencer les révisions et empreintes exactes des deux extrémités, la règle/contrat et les schémas transitifs, configuration/profil, environnement, suite de tests, résultat, horodatage, politique de fraîcheur et provenance. Si l'environnement ou l'arbre dirty a changé sans empreinte vérifiable, preuve STALE/UNKNOWN. Reuse seulement avec règle d'invariance explicite et vérifiée, aucune conservation verte par défaut. Les preuves d'origine restent immuables. Éviter l'expiration arbitraire; TTL si propriétaire le définit, sinon changement pertinent ou politique de preuve.

Une baseline candidate regroupe les composants et frontières dans un périmètre explicite, références et digests des preuves, règles et inventaire exacts. Une baseline QUALIFIED exige couverture des obligations approuvées, observations stables, preuves courantes, aucune frontière obligatoire non résolue et revue explicite de l'autorité. Une baseline partielle peut être enregistrée comme candidate, jamais globalement qualifiée. Pas de retour arrière automatique : proposer le dernier état connu, le propriétaire décide. Ne pas confondre baseline diagnostique avec Release Set, activation ou gate Kristal.
