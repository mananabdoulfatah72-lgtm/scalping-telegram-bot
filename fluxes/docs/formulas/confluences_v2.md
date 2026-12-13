# Confluences gelées v2 : événements options gelables, position jugée figée au gel

**Statut : PROTOCOLE PROVISOIRE, aucune confluence v2 évaluée sur des données réelles à ce jour.**

Le protocole v2 complète le v1 (`confluences_v1.md`) sans rien en retirer. Le gel scellé et chaîné, le
jugement sur les seules séances après le gel, la comparaison à l'absence et à chaque condition retirée, le
tirage par jour, la correction de Holm et les verdicts restent les mêmes. Trois choses changent :

1. un **événement des moteurs options** (4.1 à 4.3) d'un canal FederGEX peut être une condition ;
2. la **position jugée** (1 MES, ses coûts, son stop de risque) est figée au gel avec la confluence ;
3. `fluxes laboratoire` écrit ses hypothèses PROMETTEUSE (exploratoires) **au format du gel**
   (`a_geler.yaml`).

- Code : `src/fluxes/validation/confluences.py` (identifiant `confluences_v2`, `options_event_test`,
  `PositionPricing`) ; position : `src/fluxes/multi_horizon/position.py` ; genres d'événements :
  `src/fluxes/options/engine.py` (`event_kinds`) ; candidates du laboratoire :
  `src/fluxes/discovery/lab_render.py` (`freeze_candidates`).
- Tests : `tests/unit/test_confluences_v2.py`. Tout événement émis dans les tests des moteurs options
  (`tests/unit/test_options.py`) est aussi vérifié contre la liste des genres gelables.

## 1. Compatibilité

