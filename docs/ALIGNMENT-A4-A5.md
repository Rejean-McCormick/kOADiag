# Alignment A4–A5 — kOADiag 6.0.3 (lot incrémental)

Prérequis : A1 Fix1 et A2–A3 déjà installés. Aucun changement des versions propriétaires, des tests natifs ni du registre C0. Les contrats de qualification proposés en A0 restent candidats. Les observations et les simulations ne constituent pas une certification.

## Interface

- Observer : scan local existant, progression et annulation conservées. Une observation réussie est archivée automatiquement dans `%LOCALAPPDATA%\kOADiag\alignment\<identifiant-racine>` (hors dépôt; sur Linux, `~/.local/share/kOADiag/alignment`). Le prochain scan utilise la dernière archive de cette racine, sauf référence explicite ou Effacer (sans référence pour un scan). Aucune suppression automatique. Si l'écriture échoue, le résultat reste consultable et l'erreur est visible. Une archive endommagée bloque la référence automatique; choisir une référence valide ou Effacer pour continuer.
- Une ligne par dépôt; déplier pour voir les packages. Une version unique de package affichée avec `(pkg)` n'est pas une version propriétaire du dépôt. Les identifiants complets sont dans le détail.
- Matrice : ligne = consommateur, colonne = fournisseur, cellule cliquable. Les cellules vides ne signifient pas absence de dépendance. Statuts agrégés par gravité; les détails conservent tous les contrats. Les flux historiques ne sont pas convertis en dépendances. Le filtre peut réduire les deux axes; les libellés peuvent défiler avec la matrice.
- Historique / baselines : sélectionner deux observations archivées et comparer leurs différences, ou fixer l'une comme référence. Comparaison pure sur archives, pas une nouvelle évaluation de compatibilité; les dépendances disparues sont signalées, les impacts transitifs utilisent le graphe de l'observation Après. Une archive A1 est lisible, mais ne permet pas d'évaluer les différences de contrats si ces données manquent.
- Simulation : sélectionner un dépôt ou un package et, facultativement, une version cible. Affiche les chemins d'impact sous forme d'arbre, ainsi que les contraintes directement évaluables du package sélectionné. Les impacts sont conservateurs au niveau dépôt; les capacités, contrats et versions inconnus ne sont pas devinés. Aucun fichier propriétaire, résultat réel ou référence n'est modifié. Pas de résolution de migration multi-package ni de verdict réel. Les contraintes complexes non supportées restent UNKNOWN.
- Baseline candidate : enregistrer explicitement une configuration issue d'une archive locale A2–A3 ou ultérieure. Le fichier candidat référence le run et ses trois empreintes (inventaire, dépendances, rapport); à la lecture, les empreintes sont revérifiées. Aucune qualification ni promotion automatique; preuve propriétaire et approbation restent à intégrer. Ne pas déplacer ni supprimer les archives auxquelles les candidats font référence.
- CSV privé : UTF-8 BOM, séparateur point-virgule, une ligne par composante, protection des préfixes de formules, pas d'écrasement. Export JSON privé existant inchangé.

## CLI (depuis la racine de kOADiag)

```
py -3 Diagnostic-kOA-Digital-Ecosystem-CLI.py alignment analyze --root C:\mycode --archive
py -3 Diagnostic-kOA-Digital-Ecosystem-CLI.py alignment history --root C:\mycode
py -3 Diagnostic-kOA-Digital-Ecosystem-CLI.py alignment compare --before <dossier-run-A> --after <dossier-run-B>
py -3 Diagnostic-kOA-Digital-Ecosystem-CLI.py alignment simulate --run <dossier-run> --component <id-complet> --version <version>
py -3 Diagnostic-kOA-Digital-Ecosystem-CLI.py alignment baseline --root C:\mycode --run <dossier-run-local> --label "Configuration de référence"
py -3 Diagnostic-kOA-Digital-Ecosystem-CLI.py alignment csv --run <dossier-run> --out <nouveau-fichier.csv>
```

Codes CLI hérités : 10 = résultat non qualifié, 20 = erreur, 130 = annulation pour le scan. Sans `--archive`, la CLI ne crée pas automatiquement d'historique. Les exports JSON et CSV sont locaux uniquement. SHA256 détecte la corruption, pas l'authenticité d'un auteur. Les dossiers restent soumis aux permissions locales du profil; aucune synchronisation distante ni publication implicite.

## Validation et limites

44 tests Alignment (32 existants + 12 nouveaux); suite complète : 198 tests, 195 réussis, 3 ignorés. Smoke test Tkinter Linux avec observations de fixtures et worker simulé : affichage, hiérarchie, matrice, simulation, historique, reprise et annulation. PowerShell 7 et la recette visuelle Windows restent à exécuter sur le poste. Pas de changement du lanceur Windows ni du moteur Git silencieux A1 Fix1. Pas de lancement de tests propriétaires. Les tests unitaires peuvent créer des dépôts Git temporaires isolés; aucune commande Git d'installation ou modification du dépôt réel. Interface FR dans la continuité du code actuel, identifiants invariants; localisation complète EN et accessibilité clavier de la matrice restent à compléter. A5 reste partiel tant que les baselines qualifiées, la gestion des preuves et la revalidation sélective native ne sont pas implémentées.
