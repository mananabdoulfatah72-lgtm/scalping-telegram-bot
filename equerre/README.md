# Site pour tous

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
   - couvreur, charpentier, macon, paysagiste, serrurier, plaquiste, autre.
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

## Trouver des prospects dans ta zone

L'outil interroge l'annuaire officiel des entreprises (service public, gratuit) et ajoute dans `suivi\prospects.csv` les artisans de ta zone qui correspondent au client idéal :
- entreprise active, de 0 à 5 salariés ;
- créée depuis au moins 2 ans ;
- siège dans ta zone.

Les entreprises qui ont refusé la prospection sont exclues automatiquement. Il y a deux registres : la « diffusion partielle » de l'Insee et l'opposition inscrite au registre national des entreprises (RNE). Lors de l'essai réel, environ **une sur trois** avait refusé.
```
uv run equerre prospects --metier plombier,electricien --departement 35 --apercu
```
`--apercu` affiche la liste sans rien écrire. Relance sans `--apercu` pour ajouter les lignes, avec le statut `a_verifier`. Tu peux aussi viser des communes précises, par exemple `--code-postal 35000,35200`. L'annuaire ne donne ni téléphone ni e-mail. Vérifie ensuite tes prospects un par un, sans tableur :
```
uv run equerre tri
```
- Elle affiche d'abord un mode d'emploi, puis attend que tu appuies sur Entrée.
- Pour chaque prospect, elle ouvre Google Maps dans ton navigateur, sur son nom. Si le navigateur ne s'ouvre pas, Ctrl+clic sur le lien affiché. Son adresse déclarée t'aide à reconnaître la bonne fiche.
- Lis sur sa fiche Google son numéro et son site, reviens dans PowerShell et réponds. Entrée seule veut dire « il n'y en a pas ».
- Elle classe le prospect : `a_contacter`, ou `ecarte` s'il n'a pas de numéro ou déjà un site correct.
- Tout est enregistré au fur et à mesure. `q` arrête, et la fois suivante reprend où tu en étais. Une copie de ton fichier d'avant est gardée dans `suivi\sauvegardes\`.

Ensuite, appelle les prospects `a_contacter` avec le script de [commercial/prospection.md](commercial/prospection.md).

### Prospects à l'étranger (test : Djibouti)
Djibouti n'a pas d'annuaire public des entreprises comme la France. La liste vient donc des données ouvertes d'Overture Maps. Mode d'emploi, limites et critères de décision : [docs/test-djibouti.md](docs/test-djibouti.md).
```
uv run outils/prospects_overture.py --pays djibouti
uv run equerre tri --fichier suivi\prospects-djibouti.csv
```

## Préparer la maquette d'un prospect intéressé

Après un appel positif, une seule commande prépare sa fiche, déjà remplie. Remplace `123456789` par son numéro SIREN (colonne `siren` de `suivi\prospects.csv`) :
```
uv run equerre maquette 123456789
```
Une partie de son nom suffit aussi, par exemple `uv run equerre maquette "plomberie dupont"`.

La commande lit la fiche à jour de l'entreprise dans l'annuaire officiel, puis crée `clients\nom-de-l-entreprise\site.toml` :
- **déjà rempli** : nom, métier, adresse, SIRET, forme juridique, année de création, dirigeant, mention RGE si l'annuaire l'indique ;
- **tiré de ton fichier** : le téléphone et l'e-mail, si tu les as notés ;
- **proposé, à faire valider par le client** : slogan, présentation, services, atouts, horaires, communes desservies. La liste est en haut de la fiche.

Ce qu'elle ne fait jamais :
- **inventer un numéro** : s'il n'est pas noté dans `prospects.csv`, elle te le demande, avec un lien Google Maps vers l'entreprise pour le trouver (Ctrl+clic). Tape-le, puis Entrée. Pour annuler sans rien créer : deux fois Entrée sans rien taper ;
- **remplacer une fiche existante**, ni modifier `prospects.csv` ;
- **inventer un e-mail** : sans e-mail connu, la maquette affiche une adresse provisoire, et la mise en ligne est refusée tant qu'elle reste.

Ensuite, la commande affiche les deux étapes, avec le bon chemin :
1. Ouvre la fiche dans le Bloc-notes et corrige les accents : l'annuaire écrit tout sans accents. Ctrl+H remplace un mot partout d'un coup.
2. Regarde la maquette avec `uv run equerre apercu clients\nom-de-l-entreprise`.

Si l'entreprise est absente de l'annuaire, crée une fiche vide avec `equerre nouveau` (voir plus haut) et remplis-la à la main.

## Faire signer un client

```
uv run equerre contrat clients\plomberie-dupont
```
La commande prépare le bon de commande prérempli, les CGV, et les informations et le formulaire de rétractation, à imprimer en 2 exemplaires. **Lis d'abord [juridique/contrats.md](juridique/contrats.md)** : le modèle n'est pas encore relu par un juriste.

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
