# Audit des données v1 (phase 1 de la directive de recherche)

Commande : `uv run fluxes audit donnees [--jours AAAA-MM-JJ ...] [--tables FICHIER ...] [--sans-fusion]`.
Code : `src/fluxes/runtime/data_audit.py` (collecte), `src/fluxes/runtime/data_audit_render.py` (registre,
rapport, tables). Tests : `tests/unit/test_data_audit.py` (archives SYNTHETIC_TEST).

Lecture seule. Rien n'est réparé, complété ni estimé. Aucune valeur de marché n'est écrite : le rapport ne
contient que des comptes, des parts, des délais et des noms de champs.

## 1. Trois niveaux, jamais confondus

| Niveau | Définition | Source |
|---|---|---|
| Archivé | lignes de la passerelle et réponses FederGEX des segments scellés, chaque segment vérifié contre son manifeste (empreinte du fichier, de chaque enregistrement, nombre d'enregistrements) | `iter_verified` |
| Exploitable | lignes acceptées par le contrôle strict du protocole ; réponses qui sont des snapshots du canal ; périodes que l'inventaire du jour n'exclut pas (trous, contenu FIGE / PERIME / INVALIDE, segments non scellés ou corrompus) | `parse_message`, `parse_snapshot`, `build_inventory` |
| Intégré | barres des tables de fusion des rejeux (celles qu'étudie le laboratoire) | `reports/resultats/fusion_rejeu_*.csv` |

Une journée de New York regroupe les enregistrements par heure de réception (23 ou 25 heures lors d'un
changement d'heure). La séance régulière est celle de `config/sessions.yaml`.

## 2. Passerelle Quantower, par jour, symbole et type de message

| Mesure | Formule | Remarque |
|---|---|---|
| Lignes, en séance | comptes exacts par type (`trade`, `quote`, `l2`, `dom`, `mbp`) | les lignes rejetées sont comptées à part, avec leur raison |
| Cadence | messages reçus pendant chaque seconde de la séance ; médiane, 95e centile, maximum, part des secondes sans message | exacte |
| Passerelle - source | `tb - ts` | deux horloges : la source (via Quantower) et le PC |
| Réception - passerelle | `t_recv - tb` | une seule horloge : le PC |
| Réception - source | `t_recv - ts` | |
| Heures hors ordre | `ts` inférieur au précédent du même symbole, type et liaison | |
| Nature des heures | parts `U`, `L`, `N`, `absent` | |
| Séquence | trous de `seq` par session de passerelle : pendant une liaison, ou entre deux liaisons (passerelle sans récepteur) ; retours en arrière | |
| Champs | par champ : présent, `null`, absent ; usage par FLUXES (registre) | |
| Valeurs | distribution des champs catégoriels (`aggr`, `tdir`, `side`, `closed`, `implied`), au plus 12 valeurs distinctes par champ | |
| Grille du tick | prix (`trade`, `l2`) non multiples du `sym_tick_size` annoncé par le hello | |
| Cotations croisées | `bid >= ask` | |
| Carnet | niveaux réellement transmis par côté et par instantané (`mbp`, `dom`) ; champs des niveaux présents ; prix en double dans un instantané `dom` ; messages `l2` où un prix porte plusieurs identifiants vivants | signes d'un carnet ordre par ordre |
| Liaison | configuration annoncée par le hello ; états des battements ; file d'attente maximale ; pertes déclarées (`drop_full`, `lost_write`, `n_err`, `drop_noclient`) par différence entre le premier et le dernier compteur de chaque liaison | |

Les délais sont rangés dans des classes logarithmiques signées de rapport 10^(1/20) (environ 12 %) à
partir de 1 µs. Un quantile est la borne haute de sa classe, écrite « ≤ ». Le nombre, la moyenne, le minimum,
le maximum et le nombre de délais négatifs sont exacts. Un délai négatif signifie une heure source
postérieure à la réception, donc des horloges décalées : il est compté, jamais corrigé.

## 3. FederGEX, par jour et canal

| Mesure | Formule |
|---|---|
| Réponses | valides, illisibles, invalides et erreurs HTTP (inventaire) |
| Identiques | empreinte du contenu (hors champs volatils de la correspondance) égale à celle de la réponse valide précédente |
| Statuts | valeurs de `status` |
| Intervalle | écart de réception entre deux réponses valides de la séance |
| Délais | réception - `timestamp` ; `age_ms` annoncé ; réception - `fetchedAt` ; réception - plus ancien `state.*.sourceTimestamp` |
| Chemins | chaque chemin feuille (notation de l'audit : `a.b`, `a[]`, `state.*`) : réponses qui l'ont, valeurs, `null`, non finies, texte ou booléen, zéro ; chemins de la correspondance absents ; chemins inconnus |

Quantiles exacts (rang le plus proche), toutes réponses comprises.

## 4. Registre : brut, calculé, approximation

* **BRUTE** : champ transmis tel quel par la source.
* **CALCULEE** : fonction exacte de champs bruts (signe, somme, rang).
* **APPROXIMATION** : estimation de ce qui n'est pas observé directement.

Le registre est écrit d'après le code des moteurs et contrôlé par les tests :

* Chaque champ que la passerelle peut envoyer est classé : lu par le moteur order flow, ou non lu. Le test
  compare cette liste au protocole.
* Chaque chemin FederGEX est classé :
  * `LU` : lu par un moteur, par le moniteur de fraîcheur ou par la validation ;
  * `NORMALISE_NON_LU` : normalisé par la correspondance mais lu par aucun moteur ;
  * `CONNU_NON_LU` : connu mais volontairement non normalisé ;
  * `INCONNU` : absent de la correspondance.

  Le test vérifie que chaque chemin dit lu est bien lu par la correspondance.
* Les événements du flux ES sont classés selon leur besoin de données (`fusion.data_need`) :
  * prix : CALCULEE ;
  * agresseur : CALCULEE sur un champ brut de la plateforme, dont la provenance bourse n'est pas prouvée ;
  * carnet : APPROXIMATION, car les ajouts et retraits sont déduits des variations de taille affichée, et
    les annulations ne se distinguent pas des exécutions.
* Les conditions de la table de fusion sont classées par préfixe. Les niveaux SPX ramenés sur ES sont une
  APPROXIMATION.

## 5. Sorties

`reports/audit/<AAAA-MM-JJ_HHMMSS>/` sur le PC, exclu de Git :

* `1_audit_donnees.md` ;
* `audit_passerelle.csv` et `audit_passerelle_champs.csv` ;
* `audit_federgex.csv` et `audit_federgex_chemins.csv` ;
* `audit_integre.csv` ;
* `audit_registre.csv` ;
* `provenance.json` : commande, jours, mode, tables lues, version de la correspondance, version du code.

## 6. Limites

* Le registre dit ce que lit le code à cette version. Il ne prouve pas qu'un champ lu soit juste : la
  justesse relève des recettes et des validations (`fluxes valider ...`).
* Une liaison sans battement final n'a pas de différence de compteurs : ses pertes déclarées ne sont pas
  comptées. Les trous de séquence le sont toujours.
* La cadence et les délais décrivent la réception par FLUXES. Ils ne décrivent pas le marché lui-même.
