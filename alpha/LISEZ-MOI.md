# Audit de la découverte d'alpha

État au 28 décembre 2026 : **audit terminé, protocole scellé, en attente de l'accord de lancement, aucun test lancé**. Aucune stratégie, aucun robot et aucun historique n'ont été modifiés.

| Fichier | Contenu |
|---|---|
| `RAPPORT.md` | Le rapport complet |
| `PROTOCOLE_DEFINITIF.md` | Les règles des pistes 60/40 et nouvelles, et du challenge simulé. Scellé avant le premier test |
| `SCEAU.json` | Empreintes SHA-256 du protocole, du code et des données. Une seule modification les change |
| `PROTOCOLE_PROPOSE.md` | Première version, remplacée par la précédente. Gardée pour l'historique |
| `essais/` | Comptages et programmes des deux pistes. Les contrôles tournent sur des prix inventés |
| `volatilites.json` | Taille habituelle des mouvements, par horaire. Aucun prix |
| `inventaire.jsonl` | 453 expériences, 177 idées distinctes, une ligne par expérience |
| `registre.jsonl` | Les dix hypothèses et les seize idées écartées sans test. On n'efface jamais une ligne |
| `notations.json` | Les notes des trois modèles et le classement |
| `orchestre/` | Organisation à plusieurs IA : règles, fiches de mission, journal, fiches à coller dans une IA extérieure |
| `outils/` | Trois petits scripts : puissance des tests, chances de réussite, gardien des fichiers |

Lire une ligne de l'inventaire : `statut` vaut « invalidée », « incertaine », « jamais jugée », « référence » ou « outil ». « non disponible » signifie que le document d'origine ne donne pas l'information.

Les prix du CME ne sont pas ici : leur licence n'autorise pas la redistribution. Aucun résultat passé ne garantit la suite.
