# Volatilité et régimes de marché v1 : méthode, formules, unités, limites

**Statut : NON VALIDÉ STATISTIQUEMENT.** Les paramètres de `config/volatility.yaml` sont des valeurs
de départ ; ils se calibrent sur des rejeux réels (tests de sensibilité), jamais sur un réglage
visuel de plateforme. Chaque événement porte la mention « NON VALIDÉ STATISTIQUEMENT ».

- Code : `src/fluxes/volatility/engine.py` (identifiant de formule `volatility_v1`, cité par chaque
  fait calculé) ; rendu : `render.py` ; profils de journée sur disque : `store.py`.
- Entrées : les barres order flow fermées (`src/fluxes/orderflow/bars.py`), construites à l'heure
  source des messages de la passerelle Quantower (connexion Rithmic). Un rejeu de l'archive donne
  donc les mêmes résultats que le direct.
- Sorties : lignes `VOLATILITÉ` à l'écran pendant `fluxes orderflow suivre` (donc pendant
  `fluxes seance`) et `fluxes orderflow rejouer` ; fichier
  `reports/volatilite/volatilite_direct_<suivi>.jsonl` ou `volatilite_rejeu_<…>.jsonl` (usage
  personnel, ne pas publier) ; section « Volatilité et régimes v1 » du bilan ; profils de journée
  dans `data/analytics/live/volatility/jours/` ; contexte de chaque résultat futur (§11).
- Isolation : une erreur interne arrête ce moteur seul, une fois, en le disant ; les barres, les
  autres analyses, les résultats futurs et l'enregistrement brut continuent.
- Aucune de ces mesures ne déclenche quoi que ce soit : FLUXES ne passe, ne modifie ni n'annule
  aucun ordre.

Il s'agit de la volatilité **réalisée** du contrat à terme (mouvements des prix traités), pas de la
volatilité implicite des options (chapitre 4.1, FederGEX).

## 1. Correspondance avec le cahier des charges (4.6)

| Élément du cahier | Où | Section |
|---|---|---|
| Régimes de faible volatilité | état `volatilite` = FAIBLE ; événement VOLATILITE_FAIBLE | 4, 5 |
| Régimes de forte volatilité | état `volatilite` = FORTE ; événement VOLATILITE_FORTE | 4, 5 |
| Marché en range | état `directionnalite` = RANGE ; événement MARCHE_EN_RANGE | 4, 5 |
| Expansion directionnelle | événement EXPANSION_DIRECTIONNELLE | 6 |
| Contraction de volatilité | état `tendance_volatilite` = CONTRACTION ; événement CONTRACTION_VOLATILITE | 4, 5 |
| Expansion de volatilité | état `tendance_volatilite` = EXPANSION ; événement EXPANSION_VOLATILITE | 4, 5 |
| Volumes inhabituels | état `volume` = FAIBLE ou ELEVE ; événements VOLUME_FAIBLE, VOLUME_ELEVE | 7 |
| Comportements propres aux différentes sessions | périodes de la journée, événement PERIODE classé contre les mêmes périodes des séances précédentes ; résultats futurs par période | 8, 11 |
| Utiliser des caractéristiques mesurables | chaque caractéristique est une mesure définie (ticks, rapport, contrats), classée par rang | 3, 4 |
| Ne pas supposer qu'une configuration fonctionne de la même façon dans tous les régimes | contexte de chaque observation et résultats futurs par condition | 11 |

## 2. Entrées, barres et continuité

| Entrée | Définition | Provenance |
|---|---|---|
| ouverture `O`, haut `H`, bas `L`, clôture `C` | premier prix, extrêmes et dernier prix des transactions de la barre | prix fournis, en ticks |
| volume `V` | somme des tailles des transactions de la barre | somme FLUXES de tailles fournies |

