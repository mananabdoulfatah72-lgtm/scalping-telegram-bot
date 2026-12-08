# Correspondance inter-marchés v1 (`cross_market_v1`), chapitre 4.7

Code : `src/fluxes/cross_market/engine.py` (règles, pur : aucune horloge lue), `src/fluxes/cross_market/render.py`
(enregistrements et lignes), `src/fluxes/validation/cross_market_checks.py` (contrôles),
`src/fluxes/runtime/validation_runs.py` (lecture des archives). Paramètres : `config/cross_market.yaml` (statut
`PROVISIONAL`). Tests : `tests/unit/test_cross_market.py` (données SYNTHETIC_TEST uniquement).

**NON VALIDÉ STATISTIQUEMENT.** Le moteur mesure une relation de prix. Il ne prédit rien et ne produit aucun
signal.

## 1. Ce que fait le moteur

- Il relie les sous-jacents FederGEX (SPX, SPY) à chaque contrat ES ou MES suivi par des **paires mesurées**,
  jamais par un écart supposé constant.
- Il porte un prix du fournisseur (spot, zéro gamma, niveaux gamma majeurs) sur la grille de cotation du contrat,
  avec une zone et une incertitude. Il ne copie **jamais** un strike SPX comme prix ES ou MES.
- Il refuse la correspondance (`REJETE`) quand l'incertitude dépasse la moitié de l'écart entre les strikes
  autour du niveau : la zone pourrait alors appartenir au strike voisin.
- Il mesure le basis ES − SPX minute par minute, la relation SPY / SPX, le décalage entre l'heure du spot
  FederGEX et l'heure de la bourse, et la couverture réelle de ses zones.
- Il ajoute 4 conditions à chaque barre du rejeu commun (`fluxes orderflow rejouer --resultats`, §6).

**En rejeu seulement.** En séance, FederGEX et la passerelle Quantower tournent dans deux processus séparés
(`fluxes seance`). Le moteur relit leurs archives ensemble, après coup, dans l'ordre où chaque information était
connue.

## 2. Données utilisées

