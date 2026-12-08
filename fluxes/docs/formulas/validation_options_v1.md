# Validation des moteurs options v1 sur vos réponses FederGEX réelles (`validation_options_v1`)

Commande : `fluxes valider options [--jour AAAA-MM-JJ] [--canaux SPX SPY] [--sans-fichier]`
Code : `src/fluxes/validation/federgex_checks.py` (règles, pur), `src/fluxes/runtime/validation_runs.py` (lecture
de l'archive, fichiers). Tests : `tests/unit/test_validation_options.py` (réponses SYNTHETIC_TEST, dont certaines
rendues incohérentes exprès pour voir chaque règle échouer).

## 1. Ce que fait la commande

Elle relit les réponses FederGEX archivées (un jour d'archive, ou tous), dans l'ordre de réception. Elle les donne
au même moniteur de fraîcheur et aux mêmes moteurs options (4.1, 4.2, 4.3) que le suivi en direct et le rejeu.
Elle répond à quatre questions :

1. **horodatages** : les heures du fournisseur sont-elles cohérentes entre elles et avec la réception (heure du
   PC) ?
2. **fraîcheur** : quelle part de la séance régulière avait une valeur utilisable, et où sont les trous ?
3. **changements de régime** : combien de fois le côté du spot (face au zéro gamma et aux niveaux majeurs) et le
   signe des expositions nettes (GEX volume, GEX OI, DEX, Vanna, Charm) changent-ils ? La commande compte ces
   changements bruts, d'une réponse utilisable à la suivante, et confirmés par les moteurs. Elle mesure aussi
   combien de temps dure un état confirmé.
4. **déterminisme** : deux lectures des mêmes réponses donnent-elles les mêmes verdicts, événements et états par
   minute ?

**Lecture seule.** Les profils de journée stockés sont lus comme référence (rangs des variations) et ne sont
jamais modifiés ; rien de ce que gardent les moteurs n'est écrit. On peut donc la relancer autant de fois que
nécessaire sans changer ce que feront le prochain rejeu ou le prochain suivi.

**Ce n'est pas une validation statistique.** Elle vérifie que les moteurs reçoivent des données cohérentes et
qu'ils se comportent comme décrit (docs/formulas/options_v1.md). Elle ne dit rien de la valeur prédictive d'un
événement : cela relève de la phase 6, hors échantillon.

## 2. Statuts

| Statut | Sens |
|---|---|
| `OK` | la règle a tenu pour chaque élément vérifié (réponse, bloc Greek, niveau d'impulsion) |
| `A_EXAMINER` | la règle a échoué au moins une fois ; les 5 premiers exemples sont donnés (heure de réception, écart). Rien n'est invalidé par ce statut seul : il montre où regarder |
| `INFO` | une mesure décrite (minimum, médiane, 90 % sous, maximum, nombre de mesures), jamais jugée |
| `NON_MESURABLE` | rien à quoi la règle ou la mesure s'applique (aucune réponse, aucune valeur) |

Aucun seuil n'est inventé pour l'occasion. Une règle porte sur un ordre de temps attendu : zéro tolérance, chaque
écart est montré. Une durée ou un compte est décrit sans jugement. Le 90e centile est pris au rang le plus proche
(`ceil(0,9 n)`).

## 3. Horodatages (par canal)

Notations : `T` = `timestamp` (heure du snapshot), `F` = `fetchedAt`, `A` = `age_ms`, `R` = réception par FLUXES
(heure du PC), `G` = `state.<bloc>.sourceTimestamp`, `Gr` = `state.<bloc>.receivedAt`,
`P` = `lastPulseTime` d'un niveau Flow ou Build doté d'un prix.

| Contrôle | Règle ou mesure | Pourquoi |
|---|---|---|
| `timestamp_present` | `T` lisible dans chaque réponse | sans `T`, aucune heure fournisseur |
| `fetchedAt_apres_timestamp` | `F >= T` | le système d'API ne peut pas récupérer un snapshot avant son calcul |
| `fetchedAt_moins_timestamp` | `F - T` (ms), INFO | délai de récupération, horloges du fournisseur seules |
| `reception_apres_timestamp` | `R >= T` | un écart négatif ne vient pas des données : l'horloge du PC retarde sur celle du fournisseur (déjà mesuré : au moins 0,22 s le 2026-12-04) |
| `reception_moins_timestamp` | `R - T` (ms), INFO | transport, attente du sondage et décalage de l'horloge du PC, mêlés |
| `reception_apres_fetchedAt` | `R >= F` | même raisonnement |
| `age_ms` | `A` (ms), INFO | âge annoncé |
| `age_ms_moins_fetchedAt` | `A - (F - T)` (ms), INFO | nul partout si `age_ms` mesure le délai de récupération ; sinon il mesure autre chose. Le sens exact n'est pas documenté par le fournisseur |
| `timestamp_ne_recule_pas` | `T` d'une réponse >= `T` de la précédente du même canal | une heure qui recule rend l'ordre des snapshots douteux |
| `timestamp_repete` | nombre de réponses au même `T` que la précédente, INFO | le même snapshot servi deux fois |
| `cadence_timestamp` | écart entre deux `T` successifs distincts (s), INFO | cadence vue par FLUXES, bornée par le sondage (5 s) |
| `session_id_egal_date` | `session_id` = date New York de `T`, pour `T` en séance régulière | cohérence du découpage en séances |
| `greeks_avant_snapshot` | `G <= T`, par bloc | attendu d'après les réponses observées (Greeks en retard de 2 à 6 s le 2026-12-03), non garanti par une documentation |
| `greeks_recus_apres_calcul` | `Gr >= G`, par bloc | un bloc reçu avant son calcul serait incohérent |
| `greeks_ne_reculent_pas` | `G` d'un bloc >= `G` du même bloc à la réponse précédente | idem `timestamp_ne_recule_pas` |
| `retard_greeks_<bloc>` | `T - G` (s), séance régulière, INFO | ancienneté des Greeks dans un snapshot |
| `impulsions_avant_snapshot` | `P <= T` pour chaque niveau Flow et Build doté d'un prix | une impulsion postérieure au snapshot serait incohérente |
| `impulsions_apres_snapshot` | `P - T` quand il est positif (ms), INFO | ampleur des écarts éventuels |

Le niveau Flow au prix 0, présent dans chaque réponse et inexpliqué, et la sentinelle `lastPulseTime = 0` ne sont
pas vérifiés (correspondance `federgex_snapshot_v1`).

## 4. Fraîcheur (par canal, séance régulière 09:30-16:00 New York, jours fériés non connus)

* `verdicts_seance` : verdicts du moniteur pendant la séance (FRAIS, INCHANGE, FIGE, PERIME, A_CONFIRMER,
  INVALIDE) et part des réponses utilisables (FRAIS ou INCHANGE). Les réponses hors séance et les réponses
  illisibles sont comptées à part.
* `raisons_non_utilisables` : causes les plus fréquentes des réponses non utilisables. Les nombres sont remplacés
  par `#` pour regrouper une même cause.
* `trous` : un **trou** est une période de séance sans réponse utilisable plus longue que l'âge maximal d'un
  snapshot (`max_snapshot_age_seconds`, 30 s, config/sources/federgex.yaml). Les moteurs n'ont alors aucune
  valeur fraîche. La période va de la dernière réponse utilisable (ou de l'ouverture) à la suivante (ou à la
  clôture, ou à la fin de l'archive). Le fichier des trous dit ce qui a été reçu entre-temps (verdicts) ou
  « aucune réponse archivée ».
* `couverture_<jour>` : première et dernière réponse utilisable de chaque séance.
* `minutes_fraiches` : minutes fermées par les moteurs dont la valeur vient d'une réponse utilisable de 30 s au
  plus, avant la fin de la minute (même règle que docs/formulas/options_v1.md §3), et causes des autres.
* `contenu_nouveau` : écart entre deux réponses au contenu nouveau (verdict FRAIS).
* `mouvement_spot` : variation absolue du spot d'une réponse utilisable à la suivante, dans l'échelle du canal
  (utile au moteur inter-marchés : ordre de grandeur du bruit d'alignement).

## 5. Changements de régime (par canal)

Séries suivies, avec les codes des événements des moteurs :

* `CROISEMENT_ZERO_GAMMA`, `CROISEMENT_MAJEUR_POSITIF`, `CROISEMENT_MAJEUR_NEGATIF` : côté du spot face au
  niveau (AU_DESSUS, AU_DESSOUS) ;
* `SIGNE_GEX_VOL`, `SIGNE_GEX_OI` (4.1), `SIGNE_DEX`, `SIGNE_VANNA`, `SIGNE_CHARM` (4.3) : signe de l'exposition
  nette (POSITIF, NEGATIF). La convention de signe du fournisseur n'est pas divulguée : aucun signe n'est lu
  comme une direction de marché.

Pour chaque série :

* **changements bruts** : nombre de fois où l'état d'une réponse utilisable diffère de celui de la réponse
  utilisable précédente. La série est interrompue par une valeur manquante, un trou ou un changement de séance
  (ce qui s'est passé entre-temps n'a pas été observé), comme dans les moteurs. Pour les Greeks, l'état brut
  ignore le contrôle d'âge du bloc que fait le moteur 4.3 ;
* **changements confirmés** : événements des moteurs. Un changement n'est annoncé qu'après 3 réponses
  utilisables de suite dans le nouvel état (`confirm_snapshots`). L'écart entre bruts et confirmés montre ce
  que filtre la confirmation ;
* **durée d'un état confirmé** : temps entre deux changements confirmés successifs de la même série dans la même
  séance. Le premier état d'une séance (commencé avant l'observation) et le dernier (interrompu par la clôture
  ou la fin des données) sont censurés et ne sont pas mesurés.

Le fichier des régimes liste chaque changement confirmé : nouvel état, heure de la réponse qui le confirme,
durée de l'état précédent, identifiant de l'événement (rejouable octet pour octet).

`evenements` compte aussi tous les événements des moteurs options sur ces réponses, NON VALIDÉS STATISTIQUEMENT.

## 6. Déterminisme

Deux passes complètes (moniteur et moteurs recréés, mêmes profils de référence) calculent une empreinte SHA-256.
Elle couvre le verdict de chaque réponse (heure de réception, heure du snapshot, empreinte du contenu,
raisons), puis chaque événement (identifiant, genre, heure, texte, qualité), chaque état par minute (valeurs,
raisons, rangs) et chaque journée fermée, dans l'ordre. `deux_passes_identiques` est OK si les deux empreintes
et les deux comptes d'éléments sont égaux.

## 7. Fichiers (reports/validation/, ignorés par Git)

* `options_<jour|tout>.txt` : le rapport détaillé (ce que mesure chaque contrôle) ;
* `options_<jour|tout>_controles.csv` : un contrôle par ligne (canal, thème, code, statut, valeur, détail,
  exemples) ;
* `options_<jour|tout>_trous.csv` : un trou par ligne ;
* `options_<jour|tout>_regimes.csv` : un changement confirmé par ligne.

La console affiche une version compacte (statut, contrôle, valeur, exemples), facile à copier. Ces fichiers et
ces lignes décrivent vos données FederGEX : usage personnel, ne pas les publier ni les redistribuer.

## 8. Limites

* Les sens de `age_ms`, `receivedAt` et `lastPulseTime` ne sont pas documentés : les règles qui les utilisent
  portent sur des ordres attendus, et un A_EXAMINER peut venir d'une convention du fournisseur plutôt que d'une
  erreur. On le tranche en regardant les exemples, puis, au besoin, en posant la question au support FederGEX.
* Toute comparaison avec la réception (`R`) inclut le décalage de l'horloge du PC. Seules les comparaisons entre
  heures du fournisseur en sont indépendantes.
* La séance régulière ne connaît pas les jours fériés ni les fermetures anticipées : une journée de séance
  réduite montre un trou jusqu'à 16:00.
* Le jour d'archive (`--jour`) est un jour UTC (dossiers de l'archive), comme pour `fluxes federgex rejouer`.
