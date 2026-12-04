# 09 - Matrice de conformité au cahier des charges

> Fichier **généré** à partir de `docs/conformite/*.yaml` par `uv run fluxes conformite --ecrire`.
> Ne pas le modifier à la main : un test vérifie qu'il correspond exactement au registre.

Référence : FLUXES — Cahier des charges technique principal, suivi de la première instruction (reçu le 2026-12-03, 927 lignes non vides, empreinte SHA-256 `39871aa851420aad…`).

## Comment lire cette matrice

Chaque ligne de votre cahier des charges y figure, avec un état :

* ✅ **Fait** : réalisé et vérifié par un test automatique, un essai sur données réelles ou, pour un document ou une règle de travail, un contrôle explicite ;
* 🟡 **Partiel** : une partie existe (preuves citées), « Reste » dit ce qui manque ;
* ⬜ **À faire** : pas encore commencé, phase prévue indiquée ;
* ⛔ **Bloqué** : impossible d'avancer sans un élément extérieur (« Dépend de »).

Les titres et les lignes d'introduction (« Analyser : », « Détecter : »...) sont rattachés à leur section sans état propre.

## Comment la vérifier vous-même

Trois contrôles automatiques, relancés à chaque exécution des tests, empêchent cette matrice de mentir :

1. chaque preuve citée (fichier ou test) doit exister, et rien n'est marqué « Fait » sans test, essai réel ou contrôle ;
2. la couverture : la copie exacte de votre cahier (`docs/conformite/cahier_des_charges.txt`) est comparée au registre ligne à ligne et dans l'ordre : aucune ligne oubliée, aucune ligne inventée ;
3. ce document est régénéré à partir du registre et comparé au fichier enregistré.

Depuis `C:\FLUXES\fluxes`, en PowerShell :

```powershell
uv run fluxes conformite
```

Pour vérifier que cette copie est bien votre texte, enregistrez votre propre exemplaire au format « Texte (UTF-8) » puis comparez-le ; « texte identique à la référence : oui » prouve qu'il s'agit du même texte, ligne pour ligne :

```powershell
uv run fluxes conformite --cahier "C:\FLUXES\mon_cahier_des_charges.txt"
```

## Synthèse

783 exigences : 257 faites, 175 partielles, 349 à faire, 2 bloquées.

| Chapitre | Exigences | ✅ Fait | 🟡 Partiel | ⬜ À faire | ⛔ Bloqué |
|---|---:|---:|---:|---:|---:|
| 0. En-tête du cahier des charges | 8 | 7 | 1 | 0 | 0 |
| 1. Mission générale | 19 | 0 | 8 | 11 | 0 |
| 2. Principes d'ingénierie non négociables | 20 | 9 | 7 | 4 | 0 |
| 3. Sources et intégration des données | 112 | 79 | 32 | 1 | 0 |
| 4. Moteurs quantitatifs principaux | 127 | 19 | 7 | 100 | 1 |
| 5. Moteur multi-horizons | 70 | 1 | 5 | 64 | 0 |
| 6. Intelligence multi-couches et contradictions | 33 | 0 | 6 | 27 | 0 |
| 7. Moteur directionnel et justification des scénarios | 34 | 17 | 16 | 1 | 0 |
| 8. Qualité et synchronisation des données | 22 | 9 | 13 | 0 | 0 |
| 9. Historique, replay et mode ombre | 39 | 2 | 9 | 28 | 0 |
| 10. Validation quantitative | 33 | 0 | 1 | 32 | 0 |
| 11. Gestion du risque | 29 | 1 | 25 | 2 | 1 |
| 12. Configurations et recherche | 17 | 0 | 2 | 15 | 0 |
| 13. Interface du terminal | 52 | 1 | 1 | 50 | 0 |
| 14. Sécurité et conformité | 11 | 11 | 0 | 0 | 0 |
| 15. Structure du projet | 36 | 16 | 20 | 0 | 0 |
| 16. Méthode de développement | 41 | 31 | 5 | 5 | 0 |
| 17. Critères d'acceptation | 21 | 16 | 3 | 2 | 0 |
| 18. Première mission | 21 | 20 | 1 | 0 | 0 |
| DF. Directive finale | 15 | 1 | 9 | 5 | 0 |
| PI. Première instruction | 23 | 17 | 4 | 2 | 0 |
| **Total** | 783 | 257 | 175 | 349 | 2 |

## Éléments extérieurs attendus

| Dépendance | Ce qu'il faut | Exigences concernées |
|---|---|---:|
| `rithmic` | Flux futures réel ES/MES. Voie retenue : connexion Rithmic de votre compte Apex dans Quantower, lue par la passerelle de données FLUXES (API officielle Quantower, en local). Opérationnelle en direct : recettes du 2026-12-04 sur MESZ6 (nuit, 8 critères sur 8) et ESZ6 (séance américaine, 7 sur 8). Restent : l'horloge du PC, une coupure de la connexion Rithmic, le roulement de décembre. Voir docs/07. | 177 |
| `apex` | Règles de votre évaluation Apex Legacy 50K confirmées le 2026-12-04 par le texte officiel fourni par vous (config/risk/apex_50k.yaml) ; vos limites personnelles (perte journalière, risque par position...) restent à fixer. Voir docs/05. | 11 |
| `commissions` | Commissions Rithmic d'Apex relevées le 2026-12-04 : ES 3,98 $, MES 1,02 $ aller-retour (config/costs.yaml), à confirmer sur un relevé de votre compte ; le glissement reste à mesurer. | 10 |
| `support_federgex` | Réponses du support FederGEX : unités des valeurs, signification exacte de certains champs (state.delta, callIv, putIv...), méthodologie. Voir docs/07. | 19 |
| `pc_windows` | Votre PC Windows 11 : installation, recettes live (MES, ES) et suivi FederGEX en séance faits le 2026-12-04 ; chaque nouvel essai réel s'y exécute. La session de développement tourne sous Linux et n'a pas accès à votre PC. | 6 |
| `historique` | Plusieurs semaines de données réelles collectées (FederGEX et Rithmic) : aucune validation statistique n'est possible avant. | 93 |

## Détail

### 0. En-tête du cahier des charges

#### 0 — En-tête

| ID | Exigence du cahier | État | Phase | Preuves, reste à faire |
|---|---|---|---:|---|
| 0.01 | Environnement : Windows 11 | ✅ Fait | 0 | Preuves : `scripts/audit_windows.ps1`, `scripts/bootstrap.ps1`, `docs/06_environnement_windows.md`<br>Essai réel : 2026-12-04 : installation complète par scripts/installer.ps1 sur votre PC Windows 11 (Python 3.14 par bootstrap.ps1, dépendances verrouillées, passerelle compilée et installée dans Quantower), puis recette live exécutée depuis C:\FLUXES\fluxes |
| 0.02 | Dossier principal : `C:\FLUXES` | ✅ Fait | 0 | Preuves : `scripts/bootstrap.ps1`<br>Essai réel : 2026-12-04 : FLUXES installé et exécuté dans C:\FLUXES\fluxes (installation et recette live) |
| 0.03 | Langage : Python 3.14, sous réserve de compatibilité des dépendances | ✅ Fait | 0 | Preuves : `pyproject.toml`, `uv.lock`, `docs/06_environnement_windows.md`<br>Essai réel : 2026-12-03 : suite de tests complète réussie sous Python 3.14.6 (Linux) ; les 37 dépendances existent en roues Windows pour Python 3.14 |
| 0.04 | Données options : API FederGEX Elite | ✅ Fait | 0 | Preuves : `src/fluxes/ingestion/federgex/client.py`, `test_federgex_ingestion.py::test_header_auth_and_url`<br>Essai réel : 2026-12-03 : 54 requêtes réelles, 54 réponses HTTP 200 (SPX et SPY pendant la séance et à la clôture ; NDX, QQQ, GLD et USO après la clôture), conservées octet pour octet |
| 0.05 | Données futures : Rithmic via une connexion Apex Trader Funding autorisée | ✅ Fait | 0 | Preuves : `bridges/quantower/FluxesDataBridge/FluxesDataBridge.cs`, `src/fluxes/ingestion/quantower/receiver.py`, `test_quantower_bridge_dotnet.py::test_real_bridge_streams_to_the_python_receiver`, `test_quantower_bridge_safety.py::test_no_order_position_or_account_api`, `test_quantower_bridge_safety.py::test_only_loopback_networking`, `test_quantower_bridge_safety.py::test_strategy_has_no_account_input`<br>Essai réel : 2026-12-04, recette live de 600 s sur votre PC (MESZ6, connexion Rithmic de votre compte Apex dans Quantower) : 8 critères sur 8 ; aucune perte pendant les liaisons ; enregistrement relu à l'identique (rapport complet sur votre PC, reports/quantower, non publié)<br>Note : Voie : connexion Rithmic de votre compte Apex dans Quantower -> passerelle de données (API officielle Quantower) -> FLUXES, en local (127.0.0.1). FLUXES ne se connecte pas lui-même à Rithmic et ne détient aucun identifiant de trading. Stockage : accord officiel d'Apex déclaré par vous le 2026-12-04. |
| 0.06 | Instruments principaux : ES et MES | ✅ Fait | 0 | Preuves : `config/instruments.yaml`, `test_core_instruments.py::test_project_instrument_file_is_consistent`, `test_core_instruments.py::test_dollar_value`<br>Essai réel : 2026-12-04 : MES reçu en direct (MESZ6, recette 8/8) ; 2026-12-04, 9 h 57 à 10 h 07 New York (séance américaine), ESZ6 : recette 7 critères sur 8 (déconnexion non provoquée, prouvée sur MESZ6) ; MBP-10 sur 100 % des instantanés ; côté agresseur sur 100 % des transactions ; environ 1,2 million d'événements sans perte ; rejeu identique |
| 0.07 | Style de trading : multi-horizons, du scalping au day trading | 🟡 Partiel | 0 | Preuves : `src/fluxes/core/enums.py`, `config/costs.yaml`, `test_contracts.py::test_candidate_invariants`<br>**Reste :** moteurs par horizon et comparaison (phases 5 et 6), voir chapitre 5 |
| 0.08 | Exécution : entièrement manuelle, aucune transmission automatique d'ordres | ✅ Fait | 0 | Preuves : `test_no_order_capability.py::test_no_order_function_defined_or_called`, `test_no_order_capability.py::test_order_message_names_appear_only_where_forbidden`, `test_no_order_capability.py::test_outbound_guard_denies_by_default`, `test_no_order_capability.py::test_order_messages_refused_even_if_allowlisted`, `test_no_order_capability.py::test_source_tree_is_scanned` |

### 1. Mission générale

#### 1 — Mission générale

| ID | Exigence du cahier | État | Phase | Preuves, reste à faire |
|---|---|---|---:|---|
| 1.01 | Construire FLUXES comme un véritable moteur quantitatif d'analyse et d'aide à la décision sur les marchés futures et options. | 🟡 Partiel |  | Preuves : `docs/01_architecture.md`, `src/fluxes/contracts/scenario.py`, `test_contracts.py::test_candidate_invariants`<br>**Reste :** moteurs analytiques, intelligence multi-couches, validation et interface (phases 4 à 8) |
| 1.02 | FLUXES ne doit pas être un simple tableau de bord, un bot conventionnel ou une collection d'indicateurs techniques. | 🟡 Partiel |  | Preuves : `docs/01_architecture.md`, `docs/08_feuille_de_route.md`, `test_contracts.py::test_unvalidated_idea_is_research_only`<br>**Reste :** à démontrer par les moteurs ; l'interface ne sera construite qu'en phase 7 |
| 1.03 | Il doit collecter, contrôler, synchroniser, traiter, analyser et évaluer plusieurs dimensions du marché afin de détecter des configurations potentiellement exploitables. | 🟡 Partiel |  | Preuves : `src/fluxes/ingestion/federgex/client.py`, `src/fluxes/data_quality/gate.py`, `test_data_quality.py::test_gate_fails_closed_on_missing_feed`<br>Essai réel : 2026-12-03 : 54 requêtes réelles, 54 réponses HTTP 200 (SPX et SPY pendant la séance et à la clôture ; NDX, QQQ, GLD et USO après la clôture), conservées octet pour octet ; 2026-12-04 : flux futures MESZ6 reçu en direct (recette 8/8)<br>**Reste :** synchroniser, traiter, analyser et évaluer (phases 2 à 6)<br>**Dépend de :** rithmic |
| 1.04 | 1. Les expositions options et leur évolution. | ⬜ À faire | 4 | Note : Données FederGEX déjà collectées et archivées depuis le 2026-12-03 (voir 3.1). |
| 1.05 | 2. Les données GEX, Flow et Build de FederGEX. | ⬜ À faire | 4 | Note : Données FederGEX déjà collectées et archivées depuis le 2026-12-03 (voir 3.1). |
| 1.06 | 3. Les Greeks réellement disponibles. | ⬜ À faire | 4 | **Dépend de :** support_federgex<br>Note : Observés : groupe state (delta, vanna, charm) pour SPX et SPY uniquement ; unités à confirmer. |
| 1.07 | 4. Le carnet futures et sa profondeur. | ⬜ À faire | 4 | **Dépend de :** rithmic |
| 1.08 | 5. Les transactions exécutées et leur agressivité. | ⬜ À faire | 4 | **Dépend de :** rithmic |
| 1.09 | 6. L'Order Flow et la microstructure. | ⬜ À faire | 4 | **Dépend de :** rithmic |
| 1.10 | 7. La structure des prix. | ⬜ À faire | 4 | **Dépend de :** rithmic |
| 1.11 | 8. La volatilité et les régimes de marché. | ⬜ À faire | 4 | **Dépend de :** rithmic |
| 1.12 | 9. Les relations entre SPX, SPY et ES/MES. | ⬜ À faire | 4 | **Dépend de :** rithmic |
| 1.13 | 10. Les interactions et contradictions entre toutes ces dimensions. | 🟡 Partiel |  | Preuves : `src/fluxes/contracts/evidence.py`, `test_contracts.py::test_contradictory_and_insufficient`<br>**Reste :** moteur de contradictions (phase 5) |
| 1.14 | 11. La validation statistique et le contrôle du risque. | 🟡 Partiel |  | Preuves : `src/fluxes/contracts/risk.py`, `test_contracts.py::test_verdict_precedence`, `test_contracts.py::test_assessment_requires_all_mandatory_checks`<br>**Reste :** moteur de validation (phase 6) et contrôleur de risque (phase 5) |
| 1.15 | Chaque scénario proposé doit posséder une justification explicite, traçable et testable. | 🟡 Partiel |  | Preuves : `src/fluxes/contracts/scenario.py`, `test_contracts.py::test_candidate_invariants`, `test_contracts.py::test_directional_evidence_needs_usable_metrics`<br>**Reste :** moteur de scénarios (phase 5) |
| 1.16 | Le moteur doit aussi savoir rejeter une configuration lorsque les preuves sont insuffisantes, contradictoires, périmées ou non validées statistiquement. | 🟡 Partiel |  | Preuves : `test_contracts.py::test_candidate_invariants`, `test_contracts.py::test_unvalidated_idea_is_research_only`, `test_contracts.py::test_contradictory_and_insufficient`, `test_data_quality.py::test_gate_blocks_unusable_status`<br>**Reste :** moteur de scénarios (phase 5) et de validation (phase 6) |
| 1.17 | L'objectif n'est pas de multiplier les signaux. L'objectif est de détecter les configurations qui présentent un avantage mesurable, et de déterminer dans quelles conditions cet avantage existe. | ⬜ À faire | 6 | **Dépend de :** historique |
| 1.18 | Ne jamais garantir la rentabilité. | 🟡 Partiel |  | Preuves : `test_contracts.py::test_unvalidated_idea_is_research_only`<br>**Reste :** à respecter dans chaque sortie des moteurs et de l'interface<br>Note : Aucune sortie actuelle n'annonce de rentabilité ; une idée non validée reste RESEARCH_ONLY. |
| 1.19 | Ne jamais supposer que l'accumulation d'indicateurs améliore automatiquement les performances. | ⬜ À faire | 6 | **Dépend de :** historique<br>Note : Mesuré par les études d'ablation (chapitre 10) : le modèle complet n'est pas supposé supérieur. |

### 2. Principes d'ingénierie non négociables

#### 2 — Principes d'ingénierie non négociables

