# Déjà essayé dans le projet : 177 idées, 453 expériences (ne rien reproposer sous un autre nom)
Statuts : I invalidée, ? incertaine, J jamais jugée (faute de données), O outil, R référence.


## Données alternatives
- Collecte de données gratuites [O1] 
- Positions des gros opérateurs (COT) [I2] CFTC, 1 063 rapports 2006-2026 ; NQ
- Week-end du bitcoin [I2] bitcoin horaire ; NQ
- Liquidité nette de la Réserve fédérale [I1] FRED ; NQ

## Calendrier et nuit
- VIX tendu, nuit après une fin de séance en baisse, plus haut d'un an, taille selon la volatilité [I1] NQ
- Mardi de rebond [I1] NQ, lundi 15 h 50 → mardi
- Cycle de la Fed, échéances d'options, fin de mois, saison d'hiver [I3] NQ
- Dérive de nuit [I3,?4] ES, NQ, 1 h
- Fin de séance des autres marchés, rapport pétrole [I1] autres marchés
- Machine 5 : ouvertures de sessions [I1] 8 marchés HistData, 5 min
- Machine 5 : événements d'horloge et de week-end [I1] 8 marchés
- Veille de la Fed [I2] ES, journalier
- Saut de 10 h (statistiques américaines) [I1,J1] NQ, ES
- Réaction au jour même de la Fed [I3] NQ
- Rééquilibrage de fin de mois [I1,?1] NQ
- Nuit avant l'emploi et l'ISM [I2] NQ nuit ; 5 min CFD
- Même demi-heure que les jours précédents [I3,J1] 27 marchés
- Soirs de résultats des géantes [?1,I1] NQ
- Fixings de Londres et adjudications du Trésor [I1] 6 devises et ZN, 1 heure
- Nuit contre première demi-heure [I1] NQ et ES, 1 minute
- Veille de jour férié [I1] NQ et ES
- Séance européenne [I1] NQ (et ES, nuit horaire si besoin)
- Réouverture du CME à 18 h [I1] HistData 5 min : NQ, ES, or, devises
- Or acheté le soir [I1] Cotations HistData 5 min ; puis Yahoo, vrais futures MGC en 
- Reconstitution du Nasdaq 100 et rééquilibrages trimestriels [J1] dates d'indice
- Tournant de mois « Dash for cash » [J1] barres journalières
- Jours de roulement des futures [J1] minutes NQ, colonne contrat

## Combinaisons
- Combinaisons de filtres sur la zone [I1] NQ
- Panier des meilleures règles d'une machine [I1] NQ, ES, YM jour et nuit
- Réunir des stratégies existantes [I5,J2,R1,?1] séries quotidiennes de 14 stratégies
- Accord entre deux stratégies [?1] NQ 1 minute, séance
- FLUXES : les quatre confluences gelées [J1] ES en direct (Quantower/Rithmic, carnet 10 niveaux) et Feder
- FLUXES : contradictions qui bloquent un signal [J1] tables de fusion ; fiches A à F

## Taille et compte
- Panier zone + sources de nuit [O1] —
- Gestion du compte et de la taille [O33,I7,?2,J1] 
- Supertrend en secours de la zone [O1,?1,I1] NQ 1 minute, 1 MNQ, règle d'inactivité de 5 jours

