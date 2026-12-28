# Protocole définitif : 60/40, puis texte des nouvelles

28 décembre 2026. En attente de votre accord. Aucun gain ni aucune perte n’a été calculé. Toutes les heures sont celles de New York.

**Le protocole est prêt. Aucun test n’est lancé.**

- **60/40.** L’étude porte bien sur le contrat E-mini S&P 500. Mais elle garde ses positions 24 heures, ce que vos comptes n’acceptent pas. Le test cherche donc d’abord si l’effet existe aux heures permises. Sinon, on s’arrête là.
- **Nouvelles.** L’archive GDELT est gratuite et utilisable. Chaque fichier garde son heure réelle de dépôt. De 2016 à 2026, elle signale 81 % des jours d’annonce économique, contre 42 % des autres jours.
- **Ce que le passé peut faire.** Il peut éliminer ces deux pistes. Il ne peut pas les prouver à lui seul. Seules les séances à partir d’aujourd’hui sont vraiment neuves.


## 1. L’étude 60/40, lue en entier

76 pages, annexes comprises : Harvey, Mazzoleni et Melone, version du 14 janvier 2026.

**L’idée.** Beaucoup de fonds veulent garder 60 % d’actions et 40 % d’obligations. Quand les actions montent plus vite, ils doivent en vendre pour revenir à 60 %. Ces ventes sont prévisibles, et le S&P 500 baisse un peu le lendemain. L’inverse est vrai après une baisse.

| Point | Ce que dit l’étude |
|---|---|
| Marchés | Contrats E-mini S&P 500 et contrats sur le billet du Trésor à 10 ans |
| Période | 6 226 jours, du 10 septembre 1997 au 17 mars 2023 |
| Effet | Quand le signal est élevé d’un écart-type, le S&P 500 perd en moyenne 0,16 % le lendemain (t −3,1) |
| Règle des auteurs | 10,2 % par an, Sharpe 1,11. Sans la crise (septembre 2008 à mars 2009) ni mars 2020 : 0,90 |
| Le plus fort | Grands écarts, marchés agités, fin de trimestre |
| Avant 1997 | Aucun effet |

**Trois réserves qui comptent pour nous.**

- La version la plus simple de leur signal ne regarde que la journée écoulée. Elle marche presque aussi bien que les autres (t d’environ −3,8 contre −4,3 au mieux). L’effet pourrait donc n’être qu’un retour après une forte journée.
- Les auteurs ont déjà regardé jusqu’en 2025 (note 32). Ils écrivent que les résultats y sont plus forts. Nos années 2023 à 2025 ne sont donc pas neuves pour cette idée.
- Un site indépendant a recopié la règle, sur l’indice et le taux à 10 ans. Il trouve des gains de 2023 à 2025, puis une perte en 2026 (Sharpe −1,77 sur environ dix mois). Je connais donc déjà la tendance de notre période finale, et elle n’est pas bonne.


## 2. Peut-on la transposer à l’ES et au MES ?

**Oui pour le contrat. Pour l’horaire, rien ne le prouve encore.**

| Question | Réponse | Ce que fait le protocole |
|---|---|---|
| Même produit ? | Oui. C’est le contrat de l’étude. Le MES suit le même prix, en dix fois plus petit. | Prix de l’ES, gains et frais d’un MES. |
| Même horaire ? | Non. L’étude va d’une clôture à l’autre. Un compte de prop firm doit être vide avant 17 h. L’étude ne dit pas à quel moment de la journée l’effet se produit. | Deux horaires permis sont comparés, sur les données d’entraînement seulement. |
| Même position ? | En partie. L’étude joue les actions contre les obligations. Vous ne joueriez que l’ES. | Effet attendu plus faible : 0,16 % au lieu de 0,20 %. |
| Frais trop lourds ? | Non. 4,50 $ par aller-retour, soit 0,012 % du contrat. | Testés jusqu’au triple. |
| Même sens ? | Piège trouvé en comptant les trades. Pris tel quel, le signal ferait vendre 93 % du temps depuis 2023. On mesurerait surtout si le marché monte. | Le signal est comparé à son niveau habituel. On obtient des achats et des ventes. |
| Déjà testé ici ? | En partie. Le 60/40 de fin de mois a été rejeté (COO-20-SE4). Et le simple retour après une forte journée a déjà été testé ici, sans preuve solide. | La fin de mois n’est pas rejouée. Le simple retour d’un jour devient l’adversaire à battre. |


