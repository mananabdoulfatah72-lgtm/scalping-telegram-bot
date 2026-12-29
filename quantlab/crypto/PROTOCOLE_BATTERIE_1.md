# Batterie 1 — crypto et futures : protocole

Version 2, 28 décembre 2026. Laboratoire FLUXES. Écrit avant tout calcul de gain sur les vrais prix. Changements depuis la version 1 (relecture contradictoire et deuxième programme, aucun gain vu) : deux hypothèses ajoutées (C26, C27), C16 sans les lundis, base du future comptée dans les frais sévères, règle « deux tiers des années » écrite en fraction, phrases ambiguës précisées.

## 1. La question

Parmi 31 mécanismes différents, y en a-t-il un qui permet de gagner de l'argent, **après frais**, sur le micro bitcoin (MBT), le micro Nasdaq (MNQ), le micro S&P 500 (MES) ou quelques autres futures, avec une régularité suffisante pour un challenge 50K ?

Chaque hypothèse est testée dans **deux sens** : le sens direct, écrit ici d'avance, et le sens inverse. Aucun des deux n'est favorisé. Cela fait 62 essais, tous déclarés.

## 2. Ce qui est écarté, et pourquoi

Déjà jugé dans le projet, donc pas repris : écart d'ouverture sur 7 marchés, première heure d'un marché suivie par un autre, même demi-heure d'un jour à l'autre sur les futures, cassure de 30 minutes du bitcoin, élan de quatre semaines du bitcoin, dogecoin à heures fixes, week-end du bitcoin suivi du Nasdaq, Fed sur le Nasdaq, fixing du dollar, adjudications, dernière demi-heure, stocks de pétrole, purges horaires (LAB-02).

Écarté parce que les frais mangent la fenêtre : première demi-heure vers dernière demi-heure du bitcoin, expiration Deribit du vendredi, retour après 16 h, heures de paiement du financement.

Déjà jugé sur le Nasdaq ou le S&P 500, mais jamais sur le bitcoin, donc testé ici : séance resserrée puis cassure (C16), dérive de nuit (C25).

Écarté faute de données gratuites : liquidations complètes (l'archive ne couvre que juin 2023 – octobre 2024), prix du future du CME avant 2024, mouvements d'entrée et de sortie des bourses, dates d'inflation américaine.

## 3. Données

| Série | Source | Période | Trous |
|---|---|---|---|
| Bitcoin et ether au comptant contre USDT, 5 minutes, avec volume et part des acheteurs pressés | archive publique de Binance | 17 août 2017 – 27 déc. 2026 | 0,2 % |
| Contrats perpétuels, 5 minutes | idem | 1er janv. 2020 → | 0 |
| Prime du perpétuel (premium index), 5 minutes | idem | 1er janv. 2020 → | 0,3 % |
| Financement, toutes les 8 heures | idem | 1er janv. 2020 → 30 nov. 2026 | 0 |
| Positions ouvertes, ratio acheteurs/vendeurs de tous les comptes et des plus gros comptes, 5 minutes | idem | 1er sept. 2020 (bitcoin), 1er déc. 2021 (ether) | 0,1 % ; ratio des gros comptes absent à 82 % en 2022 |
| Profondeur du carnet du perpétuel à 2 % du prix | idem | 1er janv. 2023 → | 1 % |
| Prix du bitcoin et de l'ether en dollars, 5 minutes | Coinbase | 2017 → 21 oct. 2026 | 0,1 % |
| Contrats à échéance trimestrielle du bitcoin et de l'ether, et indice du comptant en dollars, 5 minutes | archive publique de Binance | 11 juin 2020 → 27 déc. 2026 | 0,2 % |
| Volatilité implicite du bitcoin et de l'ether (indice BVOL), dernière valeur de chaque tranche de 5 minutes | idem | 20 juin 2023 → 27 déc. 2026 | 2,1 % |
| Jetons adossés au dollar contre USDT (USDC, BUSD, TUSD, PAX, FDUSD), 5 minutes | archive publique de Binance | 31 mai 2018 → | — |
| Fonds SPY, QQQ, GLD, SLV, USO, UNG, TLT (2016 →) et VXX (2018 →), 5 minutes de 9 h 30 à 16 h | déjà en main | → 20 oct. 2026 | < 1 % ; VXX : 7 % |
| Jours de décision de la Fed | calendrier officiel, déjà en main | 2008 → | — |
| Jours du rapport sur l'emploi | calculés par la règle officielle (partie 6), confirmés par le volume des futures à 8 h 30 | 2016 → | octobre 2025 à février 2026 exclu (fermeture de l'administration) |

