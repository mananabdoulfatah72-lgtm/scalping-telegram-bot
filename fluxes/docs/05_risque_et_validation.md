# 05 - Risque et méthodologie de validation

## Contrôleur de risque

* Indépendant du moteur de détection : un excellent signal ne peut jamais contourner une limite.
* Contrôles obligatoires combinés ; le verdict `REJECTED` impose `NO_TRADE`.
* FLUXES ne passe aucun ordre : il affiche un plan (entrée, stop, objectif, taille, coûts) que vous
  décidez d'exécuter ou non, manuellement.

## Politique Apex (`config/risk/apex_50k.yaml`)

Toutes les valeurs sont **vides** et `verified: false`. Le programme refuse `verified: true` tant
qu'un champ manque ou que la source et la date de vérification ne sont pas renseignées. Les règles
Apex ne sont jamais codées en dur : elles changent, et une nouvelle version de fichier est créée à
chaque changement, avec son empreinte.

À fournir depuis votre tableau de bord Apex (valeurs exactes de VOTRE compte) :

* solde de départ, drawdown suiveur (montant, mode, seuil où il s'arrête) ;
* limite de perte journalière du fournisseur (s'il y en a une) ;
* nombre maximal de contrats ES et MES ;
* heures limites (dernière entrée, position à plat).

Limites internes à choisir par vous (plus strictes que celles d'Apex) : perte journalière interne,
risque maximal par trade, pertes consécutives maximales, marge de sécurité.

## Coûts (`config/costs.yaml`)

Commissions ES/MES : **inconnues** (à reprendre de vos relevés). Slippage : hypothèses à calibrer
(marché 1 tick, stop 1 tick, limite 0). Aucun résultat n'est présenté sans coûts.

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