| ID | Exigence du cahier | État | Phase | Preuves, reste à faire |
|---|---|---|---:|---|
| 2.01 | Ne jamais inventer une donnée manquante. | 🟡 Partiel |  | Preuves : `test_core_metrics_canonical_ids.py::test_unavailable_metric_carries_reason_and_no_value`, `test_federgex_ingestion.py::test_registry_comes_from_the_specification`, `test_federgex_ingestion.py::test_discovery_inventory_and_matching`, `test_data_quality.py::test_nothing_received_is_unknown_not_ok`, `test_federgex_normalization.py::test_absent_null_and_wrong_types_are_never_filled_in`, `test_federgex_normalization.py::test_pulse_levels_keep_price_zero_and_sentinel_times`<br>**Reste :** fait pour la normalisation FederGEX ; à vérifier dans chaque moteur (phases 4 et 5) |
| 2.02 | Ne jamais remplacer silencieusement une donnée réelle par une donnée simulée. | ✅ Fait |  | Preuves : `test_storage.py::test_modes_never_mix`, `test_no_order_capability.py::test_live_and_test_data_never_share_a_mode` |
| 2.03 | Ne jamais confondre une métrique fournie par une source et un calcul interne. | ✅ Fait |  | Preuves : `test_core_metrics_canonical_ids.py::test_computed_metric_needs_formula_and_fluxes_source`, `test_core_metrics_canonical_ids.py::test_source_provided_metric_is_usable`, `test_core_metrics_canonical_ids.py::test_metric_invariants` |
| 2.04 | Ne jamais interpréter le GEX seul comme un signal directionnel. | ⬜ À faire | 5 | Note : Règle enregistrée ; elle sera vérifiée par un test du moteur de scénarios (un candidat devra s'appuyer sur au moins une preuve hors options). |
| 2.05 | Ne jamais considérer un GEX positif comme une preuve que les market makers sont effectivement longs gamma. | 🟡 Partiel |  | Preuves : `src/fluxes/ingestion/federgex/field_registry.py`, `test_contracts.py::test_options_snapshot_invariants`, `test_federgex_ingestion.py::test_registry_comes_from_the_specification`<br>**Reste :** formulation des explications du moteur options (phase 4) et de l'interface (phase 7)<br>Note : La limite « le GEX est une exposition modélisée » voyage obligatoirement avec chaque snapshot. |
| 2.06 | Ne jamais considérer la liquidité affichée dans le carnet comme une liquidité garantie. | ⬜ À faire | 4 | **Dépend de :** rithmic |
| 2.07 | Ne jamais présenter une absorption potentielle comme une preuve certaine de retournement. | ⬜ À faire | 4 | **Dépend de :** rithmic<br>Note : Le contrat de preuve distingue déjà fait observé et inférence (champ observed_fact). |
| 2.08 | Ne jamais utiliser des informations futures dans un backtest. | 🟡 Partiel |  | Preuves : `test_no_order_capability.py::test_analysis_layers_do_not_read_the_clock`, `test_data_quality.py::test_gate_refuses_future_assessment`<br>**Reste :** moteur de replay et tests anti-anticipation (phase 6) |
| 2.09 | Ne jamais produire un signal dépendant de données périmées. | 🟡 Partiel |  | Preuves : `test_data_quality.py::test_fresh_stale_and_boundary`, `test_data_quality.py::test_gate_blocks_unusable_status`, `test_data_quality.py::test_gate_blocks_outdated_assessment`, `test_contracts.py::test_candidate_invariants`, `test_federgex_normalization.py::test_stale_whatever_the_status_says`, `test_federgex_normalization.py::test_quality_is_stamped_on_every_metric`<br>**Reste :** le verdict de fraîcheur FederGEX fixe la qualité de chaque valeur (périmée ou figée = inutilisable) ; à brancher sur les moteurs et la porte d'analyse (phases 4 et 5) |
| 2.10 | Ne jamais optimiser une stratégie sur les mêmes données que celles utilisées pour annoncer sa performance finale. | ⬜ À faire | 6 | **Dépend de :** historique |
| 2.11 | Ne jamais masquer des éléments contradictoires. | 🟡 Partiel |  | Preuves : `src/fluxes/contracts/scenario.py`, `test_contracts.py::test_contradictory_and_insufficient`<br>**Reste :** moteur de contradictions (phase 5) et affichage (phase 7) |
| 2.12 | Ne jamais transmettre automatiquement d'ordres. | ✅ Fait |  | Preuves : `test_no_order_capability.py::test_no_order_function_defined_or_called`, `test_no_order_capability.py::test_order_message_names_appear_only_where_forbidden`, `test_no_order_capability.py::test_outbound_guard_denies_by_default`, `test_no_order_capability.py::test_order_messages_refused_even_if_allowlisted`, `test_no_order_capability.py::test_source_tree_is_scanned`, `test_no_order_capability.py::test_only_market_data_plants`, `test_no_order_capability.py::test_capabilities_refuse_order_plants` |
| 2.13 | Ne jamais modifier les règles actives sans version distincte et validation préalable. | 🟡 Partiel |  | Preuves : `src/fluxes/core/enums.py`, `test_config.py::test_config_hash_is_stable`, `test_contracts.py::test_options_snapshot_invariants`<br>**Reste :** registre versionné des configurations et de leurs validations (phases 5 et 6) |
| 2.14 | Chaque métrique doit être classée dans l'une des catégories suivantes : | ✅ Fait |  | Preuves : `src/fluxes/core/enums.py`, `src/fluxes/core/metrics.py`, `test_core_metrics_canonical_ids.py::test_metric_invariants` |
| 2.15 | 1. SOURCE_PROVIDED : fournie directement par le fournisseur. | ✅ Fait |  | Preuves : `test_core_metrics_canonical_ids.py::test_source_provided_metric_is_usable` |
| 2.16 | 2. INTERNALLY_CALCULATED : calculée par FLUXES. | ✅ Fait |  | Preuves : `test_core_metrics_canonical_ids.py::test_computed_metric_needs_formula_and_fluxes_source` |
| 2.17 | 3. MODEL_ESTIMATED : estimée par un modèle. | ✅ Fait |  | Preuves : `test_contracts.py::test_trade_aggressor_and_provenance_are_coupled` |
| 2.18 | 4. UNAVAILABLE : indisponible. | ✅ Fait |  | Preuves : `test_core_metrics_canonical_ids.py::test_unavailable_metric_carries_reason_and_no_value` |
| 2.19 | 5. INVALID : invalide ou inutilisable. | ✅ Fait |  | Preuves : `test_core_metrics_canonical_ids.py::test_invalid_metric_is_quality_invalid` |
| 2.20 | Chaque calcul doit avoir une formule documentée, ses unités, ses entrées, ses hypothèses et ses horodatages. | 🟡 Partiel |  | Preuves : `src/fluxes/core/metrics.py`, `test_core_metrics_canonical_ids.py::test_computed_metric_needs_formula_and_fluxes_source`, `test_core_metrics_canonical_ids.py::test_unknown_unit_is_not_usable`<br>**Reste :** registre des formules (hypothèses comprises) à créer avec les premiers calculs (phase 4) |

### 3. Sources et intégration des données

#### 3.1 — API FederGEX Elite

| ID | Exigence du cahier | État | Phase | Preuves, reste à faire |
|---|---|---|---:|---|
| 3.1.01 | Intégrer l'API personnelle officielle FederGEX. | ✅ Fait | 2 | Preuves : `src/fluxes/ingestion/federgex/client.py`, `config/sources/federgex.yaml`, `test_federgex_ingestion.py::test_header_auth_and_url`, `test_config.py::test_provider_facts_come_from_documentation`<br>Essai réel : 2026-12-03 : 54 requêtes réelles, 54 réponses HTTP 200 (SPX et SPY pendant la séance et à la clôture ; NDX, QQQ, GLD et USO après la clôture), conservées octet pour octet |
| 3.1.02 | SPX | ✅ Fait | 2 | Preuves : `config/sources/federgex.yaml`, `test_config.py::test_federgex_channels_follow_the_specification`<br>Essai réel : 2026-12-03, 15 h 51 à 16 h 03 (New York) : 23 réponses valides par canal, structure inventoriée (docs/02) ; 2026-12-04, votre PC, pendant la séance : « fluxes federgex suivre » 600 s, 120 réponses SPX et 120 SPY, toutes jugées nouvelles (FRAIS), les trois blocs Greeks dans chaque réponse, aucun champ absent ni inconnu |
| 3.1.03 | SPY | ✅ Fait | 2 | Preuves : `config/sources/federgex.yaml`, `test_config.py::test_federgex_channels_follow_the_specification`<br>Essai réel : 2026-12-03, 15 h 51 à 16 h 03 (New York) : 23 réponses valides par canal, structure inventoriée (docs/02) ; 2026-12-04, votre PC, pendant la séance : « fluxes federgex suivre » 600 s, 120 réponses SPX et 120 SPY, toutes jugées nouvelles (FRAIS), les trois blocs Greeks dans chaque réponse, aucun champ absent ni inconnu |
| 3.1.04 | NDX | 🟡 Partiel | 2 | Preuves : `config/sources/federgex.yaml`<br>Essai réel : 2026-12-03 à 16 h 03 (New York, après la clôture) : 2 réponses HTTP 200 ; même structure que SPX et SPY, sauf le groupe « state » (Greeks), absent<br>**Reste :** réexaminer pendant la séance ; collecte continue non activée : la limite de 30 requêtes par minute ne permet pas six canaux toutes les 5 secondes (il en faudrait 72) |
| 3.1.05 | QQQ | 🟡 Partiel | 2 | Preuves : `config/sources/federgex.yaml`<br>Essai réel : 2026-12-03 à 16 h 03 (New York, après la clôture) : 2 réponses HTTP 200 ; même structure que SPX et SPY, sauf le groupe « state » (Greeks), absent<br>**Reste :** réexaminer pendant la séance ; collecte continue non activée : la limite de 30 requêtes par minute ne permet pas six canaux toutes les 5 secondes (il en faudrait 72) |
| 3.1.06 | GLD | 🟡 Partiel | 2 | Preuves : `config/sources/federgex.yaml`<br>Essai réel : 2026-12-03 à 16 h 03 (New York, après la clôture) : 2 réponses HTTP 200 ; même structure que SPX et SPY, sauf le groupe « state » (Greeks), absent<br>**Reste :** réexaminer pendant la séance ; collecte continue non activée : la limite de 30 requêtes par minute ne permet pas six canaux toutes les 5 secondes (il en faudrait 72) |
| 3.1.07 | USO | 🟡 Partiel | 2 | Preuves : `config/sources/federgex.yaml`<br>Essai réel : 2026-12-03 à 16 h 03 (New York, après la clôture) : 2 réponses HTTP 200 ; même structure que SPX et SPY, sauf le groupe « state » (Greeks), absent<br>**Reste :** réexaminer pendant la séance ; collecte continue non activée : la limite de 30 requêtes par minute ne permet pas six canaux toutes les 5 secondes (il en faudrait 72) |
| 3.1.08 | Priorité : SPX et SPY pour le contexte options du marché ES/MES. | ✅ Fait | 2 | Preuves : `config/sources/federgex.yaml`, `test_config.py::test_federgex_channels_follow_the_specification` |
| 3.1.09 | Gestion sécurisée de la clé API via variables d'environnement. | ✅ Fait | 2 | Preuves : `src/fluxes/config/secrets.py`, `test_config.py::test_loaded_secrets_are_registered_for_redaction`, `test_config.py::test_secrets_are_never_displayed`, `test_federgex_ingestion.py::test_client_mode_requires_key`, `test_federgex_ingestion.py::test_proxy_mode_rules` |
| 3.1.10 | Aucun identifiant inscrit en dur dans le code. | ✅ Fait | 2 | Preuves : `test_repository_hygiene.py::test_no_secret_shapes_in_committable_files`, `test_repository_hygiene.py::test_federgex_key_shape_is_redacted_even_unregistered` |
| 3.1.11 | Aucun secret dans les journaux ou dépôts Git. | ✅ Fait | 2 | Preuves : `test_logging_redaction.py::test_log_files_never_contain_secrets`, `test_logging_redaction.py::test_registered_secret_redacted_anywhere`, `test_repository_hygiene.py::test_sensitive_paths_are_ignored`, `test_repository_hygiene.py::test_critical_ignore_rules_present`, `test_federgex_ingestion.py::test_auth_failure_is_not_retried_and_hides_key` |
| 3.1.12 | Intervalle de récupération configurable. | ✅ Fait | 2 | Preuves : `config/sources/federgex.yaml`, `test_federgex_ingestion.py::test_min_interval_between_requests_of_same_channel`, `test_federgex_ingestion.py::test_probe_rounds_interval_and_auth_stop` |
| 3.1.13 | Respect strict des limites de requêtes. | ✅ Fait | 2 | Preuves : `src/fluxes/ingestion/federgex/throttle.py`, `test_federgex_ingestion.py::test_rate_limiter_global_window`, `test_federgex_ingestion.py::test_min_interval_between_requests_of_same_channel`, `test_federgex_ingestion.py::test_429_cooldown_blocks_other_channels`, `test_config.py::test_documented_limits_need_a_source`<br>Essai réel : 2026-12-03 : 54 requêtes réelles, aucune réponse 429<br>Note : Quota de la clé : 30 requêtes par minute, FLUXES s'en réserve au plus 24 (le reste couvre un autre usage éventuel de la même clé). |
| 3.1.14 | Tentatives de reconnexion avec temporisation progressive. | ✅ Fait | 2 | Preuves : `test_federgex_ingestion.py::test_retry_policy_and_jitter_bounds`, `test_federgex_ingestion.py::test_server_error_retried_then_success`, `test_federgex_ingestion.py::test_network_error_retried_then_unavailable`, `test_federgex_ingestion.py::test_server_error_exhausts_attempts` |
| 3.1.15 | Gestion HTTP 429 et Retry-After. | ✅ Fait | 2 | Preuves : `test_federgex_ingestion.py::test_429_with_retry_after_waits_then_succeeds`, `test_federgex_ingestion.py::test_429_beyond_max_delay_raises_with_retry_after`, `test_federgex_ingestion.py::test_429_cooldown_blocks_other_channels`, `test_federgex_ingestion.py::test_parse_retry_after`, `test_federgex_ingestion.py::test_unreadable_retry_after_uses_most_conservative_delay` |
| 3.1.16 | Détection des interruptions. | 🟡 Partiel | 2 | Preuves : `test_data_quality.py::test_receipt_reference_detects_silent_feed`, `test_federgex_ingestion.py::test_network_error_retried_then_unavailable`, `src/fluxes/ingestion/federgex/follow.py`, `test_federgex_normalization.py::test_follow_polls_every_channel_each_interval`, `test_federgex_normalization.py::test_follow_stops_on_authentication_error`<br>Essai réel : 2026-12-04, votre PC, pendant la séance : « fluxes federgex suivre » 600 s, 120 réponses SPX et 120 SPY, toutes jugées nouvelles (FRAIS), les trois blocs Greeks dans chaque réponse, aucun champ absent ni inconnu<br>**Reste :** publier l'état de chaque canal vers les moteurs (phase 4) |
| 3.1.17 | Validation du schéma JSON. | ✅ Fait | 2 | Preuves : `src/fluxes/ingestion/federgex/discovery.py`, `test_federgex_ingestion.py::test_parse_payload_reports_anomalies`, `test_federgex_ingestion.py::test_discovery_inventory_and_matching`, `config/mappings/federgex_snapshot_v1.yaml`, `src/fluxes/normalization/federgex.py`, `test_federgex_normalization.py::test_mapping_covers_every_observed_field`, `test_federgex_normalization.py::test_mapping_refuses_incoherent_files`, `test_federgex_normalization.py::test_unknown_fields_are_reported_never_dropped`, `test_federgex_normalization.py::test_schema_change_is_flagged_on_the_line`, `test_federgex_normalization.py::test_real_archive_is_fully_mapped`, `test_federgex_normalization.py::test_pre_market_shape`<br>Essai réel : 2026-12-04 : rejeu par « fluxes federgex rejouer » des 46 réponses réelles SPX et SPY archivées le 2026-12-03 : chaque réponse confrontée à la correspondance v1, aucun champ absent, aucun champ inconnu ; 2026-12-04, 08:33 New York (avant l'ouverture) : « fluxes federgex suivre » en direct, 8 réponses réelles SPX et SPY archivées puis normalisées ; verdict HORS_SEANCE ; champs null restés non disponibles, groupe state vide signalé<br>Note : Un champ absent ou inconnu est signalé sur la ligne de la réponse et compté dans l'audit des champs. |
| 3.1.18 | Conservation de la réponse brute originale. | ✅ Fait | 2 | Preuves : `src/fluxes/storage/raw_archive.py`, `test_storage.py::test_roundtrip_preserves_exact_bytes`, `test_federgex_ingestion.py::test_capture_classifies_and_archives`<br>Essai réel : 54 réponses réelles conservées octet pour octet ; segments scellés et vérifiés par empreinte SHA-256 |
| 3.1.19 | Conservation des horodatages source et récupération. | ✅ Fait | 2 | Preuves : `src/fluxes/ingestion/federgex/capture.py`, `test_federgex_ingestion.py::test_capture_classifies_and_archives`, `src/fluxes/normalization/federgex.py`, `test_federgex_normalization.py::test_spx_snapshot_is_typed_with_units_and_limitations`, `test_federgex_normalization.py::test_greek_blocks_are_parsed_with_iv_sentinels`<br>Essai réel : 2026-12-04 : rejeu par « fluxes federgex rejouer » des 46 réponses réelles SPX et SPY archivées le 2026-12-03 : chaque réponse confrontée à la correspondance v1, aucun champ absent, aucun champ inconnu<br>Note : timestamp (heure du snapshot), fetchedAt, sourceTimestamp et receivedAt de chaque bloc Greek et heure de réception FLUXES : tous convertis en nanosecondes UTC ; chaque valeur Greek porte l'heure source de son bloc. |
| 3.1.20 | Enregistrement des snapshots valides. | ✅ Fait | 2 | Preuves : `test_federgex_ingestion.py::test_capture_classifies_and_archives`<br>Essai réel : 54 snapshots valides enregistrés le 2026-12-03 |
| 3.1.21 | Enregistrement séparé des snapshots incomplets ou invalides. | 🟡 Partiel | 2 | Preuves : `test_federgex_ingestion.py::test_capture_classifies_and_archives`, `test_federgex_ingestion.py::test_stream_names_are_path_safe`, `test_federgex_normalization.py::test_absent_null_and_wrong_types_are_never_filled_in`, `test_federgex_normalization.py::test_not_a_snapshot_is_invalid`<br>**Reste :** les snapshots incomplets sont maintenant reconnus (champ absent signalé à chaque réponse) ; leur rangement séparé viendra avec l'enregistrement des données normalisées (phase 2)<br>Note : Les réponses illisibles et les erreurs HTTP sont déjà rangées dans des flux séparés. |
| 3.1.22 | Fréquence initiale envisagée : une requête toutes les 3 à 5 secondes, sous réserve des limites API et de la fréquence réelle de mise à jour. | 🟡 Partiel | 2 | Preuves : `config/sources/federgex.yaml`<br>Essai réel : 2026-12-03 : contenu nouveau à chaque requête espacée de 5 s (3 sur 3), puis de 30 s (19 sur 19) pendant la séance ; 2026-12-04 en séance (votre PC) : 120 requêtes par canal à 5 s d'intervalle, contenu nouveau à chaque fois<br>**Reste :** mesurer la cadence propre à chaque champ (spot, gamma, Greeks) avant de fixer l'intervalle définitif |
| 3.1.23 | Ne jamais supposer que chaque requête fournit une nouvelle information de marché. | ✅ Fait | 2 | Preuves : `src/fluxes/normalization/federgex_monitor.py`, `test_federgex_normalization.py::test_fingerprint_ignores_only_the_volatile_fields`, `test_federgex_normalization.py::test_fresh_then_unchanged_then_fresh_again`, `test_federgex_normalization.py::test_frozen_content_without_greeks`, `test_federgex_normalization.py::test_old_greek_time_beats_frozen_check`, `test_federgex_normalization.py::test_stale_whatever_the_status_says`<br>Essai réel : 2026-12-04 : rejeu des réponses réelles SPX et SPY du 2026-12-03 : 17 réponses nouvelles par canal pendant la séance, puis contenu figé reconnu après 16 h 00 (New York) ; avec la séance prolongée pour l'essai, verdict « périmé » par l'heure source des Greeks alors que FederGEX annonçait encore « live » |

#### 3.1-principales — Champs FederGEX à détecter : informations principales

| ID | Exigence du cahier | État | Phase | Preuves, reste à faire |
|---|---|---|---:|---|
| 3.1-principales.01 | ticker | ✅ Fait | 2 | Preuves : `test_federgex_ingestion.py::test_discovery_inventory_and_matching`, `test_federgex_ingestion.py::test_registry_comes_from_the_specification`, `docs/02_contrats_de_donnees.md`<br>Essai réel : trouvé au premier niveau de la réponse réelle, sur les 6 canaux (2026-12-03) |
| 3.1-principales.02 | status | ✅ Fait | 2 | Preuves : `test_federgex_ingestion.py::test_discovery_inventory_and_matching`, `test_federgex_ingestion.py::test_registry_comes_from_the_specification`, `docs/02_contrats_de_donnees.md`<br>Essai réel : trouvé au premier niveau de la réponse réelle, sur les 6 canaux (2026-12-03)<br>Note : Valeurs observées : « live », puis « stale » à 16 h 02 (New York). « live » ne garantit pas un contenu nouveau. |
| 3.1-principales.03 | session_id | ✅ Fait | 2 | Preuves : `test_federgex_ingestion.py::test_discovery_inventory_and_matching`, `test_federgex_ingestion.py::test_registry_comes_from_the_specification`, `docs/02_contrats_de_donnees.md`<br>Essai réel : trouvé au premier niveau de la réponse réelle, sur les 6 canaux (2026-12-03)<br>Note : Date de la séance (AAAA-MM-JJ). |
| 3.1-principales.04 | timestamp | ✅ Fait | 2 | Preuves : `test_federgex_ingestion.py::test_discovery_inventory_and_matching`, `test_federgex_ingestion.py::test_registry_comes_from_the_specification`, `docs/02_contrats_de_donnees.md`<br>Essai réel : trouvé au premier niveau de la réponse réelle, sur les 6 canaux (2026-12-03)<br>Note : Millisecondes depuis l'époque Unix. |
| 3.1-principales.05 | spot | ✅ Fait | 2 | Preuves : `test_federgex_ingestion.py::test_discovery_inventory_and_matching`, `test_federgex_ingestion.py::test_registry_comes_from_the_specification`, `docs/02_contrats_de_donnees.md`<br>Essai réel : trouvé au premier niveau de la réponse réelle, sur les 6 canaux (2026-12-03) |
| 3.1-principales.06 | fetchedAt | ✅ Fait | 2 | Preuves : `test_federgex_ingestion.py::test_discovery_inventory_and_matching`, `test_federgex_ingestion.py::test_registry_comes_from_the_specification`, `docs/02_contrats_de_donnees.md`<br>Essai réel : trouvé au premier niveau de la réponse réelle, sur les 6 canaux (2026-12-03)<br>Note : Millisecondes depuis l'époque Unix. |
| 3.1-principales.07 | age_ms | ✅ Fait | 2 | Preuves : `test_federgex_ingestion.py::test_discovery_inventory_and_matching`, `test_federgex_ingestion.py::test_registry_comes_from_the_specification`, `docs/02_contrats_de_donnees.md`<br>Essai réel : trouvé au premier niveau de la réponse réelle, sur les 6 canaux (2026-12-03)<br>Note : Millisecondes ; 1 à 4 secondes observées pendant la séance. |

#### 3.1-gamma — Champs FederGEX à détecter : informations Gamma

| ID | Exigence du cahier | État | Phase | Preuves, reste à faire |
|---|---|---|---:|---|
| 3.1-gamma.01 | zeroGamma | ✅ Fait | 2 | Preuves : `test_federgex_ingestion.py::test_discovery_inventory_and_matching`, `test_federgex_ingestion.py::test_registry_comes_from_the_specification`, `docs/02_contrats_de_donnees.md`<br>Essai réel : trouvé au premier niveau de la réponse réelle, sur les 6 canaux (2026-12-03)<br>Note : Unité à confirmer par le support (voir les champs avancés). |
| 3.1-gamma.02 | majorPosVol | ✅ Fait | 2 | Preuves : `test_federgex_ingestion.py::test_discovery_inventory_and_matching`, `test_federgex_ingestion.py::test_registry_comes_from_the_specification`, `docs/02_contrats_de_donnees.md`<br>Essai réel : trouvé au premier niveau de la réponse réelle, sur les 6 canaux (2026-12-03)<br>Note : Unité à confirmer par le support (voir les champs avancés). |
| 3.1-gamma.03 | majorNegVol | ✅ Fait | 2 | Preuves : `test_federgex_ingestion.py::test_discovery_inventory_and_matching`, `test_federgex_ingestion.py::test_registry_comes_from_the_specification`, `docs/02_contrats_de_donnees.md`<br>Essai réel : trouvé au premier niveau de la réponse réelle, sur les 6 canaux (2026-12-03)<br>Note : Unité à confirmer par le support (voir les champs avancés). |
| 3.1-gamma.04 | netGexVol | ✅ Fait | 2 | Preuves : `test_federgex_ingestion.py::test_discovery_inventory_and_matching`, `test_federgex_ingestion.py::test_registry_comes_from_the_specification`, `docs/02_contrats_de_donnees.md`<br>Essai réel : trouvé au premier niveau de la réponse réelle, sur les 6 canaux (2026-12-03)<br>Note : Unité à confirmer par le support (voir les champs avancés). |
| 3.1-gamma.05 | netGexOi | ✅ Fait | 2 | Preuves : `test_federgex_ingestion.py::test_discovery_inventory_and_matching`, `test_federgex_ingestion.py::test_registry_comes_from_the_specification`, `docs/02_contrats_de_donnees.md`<br>Essai réel : trouvé au premier niveau de la réponse réelle, sur les 6 canaux (2026-12-03)<br>Note : Unité à confirmer par le support (voir les champs avancés). |
| 3.1-gamma.06 | gammaVol par strike | ✅ Fait | 2 | Preuves : `test_federgex_ingestion.py::test_discovery_inventory_and_matching`, `test_federgex_ingestion.py::test_registry_comes_from_the_specification`, `docs/02_contrats_de_donnees.md`<br>Essai réel : trouvé dans strikes[] sur les 6 canaux ; le prix d'exercice y est nommé « spx », même pour SPY (2026-12-03)<br>Note : Unité à confirmer par le support (voir les champs avancés). |
| 3.1-gamma.07 | gammaOi par strike | ✅ Fait | 2 | Preuves : `test_federgex_ingestion.py::test_discovery_inventory_and_matching`, `test_federgex_ingestion.py::test_registry_comes_from_the_specification`, `docs/02_contrats_de_donnees.md`<br>Essai réel : trouvé dans strikes[] sur les 6 canaux ; le prix d'exercice y est nommé « spx », même pour SPY (2026-12-03)<br>Note : Unité à confirmer par le support (voir les champs avancés). |

#### 3.1-flow — Champs FederGEX à détecter : Gamma Flow

| ID | Exigence du cahier | État | Phase | Preuves, reste à faire |
|---|---|---|---:|---|
| 3.1-flow.01 | price | ✅ Fait | 2 | Preuves : `test_federgex_ingestion.py::test_discovery_inventory_and_matching`, `test_federgex_ingestion.py::test_registry_comes_from_the_specification`, `docs/02_contrats_de_donnees.md`<br>Essai réel : trouvé dans flow[] sur les 6 canaux (2026-12-03)<br>Note : La valeur 0 apparaît sur certaines lignes : signification à confirmer. |
| 3.1-flow.02 | net | ✅ Fait | 2 | Preuves : `test_federgex_ingestion.py::test_discovery_inventory_and_matching`, `test_federgex_ingestion.py::test_registry_comes_from_the_specification`, `docs/02_contrats_de_donnees.md`<br>Essai réel : trouvé dans flow[] sur les 6 canaux (2026-12-03) |
| 3.1-flow.03 | maxPos | ✅ Fait | 2 | Preuves : `test_federgex_ingestion.py::test_discovery_inventory_and_matching`, `test_federgex_ingestion.py::test_registry_comes_from_the_specification`, `docs/02_contrats_de_donnees.md`<br>Essai réel : trouvé dans flow[] sur les 6 canaux (2026-12-03) |
| 3.1-flow.04 | maxNeg | ✅ Fait | 2 | Preuves : `test_federgex_ingestion.py::test_discovery_inventory_and_matching`, `test_federgex_ingestion.py::test_registry_comes_from_the_specification`, `docs/02_contrats_de_donnees.md`<br>Essai réel : trouvé dans flow[] sur les 6 canaux (2026-12-03) |
| 3.1-flow.05 | addCount | ✅ Fait | 2 | Preuves : `test_federgex_ingestion.py::test_discovery_inventory_and_matching`, `test_federgex_ingestion.py::test_registry_comes_from_the_specification`, `docs/02_contrats_de_donnees.md`<br>Essai réel : trouvé dans flow[] sur les 6 canaux (2026-12-03) |
| 3.1-flow.06 | removeCount | ✅ Fait | 2 | Preuves : `test_federgex_ingestion.py::test_discovery_inventory_and_matching`, `test_federgex_ingestion.py::test_registry_comes_from_the_specification`, `docs/02_contrats_de_donnees.md`<br>Essai réel : trouvé dans flow[] sur les 6 canaux (2026-12-03) |
| 3.1-flow.07 | lastPulseAmt | ✅ Fait | 2 | Preuves : `test_federgex_ingestion.py::test_discovery_inventory_and_matching`, `test_federgex_ingestion.py::test_registry_comes_from_the_specification`, `docs/02_contrats_de_donnees.md`<br>Essai réel : trouvé dans flow[] sur les 6 canaux (2026-12-03) |
| 3.1-flow.08 | lastPulseTime | ✅ Fait | 2 | Preuves : `test_federgex_ingestion.py::test_discovery_inventory_and_matching`, `test_federgex_ingestion.py::test_registry_comes_from_the_specification`, `docs/02_contrats_de_donnees.md`<br>Essai réel : trouvé dans flow[] sur les 6 canaux (2026-12-03)<br>Note : Millisecondes depuis l'époque Unix, ou 0. |
| 3.1-flow.09 | lastPulseIsAdd | ✅ Fait | 2 | Preuves : `test_federgex_ingestion.py::test_discovery_inventory_and_matching`, `test_federgex_ingestion.py::test_registry_comes_from_the_specification`, `docs/02_contrats_de_donnees.md`<br>Essai réel : trouvé dans flow[] sur les 6 canaux (2026-12-03) |

#### 3.1-build — Champs FederGEX à détecter : Gamma Build

| ID | Exigence du cahier | État | Phase | Preuves, reste à faire |
|---|---|---|---:|---|
| 3.1-build.01 | price | ✅ Fait | 2 | Preuves : `test_federgex_ingestion.py::test_discovery_inventory_and_matching`, `test_federgex_ingestion.py::test_registry_comes_from_the_specification`, `docs/02_contrats_de_donnees.md`<br>Essai réel : trouvé dans build[] sur les 6 canaux (2026-12-03) |
| 3.1-build.02 | net | ✅ Fait | 2 | Preuves : `test_federgex_ingestion.py::test_discovery_inventory_and_matching`, `test_federgex_ingestion.py::test_registry_comes_from_the_specification`, `docs/02_contrats_de_donnees.md`<br>Essai réel : trouvé dans build[] sur les 6 canaux (2026-12-03) |
| 3.1-build.03 | maxPos | ✅ Fait | 2 | Preuves : `test_federgex_ingestion.py::test_discovery_inventory_and_matching`, `test_federgex_ingestion.py::test_registry_comes_from_the_specification`, `docs/02_contrats_de_donnees.md`<br>Essai réel : trouvé dans build[] sur les 6 canaux (2026-12-03) |
| 3.1-build.04 | maxNeg | ✅ Fait | 2 | Preuves : `test_federgex_ingestion.py::test_discovery_inventory_and_matching`, `test_federgex_ingestion.py::test_registry_comes_from_the_specification`, `docs/02_contrats_de_donnees.md`<br>Essai réel : trouvé dans build[] sur les 6 canaux (2026-12-03) |
| 3.1-build.05 | addCount | ✅ Fait | 2 | Preuves : `test_federgex_ingestion.py::test_discovery_inventory_and_matching`, `test_federgex_ingestion.py::test_registry_comes_from_the_specification`, `docs/02_contrats_de_donnees.md`<br>Essai réel : trouvé dans build[] sur les 6 canaux (2026-12-03) |
| 3.1-build.06 | removeCount | ✅ Fait | 2 | Preuves : `test_federgex_ingestion.py::test_discovery_inventory_and_matching`, `test_federgex_ingestion.py::test_registry_comes_from_the_specification`, `docs/02_contrats_de_donnees.md`<br>Essai réel : trouvé dans build[] sur les 6 canaux (2026-12-03) |
| 3.1-build.07 | lastPulseAmt | ✅ Fait | 2 | Preuves : `test_federgex_ingestion.py::test_discovery_inventory_and_matching`, `test_federgex_ingestion.py::test_registry_comes_from_the_specification`, `docs/02_contrats_de_donnees.md`<br>Essai réel : trouvé dans build[] sur les 6 canaux (2026-12-03) |
| 3.1-build.08 | lastPulseTime | ✅ Fait | 2 | Preuves : `test_federgex_ingestion.py::test_discovery_inventory_and_matching`, `test_federgex_ingestion.py::test_registry_comes_from_the_specification`, `docs/02_contrats_de_donnees.md`<br>Essai réel : trouvé dans build[] sur les 6 canaux (2026-12-03)<br>Note : Millisecondes depuis l'époque Unix, ou 0. |
| 3.1-build.09 | lastPulseIsAdd | ✅ Fait | 2 | Preuves : `test_federgex_ingestion.py::test_discovery_inventory_and_matching`, `test_federgex_ingestion.py::test_registry_comes_from_the_specification`, `docs/02_contrats_de_donnees.md`<br>Essai réel : trouvé dans build[] sur les 6 canaux (2026-12-03) |

#### 3.1-avances — Champs avancés à détecter et valider

| ID | Exigence du cahier | État | Phase | Preuves, reste à faire |
|---|---|---|---:|---|
| 3.1-avances.01 | DEX | 🟡 Partiel | 2 | Preuves : `docs/02_contrats_de_donnees.md`, `test_federgex_ingestion.py::test_discovery_inventory_and_matching`<br>Essai réel : aucun champ nommé DEX ; candidat : state.delta (SPX et SPY seulement)<br>**Reste :** faire confirmer par le support que state.delta est bien le DEX, et son unité<br>**Dépend de :** support_federgex |
| 3.1-avances.02 | Vanna | 🟡 Partiel | 2 | Preuves : `docs/02_contrats_de_donnees.md`, `test_federgex_ingestion.py::test_discovery_inventory_and_matching`<br>Essai réel : trouvé : state.vanna (SPX et SPY seulement) ; unité déclarée « provider_native_unverified »<br>**Reste :** unité et définition à confirmer<br>**Dépend de :** support_federgex |
| 3.1-avances.03 | Charm | 🟡 Partiel | 2 | Preuves : `docs/02_contrats_de_donnees.md`, `test_federgex_ingestion.py::test_discovery_inventory_and_matching`<br>Essai réel : trouvé : state.charm (SPX et SPY seulement) ; unité déclarée « provider_native_unverified »<br>**Reste :** unité et définition à confirmer<br>**Dépend de :** support_federgex |
| 3.1-avances.04 | IV Calls | 🟡 Partiel | 2 | Preuves : `docs/02_contrats_de_donnees.md`, `test_federgex_ingestion.py::test_discovery_inventory_and_matching`<br>Essai réel : candidat : callIv dans state.*.strikes[] (SPX et SPY seulement)<br>**Reste :** confirmer qu'il s'agit de la volatilité implicite des calls, son unité et son échéance<br>**Dépend de :** support_federgex |
| 3.1-avances.05 | IV Puts | 🟡 Partiel | 2 | Preuves : `docs/02_contrats_de_donnees.md`, `test_federgex_ingestion.py::test_discovery_inventory_and_matching`<br>Essai réel : candidat : putIv dans state.*.strikes[] (SPX et SPY seulement)<br>**Reste :** confirmer qu'il s'agit de la volatilité implicite des puts, son unité et son échéance<br>**Dépend de :** support_federgex |
| 3.1-avances.06 | autres Greeks ou métriques de volatilité documentés. | 🟡 Partiel | 2 | Preuves : `docs/02_contrats_de_donnees.md`, `test_federgex_ingestion.py::test_discovery_inventory_and_matching`<br>Essai réel : autres champs inventoriés : summary, providerLevels, priors, minDte, nextMinDte, category, label, schemaVersion, units<br>**Reste :** faire documenter ces champs par le support<br>**Dépend de :** support_federgex |
| 3.1-avances.07 | Le support FederGEX a indiqué que DEX, Vanna et Charm étaient disponibles pour SPX/SPY. Cependant, la documentation API publique ne les énumère pas tous explicitement. | ✅ Fait | 2 | Preuves : `docs/02_contrats_de_donnees.md`, `test_federgex_ingestion.py::test_discovery_inventory_and_matching`<br>Essai réel : 2026-12-03 : groupe state (delta, vanna, charm) présent pour SPX et SPY, absent pour NDX, QQQ, GLD et USO (observé après la clôture) |
| 3.1-avances.08 | Inspecter le vrai JSON. | ✅ Fait | 2 | Preuves : `src/fluxes/ingestion/federgex/discovery.py`, `test_federgex_ingestion.py::test_discovery_inventory_and_matching`<br>Essai réel : 54 réponses réelles inspectées sur les 6 canaux |
| 3.1-avances.09 | Identifier les noms exacts des champs. | ✅ Fait | 2 | Preuves : `docs/02_contrats_de_donnees.md`, `test_federgex_ingestion.py::test_discovery_inventory_and_matching`<br>Essai réel : 149 chemins JSON pour SPX et SPY, 41 pour NDX, QQQ, GLD et USO (docs/02) |
| 3.1-avances.10 | Identifier leurs unités. | 🟡 Partiel | 2 | Preuves : `docs/02_contrats_de_donnees.md`<br>Essai réel : horodatages en millisecondes ; les Greeks se déclarent eux-mêmes « provider_native_unverified »<br>**Reste :** unités du GEX, des Greeks et des IV à confirmer<br>**Dépend de :** support_federgex |
| 3.1-avances.11 | Identifier leurs horodatages. | ✅ Fait | 2 | Preuves : `docs/02_contrats_de_donnees.md`, `test_federgex_ingestion.py::test_discovery_inventory_and_matching`<br>Essai réel : timestamp, fetchedAt, age_ms, session_id, state.*.sourceTimestamp (à la seconde), state.*.receivedAt, lastPulseTime (millisecondes ou 0) |
| 3.1-avances.12 | Vérifier leur disponibilité réelle. | 🟡 Partiel | 2 | Preuves : `docs/02_contrats_de_donnees.md`<br>Essai réel : 6 canaux interrogés le 2026-12-03<br>**Reste :** suivre la disponibilité en continu (qualité, phase 2) et revérifier NDX, QQQ, GLD et USO pendant la séance |
| 3.1-avances.13 | Ne jamais créer une valeur de remplacement et la présenter comme une donnée FederGEX. | ✅ Fait | 2 | Preuves : `test_core_metrics_canonical_ids.py::test_unavailable_metric_carries_reason_and_no_value`, `test_core_metrics_canonical_ids.py::test_computed_metric_needs_formula_and_fluxes_source`, `test_contracts.py::test_options_snapshot_invariants`, `src/fluxes/normalization/federgex.py`, `test_federgex_normalization.py::test_absent_null_and_wrong_types_are_never_filled_in`, `test_federgex_normalization.py::test_pulse_levels_keep_price_zero_and_sentinel_times`, `test_federgex_normalization.py::test_greek_blocks_are_parsed_with_iv_sentinels`, `test_federgex_normalization.py::test_compare_skips_unavailable_values`<br>Essai réel : 2026-12-04 : rejeu des réponses réelles du 2026-12-03 : les zéros sentinelles (lastPulseTime, callIv, putIv) restent non disponibles, avec leur raison ; aucune valeur complétée |
| 3.1-avances.14 | Si un champ est absent, le signaler comme UNAVAILABLE. | ✅ Fait | 2 | Preuves : `test_contracts.py::test_unavailable_metrics_are_listed`, `test_core_metrics_canonical_ids.py::test_unavailable_metric_carries_reason_and_no_value`, `src/fluxes/normalization/federgex.py`, `test_federgex_normalization.py::test_absent_null_and_wrong_types_are_never_filled_in`, `test_federgex_normalization.py::test_pulse_levels_keep_price_zero_and_sentinel_times`, `test_federgex_normalization.py::test_greek_blocks_are_parsed_with_iv_sentinels`, `test_federgex_normalization.py::test_compare_skips_unavailable_values`, `test_federgex_normalization.py::test_pre_market_shape`<br>Essai réel : 2026-12-04 : rejeu des réponses réelles du 2026-12-03 : les zéros sentinelles (lastPulseTime, callIv, putIv) restent non disponibles, avec leur raison ; aucune valeur complétée ; 2026-12-04, 08:33 New York (avant l'ouverture) : « fluxes federgex suivre » en direct, 8 réponses réelles SPX et SPY archivées puis normalisées ; verdict HORS_SEANCE ; champs null restés non disponibles, groupe state vide signalé |

#### 3.1-limites — Limites analytiques FederGEX

| ID | Exigence du cahier | État | Phase | Preuves, reste à faire |
|---|---|---|---:|---|
| 3.1-limites.01 | Le GEX est agrégé sur les échéances incluses dans le modèle du fournisseur. | 🟡 Partiel | 5 | Preuves : `src/fluxes/ingestion/federgex/field_registry.py`, `test_contracts.py::test_options_snapshot_invariants`, `test_federgex_ingestion.py::test_registry_comes_from_the_specification`<br>**Reste :** les afficher dans les explications du moteur (phase 5) et dans l'interface (phase 7)<br>Note : Les 8 limites sont enregistrées ; tout snapshot options normalisé doit les porter (contrat testé). |
| 3.1-limites.02 | Aucune séparation complète par échéance n'a été confirmée. | 🟡 Partiel | 5 | Preuves : `src/fluxes/ingestion/federgex/field_registry.py`, `test_contracts.py::test_options_snapshot_invariants`, `test_federgex_ingestion.py::test_registry_comes_from_the_specification`<br>**Reste :** les afficher dans les explications du moteur (phase 5) et dans l'interface (phase 7)<br>Note : Les 8 limites sont enregistrées ; tout snapshot options normalisé doit les porter (contrat testé). |
| 3.1-limites.03 | Aucune contribution Calls/Puts séparée par strike n'a été confirmée. | 🟡 Partiel | 5 | Preuves : `src/fluxes/ingestion/federgex/field_registry.py`, `test_contracts.py::test_options_snapshot_invariants`, `test_federgex_ingestion.py::test_registry_comes_from_the_specification`<br>**Reste :** les afficher dans les explications du moteur (phase 5) et dans l'interface (phase 7)<br>Note : Les 8 limites sont enregistrées ; tout snapshot options normalisé doit les porter (contrat testé). |
| 3.1-limites.04 | La méthodologie propriétaire n'est pas entièrement divulguée. | 🟡 Partiel | 5 | Preuves : `src/fluxes/ingestion/federgex/field_registry.py`, `test_contracts.py::test_options_snapshot_invariants`, `test_federgex_ingestion.py::test_registry_comes_from_the_specification`<br>**Reste :** les afficher dans les explications du moteur (phase 5) et dans l'interface (phase 7)<br>Note : Les 8 limites sont enregistrées ; tout snapshot options normalisé doit les porter (contrat testé). |
| 3.1-limites.05 | Add/Remove dans Flow et Build ne sont pas des relevés directs de contrats achetés ou vendus. | 🟡 Partiel | 5 | Preuves : `src/fluxes/ingestion/federgex/field_registry.py`, `test_contracts.py::test_options_snapshot_invariants`, `test_federgex_ingestion.py::test_registry_comes_from_the_specification`<br>**Reste :** les afficher dans les explications du moteur (phase 5) et dans l'interface (phase 7)<br>Note : Les 8 limites sont enregistrées ; tout snapshot options normalisé doit les porter (contrat testé). |
| 3.1-limites.06 | Volume et Open Interest ne sont pas interchangeables. | 🟡 Partiel | 5 | Preuves : `src/fluxes/ingestion/federgex/field_registry.py`, `test_contracts.py::test_options_snapshot_invariants`, `test_federgex_ingestion.py::test_registry_comes_from_the_specification`<br>**Reste :** les afficher dans les explications du moteur (phase 5) et dans l'interface (phase 7)<br>Note : Les 8 limites sont enregistrées ; tout snapshot options normalisé doit les porter (contrat testé). |
| 3.1-limites.07 | Une variation d'OI ne prouve pas automatiquement l'ouverture de nouvelles positions intraday. | 🟡 Partiel | 5 | Preuves : `src/fluxes/ingestion/federgex/field_registry.py`, `test_contracts.py::test_options_snapshot_invariants`, `test_federgex_ingestion.py::test_registry_comes_from_the_specification`<br>**Reste :** les afficher dans les explications du moteur (phase 5) et dans l'interface (phase 7)<br>Note : Les 8 limites sont enregistrées ; tout snapshot options normalisé doit les porter (contrat testé). |
| 3.1-limites.08 | Le GEX est une exposition modélisée, pas un relevé vérifié des portefeuilles des dealers. | 🟡 Partiel | 5 | Preuves : `src/fluxes/ingestion/federgex/field_registry.py`, `test_contracts.py::test_options_snapshot_invariants`, `test_federgex_ingestion.py::test_registry_comes_from_the_specification`<br>**Reste :** les afficher dans les explications du moteur (phase 5) et dans l'interface (phase 7)<br>Note : Les 8 limites sont enregistrées ; tout snapshot options normalisé doit les porter (contrat testé). |
| 3.1-limites.09 | Ces limites doivent être visibles dans les données et les explications du moteur. | 🟡 Partiel | 5 | Preuves : `src/fluxes/ingestion/federgex/field_registry.py`, `test_contracts.py::test_options_snapshot_invariants`, `test_federgex_ingestion.py::test_registry_comes_from_the_specification`<br>**Reste :** les afficher dans les explications du moteur (phase 5) et dans l'interface (phase 7)<br>Note : Les 8 limites sont enregistrées ; tout snapshot options normalisé doit les porter (contrat testé). |

#### 3.2 — Intégration futures Rithmic

| ID | Exigence du cahier | État | Phase | Preuves, reste à faire |
|---|---|---|---:|---|
| 3.2.01 | ES | ✅ Fait | 3 | Preuves : `config/instruments.yaml`, `test_core_instruments.py::test_project_instrument_file_is_consistent`, `test_quantower_bridge.py::test_announced_tick_size_is_checked_against_the_exchange_specification`<br>Essai réel : 2026-12-04, 9 h 57 à 10 h 07 New York (séance américaine), ESZ6 : recette 7 critères sur 8 (déconnexion non provoquée, prouvée sur MESZ6) ; MBP-10 sur 100 % des instantanés ; côté agresseur sur 100 % des transactions ; environ 1,2 million d'événements sans perte ; rejeu identique |
| 3.2.02 | MES | ✅ Fait | 3 | Preuves : `config/instruments.yaml`, `test_core_instruments.py::test_project_instrument_file_is_consistent`, `test_quantower_bridge.py::test_announced_tick_size_is_checked_against_the_exchange_specification`<br>Essai réel : 2026-12-04 : MESZ6 reçu en direct par la passerelle Quantower (recette 8/8) ; pas de cotation 0,25 conforme à la spécification de la bourse |
| 3.2.03 | Utiliser une intégration Rithmic autorisée. | ✅ Fait | 3 | Preuves : `bridges/quantower/FluxesDataBridge/FluxesDataBridge.cs`, `src/fluxes/ingestion/quantower/receiver.py`, `test_quantower_bridge_dotnet.py::test_real_bridge_streams_to_the_python_receiver`, `test_quantower_bridge_safety.py::test_no_order_position_or_account_api`, `test_quantower_bridge_safety.py::test_only_loopback_networking`, `test_quantower_bridge_safety.py::test_strategy_has_no_account_input`<br>Essai réel : 2026-12-04, recette live de 600 s sur votre PC (MESZ6, connexion Rithmic de votre compte Apex dans Quantower) : 8 critères sur 8 ; aucune perte pendant les liaisons ; enregistrement relu à l'identique (rapport complet sur votre PC, reports/quantower, non publié)<br>Note : Voie : connexion Rithmic de votre compte Apex dans Quantower -> passerelle de données (API officielle Quantower) -> FLUXES, en local (127.0.0.1). FLUXES ne se connecte pas lui-même à Rithmic et ne détient aucun identifiant de trading. Stockage : accord officiel d'Apex déclaré par vous le 2026-12-04. |
| 3.2.04 | Avant toute connexion, identifier la méthode officiellement permise et vérifier les conditions Apex et Rithmic. | ✅ Fait | 3 | Preuves : `docs/07_blocages_et_dependances.md`, `bridges/quantower/README.md`, `config/risk/apex_50k.yaml`, `test_config.py::test_apex_policy_holds_the_legacy_50k_rules_but_is_not_yet_verified`<br>Essai réel : Règles Apex confirmées le 2026-12-04 par le texte officiel « Règles d'évaluation héritées » et la fiche du plan 50K FULL, fournis par vous ; accord officiel d'Apex pour le stockage déclaré par vous le 2026-12-04<br>Note : Méthode retenue : API officielle Quantower (documentée par Quantower) sur la connexion Rithmic de votre compte Apex. FLUXES ne se connecte pas lui-même à Rithmic : ni kit R \| Protocol API ni test de conformité Rithmic ne sont nécessaires. Apex interdit l'automatisation des ordres : FLUXES n'en passe aucun. Accord officiel d'Apex pour le stockage déclaré par vous le 2026-12-04. |
| 3.2.05 | Ne pas contourner les restrictions d'une plateforme et ne pas supposer que des données visibles dans un logiciel de trading peuvent automatiquement être transmises à une application Python tierce. | ✅ Fait | 3 | Preuves : `test_no_order_capability.py::test_outbound_guard_denies_by_default`, `test_no_order_capability.py::test_capabilities_refuse_order_plants`, `test_quantower_bridge_safety.py::test_no_order_position_or_account_api`, `test_quantower_bridge_safety.py::test_only_loopback_networking`, `test_quantower_bridge.py::test_depth_is_measured_not_assumed`<br>Essai réel : 2026-12-04 : rien n'a été supposé : la profondeur, les champs et les horodatages transmis ont été mesurés par la recette live avant toute utilisation<br>Contrôle : aucune connexion directe à Rithmic ; les données de Quantower passent uniquement par son API officielle, en local (127.0.0.1) ; la passerelle n'a accès ni aux ordres ni au compte |

#### 3.2A — Profondeur du carnet

| ID | Exigence du cahier | État | Phase | Preuves, reste à faire |
|---|---|---|---:|---|
| 3.2A.01 | Jusqu'à dix niveaux Bid. | ✅ Fait | 3 | Preuves : `src/fluxes/contracts/market_data.py`, `test_contracts.py::test_book_snapshot_declares_real_depth`, `test_contracts.py::test_depth_update_actions`, `src/fluxes/ingestion/quantower/protocol.py`, `test_quantower_bridge.py::test_depth_is_measured_not_assumed`, `src/fluxes/orderflow/book.py`, `test_orderflow.py::test_rebuilt_book_is_checked_against_quantower_snapshots`, `test_orderflow.py::test_a_level_entering_the_snapshot_window_unseen_is_a_difference_at_its_edge`, `test_orderflow.py::test_book_knows_which_prices_it_has_received`, `test_orderflow.py::test_a_difference_at_a_known_price_is_told_apart_from_one_never_received`<br>Essai réel : 2026-12-04 (recette live, MESZ6) : 10 niveaux bid et 10 niveaux ask sur 100 % des instantanés agrégés par prix ; comportement par prix (MBP), pas ordre par ordre (MBO) ; heure UTC sur chaque niveau ; aucun carnet croisé ; 2026-12-04, rejeu de l'enregistrement réel ESZ6 (séance américaine) : carnet reconstruit à partir des incréments identique aux instantanés MBP-10 de Quantower dans 2 320 comparaisons sur 2 320 ; comportement par prix (MBP) confirmé ; 2026-12-04, essai en direct ESZ6 (séance américaine) : carnet reconstruit identique aux instantanés MBP-10 de Quantower dans 3 350 comparaisons sur 3 351 ; le seul écart, au 10e niveau ask (bord de la fenêtre de 10 niveaux : un prix affiché par Quantower absent du carnet reconstruit), réaligné par cet instantané ; 2026-12-04, suivi enregistré ESZ6 (13 h 32 à 14 h 32 New York) : carnet reconstruit identique aux instantanés MBP-10 de Quantower dans 12 747 comparaisons sur 12 748 ; le seul écart, au 10e niveau bid (le carnet reconstruit n'y avait aucun prix), réaligné par cet instantané ; le rejeu en donne désormais l'heure et la nature (prix jamais reçu ou prix connu) ; 2026-12-04, rejeu de l'heure enregistrée : le seul écart (10e niveau bid), 0,6 s après la synchronisation initiale, était à un prix que le carnet reconstruit n'avait jamais reçu (limite de la reconstruction au démarrage, pas une perte) : aucun écart à un prix connu en 12 748 comparaisons |
| 3.2A.02 | Jusqu'à dix niveaux Ask. | ✅ Fait | 3 | Preuves : `src/fluxes/contracts/market_data.py`, `test_contracts.py::test_book_snapshot_declares_real_depth`, `test_contracts.py::test_depth_update_actions`, `src/fluxes/ingestion/quantower/protocol.py`, `test_quantower_bridge.py::test_depth_is_measured_not_assumed`, `src/fluxes/orderflow/book.py`, `test_orderflow.py::test_rebuilt_book_is_checked_against_quantower_snapshots`, `test_orderflow.py::test_a_level_entering_the_snapshot_window_unseen_is_a_difference_at_its_edge`, `test_orderflow.py::test_book_knows_which_prices_it_has_received`, `test_orderflow.py::test_a_difference_at_a_known_price_is_told_apart_from_one_never_received`<br>Essai réel : 2026-12-04 (recette live, MESZ6) : 10 niveaux bid et 10 niveaux ask sur 100 % des instantanés agrégés par prix ; comportement par prix (MBP), pas ordre par ordre (MBO) ; heure UTC sur chaque niveau ; aucun carnet croisé ; 2026-12-04, rejeu de l'enregistrement réel ESZ6 (séance américaine) : carnet reconstruit à partir des incréments identique aux instantanés MBP-10 de Quantower dans 2 320 comparaisons sur 2 320 ; comportement par prix (MBP) confirmé ; 2026-12-04, essai en direct ESZ6 (séance américaine) : carnet reconstruit identique aux instantanés MBP-10 de Quantower dans 3 350 comparaisons sur 3 351 ; le seul écart, au 10e niveau ask (bord de la fenêtre de 10 niveaux : un prix affiché par Quantower absent du carnet reconstruit), réaligné par cet instantané ; 2026-12-04, suivi enregistré ESZ6 (13 h 32 à 14 h 32 New York) : carnet reconstruit identique aux instantanés MBP-10 de Quantower dans 12 747 comparaisons sur 12 748 ; le seul écart, au 10e niveau bid (le carnet reconstruit n'y avait aucun prix), réaligné par cet instantané ; le rejeu en donne désormais l'heure et la nature (prix jamais reçu ou prix connu) ; 2026-12-04, rejeu de l'heure enregistrée : le seul écart (10e niveau bid), 0,6 s après la synchronisation initiale, était à un prix que le carnet reconstruit n'avait jamais reçu (limite de la reconstruction au démarrage, pas une perte) : aucun écart à un prix connu en 12 748 comparaisons |
| 3.2A.03 | Prix par niveau. | ✅ Fait | 3 | Preuves : `src/fluxes/contracts/market_data.py`, `test_contracts.py::test_book_snapshot_declares_real_depth`, `test_contracts.py::test_depth_update_actions`, `src/fluxes/ingestion/quantower/protocol.py`, `test_quantower_bridge.py::test_depth_is_measured_not_assumed`, `src/fluxes/orderflow/book.py`, `test_orderflow.py::test_rebuilt_book_is_checked_against_quantower_snapshots`, `test_orderflow.py::test_a_level_entering_the_snapshot_window_unseen_is_a_difference_at_its_edge`, `test_orderflow.py::test_book_knows_which_prices_it_has_received`, `test_orderflow.py::test_a_difference_at_a_known_price_is_told_apart_from_one_never_received`<br>Essai réel : 2026-12-04 (recette live, MESZ6) : 10 niveaux bid et 10 niveaux ask sur 100 % des instantanés agrégés par prix ; comportement par prix (MBP), pas ordre par ordre (MBO) ; heure UTC sur chaque niveau ; aucun carnet croisé ; 2026-12-04, rejeu de l'enregistrement réel ESZ6 (séance américaine) : carnet reconstruit à partir des incréments identique aux instantanés MBP-10 de Quantower dans 2 320 comparaisons sur 2 320 ; comportement par prix (MBP) confirmé ; 2026-12-04, essai en direct ESZ6 (séance américaine) : carnet reconstruit identique aux instantanés MBP-10 de Quantower dans 3 350 comparaisons sur 3 351 ; le seul écart, au 10e niveau ask (bord de la fenêtre de 10 niveaux : un prix affiché par Quantower absent du carnet reconstruit), réaligné par cet instantané ; 2026-12-04, suivi enregistré ESZ6 (13 h 32 à 14 h 32 New York) : carnet reconstruit identique aux instantanés MBP-10 de Quantower dans 12 747 comparaisons sur 12 748 ; le seul écart, au 10e niveau bid (le carnet reconstruit n'y avait aucun prix), réaligné par cet instantané ; le rejeu en donne désormais l'heure et la nature (prix jamais reçu ou prix connu) ; 2026-12-04, rejeu de l'heure enregistrée : le seul écart (10e niveau bid), 0,6 s après la synchronisation initiale, était à un prix que le carnet reconstruit n'avait jamais reçu (limite de la reconstruction au démarrage, pas une perte) : aucun écart à un prix connu en 12 748 comparaisons |
| 3.2A.04 | Quantité par niveau. | ✅ Fait | 3 | Preuves : `src/fluxes/contracts/market_data.py`, `test_contracts.py::test_book_snapshot_declares_real_depth`, `test_contracts.py::test_depth_update_actions`, `src/fluxes/ingestion/quantower/protocol.py`, `test_quantower_bridge.py::test_depth_is_measured_not_assumed`, `src/fluxes/orderflow/book.py`, `test_orderflow.py::test_rebuilt_book_is_checked_against_quantower_snapshots`, `test_orderflow.py::test_a_level_entering_the_snapshot_window_unseen_is_a_difference_at_its_edge`, `test_orderflow.py::test_book_knows_which_prices_it_has_received`, `test_orderflow.py::test_a_difference_at_a_known_price_is_told_apart_from_one_never_received`<br>Essai réel : 2026-12-04 (recette live, MESZ6) : 10 niveaux bid et 10 niveaux ask sur 100 % des instantanés agrégés par prix ; comportement par prix (MBP), pas ordre par ordre (MBO) ; heure UTC sur chaque niveau ; aucun carnet croisé ; 2026-12-04, rejeu de l'enregistrement réel ESZ6 (séance américaine) : carnet reconstruit à partir des incréments identique aux instantanés MBP-10 de Quantower dans 2 320 comparaisons sur 2 320 ; comportement par prix (MBP) confirmé ; 2026-12-04, essai en direct ESZ6 (séance américaine) : carnet reconstruit identique aux instantanés MBP-10 de Quantower dans 3 350 comparaisons sur 3 351 ; le seul écart, au 10e niveau ask (bord de la fenêtre de 10 niveaux : un prix affiché par Quantower absent du carnet reconstruit), réaligné par cet instantané ; 2026-12-04, suivi enregistré ESZ6 (13 h 32 à 14 h 32 New York) : carnet reconstruit identique aux instantanés MBP-10 de Quantower dans 12 747 comparaisons sur 12 748 ; le seul écart, au 10e niveau bid (le carnet reconstruit n'y avait aucun prix), réaligné par cet instantané ; le rejeu en donne désormais l'heure et la nature (prix jamais reçu ou prix connu) ; 2026-12-04, rejeu de l'heure enregistrée : le seul écart (10e niveau bid), 0,6 s après la synchronisation initiale, était à un prix que le carnet reconstruit n'avait jamais reçu (limite de la reconstruction au démarrage, pas une perte) : aucun écart à un prix connu en 12 748 comparaisons |
| 3.2A.05 | Modifications des niveaux. | ✅ Fait | 3 | Preuves : `src/fluxes/contracts/market_data.py`, `test_contracts.py::test_book_snapshot_declares_real_depth`, `test_contracts.py::test_depth_update_actions`, `src/fluxes/ingestion/quantower/protocol.py`, `test_quantower_bridge.py::test_depth_is_measured_not_assumed`, `src/fluxes/orderflow/book.py`, `test_orderflow.py::test_rebuilt_book_is_checked_against_quantower_snapshots`, `test_orderflow.py::test_a_level_entering_the_snapshot_window_unseen_is_a_difference_at_its_edge`, `test_orderflow.py::test_book_knows_which_prices_it_has_received`, `test_orderflow.py::test_a_difference_at_a_known_price_is_told_apart_from_one_never_received`<br>Essai réel : 2026-12-04 (recette live, MESZ6) : 10 niveaux bid et 10 niveaux ask sur 100 % des instantanés agrégés par prix ; comportement par prix (MBP), pas ordre par ordre (MBO) ; heure UTC sur chaque niveau ; aucun carnet croisé ; 2026-12-04, rejeu de l'enregistrement réel ESZ6 (séance américaine) : carnet reconstruit à partir des incréments identique aux instantanés MBP-10 de Quantower dans 2 320 comparaisons sur 2 320 ; comportement par prix (MBP) confirmé ; 2026-12-04, essai en direct ESZ6 (séance américaine) : carnet reconstruit identique aux instantanés MBP-10 de Quantower dans 3 350 comparaisons sur 3 351 ; le seul écart, au 10e niveau ask (bord de la fenêtre de 10 niveaux : un prix affiché par Quantower absent du carnet reconstruit), réaligné par cet instantané ; 2026-12-04, suivi enregistré ESZ6 (13 h 32 à 14 h 32 New York) : carnet reconstruit identique aux instantanés MBP-10 de Quantower dans 12 747 comparaisons sur 12 748 ; le seul écart, au 10e niveau bid (le carnet reconstruit n'y avait aucun prix), réaligné par cet instantané ; le rejeu en donne désormais l'heure et la nature (prix jamais reçu ou prix connu) ; 2026-12-04, rejeu de l'heure enregistrée : le seul écart (10e niveau bid), 0,6 s après la synchronisation initiale, était à un prix que le carnet reconstruit n'avait jamais reçu (limite de la reconstruction au démarrage, pas une perte) : aucun écart à un prix connu en 12 748 comparaisons |
| 3.2A.06 | Ajouts et retraits. | ✅ Fait | 3 | Preuves : `src/fluxes/contracts/market_data.py`, `test_contracts.py::test_book_snapshot_declares_real_depth`, `test_contracts.py::test_depth_update_actions`, `src/fluxes/ingestion/quantower/protocol.py`, `test_quantower_bridge.py::test_depth_is_measured_not_assumed`, `src/fluxes/orderflow/book.py`, `test_orderflow.py::test_rebuilt_book_is_checked_against_quantower_snapshots`, `test_orderflow.py::test_a_level_entering_the_snapshot_window_unseen_is_a_difference_at_its_edge`, `test_orderflow.py::test_book_knows_which_prices_it_has_received`, `test_orderflow.py::test_a_difference_at_a_known_price_is_told_apart_from_one_never_received`<br>Essai réel : 2026-12-04 (recette live, MESZ6) : 10 niveaux bid et 10 niveaux ask sur 100 % des instantanés agrégés par prix ; comportement par prix (MBP), pas ordre par ordre (MBO) ; heure UTC sur chaque niveau ; aucun carnet croisé ; 2026-12-04, rejeu de l'enregistrement réel ESZ6 (séance américaine) : carnet reconstruit à partir des incréments identique aux instantanés MBP-10 de Quantower dans 2 320 comparaisons sur 2 320 ; comportement par prix (MBP) confirmé ; 2026-12-04, essai en direct ESZ6 (séance américaine) : carnet reconstruit identique aux instantanés MBP-10 de Quantower dans 3 350 comparaisons sur 3 351 ; le seul écart, au 10e niveau ask (bord de la fenêtre de 10 niveaux : un prix affiché par Quantower absent du carnet reconstruit), réaligné par cet instantané ; 2026-12-04, suivi enregistré ESZ6 (13 h 32 à 14 h 32 New York) : carnet reconstruit identique aux instantanés MBP-10 de Quantower dans 12 747 comparaisons sur 12 748 ; le seul écart, au 10e niveau bid (le carnet reconstruit n'y avait aucun prix), réaligné par cet instantané ; le rejeu en donne désormais l'heure et la nature (prix jamais reçu ou prix connu) ; 2026-12-04, rejeu de l'heure enregistrée : le seul écart (10e niveau bid), 0,6 s après la synchronisation initiale, était à un prix que le carnet reconstruit n'avait jamais reçu (limite de la reconstruction au démarrage, pas une perte) : aucun écart à un prix connu en 12 748 comparaisons |
| 3.2A.07 | Meilleur Bid et meilleur Ask. | ✅ Fait | 3 | Preuves : `src/fluxes/contracts/market_data.py`, `test_contracts.py::test_bbo_price_and_size_pairing`, `test_orderflow.py::test_aggressor_is_compared_with_the_last_best_quote`<br>Essai réel : 2026-12-04 (recette live, MESZ6) : meilleur bid et meilleur ask reçus avec leur heure source ; 2026-12-04, votre PC : rejeu par « fluxes orderflow rejouer » de l'enregistrement réel ESZ6 (9 h 57 à 10 h 07 New York, séance américaine, 1,48 million de lignes) : côté agresseur fourni sur 100 % du volume ; aucune transaction écartée ni tardive ; aucun message perdu ni hors séquence ; aucune ligne rejetée ; côté agresseur cohérent avec le meilleur prix reçu juste avant sur 100 % des transactions ; 2026-12-04, votre PC : essai en direct par « fluxes orderflow suivre » sur ESZ6 (12 h 00 à 12 h 15 New York, séance américaine) : 16 barres d'une minute, les 14 complètes toutes de qualité OK ; côté agresseur fourni sur 100 % du volume ; aucun message perdu ni hors séquence ; aucune ligne rejetée ; côté agresseur cohérent avec le meilleur prix reçu juste avant sur 100 % des transactions |
| 3.2A.08 | Spread. | ✅ Fait | 4 | Preuves : `src/fluxes/orderflow/bars.py`, `test_orderflow.py::test_bars_delta_cvd_footprint_and_poc`<br>Essai réel : 2026-12-04, rejeu de l'enregistrement réel ESZ6 (séance américaine) : carnet reconstruit à partir des incréments identique aux instantanés MBP-10 de Quantower dans 2 320 comparaisons sur 2 320 ; comportement par prix (MBP) confirmé ; 2026-12-04, essai en direct ESZ6 (séance américaine) : carnet reconstruit identique aux instantanés MBP-10 de Quantower dans 3 350 comparaisons sur 3 351 ; le seul écart, au 10e niveau ask (bord de la fenêtre de 10 niveaux : un prix affiché par Quantower absent du carnet reconstruit), réaligné par cet instantané |
| 3.2A.09 | Déséquilibre de profondeur. | ✅ Fait | 4 | Preuves : `src/fluxes/orderflow/bars.py`, `test_orderflow.py::test_bars_delta_cvd_footprint_and_poc`<br>Essai réel : 2026-12-04, rejeu de l'enregistrement réel ESZ6 (séance américaine) : carnet reconstruit à partir des incréments identique aux instantanés MBP-10 de Quantower dans 2 320 comparaisons sur 2 320 ; comportement par prix (MBP) confirmé ; 2026-12-04, essai en direct ESZ6 (séance américaine) : carnet reconstruit identique aux instantanés MBP-10 de Quantower dans 3 350 comparaisons sur 3 351 ; le seul écart, au 10e niveau ask (bord de la fenêtre de 10 niveaux : un prix affiché par Quantower absent du carnet reconstruit), réaligné par cet instantané |
| 3.2A.10 | Évolution de la liquidité affichée. | ✅ Fait | 4 | Preuves : `src/fluxes/orderflow/bars.py`, `src/fluxes/orderflow/engine.py`, `test_orderflow.py::test_rebuilt_book_is_checked_against_quantower_snapshots`<br>Essai réel : 2026-12-04, rejeu de l'enregistrement réel ESZ6 (séance américaine) : carnet reconstruit à partir des incréments identique aux instantanés MBP-10 de Quantower dans 2 320 comparaisons sur 2 320 ; comportement par prix (MBP) confirmé ; 2026-12-04, essai en direct ESZ6 (séance américaine) : carnet reconstruit identique aux instantanés MBP-10 de Quantower dans 3 350 comparaisons sur 3 351 ; le seul écart, au 10e niveau ask (bord de la fenêtre de 10 niveaux : un prix affiché par Quantower absent du carnet reconstruit), réaligné par cet instantané |
| 3.2A.11 | Ne jamais prétendre disposer du MBP-10 si seul le L1 ou une profondeur réduite est accessible. | ✅ Fait | 3 | Preuves : `src/fluxes/contracts/market_data.py`, `test_contracts.py::test_book_snapshot_declares_real_depth`, `test_quantower_bridge.py::test_depth_is_measured_not_assumed`, `test_quantower_bridge.py::test_single_level_book_is_flagged_as_probably_l1`, `test_quantower_bridge.py::test_mbo_behaviour_is_detected_from_live_order_ids`<br>Essai réel : 2026-12-04 : profondeur mesurée, non supposée : 10 niveaux constatés des deux côtés sur 100 % des instantanés ; nature MBP établie par les identifiants des incréments |

#### 3.2B — Time & Sales

| ID | Exigence du cahier | État | Phase | Preuves, reste à faire |
|---|---|---|---:|---|
| 3.2B.01 | Horodatage d'exécution. | 🟡 Partiel | 3 | Preuves : `src/fluxes/ingestion/quantower/protocol.py`, `test_quantower_bridge.py::test_absent_source_time_is_kept_absent`<br>Essai réel : 2026-12-04 (recette live, MESZ6) : heure source présente sur 100 % des transactions, en UTC, donnée par une horloge distante (pas celle du PC)<br>**Reste :** nature exacte de cette heure (exécution à la bourse ou serveur Rithmic) : non documentée par Quantower ; à établir par comparaison avec une source de référence |
| 3.2B.02 | Prix. | ✅ Fait | 3 | Preuves : `src/fluxes/contracts/market_data.py`, `src/fluxes/ingestion/quantower/protocol.py`, `test_contracts.py::test_trade_aggressor_and_provenance_are_coupled`, `test_quantower_bridge.py::test_every_message_type_parses`<br>Essai réel : 2026-12-04 (recette live, MESZ6) : chaque transaction porte prix, quantité et heure source ; AggressorFlag Buy ou Sell sur 100 % des transactions ; aucun TradeId transmis ; aucun prix hors de la grille de 0,25 |
| 3.2B.03 | Volume. | ✅ Fait | 3 | Preuves : `src/fluxes/contracts/market_data.py`, `src/fluxes/ingestion/quantower/protocol.py`, `test_contracts.py::test_trade_aggressor_and_provenance_are_coupled`, `test_quantower_bridge.py::test_every_message_type_parses`<br>Essai réel : 2026-12-04 (recette live, MESZ6) : chaque transaction porte prix, quantité et heure source ; AggressorFlag Buy ou Sell sur 100 % des transactions ; aucun TradeId transmis ; aucun prix hors de la grille de 0,25 |
| 3.2B.04 | Direction/agresseur si disponible. | ✅ Fait | 3 | Preuves : `src/fluxes/ingestion/quantower/protocol.py`, `test_contracts.py::test_trade_aggressor_and_provenance_are_coupled`, `test_quantower_bridge.py::test_every_message_type_parses`<br>Essai réel : 2026-12-04 (recette live, MESZ6) : AggressorFlag Buy ou Sell sur 100 % des transactions<br>Note : Valeur transmise par Quantower : l'API ne dit pas s'il la relaie de Rithmic ou la calcule. Provenance « plateforme », jamais présentée comme une information de la bourse. |
| 3.2B.05 | Identifiant de transaction si disponible. | ✅ Fait | 3 | Preuves : `src/fluxes/ingestion/quantower/protocol.py`, `test_quantower_bridge.py::test_every_message_type_parses`<br>Essai réel : 2026-12-04 (recette live, MESZ6) : aucun TradeId transmis, sur aucune transaction<br>Note : Non disponible : chaque transaction est identifiée par son numéro de séquence dans la passerelle. |
| 3.2B.06 | Informations de marché si disponibles. | ⬜ À faire | 3 | Note : Champs réels constatés le 2026-12-04 : prix, quantité, côté agresseur, heure ; pas d'identifiant de transaction. La passerelle lit aussi la direction du tick (non examinée par la recette). |
| 3.2B.07 | Si le côté agressif n'est pas fourni, documenter la méthode d'estimation utilisée. Ne jamais présenter une estimation comme une information confirmée par la bourse. | ✅ Fait | 3 | Preuves : `test_contracts.py::test_trade_aggressor_and_provenance_are_coupled`<br>Essai réel : 2026-12-04 (recette live, MESZ6) : côté agresseur fourni pour 100 % des transactions : aucune estimation n'est utilisée<br>Note : Une estimation serait obligatoirement marquée MODEL_ESTIMATED. Le côté fourni par Quantower est de provenance plateforme, non prouvée bourse. |

#### 3.2C — Intégrité des données

| ID | Exigence du cahier | État | Phase | Preuves, reste à faire |
|---|---|---|---:|---|
| 3.2C.01 | Événements manquants. | ✅ Fait | 3 | Preuves : `src/fluxes/data_quality/sequence.py`, `test_data_quality.py::test_sequence_events`, `test_data_quality.py::test_missing_count_matches_holes`, `test_orderflow.py::test_sequence_gap_degrades_the_bar_and_unsyncs_the_book`, `test_orderflow.py::test_lost_messages_between_two_links_are_counted`<br>Essai réel : recette du 2026-12-04 : trous de numérotation comptés ; aucune perte pendant les liaisons ; 2026-12-04, votre PC : rejeu par « fluxes orderflow rejouer » de l'enregistrement réel ESZ6 (9 h 57 à 10 h 07 New York, séance américaine, 1,48 million de lignes) : côté agresseur fourni sur 100 % du volume ; aucune transaction écartée ni tardive ; aucun message perdu ni hors séquence ; aucune ligne rejetée ; 2026-12-04, votre PC : essai en direct par « fluxes orderflow suivre » sur ESZ6 (12 h 00 à 12 h 15 New York, séance américaine) : 16 barres d'une minute, les 14 complètes toutes de qualité OK ; côté agresseur fourni sur 100 % du volume ; aucun message perdu ni hors séquence ; aucune ligne rejetée ; 2026-12-04, votre PC : suivi en direct enregistré par « fluxes orderflow suivre » sur ESZ6 (13 h 32 à 14 h 32 New York, séance américaine, 2,41 millions de lignes) : 61 barres d'une minute, dont 59 complètes ; 37 de qualité OK, les 22 autres dégradées par des transactions reçues plus de 500 ms après la livraison la plus rapide ; aucun message perdu ; aucune ligne rejetée |
| 3.2C.02 | Événements dupliqués. | ✅ Fait | 3 | Preuves : `test_data_quality.py::test_sequence_events`, `test_data_quality.py::test_sequence_assessment_statuses`, `test_orderflow.py::test_sequence_gap_degrades_the_bar_and_unsyncs_the_book`<br>Essai réel : recette du 2026-12-04 : numérotation contrôlée ; aucun événement en double ; 2026-12-04, votre PC : rejeu par « fluxes orderflow rejouer » de l'enregistrement réel ESZ6 (9 h 57 à 10 h 07 New York, séance américaine, 1,48 million de lignes) : côté agresseur fourni sur 100 % du volume ; aucune transaction écartée ni tardive ; aucun message perdu ni hors séquence ; aucune ligne rejetée ; 2026-12-04, votre PC : essai en direct par « fluxes orderflow suivre » sur ESZ6 (12 h 00 à 12 h 15 New York, séance américaine) : 16 barres d'une minute, les 14 complètes toutes de qualité OK ; côté agresseur fourni sur 100 % du volume ; aucun message perdu ni hors séquence ; aucune ligne rejetée |
| 3.2C.03 | Événements désordonnés. | ✅ Fait | 3 | Preuves : `test_data_quality.py::test_sequence_events`, `test_data_quality.py::test_timestamp_regression_monitor`, `test_orderflow.py::test_sequence_gap_degrades_the_bar_and_unsyncs_the_book`<br>Essai réel : recette du 2026-12-04 : aucun événement hors ordre dans la numérotation ; retours en arrière de l'heure source comptés (quelques dizaines, carnet et cotations) ; 2026-12-04, votre PC : rejeu par « fluxes orderflow rejouer » de l'enregistrement réel ESZ6 (9 h 57 à 10 h 07 New York, séance américaine, 1,48 million de lignes) : côté agresseur fourni sur 100 % du volume ; aucune transaction écartée ni tardive ; aucun message perdu ni hors séquence ; aucune ligne rejetée ; 2026-12-04, votre PC : essai en direct par « fluxes orderflow suivre » sur ESZ6 (12 h 00 à 12 h 15 New York, séance américaine) : 16 barres d'une minute, les 14 complètes toutes de qualité OK ; côté agresseur fourni sur 100 % du volume ; aucun message perdu ni hors séquence ; aucune ligne rejetée |
| 3.2C.04 | Déconnexions. | 🟡 Partiel | 3 | Preuves : `src/fluxes/contracts/market_data.py`, `test_contracts.py::test_feed_status_must_explain`, `test_orderflow.py::test_platform_disconnection`<br>Essai réel : recette du 2026-12-04 : arrêt de la stratégie détecté et daté ; 2026-12-04, votre PC : rejeu par « fluxes orderflow rejouer » de l'enregistrement réel ESZ6 (9 h 57 à 10 h 07 New York, séance américaine, 1,48 million de lignes) : côté agresseur fourni sur 100 % du volume ; aucune transaction écartée ni tardive ; aucun message perdu ni hors séquence ; aucune ligne rejetée<br>**Reste :** coupure de la connexion Rithmic elle-même, à provoquer sans position ouverte (le moteur la signale : test_platform_disconnection) |
| 3.2C.05 | Reconnexions. | 🟡 Partiel | 3 | Preuves : `test_data_quality.py::test_sequence_reset_after_resubscription`, `test_orderflow.py::test_lost_messages_between_two_links_are_counted`<br>Essai réel : recette du 2026-12-04 : nouvelle liaison et nouvelle session détectées 5 s après l'arrêt ; 2026-12-04, votre PC : rejeu par « fluxes orderflow rejouer » de l'enregistrement réel ESZ6 (9 h 57 à 10 h 07 New York, séance américaine, 1,48 million de lignes) : côté agresseur fourni sur 100 % du volume ; aucune transaction écartée ni tardive ; aucun message perdu ni hors séquence ; aucune ligne rejetée<br>**Reste :** coupure de la connexion Rithmic elle-même, à provoquer sans position ouverte (le moteur la signale : test_platform_disconnection) |
| 3.2C.06 | Latence du flux. | ✅ Fait | 3 | Preuves : `src/fluxes/data_quality/clock.py`, `test_data_quality.py::test_clock_skew_statuses`, `test_orderflow.py::test_clock_lag_is_reported_and_excess_delay_degrades_the_bar`, `test_storage.py::test_rotation_never_waits_for_the_seal`, `test_orderflow.py::test_delay_episodes_are_told_apart_by_the_bridge_heartbeats`, `test_orderflow.py::test_heartbeat_windows_show_the_longest_interval_around_them`, `test_orderflow.py::test_a_stream_without_heartbeats_says_so`, `test_orderflow.py::test_seal_intervals_come_from_the_manifests`<br>Essai réel : recette du 2026-12-04 : délai passerelle -> FLUXES médian 0,9 ms, p99 8,7 ms ; écart PC - heure source mesuré ; 2026-12-04, rejeu ESZ6 : retard des transactions au-delà du délai le plus court mesuré en continu (médiane 30 ms, p99 122 ms, maximum 2,1 s) ; 152 transactions au-delà de 500 ms signalées dans leur barre ; 2026-12-04, essai en direct ESZ6 : retard des transactions au-delà du délai le plus court (médiane 5 ms, p99 117 ms, maximum 436 ms), aucune au-delà de 500 ms ; délai passerelle -> FLUXES médian 0 ms, p99 5 ms, maximum 49 ms ; 2026-12-04, suivi enregistré ESZ6 (13 h 32 à 14 h 32 New York) : retard des transactions au-delà du délai le plus court médian 6 ms, p99 2 468 ms, maximum 6 212 ms (14:08:01 New York) ; 22 barres complètes sur 59 dégradées au-delà de 500 ms ; délai passerelle -> FLUXES médian 0 ms, p99 26 ms, maximum 188 ms (p99 5 ms, maximum 49 ms sans enregistrement à midi) : le retard s'est formé avant la passerelle, pas dans FLUXES ; le rejeu en cherche la cause (épisodes de retard comparés aux battements de la passerelle et aux scellements de l'archive) ; 2026-12-04, rejeu de l'heure enregistrée : 35 épisodes de retard, battements de la passerelle réguliers pendant chacun (3 600 reçus, plus long intervalle 1,09 s) ; les 5 plus forts hors des scellements de l'archive ; file de la passerelle au plus 24 messages : le retard s'est formé avant la passerelle (Rithmic, réseau ou traitement des données dans Quantower), ni dans FLUXES ni par un gel de Quantower ou du PC ; ping de la connexion non fourni par Quantower sur la connexion Rithmic |
| 3.2C.07 | Incohérences d'horodatage. | 🟡 Partiel | 3 | Preuves : `test_data_quality.py::test_future_timestamp_tolerance`, `test_data_quality.py::test_timestamp_regression_monitor`, `test_contracts.py::test_header_rejects_bad_timestamps`<br>Essai réel : recette du 2026-12-04 : heure source UTC sur 100 % des événements ; retours en arrière comptés ; horloge du PC en retard d'au moins 0,22 s<br>**Reste :** contrôle continu dans le moteur en direct (phase 4) : à ce jour, mesuré par les recettes du 2026-12-04 (MES de nuit, ES en séance américaine) |
| 3.2C.08 | Carnet périmé. | 🟡 Partiel | 3 | Preuves : `src/fluxes/data_quality/freshness.py`, `test_data_quality.py::test_fresh_stale_and_boundary`, `test_data_quality.py::test_receipt_reference_detects_silent_feed`<br>Essai réel : recette du 2026-12-04 : silences du flux mesurés (le plus long : moins d'une seconde)<br>**Reste :** contrôle continu dans le moteur en direct (phase 4) : à ce jour, mesuré par les recettes du 2026-12-04 (MES de nuit, ES en séance américaine) |
| 3.2C.09 | Carnet croisé ou invalide. | 🟡 Partiel | 3 | Preuves : `src/fluxes/data_quality/book.py`, `test_data_quality.py::test_book_validation`<br>Essai réel : recette du 2026-12-04 : aucun carnet croisé ni niveau mal ordonné<br>**Reste :** contrôle continu dans le moteur en direct (phase 4) : à ce jour, mesuré par les recettes du 2026-12-04 (MES de nuit, ES en séance américaine) |
| 3.2C.10 | Incomplétude des données. | 🟡 Partiel | 3 | Preuves : `test_data_quality.py::test_gate_fails_closed_on_missing_feed`, `test_contracts.py::test_unavailable_metrics_are_listed`<br>Essai réel : recette du 2026-12-04 : 10 niveaux sur 100 % des instantanés ; heure source sur 100 % des événements ; absence de TradeId signalée<br>**Reste :** contrôle continu dans le moteur en direct (phase 4) : à ce jour, mesuré par les recettes du 2026-12-04 (MES de nuit, ES en séance américaine) |
| 3.2C.11 | Aucun scénario dépendant d'un flux critique défaillant ne doit être généré. | 🟡 Partiel | 3 | Preuves : `test_data_quality.py::test_gate_blocks_unusable_status`, `test_contracts.py::test_candidate_invariants`<br>**Reste :** moteur de scénarios (phase 5) |

### 4. Moteurs quantitatifs principaux

#### 4.1 — Moteur Options Intelligence

| ID | Exigence du cahier | État | Phase | Preuves, reste à faire |
|---|---|---|---:|---|
| 4.1.01 | Chaque moteur doit être indépendant, documenté et testable. | 🟡 Partiel |  | Preuves : `docs/01_architecture.md`, `src/fluxes/options/__init__.py`, `test_no_order_capability.py::test_analysis_layers_do_not_read_the_clock`<br>**Reste :** construire chaque moteur avec ses tests (phase 4) |
| 4.1.02 | GEX Volume net. | ⬜ À faire | 4 | Note : Données FederGEX déjà collectées et archivées depuis le 2026-12-03 (voir 3.1). |
| 4.1.03 | GEX OI net. | ⬜ À faire | 4 | Note : Données FederGEX déjà collectées et archivées depuis le 2026-12-03 (voir 3.1). |
| 4.1.04 | Concentrations Gamma par strike. | ⬜ À faire | 4 | Note : Données FederGEX déjà collectées et archivées depuis le 2026-12-03 (voir 3.1). |
| 4.1.05 | Zero Gamma. | ⬜ À faire | 4 | Note : Données FederGEX déjà collectées et archivées depuis le 2026-12-03 (voir 3.1). |
| 4.1.06 | Niveaux Gamma positifs et négatifs majeurs. | ⬜ À faire | 4 | Note : Données FederGEX déjà collectées et archivées depuis le 2026-12-03 (voir 3.1). |
| 4.1.07 | Variations d'exposition Gamma. | ⬜ À faire | 4 | Note : Données FederGEX déjà collectées et archivées depuis le 2026-12-03 (voir 3.1). |
| 4.1.08 | Dynamique Flow. | ⬜ À faire | 4 | Note : Données FederGEX déjà collectées et archivées depuis le 2026-12-03 (voir 3.1). |
| 4.1.09 | Dynamique Build. | ⬜ À faire | 4 | Note : Données FederGEX déjà collectées et archivées depuis le 2026-12-03 (voir 3.1). |
| 4.1.10 | DEX, Vanna et Charm disponibles. | ⬜ À faire | 4 | **Dépend de :** support_federgex<br>Note : SPX et SPY uniquement. |
| 4.1.11 | Volatilité implicite. | ⬜ À faire | 4 | **Dépend de :** support_federgex<br>Note : Candidats callIv et putIv (SPX et SPY uniquement). |
| 4.1.12 | Fraîcheur des données options. | ✅ Fait |  | Preuves : `config/quality.yaml`, `test_data_quality.py::test_fresh_stale_and_boundary`, `test_data_quality.py::test_source_age_not_hidden_by_recent_receipt`, `src/fluxes/normalization/federgex_monitor.py`, `test_federgex_normalization.py::test_stale_whatever_the_status_says`, `test_federgex_normalization.py::test_frozen_content_without_greeks`<br>Essai réel : 2026-12-04 : rejeu des réponses réelles SPX et SPY du 2026-12-03 : 17 réponses nouvelles par canal pendant la séance, puis contenu figé reconnu après 16 h 00 (New York) ; avec la séance prolongée pour l'essai, verdict « périmé » par l'heure source des Greeks alors que FederGEX annonçait encore « live » ; 2026-12-04, votre PC, pendant la séance : « fluxes federgex suivre » 600 s, 120 réponses SPX et 120 SPY, toutes jugées nouvelles (FRAIS), les trois blocs Greeks dans chaque réponse, aucun champ absent ni inconnu |
| 4.1.13 | Contexte d'exposition statique. | ⬜ À faire | 4 | Note : Données FederGEX déjà collectées et archivées depuis le 2026-12-03 (voir 3.1). |
| 4.1.14 | Variations intraday. | ⬜ À faire | 4 | Note : Données FederGEX déjà collectées et archivées depuis le 2026-12-03 (voir 3.1). |
| 4.1.15 | Variations significatives. | ⬜ À faire | 4 | Note : Données FederGEX déjà collectées et archivées depuis le 2026-12-03 (voir 3.1). |
| 4.1.16 | Variations non significatives statistiquement. | ⬜ À faire | 4 | Note : Données FederGEX déjà collectées et archivées depuis le 2026-12-03 (voir 3.1). |
| 4.1.17 | Étudier la relation entre les expositions options et le comportement ultérieur du prix ES. | ⬜ À faire | 6 | **Dépend de :** rithmic, historique |
| 4.1.18 | Ne jamais supposer une relation universelle entre le signe du GEX et la direction future du marché. | ⬜ À faire | 5 | Note : Règle enregistrée ; elle sera testée dans le moteur de scénarios. |

#### 4.2 — Moteur Gamma Dynamics

| ID | Exigence du cahier | État | Phase | Preuves, reste à faire |
|---|---|---|---:|---|
| 4.2.01 | Concentrations Gamma. | ⬜ À faire | 4 | Note : Données collectées (strikes, flow, build) ; moteur à construire. |
| 4.2.02 | Variations par strike. | ⬜ À faire | 4 | Note : Données collectées (strikes, flow, build) ; moteur à construire. |
| 4.2.03 | Pulsations Flow. | ⬜ À faire | 4 | Note : Données collectées (strikes, flow, build) ; moteur à construire. |
| 4.2.04 | Accumulation Build. | ⬜ À faire | 4 | Note : Données collectées (strikes, flow, build) ; moteur à construire. |
| 4.2.05 | Classifications Add/Remove. | ⬜ À faire | 4 | Note : Données collectées (strikes, flow, build) ; moteur à construire. |
| 4.2.06 | Changements autour des strikes importants. | ⬜ À faire | 4 | Note : Données collectées (strikes, flow, build) ; moteur à construire. |
| 4.2.07 | Différences entre GEX Volume et GEX OI. | ⬜ À faire | 4 | Note : Données collectées (strikes, flow, build) ; moteur à construire. |
| 4.2.08 | Évolution de la relation entre spot et niveaux Gamma. | ⬜ À faire | 4 | Note : Données collectées (strikes, flow, build) ; moteur à construire. |
| 4.2.09 | Suivre ces caractéristiques dans le temps. | ⬜ À faire | 4 | Note : Données collectées (strikes, flow, build) ; moteur à construire. |
| 4.2.10 | Détecter les changements significatifs selon des critères explicites et testables. | ⬜ À faire | 4 | Note : Données collectées (strikes, flow, build) ; moteur à construire. |
| 4.2.11 | Ne pas inventer des seuils arbitraires pour multiplier les événements. | ⬜ À faire | 4 | Note : Règle enregistrée : tout seuil devra être justifié et testé. |

#### 4.3 — Moteur Greeks Intelligence

| ID | Exigence du cahier | État | Phase | Preuves, reste à faire |
|---|---|---|---:|---|
| 4.3.01 | Delta Exposure. | ⬜ À faire | 4 | **Dépend de :** support_federgex<br>Note : Données disponibles pour SPX et SPY uniquement (groupe state). |
| 4.3.02 | Vanna Exposure. | ⬜ À faire | 4 | **Dépend de :** support_federgex<br>Note : Données disponibles pour SPX et SPY uniquement (groupe state). |
| 4.3.03 | Charm Exposure. | ⬜ À faire | 4 | **Dépend de :** support_federgex<br>Note : Données disponibles pour SPX et SPY uniquement (groupe state). |
| 4.3.04 | Volatilité implicite. | ⬜ À faire | 4 | **Dépend de :** support_federgex<br>Note : Données disponibles pour SPX et SPY uniquement (groupe state). |
| 4.3.05 | Variations de ces métriques. | ⬜ À faire | 4 | **Dépend de :** support_federgex<br>Note : Données disponibles pour SPX et SPY uniquement (groupe state). |
| 4.3.06 | Relations avec le prix et les régimes de volatilité. | ⬜ À faire | 4 | **Dépend de :** support_federgex, rithmic<br>Note : Données disponibles pour SPX et SPY uniquement (groupe state). |
| 4.3.07 | Documenter les unités et formules exactes. | ⛔ Bloqué |  | Preuves : `docs/07_blocages_et_dependances.md`<br>**Dépend de :** support_federgex<br>Note : Les données se déclarent elles-mêmes « provider_native_unverified ». |
| 4.3.08 | Ne pas supposer que toutes les métriques sont actualisées à la même fréquence. | ✅ Fait |  | Preuves : `src/fluxes/core/metrics.py`, `test_core_metrics_canonical_ids.py::test_metric_invariants`, `src/fluxes/normalization/federgex.py`, `test_federgex_normalization.py::test_greek_blocks_are_parsed_with_iv_sentinels`<br>Essai réel : 2026-12-03 : chaque Greek a son propre horodatage (charm parfois une seconde derrière delta et vanna), distinct de celui du snapshot<br>Note : Chaque valeur porte son heure d'événement : l'heure du snapshot pour les métriques générales, l'heure source de son bloc pour delta, vanna et charm ; le verdict de fraîcheur retient la plus ancienne. |

#### 4.4 — Moteur Futures Order Flow : analyse Bid/Ask

| ID | Exigence du cahier | État | Phase | Preuves, reste à faire |
|---|---|---|---:|---|
| 4.4.01 | Utiliser les données réelles Rithmic. | ✅ Fait | 4 | Preuves : `src/fluxes/ingestion/quantower/receiver.py`, `test_quantower_bridge_dotnet.py::test_real_bridge_streams_to_the_python_receiver`, `src/fluxes/orderflow/engine.py`, `src/fluxes/ingestion/quantower/orderflow_feed.py`, `test_orderflow.py::test_replay_of_the_recorded_bridge_gives_the_same_bars`, `test_orderflow.py::test_live_follow_over_the_local_socket`, `test_orderflow.py::test_a_recorded_live_follow_replays_to_the_bars_shown_live`, `test_orderflow.py::test_live_mode_never_uses_nor_records_a_link_that_is_not_rithmic`<br>Essai réel : 2026-12-04 : flux réel MESZ6 reçu par FLUXES via la passerelle Quantower (recette 8/8) ; 2026-12-04, votre PC : rejeu par « fluxes orderflow rejouer » de l'enregistrement réel ESZ6 (9 h 57 à 10 h 07 New York, séance américaine, 1,48 million de lignes) : côté agresseur fourni sur 100 % du volume ; aucune transaction écartée ni tardive ; aucun message perdu ni hors séquence ; aucune ligne rejetée ; 2026-12-04, votre PC : essai en direct par « fluxes orderflow suivre » sur ESZ6 (12 h 00 à 12 h 15 New York, séance américaine) : 16 barres d'une minute, les 14 complètes toutes de qualité OK ; côté agresseur fourni sur 100 % du volume ; aucun message perdu ni hors séquence ; aucune ligne rejetée ; 2026-12-04, votre PC : suivi en direct enregistré par « fluxes orderflow suivre » sur ESZ6 (13 h 32 à 14 h 32 New York, séance américaine, 2,41 millions de lignes) : 61 barres d'une minute, dont 59 complètes ; 37 de qualité OK, les 22 autres dégradées par des transactions reçues plus de 500 ms après la livraison la plus rapide ; aucun message perdu ; aucune ligne rejetée |
| 4.4.02 | Achats agressifs. | ✅ Fait | 4 | Preuves : `src/fluxes/orderflow/bars.py`, `test_orderflow.py::test_bars_delta_cvd_footprint_and_poc`, `test_orderflow.py::test_missing_aggressor_is_never_estimated`, `test_orderflow.py::test_aggressor_is_compared_with_the_last_best_quote`<br>Essai réel : 2026-12-04, votre PC : rejeu par « fluxes orderflow rejouer » de l'enregistrement réel ESZ6 (9 h 57 à 10 h 07 New York, séance américaine, 1,48 million de lignes) : côté agresseur fourni sur 100 % du volume ; aucune transaction écartée ni tardive ; aucun message perdu ni hors séquence ; aucune ligne rejetée ; côté agresseur cohérent avec le meilleur prix reçu juste avant sur 100 % des transactions ; 2026-12-04, votre PC : essai en direct par « fluxes orderflow suivre » sur ESZ6 (12 h 00 à 12 h 15 New York, séance américaine) : 16 barres d'une minute, les 14 complètes toutes de qualité OK ; côté agresseur fourni sur 100 % du volume ; aucun message perdu ni hors séquence ; aucune ligne rejetée ; côté agresseur cohérent avec le meilleur prix reçu juste avant sur 100 % des transactions<br>Note : Côté agresseur tel que fourni par Quantower (AggressorFlag), jamais estimé : une transaction sans côté compte dans le volume, hors delta, et la barre le signale. |
| 4.4.03 | Ventes agressives. | ✅ Fait | 4 | Preuves : `src/fluxes/orderflow/bars.py`, `test_orderflow.py::test_bars_delta_cvd_footprint_and_poc`, `test_orderflow.py::test_missing_aggressor_is_never_estimated`, `test_orderflow.py::test_aggressor_is_compared_with_the_last_best_quote`<br>Essai réel : 2026-12-04, votre PC : rejeu par « fluxes orderflow rejouer » de l'enregistrement réel ESZ6 (9 h 57 à 10 h 07 New York, séance américaine, 1,48 million de lignes) : côté agresseur fourni sur 100 % du volume ; aucune transaction écartée ni tardive ; aucun message perdu ni hors séquence ; aucune ligne rejetée ; côté agresseur cohérent avec le meilleur prix reçu juste avant sur 100 % des transactions ; 2026-12-04, votre PC : essai en direct par « fluxes orderflow suivre » sur ESZ6 (12 h 00 à 12 h 15 New York, séance américaine) : 16 barres d'une minute, les 14 complètes toutes de qualité OK ; côté agresseur fourni sur 100 % du volume ; aucun message perdu ni hors séquence ; aucune ligne rejetée ; côté agresseur cohérent avec le meilleur prix reçu juste avant sur 100 % des transactions<br>Note : Côté agresseur tel que fourni par Quantower (AggressorFlag), jamais estimé : une transaction sans côté compte dans le volume, hors delta, et la barre le signale. |
| 4.4.04 | Volume Bid. | ✅ Fait | 4 | Preuves : `src/fluxes/orderflow/bars.py`, `test_orderflow.py::test_bars_delta_cvd_footprint_and_poc`<br>Essai réel : 2026-12-04, votre PC : rejeu par « fluxes orderflow rejouer » de l'enregistrement réel ESZ6 (9 h 57 à 10 h 07 New York, séance américaine, 1,48 million de lignes) : côté agresseur fourni sur 100 % du volume ; aucune transaction écartée ni tardive ; aucun message perdu ni hors séquence ; aucune ligne rejetée ; 2026-12-04, votre PC : essai en direct par « fluxes orderflow suivre » sur ESZ6 (12 h 00 à 12 h 15 New York, séance américaine) : 16 barres d'une minute, les 14 complètes toutes de qualité OK ; côté agresseur fourni sur 100 % du volume ; aucun message perdu ni hors séquence ; aucune ligne rejetée<br>Note : Volume Bid = volume des transactions dont l'agresseur est vendeur (il frappe le bid). |
| 4.4.05 | Volume Ask. | ✅ Fait | 4 | Preuves : `src/fluxes/orderflow/bars.py`, `test_orderflow.py::test_bars_delta_cvd_footprint_and_poc`<br>Essai réel : 2026-12-04, votre PC : rejeu par « fluxes orderflow rejouer » de l'enregistrement réel ESZ6 (9 h 57 à 10 h 07 New York, séance américaine, 1,48 million de lignes) : côté agresseur fourni sur 100 % du volume ; aucune transaction écartée ni tardive ; aucun message perdu ni hors séquence ; aucune ligne rejetée ; 2026-12-04, votre PC : essai en direct par « fluxes orderflow suivre » sur ESZ6 (12 h 00 à 12 h 15 New York, séance américaine) : 16 barres d'une minute, les 14 complètes toutes de qualité OK ; côté agresseur fourni sur 100 % du volume ; aucun message perdu ni hors séquence ; aucune ligne rejetée<br>Note : Volume Ask = volume des transactions dont l'agresseur est acheteur (il lève l'offre). |
| 4.4.06 | Delta. | ✅ Fait | 4 | Preuves : `src/fluxes/orderflow/bars.py`, `test_orderflow.py::test_bars_delta_cvd_footprint_and_poc`, `test_orderflow.py::test_missing_aggressor_is_never_estimated`<br>Essai réel : 2026-12-04, votre PC : rejeu par « fluxes orderflow rejouer » de l'enregistrement réel ESZ6 (9 h 57 à 10 h 07 New York, séance américaine, 1,48 million de lignes) : côté agresseur fourni sur 100 % du volume ; aucune transaction écartée ni tardive ; aucun message perdu ni hors séquence ; aucune ligne rejetée ; 2026-12-04, votre PC : essai en direct par « fluxes orderflow suivre » sur ESZ6 (12 h 00 à 12 h 15 New York, séance américaine) : 16 barres d'une minute, les 14 complètes toutes de qualité OK ; côté agresseur fourni sur 100 % du volume ; aucun message perdu ni hors séquence ; aucune ligne rejetée<br>Note : Delta = volume Ask - volume Bid, par barre. |
| 4.4.07 | Cumulative Delta. | ✅ Fait | 4 | Preuves : `src/fluxes/orderflow/bars.py`, `src/fluxes/orderflow/engine.py`, `test_orderflow.py::test_bars_delta_cvd_footprint_and_poc`, `test_orderflow.py::test_trading_day_resets_the_cvd_and_the_daily_closure_is_not_a_silence`, `test_orderflow.py::test_grace_period_and_late_trades`<br>Essai réel : 2026-12-04, votre PC : rejeu par « fluxes orderflow rejouer » de l'enregistrement réel ESZ6 (9 h 57 à 10 h 07 New York, séance américaine, 1,48 million de lignes) : côté agresseur fourni sur 100 % du volume ; aucune transaction écartée ni tardive ; aucun message perdu ni hors séquence ; aucune ligne rejetée ; 2026-12-04, votre PC : essai en direct par « fluxes orderflow suivre » sur ESZ6 (12 h 00 à 12 h 15 New York, séance américaine) : 16 barres d'une minute, les 14 complètes toutes de qualité OK ; côté agresseur fourni sur 100 % du volume ; aucun message perdu ni hors séquence ; aucune ligne rejetée<br>Note : Somme des deltas des barres closes de la journée de négociation CME (remise à zéro à 17 h, heure de Chicago) ; une transaction arrivée après la clôture de sa barre est comptée à part, hors CVD. |
| 4.4.08 | Imbalances. | ⬜ À faire | 4 | **Dépend de :** rithmic |
| 4.4.09 | Intensité des transactions. | 🟡 Partiel | 4 | Preuves : `src/fluxes/orderflow/bars.py`, `test_orderflow.py::test_bars_delta_cvd_footprint_and_poc`<br>Essai réel : 2026-12-04, votre PC : rejeu par « fluxes orderflow rejouer » de l'enregistrement réel ESZ6 (9 h 57 à 10 h 07 New York, séance américaine, 1,48 million de lignes) : côté agresseur fourni sur 100 % du volume ; aucune transaction écartée ni tardive ; aucun message perdu ni hors séquence ; aucune ligne rejetée ; 2026-12-04, votre PC : essai en direct par « fluxes orderflow suivre » sur ESZ6 (12 h 00 à 12 h 15 New York, séance américaine) : 16 barres d'une minute, les 14 complètes toutes de qualité OK ; côté agresseur fourni sur 100 % du volume ; aucun message perdu ni hors séquence ; aucune ligne rejetée<br>**Reste :** accélérations (événements horodatés, section F)<br>**Dépend de :** rithmic<br>Note : Mesure actuelle : nombre de transactions par barre et maximum par seconde (heure source). |
| 4.4.10 | Concentration des volumes. | 🟡 Partiel | 4 | Preuves : `src/fluxes/orderflow/bars.py`, `test_orderflow.py::test_bars_delta_cvd_footprint_and_poc`<br>Essai réel : 2026-12-04, votre PC : rejeu par « fluxes orderflow rejouer » de l'enregistrement réel ESZ6 (9 h 57 à 10 h 07 New York, séance américaine, 1,48 million de lignes) : côté agresseur fourni sur 100 % du volume ; aucune transaction écartée ni tardive ; aucun message perdu ni hors séquence ; aucune ligne rejetée ; 2026-12-04, votre PC : essai en direct par « fluxes orderflow suivre » sur ESZ6 (12 h 00 à 12 h 15 New York, séance américaine) : 16 barres d'une minute, les 14 complètes toutes de qualité OK ; côté agresseur fourni sur 100 % du volume ; aucun message perdu ni hors séquence ; aucune ligne rejetée<br>**Reste :** zones de concentration sur plusieurs barres<br>**Dépend de :** rithmic<br>Note : Mesure actuelle : volume par prix dans chaque barre et prix du volume maximal (POC). |

