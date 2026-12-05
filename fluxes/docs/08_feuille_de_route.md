# 08 - Feuille de route

Numérotation du cahier des charges (chapitre 16, phases 0 à 8). Chaque exigence, avec son état et ses
preuves, est dans `09_matrice_de_conformite.md`. Au 2026-12-04, sur 783 exigences : 265 faites, 189
partielles, 329 à faire, aucune bloquée.

« Fait » veut dire : code écrit et testé, et pour une source, essayée sur vos données réelles. Cela ne
veut jamais dire « rentable ». Une configuration, une formule ou une confluence n'est jugée utile
qu'après une validation statistique indépendante (phase 6), hors échantillon et après coûts. Des
tests logiciels qui passent n'en disent rien.

## Objectif

FLUXES est un moteur quantitatif de recherche et d'aide à la décision pour ES et MES. Il mesure
plusieurs dimensions du marché, les confronte statistiquement, puis présente des scénarios
justifiés. L'order flow n'est qu'une de ces couches.

L'exécution reste entièrement manuelle : FLUXES ne contient aucune commande d'ordre.

## État par phase (2026-12-04)

| Phase | Contenu | État |
|---|---|---|
| 0 - Audit de l'environnement | PC Windows 11, Python 3.14, `C:\FLUXES` | **terminée** : installation et recettes faites sur votre PC |
| 1 - Architecture et contrats | modules, schémas, temps, unités, provenance, erreurs, stockage brut, configuration | **terminée** |
| 2 - FederGEX | SPX et SPY réels, champs, fraîcheur, limites de requêtes, archive brute | **opérationnelle en direct** ; sens des champs et règle des unités confirmés par le support (2026-12-04) ; restent l'unité et l'échéance des IV et quelques champs annexes |
| 3 - Futures via Quantower (Rithmic) | MBP-10 réel, Time & Sales avec côté agresseur fourni, rejeu | **opérationnelle en direct** ; restent une coupure de la connexion Rithmic et le roulement vers H7 |
| 4 - Moteurs analytiques | un moteur indépendant et testé par dimension | **en cours** : order flow v0 opérationnel en direct, v1 écrit et testé ; les autres moteurs sont à faire (tableau suivant) |
| 5 - Multi-couches et multi-horizons | configurations A à F du cahier, contradictions, horizons scalping, intraday et day trading | à faire |
| 6 - Validation quantitative | replay, in-sample, hors échantillon, walk-forward, ablation, robustesse, coûts | à faire : l'outillage peut se construire sur données synthétiques ; son verdict exige plusieurs semaines de données réelles |
| 7 - Interface | terminal en lecture seule | à faire, après des calculs validés |
| 8 - Mode ombre en direct | scénarios horodatés sans ordre, mesurés après coup | à faire |

Contrôleur de risque (chapitre 11) : la politique Apex est complète et vérifiée dans
`config/risk/apex_50k.yaml` (règles du texte officiel et vos limites internes, 2026-12-04). Le
contrôleur est avancé juste après la collecte (ordre révisé le 2026-12-05, ci-dessous). Il lira le
solde et le P&L de votre compte en lecture seule dans Quantower, par un composant séparé de la
passerelle de marché (décidé le 2026-12-04, voir `docs/01`).

## Dimensions à étudier et à combiner