| Donnée | Champ ou origine | Heure |
|---|---|---|
| spot S | `spot` → `underlying.spot` (SPX : points d'indice ; SPY : dollars) | `timestamp` de la réponse : heure du snapshot chez le fournisseur (`header.ts_source_ns`) |
| niveaux | `zeroGamma`, `majorPosVol`, `majorNegVol` (même unité que le spot) | même réponse |
| strikes | `strikes[].spx` (nom du champ sur les 6 canaux) | même réponse |
| fraîcheur | moniteur FederGEX : `FRAIS`, `INCHANGE`, `FIGE`, `PERIME`, `HORS_SEANCE`, `A_CONFIRMER`, `INVALIDE` | réception (heure du PC) |
| prix ES | transactions de la passerelle : prix et heure source de la bourse | heure source |
| complétude ES | barres : partielle, qualité dégradée, messages perdus, interruption, transactions écartées ou sans heure source (`FlowBar.price_gaps`) | période de la barre |

Hypothèse que FederGEX ne documente pas : le spot d'une réponse est celui de l'heure `timestamp`. Le diagnostic
du décalage (§8) mesure si elle tient sur vos données.

## 3. Paires

Une paire associe une réponse nouvelle d'un canal et le prix d'un symbole ES ou MES.

- **Réponse** : seulement `FRAIS` (son contenu a changé). Une réponse `INCHANGE` répète un spot ancien sous une
  heure nouvelle : elle ne fait aucune paire (elle reste utilisable pour le contexte, §6). L'heure du snapshot T
  doit être dans la séance régulière (09:30-16:00 New York, jours ouvrés ; les jours fériés ne sont pas connus) ;
  le spot doit exister et être positif.
- **Prix** : la dernière transaction du symbole dont l'heure source est au plus T − d, avec d = `lag_seconds`
  (0 s par défaut).
- **Écartée**, avec sa raison, quand :
  - aucune transaction n'est arrivée avant l'heure visée ;
  - la dernière transaction a plus de `es_max_age_seconds` (1 s) à l'heure visée ;
  - l'heure visée ou la transaction tombe dans une barre incomplète (des transactions peuvent y manquer) ;
  - le symbole n'a encore aucune barre close (grille inconnue).
- **Quand** : à la clôture de la première barre qui finit au moins 3 s après T (le plus grand décalage négatif
  essayé, §8). Tout ce que la paire utilise était donc reçu à ce moment.
- **Rapport** R = ES / S (sans unité) et **basis** B = ES − S (points ES), par canal et par symbole.

Le rapport est multiplicatif parce que le contrat est l'indice porté jusqu'à l'échéance : le portage est
proportionnel au niveau de l'indice. Le prix est celui de la transaction, pas le milieu du carnet : il peut
s'écarter d'un demi-tick (rebond entre acheteur et vendeur).

## 4. Fenêtre et intervalle

- **Fenêtre** : les paires dont l'heure de snapshot est dans [t − W, t), W = `window_minutes` (5 min).
- n paires. On écarte k = ⌊q·n⌋ paires à chaque bout, avec q = `quantile` (0,1). Il faut n ≥ ⌈1/q⌉ (10) ;
  sinon la correspondance est `NON_MESURE`.
- Rapports triés r(1) ≤ … ≤ r(n) :
  - **bas** r(k+1) ;
  - **haut** r(n−k) ;
  - **médian** : médiane des n.

  Le basis de la fenêtre est la médiane des n basis.
- **Couverture nominale** (n − 2k − 1) / (n + 1) : la probabilité qu'une **nouvelle** paire tombe dans [bas,
  haut] si les paires étaient interchangeables. Ce n'est pas le cas quand le basis dérive. C'est pourquoi la
  couverture réelle est mesurée (§8).

## 5. Correspondance d'un niveau L

| Grandeur | Formule |
|---|---|
| zone ES (ticks) | [⌊L·bas / tick⌋, ⌈L·haut / tick⌉] : élargie vers l'extérieur sur la grille du symbole (0,25 point pour ES et MES) |
| centre | arrondi de L·médian / tick : jamais L lui-même |
| incertitude u | L·(haut − bas) / 2, en points ES |
| limite | écart des strikes autour de L × médian / 2, en points ES |

L'écart des strikes est celui entre les deux strikes qui encadrent L. Quand L est sur un strike, on prend le plus
petit écart à côté de lui.

| Statut | Quand |
|---|---|
| `OK` | u ≤ limite |
| `REJETE` | u > limite : la zone pourrait appartenir au strike voisin |
| `NON_MESURE` | fenêtre insuffisante, valeur absente, ou L hors des strikes fournis (aucune grille autour de lui) |

## 6. Conditions de chaque barre (rejeu commun)

| Condition | Valeurs |
|---|---|
| `intermarche_correspondance` | `OK`, `REJETE`, `NON_MESURE` : statut du spot du canal de contexte (`context_channel`, SPX) |
| `intermarche_es_zero_gamma`, `intermarche_es_majeur_positif`, `intermarche_es_majeur_negatif` | `AU_DESSUS`, `DANS_LA_ZONE`, `AU_DESSOUS` : clôture de la barre face à la zone ES du niveau ; `INDETERMINE` si ce niveau n'est pas `OK` |

Les conditions ne sont données que si deux règles sont remplies :
- la **dernière** réponse du canal de contexte est utilisable (`FRAIS` ou `INCHANGE`) et a été reçue au plus 30 s
  (âge maximal du moniteur) avant la fin de la barre ;
- la barre est dans la séance régulière.

Sinon : `NON_MESURE`, puis `INDETERMINE` pour les trois positions. Une réponse `PERIME`, `FIGE` ou `INVALIDE`
efface donc le contexte jusqu'à la prochaine réponse utilisable. La fenêtre est celle des paires déjà formées à
la fin de la barre.

