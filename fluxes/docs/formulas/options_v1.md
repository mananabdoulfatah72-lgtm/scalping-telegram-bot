# Moteurs options v1 (4.1 Options Intelligence, 4.2 Gamma Dynamics, 4.3 Greeks Intelligence) : méthode, formules, unités, limites

**Statut : NON VALIDÉ STATISTIQUEMENT.** Les paramètres de `config/options.yaml` sont des valeurs de
départ ; ils se calibrent sur des rejeux réels, jamais sur un réglage visuel. Chaque événement porte la
mention « NON VALIDÉ STATISTIQUEMENT ».

- Code : `src/fluxes/options/` (identifiant de formule `options_v1`, cité par chaque fait calculé) :
  `series.py` (valeurs par minute, rangs, profils de journée), `inputs.py` (lecture des métriques,
  confirmation d'un changement), `events.py`, `intelligence.py` (4.1), `engine.py` (les trois moteurs
  d'un canal, minute par minute), `render.py`, `store.py` ; `src/fluxes/gamma/engine.py` (4.2) ;
  `src/fluxes/greeks/engine.py` (4.3).
- Entrées : les réponses FederGEX normalisées (correspondance versionnée
  `config/mappings/federgex_snapshot_v1.yaml`) et leur verdict de fraîcheur
  (`src/fluxes/normalization/federgex_monitor.py`). Aucun autre champ n'est lu, aucun n'est deviné.
- Sorties : lignes `OPTIONS`, `GAMMA`, `GREEKS` à l'écran pendant `fluxes federgex suivre` (donc
  pendant `fluxes seance`) et `fluxes federgex rejouer` ; fichiers JSON-lines dans
  `reports/options/` (§10) ; section « Moteurs options v1 » du bilan ; profils de journée dans
  `data/analytics/live/options/jours/` ; contexte des observations ES d'un rejeu avec `--resultats`
  (§11).
- Isolation : une erreur interne arrête ces moteurs seuls, une fois, en le disant ; la collecte,
  l'archive brute, les barres et les autres analyses continuent.
- Aucune de ces mesures ne déclenche quoi que ce soit : FLUXES ne passe, ne modifie ni n'annule
  aucun ordre.
- Ces sorties décrivent vos données FederGEX : usage personnel, ne pas les publier ni les
  redistribuer, même retraitées.

## 1. Correspondance avec le cahier des charges

