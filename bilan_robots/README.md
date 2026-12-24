# Bilan des robots

Ce dossier calcule ce que 50 000 $ virtuels seraient devenus avec chaque robot, puis ses chances de réussir un challenge 50K. Ce sont des simulations sur des prix passés : aucun ordre n'est envoyé, et rien ici ne promet un gain.

## Refaire le bilan

Il faut `git`, `python3` et `dotnet` 8. Compter environ une minute.

```bash
bash bilan_robots/refaire.sh /tmp/bilan_robots
```

Le script prend les prix du Nasdaq et les journaux des robots sur `main`, reprend les moteurs C# de la branche `claude/hopeful-shannon-xkvqo1`, rejoue les robots, puis affiche les deux tableaux.

## Résultats au 23 décembre 2026

| Robot | Période | Résultat | Pire baisse, vue le soir |
|---|---|---|---|
| Supertrend, sans limite | depuis le 28 septembre | +9 329 $ | −1 292 $ |
| Supertrend, limite de 400 $ par jour | depuis le 28 septembre | +5 079 $ | −2 843 $ |
| Zone de bruit | depuis le 28 septembre | +3 640 $ | −1 718 $ |
| Tendance seule | jusqu'au 23 décembre | +763 $ | −3 018 $ |
| Compte de challenge virtuel (zone + RSI(2)) | deuxième compte | +1 096 $ | premier compte perdu le 5 novembre |
| W1 | depuis le 3 novembre | +685 $ | −3 412 $ |
| XGBoost | depuis le 3 novembre | −858 $ | −3 083 $ |
| RSI(2) | depuis le 28 septembre | −1 032 $ | −3 470 $ |
| Mélange | jusqu'au 23 décembre | −2 150 $ | −2 587 $ |
| Rebond | depuis le 1er octobre | −3 099 $ | −4 292 $ |
| Version 7 | jusqu'au 23 décembre | −8 998 $ | −10 993 $ |

W1 et XGBoost ont appris sur les prix jusqu'au 2 novembre : seule la suite compte. Le Bot 3 en 1 ne peut pas être rejoué avec son filtre, car ses données manquent depuis le 30 octobre.

### Les baisses, vues de plus près

Un challenge suit la perte à la minute, gains en cours compris. Vue ainsi, la baisse est plus forte. Le départ du 28 septembre est aussi flatteur : l'été a été mauvais.

| Pire baisse avec 1 MNQ | Depuis le 28 septembre, le soir | Depuis le 28 septembre, à la minute | Depuis octobre 2025, le soir | Depuis octobre 2025, à la minute |
|---|---|---|---|---|
| Supertrend, sans limite | −1 292 $ | −3 249 $ | −9 563 $ | −10 000 $ |
| Supertrend, limite de 400 $ par jour | −2 843 $ | −4 020 $ | −6 464 $ | −7 056 $ |
| Zone de bruit | −1 726 $ | −2 075 $ | −3 186 $ | −3 526 $ |

Supertrend sans limite a perdu 9 563 $ entre le 16 juin et le 13 octobre 2026. Parti le 17 juin, son compte serait à 50 693 $ le 23 décembre, après être descendu à 40 437 $.

Une limite de perte ne règle pas ce problème : 27 limites essayées sur 15 ans, voir `LIMITES.md`. Ce qui sauve le compte, c'est de ne plus relancer le robot quand il reste trop peu avant le plancher.

## Les 128 trades du Supertrend

```bash
python3 bilan_robots/trades.py /tmp/bilan_robots
```

Le script écrit chaque trade depuis le 28 septembre : heure et prix d'entrée, heure et prix de sortie, résultat, solde. Il compare chaque prix aux minutes du marché et s'arrête au premier écart.

Le robot n'a ni objectif ni stop fixe par trade. Il sort quand sa ligne se retourne, ou à la fin de la séance.

| Au 23 décembre 2026 | Trades | Gagnants | Résultat |
|---|---|---|---|
| Sortie sur un retournement | 72 | 18 | −9 372 $ |
| Sortie en fin de séance | 56 | 42 | +18 701 $ |
| Ensemble | 128 | 60 | +9 329 $ |

Le résultat tient à peu de trades : sans les 8 meilleurs, le compte serait à 48 228 $.

## Challenge 50K : +3 000 $ avant −2 500 $

Un départ à chaque séance du 1er octobre 2025 au 20 novembre 2026, avec 1 MNQ.

| Robot | Perte suivie à la minute | Perte suivie en fin de journée |
|---|---|---|
| Zone de bruit | 50 % | 80 % |
| Supertrend, sans limite | 59 % | 62 % |
| Supertrend, limite de 400 $ par jour | 38 % | 55 % |
| Zone, réglages du 1er novembre (choisis après coup) | 82 % | 93 % |
| Mêmes trades, sens tiré à pile ou face | entre un quart et un tiers | entre un quart et un tiers |

## Recommandation du 24 décembre 2026

Ne pas acheter de challenge maintenant. La zone de bruit est la seule à avoir passé les contrôles sur 15 ans (`usine/`, branche `claude/hopeful-shannon-xkvqo1`), mais ses trois mois en direct sont exceptionnels : deux séances font presque tout le gain.

Prochain contrôle à 120 séances, vers le 19 mars 2027. Conditions proposées avant de voir la suite, à ne pas changer après coup :

1. les séances 62 à 120, prises seules, finissent au-dessus de zéro ;
2. aucune baisse ne dépasse 2 500 $ sur ces séances ;
3. la firme confirme par écrit qu'elle accepte ce robot, et combien de temps dure le challenge ;
4. un seul challenge, 200 $ au plus, activation comprise.

## Limites

- Les départs se chevauchent : 295 départs ne valent que quelques essais vraiment différents.
- Réussir un challenge n'est pas encore recevoir de l'argent : voir `scalping/resultats/j/master_27oct.txt` sur la branche `claude/exciting-fermat-sea2l2`.
- Les règles des firmes changent : les relire avant tout achat.
