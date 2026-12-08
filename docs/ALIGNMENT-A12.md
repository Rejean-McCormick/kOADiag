# A12 — Découverte et revue contractuelle

Alignement → Contrats C0… → Découverte et matrice A12… ouvre six onglets:
Couverture, Découvertes, Propositions C0, Matrice, Flux historiques, Mandats IA.
Recherche et filtre de famille; observation locale en thread, sans exécution
propriétaire. Export revue + mandats IA indique le chemin du dossier privé.
Exporter mandat sélectionné crée un Markdown destiné à toute IA autorisée.
Sélectionner NEW_REVIEW / CHANGE_REVIEW avant de préparer un registre candidat
privé; les sources sont réobservées. Ne jamais copier ce registre sans revue C0.

Consentement distinct « Découverte A12 (privé) » (A9 et A11 doivent être actifs).
Une observation A12 est collectée par nouvel inventaire archivé; le premier
contrôle peut reprendre l'inventaire courant. Aucun rattrapage de tout l'historique.
Le dossier local est conservé dans `discovery-reviews`, les propositions dans
`discovery-proposals`, les mandats dans `discovery-mandates`, sous la racine privée
existante du scope. Audit reçoit les métadonnées seulement, queue durable et
rejeu idempotent. Les données A9/A11 sont inchangées.

Limites: 350 dossiers, profondeur 7, 2500 entrées par dossier, 100 fichiers
candidats par dépôt, 4000 total; fichiers ≤2 Mo; listes de rapports bornées.
La couverture reste partielle même si aucune limite n'est rencontrée. Pas de
validation des versions YAML, pas de déduction à partir d'un nom de fichier,
pas de qualification métier, pas de validation de signatures natives.
