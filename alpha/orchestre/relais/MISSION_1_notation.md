# Fiche de mission : noter dix hypothèses de recherche, à l'aveugle

Vous êtes un chercheur indépendant. Une équipe cherche un avantage statistique réel sur les contrats à terme du Nasdaq 100 (NQ) et du S&P 500 (ES), utilisable à la main, en séance, avec position fermée le soir. Frais : environ 0,5 point de base par aller-retour (1 pb = 0,01 %). Déjà essayé sans succès durable : 453 expériences sur les prix, le flux d'ordres et le gamma quotidien. Toute l'histoire des prix depuis 2011 a servi à chercher ; seules une source jamais ouverte ou des séances futures peuvent encore prouver quelque chose.

Votre travail : donner à chaque hypothèse six notes entières de 1 à 5, selon l'échelle ci-dessous, sans indulgence. Ne cherchez rien sur le web. Ne notez pas la qualité du texte. Une note haute sans raison est une faute.

## Échelle
- **originalite** (Originalité par rapport aux recherches existantes) : 5 = source jamais ouverte et phénomène jamais testé ; 4 = source en main jamais utilisée pour cela, ou voisin testé une fois ; 3 = phénomène testé en partie ; 2 = variante d'une idée déjà testée plusieurs fois ; 1 = presque déjà rejetée.
- **donnees** (Qualité des données nécessaires) : 5 = officielles, datées, complètes, en main ; 4 = bonnes, un défaut ; 3 = bonnes mais à obtenir, ou deux défauts ; 2 = bruitées ou incertaines ; 1 = introuvables.
- **plausibilite** (Plausibilité économique) : 5 = acteur forcé et effet publié sur l'indice, confirmé ; 4 = acteur forcé et effet publié sur un marché voisin, confirmé ; 3 = effet publié ailleurs, avec des preuves contraires ; 2 = logique mais sans preuve, ou preuve ancienne ; 1 = sans preuve, avec des indices contraires.
- **cout** (Coût de calcul et de collecte) : 5 = gratuit et en main ; 4 = gratuit, quelques heures ; 3 = gratuit mais plusieurs jours, ou aide nécessaire ; 2 = payant ou prix inconnu ; 1 = plus de 200 $.
- **surapprentissage** (Risque de surapprentissage (5 = faible)) : 5 = une mesure, un sens fixé par la théorie, aucun réglage ; 4 = un seul choix à fixer ; 3 = un indice à construire ; 2 = beaucoup de définitions possibles ; 1 = recherche libre.
- **validation** (Possibilité de validation indépendante) : 5 = plus de 2 500 séances jamais utilisées ainsi ; 4 = 1 500 à 2 500 ; 3 = 750 à 1 500, ou données rapides qui s'accumulent ; 2 = 300 à 750 événements ; 1 = moins de 400 événements ou horizon de plusieurs semaines.

## Les dix hypothèses
### H01 — L'enchère de clôture
Question : Quand l'enchère de clôture pousse le prix d'un côté, le prix revient-il entre 16 h et 17 h ?
Mécanisme : Les fonds indiciels doivent acheter ou vendre au prix de clôture, quel que soit ce prix. Dans les dix dernières minutes, les Bourses publient ce qui manque d'un côté. Ceux qui prennent l'autre côté se font payer : le prix est poussé, puis revient quand la pression s'arrête.
Mesure : Total net en dollars des ordres sans contrepartie (actions du S&P 500 et du Nasdaq 100), première publication après 15 h 55, divisé par sa moyenne absolue des 60 séances d'avant. Prévision : De 16 h 01 à 16 h 55 : sens inverse du déséquilibre, les jours où il dépasse sa médiane.
Données : À obtenir. Mesure comparable depuis avril 2019 à condition de lire la publication de 15 h 55 : celle de 15 h 50 oubliait une partie des ordres jusqu'au 9 août 2024. Historique vendu par Databento depuis mai 2018, prix inconnu. Pilote gratuit : jeu Kaggle « Optiver », environ 200 actions du Nasdaq, toutes les 10 secondes, dates masquées.
Déjà fait : Sur les prix seulement : élan de la dernière demi-heure (7 expériences, rejeté) et heure de 16 h à 17 h (5 règles, 0 retenue). Le déséquilibre lui-même n'a jamais été ouvert.
Preuves pour : Actions : 32 points de base d'écart entre extrêmes, environ 83 % temporaire ; pour les actions liquides, un tiers à la moitié du retour arrive dans la demi-heure après la clôture. Preuves contre : Réaction moyenne de 5,5 points de base, intégrée presque tout de suite (Nasdaq). Aucune étude trouvée sur l'indice ou les contrats à terme. Les règles de publication ont changé en 2018, 2019, août 2024 et août 2026 : la mesure n'est jamais tout à fait la même.
Observations : 1 929 (avril 2019 à décembre 2026). Plus petit effet visible : 2,5 pb par jour joué (la moitié des séances).

