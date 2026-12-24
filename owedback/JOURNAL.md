# Journal de bord : Owedback

Ce journal sépare ce qui est **fait et vérifié**, ce qui est **écrit mais pas vérifié**, et ce qui est **à faire**. Aucun client n'est inscrit ici sans avoir vraiment utilisé
le produit. Aucun revenu n'est inscrit sans avoir vraiment été encaissé.

## Où on en est au 24 décembre 2026

| | |
|---|---|
| Entreprises qui l'utilisent | **0** |
| Entreprises contactées | **0** |
| Revenu encaissé | **0 €** |
| Dépenses engagées | **0 €** |
| Produit | Application complète, testée ici, pas encore en ligne |

## Le problème

Une petite entreprise reçoit des factures fournisseurs avec des erreurs : prix plus haut que convenu, remise oubliée, frais nouveaux, marchandise manquante, facture en double. Elle
les voit rarement. Quand elle les voit, elle réclame un avoir par téléphone, puis l'oublie. L'étude compare 43 problèmes réels, avec les discussions, avis et boutiques lus un par un.
Celui-ci arrive premier (35 sur 45). « Revenue Rescue » arrive douzième (29) : Gmail impose un audit de sécurité payant chaque année, et un produit fait déjà ce travail.

## Décisions

1. **Un bureau des litiges, pas un logiciel de comptabilité.** Beaucoup d'outils signalent un prix en hausse. Je n'en ai pas trouvé, à la taille d'une petite entreprise, qui suive la
   réclamation jusqu'à l'avoir et prépare le code officiel de litige d'une facture électronique. C'est une absence de preuve, pas une preuve d'absence.
2. **Rien n'est cru sans preuve.** Une facture électronique est lue exactement. Une page imprimée n'est acceptée que si ses propres calculs prouvent la lecture. Sinon, une personne
   confirme, et aucune réclamation ne peut partir avant.
3. **L'application n'écrit jamais au fournisseur toute seule.** Elle prépare le message, une personne l'envoie. Pas d'envoi en masse, pas d'accès à la boîte mail.
4. **L'IA ne sert qu'à recopier les scans et les photos.** Elle ne décide de rien. Les contrôles et les messages sont des règles vérifiables.
5. **Aucune affirmation juridique dans l'application.** Payer moins que la facture dépend du contrat et du pays : par défaut, le message ne parle pas du paiement.
6. **Prix, encore des hypothèses** : gratuit jusqu'à 10 factures par mois, 19 € (100 factures), 49 € (500, avec l'accès pour logiciels), 99 € (cabinets, 10 entreprises).
7. **Règle d'arrêt** : si, après 10 essais avec de vraies entreprises, moins de 3 trouvent une erreur réelle ou acceptent de payer, le projet s'arrête.
8. **Technique** : Python, Flask, SQLite, un seul serveur. Pas de service payant obligatoire. Une commande suffit pour la mise en ligne (`docker compose up -d --build`).

## Fait et vérifié

- **229 tests automatiques** réussis avec Python 3.14 et 3.13. L'un d'eux ouvre toutes les pages d'une entreprise avec le compte d'une autre et vérifie que tout est refusé.
- **Trois essais dans un vrai navigateur**, sur ordinateur et téléphone, en anglais et en français, avec et sans JavaScript.
- **109 PDF d'exemple publics lus sans leurs données jointes** : 85 prouvés par leurs calculs, 24 renvoyés vers une personne. Le total était juste dans les 85.
- **73 factures électroniques d'exemple publiques** lues (UBL, CII, Factur-X, FatturaPA). Trois fichiers sont refusés parce qu'ils ne sont pas des factures valides.
- **Le conteneur de mise en ligne**, construit et essayé avec des droits réduits au minimum, derrière un vrai serveur HTTPS.
- **Les abonnements, les e-mails et l'IA**, essayés contre des serveurs simulés qui imitent Stripe, une messagerie et l'IA d'Anthropic.

## Écrit, mais pas vérifié

- La **qualité de l'IA sur de vrais scans** : aucun appel réel n'a été fait, car il faut une clé et chaque page se paie.
- Un **vrai paiement** avec Stripe.
- L'**accès en ligne** sur un vrai nom de domaine.
- Les **codes français de litige** (statut 207) viennent de documents publics et d'extraits. À comparer avec la norme AFNOR XP Z12-012 avant tout branchement à une plateforme.
- L'**intérêt des entreprises** : personne n'a encore été interrogé. C'est le plus grand risque du projet.

## À faire, dans l'ordre

1. Vérifier le nom : domaine `owedback.com` et marques (INPI, EUIPO).
2. Mettre en ligne la version gratuite, sans paiement.
3. Obtenir 10 essais avec de vraies factures, puis appliquer la règle d'arrêt.
4. Mesurer l'IA sur 30 à 50 vrais scans avant d'annoncer cette fonction.
5. N'activer les paiements qu'une fois le droit de facturer obtenu.
6. Avant de vendre, déplacer le code dans un dépôt privé : celui-ci est public.
