# Régimes des confluences gelées v1 : vente, achat et sens adapté par régime de marché (étude séparée)

Commande : `uv run fluxes recherche regimes [--tables FICHIER ...] [--sans-seance AAAA-MM-JJ ...]
[--sans-fichier]`

**Statut : étude SÉPARÉE du jugement des confluences gelées.** Elle lit le registre sans jamais l'écrire.
Elle ne change ni leurs conditions, ni leur sens, ni leur horizon, ni leur position, ni leur empreinte, ni
leur fenêtre, ni les règles du protocole (`confluences_v1`, `confluences_v2`). Le verdict d'une confluence
telle que gelée reste celui de `uv run fluxes confluences evaluer`. Cette étude pose d'autres questions :
dans quel régime de marché chaque confluence a-t-elle un avantage, à la vente ou à l'achat, et un sens
adapté au régime aide-t-il ? Aucun ordre n'est jamais envoyé.

Code : `src/fluxes/discovery/regime_study.py` (calculs, purs) et `src/fluxes/discovery/regime_render.py`
(rapport). Les groupes, les minimums et le bootstrap viennent de `fluxes.validation.confluences`, appelés
sans modification. Tests : `tests/unit/test_regime_study.py`.

## 1. Sorties

Dans `reports/recherche/<date_heure>/` (un nouveau dossier à chaque fois, jamais un ancien) :

* `7_regimes_confluences.md` : la définition des régimes et leur nombre de barres par séance ; pour chaque
  confluence, les cellules des séances de découverte, de la fenêtre du protocole et des séances suivantes ;
  les usages comparés ; la concentration par séance et par période ; les échantillons insuffisants ; la
  sensibilité du seuil ; la règle de classement ; les limites ;
* `7_regimes_cellules.csv` : une ligne par cellule et par partie, toutes les mesures, les deux p et la p
  corrigée ;
