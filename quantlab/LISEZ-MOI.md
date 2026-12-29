# Laboratoire de recherche quantitative

> **EN ATTENTE D'ACCÈS, PRIORITAIRE : l'étude Dukascopy** (gaz naturel, la nuit, après les prévisions météo). Elle n'est ni rejetée, ni abandonnée. Tout est prêt sauf les cours de nuit. Pour la reprendre : [`REPRISE_DUKASCOPY.md`](REPRISE_DUKASCOPY.md).

État au 29 décembre 2026 :

| Essai | Sujet | État |
|---|---|---|
| LAB-01 | Nuit contre jour, matières premières | rejeté, deux sens |
| LAB-02 | Purges de positions, crypto | rejeté |
| Batterie 1 | 62 essais, crypto et futures | aucune stratégie retenue ; une seule survivante, « non conclue » en validation |
| Batterie 3 | Météo et gaz naturel, après 9 h 35 | rejetée, deux sens |
| Batterie 4 | Les actions de l'indice avant l'indice | rejetée, deux sens |
| Batterie 5 | Gaz la nuit, cours Dukascopy | **en attente d'accès, prioritaire** |
| Batterie 6 | Gaz après la météo : contrat NG la nuit, fonds UNG le jour | en préparation |

Aucune stratégie, aucun robot, aucune configuration et aucun protocole scellé n'ont été modifiés : le dossier `quantlab/` et le rappel `CLAUDE.md` sont les seuls ajouts de la branche. Un résultat négatif n'est jamais effacé.

| Fichier | Contenu |
|---|---|
| `RAPPORT.md` | Le rapport en dix parties |
| `livrable/laboratoire-fluxes.xlsx` | Le classeur : calcul du ROI, 37 offres comparées, scénarios, registre, budget d'erreur |
| `comparaison/` | **La comparaison des prochaines pistes** sur six critères, avec la raison de chaque note, et le classement |
| `lab02/` | **Le deuxième test, pas encore lancé** : son protocole scellé, ses programmes et ses contrôles |
| `lab01/` | **Le premier test** : son rapport de résultats, son protocole, son sceau et ses programmes |
| `REPRISE_DUKASCOPY.md`, `dukascopy/` | **L'étude en attente** : consigne, accès, commandes, et l'archive complète |
| `hypotheses/en_attente.jsonl` | Les études en attente, avec ce qui leur manque |
| `crypto/` | Les protocoles scellés des batteries et leurs sceaux |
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
