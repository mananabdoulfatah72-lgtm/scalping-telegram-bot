# De la maquette à la signature : le processus

1. **Prospect intéressé** : passe le statut à `interesse` dans `suivi/prospects.csv`.
2. **Maquette** (moins de 48 h) :
   - `uv run equerre nouveau clients/nom --metier …` ;
   - remplis la fiche avec ses informations publiques ;
   - lance `uv run equerre apercu clients/nom` ;
   - statut `maquette_envoyee`.
3. **Rendez-vous de présentation**, idéalement en face à face, en montrant la maquette sur téléphone :
   - corrige en direct ce qui ne va pas ;
   - remplis avec lui la [fiche de renseignements](fiche-renseignements.md) : SIRET, médiateur, horaires, photos.
4. **Signature** du bon de commande avec les conditions générales. Le **modèle de CGV et de bon de commande est la prochaine étape du projet** : ne fais pas signer sans lui.
   - Si tu signes **chez le client** (atelier, domicile, chantier) et que son entreprise compte **5 salariés au plus**, la loi lui donne :
     - **14 jours pour se rétracter** : remets-lui le formulaire de rétractation ;
     - **aucun paiement avant 7 jours** (articles L221-3 et L221-10 du Code de la consommation).
   - Notre offre (rien à payer avant la mise en ligne) respecte naturellement ces règles.
5. **Mise en ligne** :
   - achète le domaine **au nom de l'entreprise du client** ;
   - mets `demo = false` dans la fiche, puis `uv run equerre zip clients/nom` ;
   - publie, en suivant [docs/mise-en-ligne.md](../docs/mise-en-ligne.md) ;
   - relie la fiche Google du client à son site.
6. **Validation par le client**, puis **première facture** :
   - inscris la vente dans `suivi/ventes.csv`, avec le prix et la date de renouvellement du domaine ;
   - inscris chaque paiement reçu dans `suivi/encaissements.csv`.
7. **Suivi mensuel** :
   - fais les modifications demandées (30 minutes par mois) ;
   - lance `uv run equerre suivi` pour voir les relances et les domaines à renouveler.

Paiement le plus simple et sans frais : **virement permanent mensuel** mis en place par le client. Le prélèvement SEPA demande un identifiant créancier auprès de ta banque, plus tard si besoin.
