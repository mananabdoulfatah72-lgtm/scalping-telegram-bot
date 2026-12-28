# Deuxième test du laboratoire (LAB-02) : que fait le prix après une purge de positions ?

Règle proposée, écrite avant tout calcul de résultat. Aucun gain de cette règle n'a été calculé, ni regardé. Aucun seuil de t n'y est inférieur à 2. Aucun argent réel, aucun ordre, aucun achat de données. Les quatre confluences et les configurations gelées de FLUXES ne sont ni lues ni modifiées.

## 1. La question et les hypothèses exactes

Sur les cryptomonnaies, beaucoup de positions sont prises avec de l'argent emprunté. Quand le prix bouge fort, la plateforme ferme de force celles qui n'ont plus assez de garantie. Des ventes (ou des achats) sont alors exécutées par des gens qui ne l'ont pas choisi. J'appelle « purge » une heure où le prix a beaucoup bougé **et** où le nombre de positions ouvertes a chuté.

- **Hypothèse R, le retour.** Après une purge, le prix revient en partie en arrière dans les quatre heures. Mécanisme : l'ordre forcé ne contient aucune information, il a seulement poussé le prix trop loin.
- **Hypothèse C, la continuation.** Le prix continue dans le même sens. Mécanisme : une purge en déclenche d'autres, et ceux qui restent réduisent leur risque à leur tour.
- **Hypothèse nulle.** La purge ne dit rien de la suite.

R et C sont testées séparément, avec les mêmes données, les mêmes frais et les mêmes seuils. Avant frais, l'une gagne exactement ce que l'autre perd. Aucune n'est privilégiée. Ce sont les essais n° 3 et n° 4 du programme, et ils comptent tous les deux.

## 2. Les cinq questions, dans l'ordre

1. Le mécanisme existe-t-il ? (trente cryptomonnaies, avant frais)
2. Est-ce bien la purge, et pas seulement le grand mouvement ? (comparaison avec les chocs sans fermeture de positions)
3. Le seul contrat jouable dans un compte, le **micro bitcoin (MBT)**, paie-t-il après frais ?
4. Est-ce que cela se transmet au Nasdaq et au S&P ? (lecture seulement)
5. Qu'est-ce que cela donnerait dans un challenge 50K ? (simulation seulement)

Une réponse négative à la question 1 rejette l'hypothèse. Une réponse négative à la question 2 interdit tout verdict favorable. Dans les deux cas, une bonne réponse à une question suivante n'y change rien.

## 3. Les trente cryptomonnaies

Les trente contrats perpétuels en dollars les plus échangés sur Binance en **novembre 2021**, avant le premier jour des données de positions : BTC, ETH, SAND, 1000SHIB, MANA, GALA, SOL, LRC, BNB, XRP, AVAX, LTC, DOT, ADA, DOGE, FTM, CHR, IOTX, LINK, AXS, LUNA, OMG, ALICE, MATIC, TLM, CHZ, ENJ, FIL, ALGO, EOS.

La liste est fixée avec ce que l'on savait à cette date. Celles qui se sont effondrées ou ont été retirées depuis (LUNA, FTM, OMG…) y restent jusqu'à leur dernier jour. Elle ne changera pas après le test.

LUNA s'est effondrée pendant la découverte : 8 purges entre le 9 et le 12 mai 2022, avec des mouvements géants. Elles restent dans la mesure. Le résultat du retour sans LUNA sera affiché à côté, pour information : il ne peut pas changer le verdict.

## 4. Les données

| Donnée | Source | Usage |
|---|---|---|
| Positions ouvertes, une photo toutes les 5 minutes | archive publique de Binance, contrats perpétuels | détecter la purge |
| Prix du contrat perpétuel, bougies de 5 minutes | même archive | détecter la purge |
| Prix au comptant, bougies de 5 minutes | même archive | mesurer les gains |
| Fonds QQQ et SPY en 5 minutes ; futures NQ, ES et bitcoin du CME à l'heure | fichiers déjà au laboratoire | questions 3 et 4, lecture seulement |

Les 95 fichiers sont copiés et figés : leur empreinte fait partie du sceau. Ils sont gratuits. Les prix restent privés ; seuls les programmes, les empreintes et des résultats agrégés sont publiés.