Ces conditions découpent les résultats futurs du rejeu comme les autres
(`reports/resultats/regimes_rejeu_<…>.csv`). Ce ne sont pas des signaux. Aucune confluence n'est jugée ici : la
comparaison se fait hors échantillon, contre chaque composant seul et contre la référence (chapitre 6).

## 7. Minutes et journées

**Minute.** Pour chaque minute de la séance, à partir de la première paire, la minute donne :
- le nombre de paires de la minute et leur basis médian ;
- la fenêtre qui se termine à la fin de la minute ;
- la correspondance du spot et des niveaux de la **dernière** réponse de cette fenêtre ;
- la référence de cette réponse dans l'archive brute (`reponse_brute`).

**Clôture.**
- Une minute est close 34 s après sa fin : 30 s d'âge maximal d'une réponse, plus 3 s de prix ES après un
  snapshot, plus 1 s pour l'écart des horloges.
- La journée est close 34 s après 16:00 New York. À la fin du flux, elle est close jusqu'à la dernière barre ES
  reçue.

**Journée.** Elle donne :
- les paires, et les réponses écartées par raison ;
- l'âge des transactions ES utilisées ;
- le basis : premier, dernier, plus bas et plus haut ;
- le rapport ;
- les statuts des minutes, l'incertitude et la limite ;
- la couverture un pas en avant, l'erreur du centre et la dispersion par décalage (§8).

Un changement de contrat (par exemple ESZ6 puis ESH7) commence une nouvelle série : chaque symbole a la sienne.

## 8. Diagnostics : rapportés, jamais appliqués

- **Décalage.** Pour chaque décalage essayé (`lag_candidates_seconds`, de −3 à +3 s), on calcule le basis de
  chaque paire à ce décalage. On en tire la médiane de |Δ basis| entre paires successives, à au plus 30 s
  d'écart. Le décalage le moins dispersé aligne le mieux l'heure du spot FederGEX sur l'heure de la bourse.
  FLUXES ne l'applique jamais. Reportez-le dans `config/cross_market.yaml` seulement s'il se répète de séance
  en séance.
