# De la maquette à la signature : le processus

1. **Prospect intéressé** : passe le statut à `interesse` dans `suivi/prospects.csv`.
2. **Maquette** (moins de 48 h) :
   - `uv run equerre maquette <SIREN>` : la fiche est préremplie depuis l'annuaire officiel. Il faut le téléphone du prospect : noté dans `suivi/prospects.csv`, sinon la commande le demande ;
   - corrige les accents et relis ce qui est proposé : la liste est en haut de la fiche ;
   - lance `uv run equerre apercu clients/nom` ;
   - statut `maquette_envoyee`.

   Entreprise absente de l'annuaire : `uv run equerre nouveau clients/nom --metier …`, puis remplis la fiche à la main.
3. **Rendez-vous de présentation**, idéalement en face à face, en montrant la maquette sur téléphone :
   - corrige en direct ce qui ne va pas ;
   - remplis avec lui la [fiche de renseignements](fiche-renseignements.md) : SIRET, médiateur, horaires, photos.
4. **Signature** du bon de commande, avec les conditions générales et le formulaire de rétractation : `uv run equerre contrat clients/nom`. Imprime le document en 2 exemplaires. Lis d'abord [juridique/contrats.md](../juridique/contrats.md) : le modèle doit être relu par un juriste avant la première signature.
   - Si tu signes **chez le client** (atelier, domicile, chantier) et que son entreprise compte **5 salariés au plus**, la loi lui donne :
     - **14 jours pour se rétracter** : remets-lui le formulaire de rétractation ;
     - **aucun paiement avant 7 jours** (articles L221-3 et L221-10 du Code de la consommation).
   - Notre offre (rien à payer avant la mise en ligne) respecte naturellement ces règles.
5. **Mise en ligne** :
   - achète le domaine **au nom de l'entreprise du client** ;
   - mets `demo = false` dans la fiche, puis `uv run equerre zip clients/nom` ;
   - publie, en suivant [docs/mise-en-ligne.md](../docs/mise-en-ligne.md) ;
   - relie la fiche Google du client à son site.
6. **Validation par le client**, puis **première facture**, jamais avant le 8e jour après la signature :
   - inscris la vente dans `suivi/ventes.csv`, avec le prix et la date de renouvellement du domaine ;
   - inscris chaque paiement reçu dans `suivi/encaissements.csv`.
7. **Suivi mensuel** :
   - fais les modifications demandées (30 minutes par mois) ;
   - lance `uv run equerre suivi` pour voir les relances et les domaines à renouveler.

Paiement le plus simple et sans frais : **virement permanent mensuel** mis en place par le client. Le prélèvement SEPA demande un identifiant créancier auprès de ta banque, plus tard si besoin.
