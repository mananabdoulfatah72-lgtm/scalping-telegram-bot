# Les 14 dimensions order flow v1 (phase 2 de la directive de recherche)

Commande : `uv run fluxes recherche orderflow [--barres DOSSIER] [--jours AAAA-MM-JJ ...]
[--symboles SYM ...] [--barre 60] [--tirages 5000] [--graine 20261213]`.

Code :

* `src/fluxes/discovery/flow_dimensions.py` : registre des variables et mesures par barre ;
* `src/fluxes/discovery/flow_stats.py` : statistiques ;
* `src/fluxes/discovery/flow_render.py` : rapport et tables.

Tests : `tests/unit/test_flow_dimensions.py`. Chaque formule y est vérifiée contre des valeurs calculées à la
main. Le placebo y est calibré sur des données sans lien et sur un lien injecté. La commande y est rejouée de
bout en bout sur une archive SYNTHETIC_TEST.

Lecture seule. Le moteur order flow v1 est rejoué sans aucune modification : mêmes barres, mêmes paramètres,
même empreinte des moteurs. La commande n'ajoute aucune clé de configuration et n'écrit dans aucune table des
moteurs. Le laboratoire et le gel des hypothèses ne changent donc pas.

**Reprise sans rejeu** (`--barres reports/recherche/<dossier>`) : la commande relit le fichier par barre
d'un rapport précédent au lieu de rejouer l'archive (quelques secondes au lieu du rejeu). Elle refuse le
dossier si :

* la formule de mesure n'est pas celle du code ;
* le nombre de barres lues diffère de celui écrit à la mesure ;
* l'empreinte SHA-256 du fichier diffère de celle écrite à la mesure (rapports écrits depuis ce contrôle) ;
* la durée des barres diffère de `--barre`.

Le fichier par barre ne garde que les valeurs : les motifs d'absence restent dans le rapport d'origine. Les
écarts d'empreinte des moteurs entre la mesure et aujourd'hui sont écrits dans l'en-tête du rapport.

## 1. Principe

* Les barres viennent des événements bruts de la passerelle, pas de bougies :
  * chaque transaction, avec le côté agresseur donné par la plateforme ;
  * chaque cotation ;
  * chaque incrément du carnet ;
  * chaque instantané du carnet agrégé (`mbp`).
* Seules les barres de la séance régulière (09:30-16:00 New York) donnent une ligne. Durée par défaut :
  60 s. Toute durée entière qui divise 5 minutes est admise.
* Chaque variable déclare sa **nature** :
  * `BRUTE` : champ reçu tel quel ;
  * `CALCULEE` : calcul exact sur les événements reçus ;
  * `APPROXIMATION` : estimation de ce que le flux ne transmet pas.
* Chaque variable déclare aussi son **besoin de données** sur sa barre :

  | Besoin | Condition (moteur order flow v1) |
  |---|---|
  | `prix` | `price_gaps()` vide : aucune barre partielle, aucune qualité cassée, aucun message perdu, aucune interruption, aucune transaction écartée ou sans heure source ; ouverture et clôture connues |
  | `contenu` | `prix`, et `content_gaps()` vide : le côté agresseur est fourni pour tout le volume |
  | `cotations` | `prix`, et au moins une mise à jour de cotation dont la précédente est connue (`ofi_terms > 0`) |
  | `instantanes` | `prix`, et au moins `dom.min_snapshots` instantanés `mbp` dans la barre |
  | `flux_carnet` | `contenu`, et `book_flow_gaps()` vide : carnet reconstruit synchronisé pendant toute la barre, chaque incrément reçu avec un meilleur prix connu, conforme à chaque instantané comparé |

* Une barre qui n'a pas les données d'une variable ne lui donne aucune valeur (NaN). La raison est comptée.
  Une valeur manquante n'est jamais estimée, interpolée ni recollée.
