# Site d'Équerre

**Le site internet des artisans : un prix clair, sans engagement.**

Ce dossier contient :
- l'outil `equerre`, qui fabrique en moins d'une heure de saisie le site d'un artisan : rapide, adapté au téléphone, avec ses mentions légales et sans traceurs ;
- tout ce qu'il faut pour vendre cette offre : page de vente, scripts de prospection, processus de vente, règles juridiques, suivi des ventes.

| Pour… | Ouvre |
|---|---|
| Comprendre pourquoi cette activité | [docs/etude-opportunites.md](docs/etude-opportunites.md) |
| Savoir où en est le projet | [JOURNAL.md](JOURNAL.md) |
| Trouver des clients | [commercial/](commercial/) |
| Démarrer légalement | [juridique/demarrage.md](juridique/demarrage.md) |
| Mettre un site en ligne | [docs/mise-en-ligne.md](docs/mise-en-ligne.md) |

## Installation sur Windows (une seule fois)

Python et uv sont déjà installés sur ton PC pour FLUXES. Ouvre **PowerShell**.

**Ne lance pas ces commandes pendant une collecte FLUXES** : une seule commande à la fois.

1. Récupère les fichiers :
   ```
   cd C:\FLUXES
   git pull
   ```
2. Installe l'outil, une seule fois (cela prend environ 1 minute) :
   ```
   cd C:\FLUXES\equerre
   uv sync --python 3.14
   ```
3. Vérifie que tout marche en fabriquant les trois sites de démonstration :
   ```
   uv run equerre demos
   ```
4. Regarde une démonstration dans ton navigateur. Ferme avec `Ctrl+C` dans PowerShell.
   ```
   uv run equerre apercu demos\plomberie-aubepine
   ```

## Fabriquer le site d'un artisan

Toutes les commandes se lancent depuis `C:\FLUXES\equerre`.

1. **Créer sa fiche**. Métiers possibles :
   - plombier, chauffagiste, electricien, menuisier, peintre, carreleur ;
   - couvreur, macon, paysagiste, serrurier, plaquiste, autre.
   ```
   uv run equerre nouveau clients\plomberie-dupont --metier plombier
   ```
2. **Remplir la fiche** dans le Bloc-notes. Remplace chaque `[À COMPLÉTER]` ; les explications sont dans le fichier.
   ```
   notepad clients\plomberie-dupont\site.toml
   ```
3. **Ajouter ses photos** de chantier dans `clients\plomberie-dupont\photos\` : des photos de téléphone suffisent, et l'outil les allège et retire leur position GPS.
4. **Vérifier.** L'outil dit en français ce qui manque ou ce qui est faux.
   ```
   uv run equerre verifier clients\plomberie-dupont
   ```
5. **Regarder le résultat** :
   ```
   uv run equerre apercu clients\plomberie-dupont
   ```
6. **Préparer la mise en ligne**, une fois `demo = false` mis dans la fiche. Ensuite, suis [docs/mise-en-ligne.md](docs/mise-en-ligne.md).
   ```
   uv run equerre zip clients\plomberie-dupont
   ```

Tant que la fiche contient `demo = "maquette"`, le site est une **maquette** :
- un bandeau l'indique ;
- Google ne l'indexe pas ;
- les boutons d'appel sont désactivés.

C'est ce que tu montres à un prospect.

## Ta page de vente

1. Copie `vente\identite.exemple.toml` en `vente\identite.toml`, puis remplis-le après la création de ta micro-entreprise : nom, SIRET, téléphone… Ce fichier n'est jamais envoyé sur GitHub.
2. Fabrique la page :
   ```
   uv run equerre vente
   ```
   Elle est créée dans `vente\site`. Tant que `identite.toml` est incomplet, elle reste en **brouillon** : bandeau rouge, non indexée.
3. Les textes de l'offre (prix, contenu, questions fréquentes) sont dans `vente\offre.toml`. Tu peux les modifier sans toucher au code.

## Suivi des prospects, des ventes et de l'argent

```
uv run equerre suivi
```
Explications : [suivi/LISEZMOI.md](suivi/LISEZMOI.md). Le tableau de bord sépare toujours ce qui est **prévu** de ce qui est réellement **encaissé**.

## Ce que l'outil garantit (contrôlé à chaque génération)
- Pages HTML bien formées, un seul titre principal par page, tous les liens internes valides.
- Aucune ressource externe, aucun script, aucun cookie.
- En-têtes de sécurité : politique de contenu stricte, protection contre l'intégration dans un autre site.
- Mentions légales complètes selon le statut (EI ou société), avec l'hébergeur. Le médiateur de la consommation est exigé si l'entreprise travaille pour des particuliers.
- Données structurées pour Google (type d'entreprise, horaires, zone), plan du site et `robots.txt`.
- Photos converties en WebP en 3 tailles, sans métadonnées ni GPS.

## Pour les développeurs
```
uv run --group dev pytest -q
```
Structure :
- `src/equerre/` : modèle et validation, générateur, images, page de vente, suivi ;
- `src/equerre/gabarits/` : gabarits HTML et CSS ;
- `demos/` : entreprises **fictives** ;
- `tests/`.