**Nombres connus d'avance.** Ils ne dépendent que du passé de chaque heure, jamais d'un prix d'après. Le jour du test, le programme les recompte avant de calculer le moindre gain. S'il en trouve d'autres, il s'arrête.

| Période | Purges | Heures de purge | Jours avec purge | Chocs ordinaires | Heures de choc ordinaire |
|---|---|---|---|---|---|
| Découverte, 1er février 2022 au 29 juin 2024 | 6 507 | 2 228 | 711 | 10 259 | 4 809 |
| Validation, 1er juillet 2024 au 26 décembre 2026 | 5 438 | 2 276 | 751 | 10 238 | 4 352 |

Pour le bitcoin seul, les données commencent en septembre 2020 : 720 purges, dont **377 jouables sur le micro** entre décembre 2020 et décembre 2026 (229 avant le 1er juillet 2024, 148 après).

**Ce que le contrôle des données a montré, sans calculer aucun gain :**

- **Les heures sont justes.** Chaque photo des positions contient aussi un prix. Je l'ai comparé à la bougie de la même minute, jour par jour, pour les trente cryptomonnaies : 50 816 jours sur 50 888 sont à l'heure. Les jours douteux sont presque tous ceux d'ALICE et de CHR, entre novembre 2025 et octobre 2026. Des utilisateurs avaient signalé un décalage de 5 minutes dans ces fichiers : il n'existe pas dans notre copie.
- Il manque de longues périodes à TLM (279 jours entre juin 2022 et mars 2023) et à LRC (205 jours entre mars et octobre 2026). Rien n'est rempli à la main.
- Le prix au comptant suit bien le vrai contrat bitcoin du CME : sur 13 524 heures communes, la corrélation est de 0,97, et elle tombe à zéro si l'on décale d'une heure.

## 5. Le signal : ce qu'est une purge

À chaque heure pleine H (heure UTC), pour chaque cryptomonnaie :

1. **Le mouvement** : variation du prix du contrat perpétuel sur l'heure écoulée. Il doit valoir au moins **2 écarts-types** des mouvements d'une heure des 30 derniers jours.
2. **Les positions** : variation du nombre de positions ouvertes sur la même heure. Elle doit être négative et parmi les **5 % les plus fortes baisses** des 90 derniers jours.

L'heure jugée n'entre jamais dans le calcul de ses propres seuils.

- **Purge** : les deux conditions sont vraies.
- **Choc ordinaire** : le même grand mouvement, mais sans aucune baisse des positions. Il sert de témoin.
- Entre les deux, l'heure est ignorée.

Une seule position à la fois par cryptomonnaie : une purge qui survient moins de 4 heures après la précédente n'est pas comptée. Un choc ordinaire n'est compté que si aucune purge et aucun choc ordinaire n'est en cours.

## 6. Entrée et sortie

- **Entrée à H + 10 minutes**, au prix au comptant. D'après un utilisateur qui l'a mesuré, la photo des positions est publiée 31 à 182 secondes après l'heure : à H + 10, tout le signal est connu.
- **Sortie 4 heures après l'entrée**, à H + 4 h 10.
- **Retour** : prendre le sens inverse du mouvement. **Continuation** : prendre le même sens.

Pas de stop, pas d'objectif, pas de filtre, pas de réglage. Si le prix d'entrée ou de sortie manque, la purge est écartée et comptée à part.

## 7. L'unité de mesure

Chaque gain est divisé par le **mouvement habituel de 4 heures** de la cryptomonnaie : l'écart-type de ses mouvements de 4 heures sur les 30 derniers jours, connu avant l'entrée. Un gain de +0,10 veut dire un dixième d'un mouvement habituel.

Pour le bitcoin, ce mouvement habituel vaut environ 100 points de base (1 %).

## 8. La mesure principale, et l'erreur qu'elle évite

**Une heure de purge compte une fois.** Si dix cryptomonnaies sont purgées à la même heure, leur moyenne compte pour une seule observation. Le gain moyen est le total de ces gains divisé par le nombre d'heures de purge.

