# FLUXES, laboratoire de recherche quantitative

28 décembre 2026. Audit de la recherche et nouveau programme. Aucun test lancé sur des prix réels, aucune stratégie modifiée, rien d’acheté. Heures de New York.

> **Trois expériences vraiment nouvelles méritent d’être lancées. Aucune ne l’a encore été, et aucune ne le sera sans votre accord.**
>
> Sur nos 453 expériences, 387 portent sur les indices américains, et 206 n’ont regardé que leur prix passé. La météo, les réserves de gaz et le texte des nouvelles n’ont jamais servi à un test.
>
> Je propose de commencer par trois informations différentes : **la nuit contre le jour sur sept matières premières**, **les grandes actions avant leur indice**, **les positions forcées du bitcoin**. Les données sont gratuites, et les deux premières sont déjà là.
>
> Soyons clairs sur les chances : environ **une sur dix** que cette première vague donne quelque chose à suivre. Si elle échoue, chaque test dira quoi, et la deuxième vague est prête.
>
> Pour les firmes : au hasard, **les 37 offres calculées perdent toutes de l’argent** en lecture prudente. Et rien ne prouve encore que nous faisons mieux que le hasard. Donc pas de challenge maintenant.
>

<details><summary>Les mots techniques de ce rapport</summary>

| Mot | Sens |
|---|---|
| Sharpe | Gain moyen rapporté aux secousses, sur un an. 0 : rien. 1 : bon. 2 : très rare. |
| t, t avant frais, t net | Distance au hasard. Sous 2, rien n’est prouvé. Au-dessus de 3, c’est sérieux. Négatif, la règle perd. « Net » : après frais. |
| Point de base (pb) | 0,01 %. Sur une position de 60 000 $, 1 pb vaut 6 $. |
| Hors échantillon | Des séances que la règle n’a jamais vues quand elle a été choisie. |
| Puissance | La chance qu’un test repère un avantage qui existe vraiment. Si elle est faible, un échec n’apprend rien. |
| Lecture favorable, lecture prudente | Favorable : une règle de firme que je n’ai pas trouvée est supposée absente. Prudente : on ne compte qu’un seul retrait par compte financé. |
| Micro (MNQ, MCL, MGC…) | Le petit contrat, en général dix fois plus petit que le contrat normal (NQ, CL, GC…). |
| Drawdown, profit factor, payout | La pire baisse depuis un sommet. Le total des gains divisé par le total des pertes. Un retrait versé par la firme. |
| Zone de bruit, C inverse, K5, FLUXES, confluences | Vos projets existants. Ils servent de référence et ne sont pas modifiés. |
| Positions ouvertes, contrat perpétuel | Le nombre de contrats encore en cours. Un contrat crypto sans date de fin, souvent joué avec un gros levier. |
| Gamma | Un effet des options : il oblige leurs vendeurs à acheter ou à vendre quand le prix bouge. |
| 5e centile | Le niveau sous lequel on ne trouve que 5 % des valeurs passées. |

</details>


## L’audit : où nous avons cherché

- **453** expériences, pour 177 idées, chacune comptée une fois
- **101** idées rejetées, et 271 expériences invalidées en tout
- **31** idées incertaines, ni mortes ni prouvées
- **30** idées jamais jugées, données absentes ou trop courtes
- **15** références et outils, à garder tels quels

Les graphiques sont dans la page laboratoire-fluxes.html. Ici, leurs chiffres sont en tableaux.

**Nombre d’idées selon l’information utilisée et le marché principal**

| Information | Indices US | Paniers | Crypto | Métaux | Devises | Autres indices | Taux | Énergie | Agricoles | Total |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Prix passé du même marché | 67 | 17 | 4 | 1 | 0 | 0 | 0 | 0 | 0 | 89 |
| Heure ou date connue | 12 | 4 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 18 |
| Prix d’autres marchés | 9 | 6 | 0 | 0 | 1 | 1 | 0 | 0 | 0 | 17 |
| Options, volatilité implicite | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 15 |
| Flux d’ordres et carnet | 13 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 13 |
| Mélange de plusieurs sources | 9 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 10 |
| Flux forcé calculé (fonds, indices, Trésor) | 7 | 0 | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 8 |
| Surprise d’une annonce | 2 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 2 |
| Positions, financement, liquidations | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 1 |
| Physique : météo, stocks, récoltes | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| Texte et attention | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

« Paniers » : l’idée porte sur beaucoup de marchés à la fois. Il manque 4 idées dans ce tableau : elles n’ont pas d’information propre (outils, taille).

Une case domine : le prix passé des indices américains, avec 67 idées et 206 expériences. Deux lignes sont vides : la physique et le texte. Trois colonnes aussi : les taux, l’énergie et les produits agricoles n’ont jamais été le sujet principal d’une idée.


### Les familles épuisées

Épuisée veut dire : la même question, sur les mêmes séances, a déjà reçu trop de réponses. La reposer ne peut plus rien apprendre. C’est surtout le cas des six familles les plus fouillées : cassure de volatilité (91 expériences), suivi de tendance (39 expériences), retour à la moyenne (35 expériences), machines à règles et tournois (28 expériences), heures et dates régulières (24 expériences) et élan (momentum) (21 expériences). Une seule est rouverte, sous une autre forme : le retour à la moyenne entre plusieurs marchés, et plus jamais sur un seul (LAB-01). S’y ajoutent, avec moins d’essais mais une réponse claire à notre vitesse : la classification sur les mêmes mesures, les annonces économiques, la Fed, l’emploi et le microprix.

<details><summary>Les 22 familles, une par une</summary>

| Famille | Idées | Expériences | État des idées |
|---|---:|---:|---|
| Suivi de tendance | 14 | 39 | 8 invalidées, 3 incertaines, 1 jamais jugée, 2 références |
| Retour à la moyenne | 14 | 35 | 12 invalidées, 2 incertaines |
| Arbitrage statistique, portage | 3 | 3 | 3 invalidées |
| Élan (momentum) | 8 | 21 | 5 invalidées, 3 incertaines |
| Cassure de volatilité | 16 | 91 | 7 invalidées, 4 incertaines, 5 références |
| Heures et dates régulières | 13 | 24 | 12 invalidées, 1 incertaine |
| Régimes de volatilité | 8 | 17 | 5 invalidées, 1 incertaine, 1 jamais jugée, 1 outil |
| Déséquilibre du carnet, microprix | 1 | 2 | 1 invalidée |
| Absorption | 2 | 5 | 1 invalidée, 1 jamais jugée |
| Flux d’ordres agressif | 7 | 18 | 4 invalidées, 1 incertaine, 2 jamais jugées |
| Profondeur et liquidité | 1 | 2 | 1 jamais jugée |
| Théorie des enchères | 3 | 3 | 2 invalidées, 1 jamais jugée |
| Apprentissage automatique | 12 | 21 | 5 invalidées, 4 incertaines, 2 jamais jugées, 1 outil |
| Machines à règles et tournois | 18 | 28 | 14 invalidées, 1 incertaine, 2 jamais jugées, 1 outil |
| Annonces économiques, Fed, résultats | 7 | 14 | 5 invalidées, 2 incertaines |
| Texte des nouvelles | 0 | 0 | rien : seulement deux tests scellés, pas lancés |
| Flux institutionnels à date fixe | 8 | 10 | 2 invalidées, 1 incertaine, 5 jamais jugées |
| Relations entre marchés | 9 | 15 | 7 invalidées, 1 incertaine, 1 jamais jugée |
| Options et gamma | 17 | 27 | 4 invalidées, 2 incertaines, 10 jamais jugées, 1 outil |
| Crypto | 3 | 4 | 2 invalidées, 1 incertaine |
| Taille, compte, assemblages | 9 | 61 | 2 invalidées, 3 incertaines, 2 jamais jugées, 1 référence, 1 outil |
| Outils et robots suivis | 4 | 13 | 1 incertaine, 1 jamais jugée, 2 outils |

</details>


### Les résultats invalidés

101 idées sont rejetées. En comptant les essais ratés des autres idées, 271 expériences sont invalidées. Quatre raisons reviennent : aucun effet même sans frais ; un effet réel mais plus petit que les frais ; trop peu de séances pour conclure ; trop d’essais sur les mêmes séances. Elles restent toutes au registre.


### Les hypothèses jamais testées

30 idées ont été écrites sans jamais être jugées.

| Pourquoi | Nombre | Idées |
|---|---:|---|
| FLUXES : la fenêtre d’enregistrement n’est pas finie | 12 | retournement en zone gamma (configuration A) ; cassure tenue avec initiative (configurations B, E, F) ; expansion en gamma négatif (configuration C) ; cassure rejetée et absorption (configuration D1) ; déséquilibres empilés (configuration D2) ; les quatre confluences gelées ; machines de recherche (découverte, interactions, événements, laboratoire) ; dimensions et événements du flux d’ordres ; régimes et volatilité ; gamma, delta, vanna et charm des options en séance ; structure de marché ; contradictions qui bloquent un signal |
| Flux obligés et options, dates connues mais jamais calculés | 12 | Murs d’options du Nasdaq 100 ; Reconstitution du Nasdaq 100 et rééquilibrages trimestriels ; Collier trimestriel de JPMorgan ; Semaine d’expiration, vanna et charm, quatre sorcières ; Fonds à volatilité cible ; Règlement du VIX ; Niveaux de déclenchement des CTA ; Tournant de mois « Dash for cash » ; Épinglage sur les prix d’exercice ; Jours de roulement des futures ; Calendrier des options à 0 jour comme expérience naturelle ; Corrélation des méga-capitalisations |
| Donnée absente | 2 | Carnet profond (murs, retraits d’ordres) ; Déséquilibres d’enchère de clôture (15 h 50) |
| Programme jamais lancé, ou résultat introuvable | 4 | Scalping M5 Pro (premier robot, 2025) ; Réseau de neurones à attention ; Agents de langage (TradingAgents) ; Machine 2 (evolution2), prévue et jamais lancée |


### Les recherches mal documentées

Sur 332 expériences qui ont reçu un verdict, 74 ont une case vide, dans 42 idées. 44 n’ont aucun résultat corrigé écrit, 26 n’indiquent pas la période, 21 n’indiquent pas les données et 10 ne disent pas pourquoi. Ces verdicts ne sont pas faux pour autant, mais on ne peut pas les refaire à l’identique. Le nouveau registre refuse une expérience incomplète.

<details><summary>Les 42 idées concernées, et ce qui manque</summary>

| Idée | Expériences touchées | Ce qui manque |
|---|---:|---|
| Zone : réglages et sorties | 18 | données (17), période (14), raison du verdict (10), résultat corrigé (1) |
| Delta de 30 minutes comme filtre de la zone (H1) | 4 | données (4), période (1) |
| Gestion du compte et de la taille | 3 | résultat corrigé (3) |
| Supertrend 10-3 sur 5 minutes | 3 | résultat corrigé (3) |
| Suivi de tendance multi-marchés | 2 | période (2), résultat corrigé (1) |
| Actions technologiques au meilleur élan | 2 | période (1), résultat corrigé (1) |
| Indicateurs de tendance en 5 minutes (Donchian, EMA, MACD) | 2 | résultat corrigé (2) |
| Réunir des stratégies existantes | 2 | résultat corrigé (2) |
| Tri des trades par apprentissage | 2 | résultat corrigé (2) |
| Supertrend : filtres de régime ou d’agents | 2 | résultat corrigé (2) |
| Supertrend en secours de la zone | 2 | résultat corrigé (2) |
| Prévoir l’agitation de la séance (volatilité) | 2 | résultat corrigé (2) |
| RSI(2) quotidien | 1 | résultat corrigé (1) |
| Dérive de nuit | 1 | résultat corrigé (1) |
| Élan de la dernière demi-heure | 1 | résultat corrigé (1) |
| Cassure de l’ouverture (5 à 60 minutes) | 1 | résultat corrigé (1) |
| Tendance du mois jouée en séance | 1 | résultat corrigé (1) |
| Portage de devises | 1 | période (1) |
| Momentum croisé, valeur, tournant du mois sur 40 futures | 1 | période (1) |
| Veille de la Fed | 1 | période (1) |
| Exposition selon la volatilité (jour, mois) | 1 | période (1) |
| Portage croisé sur 40 futures | 1 | période (1) |
| Paires cointégrées | 1 | période (1) |
| Heures fixes du dogecoin | 1 | période (1) |
| Contre une grande ouverture ou un grand mouvement | 1 | résultat corrigé (1) |
| Gamma du soir et élan en séance | 1 | résultat corrigé (1) |
| Réaction au jour même de la Fed | 1 | résultat corrigé (1) |
| Nuit avant l’emploi et l’ISM | 1 | résultat corrigé (1) |
| Cassure des niveaux de plusieurs jours | 1 | résultat corrigé (1) |
| Cassure des extrêmes de la veille | 1 | résultat corrigé (1) |
| Écart d’ouverture suivi ou comblé | 1 | résultat corrigé (1) |
| Même demi-heure que les jours précédents | 1 | résultat corrigé (1) |
| Soirs de résultats des géantes | 1 | résultat corrigé (1) |
| Mesures savantes du flux (Kyle, VPIN, élan de flux) | 1 | résultat corrigé (1) |
| Week-end du bitcoin | 1 | résultat corrigé (1) |
| Prime de variance (règle) | 1 | résultat corrigé (1), période (1) |
| Modèle sur bougies de 15 minutes | 1 | résultat corrigé (1) |
| Robots rejoués ou suivis en direct (bilan) | 1 | résultat corrigé (1) |
| Rotation entre marchés | 1 | résultat corrigé (1) |
| Zone de bruit la nuit | 1 | résultat corrigé (1) |
| Séance de Tokyo : Nikkei, ouverture et heure de règlement | 1 | résultat corrigé (1) |
| Contre un grand mouvement selon le volume | 1 | résultat corrigé (1) |