#### 4.4B — Analyse DOM

| ID | Exigence du cahier | État | Phase | Preuves, reste à faire |
|---|---|---|---:|---|
| 4.4B.01 | Profondeur jusqu'à dix niveaux Bid/Ask si disponible. | ✅ Fait | 4 | Preuves : `src/fluxes/orderflow/book.py`, `test_orderflow.py::test_book_increments_are_read_best_first`, `test_orderflow.py::test_snapshot_rewrites_only_the_window_it_covers`, `test_orderflow.py::test_rebuilt_book_is_checked_against_quantower_snapshots`, `test_orderflow.py::test_order_by_order_book_is_never_rebuilt_by_price`, `test_orderflow.py::test_sequence_gap_degrades_the_bar_and_unsyncs_the_book`, `test_orderflow.py::test_a_level_entering_the_snapshot_window_unseen_is_a_difference_at_its_edge`, `test_orderflow.py::test_book_knows_which_prices_it_has_received`, `test_orderflow.py::test_a_difference_at_a_known_price_is_told_apart_from_one_never_received`<br>Essai réel : 2026-12-04, rejeu de l'enregistrement réel ESZ6 (séance américaine) : carnet reconstruit à partir des incréments identique aux instantanés MBP-10 de Quantower dans 2 320 comparaisons sur 2 320 ; comportement par prix (MBP) confirmé ; 2026-12-04, essai en direct ESZ6 (séance américaine) : carnet reconstruit identique aux instantanés MBP-10 de Quantower dans 3 350 comparaisons sur 3 351 ; le seul écart, au 10e niveau ask (bord de la fenêtre de 10 niveaux : un prix affiché par Quantower absent du carnet reconstruit), réaligné par cet instantané ; 2026-12-04, suivi enregistré ESZ6 (13 h 32 à 14 h 32 New York) : carnet reconstruit identique aux instantanés MBP-10 de Quantower dans 12 747 comparaisons sur 12 748 ; le seul écart, au 10e niveau bid (le carnet reconstruit n'y avait aucun prix), réaligné par cet instantané ; le rejeu en donne désormais l'heure et la nature (prix jamais reçu ou prix connu) ; 2026-12-04, rejeu de l'heure enregistrée : le seul écart (10e niveau bid), 0,6 s après la synchronisation initiale, était à un prix que le carnet reconstruit n'avait jamais reçu (limite de la reconstruction au démarrage, pas une perte) : aucun écart à un prix connu en 12 748 comparaisons<br>Note : Carnet reconstruit par prix à partir des incréments, comparé puis réaligné à chaque instantané MBP-10 de Quantower ; déclaré inutilisable, avec sa raison, après une perte, une déconnexion ou un comportement ordre par ordre. Jamais plus de niveaux que le carnet n'en contient. |
| 4.4B.02 | Liquidité totale affichée côté Bid. | ✅ Fait | 4 | Preuves : `src/fluxes/orderflow/bars.py`, `src/fluxes/orderflow/render.py`, `test_orderflow.py::test_bars_delta_cvd_footprint_and_poc`<br>Essai réel : 2026-12-04, rejeu de l'enregistrement réel ESZ6 (séance américaine) : carnet reconstruit à partir des incréments identique aux instantanés MBP-10 de Quantower dans 2 320 comparaisons sur 2 320 ; comportement par prix (MBP) confirmé ; 2026-12-04, essai en direct ESZ6 (séance américaine) : carnet reconstruit identique aux instantanés MBP-10 de Quantower dans 3 350 comparaisons sur 3 351 ; le seul écart, au 10e niveau ask (bord de la fenêtre de 10 niveaux : un prix affiché par Quantower absent du carnet reconstruit), réaligné par cet instantané<br>Note : Somme des quantités affichées des k meilleurs niveaux en fin de barre (k annoncé, 10 au plus). Liquidité affichée, jamais garantie. |
| 4.4B.03 | Liquidité totale affichée côté Ask. | ✅ Fait | 4 | Preuves : `src/fluxes/orderflow/bars.py`, `src/fluxes/orderflow/render.py`, `test_orderflow.py::test_bars_delta_cvd_footprint_and_poc`<br>Essai réel : 2026-12-04, rejeu de l'enregistrement réel ESZ6 (séance américaine) : carnet reconstruit à partir des incréments identique aux instantanés MBP-10 de Quantower dans 2 320 comparaisons sur 2 320 ; comportement par prix (MBP) confirmé ; 2026-12-04, essai en direct ESZ6 (séance américaine) : carnet reconstruit identique aux instantanés MBP-10 de Quantower dans 3 350 comparaisons sur 3 351 ; le seul écart, au 10e niveau ask (bord de la fenêtre de 10 niveaux : un prix affiché par Quantower absent du carnet reconstruit), réaligné par cet instantané<br>Note : Somme des quantités affichées des k meilleurs niveaux en fin de barre (k annoncé, 10 au plus). Liquidité affichée, jamais garantie. |
| 4.4B.04 | Déséquilibre de profondeur. | ✅ Fait | 4 | Preuves : `src/fluxes/orderflow/bars.py`, `test_orderflow.py::test_bars_delta_cvd_footprint_and_poc`<br>Essai réel : 2026-12-04, rejeu de l'enregistrement réel ESZ6 (séance américaine) : carnet reconstruit à partir des incréments identique aux instantanés MBP-10 de Quantower dans 2 320 comparaisons sur 2 320 ; comportement par prix (MBP) confirmé ; 2026-12-04, essai en direct ESZ6 (séance américaine) : carnet reconstruit identique aux instantanés MBP-10 de Quantower dans 3 350 comparaisons sur 3 351 ; le seul écart, au 10e niveau ask (bord de la fenêtre de 10 niveaux : un prix affiché par Quantower absent du carnet reconstruit), réaligné par cet instantané<br>Note : (liquidité bid - liquidité ask) / (bid + ask) sur le même nombre k de niveaux des deux côtés : en fin de barre et en moyenne des instantanés de la barre. |
| 4.4B.05 | Changements de liquidité. | ✅ Fait | 4 | Preuves : `src/fluxes/orderflow/bars.py`, `src/fluxes/orderflow/engine.py`, `test_orderflow.py::test_rebuilt_book_is_checked_against_quantower_snapshots`<br>Essai réel : 2026-12-04, rejeu de l'enregistrement réel ESZ6 (séance américaine) : carnet reconstruit à partir des incréments identique aux instantanés MBP-10 de Quantower dans 2 320 comparaisons sur 2 320 ; comportement par prix (MBP) confirmé ; 2026-12-04, essai en direct ESZ6 (séance américaine) : carnet reconstruit identique aux instantanés MBP-10 de Quantower dans 3 350 comparaisons sur 3 351 ; le seul écart, au 10e niveau ask (bord de la fenêtre de 10 niveaux : un prix affiché par Quantower absent du carnet reconstruit), réaligné par cet instantané<br>Note : Liquidité ajoutée et retirée par côté et par barre, d'après les incréments, tant que le carnet est synchronisé. Un retrait mêle annulations et exécutions : les incréments ne permettent pas de les distinguer. |
| 4.4B.06 | Concentration par niveau de prix. | ⬜ À faire | 4 | **Dépend de :** rithmic |
| 4.4B.07 | Pulling et Stacking. | ⬜ À faire | 4 | **Dépend de :** rithmic |
| 4.4B.08 | Reconstitution de liquidité. | ⬜ À faire | 4 | **Dépend de :** rithmic |
| 4.4B.09 | Évolution du spread. | ✅ Fait | 4 | Preuves : `src/fluxes/orderflow/bars.py`, `test_orderflow.py::test_bars_delta_cvd_footprint_and_poc`<br>Essai réel : 2026-12-04, rejeu de l'enregistrement réel ESZ6 (séance américaine) : carnet reconstruit à partir des incréments identique aux instantanés MBP-10 de Quantower dans 2 320 comparaisons sur 2 320 ; comportement par prix (MBP) confirmé ; 2026-12-04, essai en direct ESZ6 (séance américaine) : carnet reconstruit identique aux instantanés MBP-10 de Quantower dans 3 350 comparaisons sur 3 351 ; le seul écart, au 10e niveau ask (bord de la fenêtre de 10 niveaux : un prix affiché par Quantower absent du carnet reconstruit), réaligné par cet instantané<br>Note : Écart moyen des instantanés de la barre et écart en fin de barre, en ticks. |
| 4.4B.10 | Pression du carnet. | ⬜ À faire | 4 | **Dépend de :** rithmic |
| 4.4B.11 | Instabilité de liquidité. | ⬜ À faire | 4 | **Dépend de :** rithmic |

#### 4.4C — Détection d'absorption

| ID | Exigence du cahier | État | Phase | Preuves, reste à faire |
|---|---|---|---:|---|
| 4.4C.01 | Volume exécuté élevé à un prix. | ⬜ À faire | 4 | **Dépend de :** rithmic |
| 4.4C.02 | Progression limitée du prix malgré les transactions agressives. | ⬜ À faire | 4 | **Dépend de :** rithmic |
| 4.4C.03 | Répétition des exécutions dans une zone. | ⬜ À faire | 4 | **Dépend de :** rithmic |
| 4.4C.04 | Reconstitution éventuelle de la liquidité affichée. | ⬜ À faire | 4 | **Dépend de :** rithmic |
| 4.4C.05 | Échec de continuation. | ⬜ À faire | 4 | **Dépend de :** rithmic |
| 4.4C.06 | Distinguer les indices d'absorption des faits directement observés. | ⬜ À faire | 4 | **Dépend de :** rithmic<br>Note : Le contrat de preuve distingue déjà fait observé et inférence (champ observed_fact). |

#### 4.4D — Détection de mouvements de liquidité

| ID | Exigence du cahier | État | Phase | Preuves, reste à faire |
|---|---|---|---:|---|
| 4.4D.01 | Mouvements agressifs à travers des niveaux. | ⬜ À faire | 4 | **Dépend de :** rithmic |
| 4.4D.02 | Épuisement de liquidité affichée. | ⬜ À faire | 4 | **Dépend de :** rithmic |
| 4.4D.03 | Changements rapides du carnet. | ⬜ À faire | 4 | **Dépend de :** rithmic |
| 4.4D.04 | Breakouts suivis d'un rejet. | ⬜ À faire | 4 | **Dépend de :** rithmic |
| 4.4D.05 | Échecs de continuation. | ⬜ À faire | 4 | **Dépend de :** rithmic |
| 4.4D.06 | Configurations potentielles de sweep. | ⬜ À faire | 4 | **Dépend de :** rithmic |
| 4.4D.07 | Ne jamais prétendre connaître les ordres stop cachés. | ⬜ À faire | 4 | **Dépend de :** rithmic |

#### 4.4E — Analyse de type Footprint

| ID | Exigence du cahier | État | Phase | Preuves, reste à faire |
|---|---|---|---:|---|
| 4.4E.01 | Volume par niveau de prix. | ✅ Fait | 4 | Preuves : `src/fluxes/orderflow/bars.py`, `src/fluxes/orderflow/render.py`, `test_orderflow.py::test_bars_delta_cvd_footprint_and_poc`, `test_orderflow.py::test_cli_replay_prints_bars_and_writes_the_footprint`<br>Essai réel : 2026-12-04, votre PC : rejeu par « fluxes orderflow rejouer » de l'enregistrement réel ESZ6 (9 h 57 à 10 h 07 New York, séance américaine, 1,48 million de lignes) : côté agresseur fourni sur 100 % du volume ; aucune transaction écartée ni tardive ; aucun message perdu ni hors séquence ; aucune ligne rejetée ; 2026-12-04, votre PC : essai en direct par « fluxes orderflow suivre » sur ESZ6 (12 h 00 à 12 h 15 New York, séance américaine) : 16 barres d'une minute, les 14 complètes toutes de qualité OK ; côté agresseur fourni sur 100 % du volume ; aucun message perdu ni hors séquence ; aucune ligne rejetée |
| 4.4E.02 | Volume Bid/Ask par niveau. | ✅ Fait | 4 | Preuves : `src/fluxes/orderflow/bars.py`, `src/fluxes/orderflow/render.py`, `test_orderflow.py::test_bars_delta_cvd_footprint_and_poc`, `test_orderflow.py::test_cli_replay_prints_bars_and_writes_the_footprint`<br>Essai réel : 2026-12-04, votre PC : rejeu par « fluxes orderflow rejouer » de l'enregistrement réel ESZ6 (9 h 57 à 10 h 07 New York, séance américaine, 1,48 million de lignes) : côté agresseur fourni sur 100 % du volume ; aucune transaction écartée ni tardive ; aucun message perdu ni hors séquence ; aucune ligne rejetée ; 2026-12-04, votre PC : essai en direct par « fluxes orderflow suivre » sur ESZ6 (12 h 00 à 12 h 15 New York, séance américaine) : 16 barres d'une minute, les 14 complètes toutes de qualité OK ; côté agresseur fourni sur 100 % du volume ; aucun message perdu ni hors séquence ; aucune ligne rejetée |
| 4.4E.03 | Delta par niveau. | ✅ Fait | 4 | Preuves : `src/fluxes/orderflow/bars.py`, `src/fluxes/orderflow/render.py`, `test_orderflow.py::test_bars_delta_cvd_footprint_and_poc`, `test_orderflow.py::test_cli_replay_prints_bars_and_writes_the_footprint`<br>Essai réel : 2026-12-04, votre PC : rejeu par « fluxes orderflow rejouer » de l'enregistrement réel ESZ6 (9 h 57 à 10 h 07 New York, séance américaine, 1,48 million de lignes) : côté agresseur fourni sur 100 % du volume ; aucune transaction écartée ni tardive ; aucun message perdu ni hors séquence ; aucune ligne rejetée ; 2026-12-04, votre PC : essai en direct par « fluxes orderflow suivre » sur ESZ6 (12 h 00 à 12 h 15 New York, séance américaine) : 16 barres d'une minute, les 14 complètes toutes de qualité OK ; côté agresseur fourni sur 100 % du volume ; aucun message perdu ni hors séquence ; aucune ligne rejetée |
| 4.4E.04 | Imbalances. | ⬜ À faire | 4 | **Dépend de :** rithmic |
| 4.4E.05 | Imbalances empilés. | ⬜ À faire | 4 | **Dépend de :** rithmic |
| 4.4E.06 | Zones de volume élevé. | ⬜ À faire | 4 | **Dépend de :** rithmic |
| 4.4E.07 | Zones de faible volume. | ⬜ À faire | 4 | **Dépend de :** rithmic |
| 4.4E.08 | Configurations potentielles d'enchères inachevées, avec méthodologie documentée. | ⬜ À faire | 4 | **Dépend de :** rithmic |

#### 4.4F — Événements Order Flow

| ID | Exigence du cahier | État | Phase | Preuves, reste à faire |
|---|---|---|---:|---|
| 4.4F.01 | Accélérations d'achats agressifs. | ⬜ À faire | 4 | **Dépend de :** rithmic |
| 4.4F.02 | Accélérations de ventes agressives. | ⬜ À faire | 4 | **Dépend de :** rithmic |
| 4.4F.03 | Absorption potentielle. | ⬜ À faire | 4 | **Dépend de :** rithmic |
| 4.4F.04 | Retrait de liquidité. | ⬜ À faire | 4 | **Dépend de :** rithmic |
| 4.4F.05 | Reconstitution de liquidité. | ⬜ À faire | 4 | **Dépend de :** rithmic |
| 4.4F.06 | Changements de déséquilibre du carnet. | ⬜ À faire | 4 | **Dépend de :** rithmic |
| 4.4F.07 | Échec de continuation du prix. | ⬜ À faire | 4 | **Dépend de :** rithmic |
| 4.4F.08 | Divergences Delta/prix significatives. | ⬜ À faire | 4 | **Dépend de :** rithmic |
| 4.4F.09 | Chaque événement doit conserver ses données brutes justificatives. | 🟡 Partiel |  | Preuves : `src/fluxes/contracts/evidence.py`, `src/fluxes/contracts/market_data.py`, `test_federgex_ingestion.py::test_capture_classifies_and_archives`<br>**Reste :** événements order flow (phase 4)<br>**Dépend de :** rithmic<br>Note : Chaque événement et chaque preuve portent déjà une référence vers la donnée brute archivée. |

#### 4.5 — Moteur Market Structure

| ID | Exigence du cahier | État | Phase | Preuves, reste à faire |
|---|---|---|---:|---|
| 4.5.01 | Ouverture de séance. | ⬜ À faire | 4 | **Dépend de :** rithmic<br>Note : Horaires de séance déjà décrits dans config/sessions.yaml (à vérifier sur la page officielle CME). |
| 4.5.02 | Plus haut et plus bas de séance. | ⬜ À faire | 4 | **Dépend de :** rithmic |
| 4.5.03 | Plus haut et plus bas de la veille. | ⬜ À faire | 4 | **Dépend de :** rithmic |
| 4.5.04 | Plus haut et plus bas overnight. | ⬜ À faire | 4 | **Dépend de :** rithmic |
| 4.5.05 | Opening Range. | ⬜ À faire | 4 | **Dépend de :** rithmic |
| 4.5.06 | VWAP. | ⬜ À faire | 4 | **Dépend de :** rithmic |
| 4.5.07 | Écarts à la VWAP. | ⬜ À faire | 4 | **Dépend de :** rithmic |
| 4.5.08 | Sommets et creux. | ⬜ À faire | 4 | **Dépend de :** rithmic |
| 4.5.09 | Higher Highs et Lower Lows. | ⬜ À faire | 4 | **Dépend de :** rithmic |
| 4.5.10 | Break of Structure. | ⬜ À faire | 4 | **Dépend de :** rithmic |
| 4.5.11 | Market Structure Shift. | ⬜ À faire | 4 | **Dépend de :** rithmic |
| 4.5.12 | Breakouts. | ⬜ À faire | 4 | **Dépend de :** rithmic |
| 4.5.13 | Faux breakouts. | ⬜ À faire | 4 | **Dépend de :** rithmic |
| 4.5.14 | Consolidations. | ⬜ À faire | 4 | **Dépend de :** rithmic |
| 4.5.15 | Expansion de range. | ⬜ À faire | 4 | **Dépend de :** rithmic |
| 4.5.16 | Régimes directionnels et rotationnels. | ⬜ À faire | 4 | **Dépend de :** rithmic |
| 4.5.17 | Toutes les règles de calcul doivent être documentées. | ⬜ À faire | 4 |  |

#### 4.6 — Moteur Volatility & Market Regime

| ID | Exigence du cahier | État | Phase | Preuves, reste à faire |
|---|---|---|---:|---|
| 4.6.01 | Régimes de faible volatilité. | ⬜ À faire | 4 | **Dépend de :** rithmic |
| 4.6.02 | Régimes de forte volatilité. | ⬜ À faire | 4 | **Dépend de :** rithmic |
| 4.6.03 | Marché en range. | ⬜ À faire | 4 | **Dépend de :** rithmic |
| 4.6.04 | Expansion directionnelle. | ⬜ À faire | 4 | **Dépend de :** rithmic |
| 4.6.05 | Contraction de volatilité. | ⬜ À faire | 4 | **Dépend de :** rithmic |
| 4.6.06 | Expansion de volatilité. | ⬜ À faire | 4 | **Dépend de :** rithmic |
| 4.6.07 | Volumes inhabituels. | ⬜ À faire | 4 | **Dépend de :** rithmic |
| 4.6.08 | Comportements propres aux différentes sessions. | ⬜ À faire | 4 | **Dépend de :** rithmic |
| 4.6.09 | Utiliser des caractéristiques mesurables. | ⬜ À faire | 4 | **Dépend de :** rithmic |
| 4.6.10 | Ne pas supposer qu'une configuration fonctionne de la même façon dans tous les régimes. | ⬜ À faire | 6 | **Dépend de :** historique |

#### 4.7 — Moteur Cross-Market Mapping

| ID | Exigence du cahier | État | Phase | Preuves, reste à faire |
|---|---|---|---:|---|
| 4.7.01 | Construire un modèle de relation SPX/SPY ↔ ES/MES. | ⬜ À faire | 4 | **Dépend de :** rithmic |
| 4.7.02 | Synchronisation des horodatages. | 🟡 Partiel |  | Preuves : `src/fluxes/core/time.py`, `test_core_time.py::test_epoch_to_ns_is_exact`, `test_core_time.py::test_zone_conversion_follows_dst`, `test_data_quality.py::test_clock_skew_statuses`<br>**Reste :** aligner FederGEX et le flux futures sur une même horloge (phase 4) ; resynchroniser l'horloge du PC (retard d'au moins 0,22 s mesuré le 2026-12-04)<br>**Dépend de :** rithmic |
| 4.7.03 | Relation entre les prix. | ⬜ À faire | 4 | **Dépend de :** rithmic |
| 4.7.04 | Surveillance du basis ES/SPX. | ⬜ À faire | 4 | **Dépend de :** rithmic |
| 4.7.05 | Relation SPY/SPX. | ⬜ À faire | 4 | Note : Réalisable avec les seules données FederGEX. |
| 4.7.06 | Prise en compte des sessions. | 🟡 Partiel |  | Preuves : `config/sessions.yaml`, `test_core_time.py::test_zone_conversion_follows_dst`<br>**Reste :** vérifier les horaires sur la page officielle CME et définir le calendrier des jours fériés |
| 4.7.07 | Métadonnées propres à chaque instrument. | ✅ Fait |  | Preuves : `config/instruments.yaml`, `src/fluxes/core/instruments.py`, `test_core_instruments.py::test_project_instrument_file_is_consistent`, `test_core_instruments.py::test_index_requires_price_decimals`, `test_core_instruments.py::test_dollar_value` |
| 4.7.08 | Correspondance des prix. | ⬜ À faire | 4 | **Dépend de :** rithmic |
| 4.7.09 | Évolution du basis. | ⬜ À faire | 4 | **Dépend de :** rithmic |
| 4.7.10 | Contrôle de qualité. | ⬜ À faire | 4 | **Dépend de :** rithmic |
| 4.7.11 | Ne jamais copier directement un strike SPX comme niveau de prix ES ou MES. | 🟡 Partiel |  | Preuves : `test_core_instruments.py::test_index_has_no_tick_grid`<br>**Reste :** modèle de correspondance avec mesure d'incertitude (phase 4)<br>**Dépend de :** rithmic<br>Note : Un prix d'indice ne peut pas être converti en ticks ES sans correspondance explicite. |
| 4.7.12 | Si l'incertitude de correspondance devient trop élevée, rejeter les scénarios qui en dépendent. | ⬜ À faire | 5 | **Dépend de :** rithmic |