## 3. Les données du 60/40

| Donnée | Période | État |
|---|---|---|
| ES, à la minute, en séance | 3 janvier 2011 au 25 septembre 2026 | 3 917 séances complètes |
| ES, à l’heure, jour et nuit | 6 juin 2010 au 28 septembre 2026 | 6 jours manquants sur 4 106 |
| Billet du Trésor à 10 ans (ZN), à l’heure | 6 juin 2010 au 30 septembre 2026 | 2 jours manquants |
| Fonds SPY et IEF, par jour | 30 juillet 2002 au 25 septembre 2026 | Pour refaire l’étude sur 20 ans |
| VIX, par jour | 1990 au 24 décembre 2026 | Pour classer les régimes |

**Contrôles faits.** Les variations de l’ES suivent celles du fonds SPY (corrélation 0,998), et celles du ZN suivent le fonds IEF (0,986).

**Un choix à connaître.** L’annexe de l’étude peut se lire de deux façons : le portefeuille revient à 60 % le soir même, ou le lendemain. J’ai retenu « le soir même ». C’est la lecture qui retrouve la mémoire du signal publié d’un jour à l’autre (0,61). Le reste est proche, pas identique.

<details><summary>Le signal reconstruit face au signal publié</summary>

| Signal | Écart-type | Mémoire d’un jour à l’autre | Asymétrie | Aplatissement |
|---|---:|---:|---:|---:|
| Signal publié, 1997-2023 | 0,50 % | 0,61 | −0,98 | 2,69 |
| SPY et IEF, 2002-2023, le soir même | 0,47 % | 0,58 | −1,12 | 3,63 |
| SPY et IEF, 2002-2023, le lendemain | 0,54 % | 0,72 | −1,19 | 4,02 |
| ES et ZN, 2010-2023, le soir même | 0,43 % | 0,61 | −1,37 | 4,50 |
| ES et ZN, 2010-2023, le lendemain | 0,49 % | 0,76 | −1,36 | 4,18 |

</details>

**Ce qui manque.** Aucune séance complète de l’ES après le 25 septembre 2026. Il n’y a rien à acheter pour ce test.


## 4. Le test 60/40

**Hypothèse.** Quand les actions ont pris plus d’avance que d’habitude sur les obligations, l’ES baisse pendant la séance suivante. Quand elles en ont moins que d’habitude, il monte.

**Hypothèse contraire.** Le signal ne dit rien de la séance suivante.

| Élément | Définition exacte |
|---|---|
| Signal | 26 portefeuilles fictifs partent à 60/40. Chacun revient à 60 % dès que son écart atteint son seuil : 0 %, 0,1 %, jusqu’à 2,5 %. Le signal est leur écart moyen à 60 %, calculé à 16 h avec l’ES et le ZN. |
| Niveau habituel | Médiane du signal sur les 250 séances précédentes. |
| Écart du jour | Signal moins niveau habituel. |
| Entrée | La séance suivante, seulement si l’écart du jour est plus grand, en taille, que sa médiane des 250 séances précédentes. Vente si l’écart est positif, achat s’il est négatif. |
| Sortie | 15 h 55, toujours. Ni stop, ni objectif. |
| Taille | 1 MES, fixe. |
| Pas de trade | Séance courte, ou donnée manquante. |


### Les étapes, et ce qui arrête tout