</details>


### Ce qui peut encore apporter une information indépendante

Trois choses : des informations peu ou pas lues (positions ouvertes du bitcoin, météo, mouvement de chaque grande action), des comparaisons entre marchés plutôt qu’un marché seul, et des acteurs obligés d’agir. C’est la base des douze hypothèses de la partie 2. Les données qui manquent sont en partie 3.


### Ce que les échecs nous ont appris

1. **Le prix passé des indices américains est épuisé.** 67 idées et 206 expériences l’ont interrogé. Une combinaison de plus relit la même information.
2. **Des effets réels existent, mais plus petits que les frais.** L’élan de fin de séance se voit sur le pétrole, l’or, le gaz et les obligations, mais il ne paie pas les frais. Dans notre dernière série : 0,2 à 6 points de base gagnés, 2 à 9 dépensés. Sur l’argent, il dépassait les frais les jours de grand mouvement, puis il a disparu sur les années jamais vues.
3. **Ce qui est publié s’use.** La hausse avant les annonces de la Fed a presque disparu après 2015.
4. **L’agitation se prévoit, la direction non.** Savoir que la séance sera agitée aide à régler la taille, pas à choisir le sens.
5. **Trop peu de séances ne prouve rien.** Avec 131 séances de flux d’ordres, un bon avantage passerait inaperçu.
6. **Un seul bon avantage ne suffit pas.** Vos meilleures bases ont un Sharpe de 1 à 1,4, mais sur des séances déjà vues, et tout vient de l’élan du Nasdaq. Il faut plusieurs petits avantages qui ne se ressemblent pas.
7. **Les règles du compte transforment l’avantage.** Le même avantage gagne ou perd de l’argent selon la firme. C’est mesuré en partie 7.


## 1. Les familles de stratégies à explorer

Chaque famille a un mécanisme : quelqu’un paie, et il a une raison de continuer. Sans mécanisme, pas de test.

Les 36 familles étudiées, y compris toutes celles de votre liste

| Où elles en sont | Familles |
|---|---|
| À explorer maintenant | Information physique, positions forcées en crypto, les actions avant l’indice, retour à la moyenne, arbitrage statistique, relations entre marchés (ces trois familles sous une forme nouvelle seulement). |
| Scellées, elles attendent votre feu vert | Texte des nouvelles, flux institutionnels. |
| En cours dans FLUXES | Absorption, flux d’ordres agressif. |
| Bloquées par une donnée absente | Liquidité et profondeur du marché, théorie des enchères. |
| En réserve ou en observation | XGBoost, LightGBM et forêts aléatoires, modèles de Markov cachés, modèles séquentiels (réseaux de neurones), écart de prix entre deux bourses, repondération des matières premières, portage et courbe des échéances, peur des aléas (gel, ouragan). |
| Écartées avant de coûter un test | Inflation (CPI), obligations : fin de mois et adjudications, fonds à effet de levier, prime des options à zéro jour. |
| Épuisées ou closes, à ne plus fouiller | Suivi de tendance, élan (momentum), cassure de volatilité, heures et dates régulières, déséquilibre du carnet et microprix, classification probabiliste, annonces économiques, Fed (FOMC), emploi (NFP). |
| Outils et méthodes, sans gain à elles seules | Régimes de volatilité, panier de petits avantages, forme des gains adaptée au compte. |

<details><summary>A. Approches quantitatives classiques : mécanisme, constat et avis</summary>

| Famille | Pourquoi elle pourrait payer | Ce que nous savons | Déjà fait | Avis |
|---|---|---|---|---|
| Suivi de tendance | Les gros acteurs mettent des jours ou des semaines à changer leurs positions. Le prix suit leur lenteur. | En séance, c’est épuisé. Sur des semaines et beaucoup de marchés, l’effet est connu, mais il faut garder la nuit : presque aucun compte ne le permet. | 14 idées, 39 expériences | Épuisée |
| Retour à la moyenne | Celui qui doit traiter tout de suite paie celui qui accepte d’attendre. | Un marché contre lui-même, c’est épuisé. Plusieurs marchés comparés entre eux, jamais fait : c’est LAB-01. | 14 idées, 35 expériences | À rouvrir autrement |
| Arbitrage statistique | Un gros ordre touche un marché et pas son voisin. L’écart se referme ensuite. | Paires et portage rejetés. LAB-01 en est une forme nouvelle. Les écarts entre échéances durent des semaines, donc ils attendent un compte qui permet la nuit. | 3 idées, 3 expériences | À rouvrir autrement |
| Élan (momentum) | Les retardataires achètent ce qui vient de monter. | Réel avant frais en fin de séance, nul après. L’argent a en plus échoué au contrôle final. | 8 idées, 21 expériences | Épuisée |
| Cassure de volatilité | Une sortie franche de la zone habituelle annonce parfois une journée à sens unique. | C’est votre meilleure base, la zone de bruit. Elle reste la référence à battre. La fouiller encore n’apprendrait rien. | 16 idées, 91 expériences | Épuisée, sert de référence |
| Heures et dates régulières | Certains fonds traitent à heure fixe, quel que soit le prix. | Heures, jours et dates du Nasdaq : épuisé. Le reste de l’idée vit dans les flux obligés, plus bas. | 13 idées, 24 expériences | Épuisée |
| Régimes de volatilité | Une période agitée en annonce une autre. | C’est vrai, et votre prévision d’agitation le confirme. Mais elle ne donne pas le sens. On la garde pour régler la taille. | 8 idées, 17 expériences | Outil |

</details>

<details><summary>B. Carnet et flux d’ordres : mécanisme, constat et avis</summary>

