# Premier test du laboratoire (LAB-01) : nuit contre jour sur sept matières premières

Règle définitive, version 5 de la fiche. Écrite avant tout calcul de résultat. Aucun seuil de t n'y est inférieur à 2. Aucun argent réel, aucun ordre, aucun achat de données. Les configurations gelées de FLUXES ne sont ni lues ni modifiées.

## 1. La question et les hypothèses exactes

Chaque soir, les matières premières bougent pendant que l'Amérique dort. Quand la séance américaine s'ouvre, que deviennent ces mouvements ?

- **Hypothèse R, le retour.** Entre 9 h et 15 h (New York), les marchés qui ont le plus baissé pendant la nuit font mieux que ceux qui ont le plus monté. Mécanisme : la nuit, peu de monde échange, un ordre pressé déplace trop le prix, et ce déplacement se corrige quand les échanges reviennent.
- **Hypothèse C, la continuation.** C'est l'inverse : les marchés qui ont le plus monté la nuit font mieux. Mécanisme : la nuit apporte de vraies nouvelles, que la séance américaine finit d'intégrer.
- **Hypothèse nulle.** Le classement de la nuit ne dit rien du jour.

R et C sont testées séparément, avec les mêmes données, les mêmes frais et les mêmes seuils. Avant frais, l'une gagne exactement ce que l'autre perd. Aucune n'est privilégiée. Ce sont les essais n° 1 et n° 2 du programme, et ils comptent tous les deux.

## 2. Les sept matières premières

Pétrole (CL), essence (RB), fioul (HO), or (GC), argent (SI), cuivre (HG), platine (PL). Le gaz naturel est exclu : ses frais mangeraient l'effet. La liste ne changera pas après le test.

## 3. Les horaires (heure de New York, été comme hiver)

| Moment | Heure | Prix utilisé |
|---|---|---|
| Début de la nuit | 18 h la veille (dimanche soir pour le lundi) | ouverture de la barre de 18 h |
| Fin de la nuit | 8 h | clôture de la barre de 7 h |
| Pause | 8 h à 9 h | rien : c'est l'heure des chiffres américains de 8 h 30, et le signal ne partage aucun prix avec l'entrée |
| Entrée | 9 h | ouverture de la barre de 9 h |
| Sortie | 15 h | clôture de la barre de 14 h |

Rien n'est gardé après 15 h.

## 4. Les données

| Étape | Données | Période | Séances jouables |
|---|---|---|---|
| Découverte | cotations d'or, d'argent et de pétrole, barres de 5 minutes (HistData) | 2 janvier 2012 au 30 novembre 2023 | 2 786 |
| Contre-épreuve | fonds cotés d'or, d'argent, de pétrole et de platine (GLD, SLV, USO, PPLT), barres de 5 minutes | 4 janvier 2016 au 29 mai 2024 | 2 052 |
| Validation | les sept vrais futures, barres d'une heure (Yahoo) | 30 mai 2024 au 21 octobre 2026 | 451 (89 en 2024, 202 en 2025, 160 en 2026) |
| Version compte | pétrole, or et cuivre seulement, mêmes fichiers | 30 mai 2024 au 21 octobre 2026 | 514 |

Ces nombres sont connus d'avance : ils ne dépendent que de la présence des prix et du nettoyage de la section 5. Le jour du test, le programme les recompte avant de calculer le moindre gain. S'il en trouve d'autres, il s'arrête et on cherche pourquoi.

Du 22 octobre au 28 décembre 2026, aucun prix de matière première n'a été téléchargé. Cette période reste une zone tampon : elle ne sert ni à choisir ni à juger.

**Ce que le contrôle des données a montré, sans calculer aucun résultat de la règle :**