J'avais d'abord prévu de faire la moyenne de chaque jour. En essayant le programme sur des prix inventés, j'ai trouvé que cette mesure est **faussée** : une purge peut en entraîner d'autres le même jour, et la moyenne du jour penche alors vers le retour, même quand il n'y a rien. Sur un modèle sans aucun effet, elle annonçait un t moyen de +2,05. La mesure retenue donne −0,04. Cette correction a été faite avant tout calcul sur de vrais prix.

L'incertitude est mesurée par jour, tous les gains d'un même jour ensemble, avec l'influence des jours voisins (t le plus prudent entre le t simple et celui de Newey-West, 5 retards). Intervalle à 95 % : blocs de 10 jours, 5 000 tirages.

## 9. Trois étapes séparées

1. **Découverte** (février 2022 - juin 2024). La règle est déjà figée : rien n'y est choisi ni ajusté. Le programme ne garde rien après le matin du 30 juin 2024 : ces quelques heures servent seulement à fermer les derniers trades du 29.
2. **Validation hors échantillon** (juillet 2024 - décembre 2026). Ouverte une seule fois, après la découverte. Le 30 juin 2024 sert de séparation : il n'est utilisé dans aucune des deux.
3. **Suivi prospectif**, à partir du 29 décembre 2026, sans argent, seulement pour un sens « à suivre » (section 17).

## 10. Commissions et slippage du micro bitcoin

| | Par contrat, aller-retour | En points de base |
|---|---|---|
| Commission (Topstep, page officielle) | 2,82 $ | 3,3 |
| Écart achat-vente et glissement, cas de base | 4,18 $ (8 pas de cotation) | 4,9 |
| **Total de base** | **7,00 $** | **8,2** |
| **Total très défavorable** (24 pas de cotation) | **15,00 $** | **17,6** |

L'écart achat-vente du micro bitcoin est une **hypothèse prudente, pas une mesure** : je n'ai trouvé aucune source gratuite qui le donne, et mon estimation à partir des barres d'une heure est trop imprécise pour servir. C'est pourquoi le gain doit rester positif dans le cas très défavorable.

Pour un contrat de 8 500 $ (0,1 bitcoin), ces 8,2 points de base valent environ 0,085 mouvement habituel par trade.

## 11. Le hasard et les témoins

- **Calendrier décalé** : les mêmes purges, mêmes sens et mêmes cryptomonnaies, déplacées de 7 jours, 8 jours, 9 jours… jusqu'à avoir essayé tous les décalages possibles, soit environ 900.
- **Chocs ordinaires** : si le prix fait la même chose après un grand mouvement sans purge, la purge n'apporte rien.
- **Variantes proches**, une seule chose changée à la fois : choc de 1,5 ou 3 écarts-types ; centile 2,5 ou 10 ; entrée 5 ou 20 minutes après l'heure ; durée de 1, 2 ou 8 heures ; sans bitcoin ni ether ; prix du contrat perpétuel. Elles montrent si le résultat tient à un détail. **Aucune ne peut remplacer la règle, même si elle fait mieux.**

## 12. Verdict et critères de rejet

Le programme rend un verdict pour chaque sens, sans intervention.

**Rejetée**, si l'une de ces conditions est vraie :

- sur la validation, le t avant frais est inférieur à **2** ;
- sur la découverte, même la borne haute de l'intervalle ne paie pas les frais du micro bitcoin, et la preuve 1 n'est pas réunie.

**Non tranchée**, si elle n'est pas rejetée mais qu'il manque une preuve ou une condition de solidité.

- Preuve 1 : t d'au moins **2,72** sur la validation seule.
- Preuve 2 : t d'au moins **2,72** sur la découverte, puis d'au moins **2** sur la validation.

Conditions de solidité, toutes exigées :

1. les purges font mieux que les chocs ordinaires, avec un t d'au moins 2 (découverte et validation réunies) ;
2. mieux que 95 % des calendriers décalés (validation) ;
3. gain positif sur la découverte ;
4. gain positif en 2024 (juillet à décembre), en 2025 et en 2026 ;
5. gain positif sans les 5 meilleurs jours (validation) ;
6. gain positif après les purges à la baisse **et** après les purges à la hausse (découverte et validation réunies) ;
7. gain positif en entrant 20 minutes après l'heure au lieu de 10 (validation).

