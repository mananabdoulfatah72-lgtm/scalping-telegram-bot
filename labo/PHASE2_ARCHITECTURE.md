# Laboratoire quantitatif multi-actifs : architecture scientifique et technique (phase 2)

Version 1.0, 26 décembre 2026. Document de conception : il ne contient aucun résultat nouveau et aucun code existant n'est modifié.

**But :** découvrir, ou rejeter, des avantages statistiques exploitables. Un laboratoire qui conclut « rien d'exploitable » avec des preuves solides a fait son travail.

## 1. Principes non négociables

| # | Principe | Conséquence concrète |
|---|---|---|
| 1 | **Indépendance** | `labo/` n'importe aucun code de FLUXES, du Supertrend, de C inverse, de la zone ou des anciennes machines. Ils entrent par un seul point : une liste de trades ou de gains quotidiens, comme benchmarks. |
| 2 | **D'abord l'information, ensuite la stratégie** | On cherche ce qui prédit une distribution future (rendement, volatilité, liquidité). Une règle de trading n'est construite que si l'information dépasse les frais. |
| 3 | **Le temps commande** | Toute variable porte l'heure à laquelle elle est connue. Une variable non datée est refusée. |
| 4 | **Une période ne se recycle pas** | Le registre des périodes calcule seul si une période est vierge. Personne ne peut la déclarer vierge à la main. |
| 5 | **Valeur ajoutée obligatoire** | Un moteur qui n'améliore pas le modèle sans lui est débranché. |
| 6 | **Pas de modèle sans données** | Aucun moteur n'est prévu pour des données absentes. |
| 7 | **Aucun ordre** | Aucune fonction d'envoi d'ordre, vérifié par un test. |

## 2. Architecture globale

```mermaid
flowchart TB
  S[(Sources brutes, lecture seule)] --> D[1. Données]
  D --> V[2. Variables datées]
  V --> MI[3a. Microstructure]
  V --> CA[3b. Inter-marchés]
  V --> IM[3c. Intraday et macro]
  V --> RG[3d. Volatilité et régimes]
  MI & CA & IM & RG --> AD[4. Découverte d'alpha]
  AD --> II[5. Information incrémentale]
  II --> EX[6. Exécution et frais]
  EX --> VA[7. Validation]
  BM[Benchmarks : Supertrend, C inverse, zone, RSI 2] --> VA
  VA --> RD[8. Densité quotidienne en R]
  RD --> KG[9. Surface de croissance de Kelly]
  RD --> PF[10. Portefeuille]
  PF <--> KG
  KG & PF --> DE[11. Fiches de décision manuelles]
  RE[(Registre central : hypothèses, périodes, essais)] --- AD
  RE --- VA
  RE --- D
```

Les flèches vont dans un seul sens. Kelly et le portefeuille ne renvoient jamais d'information vers la découverte : sinon le choix d'une hypothèse dépendrait de son gain passé.

## 3. Organisation des modules

```
labo/
  PHASE2_ARCHITECTURE.md   ce document
  RAPPORT_PHASEn.md        un rapport par phase, échecs compris
  donnees.py               catalogue, chargement, contrôles, séances
  registre.py              registre en ajout seul, chaîné, périodes consommées
  stats.py                 tests, bootstrap, tests multiples, validation croisée
  variables.py             variables datées, sans choix de stratégie
  information.py           modèles emboîtés, gain d'information
  decouverte.py            hypothèses, filtres, jumeaux de bruit
  execution.py             frais, glissement, contraintes
  rdensite.py              distribution quotidienne en R
  kelly.py                 surface de croissance
  portefeuille.py          combinaison et contributions au risque
  registre/                hypotheses.jsonl, experiences.jsonl, periodes.jsonl
  resultats/               résultats agrégés seulement, jamais de prix
  tests/                   un fichier par module
```

Un module est créé seulement quand sa phase commence. Chaque module porte une constante `VERSION`, écrite dans chaque expérience.