| Élément du cahier | Où | Section |
|---|---|---|
| **4.1** GEX Volume net, GEX OI net | mesures `gex_vol_net`, `gex_oi_net` ; événements SIGNE_GEX_VOL_*, SIGNE_GEX_OI_*, VARIATION_GEX_VOL_*, VARIATION_GEX_OI_* | 4, 8 |
| Concentrations Gamma par strike | mesures `concentration_vol`, `concentration_oi` et leurs strikes (4.2) | 5 |
| Zero Gamma | mesure `zero_gamma` ; événements CROISEMENT_ZERO_GAMMA, VARIATION_ZERO_GAMMA_* | 4, 8 |
| Niveaux Gamma positifs et négatifs majeurs | mesures `major_pos`, `major_neg` ; événements CROISEMENT_MAJEUR_*, NIVEAU_DEPLACE_MAJEUR_* | 4, 8 |
| Variations d'exposition Gamma | variations sur 5 et 15 min et depuis l'ouverture ; variations par strike (4.2) | 5, 7 |
| Dynamique Flow, dynamique Build | impulsions, Build net, parts d'ajouts (4.2) | 5 |
| DEX, Vanna et Charm disponibles ; volatilité implicite | mesures du 4.3 | 6 |
| Fraîcheur des données options | verdicts du moniteur ; aucune minute calculée sur une réponse périmée ; contexte PERIME | 2, 3, 11 |
| Contexte d'exposition statique | état de chaque minute (positions du spot, signes) ; contexte des observations ES | 3, 11 |
| Variations intraday ; significatives ; non significatives | horizons 5 et 15 min et `seance` ; étiquettes SIGNIFICATIVE, NON_SIGNIFICATIVE, INDETERMINE | 7 |
| Étudier la relation avec le comportement ultérieur du prix ES | contexte options de chaque observation ES et événements options devenus observations (`--resultats`) ; l'étude elle-même est la phase 6 | 11 |
| Ne jamais supposer une relation universelle entre le signe du GEX et la direction du marché | un signe n'a jamais de `sens` ; texte explicite ; résultats découpés par signe, jamais lus comme une règle | 8, 11 |
| **4.2** Concentrations Gamma | `concentration_vol`, `concentration_oi` | 5 |
| Variations par strike | `strike_move_vol`, `strike_move_oi` ; INHABITUEL_STRIKE_VOL_HAUT, INHABITUEL_STRIKE_OI_HAUT | 5, 8 |
| Pulsations Flow | PULSATION_FLOW_AJOUT, _RETRAIT, _NON_CLASSEE ; `flow_pulses` | 5, 8 |
| Accumulation Build | `build_net` ; VARIATION_BUILD_* ; PULSATION_BUILD_* | 5, 8 |
| Classifications Add/Remove | `flow_add_share`, `build_add_share` ; INHABITUEL_AJOUTS_FLOW_*, INHABITUEL_AJOUTS_BUILD_* | 5, 8 |
| Changements autour des strikes importants | `gamma_near_zero`, `gamma_near_major_pos`, `gamma_near_major_neg` ; VARIATION_PRES_* | 5, 8 |
| Différences entre GEX Volume et GEX OI | `vol_oi_gap` (profils normalisés) ; INHABITUEL_ECART_VOL_OI_HAUT | 5, 8 |
| Évolution de la relation entre spot et niveaux Gamma | `spot_zero_gap`, `spot_major_pos_gap`, `spot_major_neg_gap` ; VARIATION_SPOT_ZERO_GAMMA_* | 5, 8 |
| Suivre ces caractéristiques dans le temps | une valeur par minute de séance, état de chaque minute, profil de chaque journée | 3, 9, 10 |
| Changements significatifs selon des critères explicites et testables ; pas de seuils arbitraires | rang parmi les mêmes heures des séances précédentes, aucun seuil absolu ; tests synthétiques | 7, 12 |
| **4.3** Delta, Vanna, Charm Exposure | `dex_*`, `vanna_*`, `charm_*` ; SIGNE_DEX_*, EXTREME_DEPLACE_* | 6, 8 |
| Volatilité implicite | `iv_call_atm`, `iv_put_atm`, `iv_put_call_atm`, `iv_strikes` | 6 |
| Variations de ces métriques | VARIATION_DEX_*, VARIATION_VANNA_*, VARIATION_CHARM_*, VARIATION_IV_* | 7, 8 |
| Relations avec le prix et les régimes de volatilité | écarts spot - strikes des extrêmes ; contexte options et régimes de volatilité réunis dans le contexte de chaque observation ES | 6, 11 |
| Documenter les unités et formules exactes | ce document (§2 à §6) ; formules du fournisseur non divulguées (§13) | 2-6 |
| Ne pas supposer que toutes les métriques sont actualisées à la même fréquence | âge de chaque bloc Greek à la réception ; intervalle entre deux mises à jour de chaque famille | 6, 9 |

## 2. Entrées, unités et fraîcheur

Seules les métriques canoniques de la correspondance sont lues :

| Groupe | Métriques | Unité |
|---|---|---|
| général | `underlying.spot`, `gamma.zero_gamma`, `gamma.major_positive_vol`, `gamma.major_negative_vol` | échelle de prix du canal : points d'indice (SPX), dollars (SPY) |
| général | `gamma.net_gex_vol`, `gamma.net_gex_oi` | échelle propre au fournisseur (PROVIDER_DEFINED), jamais convertie en dollars |
| strikes | `gamma_vol`, `gamma_oi` par strike | échelle du fournisseur |
| Flow, Build | par niveau : `net`, `add_count`, `remove_count`, `last_pulse_amount`, `last_pulse_time`, `last_pulse_is_add` | échelle du fournisseur ; heure en ns UTC ; comptes |
| Greeks (SPX, SPY) | par bloc `delta`, `vanna`, `charm` : `net`, `positive`, `negative`, `max_positive.strike/.value`, `max_negative.strike/.value` ; par strike : `call_iv`, `put_iv` | échelle du fournisseur ; strikes dans l'échelle du canal ; IV : unité, échéance et méthode non précisées |