**Réelle, mais pas prouvée exploitable**, si la preuve et les sept conditions sont là, mais que le micro bitcoin ne remplit pas les quatre conditions suivantes. Cela ne veut pas dire « trop petite » : avec 377 trades, une vraie rentabilité modeste peut rester invisible. **À suivre sans argent**, s'il les remplit toutes :

1. t **après frais** d'au moins **2** sur les 377 trades de 2020 à 2026 ;
2. gain après frais positif avant **et** après le 1er juillet 2024 ;
3. gain après frais positif avec 15 $ de frais par contrat ;
4. compte simulé, à 300 $ par trade : ROI positif et meilleur que 95 % des sens tirés au hasard, chez au moins une des deux offres sans date limite.

Aucun verdict ne peut être « validée » à ce stade.

**Le test lui-même est annulé** si : le nombre de purges diffère de la section 4 ; un fichier, un programme ou ce texte a changé depuis le sceau ; ou un second programme, écrit séparément à partir de ce seul texte, ne retrouve pas les mêmes gains purge par purge. Si une erreur est découverte après l'ouverture, une nouvelle version est créée, elle compte comme un nouvel essai, et les deux résultats sont conservés.

**Pas de nouvel essai sur ces dates.** Un résultat négatif ne sera pas rejoué avec un autre réglage. La question ne pourra revenir qu'avec des jours nouveaux ou un mécanisme différent.

## 13. Sélection et essais multiples

- Le programme a un budget d'erreur total de 5 % pour toutes ses hypothèses. Le seuil monte à chaque essai et ne redescend jamais. Il était de 2,5 pour les essais 1 et 2. L'essai numéro k reçoit 5 % / (k × (k + 1)). Les deux sens de ce test se partagent à égalité la part des essais 3 et 4 : (5 % / 12 + 5 % / 20) / 2 = 0,33 % chacun, d'un seul côté, soit un seuil commun de **2,72**.
- Le projet compte 455 expériences passées. Aucune n'a mené au choix de cette règle (section 18). Le rapport dira quand même si le t atteint aussi **3,70**, le seuil le plus sévère du projet, qui corrige en plus toutes ces expériences. Il ne décide pas du verdict. Mais sans lui, je n'emploierai pas le mot « prometteuse ».
- Un seul réglage est testé. Il vient de la fiche écrite avant le premier test, étendue à trente cryptomonnaies et mesurée sur une heure au lieu de quatre, parce que la plus grande part des ventes forcées tient en moins d'une heure. **J'ai compté le nombre de purges pour plusieurs réglages avant de choisir, sans jamais regarder ce que faisait le prix ensuite.**

**Chances du test**, simulées sur 4 000 histoires par ligne. La taille du bruit vient des prix d'octobre 2020 à novembre 2021, que la mesure principale n'utilise pas. Je n'y ai lu que des dispersions, jamais un gain moyen, et les « purges » y sont tirées au sort. L'effet est donné en part du mouvement habituel ; pour le bitcoin, 0,10 vaut environ 10 points de base :

| Si, en réalité, l'effet avant frais vaut… | Rejetée | Non tranchée | Réelle, pas prouvée exploitable | À suivre |
|---|---|---|---|---|
| rien du tout | 98,7 % | 1,2 % | 0,1 % | 0 % |
| 0,10, à peine les frais | 18 % | 16 % | 63 % | 3 % |
| 0,15 | 1 % | 3 % | 84 % | 12 % |
| 0,20 (Sharpe net 0,6 sur le micro) | 0 % | 0 % | 67 % | 33 % |
| 0,27 (Sharpe net 1,0) | 0 % | 0 % | 31 % | 69 % |
| 0,35 (Sharpe net 1,45) | 0 % | 0 % | 6 % | 94 % |
| 0,27, mais les chocs ordinaires en font déjà 80 % | 0 % | 57 % | 13 % | 29 % |

