# S'entraîner avant le premier essai

Douze fichiers inventés : trois mois de factures d'une boulangerie qui n'existe pas. Sept PDF et cinq fausses photos.

1. Lancez l'essai depuis le dossier `owedback` :

   ```bash
   uv run --extra scans owedback trial
   ```

2. Écrivez « Boulangerie du Quai » comme nom du commerce et cochez la case de l'accord. Ici, rien n'est à signer : tout est inventé.
3. Déposez les douze fichiers de ce dossier d'un seul coup. Si cette page part avec eux, elle est simplement refusée. La lecture prend une à deux minutes.
4. Une facture attend votre confirmation, celle de Froid Valgivre. Son total est faux, donc l'ordinateur ne peut pas prouver qu'il a bien lu. Comparez avec la photo, puis cliquez sur « Les chiffres sont justes ».
5. Ouvrez le bilan avec le lien tout en haut de la page. Vous devez y trouver ces six problèmes :

   | Fournisseur | Ce qui ne va pas | Montant |
   | --- | --- | --- |
   | Froid Valgivre | Le total est de 321,00 € au lieu de 298,80 € | 22,20 € |
   | Boissons Haldène | La facture de novembre est arrivée deux fois, en PDF et par courrier | 284,60 € |
   | Moulin de Nordval | La farine passe de 18,00 € à 19,80 € | 18,00 € |
   | Emballages Briskel | Une « Participation environnement » apparaît | 9,50 € |
   | Emballages Briskel | La remise sur les sachets passe de 10 % à 5 % | 9,20 € |
   | Moulin de Nordval | Le paquet de passata passe de 700 g à 640 g, au même prix | 6,15 € |

   La facture de l'épicerie en gros est sur deux photos. Elle doit apparaître une seule fois, avec un total de 1 583,24 €, sans aucun problème.

6. Répondez à la place du commerçant, puis cliquez sur « Effacer sans garder de résultat » : cet entraînement ne doit pas compter parmi les dix essais.

Un écart avec ce tableau ? Gardez une capture d'écran : c'est un défaut à corriger avant de rencontrer un vrai commerçant.
