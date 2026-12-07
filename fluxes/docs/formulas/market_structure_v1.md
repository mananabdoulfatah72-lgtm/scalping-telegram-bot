# Structure de marché v1 : méthode, formules, unités, limites

**Statut : NON VALIDÉ STATISTIQUEMENT.** Les paramètres de `config/market_structure.yaml` sont des
valeurs de départ ; ils se calibrent sur des rejeux réels (tests de sensibilité), jamais sur un
réglage visuel de plateforme. Chaque événement porte la mention « NON VALIDÉ STATISTIQUEMENT ».

- Code : `src/fluxes/market_structure/engine.py` (identifiant de formule `market_structure_v1`,
  cité par chaque fait calculé) ; rendu : `render.py` ; résumés de journée sur disque : `store.py`.
- Entrées : les barres order flow fermées (`src/fluxes/orderflow/bars.py`), construites à l'heure
  source des messages de la passerelle Quantower (connexion Rithmic). Un rejeu de l'archive donne
  donc les mêmes résultats que le direct.
- Sorties : lignes `STRUCTURE` à l'écran pendant `fluxes orderflow suivre` (donc pendant
  `fluxes seance`) et `fluxes orderflow rejouer` ; fichier `reports/structure/structure_direct_<suivi>.jsonl`
  ou `structure_rejeu_<…>.jsonl` (usage personnel, ne pas publier) ; section « Structure de marché
  v1 » du bilan ; résumés de journée dans `data/analytics/live/market_structure/jours/`.
- Isolation : une erreur interne arrête la structure de marché seule, une fois, en le disant ; les
  barres, l'analyse order flow et l'enregistrement brut continuent.
- Aucune de ces analyses ne déclenche quoi que ce soit : FLUXES ne passe, ne modifie ni n'annule
  aucun ordre.

## 1. Correspondance avec le cahier des charges (4.5)

| Élément du cahier | Où | Section |
|---|---|---|
| Ouverture de séance | niveau `seance.ouverture`, événement NIVEAU | 3.1 |
| Plus haut et plus bas de séance | niveaux `seance.haut`, `seance.bas` (en cours, puis résumé de journée) | 3.2 |
| Plus haut et plus bas de la veille | niveaux `veille.haut`, `veille.bas` (et `veille.dernier`) | 3.4 |
| Plus haut et plus bas overnight | niveaux `nuit.haut`, `nuit.bas` | 3.3 |
| Opening Range | niveaux `or<m>.haut`, `or<m>.bas` pour chaque fenêtre de `opening_range_minutes` | 3.5 |
| VWAP | VWAP de séance, écart-type pondéré, bandes | 4 |
| Écarts à la VWAP | écart de la clôture en ticks et en écarts-types | 4 |
| Sommets et creux | événements SOMMET, CREUX | 5 |
| Higher Highs et Lower Lows | étiquettes HH / LH / EH et HL / LL / EL | 5 |
| Break of Structure | événement BOS | 6 |
| Market Structure Shift | événement MSS | 6 |
| Breakouts | événements CASSURE, SORTIE_CONSOLIDATION | 7 |
| Faux breakouts | événements FAUSSE_CASSURE (et CASSURE_TENUE, CASSURE_INDETERMINEE) | 7 |
| Consolidations | événement CONSOLIDATION | 8 |
| Expansion de range | événements EXPANSION_BARRE, EXPANSION_SEANCE | 9 |
| Régimes directionnels et rotationnels | événement REGIME, état `regime` | 10 |
| Règles de calcul documentées | ce document | — |

## 2. Entrées, barres et continuité

| Entrée | Définition | Provenance |
|---|---|---|
| ouverture `O`, haut `H`, bas `L`, clôture `C` | premier prix, extrêmes et dernier prix des transactions de la barre | prix fournis, en ticks |
| volume à un prix `v(p)` | volume total des transactions au prix `p` dans la barre (footprint, côté agresseur compris ou non) | somme FLUXES de tailles fournies |

Prix en ticks de l'instrument, affichés en points ; distances en ticks.