- **Couverture un pas en avant.** Chaque nouvelle paire est comparée à la zone du spot donnée par la fenêtre qui
  la **précède**, jamais par une fenêtre qui la contient. Le résultat est comparé à la couverture nominale
  moyenne :
  - nettement en dessous, la zone est trop étroite (le basis bouge plus vite que la fenêtre ne le suit) ;
  - au-dessus, elle est plus large que nécessaire (l'élargissement à la grille des ticks y contribue).
- **Erreur du centre.** |prix ES − centre| en ticks, pour la même zone.
- **SPY / SPX.**
  - Chaque snapshot SPY nouveau est apparié au snapshot SPX nouveau le plus proche en heure du fournisseur, s'il
    est à moins de `spy_spx_max_gap_seconds` (1 s).
  - On mesure le rapport SPY / SPX, sa dispersion entre paires successives, et l'écart entre les deux heures.
  - La mesure ne couvre que la période où les deux canaux répondent et, dans le rejeu commun, celle des barres ES.

## 9. Validation sur vos enregistrements (`fluxes valider intermarche`)

Commande : `fluxes valider intermarche [--jour AAAA-MM-JJ] [--symboles ESZ6] [--barre 60] [--sans-fichier]`

Elle relit l'enregistrement ES scellé de la passerelle et les réponses FederGEX archivées des mêmes jours. Chaque
information est relue dans l'ordre où elle était connue : les réponses reçues avant la fin d'une barre passent
avant elle. La commande est en **lecture seule** : elle ne stocke aucun profil ni résumé de journée.

| Thème | Contrôle | Ce qu'il mesure |
|---|---|---|
| synchronisation | `reponses` | réponses nouvelles de la séance avec un spot ; réponses sans aucune paire, par raison |
| synchronisation | `paires` | paires formées sur les réponses offertes à ce symbole ; écartées par raison |
| synchronisation | `age_es` | âge de la transaction ES à l'heure visée (ms) |
| synchronisation | `decalage` | décalage le moins dispersé, et dispersion au décalage configuré |
| relation | `basis` | basis par minute : premier, dernier, plus bas, plus haut |
| relation | `rapport` | rapport ES / canal de chaque paire |
| correspondance | `minutes` | minutes `OK`, `REJETE`, `NON_MESURE`, avec les raisons les plus fréquentes |
| correspondance | `incertitude` | incertitude du spot et limite, minute par minute |
| qualité | `couverture_un_pas` | part des nouvelles paires dans la zone de la fenêtre précédente, et part attendue |
| qualité | `erreur_centre` | écart au centre, en ticks |
| SPY/SPX | `paires`, `rapport`, `ecart` | appariement direct des deux canaux (§8) |

Tous les contrôles sont des mesures (`INFO`), ou `NON_MESURABLE` quand il n'y a rien à mesurer. Ils disent si la
correspondance est utilisable sur vos données, jamais si un niveau prédit quoi que ce soit.

Fichiers, dans `reports/validation/` (ignoré par Git ; usage personnel, à ne pas publier) :
- `intermarche_<jour|tout>.txt` : le rapport, chaque contrôle expliqué ;
- `_controles.csv` : les contrôles ;
- `_minutes.csv` : une ligne par minute (basis, rapport, zone ES du spot, incertitude, limite, statut, raison) ;
- `_decalages.csv` : une ligne par séance et par décalage essayé.

Dans le rejeu commun, le détail par minute et par journée va dans
`reports/intermarche/intermarche_rejeu_es_<…>.jsonl`.

## 10. Paramètres (`config/cross_market.yaml`, `PROVISIONAL`)

| Paramètre | Valeur de départ | Rôle |
|---|---|---|
| `context_channel` | SPX | canal dont les niveaux donnent les conditions de chaque barre |
| `lag_seconds` | 0 | prix ES pris à T − décalage ; doit figurer parmi les décalages essayés |
| `es_max_age_seconds` | 1,0 | âge maximal de la transaction ES à l'heure visée |
| `window_minutes` | 5 | fenêtre glissante des paires |
| `quantile` | 0,1 | part écartée à chaque bout : on garde les 80 % centraux, avec au moins 10 paires |
| `lag_candidates_seconds` | −3 à +3 | décalages du diagnostic (§8), en ordre croissant |
| `spy_spx_max_gap_seconds` | 1,0 | écart maximal entre un snapshot SPY et un snapshot SPX appariés |

Ce sont des valeurs de départ. Aucune n'est validée statistiquement. Aucune ne doit être ajustée après avoir
regardé des résultats futurs.

## 11. Limites

- L'heure du spot est supposée être `timestamp` (non documenté par FederGEX) : voir le diagnostic du décalage.
- Le prix ES est celui de la transaction, pas le milieu du carnet (± ½ tick).
- Le moteur fonctionne en rejeu seulement, pas en direct (deux processus séparés en séance).
- Les jours fériés ne sont pas connus : une journée sans séance donne simplement des réponses `HORS_SEANCE`.
- La relation SPY / SPX ne couvre que la période où les deux canaux répondent (dans le rejeu commun, celle des
  barres ES).
- MES utilise la même grille que ES (0,25 point) mais a sa propre série de paires.
- Il n'y a pas de série continue à travers un roulement de contrat.
- La couverture nominale suppose des paires interchangeables, ce qu'elles ne sont pas quand le basis dérive.
- L'exigence de rejeter les scénarios qui dépendent d'une correspondance trop incertaine n'est que préparée. Le
  contexte passe à `INDETERMINE` dès que la correspondance n'est pas `OK`. Les scénarios eux-mêmes (chapitre 5)
  restent à construire.
