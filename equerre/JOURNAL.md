# Journal de bord — Site d'Équerre

Ce journal sépare toujours ce qui est **fait et vérifié**, ce qui est **écrit mais pas encore vérifié**, et ce qui est **à faire**. Aucun prospect n'est inscrit ici tant qu'il n'a pas réellement été contacté. Aucune vente n'est inscrite tant qu'elle n'a pas réellement été signée.

## Où on en est

| | |
|---|---|
| Prospects contactés | **0** |
| Clients signés | **0** |
| Revenu encaissé | **0 €** |
| Dépenses engagées | **0 €** |

## 22/12/2026 — Démarrage

### Décisions
1. **Activité choisie** : sites internet pour artisans du bâtiment, vendus en abonnement à 39 €/mois sans engagement. Comparaison complète et sources : [docs/etude-opportunites.md](docs/etude-opportunites.md).
   - Deuxième choix : un kit « avis Google ». Il pourra devenir une option pour les clients.
   - Troisième : un assistant IA de tri des devis, gardé pour plus tard.
2. **Nom provisoire « Site d'Équerre »**. Avant d'imprimer quoi que ce soit, il faut vérifier la marque sur data.inpi.fr et la disponibilité du nom de domaine.
3. **Offre honnête, pour se distinguer** des contrats de location de site sur 48 mois :
   - rien à payer avant la mise en ligne ;
   - sans engagement ;
   - nom de domaine au nom du client ;
   - fichiers du site cédés au client.
4. **Technique choisie** : sites statiques fabriqués sur ton PC par un outil maison. Ce choix donne :
   - 0 € d'hébergement ;
   - rien à maintenir côté serveur ;
   - pas de WordPress à mettre à jour ;
   - des sites très rapides et sans traceurs.
5. **Aucune donnée réelle dans le dépôt GitHub**, qui est public. Les fiches clients, ton identité et le suivi des ventes restent sur ton PC, exclus par `.gitignore`.

### Fait et vérifié (dans le conteneur de développement, sous Linux)
- **Outil `equerre`** : création de fiche, vérification, génération, aperçu local, archive zip, démos, page de vente, suivi.
- **3 démonstrations d'entreprises fictives** : plombier, électricien, menuisier. Elles portent un bandeau « entreprise fictive », ne sont pas indexées, et leurs liens d'appel sont désactivés.
- **37 tests automatiques réussis** sous Python 3.14 et 3.13. Ils couvrent notamment :
  - la validation des fiches : téléphone, SIRET, mentions obligatoires, médiateur, sociétés, couleurs lisibles, chemins de photos, logos SVG piégés ;
  - les pages générées : référencement, données structurées, mentions légales, absence de ressources tierces, échappement des textes ;
  - la suppression du GPS des photos, le mode maquette, le refus d'écraser un dossier étranger ;
  - la commande `nouveau`, l'archive zip, le suivi prévu/encaissé, la page de vente en brouillon puis complète.
- **Captures d'écran sous Chromium**, ordinateur et téléphone : aucune erreur dans la console, aucune ressource bloquée.
- **Lighthouse (Google), sur mobile, serveur local** :
  - site en mode production : **100/100** en performance, accessibilité, bonnes pratiques et référencement ;
  - démo (non indexée volontairement) : 100/100/100, et 66 en référencement à cause du blocage d'indexation.
- **Documents écrits** :
  - client idéal, méthode et scripts de prospection, processus de vente, fiche de renseignements ;
  - liste de contrôle juridique de démarrage ;
  - guide de mise en ligne.

### Écrit, mais pas encore vérifié
- Installation et commandes **sur ton PC Windows** : les paquets nécessaires existent pour Python 3.14 sous Windows, mais je n'ai pas pu l'essayer moi-même. À faire avec le README.
- Le **guide de mise en ligne Cloudflare** : les menus décrits peuvent avoir changé de nom.

### À vérifier avant la première vente
- [ ] Marque « Site d'Équerre » sur data.inpi.fr, et domaine disponible.
- [ ] Classement BNC ou BIC de l'activité à l'immatriculation (il change le taux des cotisations).
- [ ] Conditions d'utilisation de l'offre gratuite de Cloudflare pour un usage professionnel.
- [ ] Prix exact d'un domaine .fr chez le bureau d'enregistrement choisi.

### Prochaines étapes, dans l'ordre
1. **Toi** : installer et essayer l'outil (README), regarder les 3 démos sur ton téléphone.
2. **Moi** : rédiger les CGV, le bon de commande et le formulaire de rétractation. C'est obligatoire avant toute signature.
3. **Moi** : un outil qui prépare la liste de prospects depuis l'annuaire officiel des entreprises (API publique et gratuite de l'État), à lancer sur ton PC.
4. **Toi** : créer la micro-entreprise. Gratuit, environ 15 jours. La prospection peut commencer en parallèle, mais la signature attendra le SIRET.
5. **Toi et moi** : 30 prospects notés, 3 maquettes personnalisées, premiers appels. Puis on corrige l'offre d'après les vraies réponses.

## 22/12/2026 (suite) — Contrat, CGV et liste de prospects

