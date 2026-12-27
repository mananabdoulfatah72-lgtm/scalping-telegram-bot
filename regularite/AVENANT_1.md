# Avenant n° 1 : une candidate de plus, K5

Écrit et scellé le 27 décembre 2026, avant toute ouverture des années 2019 à 2026 dans cette recherche. Le protocole d'origine n'est pas modifié : K1 à K4 seront jugées comme prévu, avec les mêmes seuils.

## Pourquoi un avenant

Le protocole prévoyait quatre candidates. Sur le développement (2014-2018), elles font un Sharpe de 0,5 à 0,9 à 250 $ par séance. C'est moins que les stratégies que vous avez déjà. Plutôt que d'ouvrir la validation avec des candidates faibles, j'ai fait un second tour, **sur le développement seulement**, comme le protocole l'autorise. Il a donné une seule idée qui tient. Je l'ajoute, et je la compte dans les corrections.

## L'idée

Sur le développement, les cinq familles de continuation (F1 à F5) ne gagnent qu'après une baisse du marché sur 20 séances ; après une hausse, elles perdent un peu. C'est cohérent avec une explication publiée : quand les teneurs de marché sont vendeurs d'options (gamma négatif), ils doivent vendre si ça baisse et acheter si ça monte, ce qui prolonge les mouvements (Baltussen, Da, Lammers, Martens 2021). Cette situation arrive surtout après une baisse. Au lieu de choisir un filtre à la main, on laisse le modèle apprendre, sur le seul passé, quand suivre ces familles.

## La règle exacte de K5

- Modèle M2 = modèle M du protocole (mêmes heures de décision, mêmes cibles, même apprentissage, mêmes réglages, même graine), avec 13 mesures de plus :
  - la position des familles F1, F2, F3, F4 et F5 pour la minute suivante (5 mesures) ;
  - le mouvement des 10, 20 et 40 séances précédentes, divisé par la volatilité attendue (3 mesures) ;
  - chacune des 5 positions × la part de ces trois fenêtres qui baissent (5 mesures).
- Position = prévision ÷ 1,5, bornée entre −1 et +1. Elle ne change que si l'écart dépasse 0,2. C'est la règle de M.
- K5 = M2 seul. Même ajustement à la volatilité, mêmes contrats entiers, même seuil de 0,6 contrat, mêmes frais que K1 à K4. De jour seulement, NQ seulement.

## Ce que chaque groupe de mesures apporte (développement 2014-2018, frais compris)

| Mesures | t | Sharpe | Semaines positives |
|---|---|---|---|
| Les 21 de M | 2,10 | 0,95 | 55 % |
| + tendance | 2,64 | 1,13 | 56 % |
| + familles | 2,75 | 1,25 | 59 % |
| + familles + tendance | 3,24 | 1,39 | 58 % |
| + croisement (= M2) | 3,76 | 1,63 | 58 % |
| Les 13 nouvelles seules | 3,91 | 1,67 | 61 % |

Dix-huit autres réglages ont été essayés pour voir si le résultat en dépend (graine, profondeur, nombre et taille des arbres, cible, marché d'apprentissage, régression seule ou arbres seuls). Ils donnent un Sharpe de 1,0 à 1,75 ; le plus bas est la régression seule. Je garde les réglages de M, sans choisir le meilleur. Appris sur l'ES seul, le modèle gagne encore sur le NQ (Sharpe 1,55). Joué sur l'ES, il ne gagne presque rien (Sharpe 0,27).

## Ce qui change dans les corrections

- Les corrections portent sur **cinq** candidates, plus sur les quatre seulement.
- Toutes les lectures du développement sont comptées dans le Sharpe corrigé : environ 370 à ce jour, écrites une par une dans `registre/experiences.jsonl`.
- Les jumeaux de bruit refont aussi M2 et K5.

## Lectures en plus, sans effet sur le verdict

- Ce que M2 gagne et que Zone + C2 + Q1, Supertrend et C inverse n'expliquent pas (régression sur leurs gains).
- M2, sans réapprentissage, sur l'ES, le YM et le RTY.
- Le repère mixte du protocole (Zone + C2 + Q1, modèle, nuit), avec M2 à la place de M en plus.

## Le biais que rien ne corrige

Je savais déjà, par les études précédentes, que la zone de bruit gagne aussi de 2019 à 2026, et davantage quand le marché a baissé sur 20 séances. K5 se sert des deux. **Sa validation n'est donc pas aveugle.** Seules les séances à partir du 28 décembre 2026 pourront trancher.

## Fin du développement

Il n'y aura pas de troisième tour. À partir d'ici, plus aucune règle, aucun réglage et aucun seuil ne bouge. Le code est gelé par empreintes dans `gel.json`.