### 5. Moteur multi-horizons

#### 5 — Moteur multi-horizons

| ID | Exigence du cahier | État | Phase | Preuves, reste à faire |
|---|---|---|---:|---|
| 5.01 | FLUXES ne doit pas être conçu exclusivement pour le scalping. | 🟡 Partiel |  | Preuves : `src/fluxes/core/enums.py`, `config/costs.yaml`, `test_contracts.py::test_candidate_invariants`<br>**Reste :** modèles de recherche par horizon (phases 5 et 6)<br>Note : Les trois horizons (SCALP, INTRADAY, DAY) existent dans les contrats ; un seul modèle de coûts pour les trois. |
| 5.02 | Le moteur doit rechercher et évaluer les opportunités sur plusieurs horizons de détention, sans décider à l'avance lequel est supérieur. | ⬜ À faire | 6 | **Dépend de :** historique |
| 5.03 | Trois familles doivent être étudiées. | ⬜ À faire | 6 | **Dépend de :** historique |

#### 5.1 — Horizon A — Scalping

| ID | Exigence du cahier | État | Phase | Preuves, reste à faire |
|---|---|---|---:|---|
| 5.1.01 | Étudier les configurations de très court terme, de quelques secondes à quelques minutes. | ⬜ À faire | 6 | **Dépend de :** rithmic, historique |
| 5.1.02 | MBP-10. | ⬜ À faire | 5 | **Dépend de :** rithmic |
| 5.1.03 | Time & Sales. | ⬜ À faire | 5 | **Dépend de :** rithmic |
| 5.1.04 | Delta et CVD. | ⬜ À faire | 5 | **Dépend de :** rithmic |
| 5.1.05 | Imbalances. | ⬜ À faire | 5 | **Dépend de :** rithmic |
| 5.1.06 | Absorption potentielle. | ⬜ À faire | 5 | **Dépend de :** rithmic |
| 5.1.07 | Pulling/Stacking. | ⬜ À faire | 5 | **Dépend de :** rithmic |
| 5.1.08 | Liquidité. | ⬜ À faire | 5 | **Dépend de :** rithmic |
| 5.1.09 | Réactions immédiates aux niveaux. | ⬜ À faire | 5 | **Dépend de :** rithmic |
| 5.1.10 | Microstructure et vitesse d'exécution. | ⬜ À faire | 5 | **Dépend de :** rithmic |
| 5.1.11 | Évaluer les coûts de transaction et le slippage avec une exigence particulière, car ils peuvent fortement réduire l'avantage d'une stratégie de scalping. | 🟡 Partiel |  | Preuves : `config/costs.yaml`, `src/fluxes/contracts/scenario.py`, `test_contracts.py::test_costs_are_non_negative`<br>**Reste :** confirmer les commissions relevées (config/costs.yaml) sur un relevé de votre compte et calibrer le glissement en mode ombre<br>**Dépend de :** commissions |