Règles :

- Une métrique UNAVAILABLE ou INVALID ne donne aucune valeur, avec sa raison. Les sentinelles 0
  (`lastPulseTime`, `callIv`, `putIv`) sont déjà UNAVAILABLE à la normalisation : jamais une
  impulsion en 1970, jamais une volatilité de 0 %.
- Le niveau au prix 0 des trackers (vu dans chaque Flow, sens non documenté) n'est jamais utilisé.
- Seule une réponse au verdict FRAIS ou INCHANGE, reçue pendant la séance régulière (09:30-16:00 New
  York), est donnée aux moteurs. FIGE, PERIME, HORS_SEANCE, A_CONFIRMER et INVALIDE sont écartées et
  comptées. Une réponse reçue avant une réponse déjà lue (heure du PC reculée) aussi.
- Les heures sont les heures de réception (horloge du PC) et les heures du fournisseur. Les moteurs ne
  lisent jamais l'horloge : le direct et le rejeu de l'archive donnent les mêmes résultats.
- Trou : plus de `freshness.max_snapshot_age_seconds` (30 s, `config/sources/federgex.yaml`) entre
  deux réponses utilisables de la séance. Ce qui était en cours de confirmation est oublié (§8) ; ce
  qui a changé pendant le trou n'a pas été observé.

## 3. Valeur de chaque minute

Chaque mesure a **une valeur par minute de la séance régulière** (390 minutes, 09:30-16:00 New
York), celle de la **dernière réponse utilisable reçue avant la fin de la minute**, si elle n'a pas
plus de 30 s à cette fin. Sinon la minute n'a pas de valeur, avec sa raison (« dernière réponse
utilisable reçue 70 s avant la fin de la minute (âge maximal 30 s) », « aucune réponse utilisable
reçue dans cette séance »).

- Une minute se ferme quand sa fin est passée : à la réponse suivante, ou à la fin d'une barre ES dans
  le rejeu commun (§11). Rien de ce qui est reçu après sa fin n'entre dans son calcul.
- Les minutes d'une séance avant sa première réponse ne sont jamais fermées : le canal n'était pas
  suivi.
