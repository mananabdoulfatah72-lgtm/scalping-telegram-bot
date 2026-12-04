# Order flow v1 : méthode, formules, unités, limites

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

`RETRAIT_LIQUIDITE`, nature **estimation**, quand, pour un côté :
`retrait_net_estime >= withdrawal_min` (contrats, par racine) **et**
`retrait_net_estime >= withdrawal_multiple x reference_mediane_retrait_net_absolu`, où la référence
est la médiane des valeurs absolues de `retrait_net_estime` de ce côté sur les `baseline_bars`
barres précédentes au flux du carnet complet. Pas d'événement tant que la référence n'a pas ses
`baseline_bars` barres.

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
| | `reference_mediane_retrait_net_absolu` | contrats | calculé |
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
