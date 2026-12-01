# A8 — mise en exploitation candidate (6.0.3)

## Démarrage et exploitation

Ouvrir Alignement. L'option **Observer au démarrage** et l'intervalle 0/5/15/30/60 min sont désactivés par défaut; choisir les options souhaitées. L'observation au démarrage prend effet lors de la prochaine ouverture ou du changement vers une racine ayant ce réglage. La surveillance s'exécute uniquement pendant que l'application est ouverte, sans tâche Windows de fond. Elle est différée lorsqu'un scan ou une campagne existante est actif. Annuler interrompt le scan en cours, pas les futurs scans; choisir 0 pour arrêter la périodicité. Le scan lit les dépôts, sans fetch ni commande d'installation Git. Les compteurs d'alignement statique, d'évolution et d'impact restent distincts. Aucun vert global n'est déduit. **Priorités** affiche les dépôts et statuts à traiter. Les archives historiques et réglages restent sous `%LOCALAPPDATA%/kOADiag/alignment/<racine-hachée>/`.

## Preuves et revalidation

**Veille des preuves** : choisir la politique A6 propriétaire et le dossier des reçus, lire la politique et accepter son digest. Après chaque observation archivée, le moteur existant réévalue les reçus, conserve un rapport privé et présente les états. Les modifications du contenu de la politique exigent une nouvelle revue, y compris le changement d'empreinte d'un reçu. Les anciennes attestations ne sont pas modifiées. L'évaluation porte sur l'observation historique, pas sur un état en temps réel.

**Tests natifs ciblés** : après observation et évaluation par la veille, seules les demandes de revalidation dont le test ID correspond exactement au registre natif et le chemin propriétaire C0 concorde sont proposées. Ce lot limite les lancements à unittest/pytest du profil Développement (hors GF réel); autres contrôles, scripts, tests transactionnels et E2E restent aux propriétaires. Affichage du plan et confirmation obligatoire; nouvelle évaluation et digest de sélection vérifiés au lancement. Réutilisation du superviseur isolé existant, timeout, verrou de campagne et annulation. Les contrôles portent sur le code courant, peuvent avoir les effets des tests propriétaires et ne sont pas exécutés périodiquement. Le rapport `native-checks/<run>-<suffix>/summary.json` est un résultat local candidat, jamais un reçu normalisé. Les propriétaires doivent attester le contexte, l'environnement et le résultat et produire les reçus A6. Aucun auto-remplissage de politique. Aucun niveau de maturité promu.

## Transfert Audit

**Transférer à Audit** : choisir le dépôt Audit où le pack A6 a été installé, confirmer. Le module vérifie le hash exact de l'importateur A6 livré, projette uniquement les champs allowlist, lance le Python isolé sans console sous Windows, et vérifie le retour. Le transfert est local, idempotent côté Audit, sans réseau, aucune publication et sans mise à jour Git. Un importateur différent ou modifié est refusé; une nouvelle adoption doit être revue. Le résultat est un candidat dans le stockage privé Audit, pas un changement du tableau public. Le fichier candidat source est conservé.

## Recette

Voir `ALIGNMENT-A8-RECETTE.md`. Le lot n'autorise pas une release 7.0 ni un changement de version. Les tests locaux synthétiques ne valident pas les frontières du poste réel. Les réglages A8 sont nouveaux et les contrôles natifs sont limités aux modes existants. L'interface A8 est en français; la localisation globale et la parité CLI de ces nouveaux contrôles restent à faire. Pas de modification de C0 ni d'Audit dans ce pack. Le pack A6 Audit déjà installé suffit.