## 4. Contrats d'entrée et de sortie

Règle commune : une sortie comporte toujours la version, l'empreinte des données et l'heure de disponibilité.

| Moteur | Entrée | Sortie | Contrôle propre | Mesure de sa qualité |
|---|---|---|---|---|
| Données | fichier source + empreinte SHA-256 | `Marche` : matrices [séance, minute] o, h, l, c, v ; contrat ; masque de validité | doublons, cohérence, trous, échéances | part de séances valides, écart avec une seconde source |
| Variables | `Marche` | table [instant, variable] + heure « connue à » | test du futur effacé | aucun changement quand le futur est remplacé |
| Microstructure | transactions, premier niveau du carnet | flux signé, déséquilibre, écart, intensité, impact | séances minces retirées | gain d'information hors échantillon |
| Inter-marchés | variables de plusieurs marchés, même horloge | rendements et flux décalés des autres marchés, bêtas et corrélations glissants | aucun décalage négatif | gain au-delà du marché seul |
| Intraday et macro | horaire, dates datées | profil horaire, distance aux annonces, choc mesuré après l'annonce | date connue avant l'événement | gain au-delà de l'heure seule |
| Volatilité et régimes | rendements passés | volatilité prévue, probabilité de régime **filtrée** | jamais de probabilité lissée avec le futur | erreur QLIKE contre une référence simple |
| Découverte | hypothèse enregistrée + variables | effet, incertitude, p, jumeau de bruit | hypothèse écrite avant le calcul | taux de fausses découvertes sur bruit |
| Information incrémentale | modèle de base, modèle élargi | gain hors échantillon + intervalle | mêmes instants, mêmes plis | taux d'erreur mesuré sur simulation |
| Exécution | prévision ou signal | trades nets, avec frais et contraintes | prix de la minute suivante | reproduit les benchmarks connus |
| Validation | trades nets + historique des essais | niveau de preuve E0 à E5 | consulte le registre des périodes | ne peut pas être forcée |
| Densité R | gains quotidiens, risque **fixé avant le trade** | distribution prédictive du jour en R | R jamais calculé après coup | calibration (PIT) et CRPS |
| Kelly | densité R, dépendances, contraintes | surface de croissance avec incertitude | avantage nul → mise nulle | couverture des intervalles simulés |
| Portefeuille | densités et gains de plusieurs stratégies | poids, risque marginal, pertes communes | bat le partage égal ou l'utilise | résultat glissant hors échantillon |
| Décision | règles E4 ou E5 seulement | fiche lisible, sans ordre | refuse toute règle sous E4 | |

## 5. Architecture des données

**Trois couches.**
1. **Brut** : lu depuis l'historique Git déjà existant, à un commit fixe, jamais réécrit.
2. **Normalisé** : fichiers locaux hors du dépôt, reconstruits à la demande et identifiés par empreinte.
3. **Résultats** : seuls des agrégats entrent dans le dépôt.

**Règles de construction**
- Horloge : heure de New York. Une barre t est connue à la fin de la minute t.
- Une minute sans échange reste **absente** ; elle n'est pas inventée. Un report du dernier prix est marqué comme tel.
- Aucun rendement ne traverse un changement de contrat : le contrat continu n'est pas ajusté.
- Séance commune des 7 marchés en minutes : 9 h 30 à 13 h 29. Un test commun ne sort pas de cette fenêtre.
- Un ETF (IEF, TLT) n'est jamais nommé « ZN ». C'est une approximation, écrite comme telle.

### Licence CME et redistribution : règle appliquée dès maintenant

- L'accord Databento, lu par extraits, limite les données tierces à un **usage interne**, et sa définition de la redistribution couvre aussi l'information qui en est tirée. FederGEX interdit également le partage.
- **Le laboratoire n'ajoute donc aucune donnée de marché dans le dépôt public**, ni prix, ni transactions, ni séries permettant de les reconstruire. Un test bloque ces fichiers.
- Il n'y publie que du code, des statistiques agrégées et des empreintes. Leur statut exact reste à confirmer par écrit auprès de Databento.
- **Le problème ancien demeure** : des prix CME sont déjà dans les branches publiques. Le laboratoire ne peut pas le régler seul. Deux solutions, qui dépendent du propriétaire :

