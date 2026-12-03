# 08 - Feuille de route

Numérotation identique à celle du cahier des charges (chapitre 16, phases 0 à 8). Le détail de
chaque point, avec son état et ses preuves, est dans `09_matrice_de_conformite.md`.

| Phase du cahier | Contenu | État au 2026-12-03 |
|---|---|---|
| 0 - Audit de l'environnement | Windows, Python, dépendances, disque, connectivité, dossier `C:\FLUXES` | **préparée** : `scripts/audit_windows.ps1` et `scripts/bootstrap.ps1` à exécuter sur votre PC |
| 1 - Architecture et contrats de données | modules, schémas, temps, unités, erreurs, stockage, configuration, documentation | **terminée** (8 points sur 8) |
| 2 - Intégration FederGEX | API, vrais JSON SPX/SPY, schémas, champs réels, horodatages et unités, stockage brut, limites, tests | **en cours** (7 points sur 9) : connexion réelle, 6 canaux inventoriés ; restent la correspondance versionnée et les unités |
| 3 - Intégration Rithmic | autorisation, flux réel, symboles ES/MES, MBP-10, Time & Sales, champs, horodatages, replay | **bloquée** (7 points sur 9) : kit, identifiants de test et conformité Rithmic ; confirmation écrite d'Apex |
| 4 - Moteurs analytiques | options et gamma, order flow, structure, volatilité, inter-marchés, chacun testé séparément | à faire |
| 5 - Intelligence multi-couches et multi-horizons | confluences, contradictions, modèles par horizon, scénarios | à faire |
| 6 - Validation quantitative | replay, mode ombre, métriques après coûts, robustesse | à faire : exige plusieurs semaines de données réelles |
| 7 - Interface | terminal en lecture seule, construit une fois les calculs validés | à faire |
| 8 - Shadow Mode en direct | moteur sans ordre, observations pour mesurer un avantage statistique | à faire |

## Prochaine étape proposée (phase 2, FederGEX)

1. Écrire `config/mappings/federgex_snapshot` v1 (chemins observés -> métriques canoniques,
   unités, statut OBSERVED / CONFIRMED), avec des tests sur les réponses archivées localement.
2. Normaliser vers `OptionsExposureSnapshot` (limites jointes, champ absent => UNAVAILABLE).
3. Ajouter le détecteur de contenu figé : `status` = `live` et un horodatage récent ne prouvent
   pas une donnée nouvelle (observé à la clôture du 2026-12-03, voir docs/02).
4. Commande de collecte continue pendant la séance, sur votre PC, dans le budget de requêtes :
   SPX et SPY toutes les 5 s, NDX, QQQ, GLD et USO à cadence réduite.
5. Revérifier pendant une séance la présence des Greeks sur NDX, QQQ, GLD et USO.
6. Envoyer les questions au support FederGEX (voir 07) et passer les champs confirmés en CONFIRMED.

En parallèle : message à Rithmic (voir 07) et valeurs de votre compte Apex (voir 05).
