# Mission : second programme de la batterie 5, le gaz la nuit (développeur)

Écris, **à partir du texte seul** (`second/PROTOCOLE.md`), un programme Python indépendant pour les 389 variantes. Il servira à vérifier le premier programme : l'indépendance compte plus que la vitesse.

**Dossier de travail** (le seul où tu écris) : `$P/crypto/b5/second/`
**Python** : `python3` (numpy, pandas, scipy).
**Ne lis pas** `../essai`, `../controle`, `../audit`, `../donnees/*.py`, ni aucun autre programme du projet (`crypto/essai`, `b2`, `b3`, `b4`, `labo`, `alpha`…).

**Données** (lecture seule) :
- `../donnees/meteo/AAAA-MM.npz`, un fichier par mois, 2017-01 → 2021-12 (vraies prévisions) :
  - `jours` : date de chaque séance de Bourse D ;
  - `moyenne[séance, passe, jour, ville]`, en degrés Celsius : passe 0 = 12 h UTC du jour calendaire précédent, 1 = 18 h UTC du jour calendaire précédent, 2 = 0 h UTC de D, 3 = 6 h UTC de D ; jour 0 = température à 0 h UTC de D + 1 … jour 11 = D + 12 ; ville = ligne de `villes.csv` ; NaN = absent ;
  - `heures[séance, passe]` : minute UTC (depuis le 1er janvier 1970) de mise en ligne du fichier de D + 12, −1 si inconnue ; `heures9` : la même pour D + 9.
- `../../b3/donnees/villes.csv` : ville, lat, lon, millions (population).
- `cours_inventes/AAAA-MM.npz` : cours du gaz **inventés**, au format des vrais. `t` : minute UTC depuis 1970 ; `x`, 10 colonnes : acheteur (ouverture, haut, bas, clôture), vendeur (ouverture, haut, bas, clôture), volume acheteur, volume vendeur. Une minute absente = rien de coté.

**Calendrier des séances pleines du CME** : les `jours` des fichiers météo, sauf les demi-séances (3 juillet quand la Bourse ferme tôt, lendemain de Thanksgiving, 24 décembre) et les jours ouverts à la Bourse mais fériés au CME, s'il y en a. Une séance non pleine n'est ni jouée, ni comptée dans le mouvement habituel, mais sa météo compte dans la mémoire de z.

**À produire** : `second.py`, avec deux options : `--cours <dossier>` (par défaut `cours_inventes`) et `--sortie <dossier>`.
1. `second.py positions` écrit `positions.csv.gz` pour la découverte : une ligne par variante **jouée** et par séance : `numero, seance, position` (+1 ou −1, sens de la variante), `entree`, `sortie` (minutes UTC réellement utilisées), `prix` (prix d'entrée), `habituel` ; et `variantes.csv` : `numero, famille, signal, delai, sortie, sens`.
2. `second.py gains` ajoute `gains.csv` : `numero, trades, brut, net, t_net, net_mng, t_mng, net_severe, net_cfd, taux_reussite, facteur_profit`, dans l'unité du protocole.
3. `second.py restes` écrit `restes.csv` : pour les 8 signaux, pente sur z de la première réaction et des 5 sorties (délai 0), en mouvements habituels, sans intervalle.

Lance les trois sur les cours inventés. Il n'y a **aucun vrai cours** dans ce que tu lis : tu peux donc tout afficher.

Le t : moyenne des gains des séances jouées ÷ erreur type ; prendre le plus proche de zéro entre le t simple (écart type n − 1) et le t de Newey-West à 5 retards calculé sur la suite de **toutes** les séances pleines de la période, où une séance non jouée vaut 0 après avoir retiré la moyenne aux séances jouées ; les deux variances reçoivent le même facteur n ÷ (n − 1), n = nombre de séances jouées.

Chaque commande doit finir en une minute ou deux. Pas de boucle d'attente.

Note dans `notes.md` chaque phrase du protocole qui peut se lire de deux façons, avec ton choix.

**Rends** (12 lignes au plus) : nombre de variantes, nombre de positions au total, points ambigus et choix faits.
