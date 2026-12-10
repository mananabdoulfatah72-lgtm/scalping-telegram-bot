# Order flow v1 : méthode, formules, unités, limites

Règles du retrait de liquidité (§7) et du déséquilibre du carnet sans réaction du prix (§30)
corrigées le 2026-12-10 : §31.

**Statut : NON VALIDÉ STATISTIQUEMENT.** Les paramètres de `config/orderflow.yaml` sont des valeurs
de départ ; ils se calibrent sur des rejeux réels, jamais sur un réglage visuel de plateforme.
Chaque événement porte la mention « NON VALIDÉ STATISTIQUEMENT ».

- Code : `src/fluxes/orderflow/analysis.py` (identifiant de formule `orderflow_v1`, cité par
  chaque fait calculé) ; données d'entrée : `src/fluxes/orderflow/bars.py` et `engine.py`.
- Sorties : lignes d'événements à l'écran, fichier `reports/orderflow/analyse_rejeu_<…>.jsonl`
  ou `analyse_direct_<suivi>.jsonl` (usage personnel, ne pas publier), section « Analyse order
  flow v1 » du bilan.
- Aucune de ces analyses ne déclenche quoi que ce soit : FLUXES ne passe, ne modifie ni n'annule
  aucun ordre.

## 1. Entrées

Tout vient des barres order flow, construites à l'heure source des messages de la passerelle
Quantower (connexion Rithmic). Un rejeu de l'archive donne donc la même analyse que le direct.

| Entrée | Définition | Provenance |
|---|---|---|
| volume bid à un prix `B(p)` | volume des transactions dont l'agresseur est vendeur (il frappe le bid) | somme FLUXES de tailles fournies, côté agresseur fourni par Quantower (`AggressorFlag`), jamais estimé |
| volume ask à un prix `A(p)` | volume des transactions dont l'agresseur est acheteur (il lève l'offre) | idem |
| transactions bid / ask à un prix | nombre de transactions de chaque côté agresseur | idem |
| haut `H`, bas `L`, clôture `C` | prix extrêmes et dernier prix des transactions de la barre | prix fournis |
| ajouté / retiré près du meilleur prix, à un prix | variations positives / négatives de la quantité affichée portées par les incréments du carnet, comptées quand le prix était à moins de `book_flow.near_best_ticks` ticks du meilleur prix de son côté (dernière cotation reçue) | incréments fournis, carnet reconstruit par prix (MBP) |
| quantité affichée maximale à un prix | plus grande quantité affichée vue à ce prix pendant la barre : avant et après chaque incrément, et à la réception de chaque transaction à ce prix (côté passif) | idem |

Prix en ticks de l'instrument, affichés en points ; volumes et quantités en contrats.

## 2. Barres évaluables

Une barre est analysée à sa clôture (fin de la barre + délai de clôture, heure source).

**Contenu complet** (déséquilibres, enchères, absorption, référence) : toutes les transactions de
la période sont dans la barre, avec leur côté agresseur. Sinon la barre n'est pas analysée et ses
lacunes sont écrites (`lacunes_contenu`) :

- barre partielle (flux commencé, repris ou arrêté en cours de barre) ;
- qualité PÉRIMÉ, INCONNU, INVALIDE ou DÉCONNECTÉ ;
- message perdu ; passerelle arrêtée, nouvelle session de la passerelle ou connexion de la
  plateforme non « Connected » pendant la barre ;
- volume sans côté agresseur ; transaction écartée ; transaction sans heure source.

Un retard ou un silence ne rend pas le contenu incomplet (les transactions sont dans leur barre) :
la barre reste DÉGRADÉE et ses événements héritent de cette qualité et de ses raisons.

**Flux du carnet complet** (flux par côté, retrait, reconstitution) : contenu complet, et en plus
chaque incrément et chaque transaction de la barre ont été reçus avec un carnet synchronisé, le
meilleur prix de leur côté était connu, et chaque instantané Quantower comparé pendant la barre
était identique au carnet reconstruit. Sinon : `lacunes_flux_carnet`.

**Transaction tardive** (reçue après la clôture de sa barre) : la barre déjà publiée l'était sans
elle. Un enregistrement `revision` le signale, avec les événements de cette barre : son analyse, et
tout suivi qui l'utilise, sont incomplets.

## 3. Déséquilibres diagonaux

Pour chaque prix `p` de la barre :

- **acheteurs** : `A(p) >= ratio x B(p - 1 tick)` et `A(p) >= volume_min` ;
- **vendeurs** : `B(p) >= ratio x A(p + 1 tick)` et `B(p) >= volume_min`.

