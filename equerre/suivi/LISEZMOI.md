# Suivi de l'activité

Lance `uv run equerre suivi` : la commande crée ici quatre fichiers que tu peux ouvrir dans Excel. Le séparateur est le point-virgule, donc ils s'ouvrent directement.

| Fichier | Une ligne par… | À remplir quand… |
|---|---|---|
| `prospects.csv` | entreprise repérée | tu repères, appelles ou relances un prospect |
| `ventes.csv` | client signé | un client signe, se met en ligne ou résilie |
| `encaissements.csv` | paiement **reçu sur ton compte** | l'argent est arrivé (pas avant) |
| `couts.csv` | dépense | tu paies quelque chose (domaine, cartes de visite…) |

Statuts possibles d'un prospect :
- `a_verifier` : ajouté par `equerre prospects`, téléphone et site encore à vérifier
- `a_contacter`
- `contacte`
- `interesse`
- `maquette_envoyee`
- `signe`
- `refus`
- `ne_pas_recontacter`

Les dates s'écrivent `22/12/2026` et les montants `39,00`.

Le tableau de bord sépare toujours :
- **PRÉVU** : abonnements en cours, c'est ce qui *devrait* rentrer ;
- **ENCAISSÉ** : seulement ce qui est noté dans `encaissements.csv`.

**Ces fichiers contiennent des données de vraies personnes. Ils ne sont jamais envoyés sur GitHub**, car ils sont exclus par `.gitignore`. Sauvegarde-les ailleurs, par exemple sur une clé USB ou un cloud personnel.
