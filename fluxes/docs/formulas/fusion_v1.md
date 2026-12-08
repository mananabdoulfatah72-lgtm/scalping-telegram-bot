# Table de fusion v1 : une ligne par barre, tout ce que FLUXES savait à sa clôture

**Statut : NON VALIDÉ STATISTIQUEMENT.** La table rassemble, pour chaque barre de la séance
régulière, les conditions de tous les moteurs et les événements du flux ES connus à sa clôture,
puis, à part, ce qui a suivi par horizon. Elle décrit vos enregistrements ; elle ne dit pas qu'une
combinaison fonctionne. Seul le protocole des confluences gelées (`docs/formulas/confluences_v1.md`)
juge une combinaison, et seulement sur les séances qui suivent son gel.

- Code : `src/fluxes/intelligence/fusion.py` (identifiant `fusion_v1` ; fonctions pures, aucune
  lecture de l'horloge) ; assemblage dans le rejeu commun (`src/fluxes/cli.py`, `_OutcomeOutput`).
- Commande : `uv run fluxes orderflow rejouer --resultats` (avec `--resume` pour un bilan court).
  La table est écrite à côté des résultats futurs (`docs/formulas/resultats_futurs_v1.md`).
- Sortie (usage personnel, ne pas publier : elle contient des valeurs dérivées de FederGEX) :
  `reports/resultats/fusion_rejeu_<suffixe>.csv`, séparateur « ; », virgule décimale, UTF-8 avec
  BOM (lisible tel quel par un tableur français). Le suffixe est l'enregistrement
  (`--enregistrement`), le jour (`--jour`) ou `tout`.
- Rien ne déclenche quoi que ce soit : FLUXES ne passe, ne modifie ni n'annule aucun ordre.

## 1. Correspondance avec le cahier des charges

| Exigence | Où |
|---|---|
| Fusionner order flow, volatilité, structure, GEX, Gamma Dynamics et Greeks dans un même cadre (votre demande ; chapitre 6) | une ligne par barre, une colonne par condition de chaque moteur |
| Chaque dimension étudiable et combinable | colonnes `c:` et événements, lus par les confluences |
| Replay sans biais d'anticipation, sans information future, données manquantes explicites (9) | sections 3 et 4 |
| Ne jamais produire un signal dépendant de données périmées (4) | fraîcheur options, complétude des données, moteurs arrêtés (section 4) |
| Conserver les données brutes justificatives (4) | chaque ligne renvoie à sa barre ; les fichiers détaillés des moteurs restent à côté |

## 2. Colonnes

Dans l'ordre du fichier :

| Colonne | Contenu |
|---|---|
| `symbole`, `instrument` | contrat (ESZ6…) et racine (ES, MES) |
| `jour` | séance (calendrier CME) : la date de New York de la séance régulière |
| `barre_debut_utc` | début de la barre, UTC, nanosecondes |
| `connue_utc`, `connue_locale` | clôture de la barre plus le délai de grâce : à partir de là, la ligne était connue |
| `qualite_barre` | qualité de la barre (OK, DEGRADED…) |
| `donnees_prix`, `donnees_agresseur`, `donnees_carnet` | OUI si ces données sont complètes sur la barre |
| `moteurs_arretes` | moteurs arrêtés par une erreur interne à ce moment (orderflow, structure, volatilite, options, intermarche) |
| `couts` | hypothèse de coûts des résultats, écrite en entier |
| `empreinte` | empreinte des paramètres (section 5) |
| `c:<dimension>` | une colonne par condition (section 3) ; vide si le moteur ne l'a pas donnée |
| `evenements` | événements du flux ES de qualité OK, connus pendant la barre, `source/GENRE/SENS` (`-` sans sens), séparés par « \| » |
| `evenements_degrades` | les mêmes, trouvés sur des données d'une autre qualité : ni présents ni absents |
| `evenements_options` | événements des moteurs options connus pendant la barre (listés seulement en v1) |
| `f:<horizon>:statut` | COMPLET, INCOMPLET ou HORS_SEANCE (`resultats_futurs_v1`) |
| `f:<horizon>:mouvement_ticks`, `plus_haut_ticks`, `plus_bas_ticks` | mouvement de la sortie, extrêmes favorables et défavorables, en ticks |
| `f:<horizon>:net_achat_usd`, `net_vente_usd` | résultat net d'un contrat acheté ou vendu à l'entrée, après coûts |

Horizons : 30 s, 1 min, 2 min, 5 min, 15 min, 30 min, 1 h, 2 h, fin de séance
(`config/horizons.yaml`).

## 3. Conditions (colonnes `c:`) et leurs valeurs

| Dimension | Moteur | Valeurs connues |
|---|---|---|
| `periode` | volatilité v1 | ASIE, EUROPE, OUVERTURE, MATINEE, MIDI, APRES_MIDI, CLOTURE, APRES_SEANCE (`config/volatility.yaml`), HORS_PERIODE |
| `volatilite` | volatilité v1 | FAIBLE, NORMALE, FORTE |
| `tendance_volatilite` | volatilité v1 | CONTRACTION, STABLE, EXPANSION |
| `directionnalite` | volatilité v1 | RANGE, INTERMEDIAIRE, DIRECTIONNEL |
| `volume` | volatilité v1 | FAIBLE, HABITUEL, ELEVE |
| `structure` | structure de marché v1 | HAUSSIERE, BAISSIERE, INDETERMINEE |
| `regime_structure` | structure de marché v1 | DIRECTIONNEL, ROTATIONNEL, INTERMEDIAIRE |
| `options_fraicheur` | options v1 | OK, PERIME, ABSENTE |
| `options_spot_zero_gamma` | options v1 (4.1, 4.2) | AU_DESSUS, AU_DESSOUS, AU_NIVEAU |
| `options_niveaux_majeurs` | options v1 | AU_DESSUS_DES_DEUX, AU_DESSOUS_DES_DEUX, ENTRE_LES_DEUX |
| `options_gex_vol`, `options_gex_oi`, `options_dex` | options v1 | POSITIF, NEGATIF, NUL |
| `options_vanna`, `options_charm` | options v1 (4.3) | POSITIF, NEGATIF, NUL |
| `options_variation_gex_vol_5min` | options v1 (4.2) | NON_SIGNIFICATIVE, HAUSSE_SIGNIFICATIVE, BAISSE_SIGNIFICATIVE |
| `intermarche_correspondance` | intermarché v1 (4.7) | OK, REJETE, NON_MESURE |
| `intermarche_es_zero_gamma`, `intermarche_es_majeur_positif`, `intermarche_es_majeur_negatif` | intermarché v1 | AU_DESSUS, DANS_LA_ZONE, AU_DESSOUS |

**INDETERMINE** et **INDISPONIBLE** disent que la valeur n'est pas connue (historique trop court,
moteur arrêté, donnée absente) : ce ne sont jamais des conditions. ABSENTE, PERIME, NON_MESURE et
INDETERMINEE (structure) sont des valeurs connues : elles décrivent un état réel du flux ou du
marché. La signification de chaque valeur est dans la fiche de son moteur.

