# A11 — Observation contractuelle C0

Dans Alignement, ouvrir **Contrats C0…** pour observer les références exactes,
leurs copies et les flux historiques du dernier inventaire archivé. Le bouton
**Exporter dossier de revue** indique le chemin JSON privé et les candidats
à revoir. Le registre de référence se trouve dans C0 `docs/inventory/contract-registry.v1.json`.
Les copies contractuelles sont contrôlées en octets exacts, et les contrôles de
code des importateurs autorisent uniquement LF/CRLF équivalents à l'empreinte
attendue. Aucun changement des pins, de qualification ou du numéro de version.

Activer séparément **Contrats A11 (privé)** dans la ligne de synchronisation
A9, puis observer. L'autorisation est liée à la racine et à la destination Audit.
Le worker A9 envoie les observations A11 en local, avec reprise et accusé SHA-256.
Une observation contractuelle est créée pour le dernier inventaire archivé
au moment de la collecte. C'est une lecture distincte, horodatée; elle ne prétend
pas reconstruire les anciens états de fichiers ou une révision Git atomique.
Si plusieurs inventaires sont créés entre deux synchronisations, les anciens
ne sont pas reconstruits. Désactiver la case arrête les nouveaux transferts;
les archives et données reçues ne sont pas effacées. Aucun contrat n'est
approuvé automatiquement. Un état BYTES_MATCH_BASELINE n'est pas un PASS métier.

A11 n'introduit pas de nouveaux tests métier ou de confiance dans les preuves
DaAT_Diag. Les politiques et reçus A7 restent séparés. Les autres propriétaires,
les versions absentes et l'adoption effective des profils restent à traiter.