#### 5.2 — Horizon B — Intraday court et moyen

| ID | Exigence du cahier | État | Phase | Preuves, reste à faire |
|---|---|---|---:|---|
| 5.2.01 | Étudier les configurations pouvant durer plusieurs minutes à plusieurs heures. | ⬜ À faire | 6 | **Dépend de :** rithmic, historique |
| 5.2.02 | Order Flow. | ⬜ À faire | 5 | **Dépend de :** rithmic |
| 5.2.03 | Structure de marché. | ⬜ À faire | 5 | **Dépend de :** rithmic |
| 5.2.04 | VWAP. | ⬜ À faire | 5 | **Dépend de :** rithmic |
| 5.2.05 | Zones de liquidité. | ⬜ À faire | 5 | **Dépend de :** rithmic |
| 5.2.06 | Contextes Gamma. | ⬜ À faire | 5 | **Dépend de :** rithmic |
| 5.2.07 | Réactions aux niveaux options. | ⬜ À faire | 5 | **Dépend de :** rithmic |
| 5.2.08 | Volatilité. | ⬜ À faire | 5 | **Dépend de :** rithmic |
| 5.2.09 | Breakouts confirmés. | ⬜ À faire | 5 | **Dépend de :** rithmic |
| 5.2.10 | Retests. | ⬜ À faire | 5 | **Dépend de :** rithmic |
| 5.2.11 | Continuations. | ⬜ À faire | 5 | **Dépend de :** rithmic |
| 5.2.12 | Retournements. | ⬜ À faire | 5 | **Dépend de :** rithmic |
| 5.2.13 | Confluences multi-couches. | ⬜ À faire | 5 | **Dépend de :** rithmic |
| 5.2.14 | Le moteur doit pouvoir identifier une opportunité dont l'entrée repose sur un déclencheur précis, mais dont le potentiel nécessite davantage de temps pour se développer. | ⬜ À faire | 5 | **Dépend de :** rithmic |

#### 5.3 — Horizon C — Day Trading

| ID | Exigence du cahier | État | Phase | Preuves, reste à faire |
|---|---|---|---:|---|
| 5.3.01 | Étudier les positions pouvant être conservées pendant une grande partie de la séance américaine. | ⬜ À faire | 6 | **Dépend de :** rithmic, historique |
| 5.3.02 | Contexte options global. | ⬜ À faire | 5 | Note : Réalisable avec FederGEX seul. |
| 5.3.03 | Régime de volatilité. | ⬜ À faire | 5 | **Dépend de :** rithmic |
| 5.3.04 | Structure de la séance. | ⬜ À faire | 5 | **Dépend de :** rithmic |
| 5.3.05 | Niveaux importants. | ⬜ À faire | 5 | **Dépend de :** rithmic |
| 5.3.06 | Direction et qualité de la tendance. | ⬜ À faire | 5 | **Dépend de :** rithmic |
| 5.3.07 | Développement du volume. | ⬜ À faire | 5 | **Dépend de :** rithmic |
| 5.3.08 | VWAP et écarts. | ⬜ À faire | 5 | **Dépend de :** rithmic |
| 5.3.09 | Comportement des flux agressifs. | ⬜ À faire | 5 | **Dépend de :** rithmic |
| 5.3.10 | Zones d'acceptation et de rejet. | ⬜ À faire | 5 | **Dépend de :** rithmic |
| 5.3.11 | Expansion directionnelle. | ⬜ À faire | 5 | **Dépend de :** rithmic |
| 5.3.12 | Relations entre options et futures. | ⬜ À faire | 5 | **Dépend de :** rithmic |
| 5.3.13 | Le moteur doit pouvoir distinguer une configuration de continuation intraday d'un simple mouvement de quelques minutes. | ⬜ À faire | 5 | **Dépend de :** rithmic |
| 5.3.14 | Les positions overnight ne font pas partie de la mission initiale. | ✅ Fait |  | Preuves : `config/risk/apex_50k.yaml`<br>Contrôle : aucun module ne traite de position overnight ; la politique de risque prévoit une heure de sortie (session.flat_by) |

#### 5.4 — Comparaison quantitative des horizons

| ID | Exigence du cahier | État | Phase | Preuves, reste à faire |
|---|---|---|---:|---|
| 5.4.01 | Ne jamais supposer que le scalping est la meilleure approche. | ⬜ À faire | 6 | Note : Aucun horizon n'est privilégié dans le code. |
| 5.4.02 | Construire des modèles de recherche indépendants pour chaque horizon. | ⬜ À faire | 6 | **Dépend de :** historique |
| 5.4.03 | Espérance mathématique nette. | ⬜ À faire | 6 | **Dépend de :** historique |
| 5.4.04 | Profit factor. | ⬜ À faire | 6 | **Dépend de :** historique |
| 5.4.05 | Taux de réussite. | ⬜ À faire | 6 | **Dépend de :** historique |
| 5.4.06 | Gains et pertes moyens. | ⬜ À faire | 6 | **Dépend de :** historique |
| 5.4.07 | Drawdown. | ⬜ À faire | 6 | **Dépend de :** historique |
| 5.4.08 | MAE. | ⬜ À faire | 6 | **Dépend de :** historique |
| 5.4.09 | MFE. | ⬜ À faire | 6 | **Dépend de :** historique |
| 5.4.10 | Durée moyenne des positions. | ⬜ À faire | 6 | **Dépend de :** historique |
| 5.4.11 | Nombre d'opportunités. | ⬜ À faire | 6 | **Dépend de :** historique |
| 5.4.12 | Frais et slippage. | ⬜ À faire | 6 | **Dépend de :** historique, commissions |
| 5.4.13 | Stabilité des résultats. | ⬜ À faire | 6 | **Dépend de :** historique |
| 5.4.14 | Performance par régime. | ⬜ À faire | 6 | **Dépend de :** historique |
| 5.4.15 | Performance par session. | ⬜ À faire | 6 | **Dépend de :** historique |
| 5.4.16 | Robustesse hors échantillon. | ⬜ À faire | 6 | **Dépend de :** historique |
| 5.4.17 | Les résultats doivent être comparés sur des bases cohérentes et avec des coûts réalistes. | 🟡 Partiel |  | Preuves : `config/costs.yaml`, `test_contracts.py::test_costs_are_non_negative`<br>**Reste :** moteur de validation (phase 6) ; commissions relevées à confirmer sur un relevé<br>**Dépend de :** commissions |
| 5.4.18 | Ne pas comparer directement des résultats calculés avec des hypothèses de frais ou d'exécution différentes. | 🟡 Partiel |  | Preuves : `src/fluxes/contracts/scenario.py`, `test_contracts.py::test_costs_are_non_negative`<br>**Reste :** le moteur de validation refusera de comparer des résultats issus de modèles de coûts différents (phase 6)<br>Note : Chaque hypothèse de coûts porte l'identifiant de son modèle (cost_model_id). |

#### 5.5 — Sélection de l'horizon adapté

| ID | Exigence du cahier | État | Phase | Preuves, reste à faire |
|---|---|---|---:|---|
| 5.5.01 | Pour chaque configuration, FLUXES doit déterminer quel horizon est le plus pertinent parmi ceux qui ont été testés et validés. | ⬜ À faire | 6 | **Dépend de :** historique |
| 5.5.02 | Un événement Order Flow très rapide peut soutenir un scénario de scalping. | ⬜ À faire | 6 | **Dépend de :** rithmic, historique<br>Note : Hypothèse de recherche à valider statistiquement. |
| 5.5.03 | Une réaction à un niveau Gamma accompagnée d'une acceptation de prix peut soutenir une configuration intraday. | ⬜ À faire | 6 | **Dépend de :** rithmic, historique<br>Note : Hypothèse de recherche à valider statistiquement. |
| 5.5.04 | Un contexte options cohérent, une structure directionnelle et une expansion de volatilité peuvent soutenir un scénario de day trading. | ⬜ À faire | 6 | **Dépend de :** rithmic, historique<br>Note : Hypothèse de recherche à valider statistiquement. |
| 5.5.05 | Ce ne sont que des hypothèses de recherche : elles doivent être validées statistiquement. | ⬜ À faire | 6 | **Dépend de :** historique |
| 5.5.06 | Si aucune approche ne possède d'avantage démontré, le moteur doit afficher NO TRADE ou RESEARCH ONLY. | 🟡 Partiel |  | Preuves : `src/fluxes/core/enums.py`, `test_contracts.py::test_unvalidated_idea_is_research_only`, `test_contracts.py::test_candidate_invariants`<br>**Reste :** moteur de sélection d'horizon (phases 5 et 6) |
| 5.5.07 | Si le scalping possède le meilleur avantage net, le moteur peut le privilégier. | ⬜ À faire | 6 | **Dépend de :** historique |
| 5.5.08 | Si le day trading présente une meilleure espérance ajustée du risque, il doit pouvoir le privilégier. | ⬜ À faire | 6 | **Dépend de :** historique |
| 5.5.09 | Si les résultats dépendent du régime de marché, l'horizon recommandé doit changer selon ce régime. | ⬜ À faire | 6 | **Dépend de :** historique |
| 5.5.10 | Ne jamais choisir un horizon uniquement sur la base d'un petit échantillon. | ⬜ À faire | 6 | **Dépend de :** historique |

### 6. Intelligence multi-couches et contradictions

#### 6 — Moteur d'intelligence multi-couches

| ID | Exigence du cahier | État | Phase | Preuves, reste à faire |
|---|---|---|---:|---|
| 6.01 | 1. Options Intelligence. | ⬜ À faire | 5 | Note : Couche déjà nommée dans les contrats de preuve (AnalysisLayer). |
| 6.02 | 2. Gamma Dynamics. | ⬜ À faire | 5 | Note : Couche déjà nommée dans les contrats de preuve (AnalysisLayer). |
| 6.03 | 3. Greeks Intelligence. | ⬜ À faire | 5 | Note : Couche déjà nommée dans les contrats de preuve (AnalysisLayer). |
| 6.04 | 4. Futures Order Flow. | ⬜ À faire | 5 | **Dépend de :** rithmic<br>Note : Couche déjà nommée dans les contrats de preuve (AnalysisLayer). |
| 6.05 | 5. Comportement du DOM. | ⬜ À faire | 5 | **Dépend de :** rithmic<br>Note : Couche déjà nommée dans les contrats de preuve (AnalysisLayer). |
| 6.06 | 6. Market Structure. | ⬜ À faire | 5 | **Dépend de :** rithmic<br>Note : Couche déjà nommée dans les contrats de preuve (AnalysisLayer). |
| 6.07 | 7. Volatility Regime. | ⬜ À faire | 5 | **Dépend de :** rithmic<br>Note : Couche déjà nommée dans les contrats de preuve (AnalysisLayer). |
| 6.08 | 8. Cross-Market Mapping. | ⬜ À faire | 5 | **Dépend de :** rithmic<br>Note : Couche déjà nommée dans les contrats de preuve (AnalysisLayer). |
| 6.09 | 9. Horizon de trading. | ⬜ À faire | 5 | Note : Horizon déjà présent dans le contrat de scénario. |
| 6.10 | Construire d'abord des hypothèses indépendantes, puis combiner leurs preuves. | ⬜ À faire | 5 |  |

#### 6-A — Configuration A — Gamma Zone Reversal

| ID | Exigence du cahier | État | Phase | Preuves, reste à faire |
|---|---|---|---:|---|
| 6-A.01 | Étudier si les réactions du prix autour des niveaux options présentent statistiquement des caractéristiques de retournement. | ⬜ À faire | 6 | **Dépend de :** rithmic, historique |
| 6-A.02 | Exiger des preuves de prix et une confirmation futures adaptée à l'horizon. | ⬜ À faire | 6 | **Dépend de :** rithmic, historique |

#### 6-B — Configuration B — Gamma Context Breakout

| ID | Exigence du cahier | État | Phase | Preuves, reste à faire |
|---|---|---|---:|---|
| 6-B.01 | Étudier si le contexte options, combiné au flux futures et à l'acceptation du prix, améliore la détection des breakouts. | ⬜ À faire | 6 | **Dépend de :** rithmic, historique |

#### 6-C — Configuration C — Gamma Regime Expansion

| ID | Exigence du cahier | État | Phase | Preuves, reste à faire |
|---|---|---|---:|---|
| 6-C.01 | Étudier si les expositions options et la volatilité aident à identifier les périodes d'expansion directionnelle. | ⬜ À faire | 6 | **Dépend de :** rithmic, historique |

#### 6-D — Configuration D — Order Flow Only

| ID | Exigence du cahier | État | Phase | Preuves, reste à faire |
|---|---|---|---:|---|
| 6-D.01 | Construire un modèle indépendant sans FederGEX. | ⬜ À faire | 6 | **Dépend de :** rithmic, historique |
| 6-D.02 | Il constitue le groupe de contrôle. | ⬜ À faire | 6 | **Dépend de :** rithmic, historique |

#### 6-E — Configuration E — Structure + Order Flow

| ID | Exigence du cahier | État | Phase | Preuves, reste à faire |
|---|---|---|---:|---|
| 6-E.01 | Mesurer l'apport de la structure et de l'Order Flow sans données options. | ⬜ À faire | 6 | **Dépend de :** rithmic, historique |

#### 6-F — Configuration F — FLUXES complet

| ID | Exigence du cahier | État | Phase | Preuves, reste à faire |
|---|---|---|---:|---|
| 6-F.01 | Combiner les options validées, l'Order Flow, la structure et la volatilité. | ⬜ À faire | 6 | **Dépend de :** rithmic, historique |
| 6-F.02 | Chaque famille doit être évaluée sur les différents horizons lorsque les données et la fréquence des observations le permettent. | ⬜ À faire | 6 | **Dépend de :** rithmic, historique |
| 6-F.03 | Ne jamais supposer que le modèle complet est automatiquement supérieur. | ⬜ À faire | 6 | **Dépend de :** rithmic, historique<br>Note : Mesuré par les études d'ablation (chapitre 10). |

#### 6-contradictions — Détection des contradictions

| ID | Exigence du cahier | État | Phase | Preuves, reste à faire |
|---|---|---|---:|---|
| 6-contradictions.01 | Développer un moteur spécifique de contradictions. | ⬜ À faire | 5 | Note : Paquet src/fluxes/contradictions créé ; moteur à construire. |
| 6-contradictions.02 | Contexte Gamma positif mais forte expansion directionnelle. | ⬜ À faire | 5 | **Dépend de :** rithmic |
| 6-contradictions.03 | CVD positif mais échec de progression du prix. | ⬜ À faire | 5 | **Dépend de :** rithmic |
| 6-contradictions.04 | Absorption apparente mais poursuite du mouvement agressif. | ⬜ À faire | 5 | **Dépend de :** rithmic |
| 6-contradictions.05 | Contexte options haussier mais Order Flow vendeur. | ⬜ À faire | 5 | **Dépend de :** rithmic |
| 6-contradictions.06 | Déséquilibre DOM important sans réaction du prix. | ⬜ À faire | 5 | **Dépend de :** rithmic |
| 6-contradictions.07 | Snapshot options périmé alors que le futures est en direct. | ⬜ À faire | 5 | **Dépend de :** rithmic<br>Note : La fraîcheur de chaque flux est déjà évaluée séparément (chapitre 8). |
| 6-contradictions.08 | SUPPORTING | 🟡 Partiel |  | Preuves : `src/fluxes/core/enums.py`, `test_contracts.py::test_contradictory_and_insufficient`<br>**Reste :** classement par le moteur de contradictions (phase 5) |
| 6-contradictions.09 | CONTRADICTING | 🟡 Partiel |  | Preuves : `src/fluxes/core/enums.py`, `test_contracts.py::test_contradictory_and_insufficient`<br>**Reste :** classement par le moteur de contradictions (phase 5) |
| 6-contradictions.10 | NEUTRAL | 🟡 Partiel |  | Preuves : `src/fluxes/core/enums.py`, `test_contracts.py::test_contradictory_and_insufficient`<br>**Reste :** classement par le moteur de contradictions (phase 5) |
| 6-contradictions.11 | INSUFFICIENT | 🟡 Partiel |  | Preuves : `src/fluxes/core/enums.py`, `test_contracts.py::test_contradictory_and_insufficient`<br>**Reste :** classement par le moteur de contradictions (phase 5) |
| 6-contradictions.12 | INVALID | 🟡 Partiel |  | Preuves : `src/fluxes/core/enums.py`, `test_contracts.py::test_contradictory_and_insufficient`<br>**Reste :** classement par le moteur de contradictions (phase 5) |
| 6-contradictions.13 | Expliquer systématiquement la raison. | 🟡 Partiel |  | Preuves : `src/fluxes/contracts/evidence.py`, `test_contracts.py::test_directional_evidence_needs_usable_metrics`<br>**Reste :** moteur de contradictions (phase 5)<br>Note : Le contrat refuse toute preuve sans raison. |

### 7. Moteur directionnel et justification des scénarios

#### 7 — Sorties du moteur directionnel

| ID | Exigence du cahier | État | Phase | Preuves, reste à faire |
|---|---|---|---:|---|
| 7.01 | LONG CANDIDATE | 🟡 Partiel | 5 | Preuves : `src/fluxes/core/enums.py`, `src/fluxes/contracts/scenario.py`, `test_contracts.py::test_valid_candidate`, `test_contracts.py::test_contradictory_and_insufficient`, `test_contracts.py::test_risk_rejection_overrides_candidates`<br>**Reste :** moteur directionnel qui produit ces sorties (phase 5) |
| 7.02 | SHORT CANDIDATE | 🟡 Partiel | 5 | Preuves : `src/fluxes/core/enums.py`, `src/fluxes/contracts/scenario.py`, `test_contracts.py::test_valid_candidate`, `test_contracts.py::test_contradictory_and_insufficient`, `test_contracts.py::test_risk_rejection_overrides_candidates`<br>**Reste :** moteur directionnel qui produit ces sorties (phase 5) |
| 7.03 | WATCH | 🟡 Partiel | 5 | Preuves : `src/fluxes/core/enums.py`, `src/fluxes/contracts/scenario.py`, `test_contracts.py::test_valid_candidate`, `test_contracts.py::test_contradictory_and_insufficient`, `test_contracts.py::test_risk_rejection_overrides_candidates`<br>**Reste :** moteur directionnel qui produit ces sorties (phase 5) |
| 7.04 | WAIT | 🟡 Partiel | 5 | Preuves : `src/fluxes/core/enums.py`, `src/fluxes/contracts/scenario.py`, `test_contracts.py::test_valid_candidate`, `test_contracts.py::test_contradictory_and_insufficient`, `test_contracts.py::test_risk_rejection_overrides_candidates`<br>**Reste :** moteur directionnel qui produit ces sorties (phase 5) |
| 7.05 | CONTRADICTORY | 🟡 Partiel | 5 | Preuves : `src/fluxes/core/enums.py`, `src/fluxes/contracts/scenario.py`, `test_contracts.py::test_valid_candidate`, `test_contracts.py::test_contradictory_and_insufficient`, `test_contracts.py::test_risk_rejection_overrides_candidates`<br>**Reste :** moteur directionnel qui produit ces sorties (phase 5) |
| 7.06 | INSUFFICIENT DATA | 🟡 Partiel | 5 | Preuves : `src/fluxes/core/enums.py`, `src/fluxes/contracts/scenario.py`, `test_contracts.py::test_valid_candidate`, `test_contracts.py::test_contradictory_and_insufficient`, `test_contracts.py::test_risk_rejection_overrides_candidates`<br>**Reste :** moteur directionnel qui produit ces sorties (phase 5) |
| 7.07 | NO TRADE | 🟡 Partiel | 5 | Preuves : `src/fluxes/core/enums.py`, `src/fluxes/contracts/scenario.py`, `test_contracts.py::test_valid_candidate`, `test_contracts.py::test_contradictory_and_insufficient`, `test_contracts.py::test_risk_rejection_overrides_candidates`<br>**Reste :** moteur directionnel qui produit ces sorties (phase 5) |

#### 7-contenu — Contenu obligatoire d'un scénario