**Barre complète** (pour la structure) : aucune transaction de la période ne manque. Les lacunes qui
rendent une barre incomplète sont celles du contenu order flow (barre partielle, qualité PÉRIMÉ /
INCONNU / INVALIDE / DÉCONNECTÉ, message perdu, passerelle ou connexion interrompue, transaction
écartée, transaction sans heure source), **sauf** le côté agresseur non fourni : le prix et la taille
d'une telle transaction sont connus, la structure n'en a pas besoin.

**Minute sans transaction** : une barre complète sans aucune transaction n'est pas un trou ; elle
n'a ni clôture ni extrême et n'entre dans aucune fenêtre de barres (pivots, consolidation, régime,
suivi de cassure), sans interrompre leur continuité.

**Rupture de continuité** : un trou entre deux barres (aucune barre reçue pour une période) ou une
barre incomplète. Ce qui repose sur des barres consécutives repart de zéro : pivots en cours, suivis
de cassure (déclarés indéterminés, avec la raison), consolidation en cours, fenêtre du régime, et la
structure (tendance indéterminée, derniers sommet et creux non utilisables pour un BOS / MSS). Le
premier BOS suivant le dit : « première cassure depuis la remise à zéro de la structure (raison) ».
Raison : des sommets ou des creux ont pu se former et des niveaux se casser sans être observés ;
rien n'est déduit de données manquantes.

**Journée de trading** : CME, de 17:00 à 16:00 (heure de Chicago) ; séance régulière (RTH)
08:30-15:00 Chicago = 09:30-16:00 New York ; nuit = du début de la journée à l'ouverture régulière ;
après séance = de 15:00 à 16:00 Chicago (`config/sessions.yaml`). Tout l'état de la structure est
remis à zéro à chaque nouvelle journée. Le calendrier des jours fériés n'est pas connu de FLUXES.

## 3. Niveaux du jour et de la veille

**Couverture** d'un niveau calculé sur une fenêtre `[début, fin)` :

- COMPLETE : les barres couvrent toute la fenêtre (jusqu'à la barre courante pour un niveau en
  cours), sans trou, toutes complètes, aucune à cheval sur une limite ;
- PARTIAL : une valeur existe mais une de ces conditions manque ; la note dit laquelle
  (« enregistrement commencé à 09:20:00 », « 1 trou(s) entre les barres », « 2 barre(s) aux
  transactions incomplètes », « aucune barre après 15:42:00 »…) ;
- UNAVAILABLE : aucune valeur ; la note dit pourquoi. Jamais de valeur devinée.

### 3.1 Ouverture de séance

Premier prix de la première barre de la séance régulière ayant des transactions.

- COMPLETE si la première barre reçue commence exactement à 09:30 New York et que les barres sont
  complètes et contiguës jusqu'à la première transaction ;
- PARTIAL si la première barre commence à l'ouverture mais qu'une barre jusque-là est incomplète
  (la vraie première transaction a pu être perdue) ;
- UNAVAILABLE si l'enregistrement a commencé après l'ouverture (« enregistrement de la séance
  commencé à 10:00:00, après l'ouverture ») ou si la première barre chevauche l'ouverture.

### 3.2 Plus haut, plus bas et dernier prix de séance

Extrêmes des transactions depuis 09:30 New York, mis à jour à chaque barre, avec la barre où chacun
a été traité. À la fin de la journée, ils passent dans le résumé de journée avec leur couverture
sur toute la séance (09:30-16:00).

Le dernier prix est celui de la dernière transaction de 09:30-16:00. Sa couverture ne dépend que de
la fin de la séance : COMPLETE si, depuis la barre de cette transaction (comprise) jusqu'à 16:00,
les barres sont contiguës, complètes, et qu'aucune n'est à cheval sur 16:00. Ce qui précède cette
barre ne peut pas le changer : un enregistrement commencé après l'ouverture laisse le dernier prix
complet, alors que le plus haut et le plus bas restent partiels. Sinon PARTIAL : « 1 trou(s) après
la dernière transaction », « 1 barre(s) aux transactions incomplètes depuis la dernière
transaction », « aucune barre après 15:42:00 ».

### 3.3 Plus haut et plus bas de la nuit

Extrêmes des transactions de la nuit `[début de la journée, 09:30 New York)`. Connus à l'ouverture
régulière : annoncés par l'événement NIVEAU de la première barre de séance, utilisables pour les
cassures à partir de cette barre.

### 3.4 Plus haut, plus bas et dernier prix de la veille

Tirés du **résumé de journée** de la séance précédente enregistrée pour le même contrat (section 11)
— jamais d'un autre contrat (ESZ6 et ESH7 n'ont pas les mêmes prix). Annoncés par l'événement
NIVEAU de la première barre de la journée.