| Famille | Pourquoi elle pourrait payer | Ce que nous savons | Déjà fait | Avis |
|---|---|---|---|---|
| Déséquilibre du carnet et microprix | S’il y a plus d’acheteurs que de vendeurs en attente, le prochain petit mouvement va plus souvent vers le haut. | Mesuré sur 23 séances de l’ES : un vrai signal avant frais, mais plus petit qu’un tick. Après frais, −2,2 ticks par trade (t −18,9). Les études disent pareil : le signal vit [quelques secondes à 30 secondes](https://dspace.cuni.cz/handle/20.500.11956/213492). Il peut servir à mieux entrer, pas à gagner seul. | 1 idée, 2 expériences | Close |
| Absorption | Un gros acteur encaisse les ordres sans laisser bouger le prix. Quand il a fini, le prix part. | Rejetée avec des règles simples. La version de FLUXES attend encore ses séances. | 2 idées, 5 expériences | En cours, FLUXES |
| Flux d’ordres agressif | Un gros ordre est découpé en morceaux. Les premiers annoncent les suivants. | Suivre le flux à la minute : rejeté. Le delta de 30 minutes, déjà dans votre robot, reste incertain. FLUXES continue. | 7 idées, 18 expériences | En cours, FLUXES |
| Liquidité et profondeur du marché | Quand les ordres en attente se retirent, un petit ordre déplace beaucoup le prix. | Jamais jugée : 15 séances au plus de carnet à dix niveaux, et seulement sur l’ES. Chaque séance non enregistrée est perdue. | 1 idée, 2 expériences | Donnée manquante |
| Théorie des enchères | La clôture est une vraie enchère, avec des volumes obligés. | La règle des 80 % n’a rien donné (885 trades, t +0,35). Reste l’enchère de clôture elle-même, dont la donnée est payante. | 3 idées, 3 expériences | Donnée manquante |

</details>

<details><summary>C. Apprentissage automatique : mécanisme, constat et avis</summary>

| Famille | Pourquoi elle pourrait payer | Ce que nous savons | Déjà fait | Avis |
|---|---|---|---|---|
| XGBoost | Un modèle n’a pas d’avantage à lui. Il lit mieux l’information qu’on lui donne, rien de plus. | Essayé sur le prix passé : t 3,61 sur 2014-2026, mais 1,49 depuis 2023, et l’année 2020 fait la plus grande part du gain. Il ne passe que la correction de ses 10 essais, pas celle de tous les nôtres : incertain. | 2 idées | Incertaine |
| LightGBM et forêts aléatoires | Même mécanisme que XGBoost. | Sur les mêmes prix, ils rediraient la même chose. Je les réserve à une information nouvelle (LAB-05, étape 1). | aucune expérience | Plus tard |
| Modèles de Markov cachés | Le marché alterne des périodes calmes et agitées, qui durent. | Les études y voient un moyen de [réduire le risque](https://arxiv.org/html/2402.05272v3), sur des semaines. Aucun gain net trouvé en séance. | aucune expérience | Outil, plus tard |
| Classification probabiliste | Donner une probabilité plutôt qu’un oui ou un non. | 98 modèles et 828 régressions sur une centaine de mesures (prix, autres marchés, options, positions, sentiment) : aucun retenu. | 4 idées | Épuisée |
| Modèles séquentiels (réseaux de neurones) | L’ordre des événements compterait autant que les événements. | Notre essai : 974 trades, le bon sens 46,5 % du temps. Une étude de 2026 trouve [un Sharpe de 0,54 contre 0,52 pour un simple panier à parts égales](https://arxiv.org/html/2607.00475v1). Pas justifié aujourd’hui. | 2 idées | Pas justifiée |

</details>

<details><summary>D. Événements : mécanisme, constat et avis</summary>

| Famille | Pourquoi elle pourrait payer | Ce que nous savons | Déjà fait | Avis |
|---|---|---|---|---|
| Annonces économiques | Le chiffre surprend et tout le monde doit se replacer d’un coup. | Aucune étude solide trouvée ne montre un mouvement qui dure après la première minute. Trop rapide pour nous. | 7 idées, 14 expériences | Épuisée |
| Fed (FOMC) | Peu d’acteurs veulent porter le risque avant l’annonce. Ceux qui le portent seraient payés. | 11 essais rejetés sur 15, filtres compris. La hausse d’avant annonce a [presque disparu après 2015](https://pmc.ncbi.nlm.nih.gov/articles/PMC7525326/). | 15 expériences | Épuisée |
| Inflation (CPI) | Des sources publiques voient parfois la surprise avant les économistes. | Étudiée (LAB-08) puis écartée avant test : environ 160 annonces, trop peu pour conclure. | aucune expérience | Écartée avant test |
| Emploi (NFP) | Prime de risque avant le chiffre. | 318 trades la nuit d’avant l’emploi et l’ISM, t +0,57 : rien. | 1 idée | Close |
| Texte des nouvelles | Une nouvelle écrite demande du temps pour être comprise. | Zéro expérience à ce jour. Deux tests sont scellés et attendent votre feu vert. | aucune expérience | Scellée, en attente |
| Flux institutionnels | Des fonds doivent acheter ou vendre à date fixe, même à mauvais prix. | Cinq idées sur huit n’ont jamais été jugées. Le test 60/40, scellé, en est la prochaine étape. | 8 idées, 10 expériences | Scellée, en attente |
| Relations entre marchés | Une information touche d’abord un marché, puis les autres. | Entre ES, NQ et bitcoin, c’est rejeté. Deux versions nouvelles : LAB-01 et LAB-05. | 9 idées, 15 expériences | À rouvrir autrement |

</details>

<details><summary>E. Ce que votre liste ne contenait pas : mécanisme, constat et avis</summary>

| Famille | Pourquoi elle pourrait payer | Ce que nous savons | Déjà fait | Avis |
|---|---|---|---|---|
| Information physique | Le froid, les stocks et l’électricité font la demande de gaz. Le prix suit. | LAB-04, et LAB-10 et LAB-11 en complément. Aucune de vos 177 idées n’a jamais utilisé cette source. | aucune expérience | Nouvelle |
| Positions forcées en crypto | Un compte à levier est fermé de force, sans regarder le prix. | LAB-02. Les positions ouvertes du bitcoin sont publiques depuis 2020 et jamais lues dans le projet. | aucune expérience | Nouvelle |
| Les actions avant l’indice | Une information touche d’abord quelques actions, puis l’indice. | LAB-05. L’idée voisine comptait seulement les hausses et les baisses du matin. | 1 idée voisine | Nouvelle |
| Écart de prix entre deux bourses | Un gros acheteur américain pousse d’abord la bourse américaine. | LAB-03, en réserve : aucune étude sérieuse trouvée. | aucune expérience | Réserve |
| Repondération des matières premières | Chaque janvier, les fonds indiciels doivent revenir aux nouveaux poids. | LAB-07, à observer sans argent du 8 au 14 janvier 2027. | aucune expérience | Observation |
| Obligations : fin de mois et adjudications | Des fonds et des banques doivent acheter à une heure connue. | LAB-06 et LAB-12. L’effet est documenté, mais trop petit après frais, ou il demande de garder la nuit. | 2 idées voisines | Trop petit seul |
| Fonds à effet de levier | Ils doivent acheter après une hausse et vendre après une baisse, avant la clôture. | LAB-09, écartée : le flux est [déjà devancé par d’autres](https://arxiv.org/pdf/2608.03703), et c’est le même pari que l’élan de clôture. | 1 idée voisine | Écartée avant test |
| Portage et courbe des échéances | Les producteurs paient pour se couvrir. | Bons chiffres publiés, mais sur des semaines et avec beaucoup de marchés. | 2 idées | Réserve |
| Peur des aléas (gel, ouragan) | La peur fait monter les prix trop haut. | Effet publié sur un grand panier de matières premières, gardé longtemps. Pas adapté à un compte fermé chaque soir. | aucune expérience | Réserve |
| Prime des options à zéro jour | Les acheteurs d’options paient une assurance trop cher. | La prime est [minuscule](https://hulltactical.com/2026/07/08/0dte-options-tiny-edge-huge-distribution/) et les pertes rares sont énormes : incompatible avec une perte maximale serrée. | 2 idées voisines | Écartée avant test |
| Panier de petits avantages | Plusieurs petits avantages indépendants se renforcent. | Dix avantages de Sharpe 0,4 sans lien valent un Sharpe de 1,3. C’est la vraie destination du programme. | méthode | Méthode |
| Forme des gains adaptée au compte | Une firme ne paie pas l’avantage, elle paie un chemin : tant de jours gagnants, pas de grosse journée isolée. | À régler seulement après avoir prouvé un avantage, jamais avant. | méthode | Méthode |

</details>

« Déjà fait » compte les idées de la famille dans notre inventaire. Pour les lignes d’apprentissage et d’annonces, une même expérience peut compter deux fois.


## 2. Les nouvelles hypothèses

J’en ai écrit douze. Un agent statisticien a eu pour seule mission de les démolir. Il en reste trois pour la première vague et une pour la deuxième. Les autres sont gardées comme briques, en réserve, ou abandonnées avant de coûter un essai.

« Chance » : que l’effet soit vrai et exploitable, selon le statisticien, avant tout test. C’est un jugement, pas une mesure.

| Hypothèse | Sort | Chance | Pourquoi cette décision |
|---|---|---:|---|
| LAB-01 Nuit contre jour, entre matières premières | Première vague | 8 % | Données en main, test bon marché, plusieurs marchés à la fois. C’est l’une des deux fiches où un effet aussi fort que prévu serait probablement vu. |
| LAB-05 Les actions de l’indice avant l’indice | Première vague | 6 % | Le statisticien la mettait en réserve, faute de clé d’accès aux données. Or le projet possède déjà les prix par demi-heure des 10 plus grosses valeurs (2016 à septembre 2026). L’étape 0 est donc gratuite, et c’est le test qui a le plus d’observations : environ 29 000 demi-heures. |
| LAB-02 Positions forcées du bitcoin | Première vague | 5 % | Information jamais lue dans le projet (positions ouvertes), gratuite, avec une vraie comparaison : les mêmes chocs sans purge. |
| LAB-04 Révisions des prévisions météo et gaz | Deuxième vague | 5 % | Seule fiche qui ouvre la famille « information physique », vide dans nos 177 idées. Mais il faut d’abord savoir si le gaz réagit avant 9 h. |
| LAB-06 Fin de mois des obligations | Brique du panier | 7 % | Le statisticien la proposait en première vague. Je l’écarte : même au chiffre publié, elle a 7 % de chances de passer après frais. Un échec n’apprendrait rien. |
| LAB-10 Rapport hebdomadaire des stocks de gaz | Brique du panier | 5 % | Les auteurs eux-mêmes trouvent un Sharpe de 0,5 sur la période récente : 9 % de chances de le voir avec nos données, à t 3. |
| LAB-03 Prime américaine du bitcoin | Réserve | 3 % | Aucune étude sérieuse. Le statisticien propose l’abandon : la prime monte avec le prix du matin, donc elle répéterait l’élan sous un autre nom. |
| LAB-07 Repondération annuelle des indices de matières premières | Observation | sans objet | Un seul événement par an : ce n’est pas un test. Mais c’est un bon exercice de prévision scellée, à faire avant le 8 janvier 2027. |
| LAB-08 Prévoir la surprise d’inflation | Abandonnée | 2 % | 160 annonces : pile ou face passe le critère de 55 % dans 12 % des cas. Trop peu d’observations, données bloquées, et plusieurs firmes restreignent les annonces. |
| LAB-09 Fonds à effet de levier sur petits marchés | Abandonnée | 2 % | Même pari que l’élan de clôture déjà testé (idée 20, machines 10 à 12) : réel avant frais, nul après. |
| LAB-11 Production électrique au gaz en temps réel | Abandonnée | 1 % | Même pari que LAB-04, avec des données révisées après coup. |
| LAB-12 Concession avant les adjudications du Trésor | Abandonnée | 1 % | Demande de garder la position plusieurs nuits : interdit dans presque tous les comptes. |

<details><summary>LAB-01. Nuit contre jour, entre matières premières</summary>

| Point | Contenu |
|---|---|
| Mécanisme | La nuit, peu de monde échange : un ordre pressé déplace trop le prix. À l’ouverture américaine, ceux qui absorbent ces ordres sont payés par un retour partiel. On compare les marchés entre eux, donc le mouvement commun s’annule. |
| Qui paie | Les producteurs, consommateurs et fonds qui doivent traiter la nuit, quand le carnet est mince. |
| Pour | Della Corte, Kosowski et Wang : sur les matières premières, 0,284 % par jour avant frais, Sharpe 3,54 ; plus faible sur taux et devises. Chiffres lus dans un extrait de la version de 2016. Période et résultat après frais non trouvés. |
| Contre | Aucun chiffre net de frais ni résultat récent trouvé. Une ouverture mal cotée fabrique un faux retour. L’étude trie les marchés à l’ouverture et, selon un résumé tiers, pèse chacun selon son écart à la moyenne : notre règle fait autrement. |
| Différence avec nos essais | Idée 110 : NQ et ES seuls, chacun contre lui-même, éteinte depuis 2023. Ici : 7 matières premières comparées entre elles, jamais essayé. |
| Données | Vraies barres d’une heure des futures (30 mai 2024 au 21 octobre 2026, 596 séances communes) ; fonds or, argent, pétrole et platine en 5 minutes depuis 2016. |
| Observations | 596 séances sur vrais futures (30 mai 2024 au 21 octobre 2026). Fonds or, argent, pétrole et platine : environ 2 100 séances de plus avant mai 2024, avec une règle voisine. |
| Règle envisagée | Signal : mouvement de 18 h la veille à 8 h (New York), divisé par son écart-type des 60 séances passées. Entrée à 9 h, sortie à 15 h. Acheter les 2 marchés les plus baissés, vendre les 2 plus montés, montants égaux. Marchés : pétrole (CL), essence (RB), fioul (HO), or (GC), argent (SI), cuivre (HG), platine (PL). Jours de changement de contrat exclus. |
| Référence au hasard | Mêmes séances, mouvements de nuit mélangés entre marchés (2 000 tirages) ; et mouvement de nuit de la veille. |
| Arrêt | t avant frais inférieur à 1 sur les vrais futures : on arrête cette piste. |
| Pour continuer | t net d’au moins 2,5, mieux que 95 % des tirages mélangés, même signe sur les fonds avant 2024 et sur chacune des trois années. |
| Ce que l’échec apprendrait | Sur ces 7 marchés et à ces heures, la prime d’ouverture a disparu ou ne paie pas les frais. Un effet réduit de moitié passerait souvent inaperçu : l’échec ne fermerait donc pas toute la famille. |
| Compte | Fermé chaque soir. En 50K : seulement les micros pétrole, or et cuivre (MCL, MGC, MHG). L’argent micro bouge d’environ 940 $ par séance : trop pour 2 000 $ de marge. |
| Piège signalé par le statisticien | Ouverture et saut de roulement mal cotés : faux retour. L’étude trie à l’ouverture, la règle entre après. Fonds : barres 9 h 30-15 h 55 seulement, signal de 8 h impossible |
| Corrections après sa relecture | Gaz naturel retiré de la règle : ses frais (13 points de base sur le micro) mangeraient l’effet. Il reste observé à part. Le contrôle sur fonds devient une seconde mise en œuvre écrite à part : or, argent, pétrole et platine, 1 acheté contre 1 vendu, signal de la clôture de la veille à 9 h 30, entrée à 9 h 35. Les fonds n’ont pas de prix avant 9 h 30. RB, HO et PL n’ont pas de micro : la preuve se fait sur 7 marchés, mais un compte 50K ne porterait que MCL, MGC et MHG. Arrêt ramené de t brut < 2 à t brut < 1 : l’ancien seuil tuait un effet réduit de moitié dans 1 cas sur 4. Après l’audit : la source est décrite telle que je l’ai lue (extraits seulement), et un échec ne « ferme » plus toute la famille. La règle n’a pas changé. |
| Sources | [mcgill.ca](https://www.mcgill.ca/desautels/files/desautels/dkw_2016.pdf), [cicfconf.org](https://www.cicfconf.org/sites/default/files/paper_357.pdf) |

</details>

<details><summary>LAB-05. Les actions de l’indice avant l’indice</summary>

| Point | Contenu |
|---|---|
| Mécanisme | L’information touche d’abord quelques actions, puis se répand à l’indice. Un modèle lit chaque action séparément, toute la séance. |
| Qui paie | Les acteurs qui traitent l’indice sans regarder ses composantes. |
| Pour | Huddleston et ses coauteurs : Sharpe 0,98 après frais avec les rendements 5 minutes des actions de l’indice. Aleti, Bollerslev et Siggaard : résultat proche avec des facteurs. |
| Contre | Chiffre tiré d’un résumé. Beaucoup de trades : tout dépend des frais. Les robots rapides voient la même chose. |
| Différence avec nos essais | Idée 25 (largeur des dix valeurs) : un comptage le matin, rejeté. Les 21 essais d’apprentissage lisaient surtout le passé du NQ et de l’ES. |
| Données | Étape 0 : prix par demi-heure des 10 plus grosses valeurs et du fonds Nasdaq. Étape 1 : barres 5 minutes de 50 actions. |
| Observations | environ 29 000 demi-heures hors apprentissage |
| Règle envisagée | Étape 0 : une seule régression régularisée, réglage fixé d’avance, réapprise chaque année sur le passé seulement. Entrées : dernier mouvement d’une demi-heure de chacune des 10 valeurs et du fonds. Sortie : mouvement du fonds de la 5e à la 30e minute suivante. Étape 1, seulement si l’étape 0 passe : 50 actions et un gain net de frais. |
| Référence au hasard | Même modèle avec les actions décalées d’un jour ; même modèle avec le seul passé de l’indice. |
| Arrêt | Pas mieux que le même modèle avec les actions décalées d’un jour, ou que le modèle qui ne voit que le fonds. |
| Pour continuer | Étape 0 : t d’au moins 2,5 sur la corrélation ajoutée par les actions, et corrélation d’au moins 0,022 (seuil où le gain moyen couvre les frais). Ensuite étape 1, puis suivi sans argent : les années 2023-2026 du Nasdaq sont déjà consommées. |
| Ce que l’échec apprendrait | Une régression sur ces 10 valeurs, à la demi-heure, n’annonce rien d’assez fort pour payer les frais. Cela ne ferme pas l’apprentissage automatique : 50 actions ou d’autres durées resteraient possibles, chacune comptée comme un nouvel essai. |
| Compte | Fermé chaque soir. NQ : frais les plus faibles de tous nos marchés. |
| Piège signalé par le statisticien | Les 50 actions d’aujourd’hui sont des survivantes choisies après coup. Barres d’actions horodatées en retard ou d’une seule bourse |
| Corrections après sa relecture | Phrase fausse retirée : une idée utilisait déjà des actions (idée 25, largeur des dix plus grosses valeurs, rejetée : t +0,79, −0,13 et −0,75). Elle comptait les hausses et les baisses le matin ; ici un modèle lit la taille de chaque mouvement, toute la séance. Étape 0 ajoutée : les 10 valeurs en main, une seule régression, jugée sur la corrélation hors échantillon avec la demi-heure suivante du fonds Nasdaq. Les 5 premières minutes après le signal sont exclues, pour ne pas confondre une cotation en retard avec une prévision. La liste des 10 valeurs est celle d’aujourd’hui : biais signalé, contrôlé par le décalage d’un jour. Après l’audit : la chance de réussite tient compte des deux conditions à la fois (t et corrélation). Un échec ne ferme que ce test-là, pas tout l’apprentissage automatique. La règle n’a pas changé. |
| Sources | [ideas.repec.org](https://ideas.repec.org/a/oup/jfinec/v21y2023i2p485-527..html), [pubsonline.informs.org](https://pubsonline.informs.org/doi/epdf/10.1287/mnsc.2023.01657) |

</details>

<details><summary>LAB-02. Positions forcées du bitcoin</summary>

| Point | Contenu |
|---|---|
| Mécanisme | Quand le prix bouge vite, les comptes à effet de levier sont fermés de force. Ces ordres ne regardent pas le prix. Une fois la purge finie, le prix peut revenir. |
| Qui paie | Les traders liquidés sur les contrats perpétuels. |
| Pour | Étude d’un vendeur sur 67 paires : retour à 2 h dans 61 % des cas contre 43 %, tests non concordants, nombre de cas non trouvé. Une prépublication de 2026 mesure des chutes de positions ouvertes de l’ordre de 25 % pendant une cascade. |
| Contre | Un article sur 1 033 heures de chute rapide, dans 20 cryptomonnaies, ne détaille que deux cas sur le bitcoin : le prix a continué de baisser dans les deux. Le détail des liquidations n’est plus publié. |
| Différence avec nos essais | Quatre essais crypto existent, tous sur le prix seul. Ici l’information est la position ouverte. |
| Données | Binance public : positions ouvertes, ratios et flux preneur toutes les 5 minutes depuis le 1er septembre 2020 ; financement et base depuis janvier 2020. |
| Observations | environ 1 590 séances ; quelques centaines d’épisodes |
| Règle envisagée | Pendant la séance américaine : chute des positions ouvertes sur 4 h sous le 5e centile des 90 jours précédents, avec un mouvement d’au moins un écart-type. Prendre le sens inverse 4 h, sortie au plus tard à 16 h, sur le micro bitcoin (MBT). |
| Référence au hasard | Mêmes mouvements de prix SANS chute des positions ouvertes : c’est la vraie comparaison. |
| Arrêt | Moins de 150 épisodes, ou écart avant frais avec les chocs sans purge inférieur aux frais (7 points de base). |
| Pour continuer | t net d’au moins 2,64 contre les chocs sans purge, présent dans les deux moitiés de la période. |
| Ce que l’échec apprendrait | Le retour après une purge n’est pas plus fort qu’après un choc ordinaire, ou il est trop petit pour être vu avec quelques centaines d’épisodes. |
| Compte | Fermé chaque soir. Micro bitcoin (MBT) accepté selon la firme. |
| Piège signalé par le statisticien | Positions ouvertes en dollars : elles baissent avec le prix sans aucune liquidation. Centiles et écart-type à calculer sur le passé seul |
| Corrections après sa relecture | Positions comptées en bitcoins et non en dollars : en dollars, elles baissent avec le prix même sans aucune fermeture forcée. Centiles et écarts-types calculés sur le passé seulement. Étape préalable : compter les épisodes. Moins de 150 épisodes : arrêt sans test. Seul le bitcoin est jugé. L’éther est trop lié au bitcoin pour servir de confirmation : il est montré à titre d’information. Après l’audit : le nombre de cas de l’étude du vendeur est signalé comme introuvable. La règle n’a pas changé. |
| Sources | [arxiv.org](https://arxiv.org/pdf/2607.27070), [dev.to](https://dev.to/deanding/liquidation-cascade-in-crypto-how-it-works-and-what-happens-after-1app) |

</details>

<details><summary>LAB-04. Révisions des prévisions météo et gaz</summary>

| Point | Contenu |
|---|---|
| Mécanisme | Le froid et la chaleur font la demande de gaz. Quand la prévision à 14 jours change dans la nuit, les spécialistes réagissent vite, les autres dans la journée. |
| Qui paie | Les acteurs du gaz qui n’ont pas de service météo. |
| Pour | Hsu, Park et Zhu (2026) : ce sont les prévisions et leurs révisions, pas le temps réalisé, qui font bouger le gaz. |
| Contre | Aucun résultat de trading vu. Une réaction rapide laisserait peu à prendre après 9 h. |
| Différence avec nos essais | Aucune des 177 idées n’utilise une information physique. |
| Données | NOAA : prévisions d’ensemble du 1er janvier 2017 à aujourd’hui ; prix : fonds gaz 5 minutes depuis 2016, NG à l’heure depuis mai 2024. |
| Observations | environ 2 450 séances |
| Règle envisagée | Changement de la demande prévue (degrés-jours pondérés par la population, jours 1 à 14) entre les prévisions de 0 h de la veille et du jour. Au-delà d’un écart-type : même sens de 9 h à 14 h sur le gaz. |
| Référence au hasard | Révision de la veille ; révision d’une autre année à la même date. |
| Arrêt | Plus de 80 % de la réaction faite avant 9 h, ou t avant frais inférieur à 1. |
| Pour continuer | t net d’au moins 2,81, présent en hiver et en été. |
| Ce que l’échec apprendrait | Le gaz a déjà intégré la météo avant 9 h, ou ce qui reste ne paie pas les frais. Les autres informations physiques (stocks, électricité) resteraient ouvertes. |
| Compte | Fermé chaque soir. Un contrat gaz standard bouge d’environ 630 $ par séance, comme 1 MNQ. |
| Piège signalé par le statisticien | Heure réelle de publication de la prévision : le marché réagit la nuit. Fonds UNG sans barre avant 9 h 30, règle à 9 h impossible avant mai 2024 |
| Corrections après sa relecture | Étape préalable, bon marché : sur quelques mois de prévisions, mesurer la part de la réaction faite avant 9 h. Presque tout : arrêt, sans télécharger le reste. Les fonds n’ont pas de prix avant 9 h 30 : avant mai 2024, l’entrée passe à 9 h 35. Après l’audit : un échec ne ferme que la météo du gaz, pas toute l’information physique. La règle n’a pas changé. |
| Sources | [papers.ssrn.com](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=7411255) |

</details>

<details><summary>LAB-06. Fin de mois des obligations</summary>

| Point | Contenu |
|---|---|
| Mécanisme | Le dernier jour du mois, les fonds indiciels doivent acheter des obligations plus longues, près de l’heure où l’indice est calculé. |
| Qui paie | Les fonds indiciels, qui acceptent de payer pour coller à l’indice. |
| Pour | Soebhag, Verwijmeren et Martinetti (2026) : 1,19 point de base par unité de durée le dernier jour contre 0,07 les autres jours. Quand l’heure de calcul de l’indice a changé, la pression a changé d’heure avec elle. |
| Contre | Douze jours par an seulement. L’étude couvre déjà 2003-2024 : il reste 2025-2026 comme années neuves. |
| Différence avec nos essais | Idée 37 : tournant du mois sur 40 futures sans distinguer les taux ni l’heure. Idée 95 : adjudications, pas fin de mois. |
| Données | Fonds TLT et IEF 5 minutes depuis 2016, ZN et ZB à la journée depuis 2000. |
| Observations | 129 fins de mois depuis 2016 |
| Règle envisagée | Acheter ZB le dernier jour du mois à 9 h 30, vendre à l’heure de calcul de l’indice. |
| Référence au hasard | Mêmes heures les autres jours du mois. |
| Arrêt | Entre seulement dans un panier de plusieurs petits avantages, jamais comme stratégie. |
| Pour continuer | Sans objet. |
| Ce que l’échec apprendrait | Même un flux obligé et prouvé est trop petit une fois les frais payés. |
| Compte | Fermé chaque soir. 12 trades par an : ne valide aucun challenge seul. |
| Piège signalé par le statisticien | Effet publié quotidien appliqué à 9 h 30-fixing. Durée ZB 15,5 trop haute. Heure du fixing à dater mois par mois |
| Corrections après sa relecture | Durée de l’obligation ZB corrigée de 15,5 à environ 11,5 ans. Bruit de la séance au lieu de la journée ; frais de 2 ticks comme pour les autres marchés. Puissance ramenée de 38 % à 7 %. |
| Sources | [papers.ssrn.com](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=7601879) |

</details>

<details><summary>LAB-10. Rapport hebdomadaire des stocks de gaz</summary>

| Point | Contenu |
|---|---|
| Mécanisme | Le gaz baisse en moyenne le jour du rapport : les producteurs paient pour se couvrir avant. |
| Qui paie | Les producteurs de gaz. |
| Pour | Prokopczuk et ses coauteurs : −0,37 % ces jours-là contre −0,09 % les autres ; Sharpe 1,76 sur la période entière. |
| Contre | Les auteurs eux-mêmes voient Sharpe 0,5 sur la période récente, insuffisant après frais. |
| Différence avec nos essais | Rapport pétrole déjà testé et rejeté (idée 20). Le gaz, jamais. |
| Données | Dates du rapport, prix du gaz. |
| Observations | environ 540 rapports depuis 2016 |
| Règle envisagée | Vendre avant 10 h 30, racheter après. |
| Référence au hasard | Mêmes heures les autres jours. |
| Arrêt | Entre seulement dans un panier de plusieurs petits avantages. |
| Pour continuer | Sans objet. |
| Ce que l’échec apprendrait | La prime a disparu depuis sa publication. |
| Compte | Fermé chaque soir. |
| Piège signalé par le statisticien | Effet publié (-0,37 %) probablement quotidien, fenêtre de la règle non écrite. MNG coûte 14,4 pb. Jour de rapport déplacé les fériés |
| Corrections après sa relecture | Fenêtre à écrire avant tout usage : l’effet publié porte sur la journée entière, pas sur la séance. Après l’audit : le seuil utilisé pour ce calcul est écrit. |
| Sources | [centaur.reading.ac.uk](https://centaur.reading.ac.uk/90003/1/NG_paper_final_round.pdf) |

</details>

<details><summary>LAB-03. Prime américaine du bitcoin</summary>

| Point | Contenu |
|---|---|
| Mécanisme | Quand Coinbase cote plus haut que Binance, des acheteurs américains poussent. Un gros achat est découpé sur des heures : la pression pourrait durer jusqu’à la clôture. |
| Qui paie | Les institutions qui découpent leurs ordres et paient l’urgence. |
| Pour | Aucune étude sérieuse trouvée : seulement des articles de vendeurs. C’est une hypothèse, pas un effet connu. |
| Contre | Les articles se contredisent. Binance cote en USDT : l’écart USDT-dollar fausse la mesure s’il n’est pas retiré. |
| Différence avec nos essais | Aucun essai ne compare deux bourses. Les essais crypto utilisaient une seule bourse. |
| Données | Coinbase 5 minutes 2017-2026 (en main) ; Binance 5 minutes depuis août 2017 (public). |
| Observations | environ 2 300 séances |
| Règle envisagée | Écart moyen Coinbase moins Binance de 9 h 30 à 10 h 30, corrigé de l’écart USDT-dollar, rapporté à ses 30 derniers jours. Au-delà d’un écart-type : même sens de 10 h 30 à 16 h sur le micro bitcoin (MBT). |
| Référence au hasard | Écart de la veille ; dates mélangées par blocs. |
| Arrêt | La prime n’ajoute rien au mouvement du matin (t inférieur à 1). |
| Pour continuer | t net d’au moins 3, signe identique avant et après l’arrivée des fonds bitcoin (janvier 2024). |
| Ce que l’échec apprendrait | Mesurée ainsi, la prime n’ajoute rien au mouvement du matin. |
| Compte | Fermé chaque soir. Micro bitcoin (MBT) accepté selon la firme. |
| Piège signalé par le statisticien | La prime monte avec le prix du matin : on rejouerait l’élan sous un autre nom. Correction USDT-dollar à dater à la seconde près |
| Corrections après sa relecture | Le test devra opposer la prime au mouvement du matin : si la prime n’ajoute rien, arrêt. Après l’audit : conclusion limitée à cette mesure. |
| Sources | [bit.com](https://www.bit.com/knowledge-hub/coinbase-premium) |

</details>

<details><summary>LAB-07. Repondération annuelle des indices de matières premières</summary>

| Point | Contenu |
|---|---|
| Mécanisme | Du 8 au 14 janvier 2027, les fonds qui suivent les grands indices de matières premières doivent revenir aux nouveaux poids : achats et ventes obligés, connus d’avance. |
| Qui paie | Les fonds indiciels. |
| Pour | Estimation d’une banque pour 2027 : environ 5 milliards de dollars d’achats d’or et 3,1 d’argent. |
| Contre | Yan, Irwin et Sanders : rendement moyen nul. En janvier 2026, l’argent a monté malgré des ventes attendues. |
| Différence avec nos essais | Jamais étudié. Un seul événement par an. |
| Données | Poids officiels publiés ; prix de janvier 2027. |
| Observations | 1 événement par an, une vingtaine de marchés liés entre eux |
| Règle envisagée | Écrire et sceller avant le 8 janvier le sens attendu de chaque marché, puis seulement observer. |
| Référence au hasard | Sens tirés au hasard. |
| Arrêt | Une seule année ne prouve rien, dans un sens comme dans l’autre. |
| Pour continuer | Sert surtout à roder la chaîne de suivi prospectif. |
| Ce que l’échec apprendrait | Que ce flux connu est déjà joué d’avance. |
| Compte | Observation, aucun ordre. |
| Piège signalé par le statisticien | Un seul événement, marchés liés, flux annoncé et devancé |
| Corrections après sa relecture | Reclassée : observation, pas hypothèse. |

</details>

<details><summary>LAB-08. Prévoir la surprise d’inflation</summary>

| Point | Contenu |
|---|---|
| Mécanisme | Deux sources publiques bougent plus vite que le consensus des économistes : le marché de paris Kalshi et l’estimation quotidienne de la banque de réserve de Cleveland. Leur écart au consensus annonce parfois la surprise. |
| Qui paie | Ceux qui se fient au consensus. |
| Pour | Diercks, Katz et Wright (Réserve fédérale, 2026) : Kalshi se trompe moins que le consensus sur l’inflation totale, pas sur l’inflation sous-jacente. Cleveland : même constat face à d’autres enquêtes d’économistes. |
| Contre | Le marché regarde surtout l’inflation sous-jacente. Douze jours par an. Plusieurs firmes restreignent les annonces. |
| Différence avec nos essais | Idées 38 et 58 : position prise avant l’annonce sans rien prévoir, rejetées. Ici on utiliserait une prévision de la surprise. |
| Données | Prix Kalshi, estimation de Cleveland et consensus, tous datés. |
| Observations | environ 160 annonces depuis 2013 avec Cleveland, bien moins avec Kalshi |
| Règle envisagée | Écart estimation moins consensus la veille ; position sur l’indice prise 5 minutes avant, tenue 30 minutes. |
| Référence au hasard | Écarts mélangés entre les mois. |
| Arrêt | Le sens de la surprise n’est pas prévu mieux que 55 fois sur 100. |
| Pour continuer | Brique du panier. |
| Ce que l’échec apprendrait | Le consensus contient déjà l’estimation publique. |
| Compte | Vérifier la règle d’annonces de chaque firme. |
| Piège signalé par le statisticien | Prévision de Cleveland et consensus non datés à l’heure près. Seuil de 55 % passé par pile ou face |
| Corrections après sa relecture | Phrase fausse retirée : deux idées prenaient déjà position avant l’annonce (38, veille de la Fed ; 58, nuit avant l’emploi et l’ISM). |
| Sources | [federalreserve.gov](https://www.federalreserve.gov/econres/feds/files/2026010pap.pdf), [clevelandfed.org](https://www.clevelandfed.org/publications/economic-commentary/2023/ec-202306-real-time-assessment-inflation-nowcasting-cleveland-fed) |

</details>

<details><summary>LAB-09. Fonds à effet de levier sur petits marchés</summary>

| Point | Contenu |
|---|---|
| Mécanisme | Un fonds à levier 2 doit acheter après une hausse et vendre après une baisse, avant la clôture. Sur l’argent, le gaz ou le bitcoin, sa part du marché est grande. |
| Qui paie | Les porteurs de ces fonds. |
| Pour | Todorov (Banque des règlements internationaux) : c’est le plus grand effet non fondamental des fonds. Bulletin de mars 2026 : mouvements amplifiés sur l’argent. |
| Contre | Prépublication d’août 2026 : le flux est parfaitement prévisible et déjà devancé depuis l’ouverture. |
| Différence avec nos essais | L’élan de clôture est déjà testé sur l’argent, le pétrole, l’or et le gaz (machines 10 à 12) : réel avant frais, nul après, et l’argent a échoué au contrôle. Le bitcoin n’a été vu que dans notre étude à 27 marchés. Seul le calcul du flux serait nouveau. |
| Données | Encours quotidiens des fonds, prix 5 minutes. |
| Observations | quelques dizaines de grands jours par an |
| Règle envisagée | Flux calculé au-dessus d’un seuil fixé d’avance ; sens à décider avant le test. |
| Référence au hasard | Mêmes mouvements quand le flux calculé est petit. |
| Arrêt | Pas de différence entre gros et petit flux. |
| Pour continuer | Brique du panier. |
| Ce que l’échec apprendrait | Le flux est devancé : ce qui est public et prévisible est déjà payé. |
| Compte | Fermé chaque soir. |
| Piège signalé par le statisticien | Flux = fonction du mouvement du jour fois l’encours : on retrie les grands jours. Sens non choisi |
| Corrections après sa relecture | Après l’audit : les machines 10 à 12 ne contenaient pas le bitcoin. Phrase corrigée. |
| Sources | [bis.org](https://www.bis.org/publ/work952.htm), [arxiv.org](https://arxiv.org/pdf/2608.03703) |

</details>

<details><summary>LAB-11. Production électrique au gaz en temps réel</summary>

| Point | Contenu |
|---|---|
| Mécanisme | Les États-Unis publient chaque heure l’électricité produite au gaz. Une demande plus forte que prévu vide les stocks avant le rapport officiel. |
| Qui paie | Ceux qui attendent le rapport du jeudi. |
| Pour | Aucune étude trouvée. |
| Contre | Les données sont révisées après coup : risque de voir le futur. |
| Différence avec nos essais | Jamais étudié. |
| Données | Archive publique de l’électricité américaine (accessible). |
| Observations | environ 1 900 séances depuis 2019 |
| Règle envisagée | À n’ouvrir que si LAB-04 montre un effet. |
| Référence au hasard | Même mesure décalée d’une semaine. |
| Arrêt | Même arrêt que LAB-04. |
| Pour continuer | Complément de LAB-04. |
| Ce que l’échec apprendrait | Même leçon que LAB-04. |
| Compte | Fermé chaque soir. |
| Piège signalé par le statisticien | Données révisées après coup : regard vers le futur |

</details>

<details><summary>LAB-12. Concession avant les adjudications du Trésor</summary>

| Point | Contenu |
|---|---|
| Mécanisme | Les banques qui doivent absorber les nouvelles obligations font baisser leur prix quelques jours avant, puis il remonte. |
| Qui paie | Le Trésor américain. |
| Pour | Document de la London School of Economics : 8,89 points de base de rendement, t 2,93. |
| Contre | Il faut garder la position plusieurs jours : interdit dans presque tous les comptes. |
| Différence avec nos essais | Idée 95 : seulement les heures autour de 13 h. Ici : cinq jours. |
| Données | Calendrier du Trésor, ZN à la journée. |
| Observations | plusieurs adjudications par mois |
| Règle envisagée | Réserve : seulement si un compte autorise les nuits. |
| Référence au hasard | Jours sans adjudication. |
| Arrêt | Aucun compte compatible. |
| Pour continuer | Réserve. |
| Ce que l’échec apprendrait | Sans objet tant que les nuits sont interdites. |
| Compte | Nuits nécessaires : incompatible avec la plupart des comptes. |
| Piège signalé par le statisticien | Chevauchement de positions de 5 jours, rendement en taux pris pour un gain net, nuits interdites |

</details>


## 3. Les données nécessaires

**Rien n’est à acheter pour la première vague.** Le reste dépend de vous.

| Donnée | Pour quoi | État | À savoir |
|---|---|---|---|
| Futures à l’heure, 41 marchés | LAB-01 | En main | Mai 2024 à octobre 2026 : 596 séances communes. |
| Fonds cotés toutes les 5 minutes | Contrôle de LAB-01, LAB-04 | En main | Depuis 2016, mais seulement de 9 h 30 à 16 h. |
| Dix plus grosses actions du Nasdaq, par demi-heure | LAB-05, étape 0 | En main | 2016 à septembre 2026. Choisies après coup : ce biais sera signalé. |
| Cinquante actions toutes les 5 minutes | LAB-05, étape 1 | Gratuit, votre accord nécessaire | Le robot de collecte du projet peut les prendre. Elles ne doivent jamais aller dans le dépôt public. |
| Positions ouvertes et financement du bitcoin | LAB-02 | Gratuit, accès vérifié | Archive publique de Binance, depuis 2020, toutes les 5 minutes. |
| Prévisions météo d’origine | LAB-04 | Gratuit, accès vérifié | Archive publique américaine depuis 2017. Environ 5 à 10 Go. |
| Poids officiels des indices de matières premières | LAB-07 | Gratuit | [Publiés fin octobre](https://www.morningstar.com/news/pr-newswire/20261029ny83870/bloomberg-commodity-index-2027-target-weights-announced). |
| Carnet du NQ et de l’ES | Liquidité, qualité d’entrée | À enregistrer | Le carnet passé ne s’invente pas. L’ES est enregistré depuis le 4 décembre 2026, pas le NQ. |
| Enchère de clôture | Théorie des enchères | Payant, prix à demander | Pas maintenant. |
| Contrats ouverts par prix d’exercice | Murs d’options | Payant, environ 119 $ | Pas maintenant. |
| NQ à la minute, 1999 à 2010 | Vérifier vos stratégies actuelles sur des années jamais vues | Payant, 79 à 220 $ | Utile, mais c’est votre décision. |
| Chiffres attendus des annonces, datés | LAB-08 | Introuvable gratuitement | Une raison de plus pour l’écarter. |

**Licence du CME.** Vos prix du CME et votre flux Rithmic sont pour votre usage personnel. Les redistribuer est interdit. Or votre dépôt est public. Il ne reçoit donc que du code, des totaux et des empreintes : aucun prix, aucune liste de trades datés. Les autres IA n’en reçoivent pas non plus.


## 4. Les logiciels

**Notre environnement suffit pour tous les tests prévus.** Aucun des quatre logiciels ne trouve un avantage à votre place, et je n’ai vu dans aucun un contrôle des essais multiples, qui est pourtant notre plus gros problème.

| Logiciel | Ce qu’il apporte | Ce qui manque | Prix | Avis |
|---|---|---|---|---|
| Python scientifique (ce que nous avons) | Tous les tests, les corrections pour essais multiples, le simulateur de comptes. | Pas de vraie file d’attente du carnet sans données de carnet. | Gratuit | On garde |
| Quantower Algo | Exécution et enregistrement avec Rithmic. Vos robots sont écrits pour lui. | [Les tests se font sur barres ou sur ticks](https://help.quantower.com/quantower/quantower-algo/backtest-and-optimize). [Le test sur carnet est seulement prévu](https://www.quantower.com/roadmap). | Licence actuelle non trouvée | On garde pour l’exécution |
| Sierra Chart ACSIL | [Lit la profondeur du carnet](https://www.sierrachart.com/index.php?page=doc%2Fc_ACSILDepthBars.php), historique téléchargeable. | Rang dans la file [seulement estimé](https://www.sierrachart.com/index.php?page=doc%2FTradeSimulation.php). Durée de l’historique : deux sources se contredisent (90 jours ou 9 mois). | [36 $ par mois](https://www.sierrachart.com/?l=doc%2FPackages.php) avec Rithmic, bourse en plus | Seulement si le carnet devient une piste sérieuse |
| NinjaTrader Strategy Analyzer | [Validation glissante intégrée](https://host1.ninjatrader.com/support/helpGuides/nt8/walk_forward_optimize_a_strate.htm). | Remplissage [reconstruit à partir des barres](https://static.ninjatrader.com/support/helpGuides/nt8/understanding_historical_fill_.htm). Rien contre les essais multiples. | 99 $ par mois ou 1 499 $, prix rapportés | Inutile pour nous |
| QuantConnect LEAN | Historique de futures depuis 2009, dans leur nuage. | [Ni Rithmic ni Tradovate dans leur liste](https://www.quantconnect.com/brokerages), donc pas de passage vers la plupart des firmes. | Offre payante en local, montant non trouvé | Inutile pour nous |
| hftbacktest (bibliothèque Python) | [Rejoue le carnet ordre par ordre](https://pypi.org/project/hftbacktest/) : file d’attente et délais. | Il faut nos propres enregistrements. | Gratuit | À ajouter quand le carnet sera enregistré |

Le seul vrai manque est le carnet d’ordres. Aucun logiciel ne le comble : il faut l’enregistrer jour après jour. Je n’ai lu que les pages publiques, sans installer ces logiciels.


## 5. Les IA et les agents

Des missions courtes, une question chacune, pour ménager votre limite d’utilisation. J’ai vérifié chaque rendu avant de l’utiliser.

| Agent | Travail | Rendu |
|---|---|---|
| Chercheur d’hypothèses | 5 missions | 43 pistes, chacune avec ses preuves et ses contre-preuves. |
| Chercheur de firmes et de logiciels | 5 missions | Règles, prix et conditions, avec lien et date. |
| Développeur | 1 mission | Second simulateur indépendant. Sur 120 comparaisons, aucun désaccord hors du hasard du tirage. |
| Statisticien, chargé de réfuter | 1 mission | Douze remarques sur mes fiches, toutes vérifiées, fiches corrigées. Six pistes proposées à l’abandon. |
| Auditeur | 2 missions | Chiffres : environ 800 comparaisons, 11 écarts. Affirmations : 20 remarques. Je les ai vérifiées dans les sources, puis corrigées. |
| Décision | moi seul | Aucun autre agent ne peut déclarer une piste validée. |

| Compétence demandée | État | Usage dans cette mission |
|---|---|---|
| Deep Research | Utilisée | Cinq recherches sur les familles, quatre sur les firmes, une sur les logiciels. |
| Statistical Analysis | Utilisée | Critères, seuils et puissance des douze hypothèses. |
| Data Analysis | Utilisée | Sa liste de contrôle, appliquée à ce rapport et au classeur. |
| Scientific Coding | Utilisée | Simulateur de comptes : aucune valeur cachée, arrêt à la première erreur. |
| Data Visualization | Utilisée | Les trois graphiques de la page, couleurs vérifiées par programme. |
| Excel | Utilisée | Le classeur, avec ses formules vivantes. |
| Code Review | Installée, pas utilisée cette fois | J’ai préféré plus fort : un second simulateur, écrit à part sans voir le premier. |
| Machine Learning (14 compétences) | Installées, pas utilisées | Aucun modèle n’est entraîné avant votre accord. Elles serviront pour LAB-05. |
| Économétrie, finance quantitative, microstructure | N’existent pas | Recherche faite, aucun résultat. Je les remplace par des bibliothèques Python reconnues. |


### ChatGPT et Gemini

C’est possible par leur API, mais **aucun des deux n’est connecté**. Je n’en ai simulé aucun.

| IA | Aujourd’hui | Ce qu’il faudrait | Rôle utile |
|---|---|---|---|
| ChatGPT | Pas connecté. Aucun connecteur trouvé. | Une clé payante, [facturée à part de l’abonnement ChatGPT](https://www.nops.io/blog/openai-api-pricing/), et l’accès réseau à leur site. | Second avis pour réfuter une hypothèse. |
| Gemini | Pas connecté. Leur site est joignable d’ici. | Une clé à votre nom. [En formule gratuite, Google peut utiliser vos textes](https://ai.google.dev/gemini-api/docs/pricing). | Même rôle. |

Mon avis : pas nécessaire pour la première vague. Leur meilleur usage serait de contredire un protocole avant de le sceller. On ne leur enverrait ni prix, ni trades, ni clé.


## 6. Les prop firms

J’ai comparé 12 firmes. 37 offres et tailles ont assez de règles connues pour être calculées, 15 autres sont décrites sans calcul. Règles relevées le 28 décembre 2026.

- **Votre robot est interdit** chez Apex et Take Profit Trader. Phidias n’accepte qu’un robot surveillé, semi-automatique.
- **Il est accepté** chez Lucid, MyFundedFutures et Bulenox, s’il est à vous et sans haute fréquence. Topstep l’accepte aussi, mais [depuis votre propre ordinateur, pas depuis un serveur](https://help.topstep.com/en/articles/11187768-topstepx-api-access). Tradeify [demande la preuve qu’il est à vous](https://help.tradeify.co/en/articles/10468318-guidelines-for-traders) et refuse le même robot dans une autre firme.
- **Je n’ai confirmé pour aucune offre** les trois à la fois : perte maximale fixe, nuits permises, robot autorisé. Vos stratégies doivent donc fermer chaque soir.
- **Bulenox n’est pas la mieux placée.** À avantage égal et bon (Sharpe 1), le modèle donne +1 065 $ par an en lecture favorable, contre +2 318 $ chez Lucid Flex. En lecture prudente : −513 $ contre +511 $.
- **Si un avantage est prouvé un jour**, j’étudierais d’abord Lucid Flex, en 25K ou en 50K. Ce sont les deux seules offres calculées encore positives en lecture prudente avec un petit avantage (Sharpe 0,5) : +190 $ et +176 $ par an. Leurs pages ne sont pas datées : il faudra les relire avant tout achat.

<details><summary>Réussir l’évaluation : les règles de douze offres</summary>

| Offre | Prix, puis nouvel essai | Objectif | Perte maximale | Limite du jour | Meilleur jour | Durée | Activation |
|---|---|---|---|---|---|---|---|
| Lucid Flex 25K | 76 $, puis 45 $ | 1 250 $ | 1 000 $, suivie le soir, figée à +100 $ | aucune | 40 % du gain au plus | non trouvé | aucune |
| Lucid Flex 50K | 130 $, puis 80,75 $ | 3 000 $ | 2 000 $, suivie le soir, figée à +100 $ | aucune | 40 % du gain au plus | non trouvé | aucune |
| Topstep 50K | 49 $ par mois | 3 000 $ | 2 000 $, suivie le soir, figée au solde de départ | non trouvé | 55 % du gain au plus | 2 jours | 149 $ |
| Tradeify Select Flex 50K | 174 $, puis 119 $ | 3 000 $ | 2 000 $, suivie le soir | aucune | 40 % du gain au plus | 3 jours | aucune |
| Tradeify Select Daily 50K | 174 $, puis 119 $ | 3 000 $ | 2 000 $, suivie le soir | aucune | 40 % du gain au plus | 3 jours | aucune |
| Tradeify Growth 50K | 136 $ | 3 000 $ | 2 000 $, suivie le soir | non trouvé | aucune limite | aucun minimum | aucune |
| MFFU Rapid 50K | 209 $ | 3 000 $ | 2 000 $, suivie le soir | aucune | 50 % du gain au plus | 2 jours | aucune |
| MFFU Rapid EOD 50K | 225 $ | 3 000 $ | 2 000 $, suivie le soir | aucune | 30 % du gain au plus | 4 jours | aucune |
| MFFU Pro 50K | 265 $ | 3 000 $ | 2 000 $, suivie le soir | aucune | non trouvé | 2 jours | aucune |
| MFFU Signature 10K | 140 $ | 1 000 $ | 500 $, fixe | aucune | aucune limite | aucun minimum | aucune |
| Bulenox option 2 50K | 175 $, puis 78 $ | 3 000 $ | 2 500 $, suivie le soir | 1 100 $ (pause) | non trouvé | aucun minimum, 30 jours pour réussir | 148 $ |
| Phidias Fundamental 50K | 116 $ | 4 000 $ | 2 500 $, suivie le soir | aucune | aucune limite | 3 jours | 149 $ |

</details>

<details><summary>Être payé : les règles des douze mêmes offres</summary>

| Offre | Perte maximale | Réserve à laisser | Conditions | Montant d’un retrait | Nombre de retraits | Votre part | Robot |
|---|---|---|---|---|---|---|---|
| Lucid Flex 25K | 1 000 $, suivie le soir, figée à +100 $ | aucune | 5 jours gagnants d’au moins 100 $ | de 500 $ à 1 000 $, au plus 50 % du gain | 5, puis compte réel ou fin | 90 % | oui |
| Lucid Flex 50K | 2 000 $, suivie le soir, figée à +100 $ | aucune | 5 jours gagnants d’au moins 150 $ | de 500 $ à 2 000 $, au plus 50 % du gain | 5, puis compte réel ou fin | 90 % | oui |
| Topstep 50K | 2 000 $, suivie le soir, figée au solde de départ | aucune | 5 jours gagnants d’au moins 150 $ | de 125 $ à 2 000 $, au plus 50 % du gain | non trouvé | 90 % | oui |
| Tradeify Select Flex 50K | 2 000 $, suivie le soir, figée à +100 $ | aucune | 5 jours gagnants d’au moins 150 $ | de 250 $ à 2 500 $, au plus 50 % du gain | non trouvé | 90 % | oui, avec preuve de propriété |
| Tradeify Select Daily 50K | 2 000 $, suivie le soir, figée à +100 $ | 2 100 $ | aucune trouvée | de 250 $ à 1 250 $ | non trouvé | 90 % | oui, avec preuve de propriété |
| Tradeify Growth 50K | 2 000 $, suivie le soir, figée à +100 $ | aucune | meilleur jour sous 40 % | de 500 $ à 1 500 $ | 5, puis compte réel ou fin | 90 % | oui, avec preuve de propriété |
| MFFU Rapid 50K | 2 000 $, suivie en séance, figée à +100 $ | 2 100 $ | au moins 2 600 $ de gain | au moins 500 $, plafond non trouvé | non trouvé | 90 % | oui |
| MFFU Rapid EOD 50K | 2 000 $, suivie le soir | 2 100 $ | 500 $ de gain par cycle | minimum et plafond non trouvés | non trouvé | 90 % | oui |
| MFFU Pro 50K | 2 000 $, suivie le soir | 2 100 $ | aucune trouvée | au moins 1 000 $, plafond non trouvé | 3, puis compte réel ou fin | 80 % | oui |
| MFFU Signature 10K | 500 $, fixe | aucune | aucune trouvée | au moins 250 $, plafond non trouvé | non trouvé | 80 % | oui |
| Bulenox option 2 50K | 2 500 $, suivie le soir, figée à +100 $ | 2 600 $ | 10 jours de trading, meilleur jour sous 40 % | de 1 000 $ à 1 500 $ | non trouvé | 90 % | oui |
| Phidias Fundamental 50K | 2 500 $, suivie le soir, figée à +100 $ | aucune | 10 jours gagnants d’au moins 150 $, meilleur jour sous 30 %, au moins 2 600 $ de gain | au plus 2 000 $, minimum non trouvé | non trouvé | 80 % | semi-automatique surveillé seulement |

</details>

<details><summary>15 offres décrites sans calcul : une règle ou un prix manque, ou le robot est interdit</summary>

| Firme | Offre | Robot | Prix | Objectif / perte maximale | À savoir |
|---|---|---|---|---|---|
| Apex Trader Funding | [Intraday ou fin de journée, 25K à 150K](https://dashboard.apextraderfunding.com/agreement/user-agreement) | Interdit : chaque ordre doit être passé à la main | 219 $ (25K intraday), 21,90 $ avec un code ; autres prix non trouvés | 1 500 à 9 000 $ / 1 000 à 4 000 $ | Paiement unique, 30 jours, aucun nouvel essai à prix réduit. 6 retraits par compte, meilleur jour sous 50 %. |
| Take Profit Trader | [Intraday, Classic ou EOD, 25K, 50K, 150K](https://takeprofittraderhelp.zendesk.com/hc/en-us/articles/34431153546397-TakeProfitTrader-Universal-Trading-Policies-UTP) | Interdit à tous les stades | 110 à 499 $ par mois, activation 130 $ | 1 500 à 9 000 $ / 1 000 à 4 500 $ | Réserve égale à la perte maximale, part de 80 %. Nouvelle grille depuis le 23 novembre 2026. |
| Topstep | [Best Trading Combine, 5K à 50K, série limitée](https://www.topstep.com/blog/best-trading-combine) | Autorisé | à partir de 79 $ ; prix par taille non trouvé | 6 000 $ / 3 000 $ fixes (50K) | Perte fixe, sans limite du jour ni règle du meilleur jour, retrait dès 125 $, part de 80 %. À surveiller. |
| FundedNext Futures | [Flex 50K](https://fundednext.com/futures/flex) | Autorisé, stratégie personnelle | non trouvé | 2 500 $ / 1 500 $ en fin de journée | Part de 95 %, paiement unique, sans activation. |
| FundedNext Futures | [Bolt 50K](https://fundednext.com/futures/bolt) | Autorisé, stratégie personnelle | 99,99 $ une fois | 3 000 $ / 2 000 $ | Limite du jour 1 000 $ (pause), part de 80 %. Conditions de retrait non trouvées. |
| Lucid Trading | [Daily, 25K à 150K](https://support.lucidtrading.com/en/articles/15997244-luciddaily-funded-account) | Autorisé, haute fréquence interdite | non trouvé | 1 250 à 9 000 $ / 1 000 à 4 500 $ | Retrait chaque jour dès 500 $, mais réserve obligatoire et perte suivie en séance. Annonces américaines interdites. |
| Lucid Trading | [Direct, 25K à 150K, sans évaluation](https://support.lucidtrading.com/en/articles/12890164-luciddirect-payout-objectives) | Autorisé, haute fréquence interdite | 515 $ (50K, site tiers) | aucun / 1 000 à 5 000 $ | Meilleur jour limité à 20 % par cycle. |
| MyFundedFutures | [Builder 50K](https://help.myfundedfutures.com/en/articles/14290805-builder-plan-50k-a-comprehensive-guide) | Autorisé, haute fréquence interdite | 153 $ (site tiers) | 3 000 $ / 2 000 $ | Plafond de 2 000 $ par cycle, compte réel après le 5e retrait. |
| Bulenox | [Momentum, 25K à 150K](https://bulenox.com/help-center/momentum) | Autorisé si le robot est le vôtre | 94, 143, 248, 358 $ | 1 500 à 9 000 $ / 1 000 à 4 500 $ | Sans activation, 30 jours. Conditions de retrait non trouvées. |
| Bulenox | [Fast Track, sans évaluation](https://bulenox.com/help-center/fast-track) | Autorisé si le robot est le vôtre | 338 $ (25K) à 788 $ (150K) | aucun / 1 000 à 5 500 $ | Meilleur jour 20 %, puis 25 %, puis 30 %. |
| Phidias | [Express to Live, perte fixe](https://phidiaspropfirm.com/phidias-2-0) | Règle non trouvée pour cette offre | 69,25 à 225 $ avec code | 1 500 à 4 500 $ / 500 à 1 000 $ | La perte fixe la plus complète trouvée, mais très petite. |
| Phidias | [Premium, positions de nuit permises](https://phidiaspropfirm.com/rules) | Robot automatique interdit | 144,60 $ avec code (50K) | 4 000 $ / 2 500 $ | La seule offre de cette liste qui permet clairement la nuit en 50K. |
| Elite Trader Funding | [Static, 10K à 50K](https://elitetraderfunding.com/static/) | Accord écrit nécessaire | 147, 277, 497 $ par mois | 4 000 $ / 2 000 $ fixes (50K) | Perte fixe, mais abonnement mensuel élevé. |
| BluSky | [Static Growth, 150K à 300K](https://help.blusky.pro/en/articles/12433986-static-growth-plan) | Règle actuelle non trouvée | non trouvé | non trouvé / 1 000 à 5 000 $ fixes | Perte fixe très serrée pour la taille. |
| Alpha Futures | [Toutes](https://alpha-futures.com/resources/alpha-futures-vs-myfundedfutures-2026) | Interdit selon son propre comparatif | non étudié | non étudié | Écartée. |

</details>

<details><summary>Les sources des règles, avec leur date</summary>

| Offre | Niveau de preuve | Date | Pages |
|---|---|---|---|
| Topstep | officiel | pages d’environ le 19 au 23 décembre 2026 | [prix](https://help.topstep.com/en/articles/14289835-topstep-pricing-and-payment-questions), [évaluation](https://help.topstep.com/en/articles/8284197-trading-combine-parameters), [compte financé](https://help.topstep.com/en/articles/8284215-express-funded-account-parameters), [retraits](https://help.topstep.com/en/articles/8284233-topstep-payout-policy) |
| Lucid Flex | officiel (prix du 25K : site tiers) | pages de 2026, dates exactes non affichées | [prix](https://lucidtrading.com/product-category/lucidflex/), [évaluation](https://support.lucidtrading.com/en/articles/12945790-lucidflex-evaluation-account), [retraits](https://support.lucidtrading.com/en/articles/12945796-lucidflex-payouts) |
| Lucid Pro | officiel | pages de 2026, dates exactes non affichées | [prix](https://lucidtrading.com/), [retraits](https://support.lucidtrading.com/en/articles/12890092-lucidpro-payouts) |
| Tradeify Select Flex | officiel | plafonds en vigueur pour les comptes achetés depuis le 1er septembre 2026 | [prix](https://help.tradeify.co/en/articles/14369021-tradeify-pricing-reference), [retraits](https://help.tradeify.co/en/articles/12853966-select-flex-and-select-daily-payout-policies), [activation](https://help.tradeify.co/en/articles/10468246-are-there-activation-fees) |
| Tradeify Growth | officiel | offre lancée fin 2026 | [règles et prix](https://help.tradeify.co/en/articles/19080820-growth-gauntlet-faq) |
| MFFU Rapid | officiel (prix des tailles 25K, 100K et 150K : site tiers) | part de 90 % depuis le 12 janvier 2026 | [règles](https://help.myfundedfutures.com/en/articles/13134709-rapid-plan-50k-a-comprehensive-look), [prix](https://myfundedfutures.com/plans/rapid) |
| MFFU Rapid EOD | officiel (prix : 157 à 275 $ selon la page) | page de 2026 | [règles](https://help.myfundedfutures.com/en/articles/16158363-rapid-eod-50k-a-comprehensive-look) |
| MFFU Pro | officiel (prix : site tiers) | offre refondue en 2026 | [règles](https://help.myfundedfutures.com/en/articles/17573707-comprehensive-look-into-redesigned-pro-plan) |
| MFFU Signature | officiel | options de partage ajoutées le 17 décembre 2026 | [règles et prix](https://help.myfundedfutures.com/en/articles/18543937-signature-plans-a-comprehensive-guide) |
| Bulenox | officiel (limite du jour, réserve et plafonds : sites tiers) | conditions mises à jour en octobre 2026 | [prix](https://bulenox.com/accounts-pricing), [évaluation](https://bulenox.com/help-center/qualification), [retraits (tiers)](https://www.quantvps.com/blog/bulenox-payout-rules) |
| Phidias Fundamental | officiel | prix avec code promotionnel, vu en octobre 2026 | [règles](https://phidiaspropfirm.com/rules) |

</details>

« Suivie le soir » : le plancher monte avec votre meilleur solde du soir. « Suivie en séance » : il monte avec le plus haut touché en séance, même si le trade se retourne. C’est la règle la plus dure. Les tableaux complets, toutes tailles, sont dans le classeur Excel (laboratoire-fluxes.xlsx).


## 7. Le modèle économique des payouts

Cinq choses à ne jamais confondre :

| Étape | Où nous en sommes | À savoir |
|---|---|---|
| Backtest rentable | Oui, plusieurs | Aucun ne reste solide une fois comptés tous nos essais. |
| Challenge réussi | 0 réel | Seulement des simulations. |
| Compte financé | 0 réel | Seulement des simulations. |
| Payout simulé | Oui, dans ce modèle | Sur des gains inventés, pour comparer les firmes. Ce n’est pas une prévision. |
| Payout réellement encaissé | 0 $ | La seule ligne qui compte. La feuille « Suivi réel » du classeur l’attend. |

**ROI = (payouts nets − coûts totaux) ÷ coûts totaux.** Les coûts comptent le prix des challenges, les nouveaux essais, l’activation et les abonnements. Les commissions et le glissement sont déjà dans chaque trade. Les payouts sont nets de la part de la firme.

Le simulateur joue une année de bourse : on achète un challenge, on recommence si on échoue, on passe en compte financé si on réussit, on demande les retraits dès que c’est permis. Il rejoue 40 000 années par cas. Les gains sont inventés, avec un avantage que je choisis. Il ne dit donc pas ce que vous gagnerez : il compare les firmes à avantage égal.

<details><summary>Les douze offres en chiffres : coût, hasard, Sharpe 1, ROI et avantage minimal</summary>

| Offre | Coût moyen par an | Au hasard, favorable | Au hasard, prudente | Sharpe 1, favorable | Sharpe 1, prudente | ROI à Sharpe 1, favorable puis prudent | Sharpe minimal, prudente |
|---|---:|---:|---:|---:|---:|---:|---:|
| Lucid Flex 50K | 709 $ | +436 $ | −247 $ | +2 318 $ | +511 $ | 327 % ; 63 % | 0,2 |
| Lucid Flex 25K | 413 $ | +219 $ | −86 $ | +1 281 $ | +414 $ | 310 % ; 89 % | proche de 0 |
| Lucid Flex 150K | 1 203 $ | −4 $ | −900 $ | +3 018 $ | +200 $ | 251 % ; 15 % | 0,8 |
| Lucid Flex 100K | 1 118 $ | −110 $ | −831 $ | +2 261 $ | +118 $ | 202 % ; 10 % | 0,9 |
| Phidias Fundamental 50K | 867 $ | −426 $ | −633 $ | +1 155 $ | +109 $ | 133 % ; 11 % | 0,8 |
| Tradeify Select Flex 50K | 1 053 $ | +9 $ | −774 $ | +2 133 $ | −39 $ | 203 % ; −3 % | 1,1 |
| Lucid Pro 25K | 633 $ | −266 $ | −612 $ | +1 125 $ | −111 $ | 178 % ; −15 % | 1,2 |
| Topstep 50K | 1 022 $ | +137 $ | −590 $ | +1 990 $ | −173 $ | 195 % ; −15 % | 1,4 |
| Tradeify Growth 50K | 1 135 $ | −356 $ | −938 $ | +1 539 $ | −197 $ | 136 % ; −15 % | 1,3 |
| Bulenox option 2 50K | 1 033 $ | −716 $ | −987 $ | +1 065 $ | −513 $ | 103 % ; −42 % | 1,8 |
| MFFU Rapid 50K | 1 686 $ | −1 202 $ | −1 932 $ | +1 160 $ | −1 225 $ | 69 % ; −64 % | 2,8 |
| MFFU Signature 10K | 2 052 $ | −598 $ | −1 837 $ | +947 $ | −1 264 $ | 46 % ; −51 % | plus de 3 |

</details>

« Au hasard » : des trades sans aucune information, frais payés. C’est ce qu’il faut supposer tant que rien n’est prouvé. « Sharpe minimal » : l’avantage à partir duquel la lecture prudente ne perd plus. Le coût est celui de la lecture favorable.

- **L’offre compte autant que la stratégie.** Au même Sharpe de 1, le résultat favorable va de −339 $ à +3 018 $ par an sur les 37 offres.
- **Le 50K n’est pas toujours le meilleur choix.** Lucid Flex 25K coûte 413 $ par an contre 709 $, pour un ROI proche (310 % contre 327 %). Les grands comptes perdent leur intérêt dès que l’avantage est faible.
- **Un piège du modèle.** En pur hasard, Lucid Flex 50K montre +436 $ par an en lecture favorable, mais −247 $ en lecture prudente. Ce n’est pas un filon. Le premier chiffre suppose que la firme paie toujours, sans refus et sans règle cachée.
- **Un coût à ajouter.** Je n’ai pas trouvé le prix des données et du logiciel chez la plupart des firmes : il n’est pas compté. Chez Bulenox, il est affiché : 216 $ par mois de compte financé. En le comptant, son résultat favorable tombe de +1 065 $ à +56 $ par an. Le classeur a une case pour l’ajouter.
- **Un piège des règles.** Avec « cinq jours gagnants de 150 $ », un robot qui gagne 147 $ par bon jour n’est jamais payé, même s’il est rentable.
- **Risquer plus par trade améliore le plus souvent ce modèle**, car la perte est limitée au prix du challenge. Je ne le suis pas : vous avez demandé de ne pas gonfler les profits avec la taille.

**Comment se terminent les années, en lecture favorable** (résultat moyen de ces années entre parenthèses)

| Offre | Avantage | Aucun challenge réussi | Réussi, mais aucun retrait | Un seul retrait | Plusieurs retraits |
|---|---|---:|---:|---:|---:|
| Lucid Flex 25K | aucun, au hasard | 2 % (−585 $) | 37 % (−522 $) | 26 % (−3 $) | 34 % (+1 233 $) |
| Lucid Flex 25K | Sharpe 1 | 0 % (−511 $) | 12 % (−465 $) | 18 % (+50 $) | 70 % (+1 913 $) |
| Lucid Flex 50K | aucun, au hasard | 6 % (−988 $) | 28 % (−908 $) | 24 % (−202 $) | 42 % (+1 878 $) |
| Lucid Flex 50K | Sharpe 1 | 1 % (−874 $) | 9 % (−811 $) | 14 % (−92 $) | 76 % (+3 185 $) |
| Topstep 50K | aucun, au hasard | 6 % (−848 $) | 30 % (−1 030 $) | 24 % (−541 $) | 40 % (+1 566 $) |
| Topstep 50K | Sharpe 1 | 1 % (−815 $) | 10 % (−1 048 $) | 15 % (−559 $) | 74 % (+2 950 $) |
| Tradeify Select Flex 50K | aucun, au hasard | 7 % (−1 475 $) | 23 % (−1 381 $) | 23 % (−765 $) | 47 % (+1 288 $) |
| Tradeify Select Flex 50K | Sharpe 1 | 1 % (−1 326 $) | 7 % (−1 246 $) | 13 % (−602 $) | 79 % (+2 918 $) |
| Bulenox option 2 50K | aucun, au hasard | 28 % (−1 171 $) | 52 % (−1 240 $) | 11 % (+26 $) | 9 % (+2 998 $) |
| Bulenox option 2 50K | Sharpe 1 | 11 % (−1 140 $) | 40 % (−1 215 $) | 16 % (+41 $) | 34 % (+4 938 $) |

Réussir un challenge : le taux par tentative, puis après une année d’essais (40 000 années simulées par cas)

| Offre | Une tentative, au hasard | Une tentative, Sharpe 1 | Tentatives dans l’année, Sharpe 1 | Au moins un challenge réussi dans l’année, au hasard | Au moins un challenge réussi dans l’année, Sharpe 1 |
|---|---:|---:|---:|---:|---:|
| Lucid Flex 25K | 25 % | 40 % | 8,5 | 98 % | plus de 99 % |
| Lucid Flex 50K | 20 % | 35 % | 8,2 | 94 % | 99 % |
| Topstep 50K | 21 % | 35 % | 8,0 | 94 % | 99 % |
| Tradeify Select Flex 50K | 19 % | 33 % | 8,4 | 93 % | 99 % |
| MFFU Rapid 50K | 19 % | 33 % | 8,1 | 93 % | 99 % |
| Phidias Fundamental 50K | 16 % | 32 % | 5,3 | 78 % | 95 % |
| Bulenox option 2 50K | 9 % | 15 % | 9,3 | 72 % | 89 % |

**Ne confondez pas les deux.** Au hasard, une tentative réussit 9 % à 25 % du temps. Mais à force d’en acheter, on en réussit au moins un dans 72 % à 98 % des années, toujours au hasard. Réussir un challenge ne prouve donc pas un avantage. Une tentative encore en cours à la fin de l’année compte comme non réussie.

<details><summary>Lucid Flex 50K : du pur hasard à un avantage exceptionnel</summary>

| Avantage réel | Favorable, par an | Prudente, par an | Au moins un retrait | Année gagnante | Une mauvaise année sur dix finit sous |
|---|---:|---:|---:|---:|---:|
| Pur hasard | +436 $ | −247 $ | 66 % | 47 % | −1 018 $ |
| Sharpe 0,0 | +694 $ | −127 $ | 72 % | 54 % | −938 $ |
| Sharpe 0,5 | +1 416 $ | +176 $ | 83 % | 68 % | −857 $ |
| Sharpe 1,0 | +2 318 $ | +511 $ | 90 % | 80 % | −534 $ |
| Sharpe 1,5 | +3 424 $ | +893 $ | 95 % | 90 % | −38 $ |
| Sharpe 2,0 | +4 763 $ | +1 323 $ | 98 % | 95 % | +722 $ |

</details>

« Pur hasard » : aucune information, donc les frais font perdre peu à peu. « Sharpe 0 » : un tout petit avantage, qui paie juste les frais. C’est pourquoi les deux lignes diffèrent.

**Conclusion : pas de challenge maintenant.** Aucune stratégie du projet n’a un Sharpe prouvé au-dessus de zéro, une fois comptés tous nos essais. Dans le classeur Excel, vous pouvez changer l’offre, l’avantage et la part des retraits vraiment versés : tout se recalcule.


## 8. Les trois expériences prioritaires

|  | LAB-01. Nuit contre jour, entre matières premières | LAB-05. Les actions de l’indice avant l’indice | LAB-02. Positions forcées du bitcoin |
|---|---|---|---|
| Question | Les marchés qui ont trop bougé la nuit reviennent-ils pendant la journée, par rapport à leurs voisins ? | Le dernier mouvement de chaque grande action annonce-t-il la demi-heure suivante du Nasdaq ? | Quand des comptes sont fermés de force, le bitcoin rebondit-il plus qu’après un choc ordinaire ? |
| Données | En main. 596 séances sur vrais futures (30 mai 2024 au 21 octobre 2026). Fonds or, argent, pétrole et platine : environ 2 100 séances de plus avant mai 2024, avec une règle voisine. | Étape 0 en main ; étape 1 gratuite, à récupérer par le robot de collecte déjà présent dans le projet. Environ 29 000 demi-heures hors apprentissage. | Gratuit, vérifié accessible. Environ 1 590 séances ; quelques centaines d’épisodes. |
| Règle | Signal : mouvement de 18 h la veille à 8 h (New York), divisé par son écart-type des 60 séances passées. Entrée à 9 h, sortie à 15 h. Acheter les 2 marchés les plus baissés, vendre les 2 plus montés, montants égaux. Marchés : pétrole (CL), essence (RB), fioul (HO), or (GC), argent (SI), cuivre (HG), platine (PL). Jours de changement de contrat exclus. | Étape 0 : une seule régression régularisée, réglage fixé d’avance, réapprise chaque année sur le passé seulement. Entrées : dernier mouvement d’une demi-heure de chacune des 10 valeurs et du fonds. Sortie : mouvement du fonds de la 5e à la 30e minute suivante. Étape 1, seulement si l’étape 0 passe : 50 actions et un gain net de frais. | Pendant la séance américaine : chute des positions ouvertes sur 4 h sous le 5e centile des 90 jours précédents, avec un mouvement d’au moins un écart-type. Prendre le sens inverse 4 h, sortie au plus tard à 16 h, sur le micro bitcoin (MBT). |
| Sur un compte 50K | Seulement trois micros possibles : pétrole, or et cuivre. L’effet devra tenir aussi sur ces trois-là. | 1 MNQ, fermé chaque soir. | Micro bitcoin, si la firme l’accepte. |
| Référence au hasard | Mêmes séances, mouvements de nuit mélangés entre marchés (2 000 tirages) ; et mouvement de nuit de la veille. | Même modèle avec les actions décalées d’un jour ; même modèle avec le seul passé de l’indice. | Mêmes mouvements de prix SANS chute des positions ouvertes : c’est la vraie comparaison. |
| Arrêt rapide | t avant frais inférieur à 1 sur les vrais futures : on arrête cette piste. | Pas mieux que le même modèle avec les actions décalées d’un jour, ou que le modèle qui ne voit que le fonds. | Moins de 150 épisodes, ou écart avant frais avec les chocs sans purge inférieur aux frais (7 points de base). |
| Pour continuer | t d’au moins 2,5 après frais, mieux que 95 % des tirages mélangés, même signe chaque année. | t d’au moins 2,5, et une corrélation d’au moins 0,022 : en dessous, les frais mangent tout. | t d’au moins 2,64 contre les chocs ordinaires, dans les deux moitiés de la période. |
| Chance que le test le voie | Si l’effet est aussi fort que dans l’étude : 96 % au plus. S’il a fondu de moitié : 25 % au plus. | 82 % si le Sharpe est de 1,5 avant frais. C’est mon hypothèse : l’étude ne donne que 0,98 après frais. S’il a fondu de moitié : 8 %. C’est voulu : un effet si petit ne paierait plus les frais. | Aucun chiffre publié fiable. Avec 300 épisodes, il faut un effet d’environ 38 points de base pour le voir. |
| Chance que ce soit vrai et exploitable | 8 % | 6 % | 5 % |
| Si ça échoue, nous saurons que | Sur ces 7 marchés et à ces heures, la prime d’ouverture a disparu ou ne paie pas les frais. Un effet réduit de moitié passerait souvent inaperçu : l’échec ne fermerait donc pas toute la famille. | Une régression sur ces 10 valeurs, à la demi-heure, n’annonce rien d’assez fort pour payer les frais. Cela ne ferme pas l’apprentissage automatique : 50 actions ou d’autres durées resteraient possibles, chacune comptée comme un nouvel essai. | Le retour après une purge n’est pas plus fort qu’après un choc ordinaire, ou il est trop petit pour être vu avec quelques centaines d’épisodes. |

**Pourquoi cet ordre ?** D’abord les deux tests qui ont le plus de chances de voir un effet s’il est aussi fort que prévu. Ils ne coûtent rien. LAB-02 vient après, car aucun chiffre publié n’est fiable.

**Ma réserve principale.** Pour LAB-01, l’étude trie les marchés à l’ouverture même. Nous entrerions une heure plus tard. Une partie de l’effet peut déjà être partie. Je n’ai lu que des extraits de cette étude, et je n’ai trouvé aucun chiffre après frais.


## 9. Les critères de validation et d’invalidation

Une piste doit passer dix portes, dans l’ordre. Une seule porte fermée suffit pour l’arrêter.

| Porte | Ce qu’on demande | Ce qui l’arrête |
|---|---|---|
| 0. Mécanisme | Qui paie, et pourquoi il continuera. Différence écrite avec les 177 idées passées. | Pas de mécanisme, ou idée déjà faite : pas de test. |
| 1. Données et puissance | Données datées, licence claire, chance de conclure calculée avant. | Un échec n’apprendrait rien : pas de test. |
| 2. Protocole scellé | Règle, marchés, dates, frais et seuil écrits, puis empreinte. | Un changement après coup devient un nouvel essai, compté. |
| 3. Effet avant frais | Arrêt rapide et bon marché. | t inférieur à 1 : piste arrêtée. |
| 4. Effet après frais | Réglages appris sur le passé seulement, année après année. t au-dessus du seuil du budget d’erreur. | Sous le seuil : rejetée. |
| 5. Hasard | Mêmes séances, même nombre de trades, signal mélangé. | Ne bat pas 95 % des tirages : rejetée. |
| 6. Robustesse | Frais doublés, entrée retardée, réglages voisins, sans les meilleures séances, même signe chaque année. | Un seul de ces points fait tout tomber : rejetée. |
| 7. Suivi sans argent | Séances futures, jamais vues. C’est la seule vraie preuve. | Résultat contraire : rejetée. |
| 8. Challenge simulé | Chaque tentative avec sa propre perte maximale, comparée au hasard sous les mêmes règles. | Retraits attendus inférieurs aux coûts en lecture prudente : pas de challenge. |
| 9. Votre décision | Aucun achat et aucun ordre sans votre accord. | Vous seul décidez. |

Trois verdicts possibles. Le mot « validée » n’est pas utilisé pour un simple bon profit passé.

| Verdict | Quand |
|---|---|
| Rejetée | Elle tombe à une porte. Elle reste au registre pour ne pas être redécouverte sous un autre nom. |
| À suivre sans argent | Elle passe les portes 0 à 6. Ce n’est pas une stratégie validée. Un t de 3,7 ou plus la rend prioritaire, sans la dispenser du suivi. |
| Solide | Elle passe aussi le suivi futur, sur des séances jamais vues. Jamais sur le passé seul. |


### Le budget d’erreur

Plus on essaie, plus le hasard produit de faux succès. Avec 453 essais jugés à t 2, il en donnerait une dizaine à lui seul. La règle est donc : **la barre monte à chaque essai et ne redescend jamais**. Le premier essai doit atteindre t 2,5, le quatrième 2,81, le douzième 3,41. Le risque d’un seul faux succès reste ainsi sous 5 % pour tous les essais de ce laboratoire. Les tests 60/40 et nouvelles, scellés avant, ont leur propre budget. Et cette règle ne rattrape pas les 453 essais passés : aucun de leurs résultats ne sert de preuve ici.

| Essai numéro | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| t minimal | 2,50 | 2,50 | 2,64 | 2,81 | 2,94 | 3,04 | 3,12 | 3,20 | 3,26 | 3,32 | 3,37 | 3,41 |

Un test réussi n’est pas une preuve. Chance qu’il montre un vrai effet, selon la chance de départ et la barre franchie, pour un test qui voit un vrai effet une fois sur deux :

| Chance de départ | t 2,0 | t 2,5 | t 3,0 | t 3,7 |
|---|---:|---:|---:|---:|
| 1 % | 18 % | 45 % | 79 % | 98 % |
| 2 % | 31 % | 62 % | 88 % | 99 % |
| 5 % | 54 % | 81 % | 95 % | plus de 99 % |
| 8 % | 66 % | 88 % | 97 % | plus de 99 % |

Autre limite à connaître : avec un seul marché et une règle jouée tous les jours, il faut environ 15 ans de données pour prouver un Sharpe de 1 (t d’au moins 3, vu huit fois sur dix), et 59 ans pour un Sharpe de 0,5. C’est pourquoi les briques trop petites ne sont jamais jugées seules, et pourquoi le suivi futur est obligatoire.

<details><summary>Vos neuf exigences de méthode, une par une</summary>

| Votre point 7 | Où il est appliqué |
|---|---|
| 1. Définir le mécanisme économique | Porte 0 |
| 2. Vérifier les données disponibles | Porte 1 |
| 3. Définir les conditions avant le test | Porte 2 |
| 4. Mesurer les coûts réels | Portes 3 et 4 : frais mesurés sur 3 ans pour chaque marché |
| 5. Effectuer les validations temporelles | Porte 4 |
| 6. Contrôler la sélection et les essais multiples | Porte 4 : budget d’erreur |
| 7. Comparer à une référence aléatoire | Porte 5 |
| 8. Tester la robustesse | Porte 6 |
| 9. Suivi prospectif sans argent réel | Porte 7 |

</details>


## 10. Le plan de recherche hiérarchisé

Aucun test sur des prix réels avant votre accord sur ce programme. Ensuite, une étape après l’autre, avec un rapport à la fin de chaque test, bon ou mauvais.

| Ordre | Étape | Travail | Décision à la fin |
|---|---|---|---|
| 1 | LAB-01, nuit contre jour entre matières premières | Lire l’étude en entier, sceller la règle, vous la montrer, puis tester. | Je vous remets le rapport avant de continuer. |
| 2 | LAB-05, étape 0, les actions avant l’indice | Sceller, vous montrer la règle, puis un seul modèle, jugé hors échantillon. | Si elle passe : votre accord pour collecter 50 actions. |
| 3 | LAB-02, positions forcées du bitcoin | Compter d’abord les épisodes. Moins de 150 : arrêt sans test. Sinon, sceller, vous montrer la règle, puis tester. | Bilan de la première vague. |
| 4 | LAB-04, météo et gaz | Mesurer d’abord si le gaz a déjà réagi avant 9 h. | Presque toute la réaction avant 9 h : on arrête cette piste. |
| 5 | Panier | Assembler seulement ce qui est passé, avec les briques LAB-06 et LAB-10. | Suivi sans argent. |
| 6 | Compte | Choisir la firme et la taille avec le modèle de la partie 7. | Votre décision, jamais la mienne. |

**Le même rapport après chaque test.** Vos onze points : nombre de trades, profit factor, Sharpe, espérance par trade, drawdown maximal, taux de réussite, challenges réussis et échoués, pourcentage de réussite, résultats hors échantillon, résistance aux frais, comparaison avec le hasard. J’y ajoute la taille de l’effet, sa fourchette d’incertitude et le nombre d’observations.


### En parallèle, sans rien modifier

| Quand | Quoi | À savoir |
|---|---|---|
| Avant le 8 janvier 2027 | LAB-07 : écrire et sceller les sens attendus, puis seulement regarder. | Un exercice sans argent. Passé cette date, il faut attendre un an. |
| 8 janvier au 9 mars 2027 | FLUXES : premiers verdicts possibles de vos configurations et des quatre confluences. | Rien n’est modifié. Il faut seulement enregistrer chaque séance. |
| Vers le 24 mars 2027 | Première lecture du suivi de K5 et des versions de la zone de bruit. | Déjà prévu, rien à faire. |
| Quand vous voudrez | Test 60/40, puis les deux tests sur les nouvelles. | Scellés le 28 décembre 2026, avec leur propre budget d’erreur. Ils n’attendent que votre feu vert. |


### Si la première vague ne donne rien

Ce ne sera pas la preuve qu’aucune stratégie n’existe. On saura seulement que ces trois règles-là, sur ces marchés et à ces heures, ne paient pas. Chaque fiche dit ce que son échec apprend, et ce qu’il n’apprend pas. On passe alors à l’information physique (LAB-04), puis au carnet, à condition de l’avoir enregistré.


### La protection de FLUXES

Les quatre confluences, les configurations gelées, les données et les protocoles scellés n’ont pas été touchés. Le laboratoire vit sur sa propre branche. Aucun ordre, aucun achat, aucune dépense.


## Ce que je n’ai pas vérifié

- **Règles des firmes.** J’ai lu des extraits de leurs pages d’aide, pas les pages entières. 187 règles restent introuvables sur les 37 offres calculées. Avant tout achat, il faut relire la page officielle le jour même.
- **Votre pays.** Certaines firmes n’acceptent pas toutes les régions. [Topstep](https://help.topstep.com/en/articles/8284116-am-i-eligible-to-trade-with-topstep) a changé ses conditions pour certaines régions le 15 décembre 2026. À vérifier par vous.
- **Études.** Ce sont aussi des extraits. Chaque étude sera lue en entier avant de sceller un test. Le site de celle de LAB-01 m’est fermé : il faudra m’envoyer le PDF, ou autoriser son adresse dans les réglages réseau.
- **Modèle économique.** Il joue un trade par séance, avec des gains inventés. L’argent encore dans les comptes à la fin de l’année est compté comme perdu. Les impôts ne sont pas comptés.
- **Chances données pour chaque piste.** C’est un jugement écrit avant les tests, pas une mesure.
- **Classement des 177 idées.** Fait à la main, une ligne par idée. Les totaux sont vérifiés, les frontières entre familles restent discutables.

**Contrôles faits.** Totaux de la cartographie vérifiés par programme. Simulateur comparé à une seconde version écrite à part. Classeur : aucune erreur de formule, 957 valeurs comparées au simulateur, toutes identiques. Deux relectures indépendantes, l’une des chiffres, l’autre des affirmations : 31 remarques, vérifiées puis corrigées.
