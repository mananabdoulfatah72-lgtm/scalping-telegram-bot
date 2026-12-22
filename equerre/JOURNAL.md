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

## Fichiers créés le 22/12/2026
```
equerre/
├── README.md, JOURNAL.md, pyproject.toml, uv.lock, .gitignore
├── src/equerre/        outil : cli, modele, generateur, images, horaires, themes, icones,
│   │                   metiers, modele_fiche, suivi, vente
│   └── gabarits/       site/ (pages du site client) et vente/ (page de vente)
├── demos/              3 entreprises fictives (site.toml)
├── vente/              offre.toml (textes de l'offre), identite.exemple.toml, images/
├── docs/               etude-opportunites.md, mise-en-ligne.md
├── commercial/         client-ideal, prospection, processus-vente, fiche-renseignements
├── juridique/          demarrage.md
├── suivi/              LISEZMOI.md (les CSV réels restent sur ton PC)
├── clients/            LISEZMOI.md (les dossiers clients restent sur ton PC)
└── tests/              37 tests
```