- Tout nouveau gel suit v2 : `"formule": "confluences_v2"` dans le registre.
- Une ligne gelée sous v1 garde son protocole. Son sceau est inchangé (vérifié par un test contre un sceau
  calculé par la version d'avant v2), et elle est toujours jugée sur les résultats propres de ses lignes.
- Une confluence v1 réécrite telle quelle (sans `position`) est reconnue « Déjà gelée, inchangée ». Avec
  une position, c'est une autre confluence : elle demande un nouvel identifiant.
- Le registre refuse une ligne :
  * v1 qui porte une position ;
  * v2 sans sa position jugée, ou dont le contrat diffère de `position` ;
  * d'un protocole inconnu ;
  * dont la position a été modifiée après le gel (le sceau la couvre).

## 2. Un événement options comme condition

Il s'écrit `moteur CANAL/GENRE` ou `moteur CANAL/GENRE/SENS` :

- moteur : `options` (4.1), `gamma` (4.2) ou `greeks` (4.3) ;
- canal : un canal que FLUXES suit (`config/sources/federgex.yaml`, `channels.enabled` : SPX, SPY). Un
  canal jamais interrogé est refusé, car son événement ne pourrait jamais être connu absent ;
- genre et sens : la liste propre des moteurs (`event_kinds`). Un genre ou un sens inconnu est refusé au
  gel, avec la liste des possibles. Un genre sans sens s'écrit sans le troisième champ.

| Moteur | Genres | Sens |
|---|---|---|
| options | CROISEMENT_ZERO_GAMMA, CROISEMENT_MAJEUR_POSITIF, CROISEMENT_MAJEUR_NEGATIF | HAUSSE, BAISSE |
| options | NIVEAU_DEPLACE_MAJEUR_POSITIF, NIVEAU_DEPLACE_MAJEUR_NEGATIF | HAUSSE, BAISSE |
| options | SIGNE_GEX_VOL_POSITIF / _NEGATIF, SIGNE_GEX_OI_POSITIF / _NEGATIF | aucun |
| gamma | PULSATION_FLOW_ / PULSATION_BUILD_ + AJOUT, RETRAIT, NON_CLASSEE | aucun |
| greeks | SIGNE_DEX_, SIGNE_VANNA_, SIGNE_CHARM_ + POSITIF, NEGATIF | aucun |
| greeks | EXTREME_DEPLACE_ + DEX, VANNA, CHARM + _POSITIF, _NEGATIF | HAUSSE, BAISSE |
| les trois | VARIATION_<série>_<5MIN, 15MIN, SEANCE> | HAUSSE, BAISSE |
| les trois | INHABITUEL_<série>_<HAUT, BAS> | aucun |

### 2.1 Exemple de définition exacte : SIGNE_DEX_NEGATIF (greeks)

Cette définition vaut pour SIGNE_DEX_*, SIGNE_VANNA_* et SIGNE_CHARM_*, sur SPX comme sur SPY.

- **Champ lu.** `state.delta.summary.net` de la réponse FederGEX du canal (`state.vanna...` pour VANNA,
  `state.charm...` pour CHARM). C'est un champ brut de l'API, jamais recalculé. Le fournisseur ne divulgue
  pas sa convention de signe : aucune direction de marché n'en est déduite.
- **Réponse utilisable.** Elle remplit quatre conditions :
  * le contrôle qualité FederGEX la juge OK ;
  * elle est reçue pendant la séance régulière, 09:30–16:00 New York (15:30–22:00 Paris) ;
  * elle n'est pas reçue avant une réponse déjà lue ;
  * le bloc grec a au plus 30 s à la réception (`max_snapshot_age_seconds`). Sinon le signe de cette
    réponse est inconnu.
- **Signe.** +1 ou −1. Une valeur nulle ou absente est un signe inconnu, qui interrompt la confirmation en
  cours.
- **Confirmation.** Le nouveau signe doit tenir sur 3 réponses utilisables consécutives
  (`confirm_snapshots: 3`, environ 15 s à la cadence de 5 s).
- **Remises à zéro.** Le premier signe connu d'une séance est une base, jamais un changement. Elle est
  aussi refaite :
  * après un trou de plus de 30 s entre deux réponses utilisables ;
  * à l'ouverture d'une séance.
- **Heure de l'événement.** L'heure de réception, sur le PC, de la 3e réponse qui confirme.
- **Conséquence.** En suivi continu, SIGNE_DEX_NEGATIF et SIGNE_DEX_POSITIF alternent : ce sont les deux
  sens d'un même processus de changement de signe. Deux événements de même sens à la suite supposent une
  remise à zéro entre eux. Ils restent **deux hypothèses distinctes**, gelées et jugées séparément, jamais
  fusionnées. Le laboratoire vérifie cette alternance sur vos tables et compare les deux sens : rapport
  `7_transitions.md`, méthode dans `laboratoire_v1.md` §12.

### 2.2 Rattachement à une barre et délais

- L'événement appartient à la barre ES de 60 s dont la fenêtre contient sa réception : de la fin de la
  barre précédente (exclue) à la fin de la barre (incluse). Un événement reçu avant la première barre du
  contrat n'est donné à aucune.
- La barre est connue à sa fin + 2 s (délai de clôture de l'order flow, `close_grace_ns`). L'entrée se fait au premier échange au moins 5 s
  plus tard (`reaction_seconds`, ordre au marché). Les résultats de chaque horizon partent de cette
  entrée (`resultats_futurs_v1.md`).
- L'événement est donc toujours reçu avant l'entrée : de 7 s à 67 s avant, plus l'attente du premier
  échange.

### 2.3 Présent, absent ou inconnu (fraîcheur)

- **Présent.** Un événement du même canal et du même genre (et du sens, s'il est nommé) est reçu pendant
  la barre, sur des données de qualité OK.
- **Inconnu (la barre n'entre dans aucun groupe).** Dans l'un de ces cas :
  * il n'est vu que sur des données dégradées ;
  * les moteurs options sont arrêtés sur la barre ;
  * le contexte options n'est pas frais à la clôture.
- **Absent.** Seulement si `options_fraicheur = OK` à la fin de la barre : le canal de contexte
  (`config/options.yaml`, SPX) avait un état frais dans la dernière minute close par la fin de la barre.
- **Limite écrite.** Les événements SPY sont supposés suivis quand le contexte SPX est frais : SPY est
  collecté par le même processus, aux mêmes sondages. Un contexte SPY par barre remplacera cette
  hypothèse.
- Le laboratoire lit les événements options par cette même fonction (`options_event_test`). Ce que le
  laboratoire a décrit est exactement ce que le gel juge.

## 3. La position jugée, figée au gel

- `position:` est le contrat dont le résultat est jugé. Sans elle, c'est la position de
  `config/decouverte.yaml` (MES). `instrument:` reste celui des barres qui datent les conditions et
  l'entrée (ES).
- Au gel, FLUXES écrit dans le registre (`position_jugee`, couvert par le sceau) :
  * le contrat et le modèle de coûts ;
  * la commission aller-retour et le glissement par côté ;
  * la valeur du tick et le type d'ordre ;
  * le stop de risque, en ticks : le plus large dont la perte, coûts compris, reste dans le risque maximal
    par position de la politique de risque, soit 250 $. Pour 1 MES à 1,02 $ et 1 tick par côté :
    197 ticks.

  Un changement ultérieur des coûts ou de la politique de risque ne change jamais une confluence gelée.
- **Résultat.** La fonction `outcome` est la même que celle de la découverte, du laboratoire et des
  configurations :
  * le mouvement en ticks des lignes (ES et MES ont la même grille de 0,25 point) ;
  * gain = ± mouvement − 2 × glissement, multiplié par la valeur du tick, moins la commission ;
  * si l'excursion défavorable de la fenêtre atteint le stop, la sortie se fait au stop. C'est la lecture
    pessimiste, car l'ordre des extrêmes n'est pas connu.
- **Exemples.**
  * Vente, ES en baisse de 8 ticks : (8 − 2) × 1,25 − 1,02 = +6,48 $.
  * Stop atteint : (−197 − 2) × 1,25 − 1,02 = −249,77 $.

## 4. Empreinte des paramètres

Seules comptent les lignes écrites avec la même empreinte des paramètres qu'au gel. L'empreinte couvre :
- les versions des formules ;
- la barre et le délai de clôture ;
- les paramètres de l'order flow, de la structure, de la volatilité, des options et de l'intermarché ;
- les horizons et les coûts.

Le test `test_the_shipped_specs_are_accepted_sealed_and_written_for_the_current_engines` échoue au moindre
changement de cette empreinte. Un tel changement se fait donc en connaissance de cause (nouvelles versions,
nouveau gel), jamais par accident. Gelez avec la version du code qui écrira les tables des séances
suivantes.

## 5. Depuis le laboratoire

`uv run fluxes laboratoire` écrit `a_geler.yaml` dans son dossier de rapports quand il trouve des
hypothèses PROMETTEUSE qu'une confluence peut nommer : un état, un événement du flux ES ou un événement
options, jamais une configuration A à F.

- **Une confluence par condition, sens et horizon.** Deux événements, ou les deux sens d'un même
  événement, ne sont jamais fusionnés.
- **Identifiant lisible et stable.** Par exemple `SPY-SIGNE-DEX-NEGATIF-VENTE-5MIN-` suivi de 6 caractères
  d'empreinte. L'identifiant et le texte ne dépendent que de la condition, du sens et de l'horizon. Une
  exécution ultérieure redonne donc le même contenu, et un second gel répond « Déjà gelée, inchangée ».
- Chaque hypothèse porte en commentaire ce qui a été observé (EXPLORATOIRE) et si son score dépasse le
  meilleur score du hasard.

Relisez le fichier, retirez ce que vous ne voulez pas juger, puis gelez avec `--fichier`.

## 6. Commandes

```bash
uv run fluxes laboratoire
```

```bash
uv run fluxes confluences geler --fichier reports\laboratoire\<horodatage>\a_geler.yaml
```

Après les séances suivantes, rejouez-les avec leurs résultats :

```bash
uv run fluxes orderflow rejouer --resultats --resume
```

Puis évaluez :

```bash
uv run fluxes confluences evaluer
```

Seules les séances des jours **après** le jour du gel (date de New York) comptent, et seulement les
`jours_evaluation` premières (20 par défaut). Avant, le verdict est EN_ATTENTE.

## 7. Limites

- Le jugement compare la barre avec l'événement aux barres sans lui des mêmes séances, à toutes les
  heures. Il ne contrôle pas la période de la journée, que le laboratoire, lui, contrôle. Le mode ombre
  ajoutera ce contrôle.
- L'hypothèse SPY de la section 2.3.
- L'ordre des extrêmes n'est pas connu : le stop est supposé atteint d'abord.
- L'heure d'un événement est celle de la réception sur le PC. La latence du fournisseur est donc incluse,
  comme en direct.
- Le meilleur verdict reste SUPÉRIEURE HORS ÉCHANTILLON, jamais « rentable ». Le chemin reste le même :
  gel, puis jugement hors échantillon, puis mode ombre, puis 1 MES avec un risque d'au plus 250 $.
  L'exécution reste manuelle.