### H02 — Mouvement avec ou sans nouvelle
Question : Un mouvement du matin porté par un afflux de dépêches continue-t-il, alors qu'un mouvement sans nouvelle revient ?
Mécanisme : Une vraie information change la valeur : les investisseurs lents suivent et le mouvement continue. Sans information, le prix a bougé parce que quelqu'un devait acheter ou vendre : il revient.
Mesure : Nombre de dépêches économiques de 8 h à 10 h 55, comparé aux 60 séances d'avant à la même heure ; mouvement du NQ de 9 h 30 à 11 h. Prévision : De 11 h 05 à 15 h 55 : sens du mouvement si l'afflux est dans la moitié haute, sens inverse sinon.
Données : Archive publique GDELT 2.0, gratuite, toutes les 15 minutes depuis le 18/02/2015 ; 160 fichiers sur 160 présents dans mon sondage, heure réelle de dépôt conservée. Seconde source : dépêches Benzinga par Alpaca depuis 2015 (compte gratuit, accès aux nouvelles à vérifier).
Déjà fait : Aucun texte de nouvelle n'a jamais été étudié. Voisins sur les prix : régime du matin, mouvement régulier du matin, retour après un grand mouvement (rejetés).
Preuves pour : Actions, à la journée : retour sans nouvelle, continuation avec nouvelle identifiée. Indice : élan intrajournalier plus fort les jours de grandes annonces. Preuves contre : Aucune étude trouvée sur l'indice en séance. L'élan intrajournalier s'est affaibli depuis sa publication.
Observations : 2 738 (2016 à 2026) ; 2015 sert à construire l'indice. Plus petit effet visible : 4,7 pb par séance.

### H03 — Dollar et or avant l'ouverture
Question : Quand le dollar et l'or réagissent avant 9 h 30 et que le Nasdaq n'a pas suivi, rattrape-t-il pendant la séance ?
Mécanisme : À 8 h 30, les marchés du dollar, de l'or et des taux lisent les chiffres en premier. Les fonds d'actions traitent surtout après 9 h 30. Un écart entre les deux lectures devrait se refermer pendant la séance.
Mesure : Mouvement de l'euro et de l'or de 8 h 20 à 9 h 29, traduit en mouvement attendu du NQ par une relation apprise sur les 250 séances d'avant ; écart entre l'attendu et le réel. Prévision : De 9 h 35 à 15 h 59 : sens de l'écart.
Données : En main : euro et or à la minute depuis le 04/01/2016, NQ la nuit par heure depuis 2010.
Déjà fait : Choc du dollar à 8 h 30 comme filtre de la zone (2 règles, fichier en partie faux) ; confirmation par d'autres marchés (5 règles, échec) ; avance-retard à la minute après 9 h 30 : réel, mais 3 à 8 % des frais.
Preuves pour : Aucune étude trouvée. Preuves contre : Le contrat S&P 500 absorbe un chiffre en 3 à 4 secondes (2009-2013).
Observations : environ 2 740 (2016 à 2026). Plus petit effet visible : 6,1 pb par séance.