- Les heures sont justes : comparées aux vrais contrats d'or et de pétrole, les barres ont les mêmes prix aux mêmes heures.
- Le fichier des futures **mélange deux échéances** autour des changements de contrat, parfois dans la même journée. Laissé tel quel, ce défaut fabrique un faux retour à la moyenne : sur des prix inventés sans aucun effet, il produit un t de 3,6. Le nettoyage de la section 5 le ramène à 0,2.
- Loin des changements de contrat, le détecteur a été éprouvé à part, avec des mélanges inventés. Il retrouve presque tous ceux qui dépassent son seuil (il en reste 3 sur 2 627). Il ne voit pas les plus petits.
- De petits mélanges de ce genre restent dans l'essence et le fioul. Au niveau mesuré, ils donnent au retour un faux avantage d'environ 0,05 de t, et de 0,25 au pire. Une lecture sans essence ni fioul sera donc montrée.
- L'ouverture du dimanche soir est mal cotée dans environ 5 à 6 % des séances. Cela brouille un peu le signal du lundi, sans créer de lien avec la journée.

Les prix restent privés : seuls les programmes, les empreintes et des résultats agrégés sont publiés.

## 5. Contrats et échéances : les séances écartées

Une séance n'est retenue pour un marché que si toutes ces conditions sont remplies :

1. C'est un jour ouvré complet : ni jour férié, ni demi-séance (liste en annexe).
2. Les quatre prix existent, avec au moins 12 des 14 barres de nuit et les 6 barres de 9 h à 15 h.
3. Elle est loin d'un changement d'échéance : on écarte de 3 jours ouvrés avant à 1 jour ouvré après la date pivot.
4. Aucun mélange d'échéances n'est détecté ce jour-là, ni depuis la séance complète d'avant, ni jusqu'à la séance complète d'après.

| Marché | Date pivot |
|---|---|
| CL | 3 jours ouvrés avant le 25 du mois (4 si le 25 est fermé) |
| RB, HO | dernier jour ouvré du mois |
| GC | dernier jour ouvré du mois qui précède février, avril, juin, août, octobre, décembre |
| SI, HG | dernier jour ouvré du mois qui précède mars, mai, juillet, septembre, décembre |
| PL | dernier jour ouvré du mois qui précède janvier, avril, juillet, octobre |

**Ce que cette règle 4 a d'imparfait.** Elle regarde aussi ce qui se passe après 9 h et le lendemain. C'est un défaut du fichier, pas du marché : en direct, on joue un seul contrat et ce mélange n'existe pas. Mais pour qu'aucun regard vers le futur ne puisse aider le résultat, le test est refait en n'écartant que ce qui est connu à 9 h. Le gain net doit rester positif (condition 8 de la section 11).

Il reste 451 séances jouables, sur les 596 annoncées dans le rapport du laboratoire (454 dans la version « connue à 9 h »).

## 6. La normalisation par la volatilité

- Le mouvement de nuit de chaque marché est divisé par son écart-type habituel : celui de ses 60 dernières séances retenues, sans compter la séance jugée (30 au minimum pour commencer).
- La taille de chaque position est aussi réglée sur la volatilité : même risque pour chaque marché, calculé de la même façon sur les mouvements de 9 h à 15 h.
- Un gain se lit donc en « parts de risque » : +0,10 veut dire un dixième du mouvement habituel d'une journée, par position.

## 7. Entrée et sortie

Chaque séance où au moins 4 des 7 marchés sont utilisables :

1. À 8 h, classer les marchés du plus baissé au plus monté, en mouvement normalisé.
2. **Retour** : à 9 h, acheter les 2 plus baissés et vendre les 2 plus montés. **Continuation** : exactement l'inverse.
3. À 15 h, tout fermer.

Pas de stop, pas d'objectif, pas de filtre, pas de réglage. Le résultat de la séance est la moyenne des 4 positions, à risque égal, frais déduits.

Avec trois marchés (découverte, version compte) ou quatre (fonds), c'est 1 achat contre 1 vente. Il faut les 3 marchés en découverte, au moins 3 fonds, au moins 2 micros.

