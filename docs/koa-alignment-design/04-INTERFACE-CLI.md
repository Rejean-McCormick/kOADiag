# Interface et CLI — proposition

## Onglet principal Alignement
À côté de Validation, Historique et Outils avancés. Vue synthèse : compteurs par statut et couverture, source/date, mode observation/simulation/qualification, sélection du périmètre (C0 / compagnons / tous), recherche et filtres. Table : composant, repo/package, locale, distante (source/date), release, cible, qualifiée, état Git, état compatibilité, fraîcheur preuve, prochaine action. Tri stable, colonnes masquables; détails de toutes les versions si repo multi-package. Aucune version fictive; afficher « inconnue » et la cause. Couleur + texte + icône, accessible sans couleur. Le statut d'alignement est indépendant des badges de versions.

Vues : Versions (table), Frontières (matrice directionnelle ligne consommateur/colonne fournisseur; multi-contrats au clic, blanc inconnu ≠ aucune dépendance), Graphe (impacts et chemin explicatif), Plan (lots, cycles, prérequis, responsable, tests), Historique (diffs), Baselines (candidate / qualified). Vue agrégée système puis détail repo/composant. Sur 58 dépôts, privilégier filtrage, virtualisation si nécessaire; ne pas afficher par défaut un pavé dense sans légende.

## Parcours opérateur
1. Ouvrir Alignement : charger dernière observation avec date, jamais la présenter comme actuelle si périmée. Rafraîchir local -> scan passif asynchrone annulable, indicateur de progression et couverture; aucune mutation d'un dépôt.
2. Choisir version cible ou observation à comparer -> simulation identifiée, aucune écriture dans les états réels. Entrée absente = inconnue; distinguer scénarios du dernier scan réel.
3. Cliquer une cellule -> contrat, contrainte, preuve, révisions, raisons, fichier source relatif, action et test. Montrer les preuves privées localement seulement.
4. Sélectionner les actions de validation et confirmer -> plan d'exécution propriétaire avec profil, préconditions et effets, sans lancer N14; les actions d'adaptation sont des mandats humains/IA, non des modifications automatiques.
5. Recalculer avec preuves exactes -> proposer baseline; revue explicite avant qualification. Export local JSON/CSV, export Audit séparé et privé.

## CLI proposée (non implémentée)
Sous-commandes nouvelles, à intégrer après vérification du parser actuel :
```
py -3 Diagnostic-kOA-Digital-Ecosystem-CLI.py alignment observe --root C:\mycode
py -3 Diagnostic-kOA-Digital-Ecosystem-CLI.py alignment compare --from RUN_ID --to RUN_ID
py -3 Diagnostic-kOA-Digital-Ecosystem-CLI.py alignment simulate --from RUN_ID --target cible.json
py -3 Diagnostic-kOA-Digital-Ecosystem-CLI.py alignment plan --run-id RUN_ID
py -3 Diagnostic-kOA-Digital-Ecosystem-CLI.py alignment export --run-id RUN_ID --out resultat.json
```
`observe` offline par défaut; option distincte d'observation distante à définir, pas de fetch caché. `plan` read-only. Pas de commande automatique de qualification ni exécution avant lot dédié. Codes proposés : 0 analyse achevée sans obligation ouverte, 10 analyse achevée avec obligations ouvertes/UNKNOWN, 20 erreur d'entrée/exécution; annulation explicite distincte (130). CLI et Tkinter mêmes résultats, stdout JSON si `--json`, messages humains sur stderr; IDs stables et localisables.