### H04 — Le carnet à dix niveaux
Question : Les dix niveaux du carnet de l'ES annoncent-ils le prix assez loin et assez fort pour une main humaine ?
Mécanisme : Le carnet montre qui attend. Si les vendeurs se retirent, le même achat fait monter le prix davantage.
Mesure : Une seule mesure fixée d'avance : déséquilibre des dix niveaux, pondéré par la distance, moyenné sur une minute. Prévision : Même sens à 1, 5 et 15 minutes.
Données : Enregistrements FLUXES de l'ES (dix niveaux, côté de l'agresseur), depuis le 4/12/2026. Aucun historique. Le NQ n'est pas enregistré.
Déjà fait : Premier niveau du carnet, 23 séances : +0,83 tick à une minute contre 2,6 ticks de frais. Dix niveaux : prévu, jamais jugé.
Preuves pour : Le premier niveau informe bien sur la minute suivante. Preuves contre : Effet trois fois plus petit que les frais, et l'horizon publié se compte en secondes.
Observations : 15 séances au plus fin décembre 2026, une de plus chaque jour. Plus petit effet visible : élevé en nombre d'observations, mais il faut 2,6 ticks bruts.

### H05 — Les adjudications du Trésor
Question : La réaction des taux au résultat de 13 h se transmet-elle au Nasdaq jusqu'à la clôture ?
Mécanisme : Une adjudication mal reçue fait monter les taux longs. Les actions de croissance y sont sensibles et leurs investisseurs réagissent plus lentement.
Mesure : Mouvement du fonds obligataire TLT de 13 h à 13 h 05, les jours d'adjudication à 10 et 30 ans. Prévision : De 13 h 05 à 15 h 59 : même sens que TLT.
Données : En main : dates depuis 2010, TLT en 5 minutes depuis 2016. Aucun résultat d'enchère.
Déjà fait : Adjudications étudiées sur le ZN seulement ; proposées comme filtre de la zone, jamais calculées.
Preuves pour : Aucune étude trouvée. Preuves contre : Aucune étude trouvée.
Observations : 349 jours (2016 à 2026). Plus petit effet visible : 10,9 pb par jour d'adjudication.