## Élan et cassures
- Élan de la dernière demi-heure [I6,?1] ES, NQ, SPY, QQQ
- Cassure de l'ouverture (5 à 60 minutes) [I11] ES, NQ
- Tournoi 1 : quatorze règles classiques en séance [I1] NQ, ES, 1 min
- Tournoi 2 : indicateurs populaires et figures [I1] NQ, ES
- Tournoi 4 : huit pistes (même demi-heure, fin de mois, étendue de la nuit…) [I1] NQ, ES
- Tendance du mois jouée en séance [I1] NQ, séance
- Profil de volume : règle des 80 % [I1] NQ
- Cassure des extrêmes de la nuit [I2] NQ
- Cassure des niveaux de plusieurs jours [I4] NQ ; 1 min
- Points pivots [?1] NQ ; 1 min
- Mouvement régulier du matin [?1] NQ
- Ouverture franche (Dalton) [I1] NQ
- Élan pendant que la zone est à plat [I3] NQ
- Cassure des extrêmes de la veille [?1,I1] NQ ; 1 min
- Indicateurs de tendance en 5 minutes (Donchian, EMA, MACD) [I5] NQ ; 5 min
- Écart d'ouverture suivi ou comblé [I4] NQ
- Séance resserrée puis cassure [I3] NQ
- Heure de 16 h à 17 h [I1] NQ, ES
- Tendance autour du VWAP [I2] NQ 1 minute, séance
- Élan de 30 à 240 minutes [I2] NQ (et ES, nuit horaire si besoin)
- Repli dans la tendance [I1] NQ (et ES, nuit horaire si besoin)
- FLUXES : structure de marché [J1] barres ES réelles