| Étape | Données | Ce que je fais | Arrêt si |
|---|---|---|---|
| 0. Retrouver l’effet publié | SPY et IEF, 30 juillet 2002 au 17 mars 2023 | Le calcul le plus simple de l’étude (équation 1). On explique la variation du lendemain, SPY moins IEF, par une constante et par le signal brut. Puis le même calcul sur l’ES et le ZN, de 2010 à mars 2023. Chez les auteurs, le t va de −2,8 à −4,3 selon le seuil (figure 2). | Sur SPY et IEF, l’effet n’est pas négatif, ou son t est au-dessus de −2. Ou l’effet n’est pas négatif sur l’ES et le ZN. |
| 1. Choisir l’horaire | Entraînement : 1er juin 2012 au 17 mars 2023, 2 680 séances, 1 312 trades prévus | Horaire A : 9 h 35 à 15 h 55. Je le garde si son gain net a un t d’au moins 2. Sinon horaire B, de 18 h la veille à 15 h 55, à la même condition. | Ni A ni B : « non transposable ». |
| 2. Validation | 20 mars 2023 au 31 décembre 2025, 692 séances, 298 trades prévus | La règle est scellée, puis jouée une seule fois. | Résultat net nul ou négatif. Le final n’est alors jamais ouvert. |
| 3. Final | 2 janvier au 25 septembre 2026, 184 séances, 95 trades prévus | Ouvert une seule fois. | Une des six conditions de la partie 8 manque. |

L’horaire B demande d’entrer à 18 h, dans la même journée de compte que la séance suivante. Il faudra que votre firme le confirme par écrit.


## 5. GDELT : ce que valent les données

GDELT range toutes les 15 minutes les articles de presse du monde entier, avec les sujets trouvés dans leur texte. Je lis les 12 fichiers du matin de chaque séance, de 8 h 15 à 11 h.

| Question | Réponse |
|---|---|
| Les fichiers sont-ils là ? | Oui : 98,7 % des 36 648 fichiers attendus depuis février 2015. 2 986 matinées sur 3 054 ont au moins 10 fichiers à temps. Les autres ne seront pas jouées. |
| L’heure est-elle fiable ? | Pas celle du nom. 99 % des fichiers sont déposés entre 11 minutes avant et 5 minutes après. Quelques-uns ont bien plus de retard, jusqu’à 3 jours. J’utilise l’heure enregistrée par le serveur. Contrôle en direct le 28 décembre : un fichier est arrivé 11 minutes avant l’heure de son nom. 929 fichiers arrivés après 10 h 55 sont écartés. |
| Des fichiers réécrits plus tard ? | Aucun parmi ceux utilisés : tout fichier qui ne date pas du jour même est écarté. |
| Un risque de voir l’avenir ? | La décision se prend à 11 h, avec des fichiers déposés avant 10 h 55. L’entrée se fait à 11 h 05. L’habitude ne se calcule qu’avec les matinées précédentes. |
| Des défauts ? | Trois. Certains codes de sujets n’existent pas en 2015 : je n’utilise que ceux présents depuis le début. Le nombre d’articles baisse avec les années : je mesure une part, pas un nombre. Et les sujets sont posés par un programme : il se trompe parfois. |


### Nouvelles importantes ou secondaires

**Importante** : l’article parle des États-Unis et d’au moins trois de ces sept sujets : inflation, emploi, taux d’intérêt, banque centrale, politique monétaire, commerce et douane, croissance.

**Secondaire** : l’article parle des États-Unis, et de guerre ou de pétrole. Ces nouvelles servent seulement d’adversaire dans le test.

J’ai comparé une trentaine de façons de mesurer, toutes sur 2015 et sans aucun prix. J’ai gardé celle qui reconnaît le mieux les jours d’annonce officiels. Puis je l’ai contrôlée, sans y toucher, sur 2016 à 2026 :