| Dimension | Source réelle | Moteur | État |
|---|---|---|---|
| Time & Sales, delta, CVD | Quantower ; côté agresseur fourni, jamais estimé | order flow v0 | opérationnel en direct |
| Footprint | idem | order flow v0 ; déséquilibres v1 | v0 en direct ; v1 testé, non validé |
| Carnet MBP-10, liquidité | Quantower, 10 niveaux par prix (MBP, pas MBO) | order flow v0 ; flux du carnet v1 | v0 en direct ; v1 testé, non validé |
| Absorption, pulling et stacking | dérivés des deux lignes précédentes | order flow v1 | testé, non validé ; les annulations sont estimées |
| Structure des prix, VWAP | transactions enregistrées | Market Structure (4.5) | à faire |
| Volatilité et régimes | transactions enregistrées ; volatilité implicite FederGEX par strike (sens confirmé ; unité et échéance non précisées) | Volatility & Regime (4.6) | à faire |
| Options SPX et SPY | FederGEX, voir ci-dessous | Options, Gamma Dynamics, Greeks (4.1 à 4.3) | ingestion en direct ; moteurs à faire |
| Relation ES et SPX | prix ES et spot SPX alignés dans le temps | Cross-Market (4.7) | à faire : basis mesuré avec son incertitude, jamais un strike SPX recopié en niveau ES |

Champs FederGEX vus dans les vraies réponses, et dont le sens est confirmé par écrit par le support
(2026-12-04) :

