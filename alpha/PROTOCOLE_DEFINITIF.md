# Protocole définitif : 60/40, puis texte des nouvelles

28 décembre 2026. Version définitive, scellée avant tout calcul de gain. Rien n’est lancé sans votre accord. Toutes les heures sont celles de New York.

**Le protocole est prêt. Aucun test n’est lancé.**

- **60/40.** L’étude porte bien sur le contrat E-mini S&P 500. Mais elle garde ses positions 24 heures, ce que vos comptes n’acceptent pas. Le test cherche donc d’abord si l’effet existe aux heures permises. Sinon, on s’arrête là.
- **Nouvelles.** L’archive GDELT est gratuite et utilisable. Chaque fichier garde son heure réelle de dépôt. De 2016 à 2026, elle signale 81 % des jours d’annonce économique, contre 42 % des autres jours.
- **Ce que le passé peut faire.** Il peut éliminer ces deux pistes. Il ne peut pas les prouver à lui seul. Seules les séances à partir d’aujourd’hui sont vraiment neuves.
- **Votre challenge.** Les règles exactes de Bulenox 50K option 2 sont intégrées, avec 1 MNQ. Le délai de 30 jours change tout : même une bonne stratégie (Sharpe 1) réussit seulement 8 % à 13 % de ses tentatives. Le pur hasard en réussit déjà 5 % à 8 %.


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
| Et avec 1 MNQ ? | L’étude ne parle pas du NQ. Il suit souvent l’ES, mais rien ne garantit le même effet. | L’effet se juge sur l’ES. Le challenge se joue avec 1 MNQ. Les deux sont affichés. |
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
| Taille | 1 MES pour mesurer l’effet : c’est le contrat de l’étude. 1 MNQ pour le challenge : mêmes signaux, mêmes heures, prix du NQ. Les deux sont affichés. |
| Pas de trade | Séance courte, ou donnée manquante. |


### Les étapes, et ce qui arrête tout

| Étape | Données | Ce que je fais | Arrêt si |
|---|---|---|---|
| 0. Retrouver l’effet publié | SPY et IEF, 30 juillet 2002 au 17 mars 2023 | Le calcul le plus simple de l’étude (équation 1). On explique la variation du lendemain, SPY moins IEF, par une constante et par le signal brut. Puis le même calcul sur l’ES et le ZN, de 2010 à mars 2023. Chez les auteurs, le t va de −2,8 à −4,3 selon le seuil (figure 2). | Sur SPY et IEF, l’effet n’est pas négatif, ou son t est au-dessus de −2. Ou l’effet n’est pas négatif sur l’ES et le ZN. |
| 1. Choisir l’horaire | Entraînement : 1er juin 2012 au 17 mars 2023, 2 680 séances, 1 312 trades prévus | Horaire A : 9 h 35 à 15 h 55. Je le garde si son gain net a un t d’au moins 2. Sinon horaire B, de 18 h la veille à 15 h 55, à la même condition. | Ni A ni B : « non transposable ». |
| 2. Validation | 20 mars 2023 au 31 décembre 2025, 692 séances, 298 trades prévus | La règle est scellée, puis jouée une seule fois. | Résultat net nul ou négatif. |
| 3. Final | 2 janvier au 25 septembre 2026, 184 séances, 95 trades prévus | Ouvert une seule fois. | Une des six conditions de la partie 9 manque. |

**Après un arrêt**, le verdict est écrit et ne change plus. Les périodes restantes sont alors ouvertes une seule fois, pour information, afin de remplir votre rapport en onze points. Un bon chiffre dans cette partie ne repêche rien.

L’horaire B entre à 18 h. C’est le début de la journée de trading chez Bulenox : la position reste donc dans la même journée de compte.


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

Aucun réglage n’est appris sur les prix. Toute la règle est fixée avant d’en ouvrir un seul. Ces années ont servi à d’autres idées ici, mais jamais avec le texte des nouvelles. Après un arrêt, la règle est la même que pour le 60/40 : verdict définitif, puis le reste pour information.


## 7. Le challenge simulé : Bulenox 50K, option 2

