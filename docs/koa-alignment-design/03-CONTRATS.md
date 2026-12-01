# Contrats de données — proposition v1

Les fichiers JSON Schema 2020-12 de `schemas/` définissent les formats candidats. Les champs sont en anglais et les identifiants indépendants de la locale. `additionalProperties: false` pour les formes stables; ajouter une nouvelle révision pour toute rupture. Les horodatages sont UTC RFC 3339. SHA256 = 64 caractères hex minuscules; révision Git = 40 ou 64. Les empreintes portent sur des octets explicitement identifiés (JSON normalisé selon une convention documentée pour les objets calculés; ne jamais confondre canonicalisation et hash de fichier brut). Pour l'identité des rapports, définir les octets UTF-8 sérialisés et exclure toute auto-empreinte. Les fixtures sont fictives; ne jamais les importer en qualification réelle.

| Contrat | Propriétaire proposé | Contenu |
|---|---|---|
| inventory | kOADiag, issu C0/owners | catégories, composants, 5 positions de versions, couverture, provenance |
| dependency | C0 coordination + propriétaire; observation kOADiag | sens consumer/provider, capacité, contrainte dialecte, contrat et état revue |
| report | kOADiag | résultats explicables par edge, changement et plan d'actions |
| baseline | kOADiag (candidate), qualification explicite par autorités | références immuables des états et preuves |

Les fichiers d'exemples illustrent une frontière fictive et une candidate; aucun statut global réel n'en est inféré. Les règles de la section 02 exigent aussi des contrôles relationnels hors JSON Schema : unicité des IDs, intégrité référentielle, sens, cycles, provenance, vérification des empreintes contre sources, stabilité scan, conditions ALIGNED, décision humaine, fermeture de couverture. Le validateur fourni vérifie les structures et un sous-ensemble d'invariants sur fixtures; le futur moteur doit vérifier la totalité. La preuve détaillée reste chez le propriétaire, `evidence` référence des IDs et empreintes, non les payloads.

Compatibilité historique : ne pas modifier `koa.interrepo-kernel.report/1`, `koa.ecosystem-boundary-registry/v1`, ni `levelupdiag.campaign-summary.v2`. Ajouter des sidecars versionnés sous `reports/Diagnostic-kOA-Digital-Ecosystem/alignment/<run_id>/`. Enregistrer `inventory.json`, `dependencies.json`, `report.json`, `baseline.json` (si demandé), manifest des SHA et provenance du N01. Écriture atomique, run incomplet marqué, historiques immuables, fichier latest dérivé seulement après succès de stockage. Aucun import Audit sans contrat négocié; futur export agrégé whitelist, distinct du transport actuel, opt-in privé.
