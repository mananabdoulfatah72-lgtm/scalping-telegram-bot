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
4. **Les scans et les photos sont recopiés par l'ordinateur lui-même**, gratuitement et sans rien envoyer dehors. L'IA payante est un second avis, éteint par défaut. Ni l'un ni l'autre
   ne décide : les montants doivent être prouvés par les calculs de la facture, et le reste lu deux fois de la même façon. Sinon, une personne confirme.
5. **Aucune affirmation juridique dans l'application.** Payer moins que la facture dépend du contrat et du pays : par défaut, le message ne parle pas du paiement.
6. **Prix, encore des hypothèses** : gratuit jusqu'à 10 factures par mois, 19 € (100 factures), 49 € (500, avec l'accès pour logiciels), 99 € (cabinets, 10 entreprises).
7. **Règle d'arrêt** : si, après 10 essais avec de vraies entreprises, moins de 3 trouvent une erreur réelle ou acceptent de payer, le projet s'arrête.
8. **Technique** : Python, Flask, SQLite, un seul serveur. Pas de service payant obligatoire. Une commande suffit pour la mise en ligne (`docker compose up -d --build`).
9. **Les 10 essais passent avant la mise en ligne.** Ils se font sur un ordinateur, avec l'accord écrit du commerçant (`owedback trial`) : pas de serveur à payer, pas de facture envoyée
   ailleurs. Le commerçant répond à chaque problème, le programme compte, puis efface les factures, au plus tard 30 jours après. Il reste une ligne sans nom par essai, et c'est elle qui
   décide de la suite.
10. **Les photos d'une même facture sont réunies seulement sur preuve** : leurs sommes tombent juste ensemble, elles portent le même numéro, ou le montant « à reporter » de l'une est celui
    de l'autre. Ce qu'une personne a confirmé ou réclamé n'est jamais touché. Le reste se réunit ou se sépare à la main.

## Fait et vérifié

- **368 tests automatiques** réussis avec Python 3.14 et 3.13, sous Linux et sous Windows. L'un d'eux ouvre toutes les pages d'une entreprise avec le compte d'une autre et vérifie que tout est refusé.
- **Trois essais dans un vrai navigateur**, sur ordinateur et téléphone, en anglais et en français, avec et sans JavaScript.
- **109 PDF d'exemple publics lus sans leurs données jointes** : 84 prouvés par leurs calculs, 25 renvoyés vers une personne. Les 84 ont le total imprimé sur la page.
- **77 de ces exemples transformés en photos simulées** (de travers, floues, mal éclairées), lus par l'ordinateur : 43 prouvés, contre 54 quand on lit leur texte. Aucun montant, numéro
  ou date faux parmi les 43. Pour l'un d'eux, le nom du fournisseur est celui d'un logo.
- **39 factures inventées de deux ou trois pages, en 94 photos simulées** (penchées, floues, très compressées) : les 39 réunies, avec les bons montants, dans l'ordre ou à l'envers. Toute la
  pile mélangée : 35 réunies, 4 laissées à une personne. Aucune page n'est partie dans une autre facture. La lecture a été améliorée sur ces mêmes photos : de vraies photos feront moins bien.
- **Les pages penchées ou courbées** sont mieux redressées : sur 70 exemples déformés exprès, 37 prouvés quand la page est vue de biais et penchée (32 avant), 36 quand elle est courbée (33 avant).
- **42 vraies photos de tickets de caisse** (collection publique) : date juste sur les 42, total juste sur 35, et les 42 renvoyées vers une personne. Aucune n'a été crue à tort.
- **73 factures électroniques d'exemple publiques** lues (UBL, CII, Factur-X, FatturaPA). Trois fichiers sont refusés parce qu'ils ne sont pas des factures valides.
- **Le conteneur de mise en ligne**, construit et essayé avec des droits réduits au minimum, derrière un vrai serveur HTTPS. Avec 2 Go de mémoire, il lit une photo en 4 à 6 secondes.
- **Les abonnements, les e-mails et l'IA**, essayés contre des serveurs simulés qui imitent Stripe, une messagerie et l'IA d'Anthropic.
- **Un essai complet du mode « essai »**, dans un vrai navigateur, avec les 33 fichiers d'une boulangerie inventée (28 fichiers, 4 photos, 1 fichier sans rapport), programme coupé au milieu
  puis relancé. À la fin, aucun nom, numéro ou article ne se retrouve dans les fichiers du programme.
- **L'accord à signer** avant un essai, sur une page imprimable, en français et en anglais. Il reprend point par point l'article 28 du RGPD, lu sur le site de la CNIL. Aucun avocat ne l'a relu.
- **Un dossier pour s'entraîner**, [exercice](exercice/LISEZ-MOI.md) : douze fichiers inventés, dont cinq photos simulées, et la liste des six problèmes à y trouver. Un test relit le dossier
  entier et compare les montants avec cette liste. L'exercice a aussi été joué dans un vrai navigateur, du dépôt des fichiers à l'effacement.
- **Sur un vrai Windows en français** (les machines gratuites de GitHub), l'entraînement complet joué dans le navigateur Edge : la commande, les douze fichiers lus en 20 secondes, les six
  problèmes, l'effacement vérifié sur le disque, l'arrêt avec `Ctrl+C`, puis un nouveau départ. Ces machines le rejouent, avec tous les tests, à chaque modification du code.
- **Huit défauts trouvés pendant ce travail et corrigés** : un prix lu sur une photo que personne n'avait confirmée pouvait servir de référence ; un fournisseur déjà connu était redemandé
  à chaque photo ; un nom mal lu restait écrit après sa correction ; un prix convenu n'était pas comparé aux factures déjà déposées ; la liste des fichiers envoyés disait encore « Rien à
  signaler » quand une facture plus ancienne arrivait après ; un total faux était annoncé comme une ligne manquante ; sous Windows, lancer Owedback deux fois ne prévenait pas ; le
  navigateur s'ouvrait sur une page d'erreur quand le programme tardait à démarrer.

## Écrit, mais pas vérifié

- La **lecture de vraies photos de factures fournisseurs** : mesurée seulement sur des photos simulées et sur de vrais tickets de caisse.
- La **qualité de l'IA sur de vrais scans** : aucun appel réel n'a été fait, car il faut une clé et chaque page se paie.
- Un **vrai paiement** avec Stripe.
- L'**accès en ligne** sur un vrai nom de domaine.
- Le **fonctionnement sur un PC ordinaire** : sous Windows, il n'a tourné que sur les machines de GitHub.
- Les **codes français de litige** (statut 207) viennent de documents publics et d'extraits. À comparer avec la norme AFNOR XP Z12-012 avant tout branchement à une plateforme.
- L'**intérêt des entreprises** : personne n'a encore été interrogé. C'est le plus grand risque du projet.

## À faire, dans l'ordre

1. S'entraîner avec le dossier `exercice`, puis faire 10 essais avec de vraies factures, sur un ordinateur (`owedback trial`), et appliquer la règle d'arrêt.
2. Regarder pendant ces essais la part des vraies photos lues sans aide : le programme la compte. Ne mesurer l'IA payante que si elle est trop faible.
3. Vérifier le nom : domaine `owedback.com` et marques (INPI, EUIPO). Deux recherches sur le web n'ont trouvé ni entreprise ni produit de ce nom, ce qui ne suffit pas.
4. Mettre en ligne la version gratuite, sans paiement.
5. N'activer les paiements qu'une fois le droit de facturer obtenu.
6. Avant de vendre, déplacer le code dans un dépôt privé : celui-ci est public.