Le prix opposé doit être dans l'étendue `[L, H]` de la barre (sinon pas de comparaison) ; un prix
de l'étendue sans transaction compte 0 (un volume opposé nul est donc un déséquilibre).
`ratio` (sans unité) et `volume_min` (contrats, par racine ES / MES) : `imbalance`.
Fait observé : comparaison fixe de volumes observés.

## 4. Déséquilibres empilés

Au moins `stacked_min_levels` prix consécutifs (un tick d'écart) en déséquilibre du même côté.
Événement `DESEQUILIBRES_EMPILES`, nature fait observé ; détail par prix : volume dominant et volume
opposé diagonal.

## 5. Enchères potentiellement inachevées

Méthode retenue : à l'extrême `H` (resp. `L`), l'enchère est **potentiellement inachevée** quand
`B(H) >= m` **et** `A(H) >= m` (resp. au bas), `m = unfinished_auction.min_volume_each_side`.
Une barre d'un seul prix n'est pas évaluée. D'autres conventions existent (par exemple ne regarder
que le côté agresseur de l'extrême) : celle-ci est la plus stricte des deux côtés. C'est une
configuration observée, pas une prévision de retour au prix ; elle figure dans l'enregistrement de
chaque barre (`enchere_haut`, `enchere_bas`) et dans le bilan, sans événement.

## 6. Flux du carnet près du meilleur prix (par côté)

Sur les prix du côté (bid ou ask), pendant la barre :

- `liquidite_ajoutee_pres_du_meilleur` = somme des ajoutés (fait observé) ;
- `liquidite_retiree_pres_du_meilleur` = somme des retirés (fait observé) ; un retrait mêle
  annulations et exécutions, les incréments ne les distinguent pas ;
- `volume_execute_contre_ce_cote` = somme de `B(p)` pour le bid, de `A(p)` pour l'ask ;
- `annulations_estimees` = somme sur les prix de `max(0, retiré(p) - exécuté(p))` : **ESTIMATION**
  (hypothèse : à un prix, les exécutions expliquent d'abord les retraits) ;
- `retrait_net_estime` = `annulations_estimees - liquidite_ajoutee_pres_du_meilleur` :
  **ESTIMATION** ; positif : plus de liquidité retirée qu'ajoutée près du meilleur prix ; négatif :
  plus ajoutée (empilement) ;
- exécuté au-delà de l'affiché, à un prix : `exécuté(p) - affiché_max(p)` quand il est positif.

« Pulling » = annulations estimées ; « stacking » = liquidité ajoutée ; les deux figurent dans
chaque barre (`flux_carnet`). La liquidité affichée n'est jamais une liquidité garantie.

## 7. Retrait de liquidité (événement)

`RETRAIT_LIQUIDITE`, nature **estimation**, quand, pour un côté (règle corrigée le 2026-12-10) :
`annulations_estimees >= withdrawal_min` (contrats, par racine) **et**
`annulations_estimees >= withdrawal_multiple x reference_mediane_annulations_estimees`, où la
référence est la médiane de `annulations_estimees` de ce côté sur les `baseline_bars` barres
précédentes au flux du carnet complet (référence nulle : pas d'événement) **et**
`variation_liquidite_pres_du_meilleur = ajoutée - retirée < 0` : la liquidité affichée près du
meilleur prix a diminué pendant la barre (fait observé). Pas d'événement tant que la référence n'a
pas ses `baseline_bars` barres. `rapport_a_la_reference` = annulations estimées / référence.
`retrait_net_estime` reste un fait de l'événement et de chaque barre.

## 8. Reconstitution de liquidité (événement)

**Observée** à un prix du côté passif quand `volume_execute_au_prix >= reconstitution_multiple x
quantite_affichee_maximale_au_prix` **et** `execute_au_dela_de_l_affiche >= reconstitution_min`
(contrats, par racine). Plus de contrats ont été exécutés à ce prix qu'il n'en a jamais été affiché
à la fois : la liquidité affichée y a été renouvelée pendant la barre (nouveaux ordres, ou ordres à
quantité partiellement affichée : les données ne permettent pas de distinguer). Chaque côté retient
le prix au plus grand dépassement ; tous les prix au-delà de l'affiché sont dans le détail par prix
de la barre, avec `ajoute_au_prix_pres_du_meilleur`.

**Événement** `RECONSTITUTION_LIQUIDITE` (fait observé, au plus un par côté et par barre) seulement
si ce dépassement est **inhabituel** : `execute_au_dela_de_l_affiche >=
reconstitution_reference_multiple x reference_mediane_au_dela_de_l_affiche`, la référence étant la
médiane, sur les `baseline_bars` barres précédentes au flux du carnet complet, du plus grand
dépassement observé de ce côté (0 pour une barre sans reconstitution). Aucun événement tant que la
fenêtre n'est pas pleine. Raison : sur l'heure ES enregistrée, une reconstitution était observée des
deux côtés de toutes les barres complètes ; un événement présent à chaque barre n'apporte aucune
information. Le bilan donne ce taux de base (côtés de barre où elle est observée) à côté du nombre
d'événements.

## 9. Absorption potentielle (indice)

Examinée aux deux extrêmes d'une barre au contenu complet :

- **acheteurs passifs au bas** : zone `[L, L + zone_ticks - 1]` (dans `[L, H]`), volume agressif
  = `B(p)` (ventes agressives absorbées par le bid) ;
- **vendeurs passifs au haut** : zone `[H - zone_ticks + 1, H]`, volume agressif = `A(p)`.

Faits calculés :

- `volume_agressif_zone`, `volume_agressif_oppose_zone` (l'autre côté agresseur, même zone) ;
- `volume_max_a_un_prix_zone` et `prix_du_volume_max` ;
- `reference_mediane_par_prix` : médiane des volumes agressifs du même côté, prix par prix
  (valeurs non nulles), sur les `baseline_bars` barres précédentes au contenu complet ayant des
  transactions ; `rapport_a_la_reference` = volume max / référence ;
- `transactions_agressives_zone` ; `rebond_cloture_ticks` = `C - L` (bas) ou `H - C` (haut) ;
- `execute_au_dela_de_l_affiche_zone` quand le flux du carnet est complet (sinon indisponible, avec
  la raison).

Indice `ABSORPTION_POTENTIELLE` quand **toutes** ces conditions sont réunies (aucune pondération,
aucun score) :

1. volume exécuté élevé à un prix : `rapport_a_la_reference >= volume_multiple` ;
2. transactions agressives dominantes dans la zone : volume agressif > volume opposé ;
3. répétition des exécutions : `transactions_agressives_zone >= min_trades` ;
4. progression limitée du prix : `rebond_cloture_ticks >= min_rebound_ticks`.

La reconstitution de la liquidité affichée dans la zone est rapportée comme fait d'appui, pas comme
condition. Sans référence complète, l'extrême n'est pas examiné (`non_evaluee`). Nature **indice** :
jamais une preuve de retournement.

## 10. Suivi : continuation, échec de continuation, indéterminé

Sur les `continuation_bars` barres suivantes, consécutives :

- `CONTINUATION` (fait observé) : une barre suivante a une transaction au-delà de la zone (sous son
  bas pour des acheteurs passifs, au-dessus de son haut pour des vendeurs passifs) ; l'indice
  d'absorption n'a pas tenu ;
- `ECHEC_CONTINUATION` (fait observé) : aucune transaction au-delà de la zone pendant ces barres,
  toutes au contenu complet : les agresseurs n'ont pas prolongé leur mouvement ; ce n'est pas une
  prévision ;
- `SUIVI_INDETERMINE` : barre suivante absente (période sans données), barre suivante au contenu
  incomplet sans transaction au-delà, ou flux terminé avant la fin du suivi.

Faits : `barres_suivies`, `extreme_atteint_pendant_le_suivi` (plus bas ou plus haut des barres
suivies), `ecart_au_bord_de_zone_ticks` (positif : resté du côté de la zone ; négatif : au-delà).

## 11. Événements

Champs : identifiant (symbole, début de la barre en UTC, genre, rang ; un suivi reprend l'identifiant
de son indice suivi de `-SUIVI`), genre, nature (`FAIT_OBSERVE`, `ESTIMATION`, `INDICE`), mention
« NON VALIDÉ STATISTIQUEMENT », heure (fin de la dernière barre utilisée), fenêtre source, zone,
texte, faits (nom, valeur, unité, provenance `INTERNALLY_CALCULATED` ou `MODEL_ESTIMATED`, formule
`orderflow_v1`, qualité), détail par prix, paramètres utilisés, qualité et raisons héritées de la
barre, et source : enregistrement brut rejouable sur la fenêtre de l'événement (ou « non
enregistré »).

## 12. Faits produits (nom, unité, provenance)

Provenance : `INTERNALLY_CALCULATED` (calcul fixe sur des données observées) sauf mention
`MODEL_ESTIMATED` ; un fait indisponible est `UNAVAILABLE`, sans valeur, avec sa raison.

| Événement | Fait | Unité | Provenance |
|---|---|---|---|
| déséquilibres empilés | `niveaux_empiles` | nombre | calculé |
| | `volume_dominant_zone`, `volume_oppose_diagonal_zone` | contrats | calculé |
| | `bas_zone`, `haut_zone` | points | calculé |
| absorption potentielle | `volume_agressif_zone`, `volume_agressif_oppose_zone` | contrats | calculé |
| | `volume_max_a_un_prix_zone`, `reference_mediane_par_prix` | contrats | calculé |
| | `prix_du_volume_max` | points | calculé |
| | `rapport_a_la_reference` | rapport | calculé |
| | `transactions_agressives_zone` | nombre | calculé |
| | `rebond_cloture_ticks` | ticks | calculé |
| | `execute_au_dela_de_l_affiche_zone` | contrats | calculé, ou indisponible (flux du carnet incomplet) |
| suivi | `barres_suivies` | nombre | calculé |
| | `extreme_atteint_pendant_le_suivi` | points | calculé |
| | `ecart_au_bord_de_zone_ticks` | ticks | calculé |
| retrait de liquidité | `liquidite_ajoutee_pres_du_meilleur`, `liquidite_retiree_pres_du_meilleur` | contrats | calculé |
| | `volume_execute_contre_ce_cote` | contrats | calculé |
| | `annulations_estimees`, `retrait_net_estime` | contrats | `MODEL_ESTIMATED` |
| | `variation_liquidite_pres_du_meilleur` | contrats | calculé |
| | `reference_mediane_annulations_estimees` | contrats | `MODEL_ESTIMATED` |
| | `rapport_a_la_reference` | rapport | `MODEL_ESTIMATED` |
| reconstitution | `prix` | points | calculé |
| | `volume_execute_au_prix`, `quantite_affichee_maximale_au_prix` | contrats | calculé |
| | `execute_au_dela_de_l_affiche`, `ajoute_au_prix_pres_du_meilleur` | contrats | calculé |
| | `reference_mediane_au_dela_de_l_affiche` | contrats | calculé |

Le test `tests/unit/test_orderflow_analysis.py` vérifie que chaque fait d'un événement figure dans
ce tableau et cite la formule `orderflow_v1`.

## 13. Limites connues

- Un incrément du carnet regroupé par la plateforme peut masquer une quantité affichée
  intermédiaire : la quantité affichée maximale est celle qui a été **transmise**.
- La fenêtre « près du meilleur prix » suit la dernière cotation reçue ; l'ordre des messages
  transaction / carnet / cotation est celui de la plateforme.
- La référence (médiane des barres précédentes) mêle les séances : à l'ouverture américaine, une
  référence encore nocturne est basse.
- La transaction et le carnet ne disent pas qui a annulé ni pourquoi : les annulations et le
  retrait net sont des estimations.
- Aucun paramètre n'est validé statistiquement ; aucune fréquence de succès n'est connue.

## 14. Ce que cette analyse ne fait jamais

- présenter un indice comme un fait observé, ou une absorption potentielle comme une preuve de
  retournement ;
- considérer la liquidité affichée comme garantie ;
- prétendre connaître des ordres cachés ou des ordres stop ;
- combiner des indices en un score de confiance à pondérations arbitraires ;
- analyser une barre au contenu incomplet, ou compléter une donnée manquante ;
- déclencher un ordre.

---

# Éléments 4.4 B, D, E, F (ajoutés le 2026-12-09)

Même statut : **NON VALIDÉ STATISTIQUEMENT**, paramètres de départ dans `config/orderflow.yaml`
(sections `dom`, `moves`, `acceleration`, `divergence`, `profile`). Code : mesures pures
`src/fluxes/orderflow/measures.py`, détecteurs `src/fluxes/orderflow/detectors.py` (appelés par
`analysis.py`, même identifiant de formule `orderflow_v1`). Tests :
`tests/unit/test_orderflow_detectors.py`.

## 15. Données brutes gardées par chaque barre

Le moteur (`engine.py`, `bars.py`) garde désormais, sans rien estimer :

| Donnée | Définition | Provenance |
|---|---|---|
| bande des transactions (`tape`) | chaque transaction de la barre qui a une heure source utilisable, dans l'ordre de réception : heure source, prix, taille, côté agresseur (1 acheteur, -1 vendeur, 0 non fourni) | Quantower (`AggressorFlag` pour le côté) |
| instantanés (`book_samples`) | chaque instantané du carnet agrégé de Quantower (`mbp`, au plus un toutes les 250 ms) reçu pendant la barre, avec l'heure de la passerelle | Quantower |
| incréments par seconde (`book_updates`) | nombre d'incréments du carnet reçus par seconde source et par côté, carnet synchronisé ou non | Quantower |
| OFI de la barre (`ofi`) | somme des termes OFI des mises à jour des meilleurs prix de la barre (formule ci-dessous) ; le premier terme se calcule contre la cotation précédente, même d'une barre antérieure | calcul FLUXES sur les cotations |

**OFI** (Cont, Kukanov et Stoikov, 2014, « The Price Impact of Order Book Events », éq. 2), pour une
cotation `(Pb, qb, Pa, qa)` et la précédente `(Pb', qb', Pa', qa')` :
`e = 1{Pb >= Pb'} qb - 1{Pb <= Pb'} qb' - 1{Pa <= Pa'} qa + 1{Pa >= Pa'} qa'`, en contrats.
Positif : le bid s'est renforcé ou l'ask s'est affaibli, exécutions comprises. Après une perte de
message, une interruption ou une cotation incomplète, la cotation suivante n'a pas de terme : elle
devient la nouvelle référence.

## 16. Données requises et références

- **Tous les messages reçus** (aucun message perdu, aucune interruption, aucune transaction
  écartée) : instantanés, cotations, incréments, cassures, profil.
- **Côté agresseur de chaque transaction** en plus : traversées, sweeps potentiels, accélérations,
  divergences, épuisement.
- **Référence** : médiane de la même mesure sur les `baseline_bars` barres précédentes dont ces
  données étaient complètes. Aucun événement tant qu'elle n'est pas pleine, ni quand elle vaut 0.
- **Plage** : plus haut et plus bas des `moves.range_bars` barres précédentes de la journée CME,
  toutes de prix connus ; effacée au changement de journée.

## 17. Concentration par niveau de prix (4.4 B)

Sur le dernier instantané de Quantower de la barre, pour chaque côté (`levels` niveaux) : total
affiché `T`, plus gros niveau `s*` (le plus proche du meilleur prix en cas d'égalité), part `s*/T`,
indice de Herfindahl `H = somme (s_i / T)^2` (1/`levels` si tout est égal, 1 si tout est à un
niveau), distance au meilleur prix. Événement `CONCENTRATION_LIQUIDITE` (fait observé, sens `BID`
ou `ASK`) quand `s* >= concentration_min` et `s* >= concentration_multiple` x la médiane des plus
gros niveaux de référence. La liquidité affichée n'est jamais garantie.

## 18. Pression du carnet (4.4 B)

OFI de la barre (section 15) et OFI / taille moyenne aux meilleurs prix. Événement
`PRESSION_CARNET` (fait observé, sens `BID` si OFI > 0, `ASK` sinon) quand
`|OFI| >= pressure_multiple` x la médiane des `|OFI|` de référence.

## 19. Instabilité de liquidité (4.4 B)

Profondeur près du meilleur prix `d` de chaque instantané (taille affichée à moins de
`book_flow.near_best_ticks` ticks du meilleur prix du côté ; un côté vide compte 0). Barre évaluée
avec au moins `dom.min_snapshots` instantanés. Coefficient de variation `CV = écart-type (population)
/ moyenne`. Événement `INSTABILITE_LIQUIDITE` (fait observé) quand `CV >= instability_multiple` x la
médiane des CV de référence. Avec un flux du carnet complet, le renouvellement `(ajouté + retiré près
du meilleur) / profondeur moyenne` l'accompagne.

## 20. Épuisement de liquidité affichée (4.4 D)

Côté frappé : bid quand les ventes agressives de la barre dépassent les achats, ask dans le cas
inverse. Événement `EPUISEMENT_LIQUIDITE` (fait observé) quand la profondeur minimale de ce côté
pendant la barre `<= exhaustion_fraction` x la médiane des profondeurs moyennes de référence. Les
exécutions et les retraits ne sont pas séparés ici (section 6 pour l'estimation des retraits).

## 21. Changements rapides du carnet (4.4 D) et changements de déséquilibre (4.4 F)

- Seconde la plus active : la seconde source de la barre qui compte le plus d'incréments (bid +
  ask ; la plus tôt en cas d'égalité). Événement `CHANGEMENT_RAPIDE_CARNET` (fait observé, sens du
  côté qui en compte le plus, aucun si égalité) quand ce nombre `>= rapid_multiple` x la médiane de
  référence.
- Variation du déséquilibre : déséquilibre de profondeur moyen de la barre (instantanés,
  `book_levels` niveaux, section existante de `bars.py`) moins celui de la barre qui la précède
  immédiatement, les deux avec assez d'instantanés. Événement `CHANGEMENT_DESEQUILIBRE` (fait
  observé, sens `BID` si la variation est positive) quand `|variation| >= imbalance_change_multiple` x
  la médiane des variations absolues de référence ; le texte signale un basculement du côté le plus
  chargé.

## 22. Traversées agressives (4.4 D)

Séquence agressive : transactions consécutives d'un même côté agresseur, chacune au plus
`run_gap_ms` (heure source) après la précédente, dont le prix ne recule jamais (une transaction sans
côté, d'un autre côté, plus ancienne que la précédente ou à un prix en recul met fin à la séquence).
Traversée : dans chaque séquence, le segment d'au plus `crossing_max_ms` qui traverse le plus de
ticks (le plus tôt en cas d'égalité). Événement `TRAVERSEE_AGRESSIVE` (fait observé, sens `ACHAT` ou
`VENTE`) pour la plus grande traversée d'au moins `crossing_min_ticks` ticks de chaque côté dans la
barre. Les instants distincts disent combien d'heures source différentes elle compte.

## 23. Cassures suivies d'un rejet et sweeps potentiels (4.4 D)

- Cassure : le haut de la barre dépasse le haut de la plage (ou le bas passe sous le bas). Rejet :
  une clôture revenue dans la plage (au plus au niveau), dans la barre de cassure ou au plus
  `rejection_bars` barres après. Événement `CASSURE_REJETEE` (fait observé, sens `HAUSSE` ou `BAISSE`
  selon la cassure) avec les achats et ventes agressifs exécutés au-delà du niveau. Une cassure
  dont la clôture reste au-delà pendant `rejection_bars` barres est comptée comme tenue, sans
  événement ; une seule cassure suivie à la fois par sens.
- Sweep potentiel : une traversée (section 22) qui part de la plage et finit au-delà de son
  extrême, puis une clôture revenue dans la plage dans la même barre ou au plus
  `sweep_return_bars` barres après. Événement `SWEEP_POTENTIEL` : **indice**. Les ordres déclenchés
  ou retirés au-delà du niveau ne sont pas visibles dans les données ; FLUXES n'en suppose aucun.
- Un suivi qui rencontre une barre aux messages incomplets est abandonné (compté dans le bilan).

## 24. Accélérations d'achats et de ventes agressifs (4.4 F)

Volume agressif de chaque côté par seconde source ; fenêtres de `window_seconds` secondes
consécutives entièrement dans la barre ; fenêtre la plus forte de chaque côté (la plus tôt en cas
d'égalité). Événement `ACCELERATION_AGRESSIVE` (fait observé, sens `ACHAT` ou `VENTE`) quand son
volume `>= multiple` x la médiane des fenêtres les plus fortes de référence et `>= dominance_ratio`
x le volume agressif de l'autre côté dans la même fenêtre.

## 25. Divergences delta / prix significatives (4.4 F)

Nouveau plus haut : haut de la barre au-dessus du haut de la plage. Divergence quand le delta
cumulé à la clôture est inférieur à celui de la clôture de la barre qui avait fait ce haut (la plus
récente en cas d'égalité) d'au moins `marge = delta_multiple` x la médiane des `|delta|` par barre
de référence ; symétrique pour un nouveau plus bas. Exige que toutes les barres de la plage aient
un côté agresseur complet et le même départ de delta cumulé. Événement `DIVERGENCE_DELTA_PRIX` (fait
observé, sens `HAUSSE` pour un plus haut, `BAISSE` pour un plus bas). Le delta cumulé est comparé aux
clôtures, pas à l'instant exact des extrêmes.

## 26. Zones de volume élevé et de faible volume (4.4 E)

Profil de séance : volume par prix de toutes les barres depuis le début de la séance (journée CME
et séance américaine ou hors séance, d'après le calendrier), point par point (rien d'une barre
future). Une barre aux messages incomplets y entre avec ses transactions connues et est comptée
comme incomplète. Après `profile.min_bars` barres, sur les prix du plus bas au plus haut (un prix non
échangé compte 0) et la médiane `M` des volumes des prix échangés :

- zone de volume élevé : au moins `min_width_ticks` prix consécutifs de volume `>= high_multiple` x
  `M` ;
- zone de faible volume : au moins `min_width_ticks` prix consécutifs de volume `<= low_fraction` x
  `M`, avec, de chaque côté, un prix échangé au moins `M` fois : un creux entre deux zones plus
  échangées, jamais une queue du profil.

Ce sont des zones (mesures de chaque barre et état courant), pas des événements.

## 27. Faits des éléments 4.4 B, D, E, F

| Événement | Fait | Unité |
|---|---|---|
| concentration | `prix_niveau_le_plus_charge` | points |
| | `quantite_niveau_le_plus_charge`, `liquidite_affichee_totale`, `reference_mediane_plus_gros_niveau` | contrats |
| | `part_du_niveau_le_plus_charge`, `indice_concentration_herfindahl`, `rapport_a_la_reference` | rapport |
| | `distance_au_meilleur_prix_ticks` | ticks |
| | `niveaux_lus` | nombre |
| pression | `desequilibre_flux_meilleurs_prix`, `reference_mediane_ofi_absolu`, `taille_moyenne_aux_meilleurs_prix` | contrats |
| | `mises_a_jour_des_meilleurs_prix` | nombre |
| | `ofi_par_taille_moyenne`, `rapport_a_la_reference` | rapport |
| instabilité | `coefficient_variation_profondeur`, `reference_mediane_coefficient_variation`, `rapport_a_la_reference` | rapport |
| | `profondeur_moyenne_pres_du_meilleur`, `profondeur_minimale_pres_du_meilleur`, `profondeur_maximale_pres_du_meilleur` | contrats |
| | `instantanes_lus` | nombre |
| | `renouvellement_pres_du_meilleur` | rapport, ou indisponible (flux du carnet incomplet) |
| épuisement | `profondeur_minimale_pres_du_meilleur`, `profondeur_moyenne_pres_du_meilleur`, `reference_mediane_profondeur_moyenne` | contrats |
| | `part_de_la_reference` | rapport |
| | `volume_agressif_contre_ce_cote`, `volume_agressif_oppose` | contrats |
| changements rapides | `increments_seconde_la_plus_active`, `increments_bid_seconde_la_plus_active`, `increments_ask_seconde_la_plus_active`, `increments_de_la_barre`, `reference_mediane_seconde_la_plus_active` | nombre |
| changement de déséquilibre | `desequilibre_moyen_barre_precedente`, `desequilibre_moyen_barre`, `variation_du_desequilibre`, `reference_mediane_variation_absolue` | rapport |
| | `basculement_du_cote_le_plus_charge` | nombre (0 ou 1) |
| traversée et sweep | `prix_de_depart`, `prix_d_arrivee` | points |
| | `ticks_traverses` | ticks |
| | `duree_traversee_ms` | millisecondes |
| | `transactions_traversee`, `instants_distincts_traversee`, `transactions_sequence`, `traversees_de_la_barre` | nombre |
| | `volume_traversee`, `volume_sequence` | contrats |
| sweep et cassure | `niveau_de_la_plage`, `cloture`, `extreme_atteint` | points |
| | `depassement_ticks`, `retour_ticks` | ticks |
| | `barres_avant_le_retour`, `barres_entre_cassure_et_rejet` | nombre |
| | `achats_agressifs_au_dela`, `ventes_agressives_au_dela` | contrats |
| accélération | `volume_agressif_fenetre`, `volume_agressif_oppose_fenetre`, `reference_mediane_fenetre_la_plus_forte` | contrats |
| | `transactions_fenetre` | nombre |
| | `duree_fenetre_s` | secondes |
| | `variation_prix_fenetre_ticks` | ticks |
| divergence | `nouvel_extreme`, `extreme_precedent` | points |
| | `delta_cumule_cloture`, `delta_cumule_extreme_precedent`, `ecart_delta_cumule`, `marge_delta` | contrats |
| delta sans progression (§29) | `delta_barre`, `reference_mediane_delta_absolu` | contrats |
| | `ouverture`, `cloture` | points |
| | `variation_ouverture_cloture_ticks` | ticks |
| | `rapport_a_la_reference` | rapport |
| pression sans réaction (§30) | `desequilibre_flux_meilleurs_prix`, `reference_mediane_ofi_absolu` | contrats |
| | `variation_prix_moyen_ticks` | ticks (demi-tick possible) |
| | `mises_a_jour_des_meilleurs_prix` | nombre |
| | `rapport_a_la_reference` | rapport |

Tous sont `INTERNALLY_CALCULATED` (formule `orderflow_v1`) ; le test
`tests/unit/test_orderflow_detectors.py` vérifie que chaque fait produit figure dans ce tableau.

## 28. Limites propres à ces éléments

- Les fenêtres et les séquences ne franchissent pas la limite d'une barre : une traversée ou une
  accélération à cheval sur deux minutes peut être coupée en deux.
- Les instantanés sont datés par la passerelle (l'heure du PC), les transactions par la source :
  les deux horloges ne sont pas mêlées dans une même mesure.
- La profondeur près du meilleur prix se lit sur les instantanés de Quantower, pas sur le carnet
  reconstruit : un instantané manquant (passerelle) réduit le nombre d'instantanés lus, jamais leur
  contenu.
- Le profil commence avec la séance suivie : une séance prise en cours n'a qu'un profil partiel.
- Aucun de ces seuils n'est calibré : le rejeu de vos enregistrements dira combien d'événements
  chacun produit ; la validation statistique dira s'ils servent à quelque chose.

## 29. Delta sans progression du prix (ajouté le 2026-12-09)

Exemple du cahier (détection des contradictions) : « CVD positif mais échec de progression du prix ».
Mesuré barre par barre : delta de la barre (achats agressifs moins ventes agressives, côté fourni par
Quantower) et variation de la clôture par rapport à l'ouverture de la même barre (prix des
transactions). Événement `DELTA_SANS_PROGRESSION` (fait observé, sens `ACHAT` si le delta est
positif, `VENTE` sinon) quand :

- `|delta| >= reaction.delta_multiple` x la médiane des `|delta|` des `baseline_bars` barres
  précédentes au côté agresseur complet (référence pleine, médiane > 0) ;
- et la clôture n'a pas progressé dans le sens du delta : `clôture - ouverture <= 0` pour un delta
  positif, `>= 0` pour un delta négatif. Aucun seuil de progression : la moindre progression suffit
  à écarter l'événement.

Exige le côté agresseur de chaque transaction (comme le delta). Le moteur de contradictions le lit
comme une contradiction entre le flux agressif et le prix (`docs/formulas/contradictions_v1.md`).

## 30. Déséquilibre du carnet sans réaction du prix (ajouté le 2026-12-09, règle corrigée le 2026-12-10)

Exemple du cahier : « Déséquilibre DOM important sans réaction du prix ». Mesure : le déséquilibre
de profondeur moyen de la barre, `desequilibre_moyen_barre` = moyenne, sur les instantanés du carnet
de Quantower reçus dans la barre, de (bid - ask) / (bid + ask) sur les `book_levels` meilleurs
niveaux (le même que §21), comparé à la variation du prix moyen (milieu du meilleur bid et du
meilleur ask) sur la barre, `variation_prix_moyen_ticks` (`mid_change_half_ticks` / 2).

Événement `PRESSION_SANS_REACTION` (fait observé, sens `BID` si le déséquilibre est positif, `ASK`
sinon) quand : la barre a au moins `dom.min_snapshots` instantanés et aucun écart de prix (§16) ;
la référence, médiane de |`desequilibre_moyen_barre`| sur les `baseline_bars` barres précédentes
lues de la même façon, est complète et non nulle (`reference_mediane_desequilibre_absolu`) ;
|déséquilibre| `>= dom.pressure_multiple x` référence (le seuil de la pression du carnet, §18, comme
la règle d'origine) ; et le prix moyen n'a pas varié vers le
côté le plus chargé : variation `<= 0` pour un déséquilibre positif, `>= 0` pour un déséquilibre
négatif. Faits : `desequilibre_moyen_barre`, `variation_prix_moyen_ticks`, `instantanes_lus`,
`reference_mediane_desequilibre_absolu`, `rapport_a_la_reference`. Liquidité affichée, jamais
garantie : un déséquilibre affiché peut être retiré avant d'être exécuté.

## 31. Correction du 2026-12-10 : ce qui a changé et pourquoi

Les deux règles d'origine ne pouvaient pas produire d'événement sur ES ; elles ont été corrigées le
2026-12-10, avant tout résultat de configuration jugé, sans lien avec un résultat de trading.

* Retrait de liquidité (§7). Règle d'origine : `retrait_net_estime >= withdrawal_multiple x` la
  médiane de |`retrait_net_estime`|. Sur ES, presque chaque barre ajoute plus de liquidité près du
  meilleur prix qu'elle n'en annule (ce qui est exécuté est remplacé) : le retrait net estimé est
  négatif, de l'ordre du volume exécuté, et la condition n'était pratiquement jamais remplie. Règle
  corrigée : annulations estimées inhabituelles **et** liquidité affichée en baisse.
* Sans réaction du prix (§30). Règle d'origine : OFI inhabituel sans variation du prix moyen dans son
  sens. L'OFI et la variation du prix moyen sont mesurés sur les mêmes mises à jour des meilleurs
  prix ; un changement de meilleur prix entre dans l'OFI avec toute la quantité affichée : un OFI
  inhabituel va presque toujours avec une variation dans son sens. Règle corrigée : déséquilibre de
  profondeur moyen inhabituel (DOM), comme l'exemple du cahier. La pression du carnet (§18,
  `PRESSION_CARNET`) ne change pas.

Mêmes paramètres et même identifiant de formule : l'empreinte des tables de fusion ne change pas.
Aucune fiche de configuration ne se déclenche sur ces deux événements : leurs positions et leurs
résultats ne changent pas. Une table refaite après la correction diffère d'une table plus ancienne
sur ces deux événements et sur les blocages du moteur de contradictions qui lisent
`PRESSION_SANS_REACTION` (mesurés à part) ; l'état du code d'un rejeu se lit dans l'historique Git.