## 4. Ce qui était connu, et seulement cela

- Les conditions sont celles que les moteurs avaient à la clôture de la barre, dans l'ordre des
  données reçues. Les rangs (volatilité, options) ne comparent qu'aux séances antérieures à celle de
  la barre.
- Le contexte options est celui de la minute SPX close par la fin de la barre, et PERIME si son
  dernier snapshot était trop ancien. L'intermarché vient de la dernière réponse utilisable reçue
  avant la fin de la barre.
- Un événement figure à la barre pendant laquelle il est devenu connu, jamais à une barre antérieure.
  Il n'est « absent » que si son moteur tournait et si les données dont son genre a besoin étaient
  complètes sur la barre :
  - les retraits et reconstitutions de liquidité ont besoin du carnet ;
  - les suivis (continuation, échec de continuation, suivi indéterminé) ont besoin des prix ;
  - les autres événements order flow ont besoin du côté agresseur ;
  - les événements structure et volatilité ont besoin des prix.
- Les colonnes `f:` sont l'avenir de la ligne : ce ne sont jamais des conditions.
- Rejouer la même archive avec la même configuration redonne le même fichier, octet pour octet.

## 5. Empreinte des paramètres

L'empreinte (16 caractères) est le hachage canonique de tout ce qui donne leur sens aux conditions :
- les identifiants de formule de chaque moteur ;
- la durée de barre et le délai de grâce ;
- les paramètres de l'order flow, de la structure, de la volatilité, des options et de
  l'intermarché ;
- les horizons et les coûts.

Deux lignes d'empreintes différentes ne se comparent jamais : une confluence gelée n'est jugée que
sur les lignes de l'empreinte de son gel. Après une modification de la configuration ou une mise à
jour qui change une formule, une confluence doit être gelée à nouveau, sous un nouvel identifiant.

## 6. Limites de la v1

- Un événement compte à la seule barre où il devient connu. Il n'existe pas de fenêtre « dans les N
  dernières barres ». Deux événements dans la même barre sont donc rares : une confluence en exige
  au plus un en pratique, avec des états.
- Les événements options sont listés, pas encore utilisables comme conditions. Le contexte options
  passe par les colonnes `c:options_…` et `c:intermarche_…`.
- Seules les barres de la séance régulière sont des lignes.
- Une barre rejouée dans deux rejeux (par jour, puis `tout`) figure dans deux tables : l'évaluation
  refuse de la compter deux fois et demande de choisir les tables.
