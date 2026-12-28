# Réfutation LAB-02 (aucun gain calculé sur les vrais prix)
Lignes = livrable/PROTOCOLE_LAB02.md. Scripts : taille.py (signal seul), compte_sim.py (trades inventés).

## Objections, de la plus grave à la moins grave
1. Un effet utile limité au bitcoin est rejeté, et le texte conclut qu'il n'existe pas (§12, §20 l.246).
   Le verdict micro est subordonné au t des 30 cryptos. Le bitcoin pèse au plus ~300/2276 = 13 % (au prorata des 720 purges) des heures de validation.
   Effet 0,20 sur BTC seul, 0 ailleurs : moyenne commune <= 0,026, erreur type ~0,033, t < 1 : « rejetée » ~9 fois sur 10.
   Correction : écrire « rejeté EN MOYENNE sur 30 cryptos ; le bitcoin seul n'est pas tranché ».
2. « Réelle mais non exploitable » ne veut pas dire « trop petite » (§20 l.247, contre tableau §13).
   chances.json : effet 20 pb (net +11,8 pb, Sharpe 0,6) -> 67 % « non exploitable », 33 % « à suivre » ; à 27 pb encore 31 %.
   C'est surtout le manque de puissance des 377 trades. Correction : « trace non prouvée rentable sur le micro (377 trades) ».
3. Le tableau de puissance suppose que les chocs ordinaires ne font RIEN (chances.py : bruit sans effet) ; non dit (§13 l.173).
   Erreur type de l'écart purges-ordinaires ~0,028 (ordre de grandeur, tiré de bruit_heures.json). Purges 0,27 et ordinaires 0,22 :
   t ~1,8, donc « non tranchée » plus d'une fois sur deux, au lieu de ~0 % annoncé. « Il le verra presque à coup sûr » est alors faux.
   Correction : dire l'hypothèse, ou ajouter une ligne simulée avec effet sur les ordinaires.
4. Phrase fausse, §13 l.162 : « Le bruit vient des prix de 2020 et 2021, que le test n'utilise pas ».
   bruit_heures.py prend oct. 2020 - nov. 2021 ; le micro est jugé sur des trades de déc. 2020 à 2026 (l.49, §12 contrat 1).
   Correction : « que la mesure principale n'utilise pas (le micro bitcoin, lui, l'utilise) ; seules des dispersions ont été lues ».
5. §2 l.23 « Une réponse négative aux questions 1 ou 2 arrête tout » contre §12 et etapes.juger :
   un échec de la question 2 (purges contre chocs) donne « non tranchée », et micro, indices, compte sont calculés quand même.
   Correction : « empêche tout verdict favorable ».
6. §20 (l.242-248) : l'issue « non tranchée » manque, alors que §13 lui donne 16 % à 10 pb. Correction : ajouter la ligne.
7. Deux critères sans période dans le texte, avec une période dans le code (un second programme peut diverger) :
   l.138 « en 2024 » = juillet-décembre 2024 seulement (b["annees"], validation) ;
   l.141 « entrant 20 minutes après » = validation seule (voisins(F, P, "validation")). Correction : l'écrire.
8. §14 « stable seulement si le gain garde le même signe dans toutes ces situations » ;
   contexte.par_regime ignore les situations de 30 jours ou moins. Une case à 25 jours de signe opposé donne quand même « stable ».
   Correction : ajouter « de plus de 30 jours ».
9. Unités : « 10 points de base » du tableau §13 = 0,10 mouvement habituel. Vrai pour le bitcoin (~100 pb) ; une crypto à
   mouvement habituel de 400 pb aurait 40 pb. Le seuil 2,72 n'a pas non plus de formule (il colle à 0,05/(k(k+1)), moyenne k=3,4).
   Correction : « 0,10 (10 pb sur le bitcoin) » et une ligne pour 2,72.
10. §9 « Les prix d'après cette période ne sont pas gardés » : etapes.decouverte garde jusqu'au 30 juin 2024 08:55
    (nécessaire aux sorties). Sans effet sur un résultat ; correction : « après le 30 juin au matin ».

## Vérifié et trouvé juste
- Signal, verrou, seuils, volatilité, entrée H+10 : passé seulement (lecture du code et c_regard.txt).
- Mesure par heure de purge : poids connu à H, centrée sur zéro sans effet. Mesure par séance du micro : même estimateur, rien vu.
- Confusion « les purges sont de plus gros chocs » : ÉCARTÉE. |r|/s par heure, 2022-2026 : purges 2,97 (médiane 2,62),
  ordinaires 2,95 (médiane 2,56) ; part au-dessus de 4 : 11,0 % contre 11,1 %.
- LUNA : positions finissent le 12 mai 2022 ; pas de mélange avec le nouveau jeton au comptant.
- Deux sens : mêmes seuils, frais, témoins ; pire niveau symétrique. Aucun critère ne favorise l'un.
- Sans effet : preuve 0,28 % par sens (< 1 % à deux sens) ; « à suivre » 0 sur 4000. Pas de chemin caché trouvé.
  (Limite : bruit simulé sans l'asymétrie propre aux purges.)
- Calendrier décalé : sens et cryptos conservés, comparaison en t, sans avantage pour un sens.
- Critère du compte, remplacé par un seuil dans chances.py : recontrôlé sur trades inventés (60 tirages par effet) ;
  conditions 1-3 + ROI > 0 : 32 %, 63 %, 93 % à 0,20 / 0,27 / 0,35, proche de 33 / 69 / 94 %. Test « pile ou face » non rejoué.