| Solution | Avantage | Risque |
|---|---|---|
| Rendre ce dépôt privé | rapide, protège aussi l'historique | robots limités par le quota GitHub (2 000 minutes par mois en offre gratuite) ; page publique peut-être coupée |
| Nouveau dépôt privé pour les données et le laboratoire | robots intacts | il faut aussi retirer les données de l'ancien historique, opération irréversible |

**Conseil :** rendre le dépôt privé après avoir ralenti `bot.yml`, qui tourne toutes les 5 minutes. Ceci n'est pas un avis juridique.

## 6. Registre central

Trois journaux en **ajout seul**. Chaque ligne contient l'empreinte de la précédente : une ligne modifiée ou effacée casse la chaîne et un test échoue.

| Journal | Contenu |
|---|---|
| `hypotheses.jsonl` | identifiant, énoncé, mécanisme supposé, qui paie, variables, cible, horizon, marchés, critère, nombre de variantes prévu, date |
| `experiences.jsonl` | hypothèse, version du code, commit, empreinte des données, période, paramètres, graine, effet, intervalle, p, niveau |
| `periodes.jsonl` | marché, début, fin, usage (recherche, contrôle, affichage), date de première ouverture |

**Statut d'une période, calculé et jamais saisi :**
- `consommée` si elle touche une ligne du journal, ou si elle précède l'enregistrement de l'hypothèse ;
- `vierge` seulement si toutes ses séances sont **postérieures** à l'enregistrement de l'hypothèse et jamais ouvertes pour elle.

Changer un paramètre crée une **nouvelle hypothèse**, avec une nouvelle date. L'ancienne période de validation devient donc automatiquement consommée pour elle.

**Point de départ :** tout l'historique jusqu'au 26 décembre 2026 est consommé, pour tous les marchés. Le projet a déjà évalué environ 2 millions de stratégies dessus, dont 224 règles autour du Supertrend. Ces anciens essais sont inscrits en bloc, avec leur source.

## 7. Cinq statuts de résultat

| Niveau | Nom | Condition |
|---|---|---|
| E1 | **Exploratoire** | effet mesuré, sans preuve ; tout commence ici |
| E2 | **Statistiquement significatif** | p < 5 % **après** correction de tous les essais de la famille, avec dépendance temporelle |
| E3 | **Robuste** | E2, et même signe dans au moins 2/3 des sous-périodes, des réglages voisins et des marchés comparables ; survit au retrait des 5 meilleurs jours |
| E4 | **Validé hors échantillon** | E3, puis réussite sur une période `vierge`, une seule fois, critère et durée fixés avant |
| E5 | **Exploitable** | E4, et gain net positif avec frais sévères, taille possible de 1 micro, et contraintes du compte |

- Les colonnes « statistique » et « économique » sont toujours affichées ensemble. Un effet peut être E3 et perdre de l'argent après frais : il est alors marqué **« réel mais non exploitable »**.
- La période 2023-2026 peut servir de contrôle descriptif. Elle ne donnera **jamais** E4.

## 8. Moteur de découverte d'alpha

**Il part de questions, pas d'indicateurs.** Une hypothèse est une phrase de cette forme :

> Quand [état connu à t], la distribution de [cible] entre t et t+h change de [direction], parce que [mécanisme], et la contrepartie est [qui paie].