Les prix des fonds et du marché au comptant remplacent les prix des futures correspondants (même substitution que dans LAB-01 et LAB-02). Une valeur absente reste absente.

**Alignement des heures.** Coinbase est écrit en heure de New York, Binance en UTC : les variations de 5 minutes des deux bourses ont une corrélation de 0,99 sans décalage et de 0,00 à une heure près. Une seule journée de Binance (9–10 février 2018, 241 bougies) a des bougies décalées de quelques minutes : elles sont rangées à la case **suivante**.

## 4. Heures et séances

- **Séance** d : jour ouvré complet du CME. Sont retirés : nouvel an, Martin Luther King, Presidents Day, Vendredi saint, Memorial Day, 19 juin (depuis 2022), 4 juillet, Labor Day, Thanksgiving, Noël ; un férié qui tombe un dimanche est pris le lundi, un samedi le vendredi, sauf le nouvel an du samedi, qui n'est pas rattrapé ; et les demi-séances du 3 juillet, du lendemain de Thanksgiving et du 24 décembre. La liste commence le 21 août 2017. Chaque séance commence la veille civile à 18 h, heure de New York.
- Une position décidée à l'instant T ne lit que des bougies **finies à T**. L'entrée se fait **5 minutes après T**, au premier prix de la bougie de 5 minutes ; la sortie au premier prix de la bougie de 15 h 55 (ou 9 h 25).

| Fenêtre | Décision | Entrée | Sortie |
|---|---|---|---|
| séance | 18 h la veille | 18 h 05 | 15 h 55 |
| nuit | 18 h la veille | 18 h 05 | 9 h 25 |
| jour | 9 h 30 | 9 h 35 | 15 h 55 |
| midi | 12 h | 12 h 05 | 15 h 55 |

Tout est fermé avant 16 h 10 et rien n'est gardé le week-end : compatible avec Topstep, Phidias, Bulenox et Apex.

## 5. Vocabulaire des mesures

- **Variation de A à B** : clôture de la bougie qui finit à B ÷ ouverture de la bougie qui commence à A, moins 1. Si une de ces bougies manque, on prend la plus proche à l'intérieur de l'intervalle, à 15 minutes au plus ; au-delà, la variation est absente. (Gain d'un trade et mouvement habituel : ouverture ÷ ouverture, bougies exactes, moins 1.)
- **24 heures** : les 288 bougies de 5 minutes finies à T. Une mesure est absente s'il manque plus de 5 % des bougies. Même règle pour 30 jours.
- **Flux** : (2 × achats pressés − volume) ÷ volume, en dollars, sur 24 heures.
- **r24** : logarithme de la dernière clôture avant T, moins celui de la dernière clôture avant T − 24 heures ; absent si l'une des deux bougies manque.
- **z(x)** : (x − moyenne) ÷ écart-type (n − 1) des 120 séances **précédentes** de la liste, dont au moins 60 % ont une valeur (72). Partout, « au moins 60 % » s'applique aux mémoires.
- **résidu(y | x)** : écart à la droite ajustée sur les 120 séances précédentes (avec constante, au moins 72 paires), divisé par l'écart-type du résidu de ces séances (n − 2). Il joue directement le rôle de z.
- **Règle commune** : on joue sign(z) seulement si |z| ≥ 1. C'est le cas d'une séance sur trois environ. Elle s'applique à toutes les hypothèses, sauf si la case « mesure » dit autre chose.
- **Mouvement habituel** d'une fenêtre : racine de la moyenne des carrés des 30 dernières variations **présentes** de cette même fenêtre (ouverture d'entrée à ouverture de sortie), toutes séances comprises, qu'on ait joué ou non (au moins 20).