Ce tableau suppose le même effet pour les trente cryptomonnaies et, sauf à la dernière ligne, aucun effet après un choc ordinaire. Dans ce cadre, **s'il n'y a rien, le test le dira ; s'il y a un effet utile propre aux purges, il verra presque à coup sûr le mécanisme.** Deux doutes restent : le micro bitcoin, qui n'a que 377 trades, et le cas où n'importe quel grand mouvement fait déjà presque la même chose.

## 14. Régimes de marché

Le gain est détaillé selon des situations toutes connues à l'heure de décision : bitcoin agité ou calme, bitcoin en hausse ou en baisse sur 60 jours, purge à la baisse ou à la hausse, semaine ou week-end, séance américaine ou non, purge générale (5 cryptomonnaies ou plus) ou isolée, année. Le phénomène sera dit « stable » seulement si le gain garde le même signe dans toutes les situations qui comptent plus de 30 jours.

## 15. Transposition à ES/MES et NQ/MNQ

Seules les purges du bitcoin sont lues, dans les deux sens, frais compris (0,5 point de base sur MNQ, 1,15 sur MES) :

1. sur les fonds QQQ et SPY de novembre 2020 à octobre 2026, pour les purges décidées entre 10 h et 14 h (New York), 188 cas ;
2. sur les futures NQ et ES à l'heure, de mai 2024 à octobre 2026, à toute heure de séance, 148 cas.

Ces dates du Nasdaq et du S&P ont déjà servi à des centaines d'essais. Cette partie est donc descriptive : elle ne peut rien autoriser. Une lecture dont le t net atteint 3 serait seulement signalée, et demanderait un nouveau protocole sur des jours futurs. **J'en attends peu** : les études trouvées disent que l'information va plutôt des actions vers les cryptomonnaies.

## 16. Challenge 50K, payout et ROI

Un compte de prop firm ne peut pas jouer trente cryptomonnaies. Il ne peut jouer que le **micro bitcoin**, et seulement :

- pour une décision entre 18 h et 11 h (New York), donc une sortie à 15 h 10 au plus tard ;
- pendant une séance complète, jamais le week-end ni un jour férié.

Cela laisse **environ 63 trades par an**, soit un peu plus d'un par semaine en moyenne. Mais ils arrivent par paquets : en six ans, l'attente entre deux séances jouées a dépassé 14 jours 28 fois, et 30 jours 4 fois, avec un maximum de 41 jours. **Une firme qui ferme les comptes inactifs poserait donc un problème**, à vérifier avant tout achat.

- Taille fixée d'avance : 300 $ de mouvement habituel par trade, soit 3 à 4 micro-contrats. Une taille de 600 $ est montrée à côté, pour information.
- Offres simulées : **Topstep 50K** et **Phidias Fundamental 50K** (sans date limite), et **Bulenox 50K option 2** (30 jours). Ce sont les seules offres étudiées où j'ai trouvé une trace officielle du micro bitcoin. Aucune date limite n'a été trouvée pour les deux premières, mais aucune page ne le confirme non plus. Phidias interdit le robot entièrement automatique et la nuit sur ce compte : il faudra lui demander si une entrée à 18 h 10, fermée avant la fin de la même séance, est permise.
- La perte maximale s'applique à chaque tentative, avec le pire niveau atteint pendant le trade, toutes les 5 minutes.
- Trois lectures : une tentative lancée à chaque séance réelle ; des tentatives à la suite sans chevauchement ; 20 000 années fabriquées en collant des blocs de 10 séances réelles.
- ROI = (payouts nets − coûts totaux) / coûts totaux.
- Référence : 500 tirages avec les mêmes trades, mais achat ou vente à pile ou face.

**Ce qu'il faudrait pour ne pas perdre d'argent**, calculé avec le vrai calendrier des purges et des gains inventés, à 300 $ par trade :

| Offre | Effet avant frais nécessaire | Réussite par tentative sans aucun effet | Réussite par tentative si l'effet vaut 25 points de base |
|---|---|---|---|
| Topstep 50K | environ 21 points de base | 12 % | 40 % |
| Phidias Fundamental 50K | environ 28 points de base | 7 % | 37 % |
| Bulenox 50K option 2 | jamais atteint : même à 50 points de base, le ROI reste négatif | moins de 1 % | 1 % |