* `7_regimes_barres.csv` : le régime de chaque barre (heure de New York, mouvements comptés, t de la
  dérive, régime au seuil de l'étude et au seuil de sensibilité) ;
* `provenance.json` : commande, formule, registre lu (chemin et sha256), identifiants et sceaux des
  confluences, séances laissées de côté, nombre de tests.

## 2. Données

* Tables de fusion des rejeux (`reports/resultats/fusion_rejeu_*.csv`), lues comme le protocole : une
  barre comptée une fois, un contrat par instrument et par jour, la même empreinte des moteurs qu'au gel,
  barres de qualité OK, résultat complet à l'horizon de la confluence.
* Résultats : ceux de la position gelée (v2 : 1 MES, ses coûts et son stop de risque), à l'achat ET à la
  vente sur la même barre.
* Régime : variable **CALCULÉE** à partir des prix réels des transactions (les mouvements à 1 minute des
  barres, colonne de résultats de la table de fusion). Ce n'est ni une donnée brute, ni une condition des
  moteurs : il ne dépend d'aucune des conditions des confluences (la quatrième utilise `structure` et
  `regime_structure`, d'où un régime tiré des prix seuls).

## 3. Régimes (définition fixée avant toute donnée)

Pour chaque barre, au moment où elle est connue (`known_ns`) :

1. Mouvements pris en compte : ceux à 1 minute des barres de la **même séance régulière** (09:30-16:00
   New York, `config/sessions.yaml`, soit 15:30-22:00 à Paris), dont la fenêtre est terminée au moins 30 s
   avant ce moment. Le mouvement d'une barre j commence `reaction_seconds` (5 s) après qu'elle est connue
   et dure 60 s : il compte à partir de `known_j + 5 s + 60 s + 30 s`. En barres de 60 s, la barre t
   repose sur les barres 0 à t-2. **Aucune information postérieure à la barre n'entre dans son régime**
   (test : changer à volonté le mouvement de la barre t-1 et de toutes les suivantes ne change pas le
   régime de t).
2. Statistique : t de la dérive, somme des mouvements / racine(variance x n), la variance des mouvements
   étant calculée sur les mêmes n mouvements.
3. **HAUSSIER** si t >= 1,96 ; **BAISSIER** si t <= -1,96 ; **LATÉRAL** entre les deux ; **INDÉTERMINÉ**
   avant 30 mouvements (la première demi-heure, environ 10:02 New York). Une barre indéterminée n'entre
   dans aucune cellule ; elle est comptée à part.
4. Sensibilité : le même calcul au seuil |t| >= 1,0, **décrit seulement** (section 5 du rapport, sens
   gelé sur les séances de découverte). Il n'est ni testé, ni choisi.

Le régime est celui de la séance depuis son ouverture, connu barre par barre ; une séance peut passer de
latéral à haussier dans la journée.

## 4. Cellules (les mêmes pour chaque confluence, fixées avant toute donnée)

| Cellule | Barres | Sens pris | Dans la famille de tests |
|---|---|---|---|
| VENTE en BAISSIER, LATÉRAL, HAUSSIER | barres du régime | vente | oui (3) |
| ACHAT en BAISSIER, LATÉRAL, HAUSSIER | barres du régime | achat | oui (3) |
| sens gelé, TOUS | toutes les barres classées | sens du gel | **non** : son verdict est celui du protocole |
| sens opposé, TOUS | toutes les barres classées | l'autre sens | oui |
| ADAPTÉE, TOUS | toutes les barres classées | achat si haussier, vente si baissier, sens gelé si latéral | oui |

Soit 8 tests par confluence, **32 pour les 4 confluences du registre**. La comparaison demandée « vente
seule / achat seul / sens adapté au régime » est la partie « Usages comparés » du rapport : ces trois
lignes TOUS.

## 5. Groupes, statistique et tests

Dans chaque cellule, exactement comme le protocole gelé, mais limité au régime et au sens de la cellule :

* PRÉSENTE (toutes les conditions vraies) contre ABSENTE (toutes connues, une au moins fausse) et, pour
  une confluence de plusieurs conditions, contre chaque « sans X » ; une barre dont une condition est
  inconnue n'est dans aucun groupe.
* Statistique : net moyen par barre après coûts de la position gelée.
* Minimums de `config/confluences.yaml`, inchangés : 30 barres présentes sur 8 séances, 30 barres par
  groupe de comparaison. En dessous : ÉCHANTILLON INSUFFISANT, sans test.
* **Test 1, celui du protocole** : bootstrap par séances (4 999 tirages), p unilatérale de « pas mieux »,
  la plus grande des comparaisons (intersection-union). La graine diffère de celle du protocole
  (`graine|sceau|regimes_confluences_v1|cellule`) : les tirages de l'étude ne réutilisent jamais ceux du
  jugement. Test : sur une cellule qui contient exactement les barres jugées, les tirages du protocole
  redonnent ses p et son intervalle au bit près.
* **Test 2, exact par séance** : dans chaque séance où les deux groupes ont des barres, l'écart de leurs
  moyennes, pondéré par les barres présentes. Sans effet, chaque écart est aussi souvent positif que
  négatif : p = part des combinaisons de signes dont la somme atteint celle observée (toutes les
  combinaisons jusqu'à 16 séances, 4 999 tirages au-delà). Avec k séances, p ne descend jamais sous
  1 / 2^k.
* p d'une cellule = la plus grande des deux (les deux tests doivent conclure), pour la comparaison où elle
  est la plus grande. Puis correction de **Holm sur les 32 tests** (une cellule pas encore testée compte
  p = 1). VALIDÉE PAR L'ÉTUDE si la p corrigée <= 0,05 ; sinon NON SUPÉRIEURE.

### Pourquoi le test 2

Le bootstrap par séances rejette trop souvent quand les séances sont peu nombreuses, et une cellule de
régime en a peu. Mesure sur données simulées sans aucun effet (écart de chaque séance tiré d'une loi
normale, 4 000 jeux par ligne, 999 tirages, graine 20261214) : nombre de jeux où p tombe sous le seuil,
sur 4 000 (un test exact en donne environ le nombre attendu, jamais nettement plus).

| Séances | Bootstrap, p <= 5 % (attendu 200) | p <= 0,625 % (attendu 25) | p <= 0,156 % (attendu 6) | Test par séance, p <= 5 % (attendu 200) | p <= 0,625 % (attendu 25) | p <= 0,156 % (attendu 6) |
|---|---|---|---|---|---|---|
| 4 | 523 | 331 | 268 | 0 | 0 | 0 |
| 6 | 362 | 147 | 87 | 161 | 0 | 0 |
| 8 | 357 | 126 | 62 | 210 | 19 | 0 |
| 10 | 301 | 82 | 41 | 190 | 32 | 8 |
| 12 | 284 | 88 | 37 | 191 | 35 | 6 |
| 20 | 290 | 52 | 12 | 234 | 21 | 3 |

Lecture : avec 8 séances, le bootstrap seul donne p <= 0,625 % (le premier seuil de Holm sur 8 tests) cinq
fois plus souvent que prévu ; le test par séance reste au niveau annoncé. Sur des données synthétiques sans
effet (4 séances par régime), le bootstrap seul, corrigé par Holm, valide une cellule pour les deux graines
essayées ; avec les deux tests, aucune (`test_the_test_by_session_stops_a_false_validation`). Le test
`test_the_day_bootstrap_alone_is_too_permissive_with_few_sessions` reproduit le cas de 4 séances. Le
tableau est la sortie exacte de ce script (numpy, environ 7 s) :

```python
import numpy as np
rng = np.random.default_rng(20261214)
B = 999
def p_boot(d):  # bootstrap du protocole : p = P(moyenne tirée - observée >= observée)
    k = len(d)
    obs = d.mean()
    star = d[rng.integers(0, k, size=(B, k))].mean(axis=1)
    return (1 + np.sum(star - obs >= obs)) / (B + 1)
def p_flip(d):  # test par séance : toutes les combinaisons de signes jusqu'à 16 séances
    k = len(d)
    obs = d.mean()
    if k <= 16:
        signs = ((np.arange(2**k)[:, None] >> np.arange(k)) & 1) * 2 - 1
        return np.mean((signs * d).mean(axis=1) >= obs - 1e-12)
    signs = rng.choice((-1, 1), size=(B, k))
    return (1 + np.sum((signs * d).mean(axis=1) >= obs)) / (B + 1)
for k in (4, 6, 8, 10, 12, 20):
    pb, pf = np.empty(4000), np.empty(4000)
    for s in range(4000):
        d = rng.normal(0, 1, k)
        pb[s] = p_boot(d); pf[s] = p_flip(d)
    print(k, [float(np.mean(p <= a)) for p in (pb, pf) for a in (0.05, 0.00625, 0.05 / 32)])
```

Conséquence : **avec 32 tests, une cellule ne peut être la première validée qu'avec au moins 10 séances
comparées** (1 / 2^9 > 0,05 / 32 ; 1 / 2^10 <= 0,05 / 32). Avec 9 séances, il faudrait que 7 autres
cellules, de p plus petites, soient validées avant elle (Holm par étapes : (32 - 8 + 1) / 2^9 <= 0,05).
Sur une fenêtre de 20 séances, un régime doit donc couvrir environ la moitié des séances, avec la
confluence présente dans chacune, pour qu'une validation soit seulement possible. Le rapport donne ce
nombre, calculé sur la famille réelle.

**Le protocole gelé utilise le même bootstrap seul.** Ses règles restent celles du gel pour les quatre
confluences (aucune modification après coup). Un verdict SUPÉRIEURE HORS ÉCHANTILLON doit être lu en
sachant que ce test est plus permissif que son seuil quand la confluence est présente sur peu de séances ;
le mode ombre reste l'étape suivante avant tout usage réel.

## 6. Parties (les séances ne sont jamais choisies après coup)

* **Découverte** : séances du jour du gel ou antérieures, celles où les confluences ont été trouvées.
  Décrites, **jamais testées** (EXPLORATOIRE). Leurs nombres sont attendus trop favorables.
  `--sans-seance` peut en retirer une (une séance partielle) ; une date postérieure au gel est refusée.
* **Fenêtre** : les `jours_evaluation` premières séances après le jour du gel, les mêmes que le protocole.
  EN ATTENTE tant qu'elle n'est pas complète (nombres intermédiaires, aucun test, aucun verdict) ; testée
  une seule fois, complète. Pas d'arrêt en cours de route.
* **Après la fenêtre** : décrite seulement. Juger une autre fenêtre demanderait une nouvelle version de
  l'étude, fixée avant de voir ces séances.

L'étude s'enrichit d'elle-même : chaque nouvelle séance rejouée entre dans la fenêtre au prochain lancement,
dans le régime qu'elle a eu.

## 7. Mesures de chaque cellule

* Barres présentes et séances où elles sont (séances indépendantes), net moyen par barre, part de barres
  gagnantes ;
* écart contre ABSENTE et le plus faible écart contre un « sans X » ;
* trades sans chevauchement (une position à la fois : une barre pendant un trade ouvert de la même séance
  est sautée ; à l'horizon « fin de séance », un trade par séance) : nombre, part gagnante, net moyen,
  facteur de profit, pire creux (plus forte baisse du net cumulé dans l'ordre du temps) ;
* concentration : trades et net par séance et par période de la journée, part du net venant de la
  meilleure séance (au-delà de 100 % : les autres séances, ensemble, perdent), net par trade sans cette
  séance ;
* pour une cellule sous les minimums : la raison, et les séances qu'il faudrait au rythme observé (dans la
  fenêtre : séances de plus ; sur la découverte : séances qu'une fenêtre réunirait au même rythme, avec
  « dans » ou « au-delà de » la fenêtre). Une projection, pas une promesse : les régimes à venir ne sont
  pas connus.

## 8. Classement (règle fixée avant toute donnée, sur la fenêtre complète seulement)

Sur les cellules d'un régime validées après Holm :

* **Exploitable dans les deux directions** : au moins une cellule validée à la vente ET une à l'achat,
  chacune dans son régime.
* **Spécialisée dans les marchés baissiers** (ou **haussiers**) : toutes les cellules validées sont dans ce
  régime.
* Validées seulement en latéral, ou dans plusieurs régimes mais dans un seul sens : dit tel quel. Aucune
  cellule d'un régime, mais le sens opposé ou la version adaptée validés sur toutes les barres classées :
  « avantage démontré seulement sur l'ensemble des régimes ». Ces cas ne sont pas rangés de force parmi
  les quatre réponses.
* **Dépourvue d'avantage démontré** : rien de validé, y compris quand la fenêtre n'est pas complète ou que
  l'échantillon manque. Les séances de découverte ne démontrent jamais rien.

## 9. Ce qui ne change pas (et comment c'est vérifié)

| Exigence | Preuve |
|---|---|
| Registre jamais écrit | la commande le lit en octets, compare au sceau de chaque ligne ; test : octets identiques après la commande |
| Confluences, empreinte, protocole inchangés | aucun fichier de `config/` ni de `fluxes.validation` modifié ; `SHIPPED_FINGERPRINT` inchangé (test existant) |
| Même fenêtre que le protocole | test : `window_days` = les 20 premières séances après le gel |
| Mêmes groupes et même test que le protocole | test : une cellule contenant les barres jugées redonne ses p au bit près |
| Pas d'anticipation dans le régime | test : mouvements de t-1 et suivants changés, régime de t identique |
| Découverte jamais testée | test : statut EXPLORATOIRE, aucune p |
| Holm sur toute la famille | test : p corrigées = Holm des 8 x n tests ; une cellule validée avec 8 tests ne l'est plus quand la famille double |

## 10. Limites

* Régime de la séance depuis son ouverture, pas un régime de plusieurs semaines (qu'il faudrait des
  dizaines de séances pour décrire). La première demi-heure reste indéterminée.
* Le t de la dérive ignore l'autocorrélation des mouvements : c'est une règle de classement, pas un test de
  tendance.
* Un régime couvre une partie des séances : avec 20 séances, beaucoup de cellules resteront ÉCHANTILLON
  INSUFFISANT ou n'atteindront pas les 10 séances qu'exige une première validation. NON SUPÉRIEURE ou
  ÉCHANTILLON INSUFFISANT ne prouvent pas l'absence d'effet.
* Les quatre confluences ont été trouvées sur les séances de découverte : leurs chiffres y sont optimistes
  par construction.

## 11. Reproduction

Les mêmes tables et le même registre donnent les mêmes nombres (graines fixées, aucun parallélisme : un
seul cœur). Durée : quelques secondes.
