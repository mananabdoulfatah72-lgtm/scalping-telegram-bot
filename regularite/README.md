# Recherche d'une stratégie plus régulière et plus rapide

Espace isolé, ouvert le 27 décembre 2026. Rien d'existant n'est modifié : le laboratoire, les robots et les anciens résultats restent tels quels.

**Résultat : aucune nouvelle stratégie ne remplit les critères.** Le détail est dans [`RAPPORT.md`](RAPPORT.md).

## À lire

| Fichier | Contenu |
|---|---|
| `PROTOCOLE.md` | idées, règles, périodes et critères, scellés avant tout test (`protocole.sha256`) |
| `AVENANT_1.md` | la cinquième candidate (K5), ajoutée avant l'ouverture de 2019-2026 |
| `RAPPORT.md` | les résultats, écrits par `rapport.py` à partir de `resultats/` |
| `TEST_FUTUR.md` | le vrai test, sur les séances à partir du 28 décembre 2026 |
| `registre/` | hypothèses, expériences et périodes utilisées, en chaîne d'empreintes |

## Le code

| Fichier | Rôle |
|---|---|
| `prix.py` | lit les prix dans l'historique Git ; le cache reste hors du dépôt |
| `familles.py`, `modele.py`, `modele2.py` | les 16 règles, le modèle appris (M), le modèle enrichi (M2, signal de K5) |
| `candidates.py`, `chaine.py`, `moteur.py`, `mesures.py` | assemblage des candidates, gains nets, mesures |
| `ouvrir.py`, `geler.py`, `gele.py` | ouverture unique de chaque période, gel du code par empreintes, relecture |
| `challenge.py`, `taille.py`, `profils.py` | trois profils, règles des firmes, compte financé |
| `garde_fous.py`, `jumeaux.py`, `verdict.py` | contrôles contre le hasard, faux marchés, application des sept critères |
| `lectures/` | lectures complémentaires : stratégies existantes, autres marchés, marges d'incertitude, pur hasard, règles des firmes et compte financé à la taille rapide |
| `existant/` | copie sans changement du moteur de l'audit, pour comparer avec les stratégies existantes |
| `suivi.py` | le test futur, sans aucun ordre |

## Refaire

```bash
pip install -r requirements.txt
export REGULARITE_CACHE=~/.cache/regularite
python geler.py verifier          # le code gelé n'a pas changé
python -m pytest tests -q         # contrôles, dont l'absence de futur
python rapport.py                 # refait RAPPORT.md
python suivi.py                   # lecture du test futur
```

Il faut un clone complet du dépôt : les prix sont lus dans l'historique Git, sur trois branches. `main` (le robot de la zone) donne le NQ depuis septembre 2025 et les séances futures. `claude/keen-babbage-r686cl` donne le NQ et l'ES plus anciens. `claude/optimistic-ptolemy-xs24ra` donne le calendrier de la Fed. **Sans ces branches, le test futur ne se lance plus : ne pas les supprimer.**

## Deux règles à ne pas casser

- **Aucun prix ni trade daté dans ce dossier.** Les données viennent du CME par un fournisseur : seuls le code, les totaux et les empreintes sont publiés.
- **Toute nouvelle idée repart de zéro**, avec sa ligne au registre. Une période déjà ouverte ne peut pas servir de preuve une seconde fois.