| Famille | Cibles possibles | Données suffisantes aujourd'hui ? |
|---|---|---|
| Rendements | moyenne, quantiles, signe | oui, 7 marchés en minutes |
| Volatilité | volatilité réalisée, queues | oui |
| Flux d'ordres | rendement à 1-60 minutes | partiellement : 131 séances NQ, 25 ES |
| Liquidité | écart, déséquilibre du premier niveau | partiellement, mêmes séances |
| Entre actifs | rendement et volatilité d'un autre marché | oui en prix ; en flux, seulement les séances communes NQ-ES |
| Régimes | changement des paramètres | oui |
| Intraday | profil par minute, ouverture, fin | oui, séance de jour |
| Macro | réaction après une annonce | dates de la Fed ; chocs mesurés par le marché ; **pas de surprise** |

**Deux voies**
- **Voie A, théorie :** 10 à 20 hypothèses avec mécanisme économique, contrôle de Holm.
- **Voie B, balayage :** exploration large de relations entre variables simples. Le budget d'essais est fixé avant. Le même balayage tourne sur des **jumeaux de bruit** qui gardent la volatilité, l'heure et la dépendance, mais détruisent le lien étudié. Le meilleur vrai résultat doit battre 95 % des meilleurs résultats de bruit.

**Arrêt :** une hypothèse rejetée le reste. Une variante doit apporter une raison nouvelle, et compte comme un essai.

## 9. Information incrémentale

Ordre fixe, pour ne pas choisir l'ordre qui arrange :

| Modèle | Ajoute |
|---|---|
| M0 | heure de la journée |
| M1 | prix passés du marché |
| M2 | volatilité et régime |
| M3 | flux d'ordres du marché |
| M4 | prix des autres marchés |
| M5 | flux d'ordres des autres marchés |
| M6 | événements macro |

- **Mesure :** gain de R² hors échantillon pour un rendement, QLIKE pour une volatilité, gain logarithmique pour une distribution.
- **Test :** modèles emboîtés, statistique de Clark-West, erreurs tenant compte de la dépendance, confirmée par bootstrap de séances entières.
- **Contribution marginale :** résultat avec et sans chaque bloc, dans l'ordre fixe puis en retirant un bloc du modèle complet. Un bloc utile seul mais inutile dans le modèle complet est **redondant**.
- **Valeur économique :** le mouvement prévu dans le meilleur décile est comparé aux frais d'un aller-retour.
- **M5 n'est qu'exploratoire** : une vingtaine de séances communes entre NQ et ES ne permet aucune conclusion.

## 10. Densité quotidienne en R

1. **R est fixé avant le trade** : le risque prévu en dollars, pas la perte constatée. Une stratégie sans stop utilise une perte type annoncée d'avance, avec la volatilité connue la veille.
2. **Mélange :** probabilité de ne pas trader + centre de la distribution lissé + queues de Pareto généralisées, chaque queue estimée à part.
3. **Dépendance :** volatilité conditionnelle et blocs de jours. L'indépendance des jours n'est pas supposée.
4. **Incertitude :** des centaines de densités plausibles, obtenues par bootstrap de blocs, au lieu d'une seule courbe.
5. **Contrôle :** les prévisions doivent être calibrées sur des jours futurs (test PIT) et battre l'histogramme passé (CRPS).

## 11. Surface de croissance de Kelly

**Croissance étudiée :** g(f) = E[log(1 + f·R)], calculée sur les trajectoires et non avec la formule classique.

**Axes :** fraction risquée, avantage supposé, volatilité, pire baisse permise. **Sorties :** croissance médiane et 5e centile, probabilité de perte, pire baisse, probabilité de ruine.

**L'incertitude est centrale :**
- L'espérance suit une loi a posteriori, avec un a priori **centré sur zéro**, d'autant plus serré que le nombre d'essais est grand. Une stratégie choisie parmi beaucoup est donc fortement rabotée.
- La fraction conseillée maximise la croissance **prudente** (25e centile), sous deux contraintes : ruine < 5 % et pire baisse sous la limite du compte.
- Si la probabilité a posteriori d'un avantage positif est sous 95 %, la mise conseillée est **zéro**.
- Kelly plein est affiché, jamais conseillé. Les fractions 1/2, 1/4 et 1/8 sont comparées.
- Avec 1 micro, la taille est un entier. Si la fraction conseillée est sous 1 contrat, la réponse est « ne pas trader ce compte ».
- Les stratégies sont tirées **ensemble, par jours entiers**, pour garder les pertes communes.
- Challenge et compte personnel sont séparés : dans un challenge, on calcule la probabilité d'atteindre la cible avant le plancher, pas la croissance à long terme.