* Paramètres repris du moteur, aucun n'est réglé ici :

  | Paramètre | Clé |
  |---|---|
  | fenêtre des ajouts et retraits | `book_flow.near_best_ticks` |
  | écart maximal d'une suite agressive | `moves.run_gap_ms` |
  | plage de référence de l'épuisement | `moves.range_bars` |
  | médiane de référence | `baseline_bars` |
  | instantanés minimaux | `dom.min_snapshots` |
  | multiple des réactions | `dom.pressure_multiple` |
  | niveaux du carnet | `book_levels`, au plus 10 |

## 2. Les variables

Notations :

* `A`, `V` : volumes acheteur et vendeur agresseurs de la barre ;
* `qb_m`, `qa_m` : quantités affichées au niveau `m` (1 = meilleur prix) ;
* `Pb`, `Pa` : meilleurs prix.

Test :

* `signe` : testée contre le mouvement futur signé ;
* `amplitude` : testée contre la taille du mouvement futur ;
* `-` : décrite seulement.

### 1. Volume acheteur et vendeur, delta

| Variable | Nature | Formule | Test |
|---|---|---|---|
| `achats`, `ventes` | CALCULEE | somme des quantités des transactions par côté agresseur | - |
| `delta` | CALCULEE | `A - V` | - |
| `delta_ratio` | CALCULEE | `(A - V) / (A + V)` | signe |
| `volume_sans_cote_part` | CALCULEE | volume sans côté fourni / volume total | - |

Le côté agresseur est celui que donne la plateforme. Il n'est jamais déduit du prix (pas de règle du tick).
L'API ne dit pas s'il vient de la bourse ou d'un calcul de la plateforme.

### 2. Delta cumulé (CVD)

| Variable | Nature | Formule | Test |
|---|---|---|---|
| `cvd_seance` | CALCULEE | somme des deltas depuis la barre d'ouverture | - |
| `cvd_variation_5min` | CALCULEE | somme des deltas des barres des 5 dernières minutes, toutes présentes et complètes | signe |

Le CVD n'est exact que si aucune barre de la séance ne manque. Il s'arrête à la première lacune et n'est
jamais recollé. Si les premières barres de la séance manquent, il n'est pas défini.

### 3. Order Flow Imbalance (OFI)

Cont, Kukanov et Stoikov (2014). Pour chaque mise à jour de cotation `n` dont la précédente est connue :

`e_n = 1{Pb_n >= Pb_n-1} qb_n - 1{Pb_n <= Pb_n-1} qb_n-1 - 1{Pa_n <= Pa_n-1} qa_n + 1{Pa_n >= Pa_n-1} qa_n-1`

| Variable | Nature | Formule | Test |
|---|---|---|---|
| `ofi` | CALCULEE | `somme des e_n` de la barre (moteur) | - |
| `ofi_norm` | CALCULEE | `ofi` / moyenne de `(qb + qa) / 2` sur les mises à jour de cotation de la barre | signe |

Source : `quote.bid`, `quote.bsz`, `quote.ask`, `quote.asz`. Si la plateforme regroupe plusieurs changements en
un message, les changements intermédiaires manquent.

### 4. OFI multi-niveaux (MLOFI)

Xu, Gould et Howison (2018). Le terme du niveau `m` entre deux instantanés successifs suit les règles de
signe de l'OFI, avec les prix et quantités du niveau `m`. Les paires sont formées sur les instantanés de la
barre. Le dernier instantané de la barre précédente compte quand elle est contiguë.

| Variable | Nature | Formule | Test |
|---|---|---|---|
| `mlofi_1` à `mlofi_10` | APPROXIMATION | somme des termes du niveau `m` sur les paires | - |
| `mlofi_niveaux` | CALCULEE | `M` = plus petit nombre de niveaux présents des deux côtés dans toutes les paires | - |
| `mlofi_somme` | APPROXIMATION | somme des MLOFI 1 à `M` | - |
| `mlofi_norm` | APPROXIMATION | `mlofi_somme` / moyenne sur les instantanés de `somme_m (qb_m + qa_m) / 2` | signe |