- Aucune séance précédente enregistrée : UNAVAILABLE (« aucune séance précédente enregistrée pour
  ce contrat »).
- Le niveau de la veille était partiel : PARTIAL, avec sa note préfixée par « séance du AAAA-MM-JJ ».
- Des jours ouvrés (lundi-vendredi) sans résumé séparent cette séance du jour courant : PARTIAL,
  « N jour(s) ouvré(s) sans séance enregistrée depuis (jour férié ou séance non enregistrée) ». Le
  week-end n'est pas compté.

Le dernier prix est celui de la dernière transaction de la séance régulière enregistrée, **pas** le
prix de règlement (settlement) de la bourse, que le flux ne donne pas.

### 3.5 Opening ranges

Pour chaque `m` de `opening_range_minutes` (départ : 5, 15, 30, 60) : extrêmes des transactions de
`[09:30, 09:30 + m min)`. Annoncés à la fin de la fenêtre (événement NIVEAU, regroupant les fenêtres
qui se terminent à la même barre), utilisables pour les cassures à partir de la barre suivante.

## 4. VWAP de séance et écarts

Ancrée à 09:30 New York, sur **chaque prix traité** de la séance (footprint), avec des sommes
entières exactes :

    V = Σ v(p)          S1 = Σ p · v(p)          S2 = Σ p² · v(p)
    VWAP = S1 / V
    σ = sqrt( (S2 · V − S1²) / V² )              (écart-type des prix pondéré par le volume)
    bande k = VWAP ± k · σ                       pour chaque k de vwap.bands_sigma (départ : 1 et 2)

- Écart de la clôture à la VWAP (séance régulière, barre complète avec transactions) :
  `C − VWAP` en ticks, et `(C − VWAP) / σ` en écarts-types (absent si σ = 0).
- Couverture : comme un niveau (section 3) ; avant 09:30 : UNAVAILABLE (« séance régulière pas
  encore ouverte »). Après 16:00 New York la VWAP de la séance reste celle de la clôture.
- Les volumes de la nuit n'y entrent pas.

## 5. Sommets, creux et leurs étiquettes

Pivot de `k = swings.pivot_bars` barres (départ : 3), sur `2k + 1` barres complètes consécutives
avec transactions, la barre du milieu étant `m` :

    sommet : H(m) > H(i) pour les k barres avant, et H(m) ≥ H(i) pour les k barres après
    creux  : L(m) < L(i) pour les k barres avant, et L(m) ≤ L(i) pour les k barres après

(L'inégalité stricte avant / large après retient la première barre d'un plateau.) Le sommet ou le
creux n'est **connu** qu'à la fin de la `k`-ième barre qui le suit : l'événement porte cette heure,
jamais celle de l'extrême.

Étiquette contre le sommet (le creux) précédent de la journée : HH / LH / EH (plus haut, plus bas,
égal) ; HL / LL / EL pour les creux. Le premier de la journée n'en a pas. La comparaison peut
enjamber une rupture de continuité : c'est la comparaison de deux prix observés, sans plus.

## 6. Break of Structure et Market Structure Shift

État de la structure : HAUSSIERE, BAISSIERE ou INDETERMINEE (début de journée, après une rupture).
À chaque clôture `C` d'une barre complète :

