# Confluences gelées v1 : écrites avant, jugées seulement sur les séances qui suivent

**Statut : PROTOCOLE PROVISOIRE, aucune confluence évaluée sur des données réelles à ce jour.**

> Depuis le 2026-12-13, tout nouveau gel suit le protocole **confluences_v2** (`confluences_v2.md`) :
> événements options gelables, position jugée (1 MES, coûts, stop) figée au gel. Le protocole de
> comparaison décrit ici reste celui des deux versions. Les lignes gelées sous v1 restent jugées en v1.

Une confluence n'est jamais déclarée pertinente ni rentable parce qu'elle a bien fonctionné sur les
données qui ont servi à l'écrire. Le protocole :
1. vous l'écrivez avec son hypothèse ;
2. FLUXES la gèle (scellée, datée, jamais modifiée) ;
3. elle est jugée uniquement sur les séances APRÈS son gel, au nombre fixé au gel ;
4. elle est comparée à son absence et, si elle a plusieurs conditions, à chacune de ses conditions
   retirée ;
5. la correction pour tests multiples porte sur toutes les confluences gelées.

Le meilleur verdict possible est SUPÉRIEURE HORS ÉCHANTILLON, jamais « rentable ». Ensuite vient le
mode shadow, puis 1 MES avec un risque d'au plus 250 $.

