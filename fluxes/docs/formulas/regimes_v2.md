# Régimes V2 : confluences gelées et fiches A à F, par sens et par régime de séance (étude séparée)

Commande : `uv run fluxes recherche regimes-v2 [--tables FICHIER ...] [--sans-seance AAAA-MM-JJ ...]
[--sans-fichier]`

**Statut : étude NOUVELLE et SÉPARÉE, gelée le 2026-12-14 avant 09:30 New York (15:30 Paris), avant la
première séance de sa propre fenêtre.** Elle répond à une seule question : les confluences gelées et les
fiches A à F ont-elles un avantage directionnel réel après coûts, et si oui dans quel régime de séance
(baissier, latéral, haussier) et dans quel sens (ACHAT, VENTE) ?

Elle ne change rien à ce qui existe :

* `regimes_confluences_v1` (`regime_study.py`, `regime_render.py`, sa fiche, sa commande
  `recherche regimes`) reste strictement inchangée ; la V2 appelle ses fonctions telles quelles et refuse
  de s'exécuter si la définition du régime de la V1 a changé (`check_v1`) ;
* le registre des confluences gelées est lu sans jamais être écrit ; les confluences, leurs conditions,
  leur sens, leur horizon, leur position, leur empreinte des moteurs et leur jugement par `confluences_v2`
  (`uv run fluxes confluences evaluer`) ne changent pas ;
* les fiches A à F (`research/specs`) et les fichiers de `config/` sont lus, jamais écrits ;
* aucun ordre n'est jamais envoyé ; une cellule validée n'est pas une preuve de rentabilité.

Code : `src/fluxes/discovery/regime_v2.py` (calculs, purs) et `src/fluxes/discovery/regime_v2_render.py`
(rapport, tableaux, console). Tests : `tests/unit/test_regime_v2.py`. Tout ce qui est fixé avant la
fenêtre est dans `regime_v2.definition()`, scellé par `regime_v2.seal()` (16 premiers chiffres
hexadécimaux du sha256 du JSON canonique), épinglé par le test `SHIPPED_SEAL` : toute modification se voit.

## 1. Sorties

Dans `reports/recherche/<date_heure>/` (un nouveau dossier à chaque exécution) :

* `8_regimes_v2.md` : statut et sceau ; question et systèmes ; définition mathématique du régime ;
  contrôle sans information future ; répartition des régimes par séance et par demi-heure (New York et
  Paris), observations disponibles et insuffisances ; résultats ACHAT et VENTE par régime pour chaque
  système ; sensibilité 1,0 / 1,96 ; règle de classement et verdicts ; séances nécessaires ; limites ;
* `8_regimes_v2_cellules.csv` : une ligne par cellule (système, horizon, sens, régime, seuil, partie) avec
  toutes les mesures, les quatre p, la p corrigée, le statut et les séances nécessaires ;
* `8_regimes_v2_repartition.csv` : par séance et par demi-heure, les barres de chaque régime aux deux
  seuils ;
* `8_regimes_v2_barres.csv` : le régime de chaque barre, son t, ses mouvements et l'écart entre le moment
  où elle est connue et la fin du dernier mouvement utilisé ;
* `provenance.json` : commande, sceau et définition, registre lu (sha256), identifiants et sceaux des
  confluences, fiches et leurs sceaux, séances de découverte, de la fenêtre et suivantes, contrôle sans
  information future.

La console reprend l'essentiel : sceau, avancement de la fenêtre, contrôle sans information future,
régimes des séances de découverte et leurs insuffisances. Dès la première séance de la fenêtre, elle
donne aussi les régimes de la fenêtre aux deux seuils (barres et séances de chaque régime, avec le
minimum de séances d'un test et d'une validation), puis une ligne par séance de la fenêtre (barres de
chaque régime, indéterminé compris : les mêmes comptes que la section 4.1 du rapport). Suivent les
résultats par système en découverte et les verdicts. Ces lignes décrivent : elles ne classent ni ne
jugent rien.

## 2. Systèmes étudiés

