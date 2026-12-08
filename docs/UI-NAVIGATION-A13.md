# A13 — Navigation orientée travail (lot UI)

## Intention dominante
Observer à la demande, comprendre les écarts, consulter les contrats et préparer les actions propriétaires, puis récupérer le résultat privé ou le transférer à Audit. Les campagnes de validation sont une intention indépendante. Une observation n'est pas une qualification.

Ce lot applique le contrat d'ingestion `senior-interface-ux-patterns-v2/AI_INGESTION.md` et UX-01 à UX-18 du guide fourni le 2026-12-02, en particulier UX-15 à UX-18. Aucun changement esthétique majeur ni moteur concurrent. Navigation principale par intentions, sous-onglets par facettes. Pas d'onglet « simplifié » concurrent.

## Audit et correspondance

| Ancien emplacement | Nouveau point d'accès principal | Traitement |
|---|---|---|
| Alignement : Observer, Annuler, progression, tableau, détails | Aligner les dépôts (accueil) | Même AlignmentView et archives |
| Alignement : références | Aligner les dépôts > Référence du scan | Réglages contextuels repliables |
| Historique/baselines, matrice de dépendances, simulation, plan d'action, JSON/CSV | Aligner les dépôts | Conservation du contexte et des fonctions |
| Alignement > Contrats C0 > Découverte et matrice | Contrats et mandats > Découverte, matrice et mandats | Vue intégrée; scan volontaire |
| Contrats C0 (JSON) | Contrats et mandats > Catalogue C0 et intégrité | Vue intégrée; vérification A11 volontaire |
| Couverture, découvertes, propositions, matrice, flux, mandats | Sous-vues locales de la découverte | Actions de proposition/mandat à côté des sélections |
| Export de revue/mandat/proposition | Barre d'export du contexte courant | Ouvrir dossier, fichier, copier chemin, ZIP ciblé |
| Preuves / mandats IA A7 | Aligner les dépôts > Preuves d'alignement | Distinct des mandats contractuels A12; export commun |
| Observation au démarrage, intervalle, politique de preuves | Aligner les dépôts > Réglages de surveillance | Réglages repliés, statut visible |
| Audit A9, A11, A12 | Aligner les dépôts > Réglages Audit / Synchroniser maintenant | Autorisation séparée de planification, consentements séparés |
| Transfert historique A6 | Réglages de surveillance > Transfert historique A6 | Mécanisme ancien conservé mais non concurrent au premier plan |
| Validation / Historique | Validation / Historique des validations | CampaignWorkspace existant |
| Outils avancés (12 sous-vues) | Outils avancés | Conservés; pas de réécriture de leurs parcours à ce lot |

## États et protections

- Le choix par défaut est Aligner les dépôts (usage récent dominant). Aucun nouveau scan déclenché par navigation dans Contrats et mandats. Les automatismes existants de démarrage/intervalle restent gouvernés par les réglages explicites. L'utilisateur peut tout désactiver.
- La racine contractuelle est épinglée à l'affichage et doit être rechargée explicitement si elle change. Les résultats et sélections sont conservés lors des changements de vue. Un scan refusé conserve les anciennes lignes avec indication historique/non exportable comme nouveau scan. Le précédent fichier exporté reste consultable.
- Le badge global de validation métier est masqué sur Alignement/Contrats afin de ne pas confondre NON EXÉCUTÉ avec un constat d'alignement. Le statut local est autoritatif dans son contexte.
- Les vues A11/A12 appellent les moteurs existants; l'export A7 conserve les revues et confirmations. Les protections de chemins, preuves, politique C0, qualification et consentement ne changent pas. Les moteurs C0, IK, Daat, Audit et leurs contrats restent inchangés.
- A9 : `audit-sync.json` demeure le consentement et le choix d'Audit. `audit-sync-automatic.json` (même stockage privé, booléen `automatic`) pilote uniquement le planificateur UI. Une nouvelle autorisation est manuelle par défaut; une ancienne autorisation automatique explicite reste automatique si aucun réglage A13 n'existe. Les consentements A11/A12 restent indépendants et successifs. En mode manuel, « Synchroniser maintenant » conserve le comportement de collecte/queue A9–A12 existant; il peut donc effectuer une lecture contractuelle liée à l'inventaire courant.
- Le ZIP cible le fichier dernier export explicitement affiché (ou dernier rapport local du contexte si aucun n'a été sélectionné) et, pour les exports A7, le Markdown homonyme s'il existe. Aucun archivage récursif des preuves, historiques, secrets ou répertoires voisins. L'utilisateur choisit le fichier destination; pas d'écrasement. La consultation est locale, via l'association système, sans commande shell. La destination de partage n'est jamais publiée automatiquement.
- Les fenêtres de résultats intégrées A11/A12 utilisent les mêmes fonctions historiques que les anciennes fenêtres; aucune duplication de moteur. Les campagnes, ports, E2E et redémarrage gardent les commandes et confirmations existantes; des gardes d'activité empêchent leur lancement simultané avec les opérations d'alignement/contrats.

## Recette

1. Mode manuel: démarrage décoché, intervalle 0, veille désactivée. Ouvrir Contrats et mandats : aucun scan ni transfert implicite. Observer les dépôts, consulter les six facettes, changer d'espace et revenir sans perte de résultat.
2. Exporter revue + mandats, ouvrir le dossier exact et copier le chemin. Exporter ZIP, vérifier uniquement le JSON sélectionné; vérifier le refus d'écrasement. Refaire pour A11 et A7. Dans Mandats IA, exporter le mandat sélectionné; dans Propositions C0, vérifier que la confirmation précède la proposition privée, jamais un écrit dans C0.
3. Tester changement de racine: ancienne vue explicitement historique jusqu'au chargement du contexte; aucune action sur une racine ambiguë. Tester échec de scan, réouverture, protection contre double lancement.
4. Autoriser Audit avec consentements choisis, automatique décoché; attendre sans transfert, puis Synchroniser maintenant. Réactiver l'automatisme seulement si voulu.
5. Vérifier accès Validation, Historique des validations et les douze vues avancées. Ne lancer un test natif, E2E, port ou redémarrage que dans le cadre de leur autorisation propre.

## Périmètre et limites

Lot A13-Navigation, exclusivement kOADiag, version officielle 6.0.3 inchangée. La refonte fine des vues avancées, la traduction intégrale et la consolidation/qualification des 588 candidats A12 sont des travaux distincts. L'interface native Windows, l'association de fichiers et le transfert réel Audit doivent être vérifiés sur le poste. Pas de changement de baseline, de preuves, ni de données métier. L'ancien installateur A12 n'est pas une méthode de rollback A13 : utiliser la sauvegarde A13.