C'est une APPROXIMATION parce que la définition porte sur chaque événement du carnet. Ici elle est calculée
sur des instantanés périodiques. Un niveau absent d'un instantané n'est jamais complété : `M` baisse.

### 5. Profondeur du carnet

Moyennes sur les instantanés `mbp` de la barre. Elles portent sur les niveaux **réellement reçus**, au plus 10.

| Variable | Nature | Formule | Test |
|---|---|---|---|
| `profondeur_n1_bid`, `profondeur_n1_ask` | CALCULEE | quantité au meilleur prix | - |
| `profondeur_10_bid`, `profondeur_10_ask` | CALCULEE | somme des quantités des niveaux reçus | - |
| `profondeur_10_totale` | CALCULEE | bid + ask | amplitude |
| `niveaux_recus_min` | BRUTE | plus petit nombre de niveaux reçus d'un côté dans la barre | - |

Liquidité affichée seulement. Ni ordres cachés, ni partie cachée des icebergs, ni liquidité implicite non
affichée. Si moins de 10 niveaux sont transmis, la colonne `niveaux_recus_min` le montre. Aucun niveau
n'est inventé.

### 6. Ajouts, retraits et annulations

Source : incréments `l2` appliqués au carnet reconstruit synchronisé. Seuls les prix à au plus
`book_flow.near_best_ticks` ticks du meilleur prix de leur côté sont comptés (meilleur prix de la dernière
cotation). Notations :

* `ajouts(p)`, `retraits(p)` : hausses et baisses de quantité affichée au prix `p` ;
* `exécuté(p)` : volume vendeur au prix `p` côté bid, ou volume acheteur au prix `p` côté ask (empreinte de
  la barre).

| Variable | Nature | Formule | Test |
|---|---|---|---|
| `ajouts_bid`, `ajouts_ask` | CALCULEE | somme des `ajouts(p)` | - |
| `retraits_bid`, `retraits_ask` | CALCULEE | somme des `retraits(p)` | - |
| `annulations_est_bid`, `annulations_est_ask` | APPROXIMATION | `somme_p max(0, retraits(p) - exécuté(p))` | - |
| `execute_sans_retrait_bid`, `execute_sans_retrait_ask` | APPROXIMATION | `somme_p max(0, exécuté(p) - retraits(p))` | - |
| `flux_net_carnet` | CALCULEE | `((ajouts_bid - retraits_bid) - (ajouts_ask - retraits_ask)) / (ajouts + retraits des deux côtés)` | signe |
| `annulations_desequilibre` | APPROXIMATION | `(annul_ask - annul_bid) / (annul_ask + annul_bid)` | signe |

**Les annulations ne sont pas mesurables directement.** Le carnet est agrégé par prix (MBP), pas ordre par
ordre (MBO). Une baisse de quantité ne dit pas si c'est une annulation ou une exécution. L'estimation retire
le volume exécuté au même prix dans la barre. Les écarts d'horodatage, les icebergs et la liquidité implicite
la faussent. Si le moteur observe un carnet ordre par ordre, son carnet reconstruit est invalidé : le besoin
`flux_carnet` n'est alors jamais rempli.

### 7. Absorption

**L'absorption n'est pas une donnée du flux : c'est une inférence.** Elle n'est définie que si l'état du
carnet en fin de barre est exploitable.

| Variable | Nature | Formule | Test |
|---|---|---|---|
| `absorption_bid` | APPROXIMATION | somme sur les prix bid `p` tenus (meilleur bid de fin de barre `>= p`) de `min(exécuté(p), ajouts(p))` | - |
| `absorption_ask` | APPROXIMATION | idem côté ask, prix tenus (meilleur ask de fin de barre `<= p`) | - |
| `absorption_nette` | APPROXIMATION | `(absorption_bid - absorption_ask) / (A + V)` | signe |
| `au_dela_affiche_bid`, `au_dela_affiche_ask` | CALCULEE | `somme_p max(0, exécuté(p) - plus grande quantité affichée à p pendant la barre)` | - |

Un ajout ne dit pas qui l'a fait : la recharge d'un iceberg et un nouvel ordre se confondent.