* Les confluences du registre gelées au plus tard le 2026-12-13 (quatre au gel de la V2 ; un autre nombre
  est signalé en tête du rapport, car la famille de tests ne serait plus celle prévue). Une confluence
  gelée après le 2026-12-13 est hors de la V2 (listée à part).
* Les fiches `A-v1`, `B-v1`, `C-v1`, `D1-v1`, `D2-v1`, `E-v1`, `F-v1`, chacune à chacun de ses horizons
  jugés (deux par fiche) : quatorze systèmes. Une fiche absente ou refusée est signalée.
* Chaque système est étudié séparément en **ACHAT** et en **VENTE**. Pour une confluence gelée, son sens
  gelé reste jugé par `confluences_v2` ; la V2 lit aussi les mêmes barres dans le sens opposé, pour savoir
  si le résultat dépend du sens.

Observations :

* **confluence** : chaque barre de la séance régulière que le protocole garde (`regime_study.entries`,
  inchangée : contrat du jour, empreinte du gel, qualité OK, résultat complet) et où toutes ses conditions
  sont vraies ; son net est celui de la position du protocole (1 MES, coûts et stop de risque compris), à
  l'achat et à la vente ;
* **fiche** : chaque position prise, une à la fois par sens, par `configurations.evaluation.take`
  (inchangée) à partir des signaux DÉCLENCHÉS du moteur des configurations ; 1 MES aux coûts de
  `config/costs.yaml`, stop de risque de la politique (250 $ coûts compris) ;
* sont comptées à part, jamais rangées dans un régime : les barres hors de la séance régulière, les
  observations sans régime (moins de 30 mouvements, environ la première demi-heure), les signaux pendant
  une position ouverte, les positions au-delà de la clôture, les résultats incomplets.

## 3. Régime : définition mathématique et seuil |t| >= 1,0

Pour une barre b de la séance régulière (09:30-16:00 New York, 15:30-22:00 Paris), soient x_1, ..., x_n
les mouvements à une minute (ticks, résultat « 1 min » COMPLET) des barres de la même séance et du même
contrat dont ce mouvement était terminé, marge comprise, quand b est connue :

    la barre j compte pour b  si  connue_j + réaction + 60 s + 30 s <= connue_b
    m  = (x_1 + ... + x_n) / n
    s² = (x_1² + ... + x_n² - n m²) / (n - 1)           (variance sans biais)
    t  = m / (s / racine(n)) = (x_1 + ... + x_n) / racine(n s²)

* n < 30 : INDÉTERMINÉ ;
* t >= +1,0 : HAUSSIER ; t <= -1,0 : BAISSIER ; -1,0 < t < +1,0 : LATÉRAL (la borne est directionnelle) ;
* s² = 0 : t = 0 si la somme est nulle, ±infini sinon.

t est la statistique de Student de la moyenne des mouvements depuis l'ouverture : la dérive de la séance
comptée en erreurs types. Si les mouvements étaient indépendants, de même loi et sans dérive, |t| >= 1,0
arriverait par hasard environ une fois sur trois (Student à n - 1 degrés de liberté : 32,6 % à n = 30,
31,8 % à n = 390 ; loi normale : 31,7 %) et |t| >= 1,96 environ une fois sur vingt (6,0 %, 5,1 %, 5,0 %).
« Baissier au seuil 1,0 » veut donc dire « la séance a baissé d'au moins une erreur type depuis
l'ouverture », pas « tendance démontrée ».

**Le seuil 1,0 décide** (fixé avant la fenêtre : il laisse assez de barres directionnelles pour juger) ;
**le seuil 1,96 est une sensibilité**, décrite pour chaque cellule à côté de celle à 1,0, jamais choisie
après coup. C'est le régime de `regimes_confluences_v1` (même fonction), pris aux deux seuils.

Limites : les mouvements à une minute ne sont pas indépendants (autocorrélation, volatilité variable), t
n'a donc pas exactement la loi de Student ; il change lentement au fil de la séance : les barres d'une
même séance ne sont pas des observations indépendantes, d'où des tests par séance (section 6).