| Année | Lisibles | Articles | Annonces | Autres jours |
|---|---:|---:|---:|---:|
| 2015 | 222/224 | 96 | 80 % (20) | 41 % |
| 2016 | 258/258 | 102 | 74 % (27) | 45 % |
| 2017 | 245/257 | 72 | 79 % (28) | 40 % |
| 2018 | 231/257 | 94 | 84 % (25) | 44 % |
| 2019 | 258/258 | 85 | 93 % (28) | 40 % |
| 2020 | 246/259 | 43 | 74 % (23) | 37 % |
| 2021 | 258/258 | 45 | 65 % (26) | 50 % |
| 2022 | 257/258 | 81 | 93 % (28) | 44 % |
| 2023 | 255/257 | 103 | 76 % (25) | 43 % |
| 2024 | 259/259 | 82 | 86 % (28) | 40 % |
| 2025 | 245/257 | 69 | 81 % (26) | 41 % |
| 2026 | 252/252 | 56 | 89 % (27) | 41 % |

Lisibles : matinées qui ont au moins 10 fichiers à temps. Articles : nombre habituel d’articles importants par matinée. Annonces et autres jours : part des jours signalés, avec le nombre de jours d’annonce entre parenthèses. « Signalé » : la part d’articles importants est plus forte que plus de la moitié des 12 derniers mêmes jours de semaine (un lundi est comparé aux lundis). C’est aussi la définition d’un matin chargé. Jours d’annonce : jours de décision de la Fed, lendemains, et premiers vendredis du mois (emploi).

Les nouvelles secondaires ne réagissent pas à ces annonces : 43 % de signalements ces jours-là, contre 45 % les autres jours. La mesure distingue donc bien les deux. Elle n’est pas parfaite : en 2021, elle signale seulement 65 % des annonces, contre 50 % des autres jours.


## 6. Les deux tests des nouvelles

Continuation et retour sont deux tests séparés, avec deux verdicts. L’un peut échouer sans l’autre. L’idée vient d’études sur les actions, à la journée. Je n’ai trouvé aucune étude qui la prouve sur l’indice en séance.

| Élément | Test continuation | Test retour |
|---|---|---|
| Hypothèse | Un matin chargé en nouvelles importantes, le mouvement a une cause. Il continue l’après-midi. | Un matin calme, le mouvement n’a pas de cause connue. Il s’efface en partie. |
| Quand | Matins chargés : 1 261 séances prévues | Matins calmes : 1 413 séances prévues |
| Sens | Celui du mouvement du NQ entre 9 h 30 et 11 h | Le sens inverse |
| Entrée et sortie | 11 h 05 et 15 h 55 | 11 h 05 et 15 h 55 |
| Taille et frais | 1 MNQ, 3 $ par aller-retour | 1 MNQ, 3 $ par aller-retour |
| Adversaires à battre | La même règle avec les nouvelles secondaires, puis avec les matins qui ont le plus bougé | La même règle avec les nouvelles secondaires, puis avec les matins qui ont le moins bougé |

| Période | Séances utilisables | Rôle |
|---|---:|---|
| 2015 | 222 | Construire la mesure. Aucun prix. |
| 2016 à 2022 | 1 698 | Validation. Arrêt du test si le résultat net est nul ou négatif. |
| 2023 au 23 décembre 2026 | 976 | Final, ouvert une seule fois. |

Aucun réglage n’est appris sur les prix. Toute la règle est fixée avant d’en ouvrir un seul. Ces années ont servi à d’autres idées ici, mais jamais avec le texte des nouvelles.


## 7. Vos neuf conditions, et comment elles sont tenues

