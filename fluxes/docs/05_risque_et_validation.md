# 05 - Risque et méthodologie de validation

## Contrôleur de risque

* Indépendant du moteur de détection : un excellent signal ne peut jamais contourner une limite.
* Contrôles obligatoires combinés ; le verdict `REJECTED` impose `NO_TRADE`.
* FLUXES ne passe aucun ordre : il affiche un plan (entrée, stop, objectif, taille, coûts) que vous
  décidez d'exécuter ou non, manuellement.

## Politique Apex (`config/risk/apex_50k.yaml`)

Les règles Apex ne sont jamais codées en dur : elles vivent dans ce fichier, avec leur source et
leur date. Le programme refuse `verified: true` tant qu'un champ manque. Depuis le 2026-12-04, la
politique est **complète et vérifiée**.

**Règles du compte**, confirmées le 2026-12-04 par le texte officiel que vous avez fourni :
* seuil suiveur de 2 500 $ sur le plus haut solde atteint en cours de position, gains latents
  compris ; il cesse de monter à 53 000 $ (Rithmic) ;
* objectif de 3 000 $ net de frais, 7 jours de trading au minimum ;
* 10 contrats (100 micros), tous instruments confondus ;
* pas de limite de perte journalière imposée ; tout à plat avant 16:59 ET.

**Vos limites internes**, toutes déclarées le 2026-12-04 :
* au plus 250 $ de perte par position ;
* au plus 500 $ de perte par jour ;
* au plus 2 pertes consécutives par journée de trading ; c'est le pire scénario, pas un objectif ;
* une alerte quand la distance au seuil de liquidation passe sous 750 $. C'est le pire cas d'une
  seule position à vos limites : elle monte jusqu'à +500 $, puis sort au stop à −250 $ ;
* aucune heure limite interne pour ouvrir une position : seule la règle Apex s'applique (tout à plat
  avant 16:59 ET). Dans le fichier, `no_new_trades_after: NONE` est une décision, différente d'une
  valeur manquante ;
* idéal : un rapport gain/risque de 1:2 (500 $ visés pour 250 $ risqués) ;
* 500 $ par jour comme repère : l'atteindre n'arrête jamais les nouvelles positions.

Ces pertes s'entendent **commissions et glissement compris** (confirmé par vous le 2026-12-04,
`losses_include_costs: true`). Pour un plan, la distance au stop × la taille × la valeur du tick,
plus les commissions aller-retour et le glissement supposé, ne doit pas dépasser 250 $. Pour une
position close, c'est son P&L net de commissions qui compte : le glissement est déjà dans ses prix
d'exécution.

**Données du compte (décision du 2026-12-04).** La perte du jour, la distance au seuil et les
pertes consécutives se calculent à partir du solde, du P&L et du résultat de vos positions. Vous
exécutez à la main : FLUXES lira ces informations **en lecture seule** dans Quantower, sans pouvoir
agir sur le compte. Le lecteur sera un composant séparé de la passerelle de marché, construit avec
le contrôleur de risque (phase 5) ; ses garanties sont décrites dans `docs/01`.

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
8. **Confluences** (votre demande du 2026-12-08) : aucune combinaison de couches (order flow,
   volatilité, structure, GEX, Gamma Dynamics, Greeks, inter-marchés) n'est jugée pertinente ou
   rentable sans comparaison statistique indépendante. Protocole écrit le 2026-12-08
   (`docs/formulas/confluences_v1.md`) :
   * gelée avant les séances qui la jugent ;
   * comparée, hors échantillon, à son absence et à chacune de ses conditions retirée, ces groupes
     ne se recouvrant pas. Les groupes disjoints mesurent directement ce que chaque condition
     ajoute aux autres, là où une comparaison à « toutes les barres » ou à une composante seule
     contiendrait la confluence elle-même ;
   * correction de Holm sur toutes les confluences gelées, bootstrap et intervalles par journées
     entières.
