# A10 — Cartographie candidate et dossier de revue C0

A10 conserve les contrats A1–A9 et le format de projection privée v2. Les
observations précédentes ne sont ni réécrites ni requalifiées. La révision
`koa.alignment.local-candidate/2` change le contexte des nouvelles preuves :
une preuve calculée sous l'ancienne révision n'est pas automatiquement valide.

## Sources supplémentaires, lecture seule

- `setup.cfg` : métadonnées de package littérales PEP 440 et `install_requires`.
  `attr:`, `file:` et autres versions dynamiques ne sont pas évaluées.
- `VERSION.txt` à la racine : version déclarée de dépôt. Si `VERSION` et
  `VERSION.txt` coexistent, aucune n'est choisie comme version de dépôt.
- `requirements.txt` à la racine et variantes `requirements-*.txt`,
  `requirements_*.txt`, `requirements.*.txt` : déclarations PEP 508 littérales.
  Les variantes, extras et marqueurs restent contextuels. Les directives pip,
  inclusions, variables d'environnement et syntaxes non prises en charge ne sont
  pas exécutées. Un fichier est limité à 2 Mo et 2000 lignes; au plus 100 sources
  supplémentaires par dépôt.
- Liens GitHub HTTPS explicites et `github:owner/repo` dans les dépendances
  npm, PEP 621, Poetry et Cargo (sections prises en charge). Résolution par
  identité exacte du registre, non par le nom d'un alias. Pas de résolution
  réseau d'une branche, d'un tag ou d'un commit. Les contraintes associées à ces
  liens sont opaques; aucune preuve de compatibilité n'en est déduite.

Les noms de packages Python doivent correspondre à une seule composante
recensée. Plusieurs manifestes ou copies peuvent représenter plusieurs
relations, et le nombre de relations n'est pas le nombre de couples distincts.
Un nom de package partagé entre plusieurs composantes reste ambigu. Aucun lien
n'est déduit d'une simple mention documentaire ou d'un flux historique. Les
identités Git et fichiers de preuve sont revérifiés par le moteur existant.
Le rapport reste PARTIAL / NOT_EVALUATED. Un dépôt sans version peut être
normal (documentation, assets, spécifications) : ne jamais inventer une version.

## Dossier de revue

Après une nouvelle observation dans Alignement, ouvrir « Preuves / mandats IA… »
puis « Dossier C0 (candidats) ». Le JSON privé contient les relations candidates,
les empreintes de règle et de source, les statuts, les flux historiques séparés,
les lacunes de découverte et les dépôts sans version littérale recensée.
Le dossier est écrit sous l'historique privé, dans `review-catalogs`. Il ne
modifie aucun registre C0, ne génère pas d'approbation et n'exécute pas de tests
propriétaires. L'export existant de mandats IA reprend les nouveaux candidats.

CLI : `py -3 -m koa_ecosystem_diag.alignment_cli review-catalog --root C:\mycode --run <dossier-archive>`

## Audit

Le pont conserve les paramètres A9 et épingle le nouvel importateur par
SHA-256. La mise à niveau doit être simultanée. Le format v2 et les reçus déjà
valides restent identiques. L'ouverture de l'observatoire depuis le lanceur
reconstruit les vues privées. Effectuer une nouvelle observation pour obtenir
les nouvelles relations. Le premier scan A10 peut signaler de nouveaux
composants parce que la découverte a changé, pas parce qu'une mise à jour a eu
lieu. Les anciens résultats restent historiques.

## Limites

Les versions publiées, les contraintes npm complexes, les inclusions de
requirements, les dépendances dynamiques, les contrats C0 propriétaires,
les reçus natifs et la qualification globale restent à traiter. A10 n'est pas
une release 7.0 qualifiée. Version de produit inchangée.