| Condition | Comment |
|---|---|
| 1. Ni argent, ni compte | Aucun ordre, aucune connexion. Tout se passe sur des fichiers. |
| 2. Aucun achat | Tout est déjà en main, ou gratuit. |
| 3 et 4. FLUXES et configurations gelées | Je n’y touche pas. Leur empreinte est comparée avant et après chaque étape. Le nouveau code vit dans un dossier à part. |
| 5. Séparation des données | Chaque période est rangée dans un fichier à part. Le programme refuse de l’ouvrir si l’étape d’avant a échoué, si elle a déjà été jugée, ou si le protocole ou le code a changé depuis votre accord. Ce verrou est écrit et contrôlé sur des prix inventés. |
| 6. Frais, glissement, challenge | Par ordre : 1 $ de commission et 1 tick de glissement (2 ticks à 18 h). Soit 4,50 $ l’aller-retour en MES (5,75 $ si entrée à 18 h) et 3 $ en MNQ. Puis 1,5, 2 et 3 fois plus, et 1, 2 et 4 ticks de plus par ordre. Challenge 50K : +3 000 $ à atteindre, plancher à 2 500 $ sous le meilleur solde du soir, bloqué à +100 $. Réussite affichée à 63, 126, 252 et 504 séances. |
| 7. Comparaison au hasard | Deux familles de 5 000 stratégies au hasard, mêmes heures, mêmes frais, même taille. Dans la première, les signaux sont redistribués entre séances comparables : même année et même niveau de volatilité pour le 60/40, même année et même jour de semaine pour les nouvelles. Dans la seconde, le sens est tiré au sort, avec la même part d’achats. 1 000 de chaque famille passent aussi le même challenge, avec les mêmes règles. |
| 8. Les 453 expériences | Deux seuils. t ≥ 2,24 corrige seulement les quatre tests de cette mission (60/40, continuation, retour, et l’enchère de clôture si elle est testée un jour). t ≥ 3,70 corrige aussi les 453 expériences passées. Sans le second, aucune piste ne sera dite prometteuse. |
| 9. Tout garder | Chaque résultat est écrit au registre avant l’étape suivante, échecs compris. Une piste rejetée ne sera pas retestée avec d’autres réglages. |

<details><summary>Les définitions exactes, fixées d’avance</summary>

| Mot | Définition, fixée d’avance |
|---|---|
| Prix d’entrée et de sortie | Le premier prix de la minute indiquée. |
| Résultat net | En dollars, après frais. Les variations passées sont ramenées en % au niveau actuel du contrat. |
| t | Gain net moyen par trade, divisé par son incertitude (écart-type divisé par la racine du nombre de trades). |
| Seuils de t | 5 % de risque d’erreur au total, partagé entre les tests : 4 pour 2,24 (2,2414 exactement), 457 pour 3,70 (3,6962 exactement). Un seul sens compte, celui de l’hypothèse. |
| Mieux qu’un adversaire | Gain net total plus élevé, validation et final réunis, aux mêmes heures et avec les mêmes frais. |
| Matin chargé | La part des articles importants, parmi tous les articles du matin, est plus forte que plus de la moitié des 12 derniers mêmes jours de semaine lisibles (8 au moins). Sinon, le matin est calme. |
| Simple retour d’un jour | La règle du 60/40, où le signal est remplacé par la variation de l’ES de la veille, de 16 h à 16 h. |
| Matins qui ont le plus bougé | La taille du mouvement de 9 h 30 à 11 h est plus forte que plus de la moitié des 12 derniers mêmes jours de semaine. |
| Mieux que 95 % du hasard | Rang du gain net total parmi les 5 000 stratégies de chaque famille. Le tirage est fixé d’avance. Avec l’horaire B, le hasard ne joue, lui aussi, que les séances dont la nuit est complète. |
| Volatilité | VIX de la veille au soir : moins de 15, de 15 à 20, plus de 20. |
| Tendance | Clôture de la veille au-dessus ou au-dessous de sa moyenne de 200 jours. |
| Pire baisse | Depuis le plus haut solde du soir, avec 1 contrat, validation et final réunis. Elle est affichée et comparée à 2 500 $. |
| Drawdown de 2 500 $ | Appliqué à chaque compte simulé, minute par minute : le compte est perdu dès qu’il touche le plancher. |
| Challenge | 10 000 tirages par blocs de 20 séances, tirés de la validation et du final. La réussite de 70 % se lit à 504 séances, comme dans les audits précédents. Les délais plus courts sont montrés à côté. |
| Sharpe sous 0,7 | Le Sharpe mesuré, plus 1,645 fois son incertitude, reste sous 0,7. On compte seulement les séances réellement ouvertes. |
| Intervalle de confiance | À 95 %, par tirages de blocs de séances. |
| Matin sans aucun mouvement | Pas de trade pour les nouvelles. C’est arrivé 5 fois depuis 2016. |
| Donnée manquante | Pas de trade ce jour-là, ni le lendemain pour le 60/40. Rien n’est rempli à la main. |