| ID | Exigence du cahier | État | Phase | Preuves, reste à faire |
|---|---|---|---:|---|
| 7-contenu.01 | Identifiant unique. | ✅ Fait | 5 | Preuves : `src/fluxes/contracts/scenario.py`, `test_contracts.py::test_valid_candidate`, `test_contracts.py::test_candidate_invariants`<br>Note : Champ du contrat de scénario (testé) ; le moteur qui remplit les scénarios reste à construire (phase 5). |
| 7-contenu.02 | Horodatage. | ✅ Fait | 5 | Preuves : `src/fluxes/contracts/scenario.py`, `test_contracts.py::test_valid_candidate`, `test_contracts.py::test_candidate_invariants`<br>Note : Champ du contrat de scénario (testé) ; le moteur qui remplit les scénarios reste à construire (phase 5). |
| 7-contenu.03 | Instrument. | ✅ Fait | 5 | Preuves : `src/fluxes/contracts/scenario.py`, `test_contracts.py::test_valid_candidate`, `test_contracts.py::test_candidate_invariants`<br>Note : Champ du contrat de scénario (testé) ; le moteur qui remplit les scénarios reste à construire (phase 5). |
| 7-contenu.04 | Direction. | ✅ Fait | 5 | Preuves : `src/fluxes/contracts/scenario.py`, `test_contracts.py::test_valid_candidate`, `test_contracts.py::test_candidate_invariants`<br>Note : Champ du contrat de scénario (testé) ; le moteur qui remplit les scénarios reste à construire (phase 5). |
| 7-contenu.05 | Régime de marché. | 🟡 Partiel | 5 | Preuves : `src/fluxes/contracts/scenario.py`<br>**Reste :** rendre le régime obligatoire pour les candidats dès que le moteur de régime existera (phase 4)<br>Note : Champ présent mais facultatif aujourd'hui. |
| 7-contenu.06 | Horizon de trading envisagé. | ✅ Fait | 5 | Preuves : `src/fluxes/contracts/scenario.py`, `test_contracts.py::test_valid_candidate`, `test_contracts.py::test_candidate_invariants`<br>Note : Champ du contrat de scénario (testé) ; le moteur qui remplit les scénarios reste à construire (phase 5). |
| 7-contenu.07 | Éléments options. | 🟡 Partiel | 5 | Preuves : `src/fluxes/contracts/evidence.py`, `test_contracts.py::test_directional_evidence_needs_usable_metrics`<br>**Reste :** imposer une entrée par couche, même INSUFFICIENT, dans le moteur de scénarios (phase 5)<br>Note : Le contrat accepte des preuves classées par couche d'analyse. |
| 7-contenu.08 | Éléments Order Flow. | 🟡 Partiel | 5 | Preuves : `src/fluxes/contracts/evidence.py`, `test_contracts.py::test_directional_evidence_needs_usable_metrics`<br>**Reste :** imposer une entrée par couche, même INSUFFICIENT, dans le moteur de scénarios (phase 5)<br>Note : Le contrat accepte des preuves classées par couche d'analyse. |
| 7-contenu.09 | Éléments Market Structure. | 🟡 Partiel | 5 | Preuves : `src/fluxes/contracts/evidence.py`, `test_contracts.py::test_directional_evidence_needs_usable_metrics`<br>**Reste :** imposer une entrée par couche, même INSUFFICIENT, dans le moteur de scénarios (phase 5)<br>Note : Le contrat accepte des preuves classées par couche d'analyse. |
| 7-contenu.10 | Éléments volatilité. | 🟡 Partiel | 5 | Preuves : `src/fluxes/contracts/evidence.py`, `test_contracts.py::test_directional_evidence_needs_usable_metrics`<br>**Reste :** imposer une entrée par couche, même INSUFFICIENT, dans le moteur de scénarios (phase 5)<br>Note : Le contrat accepte des preuves classées par couche d'analyse. |
| 7-contenu.11 | Éléments favorables. | ✅ Fait | 5 | Preuves : `test_contracts.py::test_contradictory_and_insufficient`, `test_contracts.py::test_candidate_invariants`<br>Note : Champ du contrat de scénario (testé) ; le moteur qui remplit les scénarios reste à construire (phase 5). |
| 7-contenu.12 | Éléments contradictoires. | ✅ Fait | 5 | Preuves : `test_contracts.py::test_contradictory_and_insufficient`, `test_contracts.py::test_candidate_invariants`<br>Note : Champ du contrat de scénario (testé) ; le moteur qui remplit les scénarios reste à construire (phase 5). |
| 7-contenu.13 | Fraîcheur des données. | 🟡 Partiel | 5 | Preuves : `src/fluxes/contracts/quality.py`, `test_contracts.py::test_candidate_invariants`, `test_contracts.py::test_quality_non_ok_needs_reason`<br>**Reste :** rendre l'âge chiffré de chaque flux (age_ns) obligatoire dans l'évaluation jointe à un candidat (phase 5)<br>Note : Un candidat doit joindre l'état de chaque flux utilisé et un flux périmé (STALE) le bloque ; l'âge chiffré est encore facultatif. |
| 7-contenu.14 | État de qualité des données. | ✅ Fait | 5 | Preuves : `src/fluxes/contracts/quality.py`, `test_contracts.py::test_candidate_invariants`, `test_contracts.py::test_quality_non_ok_needs_reason`<br>Note : Champ du contrat de scénario (testé) ; le moteur qui remplit les scénarios reste à construire (phase 5). |
| 7-contenu.15 | Déclencheur précis. | ✅ Fait | 5 | Preuves : `test_contracts.py::test_valid_candidate`, `test_contracts.py::test_plan_geometry`<br>Note : Champ du contrat de scénario (testé) ; le moteur qui remplit les scénarios reste à construire (phase 5). |
| 7-contenu.16 | Condition d'invalidation. | ✅ Fait | 5 | Preuves : `test_contracts.py::test_valid_candidate`, `test_contracts.py::test_plan_geometry`<br>Note : Champ du contrat de scénario (testé) ; le moteur qui remplit les scénarios reste à construire (phase 5). |
| 7-contenu.17 | Méthode d'entrée. | ✅ Fait | 5 | Preuves : `test_contracts.py::test_valid_candidate`, `test_contracts.py::test_plan_geometry`<br>Note : Champ du contrat de scénario (testé) ; le moteur qui remplit les scénarios reste à construire (phase 5). |
| 7-contenu.18 | Méthode de stop. | ✅ Fait | 5 | Preuves : `test_contracts.py::test_valid_candidate`, `test_contracts.py::test_plan_geometry`<br>Note : Champ du contrat de scénario (testé) ; le moteur qui remplit les scénarios reste à construire (phase 5). |
| 7-contenu.19 | Méthode d'objectif. | ✅ Fait | 5 | Preuves : `test_contracts.py::test_valid_candidate`, `test_contracts.py::test_plan_geometry`<br>Note : Champ du contrat de scénario (testé) ; le moteur qui remplit les scénarios reste à construire (phase 5). |
| 7-contenu.20 | Rapport rendement/risque estimé. | 🟡 Partiel | 5 | Preuves : `src/fluxes/contracts/scenario.py`, `test_contracts.py::test_plan_geometry`<br>**Reste :** calculer le rapport après commissions et slippage dans le moteur de scénarios (phase 5)<br>**Dépend de :** commissions<br>Note : Le plan impose un stop, une entrée et un objectif cohérents ; risque et rendement bruts en ticks sont calculés (risk_ticks, reward_ticks), pas encore le rapport net de coûts. |
| 7-contenu.21 | Hypothèses de commissions. | ✅ Fait | 5 | Preuves : `test_contracts.py::test_costs_are_non_negative`, `test_contracts.py::test_candidate_invariants`<br>Note : Champ du contrat de scénario (testé) ; le moteur qui remplit les scénarios reste à construire (phase 5). |
| 7-contenu.22 | Hypothèses de slippage. | ✅ Fait | 5 | Preuves : `test_contracts.py::test_costs_are_non_negative`, `test_contracts.py::test_candidate_invariants`<br>Note : Champ du contrat de scénario (testé) ; le moteur qui remplit les scénarios reste à construire (phase 5). |
| 7-contenu.23 | Classification de confiance. | ✅ Fait | 5 | Preuves : `test_contracts.py::test_unvalidated_idea_is_research_only`, `test_contracts.py::test_candidate_invariants`<br>Note : Statut de validation (DRAFT jusqu'à VALIDATED), jamais un score pondéré ; le moteur reste à construire (phase 5). |
| 7-contenu.24 | Justification de l'acceptation ou du rejet. | ✅ Fait | 5 | Preuves : `src/fluxes/contracts/scenario.py`, `test_contracts.py::test_valid_candidate`, `test_contracts.py::test_candidate_invariants`<br>Note : Champ du contrat de scénario (testé) ; le moteur qui remplit les scénarios reste à construire (phase 5). |
| 7-contenu.25 | Ne jamais créer un score de confiance à partir de pondérations arbitraires. | 🟡 Partiel | 5 | Preuves : `src/fluxes/core/enums.py`, `test_contracts.py::test_unvalidated_idea_is_research_only`<br>**Reste :** à respecter dans le moteur de scénarios (phase 5)<br>Note : La confiance est un statut de validation, pas un score. |
| 7-contenu.26 | Tout score statistique doit être documenté, calibré et testé sur des données indépendantes. | ⬜ À faire | 6 | **Dépend de :** historique |
| 7-contenu.27 | La simple concordance de plusieurs indicateurs ne constitue pas une validation. | 🟡 Partiel |  | Preuves : `test_contracts.py::test_candidate_invariants`<br>**Reste :** moteur de validation (phase 6)<br>Note : Un candidat exige une configuration VALIDATED et une référence de validation. |

### 8. Qualité et synchronisation des données

#### 8 — Moteur de qualité et synchronisation

| ID | Exigence du cahier | État | Phase | Preuves, reste à faire |
|---|---|---|---:|---|
| 8.01 | Ce moteur doit pouvoir désactiver toute analyse qui dépend de données invalides. | 🟡 Partiel | 2 | Preuves : `src/fluxes/data_quality/gate.py`, `test_data_quality.py::test_gate_fails_closed_on_missing_feed`, `test_data_quality.py::test_gate_blocks_unusable_status`, `test_data_quality.py::test_gate_without_dependencies_is_closed`<br>**Reste :** brancher chaque moteur sur le contrôle de qualité (phases 4 et 5) |
| 8.02 | Horodatages source. | 🟡 Partiel | 2 | Preuves : `test_data_quality.py::test_source_age_not_hidden_by_recent_receipt`, `test_data_quality.py::test_missing_source_timestamp_cannot_be_called_fresh`<br>**Reste :** surveillance continue du flux futures Quantower dans le moteur order flow (phase 4), mesurée à ce jour par les recettes du 2026-12-04 ; FederGEX : surveillé en direct depuis le 2026-12-04 |
| 8.03 | Horodatages de réception. | 🟡 Partiel | 2 | Preuves : `test_data_quality.py::test_receipt_reference_detects_silent_feed`, `test_federgex_ingestion.py::test_capture_classifies_and_archives`<br>**Reste :** surveillance continue du flux futures Quantower dans le moteur order flow (phase 4), mesurée à ce jour par les recettes du 2026-12-04 ; FederGEX : surveillé en direct depuis le 2026-12-04 |
| 8.04 | Horodatages de traitement. | 🟡 Partiel | 2 | Preuves : `src/fluxes/core/metrics.py`, `test_core_metrics_canonical_ids.py::test_metric_invariants`<br>**Reste :** surveillance continue du flux futures Quantower dans le moteur order flow (phase 4), mesurée à ce jour par les recettes du 2026-12-04 ; FederGEX : surveillé en direct depuis le 2026-12-04 |
| 8.05 | Ancienneté des snapshots. | 🟡 Partiel | 2 | Preuves : `test_data_quality.py::test_fresh_stale_and_boundary`, `test_federgex_normalization.py::test_stale_whatever_the_status_says`<br>**Reste :** surveillance continue du flux futures Quantower dans le moteur order flow (phase 4), mesurée à ce jour par les recettes du 2026-12-04 ; FederGEX : surveillé en direct depuis le 2026-12-04 |
| 8.06 | Décalage des horloges. | ✅ Fait | 2 | Preuves : `test_data_quality.py::test_clock_skew_statuses`, `test_data_quality.py::test_clock_skew_needs_samples`, `test_orderflow.py::test_rolling_minimum_follows_its_window`, `test_orderflow.py::test_clock_lag_is_reported_and_excess_delay_degrades_the_bar`<br>Essai réel : 2026-12-04 : recette MESZ6 de nuit, écart heure du PC - heure source médian de -220 ms ; recette ESZ6 en séance, médiane -283 ms et minimum -320 ms : l'horloge du PC retarde d'au moins 0,32 s et dérive ; 2026-12-04, rejeu ESZ6 : écart minimal heure du PC - heure source de -319 ms mesuré en continu sur toutes les transactions et signalé (seuil 250 ms) ; 2026-12-04, essai en direct ESZ6 : écart minimal heure du PC - heure source de -50 ms, sous le seuil de 250 ms (-319 ms le matin) ; 2026-12-04, suivi enregistré ESZ6 (13 h 32 à 14 h 32 New York) : écart minimal heure du PC - heure source de -87 ms, sous le seuil de 250 ms<br>Note : Le moteur suit le plus petit écart heure de la passerelle - heure source sur 5 minutes : négatif, il prouve que l'horloge du PC retarde. Le retard au-delà de ce minimum (le décalage s'y annule) dégrade la barre au-delà de 500 ms. Resynchroniser l'heure de Windows avant chaque séance. |
| 8.07 | Champs manquants. | 🟡 Partiel | 2 | Preuves : `test_federgex_ingestion.py::test_discovery_inventory_and_matching`, `test_contracts.py::test_unavailable_metrics_are_listed`<br>**Reste :** surveillance continue du flux futures Quantower dans le moteur order flow (phase 4), mesurée à ce jour par les recettes du 2026-12-04 ; FederGEX : surveillé en direct depuis le 2026-12-04 |
| 8.08 | Événements manquants. | ✅ Fait | 2 | Preuves : `test_data_quality.py::test_missing_count_matches_holes`, `test_orderflow.py::test_sequence_gap_degrades_the_bar_and_unsyncs_the_book`, `test_orderflow.py::test_lost_messages_between_two_links_are_counted`<br>Essai réel : 2026-12-04, votre PC : rejeu par « fluxes orderflow rejouer » de l'enregistrement réel ESZ6 (9 h 57 à 10 h 07 New York, séance américaine, 1,48 million de lignes) : côté agresseur fourni sur 100 % du volume ; aucune transaction écartée ni tardive ; aucun message perdu ni hors séquence ; aucune ligne rejetée ; 2026-12-04, votre PC : essai en direct par « fluxes orderflow suivre » sur ESZ6 (12 h 00 à 12 h 15 New York, séance américaine) : 16 barres d'une minute, les 14 complètes toutes de qualité OK ; côté agresseur fourni sur 100 % du volume ; aucun message perdu ni hors séquence ; aucune ligne rejetée ; 2026-12-04, votre PC : suivi en direct enregistré par « fluxes orderflow suivre » sur ESZ6 (13 h 32 à 14 h 32 New York, séance américaine, 2,41 millions de lignes) : 61 barres d'une minute, dont 59 complètes ; 37 de qualité OK, les 22 autres dégradées par des transactions reçues plus de 500 ms après la livraison la plus rapide ; aucun message perdu ; aucune ligne rejetée |
| 8.09 | Doublons. | ✅ Fait | 2 | Preuves : `test_data_quality.py::test_sequence_events`, `test_federgex_ingestion.py::test_capture_classifies_and_archives`, `test_orderflow.py::test_sequence_gap_degrades_the_bar_and_unsyncs_the_book`<br>Essai réel : 2026-12-04, votre PC : rejeu par « fluxes orderflow rejouer » de l'enregistrement réel ESZ6 (9 h 57 à 10 h 07 New York, séance américaine, 1,48 million de lignes) : côté agresseur fourni sur 100 % du volume ; aucune transaction écartée ni tardive ; aucun message perdu ni hors séquence ; aucune ligne rejetée ; 2026-12-04, votre PC : essai en direct par « fluxes orderflow suivre » sur ESZ6 (12 h 00 à 12 h 15 New York, séance américaine) : 16 barres d'une minute, les 14 complètes toutes de qualité OK ; côté agresseur fourni sur 100 % du volume ; aucun message perdu ni hors séquence ; aucune ligne rejetée |
| 8.10 | Événements désordonnés. | ✅ Fait | 2 | Preuves : `test_data_quality.py::test_sequence_events`, `test_data_quality.py::test_timestamp_regression_monitor`, `test_orderflow.py::test_sequence_gap_degrades_the_bar_and_unsyncs_the_book`<br>Essai réel : 2026-12-04, votre PC : rejeu par « fluxes orderflow rejouer » de l'enregistrement réel ESZ6 (9 h 57 à 10 h 07 New York, séance américaine, 1,48 million de lignes) : côté agresseur fourni sur 100 % du volume ; aucune transaction écartée ni tardive ; aucun message perdu ni hors séquence ; aucune ligne rejetée ; 2026-12-04, votre PC : essai en direct par « fluxes orderflow suivre » sur ESZ6 (12 h 00 à 12 h 15 New York, séance américaine) : 16 barres d'une minute, les 14 complètes toutes de qualité OK ; côté agresseur fourni sur 100 % du volume ; aucun message perdu ni hors séquence ; aucune ligne rejetée |
| 8.11 | Interruptions de flux. | ✅ Fait | 2 | Preuves : `test_data_quality.py::test_receipt_reference_detects_silent_feed`, `test_orderflow.py::test_silence_thresholds_depend_on_the_session`, `test_orderflow.py::test_platform_disconnection`, `test_orderflow.py::test_trading_day_resets_the_cvd_and_the_daily_closure_is_not_a_silence`, `test_storage.py::test_rotation_never_waits_for_the_seal`, `test_orderflow.py::test_delay_episodes_are_told_apart_by_the_bridge_heartbeats`, `test_orderflow.py::test_heartbeat_windows_show_the_longest_interval_around_them`<br>Essai réel : 2026-12-04, rejeu ESZ6 : silences mesurés en continu ; le plus long, 2,95 s à 10:00:03 New York, sous le seuil de séance (5 s), venait de FLUXES lui-même (scellement de l'archive dans la boucle de réception), corrigé le même jour ; 2026-12-04, essai en direct ESZ6 : plus long silence 0,44 s (seuil de séance 5 s) ; 2026-12-04, suivi enregistré ESZ6 : plus long silence 3,70 s (fin à 14:08:07 New York, sous le seuil de séance de 5 s), pendant le plus fort épisode de retard ; le rejeu dit si les battements de la passerelle se sont interrompus en même temps ; 2026-12-04, rejeu de l'heure enregistrée : pendant le silence de 3,70 s, les battements de la passerelle sont restés réguliers : Quantower tournait, les données manquaient en amont |
| 8.12 | Changements de schéma. | ✅ Fait | 2 | Preuves : `test_federgex_ingestion.py::test_discovery_inventory_and_matching`, `config/mappings/federgex_snapshot_v1.yaml`, `test_federgex_normalization.py::test_unknown_fields_are_reported_never_dropped`, `test_federgex_normalization.py::test_schema_change_is_flagged_on_the_line`, `test_federgex_normalization.py::test_field_audit_counts_problems`<br>Essai réel : 2026-12-04 : rejeu par « fluxes federgex rejouer » des 46 réponses réelles SPX et SPY archivées le 2026-12-03 : chaque réponse confrontée à la correspondance v1, aucun champ absent, aucun champ inconnu |
| 8.13 | Valeurs numériques invalides. | 🟡 Partiel | 2 | Preuves : `test_federgex_ingestion.py::test_parse_payload_reports_anomalies`, `test_core_metrics_canonical_ids.py::test_metric_invariants`, `test_federgex_normalization.py::test_non_finite_token_is_invalid_and_reported`, `test_federgex_normalization.py::test_absent_null_and_wrong_types_are_never_filled_in`<br>**Reste :** surveillance continue du flux futures Quantower dans le moteur order flow (phase 4), mesurée à ce jour par les recettes du 2026-12-04 ; FederGEX : surveillé en direct depuis le 2026-12-04 |
| 8.14 | Unités inattendues. | 🟡 Partiel | 2 | Preuves : `test_core_metrics_canonical_ids.py::test_unknown_unit_is_not_usable`, `test_federgex_normalization.py::test_unlisted_channel_has_unknown_price_unit`<br>**Reste :** surveillance continue du flux futures Quantower dans le moteur order flow (phase 4), mesurée à ce jour par les recettes du 2026-12-04 ; FederGEX : surveillé en direct depuis le 2026-12-04 |
| 8.15 | Profondeur périmée. | 🟡 Partiel | 2 | Preuves : `test_data_quality.py::test_fresh_stale_and_boundary`, `test_contracts.py::test_book_snapshot_declares_real_depth`<br>**Reste :** surveillance continue du flux futures Quantower dans le moteur order flow (phase 4), mesurée à ce jour par les recettes du 2026-12-04 ; FederGEX : surveillé en direct depuis le 2026-12-04<br>**Dépend de :** rithmic |
| 8.16 | Snapshots options périmés. | ✅ Fait | 2 | Preuves : `config/quality.yaml`, `test_data_quality.py::test_fresh_stale_and_boundary`, `src/fluxes/normalization/federgex_monitor.py`, `test_federgex_normalization.py::test_stale_whatever_the_status_says`, `test_federgex_normalization.py::test_frozen_content_without_greeks`, `test_federgex_normalization.py::test_outside_session`<br>Essai réel : 2026-12-04 : rejeu des réponses réelles SPX et SPY du 2026-12-03 : 17 réponses nouvelles par canal pendant la séance, puis contenu figé reconnu après 16 h 00 (New York) ; avec la séance prolongée pour l'essai, verdict « périmé » par l'heure source des Greeks alors que FederGEX annonçait encore « live » ; 2026-12-04, votre PC, pendant la séance : « fluxes federgex suivre » 600 s, 120 réponses SPX et 120 SPY, toutes jugées nouvelles (FRAIS), les trois blocs Greeks dans chaque réponse, aucun champ absent ni inconnu |
| 8.17 | Définir des règles de fraîcheur distinctes pour chaque source. | ✅ Fait | 2 | Preuves : `config/quality.yaml`, `src/fluxes/data_quality/freshness.py`, `test_data_quality.py::test_fresh_stale_and_boundary`, `test_data_quality.py::test_invalid_freshness_rule` |
| 8.18 | Marquer la caractéristique comme INVALID. | 🟡 Partiel | 2 | Preuves : `test_core_metrics_canonical_ids.py::test_invalid_metric_is_quality_invalid`<br>**Reste :** appliquer dans les moteurs (phase 4) |
| 8.19 | Rejeter les scénarios dépendants. | 🟡 Partiel | 2 | Preuves : `test_contracts.py::test_candidate_invariants`, `test_data_quality.py::test_gate_blocks_unusable_status`<br>**Reste :** moteur de scénarios (phase 5) |
| 8.20 | Expliquer la raison. | ✅ Fait | 2 | Preuves : `test_contracts.py::test_quality_non_ok_needs_reason`, `test_data_quality.py::test_gate_fails_closed_on_missing_feed` |
| 8.21 | Conserver l'événement dans les journaux. | 🟡 Partiel | 2 | Preuves : `src/fluxes/storage/audit_log.py`, `test_storage.py::test_chain_append_verify_and_reopen`<br>**Reste :** journaliser chaque changement d'état de qualité (phase 2) |
| 8.22 | Ne jamais compléter silencieusement une donnée manquante. | 🟡 Partiel | 2 | Preuves : `test_core_metrics_canonical_ids.py::test_unavailable_metric_carries_reason_and_no_value`, `test_data_quality.py::test_nothing_received_is_unknown_not_ok`, `test_federgex_normalization.py::test_absent_null_and_wrong_types_are_never_filled_in`<br>**Reste :** fait pour la normalisation FederGEX ; à vérifier dans chaque moteur (phases 4 et 5) |

### 9. Historique, replay et mode ombre

#### 9 — Conservation des données

| ID | Exigence du cahier | État | Phase | Preuves, reste à faire |
|---|---|---|---:|---|
| 9.01 | Créer un système fiable de conservation des données. | 🟡 Partiel |  | Preuves : `src/fluxes/storage/raw_archive.py`, `test_storage.py::test_crash_recovery_keeps_valid_records_and_isolates_partial_tail`, `test_storage.py::test_tampering_is_detected`, `test_storage.py::test_any_retroactive_change_is_detected`<br>Essai réel : 2026-12-03 : 54 réponses réelles archivées et vérifiées<br>**Reste :** stockage des données normalisées et analytiques (phases 2 à 5) |
| 9.02 | JSON FederGEX bruts. | ✅ Fait |  | Preuves : `test_storage.py::test_roundtrip_preserves_exact_bytes`, `test_federgex_ingestion.py::test_capture_classifies_and_archives`<br>Essai réel : 54 réponses archivées le 2026-12-03 |
| 9.03 | Événements Rithmic, sous réserve des droits de stockage. | ✅ Fait |  | Preuves : `src/fluxes/ingestion/quantower/recorder.py`, `config/sources/quantower.yaml`, `test_quantower_bridge.py::test_recording_keeps_exact_bytes_and_receive_times`, `test_quantower_bridge.py::test_replay_detects_a_modified_archive`, `test_quantower_bridge.py::test_live_mode_never_records_a_non_rithmic_connection`, `src/fluxes/ingestion/quantower/orderflow_feed.py`, `test_orderflow.py::test_a_recorded_live_follow_replays_to_the_bars_shown_live`, `test_orderflow.py::test_cli_follow_records_and_its_replay_gives_the_same_bars`, `test_orderflow.py::test_cli_follow_without_recording_stores_nothing`, `test_orderflow.py::test_live_mode_never_uses_nor_records_a_link_that_is_not_rithmic`, `test_orderflow.py::test_the_replay_of_a_follow_reports_where_it_differs_from_the_live_bars`, `test_orderflow.py::test_seal_intervals_come_from_the_manifests`<br>Essai réel : 2026-12-04 (recette live) : flux enregistré sur votre PC en segment scellé, puis relu : mêmes comptes qu'à la réception en direct ; 2026-12-04, votre PC : premier suivi enregistré en direct (ESZ6, 13 h 32 à 14 h 32 New York, séance américaine) : 4 segments scellés, 42,3 Mo sur le disque pour l'heure ; son rejeu, à faire, compare ses barres à celles du direct ; 2026-12-04, votre PC : rejeu de l'heure enregistrée (« fluxes orderflow rejouer --enregistrement ») : 61 barres sur 61 identiques à celles écrites en direct<br>Note : Droits : accord officiel d'Apex pour le stockage, déclaré par vous le 2026-12-04 (config/sources/quantower.yaml). Données sur votre PC uniquement, jamais versionnées. Depuis le 2026-12-04, « fluxes orderflow suivre » enregistre aussi le flux brut (actif par défaut, --sans-enregistrement pour ne rien stocker ; liaisons Rithmic seulement en mode LIVE) ; le rejeu d'un suivi enregistré redonne les barres affichées en direct (testé sur données synthétiques ; premier enregistrement réel le 2026-12-04). Le rejeu d'un suivi compare ses barres à celles écrites en direct et donne les heures de scellement de l'archive. |
| 9.04 | Données normalisées. | ⬜ À faire | 2 |  |
| 9.05 | Métriques calculées. | ⬜ À faire | 4 |  |
| 9.06 | Événements analytiques. | ⬜ À faire | 4 |  |
| 9.07 | Scénarios proposés. | ⬜ À faire | 5 |  |
| 9.08 | Rejets. | ⬜ À faire | 5 |  |
| 9.09 | Événements de qualité. | ⬜ À faire | 2 |  |
| 9.10 | Versions des modèles. | 🟡 Partiel |  | Preuves : `test_config.py::test_config_hash_is_stable`, `test_contracts.py::test_options_snapshot_invariants`<br>**Reste :** registre des versions de modèles et de configurations (phases 5 et 6) |
| 9.11 | Utiliser une architecture de stockage adaptée aux volumes temporels. | 🟡 Partiel |  | Preuves : `src/fluxes/storage/raw_archive.py`, `test_storage.py::test_hourly_rotation_and_size_rotation`<br>**Reste :** format en colonnes (Parquet / DuckDB) pour les données normalisées (phase 2) |
| 9.12 | Séparer données brutes, données normalisées et données analytiques. | 🟡 Partiel |  | Preuves : `src/fluxes/storage/layout.py`, `docs/03_stockage_journalisation.md`<br>**Reste :** produire les données normalisées et analytiques (phases 2 à 5)<br>Note : Dossiers distincts déjà définis : raw, normalized, analytics, historical. |

#### 9-replay — Replay historique

| ID | Exigence du cahier | État | Phase | Preuves, reste à faire |
|---|---|---|---:|---|
| 9-replay.01 | Respect de l'ordre chronologique. | ⬜ À faire | 6 |  |
| 9-replay.02 | Aucun biais d'anticipation. | 🟡 Partiel |  | Preuves : `test_no_order_capability.py::test_analysis_layers_do_not_read_the_clock`, `test_data_quality.py::test_gate_refuses_future_assessment`<br>**Reste :** moteur de replay (phase 6) |
| 9-replay.03 | Aucun accès à une information future. | 🟡 Partiel |  | Preuves : `test_no_order_capability.py::test_analysis_layers_do_not_read_the_clock`, `test_data_quality.py::test_gate_refuses_future_assessment`<br>**Reste :** moteur de replay (phase 6) |
| 9-replay.04 | Gestion explicite des données manquantes. | ⬜ À faire | 6 |  |
| 9-replay.05 | Frais et slippage. | ⬜ À faire | 6 |  |
| 9-replay.06 | Prise en compte des sessions. | ⬜ À faire | 6 |  |
| 9-replay.07 | Résultats reproductibles. | 🟡 Partiel |  | Preuves : `uv.lock`, `test_core_metrics_canonical_ids.py::test_replay_run_id_is_reproducible`, `test_core_metrics_canonical_ids.py::test_canonical_hash_is_deterministic`, `test_storage.py::test_bytes_written_are_platform_independent`<br>**Reste :** moteur de replay (phase 6) |
| 9-replay.08 | Ne jamais supposer que l'historique MBP-10 existe si le fournisseur ne le fournit pas. | ⬜ À faire | 3 | **Dépend de :** rithmic<br>Note : L'interface Rithmic déclare la profondeur réellement disponible. |

#### 9-shadow — Mode ombre (Shadow Mode)

| ID | Exigence du cahier | État | Phase | Preuves, reste à faire |
|---|---|---|---:|---|
| 9-shadow.01 | Faire fonctionner FLUXES en direct sans envoyer d'ordres. | 🟡 Partiel |  | Preuves : `test_no_order_capability.py::test_no_order_function_defined_or_called`, `test_no_order_capability.py::test_order_message_names_appear_only_where_forbidden`, `test_no_order_capability.py::test_outbound_guard_denies_by_default`<br>**Reste :** mode ombre (phase 8)<br>**Dépend de :** rithmic<br>Note : La garantie « aucun ordre » est déjà vérifiée sur tout le code. |
| 9-shadow.02 | 1. Order Flow seul. | ⬜ À faire | 8 | **Dépend de :** rithmic |
| 9-shadow.03 | 2. Order Flow + Market Structure. | ⬜ À faire | 8 | **Dépend de :** rithmic |
| 9-shadow.04 | 3. FederGEX + Market Structure. | ⬜ À faire | 8 | **Dépend de :** rithmic |
| 9-shadow.05 | 4. FLUXES complet. | ⬜ À faire | 8 | **Dépend de :** rithmic |
| 9-shadow.06 | Effectuer ces comparaisons par horizon lorsque cela est possible. | ⬜ À faire | 8 | **Dépend de :** rithmic |
| 9-shadow.07 | Horodatage du scénario. | ⬜ À faire | 8 | **Dépend de :** rithmic |
| 9-shadow.08 | Horizon envisagé. | ⬜ À faire | 8 | **Dépend de :** rithmic |
| 9-shadow.09 | Déclencheur. | ⬜ À faire | 8 | **Dépend de :** rithmic |
| 9-shadow.10 | Invalidation. | ⬜ À faire | 8 | **Dépend de :** rithmic |
| 9-shadow.11 | Excursion favorable maximale. | ⬜ À faire | 8 | **Dépend de :** rithmic |
| 9-shadow.12 | Excursion adverse maximale. | ⬜ À faire | 8 | **Dépend de :** rithmic |
| 9-shadow.13 | Résultat théorique. | ⬜ À faire | 8 | **Dépend de :** rithmic |
| 9-shadow.14 | PnL théorique net. | ⬜ À faire | 8 | **Dépend de :** rithmic, commissions |
| 9-shadow.15 | Commissions. | ⬜ À faire | 8 | **Dépend de :** rithmic, commissions |
| 9-shadow.16 | Slippage. | ⬜ À faire | 8 | **Dépend de :** rithmic |
| 9-shadow.17 | Motif du rejet. | ⬜ À faire | 8 | **Dépend de :** rithmic |
| 9-shadow.18 | Apport mesurable des données options. | ⬜ À faire | 8 | **Dépend de :** rithmic |
| 9-shadow.19 | Ne jamais modifier rétroactivement un déclencheur après observation du résultat. | 🟡 Partiel |  | Preuves : `src/fluxes/storage/audit_log.py`, `test_storage.py::test_any_retroactive_change_is_detected`, `test_storage.py::test_tampering_is_detected`<br>**Reste :** enregistrer chaque déclencheur au moment du scénario, avant le résultat (phase 8) |

### 10. Validation quantitative

#### 10 — Moteur de validation quantitative

| ID | Exigence du cahier | État | Phase | Preuves, reste à faire |
|---|---|---|---:|---|
| 10.01 | Nombre d'observations valides. | ⬜ À faire | 6 | **Dépend de :** historique |
| 10.02 | Taux de réussite. | ⬜ À faire | 6 | **Dépend de :** historique |
| 10.03 | Gain moyen. | ⬜ À faire | 6 | **Dépend de :** historique |
| 10.04 | Perte moyenne. | ⬜ À faire | 6 | **Dépend de :** historique |
| 10.05 | Espérance mathématique. | ⬜ À faire | 6 | **Dépend de :** historique |
| 10.06 | Profit factor. | ⬜ À faire | 6 | **Dépend de :** historique |
| 10.07 | Drawdown maximal. | ⬜ À faire | 6 | **Dépend de :** historique |
| 10.08 | MAE. | ⬜ À faire | 6 | **Dépend de :** historique |
| 10.09 | MFE. | ⬜ À faire | 6 | **Dépend de :** historique |
| 10.10 | Sharpe lorsque pertinent. | ⬜ À faire | 6 | **Dépend de :** historique |
| 10.11 | Sortino lorsque pertinent. | ⬜ À faire | 6 | **Dépend de :** historique |
| 10.12 | Distribution des résultats. | ⬜ À faire | 6 | **Dépend de :** historique |
| 10.13 | Séries de pertes. | ⬜ À faire | 6 | **Dépend de :** historique |
| 10.14 | Résultats par session. | ⬜ À faire | 6 | **Dépend de :** historique |
| 10.15 | Résultats par régime. | ⬜ À faire | 6 | **Dépend de :** historique |
| 10.16 | Résultats par famille de configurations. | ⬜ À faire | 6 | **Dépend de :** historique |
| 10.17 | Résultats nets après coûts. | ⬜ À faire | 6 | **Dépend de :** historique, commissions |
| 10.18 | Tests in-sample. | ⬜ À faire | 6 | **Dépend de :** historique |
| 10.19 | Tests out-of-sample. | ⬜ À faire | 6 | **Dépend de :** historique |
| 10.20 | Walk-forward. | ⬜ À faire | 6 | **Dépend de :** historique |
| 10.21 | Tests de robustesse. | ⬜ À faire | 6 | **Dépend de :** historique |
| 10.22 | Sensibilité des paramètres. | ⬜ À faire | 6 | **Dépend de :** historique |
| 10.23 | Ablation studies. | ⬜ À faire | 6 | **Dépend de :** historique |
| 10.24 | Taille d'échantillon. | ⬜ À faire | 6 | **Dépend de :** historique |
| 10.25 | Intervalles de confiance lorsque pertinents. | ⬜ À faire | 6 | **Dépend de :** historique |
| 10.26 | Surapprentissage. | ⬜ À faire | 6 | **Dépend de :** historique |
| 10.27 | Tests multiples. | ⬜ À faire | 6 | **Dépend de :** historique |
| 10.28 | Biais de sélection. | ⬜ À faire | 6 | **Dépend de :** historique |
| 10.29 | Biais d'anticipation. | ⬜ À faire | 6 | **Dépend de :** historique |
| 10.30 | Data snooping. | ⬜ À faire | 6 | **Dépend de :** historique |
| 10.31 | Corrélations entre caractéristiques. | ⬜ À faire | 6 | **Dépend de :** historique |
| 10.32 | Hypothèses d'exécution irréalistes. | ⬜ À faire | 6 | **Dépend de :** historique |
| 10.33 | Une configuration ne doit jamais être déclarée rentable uniquement parce qu'elle a bien fonctionné sur les données de développement. | 🟡 Partiel |  | Preuves : `src/fluxes/core/enums.py`, `test_contracts.py::test_candidate_invariants`<br>**Reste :** moteur de validation (phase 6)<br>Note : Cycle imposé : DRAFT, IN_SAMPLE_TESTED, OUT_OF_SAMPLE_TESTED puis VALIDATED. |

### 11. Gestion du risque

#### 11 — Protections obligatoires

| ID | Exigence du cahier | État | Phase | Preuves, reste à faire |
|---|---|---|---:|---|
| 11.01 | Trailing drawdown tracker / Suit le plus haut PnL latent et le seuil de liquidation | 🟡 Partiel | 5 | Preuves : `src/fluxes/contracts/risk.py`, `src/fluxes/config/risk_policy.py`, `test_contracts.py::test_assessment_requires_all_mandatory_checks`, `test_config.py::test_apex_policy_holds_the_legacy_50k_rules_but_is_not_yet_verified`<br>**Reste :** calcul en direct par le contrôleur de risque (phase 5)<br>**Dépend de :** apex |
| 11.02 | Daily risk controller / Définit une limite de perte quotidienne interne | 🟡 Partiel | 5 | Preuves : `src/fluxes/contracts/risk.py`, `src/fluxes/config/risk_policy.py`, `test_contracts.py::test_assessment_requires_all_mandatory_checks`, `test_config.py::test_apex_policy_holds_the_legacy_50k_rules_but_is_not_yet_verified`<br>**Reste :** calcul en direct par le contrôleur de risque (phase 5)<br>**Dépend de :** apex |
| 11.03 | Max risk per trade / Limite le risque de chaque position | 🟡 Partiel | 5 | Preuves : `src/fluxes/contracts/risk.py`, `src/fluxes/config/risk_policy.py`, `test_contracts.py::test_assessment_requires_all_mandatory_checks`, `test_config.py::test_apex_policy_holds_the_legacy_50k_rules_but_is_not_yet_verified`<br>**Reste :** calcul en direct par le contrôleur de risque (phase 5)<br>**Dépend de :** apex |
| 11.04 | Contract size controller / Empêche de dépasser la taille autorisée | 🟡 Partiel | 5 | Preuves : `src/fluxes/contracts/risk.py`, `src/fluxes/config/risk_policy.py`, `test_contracts.py::test_assessment_requires_all_mandatory_checks`, `test_config.py::test_apex_policy_holds_the_legacy_50k_rules_but_is_not_yet_verified`<br>**Reste :** calcul en direct par le contrôleur de risque (phase 5)<br>**Dépend de :** apex |
| 11.05 | Session controller / Bloque les nouvelles opérations après l'heure limite | 🟡 Partiel | 5 | Preuves : `src/fluxes/contracts/risk.py`, `src/fluxes/config/risk_policy.py`, `config/sessions.yaml`, `test_contracts.py::test_assessment_requires_all_mandatory_checks`<br>**Reste :** calcul en direct par le contrôleur de risque (phase 5)<br>**Dépend de :** apex |
| 11.06 | Data integrity monitor / Rejette les données périmées ou incohérentes | 🟡 Partiel | 5 | Preuves : `src/fluxes/data_quality/gate.py`, `test_data_quality.py::test_gate_fails_closed_on_missing_feed`, `test_contracts.py::test_assessment_requires_all_mandatory_checks`<br>**Reste :** branchement au contrôleur de risque (phase 5) |
| 11.07 | Trade audit / Enregistre chaque décision et sa justification | 🟡 Partiel | 5 | Preuves : `src/fluxes/storage/audit_log.py`, `test_storage.py::test_chain_append_verify_and_reopen`, `test_storage.py::test_tampering_is_detected`<br>**Reste :** journaliser chaque décision et sa justification (phase 5) |
| 11.08 | Emergency warning / Alerte lorsque la marge de sécurité devient faible | 🟡 Partiel | 5 | Preuves : `src/fluxes/contracts/risk.py`, `src/fluxes/config/risk_policy.py`, `test_contracts.py::test_assessment_requires_all_mandatory_checks`, `test_config.py::test_apex_policy_holds_the_legacy_50k_rules_but_is_not_yet_verified`<br>**Reste :** calcul en direct par le contrôleur de risque (phase 5)<br>**Dépend de :** apex |
| 11.09 | Le contrôleur de risque doit être indépendant du moteur de détection : même si une configuration produit un signal excellent, elle ne doit jamais pouvoir contourner les limites de risque. FLUXES ne passe aucun ordre. | 🟡 Partiel | 5 | Preuves : `test_contracts.py::test_risk_rejection_overrides_candidates`, `test_contracts.py::test_verdict_precedence`, `test_no_order_capability.py::test_no_order_function_defined_or_called`<br>**Reste :** contrôleur de risque indépendant (phase 5) |

#### 11-calculs — Calculs et sorties du contrôleur de risque

| ID | Exigence du cahier | État | Phase | Preuves, reste à faire |
|---|---|---|---:|---|
| 11-calculs.01 | Invalidation suggérée. | 🟡 Partiel | 5 | Preuves : `src/fluxes/contracts/scenario.py`, `src/fluxes/contracts/risk.py`, `test_contracts.py::test_valid_candidate`<br>**Reste :** calcul par le contrôleur de risque (phase 5) et affichage (phase 7) |
| 11-calculs.02 | Méthode de stop. | 🟡 Partiel | 5 | Preuves : `src/fluxes/contracts/scenario.py`, `src/fluxes/contracts/risk.py`, `test_contracts.py::test_valid_candidate`<br>**Reste :** calcul par le contrôleur de risque (phase 5) et affichage (phase 7) |
| 11-calculs.03 | Méthode d'objectif. | 🟡 Partiel | 5 | Preuves : `src/fluxes/contracts/scenario.py`, `src/fluxes/contracts/risk.py`, `test_contracts.py::test_valid_candidate`<br>**Reste :** calcul par le contrôleur de risque (phase 5) et affichage (phase 7) |
| 11-calculs.04 | Risque en ticks. | 🟡 Partiel | 5 | Preuves : `src/fluxes/contracts/scenario.py`, `src/fluxes/contracts/risk.py`, `test_contracts.py::test_valid_candidate`<br>**Reste :** calcul par le contrôleur de risque (phase 5) et affichage (phase 7) |
| 11-calculs.05 | Risque en dollars. | 🟡 Partiel | 5 | Preuves : `src/fluxes/core/instruments.py`, `test_core_instruments.py::test_dollar_value`<br>**Reste :** calcul par le contrôleur de risque (phase 5) et affichage (phase 7) |
| 11-calculs.06 | Rapport rendement/risque. | 🟡 Partiel | 5 | Preuves : `src/fluxes/contracts/scenario.py`, `src/fluxes/contracts/risk.py`, `test_contracts.py::test_valid_candidate`<br>**Reste :** calcul par le contrôleur de risque (phase 5) et affichage (phase 7) |
| 11-calculs.07 | Commissions estimées. | 🟡 Partiel | 5 | Preuves : `config/costs.yaml`, `test_contracts.py::test_costs_are_non_negative`<br>**Reste :** calcul par le contrôleur de risque (phase 5) et affichage (phase 7)<br>**Dépend de :** commissions |
| 11-calculs.08 | Slippage estimé. | 🟡 Partiel | 5 | Preuves : `config/costs.yaml`, `test_contracts.py::test_costs_are_non_negative`<br>**Reste :** calcul par le contrôleur de risque (phase 5) et affichage (phase 7) |
| 11-calculs.09 | Risque maximal configuré. | 🟡 Partiel | 5 | Preuves : `config/risk/apex_50k.yaml`, `test_config.py::test_apex_policy_holds_the_legacy_50k_rules_but_is_not_yet_verified`<br>**Reste :** saisir votre limite de risque par position<br>**Dépend de :** apex |
| 11-calculs.10 | Limite de perte journalière configurée. | 🟡 Partiel | 5 | Preuves : `config/risk/apex_50k.yaml`, `test_config.py::test_apex_policy_holds_the_legacy_50k_rules_but_is_not_yet_verified`<br>**Reste :** saisir votre limite de perte journalière<br>**Dépend de :** apex |
| 11-calculs.11 | Nombre de pertes consécutives. | 🟡 Partiel | 5 | Preuves : `src/fluxes/contracts/risk.py`, `config/risk/apex_50k.yaml`<br>**Reste :** calcul par le contrôleur de risque (phase 5) et affichage (phase 7)<br>**Dépend de :** apex |
| 11-calculs.12 | Alertes d'exposition. | ⬜ À faire | 5 |  |
| 11-calculs.13 | Créer une politique de risque configurable pour une évaluation Apex 50K. | 🟡 Partiel | 5 | Preuves : `config/risk/apex_50k.yaml`, `src/fluxes/config/risk_policy.py`, `test_config.py::test_apex_policy_holds_the_legacy_50k_rules_but_is_not_yet_verified`, `test_config.py::test_complete_verified_policy`<br>Essai réel : Règles Apex confirmées le 2026-12-04 par le texte officiel « Règles d'évaluation héritées » et la fiche du plan 50K FULL, fournis par vous<br>**Reste :** fixer vos limites internes (perte journalière, risque par position, marge d'alerte, heure limite) : la politique ne peut être déclarée vérifiée qu'une fois complète<br>**Dépend de :** apex |
| 11-calculs.14 | Ne jamais coder définitivement les règles Apex dans le programme. | ✅ Fait | 5 | Preuves : `test_config.py::test_apex_policy_holds_the_legacy_50k_rules_but_is_not_yet_verified`, `test_config.py::test_complete_verified_policy`<br>Note : Les règles vivent uniquement dans config/risk/apex_50k.yaml ; elles restent vides tant qu'elles ne sont pas vérifiées. |
| 11-calculs.15 | Les règles du compte sélectionné doivent être configurables et vérifiées par rapport au produit exact. | ⛔ Bloqué | 5 | Preuves : `test_config.py::test_complete_verified_policy`<br>**Dépend de :** apex |
| 11-calculs.16 | RISK ACCEPTABLE | 🟡 Partiel | 5 | Preuves : `src/fluxes/core/enums.py`, `test_contracts.py::test_verdict_precedence`<br>**Reste :** contrôleur de risque (phase 5) |
| 11-calculs.17 | RISK WARNING | 🟡 Partiel | 5 | Preuves : `src/fluxes/core/enums.py`, `test_contracts.py::test_verdict_precedence`<br>**Reste :** contrôleur de risque (phase 5) |
| 11-calculs.18 | RISK REJECTED | 🟡 Partiel | 5 | Preuves : `src/fluxes/core/enums.py`, `test_contracts.py::test_verdict_precedence`<br>**Reste :** contrôleur de risque (phase 5) |
| 11-calculs.19 | Un rejet de risque doit toujours primer sur un scénario haussier ou baissier. | 🟡 Partiel | 5 | Preuves : `test_contracts.py::test_risk_rejection_overrides_candidates`<br>**Reste :** appliqué par le contrôleur de risque (phase 5) |
| 11-calculs.20 | Le risque doit être évalué en fonction de l'horizon et du temps de détention envisagés. | ⬜ À faire | 5 |  |