### H06 — Les prix d'exercice les plus chargés
Question : Les jours d'échéance, le prix est-il attiré par les prix d'exercice qui portent le plus de contrats ouverts ?
Mécanisme : Les teneurs de marché qui se couvrent achètent sous le prix d'exercice et vendent au-dessus, ce qui ramène le prix vers lui.
Mesure : Distance au prix d'exercice le plus chargé, contrats ouverts de la veille. Prévision : Dernière heure des jours d'échéance : vers ce prix.
Données : À acheter : devis de 119 $ environ pour les options NQ et ES depuis 2011 (compte du fournisseur à régulariser d'abord).
Déjà fait : Gamma quotidien du S&P 500 testé sur 15 ans : rien. Murs d'options du Nasdaq : codés, jamais calculés.
Preuves pour : Attraction mesurée sur le contrat S&P 500 de 1992 à 2009. Preuves contre : Une étude de 2026 ne trouve rien sur 2 294 séances depuis 2016.
Observations : environ 1 150 échéances quotidiennes depuis 2022. Plus petit effet visible : 3,3 pb par échéance (volatilité estimée).

### H07 — Les fonds à levier
Question : Les achats et ventes obligatoires des fonds à levier, pesés par leurs actifs, poussent-ils la dernière demi-heure ?
Mécanisme : Un fonds à levier 3 doit racheter après une hausse et vendre après une baisse, chaque jour avant la clôture.
Mesure : Actifs des fonds x levier x (levier - 1) x mouvement du jour à 15 h 30, divisé par le volume habituel. Prévision : De 15 h 30 à 15 h 59 : même sens que le jour.
Données : Actifs quotidiens des fonds à collecter chez les émetteurs ; minutes en main.
Déjà fait : Élan de la dernière demi-heure testé 7 fois : rejeté. La plupart des variantes perdent après frais, la meilleure n'a qu'un t de 1,89 sur 12 réglages.
Preuves pour : Même signe dans plusieurs études. Preuves contre : Moins de 1 point de base pour un mouvement de 50.
Observations : environ 2 740. Plus petit effet visible : 2,0 pb par séance.

### H08 — La surprise des chiffres
Question : L'écart entre le chiffre publié et le chiffre attendu annonce-t-il la suite de la séance ?
Mécanisme : Une surprise d'inflation ou d'emploi change les taux attendus ; les fonds ajustent leurs positions sur plusieurs heures.
Mesure : (Publié moins attendu) divisé par l'écart-type passé, pour l'inflation et l'emploi. Prévision : De 9 h 35 à 15 h 59 : sens de la surprise.
Données : Aucun chiffre attendu daté en main. Sources payantes ou aux droits non lus, depuis 2008 au mieux.
Déjà fait : Aucune surprise testée. Nuit avant l'emploi : rejetée.
Preuves pour : Fort effet le jour même sur les prix. Preuves contre : Réaction en secondes, et environ 40 % du mouvement précède l'annonce (2008-2014).
Observations : 377 annonces. Plus petit effet visible : 17,6 pb par annonce (volatilité estimée).

### H09 — Le rééquilibrage 60/40 par seuil
Question : Quand les actions pèsent trop dans les portefeuilles 60/40, les fonds vendent-ils le lendemain ?
Mécanisme : Des fonds de pension doivent ramener leurs actions à 60 % quand elles dépassent un seuil, quel que soit le prix.
Mesure : Écart entre le poids des actions et leur cible de 60 %, à la clôture de la veille, dans un portefeuille simulé qui se remet à 60 % quand l'écart dépasse un seuil ; moyenne des seuils de 0 à 2,5 %. Prévision : Séance du lendemain : baisse si les actions pèsent trop, hausse sinon.
Données : En main : S&P 500 et obligations à 10 ans, chaque jour depuis 2000.
Déjà fait : Version « fin de mois » testée 5 fois (meilleure p corrigée 9,4 % ; t 1,24). Version « seuil » jamais calculée.
Preuves pour : Étude NBER, 1997 à 2023 : -16 points de base le lendemain pour un écart-type du signal (-17 pour la version fin de mois), effet presque effacé en deux semaines. Preuves contre : Une reproduction indépendante trouve un Sharpe de -0,20 sur 1990-2026.
Observations : 927 après la période publiée (avril 2023 à décembre 2026). Plus petit effet visible : environ 12 pb par jour joué (la moitié des séances).

### H10 — Le prix du levier
Question : Quand les investisseurs paient cher pour détenir des contrats à terme, le marché baisse-t-il les semaines suivantes ?
Mécanisme : Un écart de prix élevé entre deux échéances, au-delà des taux, montre une forte demande d'achat à crédit, qui se retourne ensuite.
Mesure : Écart annualisé entre les deux premières échéances de l'ES et du NQ, moins le taux sans risque. Prévision : Une à quatre semaines : sens inverse.
Données : En main : les deux premières échéances de 40 contrats, chaque jour depuis 2010.
Déjà fait : Portage croisé sur 40 contrats (rejeté). Jamais comme signal de l'ES ou du NQ.
Preuves pour : Effet publié entre pays (Journal of Finance). Preuves contre : Horizon de plusieurs semaines : incompatible avec un compte qui ferme chaque soir.
Observations : environ 800 semaines, très dépendantes. Plus petit effet visible : environ 28 pb par semaine (volatilité estimée).

## Réponse demandée
1. Un seul bloc JSON, rien d'autre dedans : {"notes": {"H01": [originalite, donnees, plausibilite, cout, surapprentissage, validation], …, "H10": […]}, "trois_choix": ["H..", "H..", "H.."], "probabilite_d_un_avantage_reel_apres_frais_en_pourcent": {"H01": x, …, "H10": x}}
2. Puis, en cinq phrases au plus : la plus grosse faille de vos trois choix, et l'hypothèse la plus surestimée par la description.
3. Si une hypothèse vous paraît impossible à tester sans regarder le futur, dites laquelle et pourquoi.
Mots interdits : « validée », « rentable », « prouvée ».