### 8. Déséquilibres et concentration du carnet

Moyennes sur les instantanés de la barre.

| Variable | Nature | Formule | Test |
|---|---|---|---|
| `desequilibre_n1` | CALCULEE | `(qb_1 - qa_1) / (qb_1 + qa_1)` | signe |
| `desequilibre_10` | CALCULEE | `(somme qb - somme qa) / (somme qb + somme qa)` sur les niveaux reçus des deux côtés, au plus 10 | signe |
| `concentration_bid`, `concentration_ask` | CALCULEE | indice de Herfindahl `somme (q_m / somme q)^2` | - |
| `concentration_ecart` | CALCULEE | bid - ask | signe |

### 9. Changements de pression

Les deux barres doivent être contiguës et mesurées.

| Variable | Nature | Formule | Test |
|---|---|---|---|
| `variation_desequilibre_10` | CALCULEE | `desequilibre_10(t) - desequilibre_10(t - 1)` | signe |
| `variation_delta_ratio` | CALCULEE | `delta_ratio(t) - delta_ratio(t - 1)` | signe |

### 10. Intensité et vitesse

| Variable | Nature | Formule | Test |
|---|---|---|---|
| `transactions_par_s` | CALCULEE | transactions / durée de la barre | amplitude |
| `volume_par_s` | CALCULEE | volume / durée | - |
| `max_transactions_par_s` | CALCULEE | plus grand nombre de transactions dans une seconde, à l'heure source | - |
| `mises_a_jour_carnet_par_s` | CALCULEE | incréments `l2` reçus / durée | amplitude |
| `trajet_ticks` | CALCULEE | `somme abs(p_i - p_i-1)` entre transactions successives, dans l'ordre de réception | amplitude |
| `efficacite_prix` | CALCULEE | `abs(clôture - ouverture) / trajet_ticks` | - |

Ce sont des nombres de messages reçus. Si la plateforme regroupe des messages, ces nombres baissent sans que
le marché change.

### 11. Épuisement

On note :

* référence : les `moves.range_bars` barres précédentes de la même séance, contiguës et complètes ;
* base : les `baseline_bars` barres précédentes.

| Variable | Nature | Formule | Test |
|---|---|---|---|
| `epuisement_haut` | CALCULEE | sur une barre dont le plus haut dépasse celui de la référence : `A(t) / médiane de A sur la base` | signe |
| `epuisement_bas` | CALCULEE | sur une barre dont le plus bas passe sous celui de la référence : `V(t) / médiane de V sur la base` | signe |

Une valeur inférieure à 1 signifie un nouvel extrême atteint avec moins d'agresseurs que d'habitude. La
variable n'est pas définie hors d'un nouvel extrême : c'est compté comme « non défini », pas comme une
lacune. Elle n'est jamais définie pendant les premières barres de la séance.

### 12. Agressions successives

Une suite est une série de transactions consécutives du même côté connu, au plus `moves.run_gap_ms` entre
deux. Une transaction de l'autre côté, ou sans côté, termine la suite. Les suites s'arrêtent aussi à la fin
de la barre.

| Variable | Nature | Formule | Test |
|---|---|---|---|
| `rafale_max_achat`, `rafale_max_vente` | CALCULEE | plus grand volume d'une suite | - |
| `rafales_multi_prix_achat`, `rafales_multi_prix_vente` | CALCULEE | suites qui touchent au moins 2 prix | - |
| `rafale_desequilibre` | CALCULEE | `(max_achat - max_vente) / (max_achat + max_vente)` | signe |

### 13. Réactions après déséquilibres (étude d'événements)

Pour `X` parmi `delta_ratio`, `ofi_norm` et `desequilibre_10`, un événement est une barre où :

`abs(X) >= dom.pressure_multiple x médiane de abs(X)`

La médiane est prise sur les `baseline_bars` barres mesurées précédentes de la même séance. Aucune barre
postérieure n'est lue. Réaction : `signe(X) x mouvement futur`. Elle est positive quand le prix suit le
déséquilibre.