### 12. Configurations et recherche

#### 12 — Gestion des configurations et de la recherche

| ID | Exigence du cahier | État | Phase | Preuves, reste à faire |
|---|---|---|---:|---|
| 12.01 | Identifiant unique. | ⬜ À faire | 5 | Note : Registre des configurations à créer ; le scénario référence déjà sa configuration (configuration_id). |
| 12.02 | Version. | ⬜ À faire | 5 | Note : Registre des configurations à créer ; le scénario référence déjà sa configuration (configuration_id). |
| 12.03 | Hypothèse. | ⬜ À faire | 5 | Note : Registre des configurations à créer ; le scénario référence déjà sa configuration (configuration_id). |
| 12.04 | Entrées. | ⬜ À faire | 5 | Note : Registre des configurations à créer ; le scénario référence déjà sa configuration (configuration_id). |
| 12.05 | Paramètres. | ⬜ À faire | 5 | Note : Registre des configurations à créer ; le scénario référence déjà sa configuration (configuration_id). |
| 12.06 | Données requises. | ⬜ À faire | 5 | Note : Registre des configurations à créer ; le scénario référence déjà sa configuration (configuration_id). |
| 12.07 | Horizon. | ⬜ À faire | 5 | Note : Registre des configurations à créer ; le scénario référence déjà sa configuration (configuration_id). |
| 12.08 | Règles d'entrée. | ⬜ À faire | 5 | Note : Registre des configurations à créer ; le scénario référence déjà sa configuration (configuration_id). |
| 12.09 | Règles d'invalidation. | ⬜ À faire | 5 | Note : Registre des configurations à créer ; le scénario référence déjà sa configuration (configuration_id). |
| 12.10 | Règles de sortie. | ⬜ À faire | 5 | Note : Registre des configurations à créer ; le scénario référence déjà sa configuration (configuration_id). |
| 12.11 | Jeu de données de test. | ⬜ À faire | 5 | Note : Registre des configurations à créer ; le scénario référence déjà sa configuration (configuration_id). |
| 12.12 | Jeu de validation. | ⬜ À faire | 5 | Note : Registre des configurations à créer ; le scénario référence déjà sa configuration (configuration_id). |
| 12.13 | Résultats. | ⬜ À faire | 5 | Note : Registre des configurations à créer ; le scénario référence déjà sa configuration (configuration_id). |
| 12.14 | Limites connues. | ⬜ À faire | 5 | Note : Registre des configurations à créer ; le scénario référence déjà sa configuration (configuration_id). |
| 12.15 | Ne jamais écraser les résultats historiques lors d'une modification du modèle. | 🟡 Partiel |  | Preuves : `src/fluxes/storage/audit_log.py`, `test_storage.py::test_any_retroactive_change_is_detected`<br>**Reste :** registre des résultats de recherche en ajout seul (phase 6) |
| 12.16 | Chaque nouvelle version doit être identifiable et reproductible. | 🟡 Partiel |  | Preuves : `uv.lock`, `test_config.py::test_config_hash_is_stable`, `test_core_metrics_canonical_ids.py::test_canonical_hash_is_deterministic`<br>**Reste :** versionner chaque configuration et ses résultats (phases 5 et 6) |
| 12.17 | Aucune adaptation automatique des règles en mode réel. | ⬜ À faire | 5 | Note : Aucune adaptation automatique n'existe ; garde-fou à tester avec le registre des configurations. |

### 13. Interface du terminal

#### 13 — Interface : vue principale

| ID | Exigence du cahier | État | Phase | Preuves, reste à faire |
|---|---|---|---:|---|
| 13.01 | Construire l'interface seulement lorsque les moteurs de données et d'analyse fonctionnent correctement. | ✅ Fait |  | Preuves : `docs/08_feuille_de_route.md`<br>Contrôle : respecté à ce jour : aucune interface n'est construite avant les moteurs |
| 13.02 | Prix ES/MES en direct. | ⬜ À faire | 7 | **Dépend de :** rithmic |
| 13.03 | Session. | ⬜ À faire | 7 |  |
| 13.04 | Régime de marché. | ⬜ À faire | 7 |  |
| 13.05 | VWAP. | ⬜ À faire | 7 |  |
| 13.06 | Niveaux importants. | ⬜ À faire | 7 |  |
| 13.07 | Contexte options. | ⬜ À faire | 7 |  |
| 13.08 | Fraîcheur des données. | ⬜ À faire | 7 |  |
| 13.09 | Horizon de trading envisagé. | ⬜ À faire | 7 |  |

#### 13-options — Interface : Options Intelligence

| ID | Exigence du cahier | État | Phase | Preuves, reste à faire |
|---|---|---|---:|---|
| 13-options.01 | GEX par strike. | ⬜ À faire | 7 |  |
| 13-options.02 | Zero Gamma. | ⬜ À faire | 7 |  |
| 13-options.03 | Gamma positif/négatif majeur. | ⬜ À faire | 7 |  |
| 13-options.04 | Flow. | ⬜ À faire | 7 |  |
| 13-options.05 | Build. | ⬜ À faire | 7 |  |
| 13-options.06 | Greeks validés. | ⬜ À faire | 7 | **Dépend de :** support_federgex |
| 13-options.07 | Historique des snapshots. | ⬜ À faire | 7 |  |

#### 13-orderflow — Interface : Order Flow Intelligence

| ID | Exigence du cahier | État | Phase | Preuves, reste à faire |
|---|---|---|---:|---|
| 13-orderflow.01 | DOM MBP-10. | ⬜ À faire | 7 | **Dépend de :** rithmic |
| 13-orderflow.02 | Time & Sales. | ⬜ À faire | 7 | **Dépend de :** rithmic |
| 13-orderflow.03 | Volume Bid/Ask. | ⬜ À faire | 7 | **Dépend de :** rithmic |
| 13-orderflow.04 | Delta. | ⬜ À faire | 7 | **Dépend de :** rithmic |
| 13-orderflow.05 | CVD. | ⬜ À faire | 7 | **Dépend de :** rithmic |
| 13-orderflow.06 | Analyses Footprint. | ⬜ À faire | 7 | **Dépend de :** rithmic |
| 13-orderflow.07 | Changements de liquidité. | ⬜ À faire | 7 | **Dépend de :** rithmic |
| 13-orderflow.08 | Absorptions potentielles. | ⬜ À faire | 7 | **Dépend de :** rithmic |
| 13-orderflow.09 | Sweeps potentiels. | ⬜ À faire | 7 | **Dépend de :** rithmic |

#### 13-directional — Interface : Directional Intelligence

| ID | Exigence du cahier | État | Phase | Preuves, reste à faire |
|---|---|---|---:|---|
| 13-directional.01 | Scénario courant. | ⬜ À faire | 7 |  |
| 13-directional.02 | Éléments haussiers. | ⬜ À faire | 7 |  |
| 13-directional.03 | Éléments baissiers. | ⬜ À faire | 7 |  |
| 13-directional.04 | Contradictions. | ⬜ À faire | 7 |  |
| 13-directional.05 | Déclencheur. | ⬜ À faire | 7 |  |
| 13-directional.06 | Invalidation. | ⬜ À faire | 7 |  |
| 13-directional.07 | Risque. | ⬜ À faire | 7 |  |
| 13-directional.08 | Horizon envisagé. | ⬜ À faire | 7 |  |
| 13-directional.09 | Qualité des données. | ⬜ À faire | 7 |  |

#### 13-research — Interface : Quantitative Research

| ID | Exigence du cahier | État | Phase | Preuves, reste à faire |
|---|---|---|---:|---|
| 13-research.01 | Comparaison des configurations. | ⬜ À faire | 7 | **Dépend de :** historique |
| 13-research.02 | Comparaison des horizons. | ⬜ À faire | 7 | **Dépend de :** historique |
| 13-research.03 | Performances historiques. | ⬜ À faire | 7 | **Dépend de :** historique |
| 13-research.04 | Espérance. | ⬜ À faire | 7 | **Dépend de :** historique |
| 13-research.05 | Profit factor. | ⬜ À faire | 7 | **Dépend de :** historique |
| 13-research.06 | Drawdown. | ⬜ À faire | 7 | **Dépend de :** historique |
| 13-research.07 | MAE/MFE. | ⬜ À faire | 7 | **Dépend de :** historique |
| 13-research.08 | Résultats out-of-sample. | ⬜ À faire | 7 | **Dépend de :** historique |
| 13-research.09 | Ablation studies. | ⬜ À faire | 7 | **Dépend de :** historique |

#### 13-health — Interface : System Health

| ID | Exigence du cahier | État | Phase | Preuves, reste à faire |
|---|---|---|---:|---|
| 13-health.01 | Connexion FederGEX. | ⬜ À faire | 7 | Note : La commande « fluxes federgex probe » vérifie déjà la connexion réelle. |
| 13-health.02 | Connexion Rithmic. | ⬜ À faire | 7 | **Dépend de :** rithmic |
| 13-health.03 | Ancienneté des données. | ⬜ À faire | 7 |  |
| 13-health.04 | Événements manquants. | ⬜ À faire | 7 |  |
| 13-health.05 | Limites API. | ⬜ À faire | 7 | Note : Le budget de requêtes est déjà calculé (« fluxes federgex status »). |
| 13-health.06 | Latence de traitement. | ⬜ À faire | 7 |  |
| 13-health.07 | État du stockage. | ⬜ À faire | 7 |  |
| 13-health.08 | Erreurs et alertes. | ⬜ À faire | 7 |  |
| 13-health.09 | L'interface doit différencier visuellement les données live, replay et simulées. | 🟡 Partiel |  | Preuves : `src/fluxes/core/enums.py`, `test_storage.py::test_modes_never_mix`, `test_no_order_capability.py::test_live_and_test_data_never_share_a_mode`<br>**Reste :** affichage distinct dans l'interface (phase 7)<br>Note : Chaque donnée porte déjà son mode (LIVE, REPLAY, SIMULATED, SYNTHETIC_TEST). |

### 14. Sécurité et conformité

#### 14 — Sécurité et conformité

| ID | Exigence du cahier | État | Phase | Preuves, reste à faire |
|---|---|---|---:|---|
| 14.01 | Stocker les identifiants de façon sécurisée. | ✅ Fait | 1 | Preuves : `src/fluxes/config/secrets.py`, `test_repository_hygiene.py::test_sensitive_paths_are_ignored`, `test_config.py::test_secrets_are_never_displayed`, `test_federgex_ingestion.py::test_proxy_mode_sends_only_a_placeholder`<br>Note : Votre clé FederGEX ayant été collée dans la conversation, il est recommandé de la régénérer. |
| 14.02 | Ne jamais versionner les secrets. | ✅ Fait | 1 | Preuves : `test_repository_hygiene.py::test_no_secret_shapes_in_committable_files`, `test_repository_hygiene.py::test_critical_ignore_rules_present` |
| 14.03 | Utiliser `.env` et `.gitignore`. | ✅ Fait | 1 | Preuves : `test_repository_hygiene.py::test_critical_ignore_rules_present`, `test_repository_hygiene.py::test_sensitive_paths_are_ignored` |
| 14.04 | Créer un `.env.example` sans données sensibles. | ✅ Fait | 1 | Preuves : `test_repository_hygiene.py::test_env_example_has_no_values` |
| 14.05 | Ne jamais exposer les clés API dans les journaux. | ✅ Fait | 1 | Preuves : `test_logging_redaction.py::test_log_files_never_contain_secrets`, `test_logging_redaction.py::test_pattern_redaction`, `test_logging_redaction.py::test_registered_secret_redacted_anywhere` |
| 14.06 | Ne pas redistribuer les données FederGEX. | ✅ Fait | 1 | Preuves : `test_repository_hygiene.py::test_no_market_data_files_committable`, `test_repository_hygiene.py::test_sensitive_paths_are_ignored`<br>Note : Les données restent dans data/ et reports/, jamais versionnés. Ce dépôt GitHub est public : il est recommandé de le rendre privé. |
| 14.07 | Respecter les limites API. | ✅ Fait | 1 | Preuves : `test_federgex_ingestion.py::test_rate_limiter_global_window`, `test_federgex_ingestion.py::test_429_cooldown_blocks_other_channels`<br>Essai réel : 2026-12-03 : 54 requêtes réelles, aucune réponse 429 |
| 14.08 | Respecter les restrictions Apex et Rithmic. | ✅ Fait | 1 | Preuves : `test_no_order_capability.py::test_outbound_guard_denies_by_default`, `test_quantower_bridge_safety.py::test_no_order_position_or_account_api`, `test_quantower_bridge_safety.py::test_strategy_has_no_account_input`, `test_quantower_bridge_safety.py::test_only_loopback_networking`<br>Contrôle : aucune connexion directe à Rithmic ; données lues par l'API officielle de Quantower, en local ; aucun ordre ni accès au compte ; aucune automatisation, conformément aux règles Apex |
| 14.09 | Vérifier les droits d'intégration et de stockage des données. | ✅ Fait | 3 | Preuves : `config/sources/federgex.yaml`, `config/sources/quantower.yaml`, `docs/07_blocages_et_dependances.md`, `test_config.py::test_quantower_bridge_is_loopback_only_and_records_under_a_cited_rights_decision`<br>Contrôle : FederGEX : usage personnel selon sa documentation, sans redistribution ; flux futures : API officielle de Quantower, stockage selon l'accord officiel d'Apex déclaré par vous le 2026-12-04, inscrit avec sa date ; aucun enregistrement sans droit cité<br>Note : L'écrit d'Apex reste sur votre PC, jamais dans Git. FederGEX : aucune redistribution. |
| 14.10 | Aucune exécution automatique. | ✅ Fait | 1 | Preuves : `test_no_order_capability.py::test_no_order_function_defined_or_called`, `test_no_order_capability.py::test_order_message_names_appear_only_where_forbidden`, `test_no_order_capability.py::test_outbound_guard_denies_by_default`, `test_no_order_capability.py::test_order_messages_refused_even_if_allowlisted`, `test_no_order_capability.py::test_source_tree_is_scanned` |
| 14.11 | Aucune fonction interdite de partage de comptes ou de copie d'ordres. | ✅ Fait | 1 | Preuves : `test_no_order_capability.py::test_no_order_function_defined_or_called`, `test_no_order_capability.py::test_outbound_guard_denies_by_default`<br>Contrôle : aucun module de partage de compte ni de copie d'ordres ; aucune émission d'ordre n'est possible |

### 15. Structure du projet

#### 15 — Structure du projet

