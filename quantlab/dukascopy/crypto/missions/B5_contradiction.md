# Mission : contradiction de la batterie 5, le gaz la nuit (statisticien et auditeur)

Mêmes règles que pour la batterie 3 : cherche ce qui **fausserait le résultat** ou rendrait la décision malhonnête, avant le scellement. Lecture seule partout, sauf ton dossier.

- Demande de l'utilisateur, en bref : savoir si une stratégie de nuit exploitable existe sur le gaz après la publication **réelle** des prévisions météo. Le t de 6,9 de la batterie 3 est une réaction à expliquer, pas une preuve.
- Protocole : `$P/crypto/PROTOCOLE_BATTERIE_5.md`
- Programmes : `$P/crypto/b5/essai/` (`parametres.json`, `meteo.py`, `cours.py`, `nuit.py`, `bilan.py`, `coffre.py`, `lancer.py`) ; ils empruntent `crypto/essai/{mesure,calcul,donnees,ensemble}.py`, déjà scellés.
- Données météo : `../donnees/{telecharger_passes,assembler,heures}.py`, `../donnees/meteo/*.npz`, `../donnees/heures_*.csv.gz`
- Lecteur des cours : `../donnees/duka.py` (aucun vrai cours n'est encore téléchargé)
- Audit de la réaction : `../audit/{expliquer,surprise,heures_resume}.txt`
- Contrôles déjà passés, sur prix inventés : `../controle/{monde,premier,nuls,futur,pentes,chemin}.py`
- Python : `python3`

Regarde surtout :
1. **Regard vers le futur** : heure de chaque signal (12 h, 18 h, 0 h, 6 h UTC ; week-ends, jours fériés, changement d'heure), E0, première réaction, mouvement habituel, ordre « sur correction ».
2. **Heures de publication** : l'heure prudente d'avant septembre 2018, les fichiers remis en ligne plus tard, le 9e jour.
3. **Écarts entre le texte et le programme.**
4. **Statistiques et décision** : t, correction de Romano et Wolf, règle des candidates, Holm, seuils 2 / 2 / 4,7, règles voisines, « ce qui reste après la publication » ; une vraie dérive pourrait-elle être manquée à cause de la règle ? une fausse pourrait-elle passer ?
5. **Frais** : 25 $ (NG) et 4 $ (MNG) la nuit : trop optimistes ? trop sévères ?

**Interdit** : tout calcul de gain réel après un signal. Prix inventés seulement (`../controle/monde.py`).

**Écris** `$P/crypto/b5/contradiction/rapport.md` : une ligne par remarque — gravité (bloquant, important, mineur), endroit exact, ce qui se passe, correction proposée. Pas de remarque de style.

Chaque commande doit finir en une minute environ. Pas de boucle d'attente. Vise un travail court : vérifie d'abord les points 1 à 4.

**Rends** (12 lignes au plus) : les remarques bloquantes et importantes, puis « bloquant : oui » ou « bloquant : non ».