Même avec un vrai effet de 25 points de base, le gain simulé resterait modeste : chez Topstep, environ 180 $ par an et par compte à 300 $ par trade, et 1 300 $ à 600 $. Sans aucun effet, on perd environ 560 $ par an à 300 $ par trade.

Avec un trade par semaine, une limite de 30 jours rend la réussite presque impossible. **Cette piste n'est donc pas faite pour Bulenox.**

Tout y est **simulé**. Un challenge réussi en simulation n'est pas un compte financé, et un payout simulé n'est pas un payout encaissé.

## 17. Suivi prospectif

Pour un sens « à suivre » seulement, sur des jours postérieurs au 28 décembre 2026, avec la même règle et sans argent :

- à **183 jours** (fin juin 2027) : « solide » si le t atteint 2,37 ; abandon si le gain est négatif ; sinon on continue ;
- à **365 jours** (fin décembre 2027), dernier jugement : « solide » si le t atteint 2 ; sinon rejetée.

Le t est celui de la mesure principale, sur les cryptomonnaies de la liste encore cotées. Pour le mot « solide », le micro bitcoin doit aussi avoir un gain net positif sur la période. Aucune lecture entre les deux dates.

## 18. Ce qui a déjà été essayé de proche

- **Huit idées du registre touchent au bitcoin ou à l'ether** : week-end du bitcoin puis Nasdaq, scalping à 1 et à 5 minutes, cassure de 30 minutes, moyennes 20/50, élan de quatre semaines, effets publiés sur fonds et cryptos, machine auto-évolutive. Toutes partent du **prix seul**.
- **Positions** : le registre contient une lecture hebdomadaire des positions des gros opérateurs (COT) sur le Nasdaq, et des essais sur le gamma des options. Autre marché, autre mécanisme.
- Aucune expérience du projet n'a utilisé les positions ouvertes heure par heure, ni des fermetures forcées.

Ce qui est nouveau ici : l'information (les positions), le mécanisme (des ordres forcés) et le marché de mesure (trente cryptomonnaies).

## 19. Ce que ce test ne pourra pas dire

- **Une baisse des positions est un indice de fermetures forcées, pas une preuve.** Des gens ferment aussi leur position d'eux-mêmes. Le détail des fermetures forcées n'est plus publié en entier : je ne peux pas les séparer.
- **Aucune étude trouvée ne mesure exactement cela.** Le meilleur indice en faveur du retour porte sur l'ether et une autre plateforme, avec vingt cas seulement. Je n'en ai lu que des extraits. Rien ne démontre la continuation, rien ne l'exclut.
- Mon avis avant le test : environ **1 chance sur 10** que le mécanisme soit réel et prouvé, et **1 chance sur 20** qu'il soit exploitable sur le micro bitcoin.
- Les gains sont mesurés au comptant, pas sur le vrai carnet d'ordres du CME. Après une purge, l'écart achat-vente réel peut être plus large que prévu.
- Le micro bitcoin existe depuis mai 2021. Les trades de décembre 2020 à avril 2021 sont donc théoriques.
- Une réponse positive sur trente cryptomonnaies ne garantit rien sur le bitcoin seul : 6 heures de purge sur 10 ne concernent qu'une seule cryptomonnaie, souvent petite.
- L'inverse est vrai aussi. Le bitcoin ne pèse que 7 % de la mesure en découverte et 5 % en validation. Un effet qui n'existerait que sur le bitcoin serait donc rejeté. Je n'ouvre pas de chemin à part pour lui : ce serait un essai de plus, avec trop peu de cas.
- Une réussite sur l'historique n'est pas une garantie.

## 20. Ce que chaque issue nous apprendrait

| Issue | Ce qu'on saurait | Suite |
|---|---|---|
| Les deux sens rejetés | en moyenne sur ces trente cryptomonnaies, le prix ne va nulle part de façon utile après une purge ; un effet commun plus grand que les frais est très improbable ; le bitcoin seul n'est pas tranché | on ferme « purge puis 4 heures » et on passe à une autre famille |
| Non tranchée | il y a un signe, mais trop fragile, ou le même après un simple grand mouvement | aucun nouvel essai sur ces dates ; la question attend des jours nouveaux |
| Réelle, pas prouvée exploitable | les ordres forcés laissent une trace, mais elle est trop petite pour le micro bitcoin, ou ses 377 trades ne suffisent pas à le montrer | on garde la brique ; on compte les nouveaux trades sans argent et on cherche des ordres forcés sur un marché moins cher |
| À suivre | la première piste du projet avec une preuve hors échantillon et un contrat jouable | suivi sans argent, puis seulement une décision |

