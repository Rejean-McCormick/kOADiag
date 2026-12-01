# kOADiag 7.0 — Ecosystem Alignment Center
Dossier de conception proposé · 2026-11-30 · révision 0.1

**Statut : PROPOSED.** Accord de principe sur la direction, pas adoption des contrats propriétaires ni release 7.0. Aucun dépôt d'origine modifié. Les schémas et exemples sont candidats; les fixtures sont synthétiques sauf l'inventaire daté explicitement identifié. Ce dossier est conçu pour une revue propriétaire puis une implémentation progressive, pas une installation.

## Ordre de lecture
1. `01-ARCHITECTURE.md` — périmètre, architecture, sources et autorités.
2. `02-REGLES-ALIGNEMENT.md` — états, règles déterministes, propagation et preuves.
3. `03-CONTRATS.md` — format machine, invariants, migrations.
4. `04-INTERFACE-CLI.md` — UX, parcours et commandes proposées.
5. `05-PLAN-DEVELOPPEMENT.md` — lots, responsables, critères de recette.
6. `06-MANDATS-AGENTS.md` — mandats de développement et coordination C0 (anglais).
7. `schemas/`, `examples/` — contrats JSON Schema 2020-12 et cas de démonstration.
8. `PROVENANCE.json` — empreintes des sources réellement lues; `tools/validate_examples.py` — vérification structurelle et référentielle des fixtures, non moteur métier.

## Vérification
Depuis ce dossier, avec Python 3.11+ et jsonschema déjà installé : `python tools/validate_examples.py`. Aucun accès réseau, aucun dépôt externe modifié, aucun test propriétaire lancé. Les résultats de cette vérification ne qualifient aucun système.

## Adoption
Importer les documents après revue, sans écraser les registres historiques. C0 maintient sa documentation canonique en anglais; la proposition C0 anglaise dans le mandat est la base de travail, les documents français sont destinés à la conception kOADiag. Les fichiers historiques, contrats propriétaires, gates et preuves restent inchangés.