- `C` > dernier sommet confirmé non encore cassé → cassure haussière ;
- sinon `C` < dernier creux confirmé non encore cassé → cassure baissière.

Une cassure dans le sens de la structure, ou depuis INDETERMINEE, est un **BOS** (la première fixe le
sens) ; contre la structure, c'est un **MSS** (la structure change de sens). Le sommet ou le creux
cassé est consommé : il ne sert plus jusqu'à la confirmation d'un nouveau. Faits : clôture, niveau
cassé (points), dépassement (ticks).

## 7. Cassures de niveaux et leur suivi

**Niveaux de référence** à la barre `t` (chacun connu avant `t`) : plus haut et plus bas de la
veille (dès le début de la journée), plus haut et plus bas de la nuit (dès l'ouverture régulière),
haut et bas de chaque opening range terminée, haut et bas de la consolidation en cours. Les niveaux
indisponibles sont ignorés ; un niveau partiel est utilisé et rend l'événement DÉGRADÉ (raison
écrite).

**Cassure** : deux clôtures consécutives de barres complètes avec transactions, la précédente
`C(t−1)` et la courante `C(t)`, de part et d'autre du niveau `N` :

    haussière : C(t−1) ≤ N < C(t)          baissière : C(t−1) ≥ N > C(t)

Les niveaux au même prix cassés dans le même sens forment un seul événement (« plus haut de la nuit
et haut de l'opening range 5 min »). Une cassure du haut ou du bas de la consolidation est une
SORTIE_CONSOLIDATION (la zone est alors abandonnée).

**Suivi** sur les `breakout.confirm_bars` clôtures suivantes (départ : 3) :

- une clôture revenue du côté d'origine **ou au niveau** (`C ≤ N` après une cassure haussière,
  `C ≥ N` après une baissière) → FAUSSE_CASSURE, à la clôture n° i ;
- aucune → CASSURE_TENUE à la dernière ;
- rupture de continuité, fin de la journée ou fin du flux avant la fin → CASSURE_INDETERMINEE, avec
  la raison ; aucune conclusion n'est tirée.

Un niveau déjà suivi dans le même sens n'ouvre pas de nouveau suivi. Une fausse cassure qui clôture
de l'autre côté du niveau est aussi une cassure dans l'autre sens : les deux sont écrites.

## 8. Consolidations

Étendue vraie d'une barre complète avec transactions : `TR = max(H, C(t−1)) − min(L, C(t−1))`
(`H − L` sans clôture précédente utilisable). **Étendue de référence** à un instant : médiane des TR
des `reference_bars` (départ : 20) barres complètes avec transactions précédentes de la journée ;
indisponible tant qu'il n'y en a pas autant.

Consolidation : les `consolidation.bars` (départ : 10) dernières barres complètes consécutives tiennent
dans une hauteur `max(H) − min(L) ≤ consolidation.max_range_ref × référence` (départ : 2), la
référence étant celle d'avant la première barre de la fenêtre. La zone est figée à sa détection et
reste jusqu'à une clôture hors de la zone (section 7), une rupture de continuité ou la fin de la
journée ; aucune nouvelle consolidation n'est cherchée tant qu'elle existe.

## 9. Expansion de range

- **Barre** : `TR ≥ range_expansion.bar_multiple × référence` (départ : 2,5), la référence excluant
  la barre elle-même. Le texte donne le sens de la barre (clôture contre ouverture).
- **Séance** : étendue de la séance régulière en cours `≥ range_expansion.day_multiple ×` médiane des
  étendues des `day_history` dernières séances **complètes** enregistrées (départ : 1 × la médiane de
  20 séances au plus), à condition d'en avoir au moins `day_min_history` (départ : 5). Un événement
  par journée au plus. L'état donne à chaque barre le rapport étendue en cours / médiane. Une séance
  en cours partielle ne peut que sous-estimer son étendue : l'événement est alors DÉGRADÉ.

## 10. Régimes directionnels et rotationnels