- Code : `src/fluxes/validation/confluences.py` (identifiant `confluences_v1` ; pur, aucune lecture
  de l'horloge, tirages reproductibles) ; rapport : `src/fluxes/validation/confluences_render.py` ;
  commandes : `src/fluxes/cli.py`.
- Paramètres : `config/confluences.yaml` (statut PROVISIONAL), fixés avant toute évaluation, jamais
  ajustés sur un résultat.
- Données : les tables de fusion des rejeux (`docs/formulas/fusion_v1.md`).
- Fichiers personnels, exclus de Git : `research/private/confluences.yaml` (vos candidates) et
  `research/private/confluences_gelees.jsonl` (le registre). Rapports : `reports/confluences/`.
- Modèle : `research/confluences_exemple.yaml`, un exemple de forme par famille A à F du chapitre 6.
  Ce ne sont pas des hypothèses : leurs identifiants `EXEMPLE-…` sont refusés au gel.

## 1. Correspondance avec le cahier des charges

| Exigence | Où |
|---|---|
| Construire d'abord des hypothèses indépendantes, puis combiner leurs preuves ; familles A à F ; ne jamais supposer que le modèle complet est supérieur (6) | une confluence par hypothèse ; comparaison à chaque condition retirée (section 4) |
| Ne jamais modifier rétroactivement un déclencheur après observation du résultat (12) | gel scellé et chaîné (section 3) |
| Données de développement, de validation et de test séparées ; walk-forward ; robustesse hors échantillon (10, 5.4) | seules les séances après le gel comptent (section 4) |
| Ablation, tests multiples, taille d'échantillon, intervalles, data snooping (10) | sections 4 et 5 |
| Ne considérer aucune confluence comme pertinente ou rentable sans comparaison statistique indépendante (votre demande) | verdicts (section 5) |
| Une configuration ne doit jamais être déclarée rentable sur les seules données de développement (10) | aucun verdict « rentable » |

## 2. Écrire une candidate

```yaml
confluences:
  - id: C001                       # 1 à 40 lettres, chiffres, - ou _
    hypothese: >-
      Pourquoi elle devrait fonctionner, écrit avant toute évaluation.
    instrument: MES                # ES ou MES
    sens: ACHAT                    # ACHAT ou VENTE
    horizon: 15 min                # un horizon de config/horizons.yaml
    jours_evaluation: 20           # séances jugées après le gel (10 à 120, défaut 20)
    conditions:                    # 1 à 4, toutes vraies à la clôture d'une même barre
      - dimension: intermarche_es_zero_gamma
        valeur: DANS_LA_ZONE
      - evenement: orderflow/ABSORPTION_POTENTIELLE/BID
```

**Une condition d'état** est une dimension de la table de fusion et une de ses valeurs connues
(liste : `fusion_v1.md`, section 3).

**Une condition d'événement** est `source/GENRE` ou `source/GENRE/SENS`, d'une source du flux ES :
- `orderflow` : DESEQUILIBRES_EMPILES (sens ACHAT, VENTE) ; ABSORPTION_POTENTIELLE,
  RETRAIT_LIQUIDITE et RECONSTITUTION_LIQUIDITE (sens BID, ASK : le côté passif) ; CONTINUATION,
  ECHEC_CONTINUATION et SUIVI_INDETERMINE (le sens de l'événement suivi) ;
- `structure` : SOMMET, CREUX, BOS, MSS, CASSURE, CASSURE_TENUE, FAUSSE_CASSURE,
  CASSURE_INDETERMINEE, SORTIE_CONSOLIDATION, CONSOLIDATION, EXPANSION_BARRE, EXPANSION_SEANCE,
  REGIME (sens HAUSSE, BAISSE quand il y en a un) ;
- `volatilite` : les genres de la volatilité v1 (sens HAUSSE, BAISSE quand il y en a un).

Sans sens, l'événement compte dans les deux sens.

`uv run fluxes confluences geler` refuse tout le fichier, sans rien geler, si une seule candidate a
l'un de ces défauts :
- champ manquant ou inconnu, ou identifiant d'exemple ;
- hypothèse vide ;
- instrument, sens ou horizon inconnu ;
- nombre de séances hors bornes ;
- 0 ou plus de 4 conditions, ou deux conditions sur la même dimension ;
- dimension inconnue, valeur impossible (la liste des valeurs possibles est affichée), INDETERMINE
  ou INDISPONIBLE ;
- résultat futur (`f:`) pris comme condition ;
- événement options (accepté depuis le protocole v2, `confluences_v2.md`) ;
- genre inconnu, ou sens impossible pour ce genre.

## 3. Le gel et le registre

Une candidate valide est ajoutée au registre (une ligne JSON) avec :
- son contenu ;
- l'heure du gel (UTC) et le jour du gel, date de New York ;
- l'empreinte des paramètres des moteurs (celle des rejeux en barres de `--barre` secondes, 60 par
  défaut) ;
- le sceau de la ligne précédente ;
- son propre sceau : le hachage canonique de tout cela.

À chaque lecture du registre :
- une ligne dont le contenu ne correspond plus à son sceau est refusée ;
- une ligne retirée, déplacée ou ajoutée à la main casse la chaîne ;
- un identifiant gelé deux fois est refusé.

Dans tous ces cas, rien n'est évalué ni gelé tant que le registre n'est pas restauré.

Une confluence gelée ne se modifie jamais et ne se retire pas. Relancer `geler` sur le même
contenu ne fait rien. Un contenu changé sous un identifiant déjà gelé est refusé : une nouvelle
version est une nouvelle confluence (`C001-v2`), gelée à son tour, et les deux comptent dans la
correction des tests multiples. C'est ce qui empêche d'écarter après coup les hypothèses qui ont
échoué.

Le jour du gel ne compte jamais, ni les jours d'avant. Gelée le soir, entre 22:00 et 06:00 (Paris),
une confluence est jugée dès la séance suivante. Gelée pendant la journée, elle l'est à partir du
lendemain.

## 4. L'évaluation

`uv run fluxes confluences evaluer` lit le registre et les tables de fusion de
`reports/resultats/` (ou celles de `--tables`). Il n'écrit qu'un rapport (`reports/confluences/`,
sauf `--sans-fichier`).

**Barres retenues**, pour chaque confluence. Chaque barre écartée est comptée avec sa raison :
- barres de son instrument ;
- un seul contrat par jour : celui qui a le plus de barres ce jour-là ;
- séances après le jour du gel, et seulement les `jours_evaluation` premières. Les séances plus
  récentes sont comptées, jamais utilisées pour ce verdict ;
- même empreinte que le gel ;
- qualité OK (`ok_bars_only`) ;
- résultat COMPLET à son horizon.

**Groupes :**
- PRÉSENTE : toutes les conditions sont vraies.
- ABSENTE : toutes sont connues, au moins une est fausse.
- Avec plusieurs conditions, pour chacune, « sans <condition> » : les autres sont vraies, celle-ci
  est connue et fausse. C'est l'ablation : ce que la condition apporte aux autres.
- Une barre où une condition est inconnue (valeur INDETERMINE, moteur arrêté, données incomplètes,
  événement sur données dégradées) n'est dans aucun groupe. Rien n'est complété.

**Statistique.** On mesure l'écart des moyennes du résultat net par barre et par contrat, après
coûts, du côté de la confluence (achat : `net_achat_usd` ; vente : `net_vente_usd`), entre
PRÉSENTE et chaque groupe de comparaison.

**Bootstrap par journées.** Les barres d'une même séance se chevauchent (horizons plus longs que la
barre) et ne sont pas indépendantes. Les séances, elles, sont tirées avec remise, chacune avec
toutes ses barres. `replicates` tirages, générateur initialisé par `seed` et le sceau de la
confluence : la même évaluation redonne les mêmes nombres.