Les fonds ne cotent pas avant 9 h 30. Leur règle est donc voisine, pas identique : nuit = de la clôture de la veille à 9 h 30, entrée à 9 h 35, sortie à 15 h. Ils ne servent qu'à vérifier le signe, avant frais.

## 8. Commissions et slippage

Un aller-retour coûte deux commissions, plus l'écart achat-vente et le glissement. Cette seconde partie est la plus grande de deux valeurs : 2 crans, ou une part de la volatilité du jour.

| Contrat | Commission par ordre | Part de volatilité | Frais médians d'un aller-retour |
|---|---|---|---|
| MCL (pétrole) | 1,00 $ | 1,1 % | 4 $ |
| RB (essence) | 2,50 $ | 2,2 % | 29 $ |
| HO (fioul) | 2,50 $ | 2,4 % | 34 $ |
| MGC (or) | 1,00 $ | 1,0 % | 4 $ |
| SIL (argent) | 1,00 $ | 2,0 % | 12 $ |
| MHG (cuivre) | 1,00 $ | 2,4 % | 6 $ |
| PL (platine) | 2,50 $ | 6,3 % | 72 $ |

Ces parts sont **estimées** à partir des barres de prix (méthode publiée d'Ardia, Guidotti et Kroencke, 2024), pas lues dans un carnet d'ordres. Elles sont peu précises pour l'essence, le fioul et le platine. C'est pourquoi le test est refait avec un écart et un glissement doublés.

Pour la découverte, on applique au passé les frais d'aujourd'hui : 5,1 points de base sur le pétrole, 1,4 sur l'or, 3,8 sur l'argent.

## 9. Trois étapes séparées

1. **Découverte** (2012-2023). La règle est déjà figée : rien n'y est choisi ni ajusté. Elle mesure l'effet sur une longue période et peut écarter un sens.
2. **Validation hors échantillon** (mai 2024 - octobre 2026). Ouverte une seule fois, après la découverte.
3. **Suivi prospectif**, à partir du 29 décembre 2026, sans argent, seulement pour un sens « à suivre » (section 16).

## 10. Les mesures

- Gain moyen par séance, avant et après frais, avec son intervalle à 95 % (blocs de 10 séances, 5 000 tirages).
- t : le plus prudent entre le t simple et celui de Newey-West (5 retards).
- **Référence au hasard** : 2 000 tirages où les mouvements de nuit sont redistribués au hasard entre les marchés de la même séance. Mêmes jours, mêmes frais, mêmes tailles.
- **Placebo** : le classement de la nuit d'avant, qui ne devrait rien prévoir.
- **Pondération de l'étude d'origine** et montants égaux : mesures secondaires, pour comparer.
- **Variantes proches** : fin de nuit à 7 h, sans pause (fin de nuit à 9 h, entrée à 9 h), entrée à 10 h, sortie à 14 h, volatilité sur 20 ou 120 séances, 1 contre 1, 3 contre 3, sans essence ni fioul. Elles montrent si le résultat tient à un détail. Aucune ne peut remplacer la règle, même si elle fait mieux. La variante sans pause est à lire avec méfiance : le signal et l'entrée y sont presque au même prix, ce qui peut fabriquer un faux retour.

## 11. Verdict et critères d'invalidation

Le programme rend un verdict pour chaque sens, sans intervention.

**Rejetée**, si l'une de ces conditions est vraie :

- sur les sept futures, le t avant frais est inférieur à 2 ;
- sur 2012-2023, même la borne haute de l'intervalle du gain avant frais ne paie pas les frais, et la preuve 1 n'est pas réunie.

« Rejetée » veut dire : pas assez de preuves pour continuer. Cela ne veut pas dire qu'un effet est impossible.

**À suivre sans argent**, si aucune condition de rejet n'est vraie, si l'une des deux preuves est là, et si les huit conditions de solidité sont toutes remplies.

- Preuve 1 : t net d'au moins 2,5 sur la validation seule.
- Preuve 2 : t net d'au moins 2,5 sur la découverte, puis d'au moins 2 sur la validation.

Conditions de solidité, sur la validation sauf mention contraire :

1. mieux que 95 % des tirages au hasard ;
2. gain net positif en 2024, en 2025 et en 2026 ;
3. gain avant frais positif sur les cotations de 2012 à 2023 ;
4. gain avant frais positif sur les fonds de 2016 à mai 2024 ;
5. gain net positif avec les trois micros seuls ;
6. gain net positif avec un écart et un glissement doublés ;
7. gain net positif sans les 5 meilleures séances ;
8. gain net positif en n'écartant que les séances dont le défaut est connu à 9 h.

La condition 5 est une exigence de compte, pas une preuve : un effet porté seulement par l'essence, le fioul ou le platine serait écarté, car un compte de 50 000 $ ne peut pas le jouer. Les conditions 3 et 4 demandent que l'effet ait déjà existé avant 2024 : un effet tout récent ne peut pas être « à suivre ».

**Non tranchée**, dans tous les autres cas. Pas de nouvel essai sur ces dates : la question ne pourra revenir qu'avec des données nouvelles.

Aucun verdict ne peut être « validée » à ce stade. Le mot n'est possible qu'après le suivi prospectif.

**Le test lui-même est annulé** si : le nombre de séances diffère de la section 4 ; un fichier, un programme ou ce texte a changé depuis le sceau ; ou un second programme, écrit séparément à partir de ce seul texte, ne retrouve pas les mêmes gains séance par séance. Si une erreur est découverte après l'ouverture, une nouvelle version est créée, elle compte comme un nouvel essai, et les deux résultats sont conservés.

## 12. Sélection et essais multiples

- Chaque hypothèse du programme consomme une part d'un budget d'erreur total de 5 %. Le seuil monte à chaque essai et ne redescend jamais. Pour les essais 1 et 2, il est de 2,5. La preuve 2 fait exception : 2,5 est exigé sur la découverte, puis 2 sur la validation. Sans aucun effet, elle ne passe presque jamais. Son point faible : un effet qui a existé avant 2024 puis disparu la passerait encore, au plus, environ 2 fois sur 100.
- Le projet compte 453 expériences passées. Aucune n'a mené au choix de cette règle. Les plus proches sont rappelées en section 17.
- Un seul réglage est testé. Les variantes, les régimes et les indices sont descriptifs : ils ne peuvent rien valider.

**Chances du test**, calculées sur 2 500 histoires inventées par ligne, avec le vrai calendrier, les vrais frais et les vraies corrélations. L'effet est mesuré comme dans l'étude d'origine, avant frais :

| Si, en réalité… | Rejetée | Non tranchée | À suivre |
|---|---|---|---|
| il n'y a aucun effet | 99 % | 1 % | 0 cas sur 2 500 |
| l'effet paie tout juste les frais (11 points de base par jour) | 69 % | 31 % | 0,6 % |
| l'effet a la taille moyenne de l'étude (17 points de base) | 34 % | 60 % | 6 % |
| l'effet a la taille de sa meilleure période, 2007-2014 (29 points de base) | 2 % | 35 % | 63 % |

Ce test sait donc écarter une absence d'effet et reconnaître un effet fort. Il manquera le plus souvent un effet moyen ou faible. Même avec 29 points, la version à trois micros n'aurait qu'un Sharpe net d'environ 1,2, contre 2,0 pour les sept marchés.

Exiger un t d'au moins 2 partout a un prix, et il est modéré. Avec 29 points, la chance d'être retenu passe de 69 % à 63 %. Avec 17 points, la chance d'être rejeté passe de 7 % à 34 %.

## 13. Régimes de marché

Le gain est détaillé selon quatre situations connues avant 9 h : volatilité haute ou basse (indices OVX et GVZ de la veille contre leur médiane d'un an), matières premières en hausse ou en baisse (60 séances), grand ou petit écart entre marchés la nuit, année. Le phénomène sera dit « stable » seulement si le gain avant frais garde le même signe dans toutes ces situations. Le gain est aussi donné marché par marché.

## 14. Transposition à ES/MES et NQ/MNQ

Trois lectures, dans les deux sens, de 2012 à 2026, frais des micros compris (4,50 $ sur MES, 3,00 $ sur MNQ) :

1. la même règle entre les deux indices : le plus baissé la nuit contre l'autre ;
2. la nuit de l'indice lui-même ;
3. la nuit moyenne des matières premières, appliquée à l'indice.

Ces dates du Nasdaq et du S&P ont déjà servi à des centaines d'essais. Cette partie est donc descriptive : elle ne peut rien autoriser. Une lecture dont le t net atteint 3 serait seulement signalée, et demanderait un nouveau protocole sur des jours futurs.

## 15. Challenge, payout et ROI

L'essence, le fioul et le platine n'ont pas de micro : un seul contrat bouge de plus de 1 000 $ entre 9 h et 15 h. Le micro de l'argent (SIL) bouge d'environ 490 $, plus que les 300 $ visés ci-dessous. Un compte de 50 000 $ ne peut donc jouer que **MCL, MGC et MHG**, 1 achat contre 1 vente.

- Taille fixée d'avance : chaque position vise 300 $ de mouvement habituel (1 à 4 micros). Une taille moitié, 150 $, est montrée à côté.
- Offres simulées : Bulenox 50K option 2 et Lucid Flex 50K, avec leurs règles relevées pour le laboratoire.
- La perte maximale s'applique à chaque tentative, avec le pire niveau atteint dans la journée, heure par heure, et non le seul résultat du soir.
- Trois lectures : une tentative lancée à chaque séance réelle ; des tentatives à la suite sans chevauchement ; 20 000 années fabriquées en collant des blocs de 10 séances réelles.
- ROI = (payouts nets − coûts totaux) / coûts totaux.
- Référence : 500 tirages où les marchés sont choisis au hasard, avec les mêmes règles de challenge.

Tout y est **simulé**. Un challenge réussi en simulation n'est pas un compte financé, et un payout simulé n'est pas un payout encaissé.

## 16. Suivi prospectif

Pour un sens « à suivre » seulement, sur des séances postérieures au 28 décembre 2026, avec la même règle et sans argent :

- à 125 séances jouées : « solide » si le t net atteint 2,37 ; abandon si le gain net est négatif ; sinon on continue ;
- à 250 séances jouées, dernier jugement : « solide » si le t net atteint 2 ; sinon rejetée.

Le t est celui du panier des sept marchés. Pour le mot « solide », la version à trois micros doit aussi avoir un gain net positif. Aucune lecture entre les deux dates. Sans aucun effet, le suivi se trompe environ 3 fois sur 100 (2,7 % sur des nombres inventés). Si le vrai Sharpe net est de 2, il le reconnaît environ 1 fois sur 2.

## 17. Ce qui a déjà été essayé de proche

- **Machine 5, « d'une session à la suivante »** (registre COO-10-D6, cotations 2012-2022) : chaque marché seul, sens de la session de Londres rejoué ou contré pendant celle de New York. Rien après frais sur l'or (t −1,21 en continuation, −2,21 en retour) ni sur le pétrole (−0,77 et −1,71). C'est l'essai le plus proche. Il manquait dans ma fiche. Il laisse attendre peu de chose sur l'or et le pétrole pris seuls.
- R2-007 et R2-012 : l'écart d'ouverture sur 7 marchés ne donnait pas de direction.
- COO-S-32 : nuit contre première demi-heure sur NQ et ES, éteinte depuis 2023.
- COO-20-SA1 : contre une grande ouverture, NQ et ES, négatif.
- COO-S-80 : force relative NQ contre ES, rien.

Ce qui est nouveau ici : comparer les matières premières **entre elles**. Cela n'a jamais été essayé dans le projet.

## 18. Ce que ce test ne pourra pas dire

- La période de découverte a déjà été regardée par l'essai voisin de la machine 5. Seule la validation compte comme épreuve indépendante, et une partie de ces dates a servi à d'autres idées sur l'or et le pétrole.
- 451 séances, c'est peu. Un effet de la taille moyenne de l'étude ne serait retenu que 6 fois sur 100. Avec un vrai Sharpe net de 1, la preuve 1 ne serait réunie qu'environ 1 fois sur 8.
- **L'étude qui a inspiré ce test n'a testé aucun de nos sept contrats.** Je l'ai lue en entier (Della Corte, Kosowski et Wang, version de novembre 2015). Ses onze contrats de matières premières viennent de l'agriculture ou de la forêt : maïs, soja, tourteau de soja, blé, avoine, riz, éthanol, bois, bovins, porcs, poitrine de porc. Ni pétrole, ni or, ni métaux. Une annexe teste aussi dix fonds cotés, dont un d'or et un d'argent, mais mélangés à des fonds d'actions minières et agricoles. Un échec ici ne contredirait donc pas l'étude, et une réussite ne la confirmerait pas.
- Ses chiffres sont **avant frais** : 0,17 % par jour de 1982 à 2014, dont 0,29 % de 2007 à 2014. Le chiffre de ma fiche, 0,284 %, vient d'une autre version, vue en extraits seulement, sans la liste de ses marchés.
- Son signal et son entrée utilisent **le même prix d'ouverture**, ce que les auteurs signalent eux-mêmes. Sur les grandes actions américaines, leur gain tombe de 0,36 % à 0,11 % quand on entre une minute plus tard, puis à 0,04 % un quart d'heure plus tard. Notre pause d'une heure évite ce faux gain, mais elle peut aussi manquer un effet qui serait vrai et très bref. C'est la plus forte raison d'attendre un effet petit, ou nul.
- Une réussite sur l'historique n'est pas une garantie.

## 19. Ce qui change par rapport à la fiche que vous avez approuvée

1. Les deux sens sont testés avec les mêmes seuils (vos conditions 1 et 2).
2. Risque égal par marché, au lieu de montants égaux (votre condition 4). Les montants égaux restent affichés.
3. Une étape de découverte de 2012 à 2023 est ajoutée, avec une seconde voie de preuve (votre condition 9).
4. Les frais de l'essence, du fioul et du platine sont relevés : un seul cran par ordre était trop optimiste.
5. Les séances proches d'un changement d'échéance sont écartées plus largement, et une condition vérifie que cela n'utilise pas le futur.
6. Aucun seuil de t n'est inférieur à 2, comme vous l'avez demandé avant le sceau. Trois seuils étaient plus bas : l'arrêt (1), la confirmation (1,65) et le dernier jugement du suivi (1,68).
7. **Correction de ma fiche.** Elle citait l'étude comme une preuve « sur les matières premières ». Lue en entier, l'étude porte sur d'autres contrats que les nôtres (section 18). La règle ne change pas, mais j'attends moins que les 8 % de chances écrits dans le rapport.

## 20. Ce que vous recevrez après le test

Pour chaque sens : nombre de trades, facteur de profit, Sharpe, espérance par trade, plus forte baisse, taux de réussite, challenges réussis et échoués, pourcentage de réussite, résultats hors échantillon, solidité aux frais, comparaison au hasard. Et : taille de l'effet, intervalle, effet marché par marché, régimes, ES/NQ, payout et ROI simulés, verdict. Les résultats négatifs seront remis de la même façon et gardés au registre.

## Annexe : formules exactes

Toutes les valeurs chiffrées sont dans `parametres.json`, scellé avec ce texte. Les mouvements sont des logarithmes de rapports de prix, en points de base (× 10 000).

- **Jours fériés** : jour de l'an, Martin Luther King, Presidents' Day, vendredi saint, Memorial Day, 19 juin (à partir de 2022), 4 juillet, Labor Day, Thanksgiving, Noël. Une date fixe qui tombe un samedi est observée le vendredi, un dimanche le lundi. **Demi-séances** : 3 juillet, lendemain de Thanksgiving, 24 décembre. Elles sont exclues comme séances, mais comptent comme jours ouvrés autour des dates pivots.
- **Séance** J : de 18 h la veille au soir à 17 h le jour J, heure de New York. nuit = ln(clôture de la barre de 7 h / ouverture de la barre de 18 h) ; jour = ln(clôture de la barre de 14 h / ouverture de la barre de 9 h). Les rares barres de 17 h, pendant la fermeture, sont retirées du fichier avant tout calcul.
- **Cotations** : heures du fichier en UTC, converties en heure de New York. Ouverture de la première barre trouvée entre 18 h et 18 h 25, clôture de la barre de 7 h 55, ouverture de la barre de 9 h, clôture de la barre de 14 h 55. Une séance est retenue si c'est un jour ouvré complet et si les quatre prix existent. Les règles 2 à 4 de la section 5 ne s'appliquent pas : il n'y a pas d'échéance.
- **Fonds** : clôture de la barre de 15 h 55 du jour ouvré précédent, prix moyen pondéré de la barre de 9 h 30, prix moyen pondéré de la barre de 9 h 35 (entrée), clôture de la barre de 14 h 55. Même calendrier que les cotations. Le jour ouvré précédent peut être une demi-séance ; s'il n'a pas de barre de 15 h 55, la séance est perdue.
- **Mélange d'échéances** : une barre dont l'ouverture s'écarte de la clôture de la barre précédente, dans la même séance, de plus d'une amplitude habituelle. Amplitude habituelle : médiane de ln(haut / bas) sur les 460 barres précédentes du fichier (60 au minimum), barre jugée exclue. Toutes les séances du fichier sont examinées, jours fériés et demi-séances compris. Un mélange écarte sa propre séance, la dernière séance complète d'avant et la première séance complète d'après, au sens du calendrier, même si l'une manque dans le fichier.
- **Version « connue à 9 h »** (condition 8) : une séance est écartée si un mélange est vu dans ses barres d'avant 9 h (soirée de la veille comprise), ou dans une séance du fichier depuis la séance complète précédente, celle-ci comprise. Les règles 1 à 3 de la section 5 ne changent pas.
- **Écart-type passé** : écart-type (diviseur n − 1) des 60 dernières séances retenues du marché, 30 au minimum, séance jugée exclue. Un marché est utilisable si la séance est retenue et si ses deux écarts-types, nuit et jour, existent.
- **Signal** z = nuit / écart-type passé des nuits. En cas d'égalité, le marché cité le premier dans la liste CL, RB, HO, GC, SI, HG, PL est compté comme le plus bas.
- **Gain d'une séance** = moyenne sur les positions de sens × jour / écart-type passé des jours. **Frais** = moyenne de frais / écart-type passé des jours. Net = gain − frais.
- **Frais en points de base** = [2 × commission + max(2 crans × multiplicateur ; part × écart-type du jour en dollars)] / valeur du contrat à 9 h × 10 000. L'écart-type du jour en dollars est l'écart-type passé × la valeur du contrat à 9 h. Le panier des trois micros est mesuré à risque égal, comme les autres ; les nombres entiers de contrats ne servent que dans la simulation du compte.
- **Newey-West** : poids de Bartlett, 5 retards, variance divisée par n.
- **Intervalle** : quantiles 2,5 % et 97,5 % de la moyenne de blocs circulaires de 10 séances jouées.
- **Part du hasard** = (1 + nombre de tirages dont le t net est au moins aussi grand) / (1 + 2 000).
- **Compte** : nombre de micros = 300 $ / écart-type du jour en dollars, arrondi à l'entier, 1 au minimum. Pire niveau de la séance : le plus bas, sur les six heures, de la somme des pires niveaux des deux positions, frais déduits dès l'entrée.