### 14. Divergences delta, prix et profondeur (étude d'événements)

| Variable | Nature | Formule |
|---|---|---|
| `divergence_delta_prix` | CALCULEE | `signe(delta)` quand `delta` et `clôture - ouverture` sont non nuls et de signes opposés, sinon 0 |
| `divergence_profondeur_prix` | CALCULEE | `signe(variation_desequilibre_10)` dans le même cas, sinon 0 |

Réaction : `signe x mouvement futur`. Elle est positive quand le prix rattrape le delta ou la profondeur. Il
n'y a pas de seuil : une divergence minime compte autant qu'une grande.

## 3. Statistiques

* **Grille** : une par symbole, séances x barres depuis l'ouverture. La longueur est celle de la plus longue
  séance lue, pour que les séances écourtées tiennent dans la grille. NaN où rien n'est mesuré.
* **Mouvement futur** à l'horizon `h` (barres) : `clôture[t + h] - clôture[t]` en ticks. Il reste dans la
  même séance. Les deux clôtures doivent venir de barres dont toutes les transactions sont là. Il n'y a ni
  coûts ni glissement : c'est un mouvement, pas un résultat de trade. Horizons par défaut : barre suivante,
  5 min, 15 min et 1 h.
* **Description** de chaque variable :
  * barres mesurées et séances ;
  * moyenne et écart-type ;
  * quantiles 5, 25, 50, 75 et 95 % ;
  * part de zéros ;
  * autocorrélation d'une barre à la suivante dans chaque séance ;
  * raisons des valeurs manquantes.
* **Lien avec le futur** (variables `signe` et `amplitude`) :
  * statistique : corrélation de Pearson entre les rangs moyens de la variable et les rangs moyens du
    mouvement futur, ou de sa taille pour `amplitude` ;
  * rangs : calculés sur toutes les valeurs mesurées, puis la corrélation est prise sur les paires où les
    deux existent ;
  * le placebo utilise la même statistique, donc sa p-value reste exacte pour son hypothèse nulle.
* **Contrôle de mesure** (pas une hypothèse) : corrélation de rangs de chaque variable `signe` avec le
  mouvement de sa propre barre. Il montre à quel point la variable est déjà le prix.
* **Intervalle à 95 %** : bootstrap par blocs de séances entières, avec remise. Les sommes suffisantes de
  chaque séance sont rééchantillonnées, puis la statistique est recalculée.
  * Il faut au moins deux séances qui portent le test : des paires pour une corrélation, des événements
    pour une étude d'événements. Avec une seule, chaque rééchantillonnage redonne la même séance ;
    l'intervalle n'existe pas et s'affiche « - », jamais comme un point [x ; x] qui aurait l'air certain.
  * Les tirages du bootstrap sont faits dans tous les cas : ceux du placebo qui suivent, donc les p, ne
    changent pas.
* **Placebo** :
  * chaque tirage décale la variable circulairement à l'intérieur de chaque séance ;
  * le décalage est pris au hasard entre `h + 1` et `n - h - 1` barres ;
  * le tirage garde les valeurs, l'autocorrélation et le regroupement, et rompt le lien avec le futur ;
  * `p = (1 + tirages tels que abs(statistique placebo) >= abs(statistique observée)) / (1 + tirages)`.

  Le test est bilatéral. Défaut : 5 000 tirages, donc la plus petite p possible est 1/5001.
* **Tests multiples** : correction de Benjamini-Hochberg sur **tous** les tests du rapport (liens et
  événements, tous symboles et horizons). Un lien n'est « à confirmer » que si `q <= 0,05`.