Règles relevées le 28 décembre 2026 sur les pages officielles de Bulenox. Leur site ne s’ouvre pas depuis mon espace de travail : je les ai lues à travers un moteur de recherche. Gardez une copie des pages le jour d’un achat.

| Règle | Ce que dit Bulenox | Ce que fait la simulation |
|---|---|---|
| Capital et objectif | 50 000 $, et +3 000 $ à gagner ([page d’inscription](https://bulenox.com/member/signup/nH8dxpCHF)). | Réussie à +3 000 $ le soir, ou dès +3 050 $ en séance : la position est alors fermée. |
| Perte maximale | 2 500 $. La limite bouge une seule fois par jour, à la clôture, sur le profit réalisé ([page des tarifs](https://bulenox.com/accounts-pricing)). | Plancher : meilleur solde du soir moins 2 500 $. Il ne monte jamais pendant la séance. |
| Contrôle pendant la séance | Pas écrit clairement. | La lecture la plus sévère : plancher touché en séance, position ouverte et frais compris, la tentative est échouée. |
| Arrêt du plancher | À +100 $ sur les comptes Fast Track ([page d’aide Fast Track](https://bulenox.com/help-center/fast-track)). Rien de clair pour cette étape. | La lecture la plus sévère : le plancher ne s’arrête jamais de monter. |
| Perte du jour | 1 100 $. Elle met la journée en pause, sans fermer le compte ([page des tarifs](https://bulenox.com/accounts-pricing)). | Comptée en direct, position ouverte et frais compris. La position sort au pire prix de la minute. Le compte reprend le lendemain. |
| Durée | Accès valable 30 jours, payé une fois : 175 $ ([page des tarifs](https://bulenox.com/accounts-pricing)). | 30 jours civils, jour de départ compris. Ensuite, la tentative est expirée. Ce n’est pas une réussite. |
| Jours minimum, régularité | Aucun jour minimum ([page d’aide](https://bulenox.com/help-center/qualification)). Aucune règle de régularité trouvée pour réussir cette étape. | Rien à appliquer. |
| Fermeture des positions | Tout fermer avant 16 h 59, heure de New York. La journée de trading va de 18 h à 17 h ([page d’aide](https://bulenox.com/help-center/qualification)). | Sortie à 15 h 55, toujours. Rien n’est gardé d’une journée de trading à l’autre. |
| Commissions | 0,61 $ par ordre pour un MNQ ou un MES, frais de bourse compris ([tarif du 11 août 2026](https://bulenox.com/legal/Bulenox-Rates.pdf)). Avec Tradovate : 0,94 $ ([tarif du 16 novembre 2026](https://bulenox.com/legal/Bulenox-Tradovate-Rates.pdf)). | 1 $ par ordre, plus 1 tick de glissement (2 ticks à 18 h). Soit 3 $ l’aller-retour en MNQ et 4,50 $ en MES. |

**Dates d’application.** Seuls les deux tarifs de commissions sont datés par Bulenox. Les autres pages ne portent pas de date. [Un site tiers](https://thegodfunded.com/en/news/bulenox-launches-fast-track-and-momentum-and-removes-recurring-evaluation-subscriptions/) fait commencer la limite de 30 jours au 17 août 2026. J’applique les règles d’aujourd’hui à toutes les années passées.

**Trois questions à poser à Bulenox, par écrit, avant tout achat.** Le plancher est-il contrôlé en direct, position ouverte comprise ? S’arrête-t-il à +100 $ pendant cette étape ? Depuis quelle date les 30 jours s’appliquent-ils ?


### Trois lectures, toujours affichées ensemble

- **Règle officielle** : tout le tableau ci-dessus. C’est le chiffre principal.
- **Sans le délai** : les mêmes règles, mais jusqu’à 504 séances. Elle montre si la stratégie tient quand le temps ne manque pas.
- **Plancher lu le soir seulement** : la lecture la plus favorable du contrôle en séance.


### Deux chiffres à ne pas confondre

- **Le taux par tentative** : tentatives réussies, divisées par toutes les tentatives terminées, qu’elles soient réussies, échouées ou expirées.
- **La chance après plusieurs tentatives** : part des ordres simulés où au moins une tentative réussit parmi les 1, 2, 3, 5 ou 10 premières. Chaque tentative est un nouvel accès payé.


### Vos huit exigences

| Exigence | Comment elle est tenue |
|---|---|
| 1. Une ou plusieurs tentatives | Deux chiffres séparés, jamais mélangés. |
| 2. Pas de période choisie | Toutes les séances utilisables comptent, de la première à la dernière. La première tentative part le premier jour de la période. |
| 3. Pas de chevauchement | Une tentative commence à la séance qui suit la fin de la précédente. Chaque séance sert une seule fois. C’est le compte officiel des réussites et des échecs. Pour le pourcentage, les mêmes séances sont rejouées dans 5 000 autres ordres, par blocs de 20. Là aussi, chaque séance sert une seule fois par ordre. Cela ne crée pas de nouvelles données : la fourchette d’incertitude en tient compte. |
| 4. Limites strictes | Contrôlées à chaque minute. Dans une même minute, je compte le pire d’abord : plancher, puis perte du jour, puis objectif. |
| 5. Drawdown en séance et le soir | Vérifié sur des cas dont la réponse est connue : plancher touché puis remontée, plus haut en séance perdu avant le soir, perte du jour atteinte. Un second calcul, écrit à part, trouve les mêmes comptes. |
| 6. Frais et fermeture | Tableau ci-dessus. Puis des frais 1,5, 2 et 3 fois plus hauts, et 1, 2 ou 4 ticks de plus par ordre. |
| 7. Trois blocs séparés | Historique (entraînement), hors échantillon (validation et final), prospectif (aucune séance pour l’instant). |
| 8. Aucune garantie | Une réussite simulée ne garantit rien. Cette phrase sera en tête de chaque rapport. |


## 8. Vos neuf conditions, et comment elles sont tenues

| Condition | Comment |
|---|---|
| 1. Ni argent, ni compte | Aucun ordre, aucune connexion. Tout se passe sur des fichiers. |
| 2. Aucun achat | Tout est déjà en main, ou gratuit. |
| 3 et 4. FLUXES et configurations gelées | Je n’y touche pas. Leur empreinte est comparée avant et après chaque étape. Le nouveau code vit dans un dossier à part. |
| 5. Séparation des données | Chaque période est rangée dans un fichier à part. Le programme refuse de l’ouvrir si l’étape d’avant a échoué (sauf ensuite pour information, sans effet sur le verdict), si elle a déjà été jugée, si le protocole ou le code a changé depuis le sceau, ou si votre accord de lancement n’est pas noté. Ce verrou est contrôlé sur des prix inventés. |
| 6. Frais, glissement, challenge | Partie 7. Avec 1 MNQ, le même simulateur sert aux pistes et au hasard. |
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
| Pire baisse | Depuis le plus haut solde du soir, avec 1 contrat. Mesurée le soir, puis minute par minute, position ouverte comprise. Affichée avec ses dates, même au-dessus de 2 500 $. |
| Tentative | 50 000 $ au départ et 1 MNQ. Elle commence à la séance qui suit la fin de la précédente, même s’il n’y a pas de trade ce jour-là. Elle finit réussie, échouée ou expirée. |
| 30 jours | La séance du 31e jour n’est pas jouée. Dans les ordres mélangés, les dates n’ont plus de sens. 30 jours contiennent en moyenne 20,8 séances jouables pour le 60/40, et 20,6 pour les nouvelles. J’en compte 20, pour ne jamais avantager la piste. |
| Tentatives comptées dans le pourcentage | Celles qui partent assez tôt pour aller au bout : au moins 20 séances devant elles, ou 504 sans le délai. La fin des données ne choisit donc pas lesquelles comptent. |
| Ordre trop court | S’il manque des séances pour jouer toutes les tentatives demandées, sans réussite, cet ordre compte comme un échec. Si cela concerne plus de 5 % des ordres, la case reste vide. |
| Fourchette du taux | À 90 %. 1 000 histoires refaites en tirant des blocs de séances avec remise. Elles mesurent l’incertitude. Elles ne servent jamais à compter des tentatives. |
| Mieux que 95 % du hasard, au challenge | Rang du taux par tentative parmi 1 000 stratégies de chaque famille, sur les mêmes 100 ordres. |
| Sharpe sous 0,7 | Le Sharpe mesuré, plus 1,645 fois son incertitude, reste sous 0,7. On compte seulement les séances réellement ouvertes. |
| Intervalle de confiance | À 95 %, par tirages de blocs de séances. |
| Matin sans aucun mouvement | Pas de trade pour les nouvelles. C’est arrivé 5 fois depuis 2016. |
| Donnée manquante | Pas de trade ce jour-là, ni le lendemain pour le 60/40. Rien n’est rempli à la main. |

</details>


## 9. Les verdicts possibles

**Les six conditions de base.** Les conditions 2 à 6 se mesurent sur la validation et le final réunis :

1. Résultat net positif en validation, puis positif au final.
2. t d’au moins 2,24.
3. Mieux que 95 % des stratégies au hasard, dans chacune des deux familles.
4. Toujours positif avec des frais doublés.
5. Mieux que son adversaire : le simple retour d’un jour pour le 60/40, les deux adversaires de la partie 6 pour les nouvelles.
6. Toujours positif sans ses meilleurs trades : le meilleur 1 % est retiré.

| Verdict | Quand | Ce que cela autorise |
|---|---|---|
| Non transposable | 60/40 seulement : arrêt à l’étape 0 ou 1. | Rien. Archivée. |
| Rejetée | Une condition manque, et même la lecture la plus favorable laisse un Sharpe sous 0,7. | Rien. Archivée. |
| Non conclue | Une condition manque, mais il y a trop peu de trades pour exclure un petit avantage. | Rien. Archivée, sans nouvel essai. |
| Indice à confirmer | Les six conditions sont remplies. Les 453 expériences ne sont pas encore corrigées. | Un suivi sans argent sur des séances futures. Pas de challenge. |
| Candidate | Les six, plus trois autres. t ≥ 3,70. Avec 1 MNQ et sans le délai, au moins 70 % de tentatives réussies, borne basse au-dessus de 60 %. Et mieux que 95 % des stratégies au hasard, avec la règle officielle comme sans le délai. | Le même suivi, avec une règle gelée. Toujours pas de challenge. |
| Validée | Suivi futur réussi : t ≥ 4,50 après 125 séances, 3,18 après 250, ou 2,25 après 500. Ces seuils comptent quatre règles suivies en même temps. Le suivi déjà scellé garde les siens. | Vous décidez d’un challenge, en connaissant son taux par tentative. |

**Pourquoi lire les 70 % sans le délai ?** Avec la règle officielle et 1 MNQ, il faudrait un Sharpe d’environ 7 pour réussir 7 tentatives sur 10. C’est hors de portée : aucune piste ne pourrait passer. Le taux officiel sera donc toujours affiché en premier, et « candidate » ne voudra pas dire « achetez un challenge ».


## 10. Vos chances, sans enjoliver

Chances théoriques de passer le signe et le seuil de t, selon la vraie force de la piste. Pour le 60/40, l’étape 1 est comptée. Les autres conditions ne peuvent que baisser ces chances. Un Sharpe de 1 est déjà une bonne stratégie.

| Vraie force | 60/40 : indice | 60/40 : seuil des 453 | Nouvelles : indice | Nouvelles : seuil des 453 |
|---|---:|---:|---:|---:|
| Aucun avantage | 0 % | 0 % | 1 % | 0 % |
| Sharpe 0,5 | 4 % | moins de 1 % | 26 % | 2 % |
| Sharpe 1 | 31 % | 3 % | 84 % | 33 % |
| Sharpe 1,5 | 67 % | 18 % | plus de 99 % | 88 % |
| Sharpe 2 | 90 % | 51 % | plus de 99 % | plus de 99 % |

**Et pour réussir votre challenge ?** Calcul théorique avec 1 MNQ et la règle officielle de la partie 7, selon la même vraie force. Mouvements inventés, de la taille habituelle du NQ, avec un trade une séance sur deux. « Après 3 » : la chance d’avoir réussi au moins une des trois premières tentatives.

**60/40, avec 1 MNQ**

| Vraie force, après frais | Une tentative | Après 3 | Après 5 | Après 10 | Une tentative, sans le délai |
|---|---:|---:|---:|---:|---:|
| Aucun avantage | 8 % | 23 % | 35 % | 58 % | 34 % |
| Sharpe 0,5 | 10 % | 28 % | 42 % | 67 % | 42 % |
| Sharpe 1 | 13 % | 34 % | 50 % | 75 % | 51 % |
| Sharpe 1,5 | 16 % | 41 % | 58 % | 83 % | 59 % |
| Sharpe 2 | 19 % | 47 % | 66 % | 88 % | 67 % |
| Sharpe 3 | 27 % | 61 % | 79 % | 96 % | 80 % |

**Nouvelles, avec 1 MNQ**

| Vraie force, après frais | Une tentative | Après 3 | Après 5 | Après 10 | Une tentative, sans le délai |
|---|---:|---:|---:|---:|---:|
| Aucun avantage | 5 % | 14 % | 22 % | 39 % | 32 % |
| Sharpe 0,5 | 6 % | 18 % | 28 % | 48 % | 41 % |
| Sharpe 1 | 8 % | 22 % | 34 % | 57 % | 51 % |
| Sharpe 1,5 | 10 % | 28 % | 42 % | 66 % | 61 % |
| Sharpe 2 | 13 % | 34 % | 49 % | 74 % | 71 % |
| Sharpe 3 | 19 % | 47 % | 65 % | 88 % | 84 % |

- **Le temps manque.** Avec un Sharpe de 1, les tentatives du 60/40 finissent ainsi : 13 % réussies, 15 % échouées, et environ 7 sur 10 expirées. Il faut gagner 3 000 $ en une vingtaine de séances, alors qu’avec 1 MNQ, une séance sur deux rapporte ou coûte moins de 270 $.
- **Réussir un challenge ne prouve rien.** Sans aucun avantage, 10 tentatives du 60/40, soit 1 750 $ d’accès au prix affiché, en réussissent au moins une dans 58 % des cas.
- **Sans le délai**, il faut un Sharpe d’environ 2,2 et 1,9 pour réussir 7 tentatives sur 10. La meilleure règle des auteurs publie 1,11.

**Le drawdown de 2 500 $.** Il s’applique à chaque tentative, jamais aux onze années entières. Avec 1 MNQ pendant onze ans, même une règle excellente (Sharpe 3) perd en général 4 600 $ depuis son plus haut, à un moment. La pire baisse historique sera toujours affichée.

- **Le test 60/40 est peu puissant.** Il n’a que 876 séances hors échantillon. Même si l’effet est réel et bon, il échoue environ 7 fois sur 10.
- **S’il n’y a pas d’effet à nos heures**, tout s’arrête presque toujours à l’étape 1 (96 % des cas).
- **Les tests des nouvelles voient plus clair**, avec 3,1 fois plus de séances.
- **Mon avis, qui n’est pas un calcul :** moins d’une chance sur dix pour le 60/40 de devenir un indice à confirmer, et pas davantage pour les nouvelles. La perte déjà publiée pour 2026 pèse lourd sur le 60/40.


## 11. Ce que contiendra chaque rapport

Un rapport par test. Le programme refuse d’ouvrir le test suivant tant que le rapport précédent n’est pas remis. Trois blocs séparés : historique, hors échantillon, prospectif. Vos onze points, dans votre ordre :

1. Nombre de trades.
2. Facteur de profit.
3. Sharpe.
4. Espérance par trade, avec son intervalle de confiance.
5. Drawdown maximal : le soir, puis minute par minute, avec ses dates, même au-dessus de 2 500 $.
6. Taux de réussite des trades, avec leur nombre.
7. Tentatives réussies, échouées et expirées, dans l’ordre réel des séances.
8. Taux par tentative, avec sa fourchette. À part : la chance après 1, 2, 3, 5 et 10 tentatives.
9. Résultats hors échantillon : validation, final, puis les deux réunis.
10. Robustesse : sept niveaux de frais et de glissement, et celui qui annule le gain.
11. Comparaison avec le hasard : sur le gain, puis sur le challenge, avec les mêmes règles.

En plus : résultats par journée, par jour de semaine, par mois et par année ; par volatilité, par tendance et les jours de Fed ; part des semaines et des mois gagnants ; verdict, avec la condition qui a manqué.

La liste des trades datés restera dans un fichier privé. Le dépôt public ne recevra que le code et les totaux.

**Le programme est prêt.** Sur des prix inventés, il retrouve un effet caché. Et quand il n’y a rien, il trouve seulement la perte des frais. Tout le déroulé a été répété de bout en bout sur le vrai calendrier, toujours avec des prix inventés. Il n’a calculé aucun gain sur de vrais prix.

**L’ordre, après votre accord :** 60/40 et son rapport, continuation et son rapport, retour et son rapport.


## 12. Ce que j’ai corrigé

**Depuis la version que vous avez approuvée.** Aucun de ces changements ne suit un résultat : aucun gain n’a encore été calculé.

- Le challenge suit la règle exacte de Bulenox : perte du jour de 1 100 $ et accès de 30 jours en plus.
- Le challenge du 60/40 se joue avec 1 MNQ. L’effet se mesure toujours sur l’ES.
- Les tentatives s’enchaînent au lieu d’être tirées au sort avec remise.
- Le plancher ne s’arrête plus à +100 $, faute de confirmation officielle pour cette étape.
- La comparaison au hasard se lit aussi avec la règle officielle. C’est une condition de plus.
- Après un arrêt, les périodes restantes sont ouvertes pour information, pour remplir vos onze points. Avant, elles restaient fermées.
- Le programme attend votre accord de lancement, puis la remise de chaque rapport.

**Depuis la toute première version :**

- Le signal des auteurs utilise 26 seuils, pas 6.
- Le final du 60/40 s’arrête au 25 septembre 2026, faute de prix de l’ES ensuite.
- Le signal est comparé à son niveau habituel, pour ne pas vendre presque tout le temps. L’étude fait de même : son calcul contient une constante.
- La mesure des nouvelles lit les sujets du texte entier, plus seulement les mots de l’adresse. Elle reconnaît bien mieux les jours d’annonce.
- Continuation et retour ont chacun leur test. Le seuil de base passe donc de 2,13 à 2,24.
- Un second seuil, 3,70, corrige les 453 expériences passées.
- Une seconde IA a cherché les failles de ce texte. Ses huit remarques sont traitées. Les plus utiles : le délai du challenge, les adversaires et l’étape 0 étaient mal définis. Une troisième a relu le programme : trois corrections. Une quatrième a relu la simulation du challenge : trois corrections encore, toutes vers plus de sévérité ou de clarté.


## Sources

- Bulenox : [page d’inscription](https://bulenox.com/member/signup/nH8dxpCHF), [page des tarifs](https://bulenox.com/accounts-pricing), [page d’aide](https://bulenox.com/help-center/qualification), [page d’aide Fast Track](https://bulenox.com/help-center/fast-track), [questions fréquentes](https://bulenox.com/faq), [tarif du 11 août 2026](https://bulenox.com/legal/Bulenox-Rates.pdf) et [tarif du 16 novembre 2026](https://bulenox.com/legal/Bulenox-Tradovate-Rates.pdf)
- Sur les 30 jours, site tiers : [fiche Bulenox de The God Funded](https://thegodfunded.com/en/firms/bulenox/)
- [L’étude, version du 14 janvier 2026](https://www.edhec.edu/sites/default/files/2026-03/Scientific%20paper.%20ssrn-5122748.pdf), et sa [fiche NBER](https://www.nber.org/papers/w33554)
- [La copie indépendante de la règle](https://paperswithbacktest.com/strategies/the-unintended-consequences-of-rebalancing)
- [GDELT](https://www.gdeltproject.org/) : archive de presse en accès libre
- Dates de 2015 du Bureau of Labor Statistics : [inflation](https://www.bls.gov/bls/news-release/cpi.htm) et [emploi](https://www.bls.gov/bls/news-release/empsit.htm)