**Barre complète** : aucune transaction de la période ne manque (mêmes lacunes que la structure de
marché : barre partielle, qualité PÉRIMÉ / INCONNU / INVALIDE / DÉCONNECTÉ, message perdu, passerelle
ou connexion interrompue, transaction écartée, transaction sans heure source ; le côté agresseur non
fourni n'en est pas une, le prix et la taille étant connus).

**Minute sans transaction** : une barre complète sans aucune transaction garde la dernière clôture
connue (variation nulle) : aucun prix n'a été traité, le dernier prix n'a pas bougé. Son volume est 0.

**Continuité** : un trou (barre commençant après la fin de la précédente) ou une barre incomplète
remet les fenêtres à zéro : aucune caractéristique n'enjambe des données manquantes. Les fenêtres ne
franchissent jamais le changement de journée de négociation CME (18:00 New York la veille,
calendrier de `config/sessions.yaml`).

## 3. Caractéristiques de chaque barre

Fenêtres sur les clôtures des barres complètes contiguës ; `ΔC` = clôture moins clôture précédente ;
`n` = `short_bars` (15 par défaut), `N` = `long_bars` (60).

| Caractéristique | Formule | Unité | Disponible après |
|---|---|---|---|
| volatilité réalisée courte `rv_c` | `√(moyenne des ΔC² des n dernières variations)` | ticks par barre | n + 1 clôtures |
| volatilité réalisée longue `rv_l` | même formule sur les N dernières variations | ticks par barre | N + 1 clôtures |
| tendance de la volatilité `r` | `rv_c / rv_l` ; non défini si `rv_l` = 0 (clôtures immobiles) | rapport | N + 1 clôtures |
| efficacité directionnelle `e` | `\|C_t − C_{t−n}\| / Σ\|ΔC\|` sur les n dernières variations ; 0 si la somme est nulle | de 0 à 1 | n + 1 clôtures |
| mouvement net | `C_t − C_{t−n}` | ticks | n + 1 clôtures |
| volume | `V` de la barre, seulement si elle est complète | contrats | la barre |

La moyenne des variations n'est pas retranchée (moyenne quadratique) : sur 15 barres, la dérive est
négligeable devant la dispersion, et la formule reste la même quel que soit le régime. L'étendue
intra-barre (haut-bas) n'entre pas dans la v1 (voir §13).

## 4. Rang parmi les mêmes heures des séances précédentes

Aucune caractéristique n'est comparée à un seuil absolu : 2 ticks par barre sont une volatilité
faible à l'ouverture et forte en pleine nuit. Chaque caractéristique est classée parmi les valeurs
**de la même caractéristique, à la même minute de la journée de négociation, plus ou moins
`reference.minutes` (15)**, dans les `reference.sessions` (20) **séances précédentes** du même
instrument (ES ou MES, tous contrats confondus : la volatilité en ticks et le volume se comparent
d'une échéance à la suivante), avec des barres de même durée.

- La fenêtre de référence ne franchit jamais une limite de période de la journée (§8) : à 09:31,
  elle va de 09:30 à 09:46, pas jusqu'à 09:16 (avant l'ouverture).
- **Rang** = (nombre de valeurs de référence strictement inférieures + la moitié des valeurs
  égales) / nombre de valeurs de référence, entre 0 et 1.
- Moins de `reference.min_values` (100) valeurs : régime **INDETERMINE**, avec la raison
  (« référence insuffisante : 40 valeur(s) aux mêmes heures sur 2 séance(s) précédente(s),
  minimum 100 »). Aussi INDETERMINE, avec leur raison : caractéristique non calculable (pas assez de
  barres contiguës et complètes, clôtures immobiles pour le rapport, barre incomplète pour le
  volume), barre hors des périodes de la journée.
- Seules les séances **antérieures** comptent : un profil enregistré du même jour ou d'un jour
  postérieur n'est jamais lu (le rejeu d'un ancien jour n'est pas contaminé par les jours suivants).
  La référence est fixée au début de chaque journée de négociation.

| Dimension (état) | Caractéristique classée | Rang < `quantiles.low` (0,3333) | entre les deux | Rang > `quantiles.high` (0,6667) |
|---|---|---|---|---|
| `volatilite` | `rv_c` | FAIBLE | NORMALE | FORTE |
| `tendance_volatilite` | `r` | CONTRACTION | STABLE | EXPANSION |
| `directionnalite` | `e` | RANGE | INTERMEDIAIRE | DIRECTIONNEL |

| Dimension (état) | Caractéristique classée | Rang < `quantiles.unusual_low` (0,05) | entre les deux | Rang > `quantiles.unusual_high` (0,95) |
|---|---|---|---|---|
| `volume` | `V` | FAIBLE | HABITUEL | ELEVE |

Les coupures (tiers, queues de 5 %) sont des conventions de départ, non validées.

## 5. Changements de régime

Pour la volatilité, sa tendance et la directionnalité :

- un régime n'est **annoncé** qu'après `confirm_bars` (3) barres consécutives avec la même étiquette ;
- il n'est annoncé qu'une fois : la même étiquette n'est pas répétée tant qu'une autre n'a pas été
  annoncée ;
- une barre INDETERMINE interrompt le compte (le dernier régime annoncé reste le dernier annoncé) ;
- tout repart de zéro à chaque journée de négociation.

Événements : VOLATILITE_FAIBLE, VOLATILITE_NORMALE, VOLATILITE_FORTE, CONTRACTION_VOLATILITE,
VOLATILITE_STABLE, EXPANSION_VOLATILITE, MARCHE_EN_RANGE, MARCHE_INTERMEDIAIRE, MARCHE_DIRECTIONNEL.
Heure de l'événement : fin de la barre qui confirme ; fenêtre : les barres de la caractéristique
(n + 1, ou N + 1 pour la tendance) ; faits : valeur, rang, nombre de valeurs et de séances de
référence, mouvement net ; sens : signe du mouvement net (HAUSSE, BAISSE ; aucun s'il est nul).

## 6. Expansion directionnelle

Événement EXPANSION_DIRECTIONNELLE quand, à la fin d'une barre, le régime annoncé de la tendance de
la volatilité est EXPANSION **et** celui de la directionnalité est DIRECTIONNEL, alors que ce n'était
pas le cas à la barre précédente : la volatilité s'accroît et les clôtures vont dans un même sens.
Faits des deux dimensions ; sens : signe du mouvement net ; fenêtre : N + 1 barres.

## 7. Volumes inhabituels

À chaque barre complète dont le volume est de rang inférieur à `quantiles.unusual_low` (VOLUME_FAIBLE)
ou supérieur à `quantiles.unusual_high` (VOLUME_ELEVE), sans confirmation (le volume est celui d'une
barre). Fait supplémentaire : mouvement de l'ouverture à la clôture de la barre, qui donne le sens.

## 8. Périodes de la journée

Découpage analytique de la journée CME, en heure de New York (`config/volatility.yaml`) : une
convention, pas une règle de la bourse.

| Période | Heures (New York) |
|---|---|
| ASIE | 18:00 à 03:00 |
| EUROPE | 03:00 à 09:30 |
| OUVERTURE | 09:30 à 10:30 |
| MATINEE | 10:30 à 12:00 |
| MIDI | 12:00 à 14:00 |
| APRES_MIDI | 14:00 à 15:00 |
| CLOTURE | 15:00 à 16:00 |
| APRES_SEANCE | 16:00 à 17:00 |

Chaque barre porte sa période (celle de son début). À la fin d'une période, un événement PERIODE la
résume :

| Mesure | Définition |
|---|---|
| barres attendues | durée de la période / durée des barres |
| barres complètes | barres complètes de la période, contiguës ou non |
| volatilité réalisée | `√(moyenne des ΔC²)` entre barres complètes consécutives de la période, en ticks |
| volume | somme des volumes des barres complètes (celui de toute la période seulement si elle est complète) |
| étendue | plus haut moins plus bas des barres complètes, en ticks |
| mouvement net | dernière clôture moins première ouverture, en ticks |
| efficacité | `\|mouvement net\|` / chemin (première barre de l'ouverture à la clôture, puis de clôture en clôture) ; non définie si un trou ou une barre incomplète interrompt le chemin |

**Heure de l'événement** : la fin de la dernière barre de la période ; si ses dernières barres
manquent, la fin de la première barre reçue ensuite (c'est alors seulement que la fin est connue) ;
à la fin du flux, la fin de la dernière barre reçue (« fin du flux avant la fin de la période »).

Une période **complète** est classée (rang de sa volatilité et de son volume) parmi la même période
complète des séances précédentes, à partir de `reference.min_sessions` (5) périodes ; une période
**incomplète** (première barre après son début, trou, barre incomplète, fin avant son terme) est
décrite avec ses raisons, qualité DÉGRADÉE, jamais classée.

## 9. Profils de journée

À la fin de chaque journée de négociation (changement de journée ou fin du flux), le moteur
enregistre le profil de la journée : pour chaque barre, sa minute dans la journée et ses
caractéristiques (`rv_c`, `rv_l`, `r`, `e`, volume), puis les résumés de ses périodes. C'est la
référence des séances suivantes.

- Emplacement : `data/analytics/live/volatility/jours/<RACINE>_<AAAA-MM-JJ>.json` pour les données
  réelles, que la journée ait été calculée en direct ou en rejouant l'archive brute (les mêmes barres
  donnent le même profil) ; `synthetic_test` et `simulated` ont leurs propres dossiers.
- Un profil partiel n'efface jamais un profil plus complet du même jour (nombre de valeurs connues).
- Un fichier illisible est signalé et ignoré.
- **La référence se construit séance après séance**, seulement sur les heures enregistrées. Avec les
  valeurs de départ (± 15 min, au moins 100 valeurs), il faut environ 4 séances précédentes au milieu
  d'une période (31 minutes par séance) et jusqu'à 7 à sa première ou dernière minute (16 minutes par
  séance). Les premières séances sont donc INDETERMINE : c'est voulu (aucun régime n'est inventé).
  Les heures jamais enregistrées (la nuit, si seule la séance américaine l'est) n'ont aucune
  référence.
- Pour construire les profils de journées déjà enregistrées : `uv run fluxes orderflow rejouer`
  (chaque journée rejouée enregistre son profil, dans l'ordre des jours).

## 10. Sorties

Fichier JSON-lines, un enregistrement par ligne :

| `type` | Contenu |
|---|---|
| `etat` | une ligne par barre : période, transactions complètes, barres contiguës, `volatilite_courte_ticks`, `volatilite_longue_ticks`, `rapport_courte_longue`, `efficacite`, `mouvement_net_ticks`, `volume`, et pour chaque dimension son étiquette, sa valeur, son rang, ses valeurs et séances de référence et la raison d'un INDETERMINE |
| `evenement` | genre, sens, heure UTC et locale, fenêtre source, texte, faits justificatifs (valeur, unité, provenance, formule), paramètres, qualité et raisons |
| `journee` | journée, instrument, barres, valeurs connues, résumé de chaque période |

## 11. Contexte des résultats futurs et résultats par régime

Dans un rejeu avec `--resultats` (`docs/formulas/resultats_futurs_v1.md`), chaque observation (barre
de référence ou événement d'un moteur) porte les **conditions connues à la fin de sa barre** :

| Condition | Valeurs | Source |
|---|---|---|
| `periode` | nom de la période (§8) | ce moteur |
| `volatilite` | FAIBLE, NORMALE, FORTE, INDETERMINE | ce moteur, étiquette de la barre (§4) |
| `tendance_volatilite` | CONTRACTION, STABLE, EXPANSION, INDETERMINE | idem |
| `directionnalite` | RANGE, INTERMEDIAIRE, DIRECTIONNEL, INDETERMINE | idem |
| `volume` | FAIBLE, HABITUEL, ELEVE, INDETERMINE | idem |
| `structure` | HAUSSIERE, BAISSIERE, INDETERMINEE | structure de marché v1 |
| `regime_structure` | DIRECTIONNEL, ROTATIONNEL, INTERMEDIAIRE, INDISPONIBLE | structure de marché v1 |

Ce sont les étiquettes de la barre elle-même (pas les régimes annoncés après confirmation), calculées
sans rien de ce qui suit. Une condition inconnue (moteur arrêté, aucune barre) vaut INDETERMINE.

Les résultats de chaque groupe d'observations et de chaque horizon sont donnés en entier, puis
découpés par condition, dans `reports/resultats/regimes_rejeu_<…>.csv` (tableur : séparateur « ; »,
virgule décimale, UTF-8 avec marque d'ordre). Plus on découpe, plus les groupes sont petits et plus
certains paraissent bons par hasard : un écart entre deux régimes est une piste à vérifier hors
échantillon (phase 6), jamais une règle.

## 12. Paramètres (`config/volatility.yaml`, statut PROVISIONAL)

| Paramètre | Valeur de départ | Rôle |
|---|---|---|
| `short_bars` | 15 | fenêtre courte : `rv_c`, efficacité, mouvement net |
| `long_bars` | 60 | fenêtre longue : `rv_l` (tendance = courte / longue) |
| `reference.sessions` | 20 | séances précédentes retenues |
| `reference.minutes` | 15 | mêmes heures, plus ou moins |
| `reference.min_values` | 100 | en dessous : INDETERMINE |
| `reference.min_sessions` | 5 | périodes : rang seulement à partir de ce nombre de périodes complètes |
| `quantiles.low` / `high` | 0,3333 / 0,6667 | tiers inférieur et supérieur |
| `quantiles.unusual_low` / `unusual_high` | 0,05 / 0,95 | volume inhabituel |
| `confirm_bars` | 3 | barres consécutives avant d'annoncer un régime |
| `timezone`, `periods` | America/New_York, 8 périodes | découpage de la journée (§8) |

Le chargement refuse une fenêtre longue inférieure ou égale à la courte, des coupures non ordonnées,
des périodes qui ne se suivent pas ou portent le même nom, et tout statut autre que PROVISIONAL.

## 13. Limites connues

- Rien n'est validé statistiquement : fenêtres, coupures et confirmations sont des valeurs de départ.
- La volatilité réalisée de la v1 utilise les clôtures ; elle ignore l'étendue intra-barre
  (estimateurs de Parkinson ou de Garman-Klass non retenus en v1).
- Les régimes décrivent le passé récent ; ils ne prédisent rien.
- La référence ne vient que des séances enregistrées : les premières séances sont INDETERMINE, et
  les heures jamais enregistrées n'ont aucune référence.
- Après chaque départ de l'enregistrement et chaque trou, la volatilité courte et l'efficacité
  attendent 15 barres de suite, le rapport court/long 60. Une collecte lancée à 09:30 New York
  laisse donc la première heure sans rapport court/long : la période d'ouverture n'a alors aucun
  régime de tendance de volatilité. Lancée au moins une heure avant l'ouverture, elle les mesure.
- Le calendrier ne connaît ni les jours fériés ni les séances raccourcies : leurs périodes
  apparaissent incomplètes, et leurs valeurs entrent dans la référence des jours suivants telles
  qu'enregistrées.
- La référence suit la racine (ES, MES) : pendant la semaine de changement d'échéance, le volume du
  contrat suivi peut baisser sans que le marché change ; suivez le contrat principal.