* **Contrôles (phase 3)** : chaque lien avec le futur est testé deux fois de plus, avec la même
  statistique, le même bootstrap et le même placebo.
  * **Heure** : `x'(s, i) = x(s, i) - moyenne de x sur les barres i - w .. i + w des AUTRES séances`, avec
    `w = 2` barres pour des barres d'une minute (`max(1, 120 / durée de la barre)`). Même chose pour la
    cible. Les deux sont en rangs avant le retrait. La séance elle-même n'est jamais lue pour son propre
    profil. Une forme commune de la journée ne peut plus faire le lien à elle seule.
  * **Heure + barre** : `x''` et `y''` sont les résidus de la droite des moindres carrés de `x'` et `y'` sur
    le contrôle `c'`. `c` est le mouvement de la barre (`clôture - ouverture`) pour une cible signée, et
    son trajet en ticks (`trajet_ticks`) pour une amplitude ; il est en rangs et sans la forme de la
    journée. La corrélation de `x''` et `y''` est une corrélation partielle sur les rangs. Pour
    `trajet_ticks` lui-même, ce contrôle est sans objet.
  * Chaque contrôle a son générateur, graine `(graine, numéro du test, 1)` pour l'heure et `(graine,
    numéro du test, 2)` pour heure + barre. Les tests sans contrôle gardent leurs tirages : leurs p ne
    changent pas.
  * Chaque contrôle est corrigé à part (Benjamini-Hochberg sur ses propres tests) : ce sont les mêmes
    hypothèses, testées à nouveau, pas de nouvelles hypothèses.
  * **Lecture** d'un lien :

    | Sans contrôle | Heure | Heure + barre | Lecture |
    |---|---|---|---|
    | q <= 0,05 | q > 0,05 | q > 0,05 ou sans objet | disparaît une fois l'heure retirée : forme commune de la journée probable |
    | q <= 0,05 | q > 0,05 | q <= 0,05 | l'heure seule ne tranche pas ; tient une fois l'heure et la barre retirées : à confirmer |
    | q <= 0,05 | q <= 0,05 | q <= 0,05 | tient aux deux contrôles |
    | q <= 0,05 | q <= 0,05 | q > 0,05 | tient à l'heure ; rien de plus que l'activité de prix de sa barre |
    | q <= 0,05 | q <= 0,05 | sans objet | tient à l'heure (la variable est le contrôle de la barre) |
    | q > 0,05 | q <= 0,05 | - | n'apparaît qu'une fois l'heure retirée : à confirmer |
    | q > 0,05 | q > 0,05 | q <= 0,05 | n'apparaît qu'avec le contrôle de la barre : à confirmer |

    Le contrôle heure + barre retire aussi l'heure : il peut tenir quand le contrôle de l'heure seul ne
    tranche pas. C'est le cas d'une variable lente (la profondeur, par exemple) : le placebo décale alors
    deux séries lisses, et produit de fortes corrélations par hasard, que retirer l'activité de la barre
    réduit. Quand le lien qui tient au contrôle heure + barre a le signe opposé au lien sans contrôle, la
    lecture ajoute « sens inversé par rapport au lien sans contrôle ».

* **Puissance**, pour un test bilatéral à 5 % et une puissance de 80 %, avec `Z = 1,96 + 0,84` :

  | Cas | Plus petit effet détectable | Séances nécessaires si l'effet observé était réel |
  |---|---|---|
  | Lien | `tanh(Z / racine(n_ind - 3))`, avec `n_ind = paires / h` fenêtres indépendantes | `plafond(((Z / atanh(abs(rho)))^2 + 3) x h / (paires par séance))` |
  | Événement | `Z x écart-type des réactions / racine(événements indépendants)` | `plafond((Z x écart-type / abs(moyenne))^2 / (événements indépendants par séance))` |

* **Événements indépendants** : dans chaque séance, un événement n'est gardé que s'il commence après la
  fenêtre du précédent gardé.
* **Reproductibilité** : chaque test a son générateur, graine `(graine, numéro du test)`. Mêmes archives et
  même commande donnent le même rapport au dernier chiffre.
* **Verdict par dimension** :

  | Verdict | Condition |
  |---|---|
  | `INÉVALUABLE` | aucune barre mesurée |
  | `NON TESTÉE` | descriptive, ou trop peu de données |
  | `AUCUN LIEN après correction` | aucun `q <= 0,05` |
  | `LIEN DE SENS À CONFIRMER` | un lien `signe` ou un événement avec `q <= 0,05` |
  | `LIEN D'AMPLITUDE À CONFIRMER` | seulement des liens `amplitude` avec `q <= 0,05` |

  Aucun verdict n'est une validation.

