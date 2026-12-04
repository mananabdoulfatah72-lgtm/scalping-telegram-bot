# 05 - Risque et méthodologie de validation

## Contrôleur de risque

* Indépendant du moteur de détection : un excellent signal ne peut jamais contourner une limite.
* Contrôles obligatoires combinés ; le verdict `REJECTED` impose `NO_TRADE`.
* FLUXES ne passe aucun ordre : il affiche un plan (entrée, stop, objectif, taille, coûts) que vous
  décidez d'exécuter ou non, manuellement.

## Politique Apex (`config/risk/apex_50k.yaml`)

Les règles Apex ne sont jamais codées en dur : elles vivent dans ce fichier, avec leur source et
leur date. Le programme refuse `verified: true` tant qu'un champ manque.

**Règles du compte**, confirmées le 2026-12-04 par le texte officiel que vous avez fourni :
* seuil suiveur de 2 500 $ sur le plus haut solde atteint en cours de position, gains latents
  compris ; il cesse de monter à 53 000 $ (Rithmic) ;
* objectif de 3 000 $ net de frais, 7 jours de trading au minimum ;
* 10 contrats (100 micros), tous instruments confondus ;
* pas de limite de perte journalière imposée ; tout à plat avant 16:59 ET.

**Vos limites internes**, déclarées le 2026-12-04 :
* au plus 250 $ de perte par position ;
* au plus 500 $ de perte par jour ;
* idéal : un rapport gain/risque de 1:2 (500 $ visés pour 250 $ risqués) et 500 $ par jour.

FLUXES lit ces pertes commissions et glissement compris : c'est à confirmer. L'objectif journalier
reste indicatif tant que vous n'avez pas dit s'il arrête les nouvelles positions.

**Encore à fixer par vous** pour que la politique soit complète :
* la marge d'alerte avant le seuil de liquidation ;
* l'heure après laquelle aucune nouvelle position n'est proposée ;
* le nombre de pertes consécutives (facultatif).

**Le seuil suiveur et la limite journalière ne mesurent pas la même chose.** La limite journalière
porte sur le P&L ; le seuil Apex monte avec les gains latents. Exemple : une position qui touche
+450 $ puis sort au stop à −250 $ rapproche le seuil de 700 $ alors que la journée n'a perdu que
250 $. Le contrôleur de risque suivra donc les deux : la perte du jour et la distance au seuil.

## Coûts (`config/costs.yaml`)

Commissions Rithmic d'Apex, aller-retour : 3,98 $ par ES, 1,02 $ par MES (relevées le 2026-12-04, à
confirmer sur un relevé de votre compte). Glissement : hypothèses à calibrer en mode ombre. Aucun
résultat n'est présenté sans coûts.

## Méthodologie de validation (Phases 5-6)

1. **Déclencheurs figés avant l'observation** : chaque configuration est versionnée et hachée avant
   le test ; aucune modification rétroactive.
2. **Séparation temporelle** : apprentissage, validation, test hors échantillon ; analyse
   walk-forward ; aucune information future (horodatage de connaissance `ts_recv_ns`).
3. **Après coûts** : commissions + slippage, pour chaque horizon (scalping, intraday, day trading).
4. **Par régime** : gamma positif/négatif, volatilité, session (ouverture, milieu, clôture).
5. **Tests multiples** : correction du nombre de configurations essayées ; taille d'échantillon et
   intervalles de confiance publiés avec chaque résultat.
6. **Mode ombre** avant tout usage : les scénarios sont journalisés avec leur résultat réel, sans
   ordre, sur une période suffisante.
7. Statuts : `DRAFT` -> `IN_SAMPLE_TESTED` -> `OUT_OF_SAMPLE_TESTED` -> `VALIDATED` ou `REJECTED`.
   Seul `VALIDATED` peut produire un scénario `CANDIDATE`.
