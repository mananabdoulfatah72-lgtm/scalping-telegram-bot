# Étape 7 : axes 1 et 2, régimes de marché et trades perdants

Calculée le 26 décembre 2026, règles enregistrées avant dans `PROTOCOLE.md`. Branche `claude/nifty-cerf-5cnum7-axes-1-2`. Séances 2011 à 2022, 7 317 trades, 1 MNQ simulé sur des
prix NQ, 3 $ par aller-retour. 2023-2026 n'a pas été ouvert. La stratégie d'origine n'est pas modifiée.

## Verdict

**L'hypothèse est rejetée avec ces définitions.** Aucun des 7 régimes ne montre un avantage ou une perte prouvés. Aucune des trois règles de blocage n'est validée, ni prometteuse. Trois
variables séparent un peu gagnants et perdants, trop faiblement pour en faire un filtre.

## Axe 1. Les régimes à l'entrée

| Régime | Trades | Gain 2011-2018 | PF | Gain 2019-2022 | PF | p corrigé |
|---|---|---|---|---|---|---|
| Forte hausse | 1 015 | +3 220 $ | 1,06 | +11 556 $ | 1,28 | 100 % |
| Forte baisse | 590 | −377 $ | 0,99 | −10 383 $ | 0,77 | 89 % |
| Latéral | 874 | +7 081 $ | 1,13 | +6 972 $ | 1,18 | 100 % |
| Compression | 1 220 | −12 553 $ | 0,82 | +16 267 $ | 1,35 | 96 % |
| **Expansion** | 819 | +26 267 $ | 1,40 | +9 155 $ | 1,18 | **13 %** |
| Retournement | 352 | −4 862 $ | 0,81 | +2 796 $ | 1,13 | 54 % |
| Instable | 1 489 | +4 401 $ | 1,04 | +8 951 $ | 1,15 | 99 % |
| Intermédiaire | 958 | +19 715 $ | 1,30 | −8 979 $ | 0,78 | 97 % |
| Tous | 7 317 | +42 891 $ | 1,09 | +36 335 $ | 1,10 | |

- **Expansion de volatilité** : le meilleur candidat, bon dans les deux périodes. Seul, p = 1,5 % ; corrigé, 13 %. Non prouvé. C'est 11 % des trades et 45 % du gain total.
- **Compression** : perd avant 2019, gagne ensuite. La bloquer aurait été une erreur sur 2019-2022.
- **Latéral et instable** : la stratégie n'y perd pas. Ces mots décrivent la veille et le matin, pas la suite de la journée.
- **Forte baisse** : perd dans les deux périodes, surtout à la vente en 2019-2022, mais l'écart n'est pas distinguable du hasard.

### Peut-on reconnaître la journée pendant la séance ?

**Non, avec ces mesures.** À 30, 60, 90, 120 et 180 minutes, l'efficacité et les retournements déjà vus n'annoncent ni l'efficacité du reste de la séance ni le gain des trades suivants :
tous les liens sont entre −0,08 et +0,05 (0 = aucun, 1 = parfait). C'était la piste laissée ouverte par l'étape 6.

### Bloquer certains régimes

| Règle | Gardés, 2 périodes | Gain 2011-2018 | Pire baisse | Gain 2019-2022 | Pire baisse | 2015-2022, marche en avant | p corrigé |
|---|---|---|---|---|---|---|---|
| Base | 100 % | +42 891 $ | −11 466 $ | +36 335 $ | −18 083 $ | +63 785 $ | |
| 1. Apprise : refuse retournement, forte baisse, compression | 72 % / 67 % | +60 684 $ | −7 755 $ | +27 655 $ | −15 503 $ | +58 026 $ | 27 % |
| 2. Théorique : refuse latéral, compression, instable | 51 % / 52 % | +43 963 $ | −9 547 $ | +4 144 $ | −18 322 $ | +28 970 $ | 75 % |
| 3. Combinée : 13 variables, réapprise chaque année | 83 % / 68 % | +36 760 $ | −11 466 $ | +34 222 $ | −18 602 $ | +55 541 $ | 54 % |

- La règle 1 est belle sur les années où elle a été apprise, puis garde 76 % du gain et réduit la baisse de 14 % seulement ensuite. Il fallait 80 % et 20 %.
- **Les trois règles font moins bien que la base en marche en avant.** La règle 2 devient même perdante à 7 $ par trade en 2019-2022.
- Seule, sans correction, la règle 1 a p = 11,5 % contre des refus au hasard : elle n'est pas non plus « prometteuse ».

## Axe 2. Les 4 225 perdants, un par un

| Meilleur moment du trade perdant | Trades | Part des perdants | Perte |
|---|---|---|---|
| Moins de 1 ATR de gain : jamais parti | 1 953 | 46 % | −487 919 $ |
| De 1 à 3 ATR : parti, puis tout rendu | 1 858 | 44 % | −310 223 $ |
| 3 ATR ou plus : bon départ gâché | 414 | 10 % | −34 982 $ |

