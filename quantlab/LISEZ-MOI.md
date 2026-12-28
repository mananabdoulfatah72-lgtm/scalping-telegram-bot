# Laboratoire de recherche quantitative

État au 28 décembre 2026 : **le premier test (LAB-01) est fait, une seule fois, sur accord écrit. Les deux sens sont rejetés.** Le résultat négatif est gardé dans `hypotheses/essais.jsonl`. **La règle du deuxième test (LAB-02, purges de positions) est écrite et scellée, mais le test n'est pas lancé.** Aucun autre test n'a été lancé. Rien ne démarre sans accord. Aucune stratégie, aucun robot, aucune configuration et aucun protocole scellé n'ont été modifiés : ce dossier est le seul ajout de la branche.

| Fichier | Contenu |
|---|---|
| `RAPPORT.md` | Le rapport en dix parties |
| `livrable/laboratoire-fluxes.xlsx` | Le classeur : calcul du ROI, 37 offres comparées, scénarios, registre, budget d'erreur |
| `comparaison/` | **La comparaison des prochaines pistes** sur six critères, avec la raison de chaque note, et le classement |
| `lab02/` | **Le deuxième test, pas encore lancé** : son protocole scellé, ses programmes et ses contrôles |
| `lab01/` | **Le premier test** : son rapport de résultats, son protocole, son sceau et ses programmes |
| `hypotheses/essais.jsonl` | Le registre des essais du laboratoire : une ligne par essai, bon ou mauvais, jamais effacée |
| `hypotheses/hypotheses.jsonl` | Les 12 fiches d'hypothèses, version actuelle. Les versions précédentes sont gardées à côté |
| `carte/` | Les 453 expériences et 177 idées classées par information, marché et durée |
| `hypotheses/puissance*.json` | La chance que chaque test voie l'effet, s'il existe |
| `roi/` | Le simulateur de comptes, les règles lues pour chaque offre, les 532 cas calculés |
| `second/` et `rendus/D1/` | Un second simulateur, écrit à part d'après la seule description, pour contrôler le premier |
| `rendus/` | Le travail de chaque spécialiste : familles, firmes, logiciels, réfutation, deux audits |
| `notes/` | Les notes de lecture, avec leurs adresses |
| `CORRECTIONS.md` | Les 31 remarques des audits, ce qui a été fait, et les erreurs trouvées après la remise |
| `journal.jsonl` | Qui a fait quoi, et la décision prise |
| `missions/` | Les consignes données à chaque spécialiste |
| `EMPREINTES.sha256` | L'empreinte de chaque fichier |

## À savoir

- **Les gains du modèle économique sont inventés.** Il répond à une question : « si j'avais tel avantage, que donnerait telle offre ? » Il ne dit pas que cet avantage existe.
- **Les règles des firmes** viennent d'extraits de leurs pages d'aide. 187 règles n'ont pas été trouvées. Il faut relire la page officielle avant tout achat.
- **Les prix ne sont pas ici.** Leur licence n'autorise pas la redistribution. Les frais et le bruit sont donnés en points de base seulement.
- **Un échec reste écrit.** On n'efface jamais une fiche : on en ajoute une version.

## Refaire les calculs

Depuis la racine du dépôt, avec les versions de `VERSIONS.txt` :

```bash
export P="$PWD" PYTHONDONTWRITEBYTECODE=1
python3 quantlab/carte/manques.py
python3 quantlab/hypotheses/puissance2.py
python3 quantlab/roi/controle_moteur.py
python3 quantlab/roi/comparer.py
```

`puissance.py` (première version), `puissance3.py` et les programmes de `couts/` ont besoin des prix privés : ils sont là pour être relus.
