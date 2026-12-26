# Étape 8 : axe 3, les architectures d'entrée

Calculée le 26 décembre 2026, règles enregistrées avant dans `PROTOCOLE.md`. Branche `claude/nifty-cerf-5cnum7-axe-3`. Séances 2011 à 2022, 7 317 signaux, 1 MNQ simulé sur des prix
NQ, 3 $ par aller-retour, 1 point de plus par ordre stop. 2023-2026 n'a pas été ouvert. La stratégie d'origine n'est pas modifiée.

## Verdict

**Aucune architecture n'est validée. Une seule est prometteuse, non prouvée : C inverse**, refuser un signal quand la structure des prix va déjà dans son sens. Toutes les confirmations demandées et
l'entrée retardée font moins bien que le Supertrend seul.

## Résultats

| Architecture | Trades | Gain 2011-2018 | PF | Pire baisse | Gain 2019-2022 | PF | Pire baisse | Gain 2015-2022 | Verdict |
|---|---|---|---|---|---|---|---|---|---|
| A. Supertrend seul | 7 317 | +42 891 $ | 1,09 | −11 466 $ | +36 335 $ | 1,10 | −18 083 $ | +63 785 $ | témoin |
| B. Tendance 30 minutes | 3 321 | +25 868 $ | 1,12 | −7 295 $ | −1 640 $ | 0,99 | −15 116 $ | +10 832 $ | échec |
| C. Structure dans le même sens | 1 618 | −12 989 $ | 0,88 | −17 845 $ | −9 794 $ | 0,90 | −13 901 $ | −22 330 $ | échec |
| **C inverse** | 5 699 | +55 881 $ | 1,15 | −8 478 $ | +46 129 $ | 1,19 | −13 973 $ | +86 114 $ | **prometteur** |
| D. VWAP et volatilité | 2 398 | +25 151 $ | 1,13 | −17 054 $ | +2 551 $ | 1,02 | −16 691 $ | +5 674 $ | échec |
| E. Détection de régime (étape 7) | | | | | | | | +28 970 à +58 026 $ | échec |
| F. 3 confirmations sur 4 | 3 091 | +20 400 $ | 1,10 | −14 725 $ | +8 953 $ | 1,06 | −15 015 $ | +14 286 $ | échec |
| G1. Entrée 1 ATR plus loin | 5 091 | +27 352 $ | 1,08 | −9 436 $ | +5 367 $ | 1,02 | −24 220 $ | +26 198 $ | échec |
| G2. Entrée 15 minutes après | 3 408 | +39 949 $ | 1,18 | −7 205 $ | +11 786 $ | 1,07 | −19 730 $ | +27 522 $ | échec |
| G3. Entrée sur repli de 1 ATR | 5 000 | +5 666 $ | 1,02 | −16 945 $ | +19 752 $ | 1,10 | −17 537 $ | +24 502 $ | échec |

Aucune des 12 valeurs voisines des règles B, D, F et G ne remplit non plus les conditions.

## Pourquoi les confirmations échouent

| Architecture | Économisé sur les perdants | Perdu sur les gagnants | 5 % meilleurs trades manqués (2011-2018 / 2019-2022) |
|---|---|---|---|
| B | +453 062 $ | −508 060 $ | 54 % / 61 % |
| D | +503 165 $ | −554 689 $ | 54 % / 54 % |
| F | +461 932 $ | −511 804 $ | 59 % / 56 % |
| G1 | +272 378 $ | −318 885 $ | 1 % / 2 % |
| G2 | +467 609 $ | −495 101 $ | 25 % / 30 % |
| G3 | +394 136 $ | −447 944 $ | 67 % / 64 % |
| **C inverse** | **+209 975 $** | **−187 192 $** | **16 % / 25 %** |

- **Tendance supérieure, VWAP, volatilité** : ces confirmations écartent plus de la moitié des meilleurs trades, qui commencent souvent contre la tendance visible.
- **Mon pronostic sur l'entrée après confirmation était faux.** G1 évite presque tous les perdants qui ne partent jamais et garde 98 % des meilleurs trades. Mais il paie chaque trade 1 ATR plus cher : le
  surcoût dépasse l'économie.
- C inverse est la seule des huit règles qui économise plus qu'elle ne perd.

## C inverse : ce qui tient et ce qui ne tient pas

La règle : ne pas prendre un signal si les deux derniers sommets et les deux derniers creux confirmés vont déjà dans son sens. Elle refuse 22 % des signaux.

| Pour | Contre |
|---|---|
| Remplit les quatre critères, coûts sévères compris (+40 217 $ et +38 997 $) | **L'idée vient de ces mêmes années** (étape 7) : ces chiffres sont flattés |
| Après correction pour les 26 filtres que l'étape 7 aurait pu suggérer : p = 0,7 % | Cette correction ne couvre pas les 184 règles du projet |
| Avec 2, 4 ou 5 bougies au lieu de 3, le gain et le PF restent au-dessus de la base dans les deux périodes | Avec 4 bougies, la baisse 2019-2022 ne recule que de 5 % |
| Mieux que la base 8 années sur 12 | 42 % du progrès vient de 2022 ; quatre années sont moins bonnes |
| Sans mars 2020, l'avantage 2019-2022 reste (+6 180 $ d'écart) | 86 % du progrès vient des ventes |
| Rapport gain / variation de 1,14 par an contre 0,76 | **Pire baisse de 13 973 $, plus de cinq fois la perte permise d'un challenge** |

Mois gagnants : 59 % puis 58 %, contre 52 % puis 65 % pour la base. La régularité mensuelle ne s'améliore donc pas partout. Trades gagnants : 42 % puis 45 %. Espérance : 14 $ puis 26 $ par trade, contre 9 $ puis 15 $.

Explication possible, non démontrée : quand sommets et creux vont déjà dans le sens du signal, le mouvement est en partie fait et l'entrée arrive tard.

Choisir chaque année la meilleure architecture des 4 années d'avant donne +68 291 $ de 2015 à 2022, contre +63 785 $ pour la base. Ce choix est lui aussi flatté, puisque C inverse était dans la liste.

## Contrôle proposé, pas encore fait

Ouvrir **une seule fois** 2023 au 25 septembre 2026 pour C inverse, définition figée (3 bougies). Ce serait la seule épreuve sur des années qui n'ont pas servi à trouver l'idée. Elle serait rejetée si une seule de ces
conditions manque : gain positif, au moins 80 % du gain de la base, pire baisse plus petite, rapport gain / variation supérieur à la base.

Une réussite renforcerait la piste sans la prouver : la période est courte, et la base y a déjà été vue. Après ouverture, ces années ne pourront plus servir de contrôle neuf pour les axes 4 et 5.

## Contrôles

- 9 705 trades identiques au moteur C#.
- Second programme écrit autrement, depuis les minutes brutes : B, C inverse, G1, G2 et G3 identiques sur les 7 317 signaux, 0 différence. D et F utilisent les variables vérifiées sur 400 trades à l'étape 7.
- Pas de prix futur : 40 trades, tout effacé après l'entrée, 0 décision changée pour les filtres.
- Seconde exécution complète d'`etape8.py` : fichiers identiques. Les valeurs de p n'ont pas eu de second programme.

**Limites.** L'ordre des prix dans une minute est inconnu ; la minute d'entrée des ordres stop et limite est comptée en entier dans la baisse. Total du projet : 184 règles essayées, aucune validée, plus 15 valeurs
voisines à cette étape.

Calcul : `etape8.py`, `etape8_complement.py`. Résultats : `resultats/etape8_*`.