## 12. Portefeuille

- Chaque stratégie est jugée seule, puis ensemble, sur les **mêmes jours**.
- Référence obligatoire : partage égal du risque. Les autres méthodes (variance minimale, parité des risques, diversification maximale, perte extrême moyenne) doivent la battre en glissant.
- Moyenne-variance classique : affichée pour information, car elle amplifie les erreurs d'estimation.
- Covariance : méthode de Ledoit-Wolf, comparée à une version simple.
- Pertes : corrélation des mauvais jours, probabilité de pertes simultanées, contribution de chaque stratégie à la perte extrême.
- **Contribution marginale :** portefeuille avec et sans la stratégie. Une stratégie peu rentable mais décorrélée peut être utile ; une stratégie rentable mais redondante peut être retirée.

## 13. Méthodes retenues, par utilité

| Méthode | Usage | Statut |
|---|---|---|
| Bootstrap de blocs, permutations, Holm, max-T | tous les jugements | cœur |
| Régression pénalisée, modèles emboîtés | information incrémentale | cœur |
| HAR, GARCH à queues épaisses | volatilité | cœur |
| Pareto généralisée | pertes extrêmes | cœur |
| Bayésien avec rétrécissement | Kelly, espérance | cœur |
| Ledoit-Wolf, optimisation convexe | portefeuille | cœur |
| Chaînes de Markov cachées | régimes, si elles battent un seuil simple de volatilité | à prouver |
| VAR, VECM, cointégration | liens entre marchés, si gain hors échantillon | à prouver |
| Arbres de décision | interactions, seulement après un modèle linéaire | à prouver |
| ARIMA | référence simple | référence |
| Mouvement brownien géométrique | **monde nul** des simulations | référence |
| Inférence causale | événements datés (Fed) seulement | limité |
| Calcul d'Itô, probabilité risque-neutre | aucune décision ne les demande sans données d'options | non prévu |
| Impact passif, position dans la file | données absentes | **exclu** |

## 14. Architecture de validation

```mermaid
flowchart LR
  A[2011-2018 recherche] --> B[2019-2022 contrôle] --> C[2023 à déc. 2026 descriptif, consommé] --> F[Séances futures : seule vraie validation]
```

- Marchés commençant en 2016 : recherche 2016-2019, contrôle 2020-2022.
- Validation glissante, **purgée** : toute étiquette qui chevauche le test est retirée de l'apprentissage, avec une séance d'embargo.
- Unité de rééchantillonnage : la séance entière, par blocs de 20.
- Exécution : prix de la minute suivante, frais du projet, puis frais sévères.

**Combien de séances faut-il ?** Calcul pour un test à 5 % avec 80 % de chances de détecter l'effet :

| Vrai Sharpe annuel | Séances nécessaires | Durée |
|---|---|---|
| 1 | 1 558 | 6,2 ans |
| 2 | 390 | 1,5 an |
| 3 | 173 | 8 mois |

Une stratégie quotidienne moyenne ne sera donc **pas prouvée en quelques semaines**. Les effets à fréquence élevée se prouvent plus vite, mais les frais les mangent souvent.

## 15. Dépendances logicielles

- **Python 3.13** ; numpy, pandas, scipy, statsmodels, scikit-learn, numba, arch, cvxpy ; pytest. Toutes installées et essayées en phase 1.
- Versions figées dans `labo/requirements.txt`. Aucune licence payante. Aucun service en ligne nécessaire au calcul.
- Pas de base de données, de serveur ni de carte graphique tant qu'un besoin mesuré ne l'exige pas.

## 16. Besoins en données et achats progressifs