## 6. Les 31 hypothèses

Sauf mention contraire : bitcoin, fenêtre « séance », règle commune |z| ≥ 1.

| N° | Nom | Mécanisme | Mesure à T | Sens direct |
|---|---|---|---|---|
| C01 | Flux acheteur du comptant | les gros ordres découpés durent plusieurs jours | flux du comptant | suivre |
| C02 | Achats absorbés | un gros vendeur caché absorbe les achats | résidu(flux du comptant \| r24) | contre |
| C03 | Comptant contre perpétuel | l'argent comptant est plus patient que le levier | flux du comptant − flux du perpétuel | suivre |
| C04 | Flux de l'ether | la demande passe d'une cryptomonnaie à l'autre | flux du comptant de l'ether | suivre |
| C05 | Financement très bas | les vendeurs à découvert paient et finissent par racheter | moyenne des 3 derniers taux de financement ; joué si elle est inférieure ou égale au 10e centile (interpolation linéaire) des 180 séances précédentes (au moins 108) | acheter |
| C06 | Prime du perpétuel | un levier trop cher se dégonfle | moyenne de la prime sur 24 h | contre |
| C07 | Positions ouvertes en hausse | de l'argent neuf pousse le mouvement | variation sur 24 h du log des positions ouvertes (en bitcoins) ; joué si z ≥ 1 | signe de r24 |
| C08 | Gros comptes contre petits | les gros comptes sont mieux informés | variation sur 24 h du log du ratio en positions des gros comptes, moins celle du ratio de tous les comptes | suivre |
| C09 | Contre la foule | les petits comptes arrivent trop tard | variation sur 24 h du log du ratio de tous les comptes | contre |
| C10 | Prime américaine (idée LAB-03) | les institutions américaines achètent chez Coinbase | moyenne sur 24 h de log(prix Coinbase) + log(prix d'un dollar en USDT) − log(prix Binance) | suivre |
| C11 | Prime du dollar numérique | l'USDT se paie plus cher quand l'argent veut entrer | − moyenne sur 24 h de log(prix d'un dollar en USDT) ; ce prix est la médiane des jetons adossés au dollar cotés à cet instant (volume non nul) | suivre |
| C12 | Séance américaine puis nuit du bitcoin | l'appétit pour le risque déborde sur la nuit | variation du fonds SPY de 9 h 30 à 16 h le jour civil de T, c'est-à-dire la veille de la séance (absente si ce jour n'est pas une séance de la liste : donc jamais le lundi) ; **fenêtre nuit** | suivre |
| C13 | Décorrélation avec les actions | un bitcoin qui se détache attire les acheteurs | corrélation des variations de 5 minutes (logarithme, clôture à clôture, 77 paires de 9 h 30 à 16 h, au moins 60) du bitcoin et de SPY le jour civil de T (mêmes jours que C12), moins sa moyenne des 20 séances précédentes (au moins 12) | contre (baisse → achat) |
| C14 | Rattrapage sur le Nasdaq | les deux marchés partagent les mêmes investisseurs | résidu(variation du bitcoin de 9 h 30 à 12 h \| variation de QQQ aux mêmes heures) ; **fenêtre midi** | contre |
| C15 | Le bitcoin en avance sur le Nasdaq | le bitcoin réagit d'abord | même mesure que C14, mais jouée sur **QQQ (MNQ)**, 12 h 05 → 15 h 55 | suivre |
| C16 | Cassure après une journée étroite | l'énergie s'accumule quand le marché se resserre | séances du mardi au vendredi seulement (le lundi, les 24 h précédentes sont un week-end, toujours plus calme) : l'étendue log(plus haut ÷ plus bas) des 24 h finies à T est strictement plus petite que celle des 6 séances précédentes du mardi au vendredi (les 6 doivent être présentes) ; première clôture de 5 minutes hors de cette étendue, de 18 h 05 (bougie qui commence à T) à 14 h ; entrée 5 minutes après cette clôture, sortie 15 h 55 ; mouvement habituel de la séance entière | suivre la cassure |
| C17 | Élan d'un jour | l'information se diffuse lentement | r24 | suivre |
| C18 | Mouvement du week-end | le week-end, le marché est mince | lundis seulement : log(dernière clôture avant dimanche 18 h ÷ dernière clôture avant vendredi 16 h), z sur les 52 lundis de séance précédents (au moins 32), joué si \|z\| ≥ 0,5 | contre |
| C19 | Les mêmes heures se répètent | chaque heure a ses habitués | pour la nuit et pour le jour séparément : moyenne des variations de cette fenêtre aux 20 séances précédentes (au moins 12), chacune divisée par son mouvement habituel du jour, × racine de 20 ; joué si ≥ 1 en valeur absolue ; **deux jambes : nuit et jour** | suivre |
| C20 | Choc de volatilité | les fonds réduisent le risque quand l'agitation monte | ½ log(moyenne des carrés des variations de 5 minutes sur 24 h ÷ même moyenne sur 30 jours finis à T) ; joué si z ≥ 1 | vendre |
| C21 | Carnet déséquilibré | plus d'acheteurs en attente soutiennent le prix | quantités en bitcoins, moyenne des photos de chaque tranche de 5 minutes ; moyenne sur 24 h de (achats − ventes) ÷ (achats + ventes) en attente à 2 % du prix ; z sur 60 séances (au moins 36) | suivre |
| C22 | Carnet mince | quand il y a peu de monde, les mouvements sont exagérés | log de la profondeur totale moyenne sur 24 h ; joué si z (60 séances) ≤ −1 | contre r24 |
| C23 | Vote de tous les signaux | de petits avantages s'additionnent | somme des positions directes de C01 à C11, C13, C17 et C20 ; joué si la somme vaut au moins 2 en valeur absolue | signe de la somme |
| C24 | Modèle appris | combiner sans choisir à la main | voir plus bas | signe de la prévision |
| C25 | Nuit contre jour | les acheteurs asiatiques et européens portent le prix la nuit | aucune mesure ; **deux jambes : achat la nuit, vente le jour** | tel quel |
| C26 | Base des contrats trimestriels | un levier trop cher attire les arbitragistes et se dégonfle | moyenne sur 24 h de log(contrat ÷ indice) × 365 ÷ jours restants ; contrat choisi bougie par bougie : échéance (8 h UTC) la plus proche parmi celles qui sont à 14 jours ou plus de la fin de la bougie | contre |
| C27 | Prime de volatilité | quand la protection est chère, la peur est exagérée | log(moyenne sur 24 h de la volatilité implicite, en %) − log(volatilité réalisée sur 30 jours, en % par an, à partir des variations de 5 minutes) ; z sur 60 séances (au moins 36) | suivre (protection chère → achat) |
| F01 | Peur non expliquée | les mieux informés achètent d'abord la protection | résidu(VXX de 9 h 30 à 12 h \| SPY aux mêmes heures) ; joué sur **SPY (MES) et QQQ (MNQ)**, 12 h 05 → 15 h 55 | contre (peur en hausse → vente) |
| F02 | Rapport du gaz (idée LAB-10) | les producteurs paient pour se couvrir avant le chiffre | jeudis dont le lundi, le mardi et le mercredi sont aussi des séances complètes ; **UNG (MNG)**, 9 h 35 → 15 h 55 | vendre |
| F03 | Grandes annonces | la première réaction est trop faible | jouée à **chaque** annonce, sans seuil, selon le signe de la première réaction. Fed : variation de 14 h à 14 h 30, jouée 14 h 35 → 15 h 55 ; emploi : ouverture exacte de 9 h 30 ÷ dernière clôture du jour de bourse précédent, même s'il est écourté (bitcoin : variation de 8 h 25 à 9 h 30), jouée 9 h 35 → 15 h 55 ; **GLD (MGC), TLT (ZB) et bitcoin** | suivre |
| F04 | Après le règlement | les ordres du règlement poussent le prix puis cessent | variation des 30 minutes qui précèdent l'heure de règlement (GLD 13 h 30, SLV 13 h 25, USO 14 h 30), règle commune ; jouée 5 minutes après cette heure jusqu'à 15 h 55 ; **GLD (MGC), SLV (SIL), USO (MCL)** | contre |

**Jour du rapport sur l'emploi** : troisième vendredi après la fin de la semaine (dimanche–samedi) qui contient le 12 du mois ; s'il tombe du 1er au 3 janvier, le vendredi suivant ; s'il tombe un 3 ou un 4 juillet, la veille.

**C24, modèle appris.** Régression à pénalité (ridge) sur 16 mesures prises à T. Les 14 premières en z : flux du comptant, flux de l'ether, flux comptant − perpétuel, r24, variation de T − 5 jours à T, variation de T − 20 jours à T (jours civils), choc de volatilité, prime américaine, prime du dollar, prime du perpétuel, financement, positions ouvertes, ratio de tous les comptes, séance de SPY. Les deux dernières telles quelles : les deux mesures de C19 (nuit, jour). Mesure absente = 0. Mesures et résultats bornés à ±3. But : variation de la séance ÷ mouvement habituel. Réapprentissage au début de chaque mois avec toutes les séances finies depuis le 2 janvier 2018 ; premier trade en janvier 2020. La moyenne du résultat est retirée et aucune constante n'est ajoutée à la prévision : la hausse moyenne du bitcoin n'est pas un signal. Pénalité choisie parmi 10, 30, 100, 300, 1 000, 3 000, 10 000, 30 000 : l'apprentissage est coupé en cinq blocs de dates qui se suivent, de même nombre de séances ; on retient la pénalité dont la somme des carrés des erreurs, hors du bloc appris, est la plus petite (la plus forte en cas d'égalité). On joue si la valeur absolue de la prévision dépasse les frais (7 ÷ 8 500) divisés par le mouvement habituel. Le dernier résultat appris finit à 15 h 55, deux heures avant la première décision du mois.

## 7. Gains et frais

Gain d'une jambe = position × (prix de sortie ÷ prix d'entrée − 1), moins les frais, divisé par le mouvement habituel de sa fenêtre. Si une hypothèse joue plusieurs jambes le même jour, leur moyenne compte pour **une** observation.

| Contrat | Prix lu | Frais aller-retour | Frais sévères |
|---|---|---|---|
| MBT | bitcoin au comptant | 7 $ pour 8 500 $, soit 0,08235 % | 15 $, soit 0,17647 %, plus la base (voir dessous) |
| MNQ | QQQ | 0,005 % | 0,010 % |
| MES | SPY | 0,0115 % | 0,023 % |
| MGC | GLD | 0,0096 % | 0,0192 % |
| SIL | SLV | 0,0207 % | 0,0414 % |
| MCL | USO | 0,041 % | 0,082 % |
| MNG | UNG | 0,144 % | 0,288 % |
| ZB | TLT | 0,064 % | 0,128 % |

Ce sont les frais **d'aujourd'hui**, appliqués à toute l'histoire : la question est ce que l'idée vaut maintenant. Le financement du perpétuel n'entre pas dans le calcul (on joue le future du CME).

**Base du future.** Le contrat du CME vaut en général un peu plus que le comptant et y revient : un achat perd cet écart jour après jour, une vente le gagne. Les contrats trimestriels de Binance donnent l'ordre de grandeur : 12 % par an en 2020, 15 % en 2021, 2 % en 2022, 6 % en 2023, 12 % en 2024, 7 % en 2025, 3 % en 2026. Dans les frais sévères, un achat de bitcoin paie donc en plus 10 % par an au prorata du temps (0,025 % par séance) ; une vente ne reçoit rien.

## 8. Statistiques

- **t net** : moyenne des gains nets par séance jouée, divisée par son erreur. On calcule le t simple et le t corrigé des cinq séances voisines (Newey-West), et on garde **le plus proche de zéro**.
- Aussi rendus : nombre de trades, gain brut, intervalle à 95 % (blocs de 10 séances, 5 000 tirages), taux de réussite, facteur de profit, Sharpe et Sortino annuels (252 séances, jours sans trade compris), baisse maximale, résultat par année.
- **Deux références au hasard** : (a) la même suite de positions, décalée de d séances dans la période (à partir de la première séance jouée), pour tous les d d'au moins 20 ; (b) mêmes jours, mêmes heures, sens tiré à pile ou face (5 000 tirages). La référence (a) n'existe pas pour C16 et C25.
- Pour l'ensemble de la batterie : probabilité de surapprentissage (méthode CSCV, 16 blocs), Sharpe corrigé du nombre d'essais (62 + 455 passés), part de fausses découvertes (Benjamini-Hochberg). Les deux premiers portent sur les 28 hypothèses de la période longue. Ces trois chiffres décrivent, ils ne décident pas.

## 9. Périodes

| | Découverte | Validation (ouverte une seule fois) |
|---|---|---|
| Toutes sauf C21, C22 et C27 | 2 janvier 2018 – 29 décembre 2023 | 2 janvier 2024 – 23 décembre 2026 |
| C21, C22 (carnet) et C27 (volatilité implicite) | 3 janvier 2023 – 31 décembre 2024 | 2 janvier 2025 – 23 décembre 2026 |

Le programme de découverte ne charge aucune donnée après la fin de la découverte. Une mesure disponible plus tard (financement et base 2020, positions 2020–2021, VXX 2018, volatilité implicite 2023) commence quand elle existe. Seules les hypothèses qui passent la découverte sont calculées en validation ; pour les autres, la validation **reste fermée**.

La période 2023–2026 a déjà servi à d'autres travaux du projet sur le Nasdaq. Pour C15 et F01, la validation n'est donc pas une période vierge.

## 10. Décision, écrite d'avance

Une hypothèse, dans un sens, est :

1. **rejetée à la découverte** si son t net y est inférieur à **2** ;
2. **rejetée à la validation** si, ayant passé la découverte, son gain net de validation est négatif ou nul ; **non conclue** s'il est positif avec un t inférieur à **2**, ou s'il y a moins de 31 trades, quel que soit le signe ;
3. un **indice** si le t net atteint **2** en découverte **et** en validation, sans remplir tout le point 4 : elle peut seulement entrer dans un suivi futur sans argent ;
4. **retenue** si, en plus, le t net atteint **3,5** sur l'ensemble, et si les cinq conditions de solidité sont remplies. « Très solide » à partir de **3,7**, le seuil le plus sévère du projet.

**Solidité** (sur l'ensemble des deux périodes, sauf mention) : meilleure que 95 % des références au hasard (a), ou (b) si (a) n'existe pas ; au moins deux tiers des années positives (6 sur 9, 4 sur 6, 3 sur 4) ; encore positive en validation sans ses 5 meilleurs jours ; positive avec toutes les règles voisines, avec en moyenne au moins la moitié du gain ; positive avec les frais sévères.

**Règles voisines** : seuil 0,5 et 1,5 ; mémoire 60 et 250 ; entrée 30 minutes après T (C16 : 30 minutes après la clôture de cassure) ; financement 5 % et 20 % ; journée étroite sur 4 et 10 ; répétition 10 et 40 ; vote 1 et 3 ; week-end 0,25 et 1 ; carnet et volatilité implicite 40 et 90. Seules comptent celles qui changent l'hypothèse.

L'**ether** est montré à côté : mêmes règles, avec les mesures propres à l'ether (sauf C21 et C22, dont le carnet n'a été relevé que pour le bitcoin). Il ne décide pas.

**Risque d'erreur.** Ces 62 essais portent les numéros 5 à 66 du laboratoire. Leur part du risque total de 5 % est 5 % × (1/5 − 1/67) = 0,925 %, soit 0,0149 % par essai. La règle 2 / 2 / 3,5 donne au plus 0,0147 % par essai. Ce compte est celui du laboratoire ; les 455 essais plus anciens du projet n'y entrent pas, mais ils entrent dans le Sharpe corrigé. Pour les « indices », le risque total qu'au moins un soit dû au hasard est de 3 %.

**Chances de détection** (gains inventés, une séance jouée sur trois, 9 ans) : 1 % pour un vrai Sharpe net de 0,5 ; 22 % à 1 ; 66 % à 1,5 ; 93 % à 2. Un petit avantage réel peut donc être manqué : un rejet ne prouve pas qu'un mécanisme n'existe pas.

## 11. Comptes 50K (résultats simulés)

Pour chaque survivante, sur la validation et sur l'ensemble : contrats entiers visant 300 $ puis 600 $ de mouvement habituel par séance, plus mauvais niveau atteint pendant le trade, règles Topstep 50K, Phidias Fundamental 50K et Bulenox option 2 50K du modèle économique du laboratoire, 20 000 années fabriquées par blocs de 10 séances, comparaison avec un sens tiré au hasard. Taux de réussite par tentative, premier retrait, coût, ROI = (retraits − coûts) ÷ coûts. Un challenge simulé n'est pas un challenge réussi ; un retrait simulé n'est pas un retrait encaissé.

## 12. Limites connues d'avance

- L'auteur connaît l'histoire générale du bitcoin jusqu'en octobre 2026. Les règles suivent des mécanismes et des études, mais aucune période passée n'est parfaitement vierge.
- L'effet « nuit » du bitcoin (C25) et l'élan (C17, C24) ont été publiés sur des années de la découverte.
- Les prix viennent du comptant et de fonds, pas des futures : l'entrée réelle peut être moins bonne, surtout à 18 h 05.
- Positions ouvertes, ratios, carnet, base et volatilité implicite viennent d'une seule bourse.
- TLT (obligations de 20 ans et plus) bouge un peu plus que le contrat ZB : les dollars de F03 sont approximatifs.
- Quand deux jambes sont ouvertes en même temps, la simulation de compte additionne leurs plus mauvais niveaux, ce qui est prudent.
- Le prix du dollar en USDT dépend de la solidité des jetons eux-mêmes (écarts de mai 2022 et mars 2023).
- UNG, USO et VXX suivent des futures roulés : leur variation en séance reste très proche de celle du premier contrat.

## 13. Contrôles faits avant le sceau, sans aucun vrai gain

- 84 mondes inventés sans avantage : 3,5 à 4,7 % des t bruts dépassent 2 en valeur absolue (attendu 4,6 %) ; t net ≥ 2 dans moins de 1 % des cas (les frais protègent).
- Avantage de 0,30 mouvement habituel caché derrière chaque hypothèse : retrouvé avec le bon signe et la bonne taille.
- Toutes les données après l'heure de décision remplacées par n'importe quoi : plus de 700 positions vérifiées, aucune ne change.
- Modèle appris : mêmes coefficients qu'une bibliothèque reconnue, 125 minutes entre la fin de l'apprentissage et la décision, rien trouvé sur du bruit.
- Répétition complète des deux étapes sur prix inventés, avec et sans avantage caché.
- Relecture contradictoire par un agent séparé, en deux fois : 12 remarques, toutes traitées ; aucune erreur bloquante restante.
- Un deuxième programme, écrit par deux autres agents à partir de ce texte seul, donne les mêmes positions, les mêmes heures, les mêmes prix et les mêmes mouvements habituels pour les 31 hypothèses en découverte (13 238 positions). Ses gains doivent aussi concorder **avant** l'ouverture de la validation.