## 4. Aucune information future

* Le régime d'une barre ne repose que sur les mouvements terminés, avec 30 s de marge, avant que la barre
  soit connue (section 3) ; avec des barres d'une minute, la barre t repose sur les barres 0 à t - 2.
* À chaque exécution, `label_bars` recalcule à part le t de chaque barre à partir de ces seuls
  mouvements et le compare au régime donné par la V1 : « régime différent du recalcul » et « mouvement
  terminé après la barre » doivent valoir 0 (sinon le rapport et la console écrivent ÉCHEC et l'étude
  n'est pas interprétable) ; l'écart minimal entre le moment où la barre est connue et la fin du dernier
  mouvement utilisé est affiché.
* Les tests vérifient que réécrire les mouvements qui suivent une barre, ou couper la table après elle,
  ne change pas son régime, et que le contrôle détecte un régime qui aurait regardé en avant.
* Dépendent de la suite de la séance, et ne servent jamais à classer une barre : la dérive finale de la
  séance (décrite) ; la référence (section 5, connue à la clôture, point de comparaison seulement) ; le
  contrat retenu chaque jour (le plus présent).

## 5. Mesures d'une cellule

Une cellule : un système, un horizon, un sens, un régime (ou toutes les barres classées, décrit), un
seuil, une partie (section 7).

* observations, séances indépendantes où elles apparaissent ;
* fréquence : observations par séance de la partie, et pour 100 barres de ce régime dans la partie ;
* net moyen après coûts (1 MES) ; part des gagnants ;
* **référence** : la moyenne après coûts de toutes les barres éligibles de la même séance, du même régime
  (au même seuil), du même sens et au même horizon ; **écart** = net moyen - référence de sa séance. Un
  système qui ne fait pas mieux qu'une entrée quelconque dans le même régime n'a pas d'avantage propre,
  même si son net est positif ;
* trades pris une position à la fois (pour une confluence, une barre présente pendant un trade ouvert de
  la même séance est sautée) : nombre, profit factor, drawdown maximal, part du net apportée par la
  meilleure séance, net par trade sans elle.

## 6. Tests

Hypothèse nulle (unilatérale) : moyenne <= 0, pour le net et pour l'écart, chacun par deux tests de
`deliverables.mean_test` : le bootstrap par séances du protocole (séances tirées avec remise, 4999
tirages, graine fixe dérivée de « 20261214|regimes_v2 ») et le test exact par séance (signes des totaux
de séance, tous les cas jusqu'à 16 séances : p >= 1/2^k ; au-delà, 4999 tirages de signes : p >= 1/5000).
**La p d'une cellule est la plus grande des quatre.**

Minimums d'un test : 30 observations sur 8 séances ; sinon ÉCHANTILLON INSUFFISANT, jamais validée. Sur
les séances de découverte, une p est montrée dès 10 observations sur 2 séances, EXPLORATOIRE.

## 7. Fenêtre, regards et correction

* Découverte : les séances jusqu'au 2026-12-13 ; elles décrivent, elles ne démontrent rien. Seules
  elles peuvent être laissées de côté (`--sans-seance`, par exemple une séance partielle).
* Fenêtre : les 40 premières séances enregistrées à partir du 2026-12-14 ; aucune ne peut être laissée de
  côté. Après elles : décrit seulement.
* Deux regards : aux 20 premières séances, puis aux 40 premières. Avant un regard complet : EN ATTENTE
  (n/20 ou n/40 séances), aucun verdict.
* Famille : système × horizon × sens × régime au seuil 1,0 (au gel : 4 confluences + 14 systèmes de
  fiches = 18 systèmes, 108 tests). Correction de Holm sur la famille à chaque regard, au niveau 0,025
  (0,05 réparti sur les deux regards, Bonferroni : au plus 5 % de fausse validation en tout) ; une p
  absente compte 1. Le seuil 1,96 et « toutes les barres classées » ne sont jamais testés.
* Avec 108 tests, une cellule ne peut être la première validée qu'avec au moins 13 séances (1/2^k <=
  0,025/108) ; le rapport donne ce minimum pour la famille effective.

## 8. Validation et classement (fixés avant la fenêtre)

Une cellule est **VALIDÉE PAR L'ÉTUDE** à un regard complet si sa p corrigée est au plus 0,025, son net
moyen et son écart à la référence sont tous deux positifs, avec au moins 30 observations sur 8 séances ;
sinon NON VALIDÉE (ou ÉCHANTILLON INSUFFISANT sans test).

Classement d'un système, sur les (sens, régime) validés au seuil 1,0 à l'un des deux regards :

* aucun : « dépourvue d'avantage démontré » ;
* ACHAT et VENTE validés : « exploitable dans les deux directions » ;
* un seul sens, un seul régime : « spécialisée dans les marchés baissiers » (ou haussiers, ou latéraux) ;
* un seul sens, plusieurs régimes : « avantage dans un seul sens, dans plusieurs régimes ».

Le seuil 1,96 ne change jamais le classement : chaque cellule validée y est notée « même sens »,
« FRAGILE » (net ou écart de signe contraire à 1,96) ou « non vérifiable » (moins de 10 observations à
1,96). Les régimes où aucun des deux sens n'a pu être testé au dernier regard complet sont listés « non
jugés » : le système n'y est ni bon ni mauvais, il n'y est pas mesuré.

## 9. Observations insuffisantes

Le rapport (section 4.3) donne, par instrument, partie, seuil et régime, les barres, les séances où le
régime apparaît et ses épisodes, et dit si un test (8 séances) puis une validation (13 séances avec 108
tests) sont possibles. Quand les séances de découverte ne contiennent pas assez de véritables
observations haussières ou baissières, il l'écrit en clair (« INSUFFISANT ») avec le nombre de séances
qu'il faudrait au rythme observé, ou « aucun rythme mesurable » si le régime n'est jamais apparu. La
section 8 donne, cellule par cellule, les séances nécessaires pour atteindre les minimums.

## 10. Limites

* Peu de séances de découverte, toutes en décembre 2026 ; la fenêtre couvre environ deux mois d'hiver :
  aucune conclusion au-delà de ces conditions de marché.
* Le régime est une statistique de la dérive passée de la séance, pas une vérité du marché ; au seuil
  1,0, environ un tiers des barres d'un marché sans dérive serait classé directionnel.
* Les observations d'une confluence se chevauchent : les tests se font par séance ; profit factor et
  drawdown viennent des trades pris un à la fois.
* Coûts de `config/costs.yaml` et stop de risque : une exécution réelle peut faire moins bien.
* Une cellule validée dit qu'un avantage est peu probable par hasard sur ces séances, pas qu'il durera.
  Avant toute utilisation : mode ombre, puis 1 MES avec un risque d'au plus 250 $, exécution entièrement
  manuelle.

## 11. Tests (`tests/unit/test_regime_v2.py`, données SYNTHÉTIQUES)

Sceau épinglé et V1 inchangée ; t recalculé à la main et classement aux deux seuils (borne comprise) ;
aucune information future (mouvements suivants réécrits, table coupée, contrôle qui détecte un régime
qui regarde en avant) ; calendrier de la découverte et des deux regards ; répartition par séance et par
demi-heure (New York et Paris, heure d'été comprise) et observations disponibles ; un avantage planté à la
vente en séances baissières validé dans ce sens et ce régime seulement, classé « spécialisée dans les
marchés baissiers » ; rien de validé sans avantage ; rien de jugé avant le premier regard ; FRAGILE à
1,96 sans changer le classement ; Holm avec une p absente comptée 1 ; règle de classement ; confluence
gelée après le 2026-12-13 hors de la V2 ; fiche prise une position à la fois par sens, dans le régime de
sa barre ; rapport, tableaux et console (régimes de la fenêtre, puis de chacune de ses séances, absents
avant la fenêtre) ; commande qui lit le registre et les fiches sans les écrire et
refuse de laisser de côté une séance de la fenêtre.