**Règle :** un achat doit nommer l'hypothèse débloquée, le résultat qui le rendrait inutile et son prix demandé avant commande.

| Étape | Données | Coût | Justification | Condition |
|---|---|---|---|---|
| 0 | tout l'existant ; IEF, TLT 5 minutes (2016-2026) pour les taux ; HistData pour la nuit | 0 $ | couvre les phases 3, 4, 6, 7 | maintenant |
| 1 | enregistrement FLUXES chaque séance (carnet à 10 niveaux ES) | abonnement DOM déjà utilisé, à vérifier | seul moyen gratuit d'accumuler le carnet | maintenant, sur le PC |
| 2 | dates d'annonces et versions historiques (ALFRED, clé gratuite) | 0 $ | macro sans surprise | clé créée par le propriétaire |
| 3 | ZN en minutes | quelques dizaines de $ supposées, devis obligatoire | remplacer IEF par le vrai future | si les taux apportent une information en phase 6 |
| 4 | transactions NQ, 2 ans | environ 290 $ (0,57 $ par séance payé en octobre) | confirmer un effet de flux | si la phase 5 trouve un effet dépassant les frais |
| 5 | transactions ES sur les mêmes séances que NQ | devis | tester M5, le flux entre marchés | si l'étape 4 est positive |
| 6 | consensus économique daté | prix inconnu | surprises macro | si les dates seules montrent un effet |
| Exclu | carnet profond historique | environ 100 $ par jour de données | hors de proportion avec un compte de 50K | non |

Un solde Databento impayé de 88,01 $ est noté dans le projet : il faut le régler avant tout achat chez eux.

## 17. Plan priorisé et critères de passage

Priorité aux phases qui peuvent **tuer une mauvaise idée au moindre coût**.

| Phase | Livrable | Critère de passage, fixé maintenant |
|---|---|---|
| 3. Données | catalogue, chargeur, contrôles, registre | empreintes enregistrées ; 0 doublon ; 0 prix incohérent ; ≥ 99 % des minutes NQ communes à moins d'un tick de la source en secondes ; benchmark A : 9 705 trades retrouvés, C inverse aussi ; futur effacé : 0 changement ; relecture identique |
| 4. Statistiques | tests, bootstrap, validation purgée | faux positifs entre 3 % et 7 % pour un seuil de 5 %, avec volatilité variable et queues épaisses ; erreur de famille ≤ 7 % ; effet simulé retrouvé ≥ 80 % du temps à la taille prévue |
| 5. Microstructure | information du flux et du carnet | effet hors échantillon significatif après correction ; comparaison aux frais toujours publiée |
| 6. Inter-marchés | M4 contre M2, rendement et volatilité | gain hors échantillon, p corrigé < 5 % |
| 7. Intraday et macro | M0 et M6 | idem |
| 8. Découverte | voies A et B | bat les jumeaux de bruit, puis E3 |
| 9. Densité R et Kelly | les deux moteurs | intervalles à 90 % couvrant 85 à 95 % des cas simulés ; mise nulle ≥ 90 % du temps sans avantage |
| 10. Portefeuille | combinaison des benchmarks et candidates | bat le partage égal en glissant, sinon le partage égal est gardé |
| 11. Validation globale | candidats gelés | séances vierges seulement |
| 12. Décision | fiches manuelles | refuse toute règle sous E4 |

**« Passer » une phase veut dire que l'outil est fiable et que la question a une réponse. Une réponse négative est une phase réussie.** Un moteur sans valeur ajoutée est documenté puis débranché.

## 18. Risques principaux

| Risque | Parade |
|---|---|
| Aucun avantage exploitable n'existe à notre échelle | le dire tôt, sans dépenser |
| Se rassurer avec 2023-2026 | niveau E4 impossible par construction |
| Effets réels mais plus petits que les frais | comparaison aux frais avant toute stratégie |
| Trop peu de séances de flux | statut exploratoire obligatoire |
| Système trop gros | un module par phase, retiré s'il ne sert pas |