## 4. Sorties

`reports/recherche/<AAAA-MM-JJ_HHMMSS>/` sur le PC, exclu de Git :

* `2_dimensions_orderflow.md` : synthèse par dimension (avec, pour les liens retenus, combien tiennent aux
  contrôles), puis une section par dimension avec formules, sources, besoins, distributions, liens,
  événements et limites ; contrôle de l'heure et de la barre ; tests multiples ; limites générales ;
* `2_dimensions_par_barre.csv` : une ligne par barre, toutes les variables (vide : non mesurée), à 12
  chiffres significatifs ; c'est le fichier que relit `--barres` ;
* `2_variables.csv` : registre et distribution de chaque variable ;
* `2_liens_futurs.csv` : chaque test de lien, avec :
  * paires, séances et fenêtres indépendantes ;
  * rho et son intervalle ;
  * p et q ;
  * plus petit effet détectable ;
  * séances nécessaires ;
  * rho, intervalle, p et q de chaque contrôle (`_heure`, `_heure_barre`), le contrôle de la barre
    employé, et la lecture ;
* `2_evenements.csv` : chaque étude d'événements, avec :
  * événements bruts et indépendants, séances ;
  * moyenne, médiane, part positive, écart-type ;
  * intervalle, p et q ;
  * puissance ;
* `2_controle_mesure.csv` : corrélations avec le mouvement de la même barre ;
* `provenance.json` : commande, formule, jours, symboles, segments, lignes, barres, durée des barres,
  empreinte SHA-256 du fichier par barre, tirages, graine, empreinte des moteurs, paramètres, date,
  version du code ; avec `--barres`, le dossier repris et sa propre provenance (commande, date,
  empreintes, version du code).

## 5. Limites

* Mouvements sans coûts : une corrélation n'est pas un gain. Les études d'événements avec coûts, MFE et MAE
  sont la phase 3.
* Les horizons se recouvrent d'une barre à la suivante. Les fenêtres indépendantes, `paires / h`, mesurent
  l'information réelle.
* Avec peu de séances, l'intervalle bootstrap est grossier et plutôt trop étroit : il ne voit que les
  séances lues. Toutes les séances peuvent aussi appartenir au même régime. Un lien peut n'être qu'un
  effet de la période ; les régimes sont la phase 5.
* Un lien d'amplitude prévoit la volatilité, pas la direction. Le placebo garde les valeurs mais pas leur
  heure : la saisonnalité intrajournalière commune ou le regroupement de la volatilité suffisent à le
  produire. Le contrôle de l'heure retire la première ; le contrôle de la barre retire la part du
  regroupement qui passe par l'activité de la barre elle-même.
* Le profil de l'heure vient des autres séances, passées ET futures. C'est un contrôle descriptif, pas une
  règle utilisable telle quelle : une règle ne pourrait lire que les séances passées. Avec peu de séances
  il est bruité, et il peut retirer un effet réel qui serait lui-même lié à l'heure.
* Le contrôle de la barre est une droite sur les rangs, estimée une fois sur toutes les séances : son
  incertitude n'entre pas dans l'intervalle, et une dépendance au prix d'une autre forme peut subsister.
* Un lien de sens d'une variable très liée au mouvement de sa propre barre peut venir de la seule
  autocorrélation du prix. L'apport du flux au-delà du prix seul se mesure en phase 4 (ES seul contre ES +
  order flow).
* « Séances nécessaires » suppose que l'effet observé est réel. Un effet choisi parmi beaucoup de tests est
  le plus souvent surestimé, donc ce nombre est optimiste.
* Les nombres par seconde et les termes de l'OFI dépendent de ce que la plateforme transmet et de la façon
  dont elle regroupe les messages. La cadence réelle est dans le rapport 1 (audit des données).