**p-value unilatérale** de « pas meilleure » :
p = (1 + nombre de tirages où écart* − écart ≥ écart) / (tirages + 1).
Un tirage où un groupe est vide compte contre la confluence.

**Toutes les comparaisons doivent conclure** (test d'intersection-union). La p-value de la
confluence est la plus grande de ses comparaisons.

**Correction de Holm** sur toutes les confluences du registre. Celles qui ne sont pas encore
testables comptent pour p = 1. Geler davantage de confluences ne peut qu'augmenter les p-values
corrigées : c'est le prix des tests multiples, et la raison de ne geler que des hypothèses écrites
avec soin.

**Intervalle.** Le résultat net moyen de PRÉSENTE est décrit avec son intervalle percentile par
journées (`confidence`).

## 5. Verdicts

| Verdict | Signification |
|---|---|
| EN ATTENTE | moins de séances après le gel que le nombre fixé au gel : rien n'est jugé |
| ÉCHANTILLON INSUFFISANT | les séances fixées sont passées, mais la confluence ou un groupe de comparaison y est trop rare (`min_present`, `min_present_days`, `min_compared`) : rien n'est conclu |
| NON SUPÉRIEURE | pas meilleure, hors échantillon, que son absence et que chacune de ses conditions retirée, après correction |
| SUPÉRIEURE HORS ÉCHANTILLON | meilleure que tout cela, après correction. Ce n'est pas une rentabilité : étape suivante, le mode shadow |

## 6. Paramètres (`config/confluences.yaml`)

| Paramètre | Valeur | Pourquoi |
|---|---|---|
| `alpha` | 0,05 | niveau du test unilatéral, après Holm |
| `replicates` | 4 999 | p-value minimale 1/5 000, bien en dessous de 0,05 même après Holm sur des dizaines de confluences |
| `seed` | 20261208 | reproductibilité |
| `confidence` | 0,95 | intervalle du résultat moyen |
| `default_evaluation_days` | 20 | environ un mois de séances ; bornes 10 à 120 |
| `min_present`, `min_present_days`, `min_compared` | 30, 8, 30 | en dessous, ni moyenne ni bootstrap par journées ne sont fiables |
| `ok_bars_only` | oui | seules les barres de qualité OK |

## 7. Limites

- Le résultat mesuré est celui d'une entrée à la clôture de la barre (plus le temps de réaction),
  tenue jusqu'à l'horizon, sans stop ni objectif. Ce n'est pas un système de trading complet. Une
  confluence supérieure doit encore passer le mode shadow, avec ses règles d'entrée, de stop et
  d'objectif.
- Le bootstrap suppose les séances indépendantes entre elles. Un régime de marché de plusieurs
  semaines reste un risque : 20 séances ne couvrent pas tous les régimes.
- Avec peu de séances, seuls les écarts importants sont détectables. NON SUPÉRIEURE ne prouve pas
  l'absence d'effet.
- Le test est unilatéral : une confluence nettement moins bonne n'est pas signalée. Son sens
  inverse est une autre confluence, à geler séparément.
- Une condition ajoutée qui n'apporte rien fait échouer la confluence : c'est voulu.
- Un changement de paramètres (configuration, formule) change l'empreinte. Les confluences gelées
  avant ne sont plus jugées sur les nouveaux rejeux : il faut les geler à nouveau, sous de nouveaux
  identifiants.