Rendement d'efficacité (Kaufman) des clôtures de `regime.window_bars + 1` barres complètes
consécutives (départ : 30 barres) :

    ER = |C(dernière) − C(première)| / Σ |C(i) − C(i−1)|

- `ER ≥ directional_min_er` (départ : 0,5) → DIRECTIONNEL ;
- `ER ≤ rotational_max_er` (départ : 0,2) → ROTATIONNEL ;
- entre les deux → INTERMEDIAIRE ; aucun mouvement (dénominateur nul) → INDISPONIBLE.

Un événement REGIME à chaque changement de classement, avec déplacement net, trajet, ER et, si la
VWAP de séance existait à chaque clôture de la fenêtre, le nombre de croisements de la VWAP
(changements de côté de la clôture, les clôtures égales à la VWAP ignorées).

## 11. Résumé de journée

À la fin de chaque journée de trading (première barre de la journée suivante, ou fin du flux), un
résumé par contrat : ouverture, plus haut, plus bas et dernier prix de la séance régulière, plus haut
et plus bas de la nuit, chacun avec sa couverture sur sa fenêtre entière (ainsi une séance arrêtée à
15:42 est PARTIAL : « aucune barre après 15:42:00 »). L'étendue de séance n'est retenue pour les
comparaisons (section 9) que si plus haut et plus bas sont COMPLETE.

Stockage : `data/analytics/live/market_structure/jours/<CONTRAT>_<AAAA-MM-JJ>.json` pour les données
réelles, en direct comme en rejeu de l'archive d'un enregistrement réel (mêmes barres, même résumé) ;
les données de test ont leur propre dossier (`analytics/synthetic_test/…`). Un résumé remplace celui
de la même journée sauf si celui-ci a plus de niveaux complets (un suivi relancé l'après-midi
n'efface pas une journée plus complète). Rejouer tous les enregistrements d'une journée ensemble
(`fluxes orderflow rejouer --jour AAAA-MM-JJ`) donne le résumé le plus complet. Un fichier illisible
est signalé et ignoré.

Point dans le temps : un résumé ne sert qu'aux journées **postérieures** ; rejouer une ancienne
journée n'utilise jamais une journée plus récente.

## 12. État par barre (fichier JSON-lines)

Un enregistrement `etat` par barre, ce que l'on savait à sa fin : segment (NUIT / SEANCE /
APRES_SEANCE), barre complète, clôture, niveaux (prix en points, couverture, note), VWAP, écart-type,
bandes et couverture, écart de la clôture à la VWAP (ticks, écarts-types), structure, derniers
sommet et creux (prix, barre, confirmation, étiquette), consolidation en cours, étendue de
référence, ER, régime, rapport d'étendue de séance. Puis les `evenement` de la barre (identifiant,
genre, nature, faits avec formule et provenance, paramètres, qualité, raisons, source) et, en fin de
journée, l'enregistrement `journee`. Ce sont les caractéristiques que le moteur de validation
combinera avec les autres moteurs.

## 13. Limites connues

- Tout est **fait observé** (nature FAIT_OBSERVE) : comparaisons fixes de prix observés selon ces
  règles. Rien ne prédit un mouvement ; la valeur d'un BOS, d'une fausse cassure ou d'un régime pour
  la suite du prix est à mesurer par le moteur de validation, hors échantillon.
- Les seuils (pivots, clôtures de suivi, consolidation, expansions, régimes) sont des valeurs de
  départ, à étudier par sensibilité ; aucun n'est validé.
- Une transaction arrivée après la clôture de sa barre n'y entre pas (l'analyse order flow le
  signale par une révision) ; la structure n'est pas révisée.
- Pas de calendrier des jours fériés ni des séances écourtées (veille de Noël…) : les fenêtres
  restent celles d'une séance normale ; l'écart de jours ouvrés le signale sans le corriger.
- Le prix de règlement n'est pas connu : le « dernier prix » n'est pas une clôture officielle.
- La structure ne porte que sur un contrat ; le passage d'une échéance à la suivante (roll) repart
  sans veille ni historique de séances pour la nouvelle.