- À 16:00 New York la séance se ferme ; à la fin du flux, la séance en cours est enregistrée jusqu'à
  sa dernière minute fermée (la minute en cours ne l'est pas).

## 4. Mesures de 4.1 Options Intelligence

| Mesure | Définition | Unité | Rang | Code |
|---|---|---|---|---|
| `gex_vol_net` | `gamma.net_gex_vol`, tel que fourni | fournisseur | variation | GEX_VOL |
| `gex_oi_net` | `gamma.net_gex_oi` | fournisseur | variation | GEX_OI |
| `zero_gamma` | `gamma.zero_gamma` | prix du canal | variation | ZERO_GAMMA |
| `spot` | `underlying.spot` | prix du canal | aucun | |
| `major_pos`, `major_neg` | `gamma.major_positive_vol`, `gamma.major_negative_vol` | prix du canal | aucun | |

Faits de chaque réponse (§8) : le spot croise le zéro gamma ou un niveau majeur ; un niveau majeur
change de prix ; le GEX net (volume, OI) change de signe.

## 5. Mesures de 4.2 Gamma Dynamics

`V(k)` : gamma par volume du strike `k` ; `O(k)` : gamma par OI ; seulement les strikes où la valeur
est connue.

| Mesure | Formule | Unité | Rang | Code |
|---|---|---|---|---|
| `concentration_vol` | `Σ\|V(k)\|` des `concentration_strikes` (3) strikes de plus grand `\|V\|` / `Σ\|V(k)\|` ; égalité : strike le plus bas d'abord ; strikes retenus dans les détails | part de 0 à 1 | variation | CONCENTRATION_VOL |
| `concentration_oi` | même formule sur `O` | part | variation | CONCENTRATION_OI |
| `strike_move_vol` | `max_k \|V_t(k) − V_{t−1}(k)\|` sur les strikes présents aux deux minutes (minute précédente avec une valeur, sinon aucune) ; strike et variation signée dans les détails | fournisseur | niveau (haut seulement) | STRIKE_VOL |
| `strike_move_oi` | même formule sur `O` | fournisseur | niveau (haut) | STRIKE_OI |
| `build_net` | somme des `net` des niveaux Build à prix non nul (GEX volume cumulé depuis l'ouverture selon le fournisseur) | fournisseur | variation | BUILD |
| `flow_add_share`, `build_add_share` | `A / (A + R)`, `A` et `R` : hausses des comptes Add et Remove du fournisseur entre deux réponses, sur les niveaux présents dans les deux, sur les `add_share_minutes` (5) dernières minutes, toutes avec une valeur ; un compte qui baisse (remise à zéro) n'est pas utilisé | part | niveau (bas et haut) | AJOUTS_FLOW, AJOUTS_BUILD |
| `gamma_near_zero`, `gamma_near_major_pos`, `gamma_near_major_neg` | `Σ V(k)` des `near_level_strikes` (3) strikes les plus proches du niveau ; égalité : strike le plus bas | fournisseur | variation | PRES_ZERO_GAMMA, PRES_MAJEUR_POSITIF, PRES_MAJEUR_NEGATIF |
| `vol_oi_gap` | distance de variation totale `½ Σ_k \| \|V(k)\|/Σ\|V\| − \|O(k)\|/Σ\|O\| \|` entre les profils normalisés (0 : même répartition, 1 : disjoints) ; les deux expositions ne sont jamais comparées dans leurs échelles brutes | de 0 à 1 | niveau (haut) | ECART_VOL_OI |
| `spot_zero_gap` | spot − zéro gamma | prix du canal | variation | SPOT_ZERO_GAMMA |
| `spot_major_pos_gap`, `spot_major_neg_gap` | spot − niveau majeur | prix du canal | aucun | |
| `flow_pulses`, `build_pulses` | impulsions nouvelles de la minute | nombre | aucun | |

**Impulsion nouvelle** : un niveau à prix non nul dont l'heure de dernière impulsion est postérieure
à celle de la réponse utilisable précédente (pour un niveau absent de celle-ci : postérieure à son
heure fournisseur). Son montant (`last_pulse_amount`) est classé parmi les montants des impulsions
du même tracker aux mêmes minutes des séances précédentes ; il devient un événement à partir du
quantile `significant` (§8). Ajout ou retrait : la classification du fournisseur, jamais une
transaction. Une impulsion sans montant est comptée à part.

## 6. Mesures de 4.3 Greeks Intelligence

Pour chaque bloc `delta` (DEX), `vanna`, `charm` (SPX et SPY seulement ; vides avant l'ouverture) :

| Mesure | Définition | Unité | Rang | Code |
|---|---|---|---|---|
| `dex_net`, `vanna_net`, `charm_net` | `summary.net` du bloc | fournisseur | variation | DEX, VANNA, CHARM |
| `<bloc>_positive`, `<bloc>_negative` | `summary.positive`, `summary.negative` | fournisseur | aucun | |
| `<bloc>_spot_max_pos_gap`, `<bloc>_spot_max_neg_gap` | spot − strike de la plus forte valeur positive (négative) du profil | prix du canal | aucun | |
| `iv_call_atm`, `iv_put_atm` | IV des calls (des puts) au strike le plus proche du spot où elle est donnée ; égalité : strike le plus bas | non précisée | variation | IV_CALL_ATM, IV_PUT_ATM |
| `iv_put_call_atm` | IV put − IV call au strike le plus proche du spot où les deux sont données | non précisée | variation | IV_ECART_ATM |
| `iv_strikes` | strikes où les deux IV sont données | nombre | aucun | |

- **Chaque bloc a sa propre heure source.** Un bloc plus vieux que 30 s à la réception ne donne
  aucune valeur, quels que soient les autres. L'âge de chaque bloc à la réception et l'intervalle
  entre deux mises à jour de chaque bloc sont mesurés et enregistrés (§9, bilan).
- Les IV viennent du premier bloc (delta, vanna, charm) qui en donne. Leur unité, leur échéance et leur
  méthode ne sont pas précisées par le fournisseur : elles ne sont comparées qu'à elles-mêmes dans le
  temps.
- DEX, Vanna et Charm restent dans l'échelle du fournisseur ; ils ne sont jamais additionnés entre eux
  ni convertis en dollars.

## 7. Rangs : variations et niveaux

Aucune mesure n'est comparée à un seuil absolu. La **référence** d'une minute `m` d'un canal :
les valeurs de la même mesure aux minutes `m ± reference.minutes` (15) des `reference.sessions` (20)
séances précédentes du même canal, de même durée de séance. Une séance n'est jamais sa propre
référence, ni celle d'une séance antérieure.

- **Variation** sur un horizon `h` (5 et 15 min, et `seance` : depuis la valeur de la première
  minute, 09:30-09:31) : `x_m − x_{m−h}`, les deux valeurs connues. Sa taille `|x_m − x_{m−h}|` est
  classée parmi les tailles des variations sur le même horizon finissant aux minutes de la
  référence. Rang centile `r = (nombre inférieur + ½ nombre égal) / taille` :
  SIGNIFICATIVE si `r ≥ significant` (0,95), sinon NON_SIGNIFICATIVE. Le signe de la variation est
  gardé (hausse, baisse), le rang ne porte que sur la taille.
- **Niveau** : la valeur elle-même classée parmi les valeurs de la référence :
  INHABITUELLEMENT_BAS si `r ≤ unusual_low` (0,05), INHABITUELLEMENT_HAUT si `r ≥ unusual_high`
  (0,95), sinon HABITUEL.
- **INDETERMINE** : moins de `min_values` (100) valeurs de référence, ou valeur inconnue, avec la
  raison (« référence insuffisante : 93 valeur(s) de 3 séance(s) précédente(s) aux mêmes heures
  (minimum 100) », « valeur inconnue à la fin de la minute de 09:51 », « moins de 15 min depuis
  l'ouverture de la séance »).
- Avec les valeurs de départ, il faut environ 4 séances précédentes enregistrées au milieu de la
  séance (31 minutes par séance) et jusqu'à 7 à 09:30 ou 15:59 (16 minutes par séance). Les
  premières séances sont donc INDETERMINE : c'est voulu, aucune significativité n'est inventée.

## 8. Événements

| Famille | Quand | `sens` | Connu à |
|---|---|---|---|
| CROISEMENT_<NIVEAU> (ZERO_GAMMA, MAJEUR_POSITIF, MAJEUR_NEGATIF) | le côté du spot par rapport au niveau change et le nouveau côté tient `confirm_snapshots` (3) réponses utilisables de suite | HAUSSE (passe au-dessus), BAISSE | la réponse qui confirme |
| NIVEAU_DEPLACE_MAJEUR_POSITIF, _NEGATIF | le niveau majeur change de prix et le nouveau prix tient 3 réponses | sens du déplacement | idem |
| SIGNE_<MESURE>_<POSITIF\|NEGATIF> (GEX_VOL, GEX_OI, DEX, VANNA, CHARM) | le signe du net change et tient 3 réponses | **aucun** | idem |
| EXTREME_DEPLACE_<BLOC>_<POSITIF\|NEGATIF> | le strike de la plus forte valeur positive (négative) d'un profil Greek change et tient 3 réponses | sens du déplacement | idem |
| PULSATION_<FLOW\|BUILD>_<AJOUT\|RETRAIT\|NON_CLASSEE> | impulsion nouvelle dont le montant atteint le quantile `significant` des montants de référence (au moins `min_values`) | aucun | la réponse où elle apparaît |
| VARIATION_<CODE>_<5MIN\|15MIN\|SEANCE> | la variation devient SIGNIFICATIVE (ou change de sens en restant significative) | sens de la variation | la fin de la minute |
| INHABITUEL_<CODE>_<HAUT\|BAS> | le niveau devient inhabituel du côté prévu par la mesure | aucun | la fin de la minute |

- **Le premier état connu n'est jamais un changement** : ce qui précédait n'a pas été observé. Un
  état inconnu interrompt la confirmation ; un trou (§2) l'efface, ainsi que la mémoire des
  étiquettes.
- **Transitions seulement** : un événement de minute n'est émis que si l'étiquette change depuis la
  dernière minute classée (mémoire par mesure et horizon, effacée à l'ouverture et à chaque trou).
  Une variation qui reste significative minute après minute ne donne qu'un événement.
- Un **signe** est une condition à étudier, jamais une direction : la convention de signe du
  fournisseur n'est pas divulguée ; le texte de l'événement le dit.
- Chaque événement garde ses faits : les valeurs du fournisseur telles que reçues (provenance
  SOURCE_PROVIDED) et ce que FLUXES en a calculé (INTERNALLY_CALCULATED, formule `options_v1`), le
  rang, le nombre de valeurs et de séances de référence, les paramètres, et les références brutes des
  réponses de l'archive (rejouables octet pour octet).
- Les événements de fin de minute d'un canal s'affichent sur une seule ligne « FIN DE MINUTE ».

## 9. Profils de journée et référence

À la fin de chaque séance (16:00 New York ou fin du flux), le profil de la journée de chaque canal est
enregistré : les valeurs connues de chaque mesure par minute, les montants des impulsions par minute,
et la cadence des mises à jour (intervalles en secondes entre deux changements des valeurs générales,
heure du fournisseur ; entre deux heures source de chaque bloc Greek : nombre, médiane, 90e centile).

- Emplacement : `data/analytics/live/options/jours/<CANAL>_<AAAA-MM-JJ>.json` pour les données réelles,
  que la journée ait été calculée en direct ou en rejouant l'archive (les mêmes réponses donnent le même
  profil) ; `synthetic_test` a son propre dossier.
- Un profil partiel n'efface jamais un profil plus complet du même jour (nombre de valeurs connues).
  Un fichier illisible, ou au contenu d'un autre canal ou d'un autre jour, est signalé et ignoré.
- Un profil n'est lu que pour les séances **suivantes** : un profil d'un jour postérieur n'entre jamais
  dans la référence d'un jour antérieur, même rejoué plus tard.
- Pour construire la référence des journées déjà archivées : `uv run fluxes federgex rejouer`
  (toutes les journées, dans l'ordre) ou `--jour AAAA-MM-JJ`.

## 10. Sorties

| Fichier | Contenu |
|---|---|
| `reports/options/options_direct_<suivi>.jsonl` | `fluxes federgex suivre` (et `fluxes seance`) |
| `reports/options/options_rejeu_<jour\|tout>.jsonl` | `fluxes federgex rejouer` (`--sans-fichier` : aucun) |
| `reports/options/options_rejeu_es_<…>.jsonl` | `fluxes orderflow rejouer --resultats` (§11) |

Un enregistrement par ligne :

| `type` | Contenu |
|---|---|
| `etat` | une ligne par minute et par canal : réponse utilisée (référence brute, heure de réception), raison si la minute est périmée, chaque mesure (moteur, valeur, unité, fournie ou calculée, raison), chaque rang (horizon, valeur, rang, étiquette, valeurs et séances de référence, minute de départ, raison), détails (strikes retenus, impulsions de la minute, âge des blocs…), contexte (§11) |
| `evenement` | moteur, chapitre, genre, famille, code, sens, nature, validation, canal, heures UTC et locale, fin de minute ou non, texte, faits (valeur, unité, provenance, formule, références brutes), paramètres, références brutes, qualité, détails, source |
| `journee` | canal, journée, minutes avec une valeur, valeurs connues, impulsions, cadence |

Bilan : réponses lues et écartées (par raison), trous, minutes fermées et minutes avec une réponse
utilisable, référence disponible, étiquettes des variations et des niveaux, événements par moteur,
cadence des mises à jour, âge des blocs Greeks, journées enregistrées.

## 11. Contexte des observations ES (rejeu commun)

`fluxes orderflow rejouer --resultats` lit, à côté des barres ES/MES, les réponses FederGEX archivées
des mêmes jours, fusionnées par heure de réception et lues au fil de l'eau (jamais l'archive entière
en mémoire). À la fin de chaque barre : les réponses reçues avant cette fin sont données aux moteurs,
puis leurs minutes finies par cette fin sont fermées. Les conditions du canal `context_channel` (SPX)
à la fin de la dernière minute finie depuis moins d'une minute rejoignent le contexte de la barre :

| Condition | Valeurs |
|---|---|
| `options_fraicheur` | OK, PERIME (minute sans réponse utilisable), ABSENTE (canal non suivi, hors séance, aucune minute finie dans la dernière minute) |
| `options_spot_zero_gamma` | AU_DESSUS, AU_DESSOUS, AU_NIVEAU, INDETERMINE |
| `options_niveaux_majeurs` | AU_DESSUS_DES_DEUX, ENTRE_LES_DEUX, AU_DESSOUS_DES_DEUX, INDETERMINE |
| `options_gex_vol`, `options_gex_oi`, `options_dex`, `options_vanna`, `options_charm` | POSITIF, NEGATIF, NUL, INDETERMINE (signe tel que fourni, jamais une direction) |
| `options_variation_gex_vol_5min` | HAUSSE_SIGNIFICATIVE, BAISSE_SIGNIFICATIVE, NON_SIGNIFICATIVE, INDETERMINE |

Chaque événement options devient aussi une observation de chaque symbole ES/MES (source
`<moteur> <canal>`, par exemple `options SPX`), connue à sa réception et donnée avec la première barre
du symbole finie à ce moment ou après ; ce qui l'a suivi est mesuré par horizon comme pour les autres
observations (`docs/formulas/resultats_futurs_v1.md`). Les résultats sont aussi découpés par chacune
de ces conditions (`reports/resultats/regimes_rejeu_<…>.csv`) : un écart entre deux conditions est une
piste à vérifier hors échantillon (phase 6), jamais une règle.

Seule l'heure du PC relie les deux flux (réception FederGEX, heure source des messages Rithmic) : leur
écart d'horloge n'est pas corrigé. Le contexte options n'est pas encore donné aux barres du direct
(`fluxes orderflow suivre`).

## 12. Paramètres (`config/options.yaml`, statut PROVISIONAL)

| Paramètre | Valeur de départ | Rôle |
|---|---|---|
| `context_channel` | SPX | canal du contexte des observations ES |
| `horizons_minutes` | 5, 15 | horizons des variations |
| `since_open` | true | variation depuis l'ouverture en plus |
| `reference.sessions` | 20 | séances précédentes retenues |
| `reference.minutes` | 15 | mêmes heures, plus ou moins |
| `reference.min_values` | 100 | en dessous : INDETERMINE |
| `quantiles.significant` | 0,95 | variation significative, impulsion inhabituelle |
| `quantiles.unusual_low` / `unusual_high` | 0,05 / 0,95 | niveau inhabituel |
| `confirm_snapshots` | 3 | réponses utilisables de suite avant d'annoncer un croisement, un signe, un niveau ou un extrême déplacé (environ 15 s à une réponse toutes les 5 s) |
| `concentration_strikes` | 3 | strikes de la concentration |
| `near_level_strikes` | 3 | strikes autour d'un niveau |
| `add_share_minutes` | 5 | fenêtre de la part des ajouts |

Le chargement refuse des horizons non croissants ou répétés, des coupures hors bornes et tout statut
autre que PROVISIONAL. L'âge maximal (30 s) et les heures de séance viennent de
`config/sources/federgex.yaml` et `config/sessions.yaml`.

## 13. Limites connues

- Rien n'est validé statistiquement : horizons, coupures et confirmations sont des valeurs de départ.
- Les formules du fournisseur (GEX, zéro gamma, niveaux majeurs, DEX, Vanna, Charm, IV) et ses
  conventions de signe ne sont pas divulguées : FLUXES lit ces valeurs telles quelles et ne les
  recalcule pas.
- L'unité, l'échéance et la méthode des IV ne sont pas précisées : seules leurs variations sont
  comparées à elles-mêmes.
- La référence ne vient que des séances enregistrées : les premières séances sont INDETERMINE pour
  toutes les variations, niveaux et impulsions. Les positions du spot et les signes sont disponibles
  dès la première minute.
- Les impulsions sont datées par l'heure de dernière impulsion du fournisseur : deux impulsions du
  même niveau entre deux réponses (5 s) n'en font qu'une.
- Un strike SPX n'est jamais copié comme niveau de prix ES ou MES : la correspondance des niveaux
  (base, incertitude) relève du moteur inter-marchés (4.7), pas de cette version.
- Le calendrier ne connaît ni les jours fériés ni les séances raccourcies.
- L'horloge du PC sert d'heure de réception : son écart avec l'heure de la passerelle n'est pas corrigé.