| ID | Exigence du cahier | État | Phase | Preuves, reste à faire |
|---|---|---|---:|---|
| 15.01 | `C:\FLUXES\` | ✅ Fait | 1 | Preuves : `scripts/bootstrap.ps1`<br>Essai réel : 2026-12-04 : FLUXES installé et exécuté dans C:\FLUXES\fluxes (installation et recette live) |
| 15.02 | config | ✅ Fait | 1 | Preuves : `config/fluxes.yaml`, `test_config.py::test_repository_configuration_loads` |
| 15.03 | data\raw | ✅ Fait | 1 | Preuves : `src/fluxes/storage/layout.py`, `test_storage.py::test_roundtrip_preserves_exact_bytes`<br>Essai réel : data/raw/live/FEDERGEX/<canal>/ créé par la collecte réelle du 2026-12-03 |
| 15.04 | data\normalized | 🟡 Partiel | 1 | Preuves : `src/fluxes/storage/layout.py`<br>**Reste :** les snapshots FederGEX normalisés existent en mémoire ; leur enregistrement en colonnes reste à faire (phase 2) |
| 15.05 | data\historical | 🟡 Partiel | 1 | Preuves : `src/fluxes/storage/layout.py`<br>**Reste :** imports historiques (phase 6) |
| 15.06 | logs | ✅ Fait | 1 | Preuves : `src/fluxes/observability/logging_setup.py`, `test_logging_redaction.py::test_log_files_never_contain_secrets` |
| 15.07 | reports | ✅ Fait | 1 | Preuves : `src/fluxes/cli.py`<br>Essai réel : rapports de découverte FederGEX écrits dans reports/federgex/ le 2026-12-03 |
| 15.08 | research | 🟡 Partiel | 1 | Preuves : `research/README.md`<br>**Reste :** fiches de recherche versionnées (phase 5) |
| 15.09 | tests | ✅ Fait | 1 | Preuves : `tests/conftest.py`, `test_no_order_capability.py::test_source_tree_is_scanned` |
| 15.10 | docs | ✅ Fait | 1 | Preuves : `docs/01_architecture.md`<br>Contrôle : documentation française, fichiers 01 à 09 |
| 15.11 | src\ingestion\federgex | ✅ Fait | 1 | Preuves : `src/fluxes/ingestion/federgex/client.py`, `test_federgex_ingestion.py::test_header_auth_and_url` |
| 15.12 | src\ingestion\rithmic | ✅ Fait | 1 | Preuves : `src/fluxes/ingestion/rithmic/gateway.py`, `test_no_order_capability.py::test_outbound_guard_denies_by_default`<br>Note : Interface prête ; connexion bloquée (voir 3.2). |
| 15.13 | src\data_quality | ✅ Fait | 1 | Preuves : `src/fluxes/data_quality/gate.py`, `test_data_quality.py::test_gate_opens_when_all_ok` |
| 15.14 | src\normalization | 🟡 Partiel | 1 | Preuves : `src/fluxes/normalization/__init__.py`, `src/fluxes/normalization/federgex.py`, `src/fluxes/normalization/federgex_monitor.py`, `test_federgex_normalization.py::test_spx_snapshot_is_typed_with_units_and_limitations`<br>**Reste :** normalisation FederGEX écrite et testée ; normalisation des flux futures (phase 4) |
| 15.15 | src\options | 🟡 Partiel | 1 | Preuves : `src/fluxes/options/__init__.py`<br>**Reste :** paquet créé avec son périmètre documenté ; moteur à construire (phase 4) |
| 15.16 | src\gamma | 🟡 Partiel | 1 | Preuves : `src/fluxes/gamma/__init__.py`<br>**Reste :** paquet créé avec son périmètre documenté ; moteur à construire (phase 4) |
| 15.17 | src\greeks | 🟡 Partiel | 1 | Preuves : `src/fluxes/greeks/__init__.py`<br>**Reste :** paquet créé avec son périmètre documenté ; moteur à construire (phase 4) |
| 15.18 | src\orderflow | 🟡 Partiel | 1 | Preuves : `src/fluxes/orderflow/__init__.py`<br>**Reste :** paquet créé avec son périmètre documenté ; moteur à construire (phase 4) |
| 15.19 | src\market_structure | 🟡 Partiel | 1 | Preuves : `src/fluxes/market_structure/__init__.py`<br>**Reste :** paquet créé avec son périmètre documenté ; moteur à construire (phase 4) |
| 15.20 | src\volatility | 🟡 Partiel | 1 | Preuves : `src/fluxes/volatility/__init__.py`<br>**Reste :** paquet créé avec son périmètre documenté ; moteur à construire (phase 4) |
| 15.21 | src\cross_market | 🟡 Partiel | 1 | Preuves : `src/fluxes/cross_market/__init__.py`<br>**Reste :** paquet créé avec son périmètre documenté ; moteur à construire (phase 4) |
| 15.22 | src\intelligence | 🟡 Partiel | 1 | Preuves : `src/fluxes/intelligence/__init__.py`<br>**Reste :** paquet créé avec son périmètre documenté ; moteur à construire (phase 5) |
| 15.23 | src\contradictions | 🟡 Partiel | 1 | Preuves : `src/fluxes/contradictions/__init__.py`<br>**Reste :** paquet créé avec son périmètre documenté ; moteur à construire (phase 5) |
| 15.24 | src\multi_horizon | 🟡 Partiel | 1 | Preuves : `src/fluxes/multi_horizon/__init__.py`<br>**Reste :** paquet créé avec son périmètre documenté ; moteur à construire (phase 5) |
| 15.25 | src\risk | 🟡 Partiel | 1 | Preuves : `src/fluxes/risk/__init__.py`<br>**Reste :** paquet créé avec son périmètre documenté ; moteur à construire (phase 5) |
| 15.26 | src\validation | 🟡 Partiel | 1 | Preuves : `src/fluxes/validation/__init__.py`<br>**Reste :** paquet créé avec son périmètre documenté ; moteur à construire (phase 6) |
| 15.27 | src\replay | 🟡 Partiel | 1 | Preuves : `src/fluxes/replay/__init__.py`<br>**Reste :** paquet créé avec son périmètre documenté ; moteur à construire (phase 6) |
| 15.28 | src\shadow_mode | 🟡 Partiel | 1 | Preuves : `src/fluxes/shadow_mode/__init__.py`<br>**Reste :** paquet créé avec son périmètre documenté ; moteur à construire (phase 8) |
| 15.29 | src\storage | ✅ Fait | 1 | Preuves : `src/fluxes/storage/raw_archive.py`, `test_storage.py::test_roundtrip_preserves_exact_bytes` |
| 15.30 | src\dashboard | 🟡 Partiel | 1 | Preuves : `src/fluxes/dashboard/__init__.py`<br>**Reste :** paquet créé avec son périmètre documenté ; moteur à construire (phase 7) |
| 15.31 | scripts | 🟡 Partiel | 1 | Preuves : `scripts/audit_windows.ps1`, `scripts/bootstrap.ps1`<br>Essai réel : 2026-12-04 : installer.ps1, bootstrap.ps1 et build_quantower_bridge.ps1 exécutés avec succès sur votre PC<br>**Reste :** audit_windows.ps1 : pas encore exécuté sur votre PC<br>**Dépend de :** pc_windows |
| 15.32 | .env.example | ✅ Fait | 1 | Preuves : `.env.example`, `test_repository_hygiene.py::test_env_example_has_no_values` |
| 15.33 | .gitignore | ✅ Fait | 1 | Preuves : `.gitignore`, `test_repository_hygiene.py::test_critical_ignore_rules_present` |
| 15.34 | README.md | ✅ Fait | 1 | Preuves : `README.md`<br>Contrôle : présent, en français |
| 15.35 | pyproject.toml | ✅ Fait | 1 | Preuves : `pyproject.toml`, `uv.lock`<br>Contrôle : dépendances figées (uv lock --check) |
| 15.36 | Adapter la structure si nécessaire, sans mélanger les responsabilités. | ✅ Fait | 1 | Preuves : `docs/01_architecture.md`, `test_no_order_capability.py::test_analysis_layers_do_not_read_the_clock`<br>Contrôle : un paquet par responsabilité sous src/fluxes/ ; paquets ajoutés : core, contracts, config, observability, runtime, tools (docs/01) |

### 16. Méthode de développement

#### 16 — Méthode de développement et phase 0

| ID | Exigence du cahier | État | Phase | Preuves, reste à faire |
|---|---|---|---:|---|
| 16.01 | Ne pas générer tout le programme dans un seul bloc de code. | ✅ Fait | 0 | Preuves : `CHANGELOG.md`<br>Contrôle : développement module par module, un commit par étape |
| 16.02 | Travailler par phases contrôlées. | ✅ Fait | 0 | Preuves : `docs/08_feuille_de_route.md`<br>Contrôle : phases et état tenus dans docs/08 |
| 16.03 | Examiner Windows. | 🟡 Partiel | 0 | Preuves : `scripts/audit_windows.ps1`<br>**Reste :** exécuter scripts/audit_windows.ps1 sur votre PC<br>**Dépend de :** pc_windows |
| 16.04 | Vérifier Python. | ✅ Fait | 0 | Preuves : `docs/06_environnement_windows.md`, `scripts/audit_windows.ps1`<br>Essai réel : 2026-12-04 : installation complète par scripts/installer.ps1 sur votre PC Windows 11 (Python 3.14 par bootstrap.ps1, dépendances verrouillées, passerelle compilée et installée dans Quantower), puis recette live exécutée depuis C:\FLUXES\fluxes |
| 16.05 | Vérifier les dépendances. | ✅ Fait | 0 | Preuves : `uv.lock`, `docs/06_environnement_windows.md`<br>Essai réel : 2026-12-04 : installation complète par scripts/installer.ps1 sur votre PC Windows 11 (Python 3.14 par bootstrap.ps1, dépendances verrouillées, passerelle compilée et installée dans Quantower), puis recette live exécutée depuis C:\FLUXES\fluxes |
| 16.06 | Examiner l'espace disque. | 🟡 Partiel | 0 | Preuves : `scripts/audit_windows.ps1`<br>**Reste :** exécuter scripts/audit_windows.ps1 sur votre PC<br>**Dépend de :** pc_windows |
| 16.07 | Vérifier la connectivité. | 🟡 Partiel | 0 | Preuves : `scripts/audit_windows.ps1`<br>Essai réel : 2026-12-04 : installation complète par scripts/installer.ps1 sur votre PC Windows 11 (Python 3.14 par bootstrap.ps1, dépendances verrouillées, passerelle compilée et installée dans Quantower), puis recette live exécutée depuis C:\FLUXES\fluxes<br>**Reste :** exécuter scripts/audit_windows.ps1 sur votre PC (l'audit n'a pas encore tourné)<br>**Dépend de :** pc_windows |
| 16.08 | Créer le dossier. | ✅ Fait | 0 | Preuves : `scripts/bootstrap.ps1`<br>Essai réel : 2026-12-04 : FLUXES installé et exécuté dans C:\FLUXES\fluxes (installation et recette live) |
| 16.09 | Vérifier les compatibilités. | ✅ Fait | 0 | Preuves : `docs/06_environnement_windows.md`<br>Essai réel : 2026-12-04 : installation, compilation de la passerelle et recette live réussies sous Windows 11, avec Quantower 1.147.14 sur .NET 10.0.12 |
| 16.10 | Documenter les hypothèses. | ✅ Fait | 0 | Preuves : `docs/06_environnement_windows.md`, `docs/01_architecture.md`<br>Contrôle : hypothèses d'environnement documentées (docs/06) |

#### 16-P1 — Phase 1 — Architecture et contrats de données

| ID | Exigence du cahier | État | Phase | Preuves, reste à faire |
|---|---|---|---:|---|
| 16-P1.01 | Définir les modules. | ✅ Fait | 1 | Preuves : `docs/01_architecture.md`, `test_no_order_capability.py::test_analysis_layers_do_not_read_the_clock` |
| 16-P1.02 | Définir les schémas. | ✅ Fait | 1 | Preuves : `src/fluxes/contracts/scenario.py`, `test_contracts.py::test_valid_candidate`, `test_contracts.py::test_options_snapshot_invariants` |
| 16-P1.03 | Définir les conventions temporelles. | ✅ Fait | 1 | Preuves : `src/fluxes/core/time.py`, `test_core_time.py::test_epoch_to_ns_is_exact`, `test_core_time.py::test_naive_datetime_is_refused` |
| 16-P1.04 | Définir les unités. | ✅ Fait | 1 | Preuves : `src/fluxes/core/units.py`, `test_core_instruments.py::test_price_to_ticks`, `test_core_metrics_canonical_ids.py::test_unknown_unit_is_not_usable` |
| 16-P1.05 | Définir les erreurs. | ✅ Fait | 1 | Preuves : `src/fluxes/core/errors.py`, `test_federgex_ingestion.py::test_auth_failure_is_not_retried_and_hides_key` |
| 16-P1.06 | Définir le stockage. | ✅ Fait | 1 | Preuves : `docs/03_stockage_journalisation.md`, `test_storage.py::test_roundtrip_preserves_exact_bytes` |
| 16-P1.07 | Définir la configuration. | ✅ Fait | 1 | Preuves : `src/fluxes/config/models.py`, `test_config.py::test_invalid_configuration_is_refused`, `test_config.py::test_duplicate_yaml_keys_are_refused` |
| 16-P1.08 | Créer la documentation d'architecture. | ✅ Fait | 1 | Preuves : `docs/01_architecture.md`<br>Contrôle : docs/01 à 09 |

#### 16-P2 — Phase 2 — Intégration FederGEX

| ID | Exigence du cahier | État | Phase | Preuves, reste à faire |
|---|---|---|---:|---|
| 16-P2.01 | Connecter l'API. | ✅ Fait | 2 | Preuves : `test_federgex_ingestion.py::test_header_auth_and_url`<br>Essai réel : 2026-12-03 : 54 requêtes réelles, 54 réponses HTTP 200 (SPX et SPY pendant la séance et à la clôture ; NDX, QQQ, GLD et USO après la clôture), conservées octet pour octet |
| 16-P2.02 | Récupérer les vrais JSON SPX/SPY. | ✅ Fait | 2 | Preuves : `src/fluxes/ingestion/federgex/probe.py`, `test_federgex_ingestion.py::test_probe_rounds_interval_and_auth_stop`<br>Essai réel : 2026-12-03, 15 h 51 à 16 h 03 (New York) : 23 réponses valides par canal, structure inventoriée (docs/02) |
| 16-P2.03 | Valider les schémas. | 🟡 Partiel | 2 | Preuves : `test_federgex_ingestion.py::test_parse_payload_reports_anomalies`, `test_federgex_ingestion.py::test_discovery_inventory_and_matching`<br>**Reste :** correspondance v1 versionnée et validation de chaque snapshot (prochaine étape) |
| 16-P2.04 | Identifier les champs réellement disponibles. | ✅ Fait | 2 | Preuves : `docs/02_contrats_de_donnees.md`, `test_federgex_ingestion.py::test_discovery_inventory_and_matching`<br>Essai réel : inventaire réel des 6 canaux le 2026-12-03 |
| 16-P2.05 | Vérifier timestamps et unités. | 🟡 Partiel | 2 | Preuves : `docs/02_contrats_de_donnees.md`<br>Essai réel : horodatages identifiés (millisecondes) ; unités des expositions non confirmées<br>**Reste :** confirmation des unités par le support<br>**Dépend de :** support_federgex |
| 16-P2.06 | Stocker les snapshots bruts. | ✅ Fait | 2 | Preuves : `test_storage.py::test_roundtrip_preserves_exact_bytes`<br>Essai réel : 54 réponses archivées le 2026-12-03 |
| 16-P2.07 | Implémenter les limites API. | ✅ Fait | 2 | Preuves : `test_federgex_ingestion.py::test_rate_limiter_global_window`, `test_federgex_ingestion.py::test_429_cooldown_blocks_other_channels` |
| 16-P2.08 | Créer les tests. | ✅ Fait | 2 | Preuves : `test_federgex_ingestion.py::test_capture_classifies_and_archives`<br>Contrôle : tests FederGEX automatisés (tests/unit/test_federgex_ingestion.py) |
| 16-P2.09 | Ne jamais inventer la structure du JSON manquant. | ✅ Fait | 2 | Preuves : `test_federgex_ingestion.py::test_registry_comes_from_the_specification`, `test_federgex_ingestion.py::test_discovery_inventory_and_matching`<br>Contrôle : la structure documentée provient uniquement des réponses réelles |

#### 16-P3 — Phase 3 — Intégration Rithmic

| ID | Exigence du cahier | État | Phase | Preuves, reste à faire |
|---|---|---|---:|---|
| 16-P3.01 | Vérifier l'intégration autorisée. | ✅ Fait | 3 | Preuves : `docs/07_blocages_et_dependances.md`, `bridges/quantower/README.md`, `test_quantower_bridge_safety.py::test_no_order_position_or_account_api`, `test_quantower_bridge_safety.py::test_only_loopback_networking`, `test_quantower_bridge_safety.py::test_strategy_has_no_account_input`<br>Contrôle : voie Quantower : API officielle, en local, sans ordre ni accès au compte ; accord officiel d'Apex pour le stockage déclaré par vous le 2026-12-04<br>Note : Voie : connexion Rithmic de votre compte Apex dans Quantower -> passerelle de données (API officielle Quantower) -> FLUXES, en local (127.0.0.1). FLUXES ne se connecte pas lui-même à Rithmic et ne détient aucun identifiant de trading. Stockage : accord officiel d'Apex déclaré par vous le 2026-12-04. |
| 16-P3.02 | Connecter le flux réel. | ✅ Fait | 3 | Preuves : `bridges/quantower/FluxesDataBridge/FluxesDataBridge.cs`, `src/fluxes/ingestion/quantower/receiver.py`, `test_quantower_bridge_dotnet.py::test_real_bridge_streams_to_the_python_receiver`, `test_quantower_bridge_safety.py::test_no_order_position_or_account_api`, `test_quantower_bridge_safety.py::test_only_loopback_networking`, `test_quantower_bridge_safety.py::test_strategy_has_no_account_input`<br>Essai réel : 2026-12-04, recette live de 600 s sur votre PC (MESZ6, connexion Rithmic de votre compte Apex dans Quantower) : 8 critères sur 8 ; aucune perte pendant les liaisons ; enregistrement relu à l'identique (rapport complet sur votre PC, reports/quantower, non publié) |
| 16-P3.03 | Confirmer les symboles ES/MES. | ✅ Fait | 3 | Preuves : `config/instruments.yaml`, `test_quantower_bridge.py::test_announced_tick_size_is_checked_against_the_exchange_specification`<br>Essai réel : 2026-12-04 : MESZ6 confirmé, pas de cotation 0,25 conforme à la spécification de la bourse ; 2026-12-04, 9 h 57 à 10 h 07 New York (séance américaine), ESZ6 : recette 7 critères sur 8 (déconnexion non provoquée, prouvée sur MESZ6) ; MBP-10 sur 100 % des instantanés ; côté agresseur sur 100 % des transactions ; environ 1,2 million d'événements sans perte ; rejeu identique |
| 16-P3.04 | Confirmer le MBP-10. | ✅ Fait | 3 | Preuves : `test_quantower_bridge.py::test_depth_is_measured_not_assumed`, `test_quantower_bridge.py::test_mbo_behaviour_is_detected_from_live_order_ids`<br>Essai réel : 2026-12-04 (recette live, MESZ6) : 10 niveaux bid et 10 niveaux ask sur 100 % des instantanés agrégés par prix ; comportement par prix (MBP), pas ordre par ordre (MBO) ; heure UTC sur chaque niveau ; aucun carnet croisé |
| 16-P3.05 | Confirmer Time & Sales. | ✅ Fait | 3 | Preuves : `src/fluxes/ingestion/quantower/protocol.py`, `test_quantower_bridge.py::test_every_message_type_parses`<br>Essai réel : 2026-12-04 (recette live, MESZ6) : chaque transaction porte prix, quantité et heure source ; AggressorFlag Buy ou Sell sur 100 % des transactions ; aucun TradeId transmis ; aucun prix hors de la grille de 0,25 |
| 16-P3.06 | Examiner les champs réels. | ✅ Fait | 3 | Preuves : `src/fluxes/ingestion/quantower/protocol.py`, `test_quantower_bridge.py::test_absent_source_time_is_kept_absent`<br>Essai réel : 2026-12-04 : champs réellement reçus inventoriés par la recette : côté agresseur présent, TradeId absent, heure UTC par niveau, aucun instantané de carnet poussé par Quantower (le carnet se tient par incréments et par les instantanés agrégés de la passerelle) |
| 16-P3.07 | Vérifier les timestamps. | ✅ Fait | 3 | Preuves : `test_quantower_bridge.py::test_local_time_read_as_utc_fails_criterion_5_with_a_hint`, `test_quantower_bridge.py::test_missing_source_time_fails_coverage`<br>Essai réel : 2026-12-04 (recette live, MESZ6) : heure source en UTC sur 100 % des événements ; écart heure du PC - heure source médian de -220 ms et stable : l'horloge du PC retarde d'au moins 0,22 s ; délai passerelle -> FLUXES médian 0,9 ms, p99 8,7 ms ; quelques dizaines de retours en arrière de l'heure source (carnet, cotations) : l'ordre fait foi par le numéro de séquence<br>Note : Horloge du PC à resynchroniser : voir chapitre 8, décalage des horloges. |
| 16-P3.08 | Stocker et rejouer les événements lorsque les droits le permettent. | ✅ Fait | 3 | Preuves : `src/fluxes/ingestion/quantower/recorder.py`, `config/sources/quantower.yaml`, `test_quantower_bridge.py::test_recording_keeps_exact_bytes_and_receive_times`, `test_quantower_bridge.py::test_replay_detects_a_modified_archive`, `test_quantower_bridge.py::test_live_mode_never_records_a_non_rithmic_connection`, `src/fluxes/ingestion/quantower/orderflow_feed.py`, `test_orderflow.py::test_a_recorded_live_follow_replays_to_the_bars_shown_live`, `test_orderflow.py::test_cli_follow_records_and_its_replay_gives_the_same_bars`, `test_orderflow.py::test_cli_follow_without_recording_stores_nothing`, `test_orderflow.py::test_live_mode_never_uses_nor_records_a_link_that_is_not_rithmic`, `test_orderflow.py::test_the_replay_of_a_follow_reports_where_it_differs_from_the_live_bars`, `test_orderflow.py::test_seal_intervals_come_from_the_manifests`<br>Essai réel : 2026-12-04 (recette live) : flux enregistré sur votre PC en segment scellé, puis relu : mêmes comptes qu'à la réception en direct ; 2026-12-04, votre PC : premier suivi enregistré en direct (ESZ6, 13 h 32 à 14 h 32 New York, séance américaine) : 4 segments scellés, 42,3 Mo sur le disque pour l'heure ; son rejeu, à faire, compare ses barres à celles du direct ; 2026-12-04, votre PC : rejeu de l'heure enregistrée (« fluxes orderflow rejouer --enregistrement ») : 61 barres sur 61 identiques à celles écrites en direct<br>Note : Droits : accord officiel d'Apex pour le stockage, déclaré par vous le 2026-12-04. Depuis le 2026-12-04, « fluxes orderflow suivre » enregistre aussi le flux brut (actif par défaut, --sans-enregistrement pour ne rien stocker ; liaisons Rithmic seulement en mode LIVE) ; le rejeu d'un suivi enregistré redonne les barres affichées en direct (testé sur données synthétiques ; premier enregistrement réel le 2026-12-04). Le rejeu d'un suivi compare ses barres à celles écrites en direct et donne les heures de scellement de l'archive. |
| 16-P3.09 | Si aucune intégration Python autorisée n'est disponible, créer une interface d'adaptation et documenter la dépendance manquante. Ne pas contourner les restrictions. | ✅ Fait | 3 | Preuves : `src/fluxes/ingestion/rithmic/gateway.py`, `test_no_order_capability.py::test_outbound_guard_denies_by_default`, `test_no_order_capability.py::test_capabilities_refuse_order_plants`<br>Contrôle : interface d'adaptation créée et dépendance manquante documentée (docs/07) |

#### 16-P4 — Phases 4 à 8

| ID | Exigence du cahier | État | Phase | Preuves, reste à faire |
|---|---|---|---:|---|
| 16-P4.01 | Construire et tester chaque moteur séparément. | ⬜ À faire | 4 |  |
| 16-P4.02 | Construire les correspondances, hypothèses, confluences, contradictions et modèles par horizon. | ⬜ À faire | 5 |  |
| 16-P4.03 | Développer Replay, Shadow Mode, métriques et tests de robustesse. | ⬜ À faire | 6 | **Dépend de :** historique |
| 16-P4.04 | Construire l'interface une fois les calculs validés. | ⬜ À faire | 7 |  |
| 16-P4.05 | Faire fonctionner le moteur sans ordres et recueillir suffisamment d'observations pour évaluer les avantages statistiques. | ⬜ À faire | 8 | **Dépend de :** rithmic |

### 17. Critères d'acceptation

#### 17 — Critères d'acceptation d'un module

| ID | Exigence du cahier | État | Phase | Preuves, reste à faire |
|---|---|---|---:|---|
| 17.01 | Un module n'est pas terminé simplement parce que le code s'exécute une fois. | ✅ Fait | 1 | Preuves : `test_conformite.py::test_chaque_exigence_faite_est_prouvee`<br>Contrôle : une exigence n'est marquée faite qu'avec un test, un essai réel ou un contrôle explicite (vérifié automatiquement) |
| 17.02 | Tests unitaires. | ✅ Fait | 1 | Preuves : `tests/unit/test_contracts.py`, `test_contracts.py::test_valid_candidate`<br>Note : Pour les modules déjà construits ; chaque nouveau module devra les avoir. |
| 17.03 | Tests d'intégration. | 🟡 Partiel | 1 | Preuves : `test_federgex_ingestion.py::test_capture_classifies_and_archives`, `test_federgex_ingestion.py::test_probe_rounds_interval_and_auth_stop`<br>Essai réel : sonde réelle FederGEX (2026-12-03)<br>**Reste :** tests de bout en bout collecte, normalisation et qualité (phase 2) |
| 17.04 | Tests de schéma. | ✅ Fait | 1 | Preuves : `test_config.py::test_invalid_configuration_is_refused`, `test_contracts.py::test_options_snapshot_invariants`, `test_federgex_ingestion.py::test_parse_payload_reports_anomalies`<br>Note : Pour les modules déjà construits ; chaque nouveau module devra les avoir. |
| 17.05 | Tests de données invalides. | ✅ Fait | 1 | Preuves : `test_federgex_ingestion.py::test_parse_payload_reports_anomalies`, `test_data_quality.py::test_book_validation`, `test_core_instruments.py::test_non_prices_are_refused`<br>Note : Pour les modules déjà construits ; chaque nouveau module devra les avoir. |
| 17.06 | Tests de données manquantes. | ✅ Fait | 1 | Preuves : `test_data_quality.py::test_nothing_received_is_unknown_not_ok`, `test_data_quality.py::test_missing_source_timestamp_cannot_be_called_fresh`, `test_core_instruments.py::test_missing_field_is_reported`<br>Note : Pour les modules déjà construits ; chaque nouveau module devra les avoir. |
| 17.07 | Tests d'horodatage. | ✅ Fait | 1 | Preuves : `test_core_time.py::test_parse_iso8601_rejects_ambiguous_or_invalid`, `test_data_quality.py::test_future_timestamp_tolerance`, `test_contracts.py::test_header_rejects_bad_timestamps`<br>Note : Pour les modules déjà construits ; chaque nouveau module devra les avoir. |
| 17.08 | Tests de gestion des erreurs. | ✅ Fait | 1 | Preuves : `test_federgex_ingestion.py::test_client_error_not_retried`, `test_storage.py::test_crash_recovery_keeps_valid_records_and_isolates_partial_tail`<br>Note : Pour les modules déjà construits ; chaque nouveau module devra les avoir. |
| 17.09 | Résultats reproductibles. | ✅ Fait | 1 | Preuves : `uv.lock`, `test_core_metrics_canonical_ids.py::test_replay_run_id_is_reproducible`, `test_storage.py::test_bytes_written_are_platform_independent`<br>Note : Pour les modules déjà construits ; chaque nouveau module devra les avoir. |

#### 17-shadow — Avant le mode ombre en direct

| ID | Exigence du cahier | État | Phase | Preuves, reste à faire |
|---|---|---|---:|---|
| 17-shadow.01 | 1. Les snapshots FederGEX sont reçus et enregistrés. | ✅ Fait |  | Preuves : `test_federgex_ingestion.py::test_capture_classifies_and_archives`<br>Essai réel : 2026-12-03 : 54 requêtes réelles, 54 réponses HTTP 200 (SPX et SPY pendant la séance et à la clôture ; NDX, QQQ, GLD et USO après la clôture), conservées octet pour octet |
| 17-shadow.02 | 2. Leurs timestamps et leur fraîcheur sont valides. | ✅ Fait |  | Preuves : `test_data_quality.py::test_fresh_stale_and_boundary`, `src/fluxes/normalization/federgex_monitor.py`, `test_federgex_normalization.py::test_stale_whatever_the_status_says`, `test_federgex_normalization.py::test_old_greek_time_beats_frozen_check`<br>Essai réel : 2026-12-04 : rejeu des réponses réelles SPX et SPY du 2026-12-03 : 17 réponses nouvelles par canal pendant la séance, puis contenu figé reconnu après 16 h 00 (New York) ; avec la séance prolongée pour l'essai, verdict « périmé » par l'heure source des Greeks alors que FederGEX annonçait encore « live » ; 2026-12-04, votre PC, pendant la séance : « fluxes federgex suivre » 600 s, 120 réponses SPX et 120 SPY, toutes jugées nouvelles (FRAIS), les trois blocs Greeks dans chaque réponse, aucun champ absent ni inconnu |
| 17-shadow.03 | 3. Rithmic est connecté par une méthode autorisée. | ✅ Fait | 3 | Preuves : `bridges/quantower/FluxesDataBridge/FluxesDataBridge.cs`, `src/fluxes/ingestion/quantower/receiver.py`, `test_quantower_bridge_dotnet.py::test_real_bridge_streams_to_the_python_receiver`, `test_quantower_bridge_safety.py::test_no_order_position_or_account_api`, `test_quantower_bridge_safety.py::test_only_loopback_networking`, `test_quantower_bridge_safety.py::test_strategy_has_no_account_input`<br>Essai réel : 2026-12-04, recette live de 600 s sur votre PC (MESZ6, connexion Rithmic de votre compte Apex dans Quantower) : 8 critères sur 8 ; aucune perte pendant les liaisons ; enregistrement relu à l'identique (rapport complet sur votre PC, reports/quantower, non publié)<br>Note : Voie : connexion Rithmic de votre compte Apex dans Quantower -> passerelle de données (API officielle Quantower) -> FLUXES, en local (127.0.0.1). FLUXES ne se connecte pas lui-même à Rithmic et ne détient aucun identifiant de trading. Stockage : accord officiel d'Apex déclaré par vous le 2026-12-04. |
| 17-shadow.04 | 4. Le MBP-10 est réellement disponible. | ✅ Fait | 3 | Preuves : `test_quantower_bridge.py::test_depth_is_measured_not_assumed`<br>Essai réel : 2026-12-04 (recette live, MESZ6) : 10 niveaux bid et 10 niveaux ask sur 100 % des instantanés agrégés par prix ; comportement par prix (MBP), pas ordre par ordre (MBO) ; heure UTC sur chaque niveau ; aucun carnet croisé |
| 17-shadow.05 | 5. Time & Sales est réellement disponible. | ✅ Fait | 3 | Preuves : `test_quantower_bridge.py::test_every_message_type_parses`<br>Essai réel : 2026-12-04 (recette live, MESZ6) : chaque transaction porte prix, quantité et heure source ; AggressorFlag Buy ou Sell sur 100 % des transactions ; aucun TradeId transmis ; aucun prix hors de la grille de 0,25 |
| 17-shadow.06 | 6. Les données sont synchronisées. | ⬜ À faire | 4 | **Dépend de :** rithmic |
| 17-shadow.07 | 7. Les données invalides désactivent les calculs dépendants. | 🟡 Partiel |  | Preuves : `test_data_quality.py::test_gate_fails_closed_on_missing_feed`, `test_data_quality.py::test_gate_blocks_unusable_status`<br>**Reste :** brancher les moteurs (phases 4 et 5) |
| 17-shadow.08 | 8. Chaque sortie analytique conserve ses preuves. | 🟡 Partiel |  | Preuves : `src/fluxes/contracts/evidence.py`, `test_contracts.py::test_candidate_invariants`<br>**Reste :** moteurs (phases 4 et 5) |
| 17-shadow.09 | 9. FLUXES ne peut envoyer aucun ordre. | ✅ Fait |  | Preuves : `test_no_order_capability.py::test_no_order_function_defined_or_called`, `test_no_order_capability.py::test_order_message_names_appear_only_where_forbidden`, `test_no_order_capability.py::test_outbound_guard_denies_by_default`, `test_no_order_capability.py::test_order_messages_refused_even_if_allowlisted`, `test_no_order_capability.py::test_source_tree_is_scanned` |
| 17-shadow.10 | 10. Les journaux et le stockage fonctionnent. | ✅ Fait |  | Preuves : `test_logging_redaction.py::test_log_files_never_contain_secrets`, `test_storage.py::test_chain_append_verify_and_reopen`, `test_storage.py::test_roundtrip_preserves_exact_bytes`<br>Essai réel : journaux et archive utilisés lors de la collecte réelle du 2026-12-03 |
| 17-shadow.11 | Avant de considérer une stratégie comme validée, exiger un échantillon suffisant, des coûts réalistes, des tests hors échantillon et une stabilité dans les conditions étudiées. | ⬜ À faire | 6 | **Dépend de :** historique, commissions |
| 17-shadow.12 | Ne jamais inventer des résultats d'acceptation lorsque les données manquent. | ✅ Fait |  | Preuves : `test_conformite.py::test_chaque_exigence_faite_est_prouvee`<br>Contrôle : la présente matrice : aucun résultat n'est déclaré sans preuve |

### 18. Première mission

#### 18 — Première mission

| ID | Exigence du cahier | État | Phase | Preuves, reste à faire |
|---|---|---|---:|---|
| 18.01 | Ne commence pas par générer des signaux de trading. | ✅ Fait | 1 | Contrôle : aucun signal de trading n'est généré : le moteur directionnel n'existe pas encore (phase 5) |
| 18.02 | 1. Auditer mon environnement Windows 11. | 🟡 Partiel | 0 | Preuves : `scripts/audit_windows.ps1`<br>Essai réel : 2026-12-04 : installation complète par scripts/installer.ps1 sur votre PC Windows 11 (Python 3.14 par bootstrap.ps1, dépendances verrouillées, passerelle compilée et installée dans Quantower), puis recette live exécutée depuis C:\FLUXES\fluxes<br>**Reste :** exécuter scripts/audit_windows.ps1 sur votre PC (l'audit n'a pas encore tourné)<br>**Dépend de :** pc_windows |
| 18.03 | 2. Examiner Python et les dépendances. | ✅ Fait | 0 | Preuves : `docs/06_environnement_windows.md`<br>Essai réel : 2026-12-04 : installation complète par scripts/installer.ps1 sur votre PC Windows 11 (Python 3.14 par bootstrap.ps1, dépendances verrouillées, passerelle compilée et installée dans Quantower), puis recette live exécutée depuis C:\FLUXES\fluxes |
| 18.04 | 3. Créer `C:\FLUXES`. | ✅ Fait | 0 | Preuves : `scripts/bootstrap.ps1`<br>Essai réel : 2026-12-04 : FLUXES installé et exécuté dans C:\FLUXES\fluxes (installation et recette live) |
| 18.05 | 4. Proposer l'architecture détaillée. | ✅ Fait | 1 | Preuves : `docs/01_architecture.md`<br>Contrôle : docs/01 |
| 18.06 | 5. Identifier les blocages techniques. | ✅ Fait | 1 | Preuves : `docs/07_blocages_et_dependances.md`<br>Contrôle : docs/07 et la présente matrice |
| 18.07 | 6. Définir les contrats de données. | ✅ Fait | 1 | Preuves : `docs/02_contrats_de_donnees.md`, `test_contracts.py::test_valid_candidate` |
| 18.08 | 7. Créer la structure initiale du projet. | ✅ Fait | 1 | Preuves : `pyproject.toml`, `test_config.py::test_repository_configuration_loads` |
| 18.09 | 8. Construire une feuille de route. | ✅ Fait | 1 | Preuves : `docs/08_feuille_de_route.md`<br>Contrôle : docs/08 |
| 18.10 | 9. Expliquer quels composants peuvent être développés immédiatement et lesquels nécessitent les identifiants FederGEX/Rithmic. | ✅ Fait | 1 | Preuves : `docs/07_blocages_et_dependances.md`<br>Contrôle : docs/07 ; dépendances externes listées dans cette matrice |
| 18.11 | 10. Commencer l'implémentation après avoir présenté l'architecture et identifié les blocages critiques. | ✅ Fait | 1 | Preuves : `CHANGELOG.md`<br>Contrôle : implémentation commencée après la présentation de l'architecture et des blocages |
| 18.12 | Travailler progressivement et préserver les modules déjà fonctionnels. | ✅ Fait | 1 | Preuves : `CHANGELOG.md`<br>Contrôle : suite de tests complète relancée à chaque étape |
| 18.13 | Fichiers créés ou modifiés. | ✅ Fait | 1 | Preuves : `CHANGELOG.md`<br>Contrôle : rapport de fin d'étape dans la conversation ; trace dans CHANGELOG.md et docs/08 |
| 18.14 | Fonctionnalités développées. | ✅ Fait | 1 | Preuves : `CHANGELOG.md`<br>Contrôle : rapport de fin d'étape dans la conversation ; trace dans CHANGELOG.md et docs/08 |
| 18.15 | Tests effectués. | ✅ Fait | 1 | Preuves : `CHANGELOG.md`<br>Contrôle : rapport de fin d'étape dans la conversation ; trace dans CHANGELOG.md et docs/08 |
| 18.16 | Résultats des tests. | ✅ Fait | 1 | Preuves : `CHANGELOG.md`<br>Contrôle : rapport de fin d'étape dans la conversation ; trace dans CHANGELOG.md et docs/08 |
| 18.17 | Limites connues. | ✅ Fait | 1 | Preuves : `CHANGELOG.md`<br>Contrôle : rapport de fin d'étape dans la conversation ; trace dans CHANGELOG.md et docs/08 |
| 18.18 | Tâches restantes. | ✅ Fait | 1 | Preuves : `CHANGELOG.md`<br>Contrôle : rapport de fin d'étape dans la conversation ; trace dans CHANGELOG.md et docs/08 |
| 18.19 | Commande PowerShell exacte pour continuer. | ✅ Fait | 1 | Preuves : `docs/06_environnement_windows.md`<br>Contrôle : commandes données à chaque rapport et dans docs/06 |
| 18.20 | Éviter de me demander de modifier manuellement des dizaines de fichiers lorsque tu peux les créer et les configurer directement dans l'environnement de développement. | ✅ Fait | 1 | Preuves : `scripts/bootstrap.ps1`<br>Contrôle : le script crée dossiers, environnement et .env ; seule action manuelle : coller la clé FederGEX dans .env |
| 18.21 | Ne jamais déclarer une fonctionnalité terminée sans l'avoir testée. | ✅ Fait | 1 | Preuves : `test_conformite.py::test_chaque_exigence_faite_est_prouvee`<br>Contrôle : vérifié automatiquement par la matrice de conformité |

### DF. Directive finale

#### DF — Directive finale

| ID | Exigence du cahier | État | Phase | Preuves, reste à faire |
|---|---|---|---:|---|
| DF.01 | Construire FLUXES comme une véritable plateforme quantitative de recherche et d'aide à la décision. | 🟡 Partiel |  | Preuves : `docs/01_architecture.md`<br>**Reste :** moteurs, validation et interface (phases 4 à 8) |
| DF.02 | Le moteur doit exploiter toutes les informations utiles et autorisées de FederGEX et Rithmic sans confondre quantité de données et valeur prédictive. | 🟡 Partiel |  | Preuves : `config/sources/federgex.yaml`<br>Essai réel : les 6 canaux de l'abonnement FederGEX Elite répondent ; chaque réponse est conservée en entier ; flux futures reçu en direct le 2026-12-04 (recette 8/8)<br>**Reste :** exploitation analytique (phases 4 et 5)<br>**Dépend de :** rithmic |
| DF.03 | Il doit étudier plusieurs horizons et déterminer, à partir de résultats validés, si le scalping, l'intraday ou le day trading possède le meilleur avantage dans chaque régime de marché. | ⬜ À faire | 6 | **Dépend de :** rithmic, historique |
| DF.04 | Chaque donnée est traçable. | 🟡 Partiel |  | Preuves : `src/fluxes/storage/raw_archive.py`, `test_storage.py::test_any_retroactive_change_is_detected`, `test_federgex_ingestion.py::test_capture_classifies_and_archives`<br>**Reste :** référence brute obligatoire dans chaque donnée normalisée (phase 2) |
| DF.05 | Chaque calcul est documenté. | 🟡 Partiel |  | Preuves : `test_core_metrics_canonical_ids.py::test_computed_metric_needs_formula_and_fluxes_source`<br>**Reste :** registre des formules (phase 4) |
| DF.06 | Chaque hypothèse est testable. | ⬜ À faire | 5 |  |
| DF.07 | Chaque scénario possède des preuves. | 🟡 Partiel |  | Preuves : `test_contracts.py::test_candidate_invariants`<br>**Reste :** moteur de scénarios (phase 5) |
| DF.08 | Chaque contradiction est visible. | 🟡 Partiel |  | Preuves : `test_contracts.py::test_contradictory_and_insufficient`<br>**Reste :** moteur de contradictions et interface (phases 5 et 7) |
| DF.09 | Chaque rejet possède une raison. | 🟡 Partiel |  | Preuves : `test_contracts.py::test_candidate_invariants`, `test_contracts.py::test_quality_non_ok_needs_reason`<br>**Reste :** moteur de scénarios (phase 5) |
| DF.10 | Chaque affirmation de performance est évaluée statistiquement. | ⬜ À faire | 6 | **Dépend de :** historique |
| DF.11 | Chaque donnée manquante ou peu fiable est explicitement identifiée. | 🟡 Partiel |  | Preuves : `test_core_metrics_canonical_ids.py::test_unavailable_metric_carries_reason_and_no_value`, `test_data_quality.py::test_nothing_received_is_unknown_not_ok`<br>**Reste :** normalisation et moteurs (phases 2 à 5) |
| DF.12 | Chaque horizon de trading est évalué indépendamment. | ⬜ À faire | 6 | **Dépend de :** historique |
| DF.13 | Le système doit m'aider à comprendre le comportement du marché, pourquoi un scénario est envisagé, ce qui l'invaliderait, quel horizon est approprié et si cette configuration a démontré un avantage statistique mesurable. | ⬜ À faire | 7 | Note : Les contrats prévoient déjà la raison, l'invalidation, l'horizon et la référence de validation. |
| DF.14 | Construire l'architecture complète, pas un tableau de bord superficiel. Développer les moteurs quantitatifs avant l'interface. Privilégier la justesse, l'intégrité des données, l'explicabilité, la reproductibilité et les performances validées plutôt que le nombre de signaux. | 🟡 Partiel |  | Preuves : `docs/01_architecture.md`, `docs/08_feuille_de_route.md`<br>**Reste :** moteurs avant l'interface (phases 4 à 7) |
| DF.15 | L'exécution reste entièrement manuelle. | ✅ Fait |  | Preuves : `test_no_order_capability.py::test_no_order_function_defined_or_called`, `test_no_order_capability.py::test_order_message_names_appear_only_where_forbidden`, `test_no_order_capability.py::test_outbound_guard_denies_by_default`, `test_no_order_capability.py::test_order_messages_refused_even_if_allowlisted`, `test_no_order_capability.py::test_source_tree_is_scanned` |

### PI. Première instruction

#### PI — Première instruction

| ID | Exigence du cahier | État | Phase | Preuves, reste à faire |
|---|---|---|---:|---|
| PI.01 | Je t'ai transmis le cahier des charges technique complet. Tu dois désormais le considérer comme la référence principale du projet. | ✅ Fait | 1 | Preuves : `test_conformite.py::test_registre_couvre_toutes_les_lignes_du_cahier`<br>Contrôle : chaque ligne du cahier des charges figure dans cette matrice (vérifié automatiquement) |
| PI.02 | 1. Audite mon environnement Windows 11. | 🟡 Partiel | 0 | Preuves : `scripts/audit_windows.ps1`<br>Essai réel : 2026-12-04 : installation complète par scripts/installer.ps1 sur votre PC Windows 11 (Python 3.14 par bootstrap.ps1, dépendances verrouillées, passerelle compilée et installée dans Quantower), puis recette live exécutée depuis C:\FLUXES\fluxes<br>**Reste :** exécuter scripts/audit_windows.ps1 sur votre PC (l'audit n'a pas encore tourné)<br>**Dépend de :** pc_windows |
| PI.03 | 2. Vérifie Python, les dépendances et la compatibilité. | ✅ Fait | 0 | Preuves : `docs/06_environnement_windows.md`<br>Essai réel : 2026-12-04 : installation complète par scripts/installer.ps1 sur votre PC Windows 11 (Python 3.14 par bootstrap.ps1, dépendances verrouillées, passerelle compilée et installée dans Quantower), puis recette live exécutée depuis C:\FLUXES\fluxes |
| PI.04 | 3. Prépare le dossier `C:\FLUXES`. | ✅ Fait | 0 | Preuves : `scripts/bootstrap.ps1`<br>Essai réel : 2026-12-04 : FLUXES installé et exécuté dans C:\FLUXES\fluxes (installation et recette live) |
| PI.05 | 4. Construis l'architecture logicielle complète. | ✅ Fait | 1 | Preuves : `docs/01_architecture.md`, `test_no_order_capability.py::test_source_tree_is_scanned`<br>Contrôle : architecture complète décrite (docs/01) ; un paquet par moteur |
| PI.06 | 5. Définis les contrats de données FederGEX et Rithmic. | 🟡 Partiel | 1 | Preuves : `docs/02_contrats_de_donnees.md`, `test_contracts.py::test_options_snapshot_invariants`, `test_contracts.py::test_trade_aggressor_and_provenance_are_coupled`<br>Essai réel : structure FederGEX réelle inventoriée (6 canaux) ; champs réels du flux futures constatés le 2026-12-04<br>**Reste :** correspondance FederGEX v1 (phase 2) ; contrats futures alimentés par les champs réels de la passerelle (phase 4)<br>**Dépend de :** rithmic |
| PI.07 | 6. Prépare les interfaces d'intégration. | ✅ Fait | 1 | Preuves : `src/fluxes/ingestion/federgex/client.py`, `src/fluxes/ingestion/rithmic/gateway.py`, `test_federgex_ingestion.py::test_header_auth_and_url`, `test_no_order_capability.py::test_outbound_guard_denies_by_default` |
| PI.08 | 7. Définis la stratégie de stockage, de journalisation et de tests. | ✅ Fait | 1 | Preuves : `docs/03_stockage_journalisation.md`, `docs/04_strategie_de_tests.md`, `test_storage.py::test_roundtrip_preserves_exact_bytes`, `test_logging_redaction.py::test_log_files_never_contain_secrets` |
| PI.09 | 8. Identifie les dépendances qui nécessitent les vrais identifiants et les données live. | ✅ Fait | 1 | Preuves : `docs/07_blocages_et_dependances.md`<br>Contrôle : docs/07 et colonne « dépend de » de cette matrice |
| PI.10 | Une exigence fondamentale supplémentaire : FLUXES doit être un moteur multi-horizons. | 🟡 Partiel | 1 | Preuves : `src/fluxes/core/enums.py`, `config/costs.yaml`, `test_contracts.py::test_candidate_invariants`<br>**Reste :** modèles par horizon (phases 5 et 6) |
| PI.11 | Il ne doit pas être limité au scalping. Il doit étudier le scalping, l'intraday et le day trading, comparer leurs résultats après commissions et slippage, et déterminer quel horizon possède le meilleur avantage statistique selon les régimes de marché. | ⬜ À faire | 6 | **Dépend de :** rithmic, historique, commissions |
| PI.12 | Ne privilégie aucun horizon sans preuve. Si le scalping est le meilleur, démontre-le. Si le day trading est supérieur dans certaines conditions, le moteur doit pouvoir l'identifier. | ⬜ À faire | 6 | **Dépend de :** historique<br>Note : Aucun horizon n'est privilégié dans le code. |
| PI.13 | Je veux une architecture de qualité professionnelle, modulaire, testable, documentée et reproductible. | ✅ Fait | 1 | Preuves : `pyproject.toml`, `uv.lock`, `test_no_order_capability.py::test_source_tree_is_scanned`<br>Contrôle : ruff, mypy --strict et suite de tests sans erreur à chaque étape |
| PI.14 | Ne crée aucun faux flux de marché. N'invente aucun champ JSON FederGEX ou Rithmic. Ne considère aucune intégration comme fonctionnelle avant de l'avoir testée avec les vraies données. | ✅ Fait | 1 | Preuves : `test_no_order_capability.py::test_live_and_test_data_never_share_a_mode`, `test_federgex_ingestion.py::test_registry_comes_from_the_specification`, `test_config.py::test_rithmic_blockers_clear_only_when_everything_is_documented`<br>Essai réel : FederGEX déclaré connecté seulement après la collecte réelle du 2026-12-03 ; Rithmic reste bloqué |
| PI.15 | Ne génère pas tout le programme en une seule fois. Construis chaque module, teste-le, documente-le et conserve une trace de chaque version. | ✅ Fait | 1 | Preuves : `CHANGELOG.md`<br>Contrôle : un commit par module, chacun testé et documenté |
| PI.16 | Ce qui a été construit. | ✅ Fait | 1 | Preuves : `CHANGELOG.md`<br>Contrôle : rapport de fin d'étape dans la conversation ; trace dans CHANGELOG.md et docs/08 |
| PI.17 | Les fichiers concernés. | ✅ Fait | 1 | Preuves : `CHANGELOG.md`<br>Contrôle : rapport de fin d'étape dans la conversation ; trace dans CHANGELOG.md et docs/08 |
| PI.18 | Les tests réalisés et leurs résultats. | ✅ Fait | 1 | Preuves : `CHANGELOG.md`<br>Contrôle : rapport de fin d'étape dans la conversation ; trace dans CHANGELOG.md et docs/08 |
| PI.19 | Les éventuels blocages. | ✅ Fait | 1 | Preuves : `CHANGELOG.md`<br>Contrôle : rapport de fin d'étape dans la conversation ; trace dans CHANGELOG.md et docs/08 |
| PI.20 | Les tâches restantes. | ✅ Fait | 1 | Preuves : `CHANGELOG.md`<br>Contrôle : rapport de fin d'étape dans la conversation ; trace dans CHANGELOG.md et docs/08 |
| PI.21 | La commande PowerShell exacte pour poursuivre. | ✅ Fait | 1 | Preuves : `docs/06_environnement_windows.md`<br>Contrôle : commandes données à chaque rapport et dans docs/06 |
| PI.22 | Tu dois construire FLUXES comme un moteur quantitatif complet d'intelligence des marchés, et non comme un simple bot de signaux ou un tableau de bord d'indicateurs. | 🟡 Partiel | 1 | Preuves : `docs/01_architecture.md`<br>**Reste :** moteurs (phases 4 à 8) |
| PI.23 | Aucune exécution automatique d'ordres n'est autorisée. Toutes les décisions et exécutions restent manuelles. | ✅ Fait | 1 | Preuves : `test_no_order_capability.py::test_no_order_function_defined_or_called`, `test_no_order_capability.py::test_order_message_names_appear_only_where_forbidden`, `test_no_order_capability.py::test_outbound_guard_denies_by_default`, `test_no_order_capability.py::test_order_messages_refused_even_if_allowlisted`, `test_no_order_capability.py::test_source_tree_is_scanned` |