## 21. Ce qui change par rapport à la fiche approuvée dans le programme

1. Les deux sens sont testés à égalité. La fiche ne prévoyait que le retour.
2. Trente cryptomonnaies au lieu d'une, pour avoir assez de cas. Le bitcoin seul n'aurait pas permis de conclure.
3. La purge est mesurée sur une heure, au lieu de quatre.
4. Un groupe témoin est ajouté : les chocs ordinaires.
5. Les frais du micro bitcoin passent de 6 $ à 7 $, avec un cas très défavorable à 15 $.
6. Phidias est ajouté aux offres simulées.

## 22. Ce que vous recevrez après le test

Pour chaque sens : nombre de trades, facteur de profit, Sharpe, espérance par trade, plus forte baisse, taux de réussite, challenges réussis et échoués, pourcentage de réussite, résultats hors échantillon, solidité aux frais, comparaison au hasard. Et : taille de l'effet, intervalle, régimes, ES/NQ, payout et ROI simulés, verdict. Les résultats négatifs seront remis de la même façon et gardés au registre.

## Annexe : formules exactes

Toutes les valeurs chiffrées sont dans `parametres.json`, scellé avec ce texte. Les heures sont en UTC sauf mention contraire. Tous les mouvements sont des logarithmes de rapports.

- **Lecture des positions** : colonne `sum_open_interest`, en unités de la cryptomonnaie, à l'heure `create_time`. Lignes identiques (même heure, mêmes positions, même valeur) : une seule gardée. Lignes de même heure qui se contredisent : toutes retirées. Heure qui n'est pas un multiple de 5 minutes : ligne retirée. Valeur vide, nulle ou négative : retirée. Ces règles s'appliquent dans cet ordre.
- **Lecture des prix** : bougies de 5 minutes repérées par leur heure de début (millisecondes, ou microsecondes dans les fichiers récents) ; colonnes ouverture, haut, bas, clôture. Le « prix à l'heure H » est la clôture de la bougie qui commence à H − 5 minutes. Deux bougies de même heure : la première est gardée, les fichiers étant lus dans l'ordre de leur nom, puis ligne par ligne. Le contrat 1000SHIB (1 000 jetons) est mesuré au comptant sur SHIB.
- **Grille** : toutes les heures pleines entre la première et la dernière photo de positions de la cryptomonnaie. Une heure sans valeur reste vide et compte dans les fenêtres.
- **Mouvement** r(H) = ln(prix à H / prix à H − 1 h), contrat perpétuel. **Positions** q(H) = ln(positions à H / positions à H − 1 h).
- **Écart-type** s(H) : écart-type (diviseur n − 1) des r de H − 720 h à H − 1 h, 480 valeurs au moins. **Centile** c(H) : centile 5 (interpolation linéaire) des q de H − 2 160 h à H − 1 h, 1 440 valeurs au moins. Si r, q, s ou c manque, l'heure est ignorée.
- **Choc** : |r| ≥ 2 s, avec s > 0. **Purge** : choc, q ≤ c et q < 0. **Choc ordinaire** : choc et q ≥ 0.
- **Verrou** : une purge est retenue si la dernière purge retenue de la même cryptomonnaie date d'au moins 4 heures. Un choc ordinaire est retenu si la dernière purge retenue et le dernier choc ordinaire retenu datent chacun d'au moins 4 heures. Le verrou court sur toute l'histoire de la cryptomonnaie, sans remise à zéro entre les périodes. Il est posé avant de savoir si le gain pourra être calculé : une purge écartée faute de prix bloque quand même les suivantes.
- **Mouvement habituel** v(H) : écart-type (diviseur n − 1) des mouvements de 4 heures du prix au comptant, ln(prix à h / prix à h − 4 h), pour h de H − 720 h à H − 1 h, 480 valeurs au moins.
- **Gain du retour** y = − signe(r(H)) × ln(ouverture de la bougie au comptant qui commence à H + 4 h 10 / ouverture de celle qui commence à H + 10 min) / v(H). Continuation : − y. Si une de ces trois valeurs manque, la purge ou le choc est écarté. Il l'est aussi si H + 4 h dépasse la dernière heure de la grille : la cryptomonnaie est alors en cours de retrait. C'est le cas de deux purges de la validation (FTM le 6 janvier 2025 et EOS le 21 mai 2025, à 9 h) : elles sont dans les nombres de la section 4, mais n'auront pas de gain.
- **Une heure de purge** : x(H) = moyenne des y des cryptomonnaies dont la purge est retenue à H. La période et le jour d'une purge sont ceux de H, en UTC.
- **Par jour** d de la période, tous les jours du calendrier compris : S(d) = somme des x(H), N(d) = nombre d'heures de purge. **Gain moyen** m = ΣS / ΣN.
- **t simple** : e(d) = (S(d) − m N(d)) / ΣN × racine(G / (G − 1)), où G est le nombre de jours avec au moins une purge ; t = m / racine(Σe²). **t de Newey-West** : la même chose avec Σe² + 2 × Σ de k = 1 à 5 de (1 − k/6) × Σ e(d) e(d − k). **t retenu** : le plus proche de zero des deux.
- **Purges contre chocs ordinaires** : D = m des purges − m des chocs ordinaires. f(d) = (S − m N)/ΣN pour les purges, moins la même expression pour les chocs ordinaires. t = D / racine de la plus grande des deux variances (simple, Newey-West) de f, sans le facteur G / (G − 1). Les jours vont du 1er février 2022 au 26 décembre 2026 ; les purges et les chocs du 30 juin 2024 ne sont pas comptés.
- **Intervalle** : quantiles 2,5 % et 97,5 % de ΣS / ΣN sur des blocs circulaires de 10 jours consécutifs.
- **Calendrier décalé** de k jours, pour k de 7 au nombre de jours de la période moins 7 : chaque purge garde sa cryptomonnaie, son sens et son heure du jour, et avance de k jours, en boucle dans la période ; le gain est recalculé à la nouvelle date avec le mouvement habituel de cette date. Part du hasard = (1 + nombre de décalages dont le t est au moins aussi grand) / (1 + nombre de décalages).
- **Séance du micro bitcoin** : à partir de H en heure de New York, date de H + 6 heures. La purge est jouable si l'heure de New York est 18 h ou plus, ou 11 h ou moins, et si cette date est une séance complète du CME. Une séance complète est un jour de semaine qui n'est ni férié (jour de l'an, Martin Luther King, Presidents' Day, vendredi saint, Memorial Day, 19 juin à partir de 2022, 4 juillet, Labor Day, Thanksgiving, Noël ; une date fixe qui tombe un samedi est observée le vendredi, un dimanche le lundi) ni une demi-séance (3 juillet, lendemain de Thanksgiving, 24 décembre). Cette règle simple écarte le 31 décembre 2021, où le marché était ouvert : aucune purge du bitcoin n'y tombe.
- **Gain net du micro bitcoin** = gain − frais, avec frais = 7 $ / 8 500 $ / v(H). Cas très défavorable : 15 $. Le t est calculé comme ci-dessus, avec les séances complètes à la place des jours, pour H du 1er décembre 2020 au 26 décembre 2026 (UTC).
- **Compte** : nombre de contrats = 300 $ / (v(H) × 8 500 $), arrondi à l'entier, 1 au minimum. Pire niveau du trade : plus bas (achat) ou plus haut (vente) des bougies au comptant, de l'entrée à la dernière bougie avant la sortie, frais déduits dès l'entrée.
- **Indices** : fonds QQQ et SPY, ouverture des bougies de 5 minutes, entrée à H + 10 min, sortie 4 heures après ou à 15 h 55 au plus tard. Futures : ouverture de la barre d'une heure de H + 1 h, sortie à l'ouverture de celle de H + 5 h, dans la même séance.