## Flux d'ordres et carnet
- Delta de 30 minutes comme filtre de la zone (H1) [?4,I4] NQ, transactions
- Machine flux d'ordres [I1] NQ, transactions
- Suivre le flux à la minute (delta, CVD, carnet, empreinte, absorption) [I3] ES/MES, transactions ; VWAP sur minutes 2011-2026
- Absorption, gros ordres, divergence du delta sur NQ [I4] NQ
- Mesures savantes du flux (Kyle, VPIN, élan de flux) [I2] NQ, transactions avec sens de l'agresseur, premier niveau ; 
- Règles à la seconde (balayage, épuisement, iceberg, rafale) [I1] NQ, transactions avec sens de l'agresseur, premier niveau, à
- Carnet profond (murs, retraits d'ordres) [J2] aucune : le carnet reçu n'a qu'un niveau
- Scan des variables de flux [I2] NQ, transactions avec sens de l'agresseur, premier niveau
- Prévoir l'agitation de la séance (volatilité) [?3,O1] NQ (ES : 23 séances, 8 jugées)
- FLUXES : cassure rejetée et absorption (configuration D1) [J1] barres 60 s, signal ES, position 1 MES
- FLUXES : déséquilibres empilés (configuration D2) [J1] barres 60 s, signal ES, position 1 MES
- FLUXES : dimensions et événements du flux d'ordres [J2] ES réel, barres 60 s, carnet jusqu'à 10 niveaux
- Déséquilibres d'enchère de clôture (15 h 50) [J1] historique des déséquilibres, absent

## Relations entre marchés
- Première heure d'un marché, suite d'un autre [I1] 7 marchés
- Largeur des dix plus grosses valeurs [I1] NQ + actions (Alpaca)
- Choc du dollar à 8 h 30 [?2] NQ
- Confirmation par d'autres marchés [I2] NQ + 5 marchés
- L'ES en avance sur le NQ [I2] NQ (et ES, nuit horaire si besoin)
- Force relative NQ contre ES [I1] NQ (et ES, nuit horaire si besoin)
- Rotation entre marchés [I1] NQ, ES, RTY, YM, or, pétrole, euro
- Séance de Tokyo : Nikkei, ouverture et heure de règlement [I3,?1] HistData 5 min Nikkei (JPXJPY) et S&P 500
- Niveaux de déclenchement des CTA [J1] niveaux de banques, non vérifiables

## Machines à règles
- Machine 1 : règles simples de 5 minutes [I1] NQ, ES, 5 min
- Machine 3 : seize familles, sept marchés [I1] 7 marchés, 5 min, 16 familles
- Machine 4 : règles journalières, seize marchés [I1] 16 futures tradables (40 sources), journalier
- Machine scalping v4, de jour [I1] NQ, ES, RTY, YM, GC, CL, 6E ; 1 min
- Machine scalping v4, bitcoin [I1] BTC (MBT) ; 1 min
- Machine scalping v4, de nuit [I1] NQ, ES, GC, 6E, 6B, 6A ; 5 min CFD HistData
- Machine scalping v5 (tout l'historique) [?1,I2,J4] 14 couples piste-marché ; 1 min / 5 min
- Radar : millions de règles sur sources rares [I2] NQ 1 minute, séance ; 104 variables, plus de 150 séries
- Machine 6 : gestion et filtres de la zone [I1] NQ 1 minute, séance
- Mille règles au hasard sur le vrai NQ [O1] NQ 1 minute, séance
- Machine du laboratoire : 3 360 règles contre du bruit [I1] 7 marchés ; 1 057 séances jugées pour la phase
- Machine auto-évolutive (chantier) [I1] NQ 5 min, bitcoin
- FLUXES : machines de recherche (découverte, interactions, événements, laboratoire) [J4] tables de fusion du rejeu
- Machine 2 (evolution2), prévue et jamais lancée [J1] NQ et ES, 1 min

## Apprentissage
- Modèle appris à 10 h [I1] NQ, ES
- Modèle linéaire réappris chaque année, huit marchés [I1] 8 marchés ; 1 min
- Modèle ridge sur la zone [I1] NQ ; 1 min
- Radar : modèles appris [I2] mêmes données
- Structure des marchés (analyse en composantes) [O1] 143 séries quotidiennes ; NQ 30 minutes
- Modèle sur bougies de 15 minutes [?2,I2,J1] NQ 1 minute, séance
- Réseau de neurones à attention [J1] NQ 15 minutes ; 16 fonds cotés
- Tri des trades par apprentissage [?4,I1] NQ 1 minute, séance
- Modèle appris sans réglage [?1] NQ et ES
- K5 : quand suivre le mouvement [?1] NQ et ES
- Modèle de prévision de bougies (Kronos) [I1] minutes NQ en 5 min, Kronos-small
- Agents de langage (TradingAgents) [J1] non disponible

## Options
- Gamma, DIX, VIX et profil de volume (données du soir) [I1] NQ, ES
- Gamma du soir et élan en séance [I4,?1] NQ ; 1 min
- Bande de bruit tirée de la volatilité implicite [I3] NQ ; 1 min
- Taille selon la volatilité implicite [?1,I1] NQ
- Prime de variance (description) [O1] —
- Prime de variance (règle) [I2] VXN et volatilité réalisée ; NQ
- Murs d'options du Nasdaq 100 [J1] photo du soir du CBOE depuis le 29/10/2026
- Retournement de fin de séance (0DTE) [I1] NQ 1 minute, séance
- FLUXES : retournement en zone gamma (configuration A) [J1] barres 60 s, signal ES, position 1 MES ; contexte gamma SPX 
- FLUXES : cassure tenue avec initiative (configurations B, E, F) [J3] barres 60 s, signal ES, position 1 MES ; contexte gamma SPX 
- FLUXES : expansion en gamma négatif (configuration C) [J1] barres 60 s, signal ES, position 1 MES ; contexte gamma SPX 
- FLUXES : gamma, delta, vanna et charm des options en séance [J1] FederGEX SPX et SPY toutes les 5 s ; conventions de signe no
- Collier trimestriel de JPMorgan [J1] positions d'options
- Semaine d'expiration, vanna et charm, quatre sorcières [J1] calendrier des échéances
- Règlement du VIX [J1] options SPX, absentes
- Épinglage sur les prix d'exercice [J1] intérêt ouvert, payant
- Calendrier des options à 0 jour comme expérience naturelle [J1] minutes NQ et calendrier des échéances

## Portefeuilles et autres marchés
- Tournoi 6 : sept familles sur cinq autres marchés [I1] RTY, YM, GC, CL, 6E
- Suivi de tendance multi-marchés [?3,J2] ETF et futures, journalier
- Prime de risque : tout acheter à risque égal [R1] 40 futures, journalier
- Portage de devises [I1] devises
- Momentum croisé, valeur, tournant du mois sur 40 futures [I1] 40 futures / actions
- Portage croisé sur 40 futures [I1] 40 futures
- Paires cointégrées [I1] ETF, actions
- Actions technologiques au meilleur élan [?1,I1] XLK et actions, mensuel
- Heures fixes du dogecoin [I1] DOGE/USDT, 5 min
- Cassure de 30 minutes du bitcoin [I2] BTC Coinbase ; 5 min
- Cassure de l'ouverture de Londres, or [I2,?1] MGC ; 5 min HistData
- Moyennes 20/50 sur neuf actifs [I1] cryptos et fonds cotés, quotidien
- Effets publiés sur fonds et cryptos [I1] SPY, QQQ, BTC, 22 fonds
- Élan de quatre semaines des cryptos [?1] bitcoin, ether

## Régimes
- Exposition selon la volatilité (jour, mois) [I2] actions
- Régime du matin (ratio de variance) [I1] NQ
- Où se trouve l'élan du NQ [O1] NQ
- Choix du robot selon le régime [I2] NQ 1 minute, séance
- Supertrend : filtres de régime ou d'agents [I3] NQ 1 minute, Supertrend 10-3 en bougies de 5 min, 1 MNQ simu
- FLUXES : régimes et volatilité [J3] tables de fusion ES
- Fonds à volatilité cible [J1] flux estimés, non possédés
- Corrélation des méga-capitalisations [J1] cours des 10 grandes valeurs

## Retour à la moyenne
- Rebond après une forte baisse [?1,J1] NQ/MNQ, séance
- RSI(2) quotidien [?4,J1,I1] NQ/MNQ, décision à 15 h 50
- Retours de quelques jours (Double 7, IBS, baisse de 5 jours) [I1] NQ, ES
- Retours de quelques jours sur or, pétrole, euro et taux [I1] GC, CL, 6E, ZN, journalier
- Contre une grande ouverture ou un grand mouvement [I6] NQ, ES ; 1 min
- Nombres ronds [I3] NQ, ES
- Écart d'ouverture repris (« Oops ») [I1] NQ
- Fausse cassure [I4] NQ
- Bandes de Bollinger [I3] NQ ; 5 min
- RSI(2) en séance [I2] NQ ; 5 min
- Retour au VWAP à l'intérieur de la zone [I1] NQ, ES ; 1 min
- Bandes autour du VWAP [I2] NQ 1 minute, séance
- Oscillateurs quotidiens de manuel (Z-score, stochastique) [I2] barres quotidiennes NQ, 1 MNQ, frais compris (page : NQ, ES,
- Contre un grand mouvement selon le volume [I1] minutes NQ et ES

## Robots suivis
- Scalping M5 Pro (premier robot, 2025) [J1] BTC, ETH, XAU ; 5 min
- Robots rejoués ou suivis en direct (bilan) [O2,?1] minutes NQ, moteurs des bots, 1 et 4 MNQ
- Outils, contrôles et lectures [O7,?1] 9 marchés en minutes (IEF, TLT en 5 min)

## Supertrend
- Supertrend 10-3 sur 5 minutes [R1,I6,O1,?3] NQ ; 5 min
- Supertrend : ajouter à un trade gagnant [?3] NQ 1 minute, séance
- Supertrend sur d'autres marchés [I1] ES, RTY, YM, or, pétrole, euro
- Supertrend : C inverse (structure à l'envers) [?1] NQ 1 minute, Supertrend 10-3 en bougies de 5 min, 1 MNQ simu
- Indicateurs de tendance quotidiens de manuel (Supertrend, Keltner, momentum double, moyennes) [I4] barres quotidiennes NQ, 1 MNQ, frais compris (page : NQ, ES,
- Indicateurs à la mode de TradingView [I2] minutes du NQ, séances complètes

## Zone de bruit
- Zone de bruit [R7,I3,?1] NQ/MNQ, 1 min
- Zone : réglages et sorties [I33,J1] NQ
- Zone : filtres [I6,R1,?1,J2] NQ
- Zone inversée [I1] 27 marchés
- Zone : ajouter à un trade gagnant [?2,I1] NQ ; 1 min
- Zone : C2 (pas de retour après une perte) [R1] NQ 1 minute, séance
- Zone : Q1 (sens de l'ouverture) [R1,?1] NQ 1 minute, séance
- Zone : Z12 (pas de trade si VIX > VIX à 3 mois) [R1] NQ 1 minute, séance ; VIX
- Zone de bruit la nuit [I2] HistData 5 min : NQ, ES, or