### Décisions
1. **Résiliation simplifiée.** Le « préavis d'un mois » est remplacé par « arrêt à la fin du mois en cours, déjà payé ». Pour la formule annuelle, les mois commencés sont décomptés à 39 € et le reste est remboursé. Raisons : plus simple à appliquer, plus clair, cohérent avec « sans engagement ».
2. **Droit de rétractation de 14 jours pour tous les clients**, même quand la loi ne l'impose pas : signature dans ton local, ou entreprise de plus de 5 salariés. Coût nul : rien n'est payé avant la mise en ligne, et la première facture ne part jamais avant le 8e jour.
3. **Prospects tirés uniquement de l'annuaire officiel**, sans les entreprises qui ont refusé la prospection. Deux registres sont vérifiés : la diffusion partielle de l'Insee et l'opposition au registre national des entreprises (RNE). Les données réelles restent sur ton PC.
4. **Codes d'activité 2027 (NAF 2025).** L'outil connaît l'ancienne et la nouvelle série et choisit seul celle que l'annuaire accepte.

### Fait et vérifié (dans le conteneur de développement, sous Linux)
- **`equerre contrat`** produit le bon de commande prérempli depuis la fiche du client, les CGV (16 articles, plus l'annexe « données personnelles » exigée par l'article 28 du RGPD), et les informations et le formulaire de rétractation.
  - Impression en PDF A4 avec Chromium : 9 pages, mise en page correcte.
  - Un bandeau « MODÈLE — NE PAS FAIRE SIGNER » reste affiché tant que ton identité est incomplète.
- **CGV en ligne** sur la page de vente (`cgv.html`), avec un lien dans le pied de page.
- **`equerre prospects` essayé sur le VRAI annuaire**, le 22/12/2026 :
  - plombiers et électriciens d'Ille-et-Vilaine : 1 708 entreprises actives de 0 à 5 salariés ;
  - 2 passages de 30 : 60 lignes, 60 SIREN différents, aucun doublon au second passage ;
  - motifs d'exclusion relevés : **63 oppositions à la prospection (RNE) sur 188 entreprises examinées**, soit environ une sur trois, puis 31 sièges hors zone, 2 entreprises trop récentes, 2 diffusions partielles ;
  - recherche par code postal et mode aperçu (rien n'est écrit) : corrects ;
  - les données réelles de l'essai ont été effacées. Aucune n'est dans le dépôt : les tests n'utilisent que des entreprises imaginaires.
- **Correspondance des codes NAF 2025 mesurée dans l'annuaire**, qui donne encore les deux codes jusqu'au 31/12/2026. Sur un échantillon de 50 à 75 entreprises par métier, 85 à 100 % passent dans le code retenu, et 72 % pour les maçons. Le tableau est dans `src/equerre/prospects.py`.
- **L'annuaire refuse une requête qui mélange anciens et nouveaux codes** (erreur 400, observée). L'outil essaie donc une série, puis l'autre. Le cas « l'annuaire a basculé » est simulé dans les tests, pas encore observé.
- **Vérifié sur ton PC Windows** : `git pull`, puis `equerre prospects … --apercu` donnent le même résultat que mon essai (1 708 entreprises, mêmes exclusions).
- **Défauts d'affichage repérés sur cette sortie réelle, puis corrigés** :
  - minuscule après une parenthèse ;
  - noms répétés entre parenthèses ;
  - villes à trait d'union (« -du- », « -sur- ») ;
  - sigles à points.

  Les accents manquent dans les noms et les villes, parce que l'annuaire les stocke ainsi : ce n'est pas corrigeable sans autre source.
- **69 tests automatiques réussis**, sous Python 3.14 et 3.13.

### Écrit, mais pas encore vérifié
- **Texte officiel du formulaire de rétractation.** Légifrance bloque les accès automatiques (page anti-robot). La marche à suivre est dans [juridique/contrats.md](juridique/contrats.md).
- **CGV** : pas encore relues par un juriste.
- **Comportement réel de l'annuaire après le 1er janvier 2027** : inconnu. L'outil s'adapte seul si l'annuaire refuse les anciens codes ou ne trouve plus rien avec.
- **Sur ton PC Windows** : l'écriture du fichier de prospects, son ouverture dans Excel, et `equerre contrat`.

### Prochaines étapes, dans l'ordre
1. **Toi** : installer et essayer l'outil (README), puis lancer `equerre prospects --apercu` sur ton département. **En dehors des heures de collecte FLUXES.**
2. **Toi** : créer la micro-entreprise (gratuit, environ 15 jours). Pendant ce temps :
   - vérifier les 30 premiers prospects sur Google Maps ;
   - préparer 3 maquettes.
3. **Toi** : comparer le formulaire de rétractation avec Légifrance, et faire relire les CGV (permanence CCI ou CMA, ou avocat).
4. **Toi et moi** : premiers appels, puis corrections de l'offre et de l'outil d'après les vraies réponses.

## Fichiers du projet
```
equerre/
├── README.md, JOURNAL.md, pyproject.toml, uv.lock, .gitignore
├── src/equerre/        outil : cli, modele, generateur, images, horaires, themes, icones,
│   │                   metiers, modele_fiche, suivi, vente, contrat, prospects
│   └── gabarits/       site/ (site client), vente/ (page de vente, CGV),
│                       contrat/ (bon de commande, CGV, rétractation)
├── demos/              3 entreprises fictives (site.toml)
├── vente/              offre.toml (textes de l'offre), identite.exemple.toml, images/
├── docs/               etude-opportunites.md, mise-en-ligne.md
├── commercial/         client-ideal, prospection, processus-vente, fiche-renseignements
├── juridique/          demarrage.md, contrats.md
├── suivi/              LISEZMOI.md (les CSV réels restent sur ton PC)
├── clients/            LISEZMOI.md (les dossiers clients restent sur ton PC)
└── tests/              69 tests
```