</details>


## 8. Les verdicts possibles

**Les six conditions de base.** Les conditions 2 à 6 se mesurent sur la validation et le final réunis :

1. Résultat net positif en validation, puis positif au final.
2. t d’au moins 2,24.
3. Mieux que 95 % des stratégies au hasard, dans chacune des deux familles.
4. Toujours positif avec des frais doublés.
5. Mieux que son adversaire : le simple retour d’un jour pour le 60/40, les deux adversaires de la partie 6 pour les nouvelles.
6. Toujours positif sans ses meilleures séances (1 % d’entre elles).

| Verdict | Quand | Ce que cela autorise |
|---|---|---|
| Non transposable | 60/40 seulement : arrêt à l’étape 0 ou 1. | Rien. Archivée. |
| Rejetée | Une condition manque, et même la lecture la plus favorable laisse un Sharpe sous 0,7. | Rien. Archivée. |
| Non conclue | Une condition manque, mais il y a trop peu de trades pour exclure un petit avantage. | Rien. Archivée, sans nouvel essai. |
| Indice à confirmer | Les six conditions sont remplies. Les 453 expériences ne sont pas encore corrigées. | Un suivi sans argent sur des séances futures. Pas de challenge. |
| Candidate | Les six, plus deux autres. t ≥ 3,70. Challenge réussi dans au moins 70 % des simulations, borne basse au-dessus de 60 %, et plus souvent que 95 % des stratégies au hasard. | Le même suivi, avec une règle gelée. Toujours pas de challenge. |
| Validée | Suivi futur réussi : t ≥ 4,50 après 125 séances, 3,18 après 250, ou 2,25 après 500. Ces seuils comptent quatre règles suivies en même temps. Le suivi déjà scellé garde les siens. | Vous décidez d’un challenge. |


## 9. Vos chances, sans enjoliver

Chances théoriques de passer le signe et le seuil de t, selon la vraie force de la piste. Pour le 60/40, l’étape 1 est comptée. Les autres conditions ne peuvent que baisser ces chances. Un Sharpe de 1 est déjà une bonne stratégie.

| Vraie force | 60/40 : indice | 60/40 : seuil des 453 | Nouvelles : indice | Nouvelles : seuil des 453 |
|---|---:|---:|---:|---:|
| Aucun avantage | 0 % | 0 % | 1 % | 0 % |
| Sharpe 0,5 | 4 % | moins de 1 % | 26 % | 2 % |
| Sharpe 1 | 31 % | 3 % | 84 % | 33 % |
| Sharpe 1,5 | 67 % | 18 % | plus de 99 % | 88 % |
| Sharpe 2 | 90 % | 51 % | plus de 99 % | plus de 99 % |

**Et pour réussir votre challenge ?** Voici la réussite théorique avec 1 contrat, plancher de 2 500 $ compris, selon la même vraie force.

| Vraie force, après frais | Gain moyen par trade, 1 MES | Challenge, 1 MES | Gain moyen par trade, 1 MNQ | Challenge, 1 MNQ |
|---|---:|---:|---:|---:|
| Aucun avantage | 0 $ | 28 % | 0 $ | 34 % |
| Sharpe 0,5 | 13 $ | 45 % | 21 $ | 45 % |
| Sharpe 1 | 27 $ | 62 % | 42 $ | 56 % |
| Sharpe 1,5 | 40 $ | 76 % | 63 $ | 66 % |
| Sharpe 2 | 53 $ | 86 % | 85 $ | 75 % |

Pour réussir 7 challenges sur 10, il faut donc un Sharpe réel d’environ 1,3 avec le 60/40, et 1,7 avec les nouvelles. La meilleure règle des auteurs publie 1,11, avec des positions gardées 24 heures. La marge est donc mince, même si l’étude a raison.