* zero gamma, gamma majeurs positif et négatif, GEX net par volume et par OI ;
* gamma par strike ;
* Flow (variations les plus significatives) et Build (cumul du GEX Volume depuis l'ouverture) ;
* DEX, Vanna et Charm, SPX et SPY seulement : profil par strike, agrégats et extrêmes ;
* volatilité implicite des calls et des puts par strike, quand elle est disponible ; son unité et
  son échéance ne sont pas précisées ;
* fraîcheur et horodatages.

Règles d'usage pour les moteurs options :

* les expositions sont dans l'échelle propre au fournisseur : jamais converties en dollars, jamais
  comparées ni additionnées d'une exposition à l'autre ;
* formules et conventions de signe ne sont pas divulguées : aucune lecture directionnelle d'un signe
  sans validation statistique ;
* ce sont des expositions modélisées, pas un relevé des positions des teneurs de marché.

Limites de FederGEX :

* ses données ne couvrent que la séance régulière américaine ;
* seul l'instantané courant est documenté ; sans collecte par FLUXES, il n'y a pas d'historique
  options.

## Architecture de recherche à construire (phases 5 et 6)

1. **Moteurs indépendants.** Chacun a son paquet, sa formule documentée et ses tests. Ses sorties
   sont horodatées (heure de l'événement et heure de calcul) et portent leur provenance et leur
   qualité. L'order flow et FederGEX suivent déjà ce contrat.
2. **Données normalisées et analytiques** (chapitre 9), stockées en colonnes et séparées du brut.
   * Une table de caractéristiques par barre et par instrument, où chaque dimension se joint à date :
     une valeur n'entre qu'après son heure de calcul, pour qu'il n'y ait aucune anticipation.
   * Une valeur manquante reste indisponible ; elle n'est jamais remplie.
3. **Résultats futurs** dans une table séparée : rendement, MFE et MAE par horizon, en ticks, après
   coûts. Les caractéristiques ne les voient jamais.
4. **Registre des configurations** (chapitre 12). Chaque configuration a :
   * un identifiant et une version ;
   * une hypothèse, des entrées, des paramètres et des règles ;
   * ses jeux de données ;
   * ses résultats, en ajout seul.
5. **Moteur de validation** (chapitre 10) :
   * découpage chronologique, walk-forward avec purge entre apprentissage et test ;
   * une période finale hors échantillon, jamais utilisée pour régler ;
   * ablation : chaque configuration comparée à elle-même privée d'une couche (options, order flow,
     structure, volatilité), et configurations A à F comparées entre elles ;
   * sensibilité des paramètres ;
   * tests multiples, en déclarant le nombre de configurations essayées ;
   * intervalles de confiance ;
   * résultats par session et par régime, après commissions et glissement.
6. **Mode ombre.** Les scénarios du direct sont horodatés puis mesurés après coup, sans ordre.

## Chemin critique : les données

Aucune validation statistique n'est possible avant plusieurs semaines de données réelles. Chaque
séance non enregistrée est perdue pour le contexte options.

À chaque séance régulière, une seule commande suffit : `fluxes seance` (2026-12-05).

1. **Contrôles avant le départ.**
   * Clé FederGEX présente et port de la passerelle libre.
   * Place sur le disque, estimée d'après le débit de vos propres archives.
   * Écart de l'horloge du PC, mesuré auprès d'un serveur de temps et jamais corrigé. Hors
     tolérance, la séance ne part pas sans `--malgre-horloge`.
2. **Les deux suivis côte à côte.** Le suivi FederGEX (affichage calme) et le suivi order flow
   tournent chacun dans son propre processus : l'arrêt de l'un n'arrête pas l'autre.
3. **Arrêt en fin de séance régulière** : 16:00 New York par défaut, ou `--jusqua` / `--duree`.
4. **Inventaire du jour** (aussi seul : `fluxes inventaire`), puis un bilan dans
   `reports/seance/`. Pour chaque flux, il donne :
   * la part de la séance réellement utilisable ;
   * chaque trou, avec son heure et sa cause ;
   * les segments non scellés ou corrompus.

État : écrit et testé sur données synthétiques, **pas encore essayé sur votre PC**. Les deux
commandes séparées (`fluxes federgex suivre`, `fluxes orderflow suivre`) restent le repli.

Resynchroniser l'horloge du PC avant la séance (`w32tm /resync`). Idéalement, enregistrer aussi la
nuit, pour les plus hauts et plus bas de la nuit et de la veille. Une heure de séance ES en milieu
de journée occupe environ 42 Mo d'archive compressée ; l'ouverture est plus chargée.

## Ordre de construction proposé (révisé le 2026-12-05)

Votre évaluation Apex dure encore une trentaine de jours, soit environ 18 séances régulières :

* Noël et le jour de l'an sont fermés ;
* le 24 décembre est écourté ;
* le roulement de ESZ6 vers ESH7 a lieu vers le 10 décembre.

C'est trop peu pour valider statistiquement une configuration. Pendant l'évaluation, toutes les
analyses de FLUXES restent donc des recherches (`RESEARCH_ONLY`), jamais des signaux. Ce qui peut
servir tout de suite ne demande aucune validation statistique : contrôler les règles du compte et
vos limites. Le contrôleur de risque passe donc juste après la collecte.

1. Stabiliser l'order flow v1 : le rejeu de l'heure enregistrée est fait. Restent un suivi en
   direct, puis le gel.
2. Collecte de séance en une commande (`fluxes seance`) : écrite et testée ; essai réel à faire.
3. Contrôleur de risque Apex, déterministe et sans aucune action sur le compte.
   * **Contrôle d'un plan avant l'entrée.** La perte au stop vaut distance × taille × valeur du
     tick, plus commissions et glissement supposé ; elle doit rester au plus à 250 $. Sont aussi
     contrôlés :
     - l'objectif gain/risque ;
     - le budget restant du jour ;
     - les pertes consécutives ;
     - la distance au seuil de liquidation ;
     - le temps restant avant 16:59.
   * **Suivi en séance** (seuil suiveur, pertes du jour, alertes). Il demande le lecteur de compte
     en lecture seule : un composant séparé de la passerelle de marché, à essayer sur votre compte.
4. Couche de données normalisées : la table de caractéristiques à date (order flow et champs
   FederGEX observés) et la table des résultats futurs.
5. Moteurs Market Structure (VWAP, ranges, sommets et creux, cassures) et Volatility & Regime. Ils
   donnent un contexte descriptif, présenté comme tel.
6. Moteurs options sur les champs FederGEX réels uniquement, et correspondance ES et SPX avec son
   incertitude.
7. Registre des configurations et moteur de validation (walk-forward, hors échantillon, ablation).
   Ils sont testés sur données synthétiques, puis appliqués quand l'historique suffit.
8. Ensuite, dans l'ordre :
   * configurations A à F, contradictions et multi-horizons ;
   * moteur de décision ;
   * mode ombre ;
   * interface.