- **La perte principale est un mauvais départ, pas une mauvaise sortie.** Les bons départs gâchés ne coûtent presque rien.
- 45 % des gagnants (1 379 sur 3 092) ont d'abord reculé d'au moins 1 ATR, et ils rapportent 351 030 $. Voilà pourquoi un stop serré coûte cher.
- Ce classement n'est connu qu'après coup.

### Ce qui distingue les gagnants des perdants

0,50 = pile ou face, 1 = séparation parfaite. Sous 0,50, une valeur plus haute annonce plutôt un perdant.

| Variable à l'entrée | 2011-2018 | 2019-2022 | p corrigé | Distingue ? |
|---|---|---|---|---|
| Distance au Supertrend | 0,543 | 0,533 | < 0,1 % | oui, faiblement |
| Corps de la bougie dans le sens du trade | 0,541 | 0,534 | < 0,1 % | oui, faiblement |
| Amplitude de la bougie du signal | 0,459 | 0,470 | < 0,1 % | oui, faiblement : grande bougie = moins bon |
| Structure des prix | 0,477 | 0,470 | < 0,1 % | non en développement (0,023 d'écart, 0,03 exigé) |
| Agitation (volatilité avant l'entrée) | 0,543 | 0,518 | < 0,1 % | non en validation |
| Heure d'entrée | 0,540 | 0,521 | < 0,1 % | non en validation |
| Rang du trade dans la séance | 0,529 | 0,521 | < 0,1 % | non |
| Retournements récents | 0,514 | 0,535 | 1,4 % | non |
| VWAP | 0,507 | 0,530 | 34 % | non |
| Efficacité de la séance en cours | 0,506 | 0,524 | 51 % | non |
| Volume | 0,519 | 0,495 | 58 % | non |
| Force de la tendance dans le sens du trade | 0,492 | 0,510 | 100 % | non |
| Durée du mouvement précédent | 0,502 | 0,496 | 100 % | non |

- **Gagner plus souvent n'est pas gagner plus d'argent.** Un trade pris loin du Supertrend rapporte plus que les trades pris près en 2011-2018 (+20 $ contre −7 $), puis moins en 2019-2022
  (+5 $ contre +17 $). Même inversion pour le corps de la bougie. Seule l'amplitude garde le même ordre dans les deux périodes : petite bougie +12 $ et +39 $, grande bougie +4 $ et +6 $.
- Réunies dans un seul modèle, les 13 variables donnent 0,54 puis 0,53 sur des années non apprises.

### Une surprise : la structure

| Structure à l'entrée | Trades | Gain 2011-2018 | Gain 2019-2022 |
|---|---|---|---|
| Déjà dans le sens du trade | 1 618 | −12 989 $ | −9 794 $ |
| Neutre | 3 755 | +24 432 $ | +20 991 $ |
| Contraire au trade | 1 944 | +31 448 $ | +25 138 $ |

La stratégie gagne quand elle se retourne **contre** la structure visible, et perd quand la structure confirme déjà. C'est l'inverse d'une « confirmation de structure ».
**Ce n'est pas une règle validée** : l'écart est sous le seuil fixé, il a été vu après coup sur ces mêmes années, et en ATR le groupe « déjà dans le sens » n'est plus perdant en 2019-2022.

## Conséquences pour l'axe 3

- L'architecture C (confirmation de structure) part avec un pronostic défavorable. Elle sera testée comme demandé, avec son inverse, signalé comme une idée née de ces données.
- L'architecture E (détection de régime) est déjà testée ici par les trois règles : elle échoue. La refaire avec d'autres seuils serait une optimisation brute.
- L'entrée après confirmation est la piste la plus logique : 46 % des perdants ne partent jamais. Elle attend un début de mouvement au lieu de deviner le régime.

## Contrôles

- 9 705 trades identiques au moteur C#.
- Pas de prix futur : tous les prix et volumes après l'entrée remplacés par des valeurs absurdes pour 45 trades tirés au sort, 0 changement.
- Second programme écrit autrement, depuis les minutes brutes : régime et 13 variables identiques sur 400 trades tirés au sort ; gains des règles 1 et 2 identiques. La règle 3 et les
  valeurs de p n'ont pas eu de second programme.
- Seconde exécution complète : fichiers identiques. Une première exécution s'est arrêtée sur une erreur de dimension, avant tout résultat.

**Limites.** Une seule définition par régime : d'autres pourraient donner autre chose, mais les essayer jusqu'à en trouver une bonne fabriquerait un hasard heureux. Les seuils sont des choix de ma
part. Total du projet : 176 règles essayées, aucune validée.

Calcul : `etape7.py`. Résultats : `resultats/etape7_*`, dont `etape7_journal.csv.gz`, une ligne par trade avec son régime et ses 13 variables.