**Le drawdown de 2 500 $.** Il s’applique à chaque compte simulé, comme chez une firme. Je ne peux pas exiger qu’il tienne sur toute la période : avec 1 MNQ pendant onze ans, même une règle excellente (Sharpe 3) perd en général 4 500 $ depuis son plus haut, à un moment. La pire baisse sera donc affichée, sans éliminer à elle seule.

- **Le test 60/40 est peu puissant.** Il n’a que 876 séances hors échantillon. Même si l’effet est réel et bon, il échoue environ 7 fois sur 10.
- **S’il n’y a pas d’effet à nos heures**, tout s’arrête presque toujours à l’étape 1 (96 % des cas).
- **Les tests des nouvelles voient plus clair**, avec 3,1 fois plus de séances.
- **Mon avis, qui n’est pas un calcul :** moins d’une chance sur dix pour le 60/40 de devenir un indice à confirmer, et pas davantage pour les nouvelles. La perte déjà publiée pour 2026 pèse lourd sur le 60/40.


## 10. Ce que contiendra chaque rapport

- Nombre de trades, facteur de profit, espérance par trade avec son intervalle de confiance, taux de réussite avec son nombre de trades.
- Pire baisse de toute la période, comparée aux 2 500 $ permis. Série de pertes la plus longue.
- Résultats par journée, par jour de semaine, par mois et par année. Part des semaines et des mois gagnants.
- Résultats par régime : volatilité basse, moyenne ou haute, marché au-dessus ou au-dessous de sa moyenne de 200 jours, jours de Fed et autres jours.
- Entraînement, validation et final toujours séparés.
- Hasard : place de la piste parmi les 5 000 stratégies de chaque famille, puis au challenge.
- Frais et glissement : résultat à chaque niveau, et niveau qui annule le gain.
- Challenge 50K : réussite, échec, durée, avec un intervalle de confiance. Règles Bulenox et Apex en complément.
- Verdict, avec la condition qui a manqué.

La liste des trades datés restera dans un fichier privé. Le dépôt public ne recevra que le code et les totaux.

**Le programme est prêt.** Sur des prix inventés, il retrouve un effet caché. Et quand il n’y a rien, il trouve seulement la perte des frais. Il n’a calculé aucun gain sur de vrais prix.

**Après votre accord :** je scelle le protocole et le programme, je teste le 60/40, puis je vous remets son rapport. Les nouvelles viennent ensuite, avec leur propre rapport.


## 11. Ce que j’ai corrigé depuis la première version

- Le signal des auteurs utilise 26 seuils, pas 6.
- Le final du 60/40 s’arrête au 25 septembre 2026, faute de prix de l’ES ensuite.
- Le signal est comparé à son niveau habituel, pour ne pas vendre presque tout le temps. L’étude fait de même : son calcul contient une constante.
- La mesure des nouvelles lit les sujets du texte entier, plus seulement les mots de l’adresse. Elle reconnaît bien mieux les jours d’annonce.
- Continuation et retour ont chacun leur test. Le seuil de base passe donc de 2,13 à 2,24.
- Un second seuil, 3,70, corrige les 453 expériences passées.
- Une seconde IA a cherché les failles de ce texte. Ses huit remarques sont traitées. Les plus utiles : le délai du challenge, les adversaires et l’étape 0 étaient mal définis. Une troisième a relu le programme : trois corrections, dont le délai de 30 jours de Bulenox, mal compté.


## Sources

- [L’étude, version du 14 janvier 2026](https://www.edhec.edu/sites/default/files/2026-03/Scientific%20paper.%20ssrn-5122748.pdf), et sa [fiche NBER](https://www.nber.org/papers/w33554)
- [La copie indépendante de la règle](https://paperswithbacktest.com/strategies/the-unintended-consequences-of-rebalancing)
- [GDELT](https://www.gdeltproject.org/) : archive de presse en accès libre
- Dates de 2015 du Bureau of Labor Statistics : [inflation](https://www.bls.gov/bls/news-release/cpi.htm) et [emploi](https://www.bls.gov/bls/news-release/empsit.htm)
