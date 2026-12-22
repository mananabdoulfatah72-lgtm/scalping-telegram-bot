# Journal de bord — Site pour tous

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
- [ ] Marque « Site pour tous » sur data.inpi.fr, et domaine disponible (nom choisi le 22/12/2026 à la place de « Site d'Équerre »).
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
  - plombiers et électriciens du département pris en exemple dans le README : 1 708 entreprises actives de 0 à 5 salariés ;
  - 2 passages de 30 : 60 lignes, 60 SIREN différents, aucun doublon au second passage ;
  - motifs d'exclusion relevés : **63 oppositions à la prospection (RNE) sur 188 entreprises examinées**, soit environ une sur trois, puis 31 sièges hors zone, 2 entreprises trop récentes, 2 diffusions partielles ;
  - recherche par code postal et mode aperçu (rien n'est écrit) : corrects ;
  - les données réelles de l'essai ont été effacées. Aucune n'est dans le dépôt : les tests n'utilisent que des entreprises imaginaires.
- **Correspondance des codes NAF 2025 mesurée dans l'annuaire**, qui donne encore les deux codes jusqu'au 31/12/2026. Sur un échantillon de 50 à 75 entreprises par métier, 85 à 100 % passent dans le code retenu, et 72 % pour les maçons. Le tableau est dans `src/equerre/prospects.py`.
- **L'annuaire refuse une requête qui mélange anciens et nouveaux codes** (erreur 400, observée). L'outil essaie donc une série, puis l'autre. Le cas « l'annuaire a basculé » est simulé dans les tests, pas encore observé.
- **Vérifié sur ton PC Windows** : `git pull`, puis la commande d'exemple du README donnent le même résultat que mon essai (1 708 entreprises, mêmes exclusions).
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

## 22/12/2026 (suite 2) — Maquette pré-remplie

### Décisions
1. **Maquette préparée en une commande** : `equerre maquette <SIREN>`. Le processus de vente promet une maquette en moins de 48 h ; la fiche vide de `equerre nouveau` demandait de tout recopier à la main.
2. **Rien n'est inventé.**
   - Les faits viennent de la fiche à jour de l'entreprise dans l'annuaire officiel : nom, forme juridique, SIRET du siège, adresse, année de création, dirigeant, mention RGE.
   - Le téléphone et l'e-mail viennent de ton fichier de prospects. Sans téléphone, pas de maquette. Sans e-mail, une adresse provisoire s'affiche, et la mise en ligne est refusée tant qu'elle reste.
3. **Textes proposés limités aux faits.**
   - Présentation : « entreprise de plomberie créée en 2015, installée à … ».
   - Slogan : les services proposés.
   - Atout RGE : seulement si l'annuaire l'indique.

   Tout ce que le client doit valider est listé en tête de la fiche.
4. **Métier « charpentier »** ajouté au générateur de sites. Il existait déjà dans `equerre prospects`.
5. **Numéro demandé au clavier** quand il manque ou qu'il est invalide.
   - Ton premier essai a recopié l'exemple de la commande tel quel : les messages n'affichent plus aucun exemple à recopier.
   - La question donne un lien Google Maps vers l'entreprise pour trouver le numéro.
   - Ton deuxième essai a reçu une réponse vide : un appui sur Entrée fait avant la question est maintenant ignoré, et il faut deux fois Entrée pour annuler.

### Fait et vérifié (dans le conteneur de développement, sous Linux)
- **Commande essayée sur le VRAI annuaire**, avec le SIREN public de La Poste (ce n'est pas un prospect) : fiche lue, SIRET du siège, forme juridique et adresse repris, maquette affichable.
- **Essayée sur 50 artisans réels** d'un échantillon, lus une fois dans l'annuaire, rien de conservé ni de publié :
  - 44 maquettes affichables du premier coup ;
  - SIRET trouvé 50 fois sur 50, dirigeant 47 fois ;
  - les 6 autres sont des sociétés étrangères dont le siège est hors de France. `equerre prospects` les écarte déjà (« siège hors de la zone ») ; la commande demande alors l'adresse au client.
- **Maquette générée et regardée à l'écran**, avec une entreprise imaginaire : titre, services, atouts et présentation corrects.
- **Défauts trouvés en chemin, puis corrigés.** Ils existaient avant cette commande :
  - le site écrivait « Plombier à Le Mans » ; il écrit maintenant « au Mans », « aux Sables-d'Olonne », « autour d'Angers » ;
  - une forme juridique « autre » s'affichait comme « entrepreneur individuel » dans les mentions légales ;
  - le SIRET du siège de La Poste était refusé, à cause d'une règle particulière mal appliquée ;
  - après un trait d'union, l'article garde sa minuscule : « …-les-Bains », « Pont-l'… ».
- **Question au clavier** essayée dans un vrai terminal, avec le vrai annuaire : le numéro tapé est bien écrit dans la fiche, même avec un Entrée tapé pendant la lecture de l'annuaire.
- **Liste de prospects** : trois défauts d'affichage vus sur ta sortie, corrigés :
  - le sigle officiel reste en majuscules ;
  - un mot qui commence par une apostrophe prend sa majuscule ;
  - un nom répété dans un autre ordre n'est plus affiché deux fois.
- **83 tests automatiques réussis**, sous Python 3.14 et 3.13. Ils n'utilisent que des entreprises imaginaires.

### Vérifié sur ton PC Windows
- `git pull`, puis la liste de prospects écrite dans `suivi/prospects.csv` : 30 nouvelles lignes, statut `a_verifier`.
- `equerre maquette` lit ce fichier, retrouve un prospect par une partie de son nom et lit l'annuaire.
- Elle refuse une entreprise cessée et un numéro invalide, sans rien créer.
- La question du numéro s'affiche ; une réponse vide annule sans rien créer.

### Écrit, mais pas encore vérifié
- **Maquette complète sur ton PC Windows** : lien Google Maps (Ctrl+clic), Entrée tapé d'avance ignoré, ouverture dans le Bloc-notes, aperçu dans le navigateur.
- **Accents** : l'annuaire écrit les noms sans accents. La commande le signale et donne la méthode (Ctrl+H dans le Bloc-notes), mais ne corrige pas seule.

### Prochaines étapes, dans l'ordre
1. **Toi** : vérifier les prospects sur Google Maps et noter leur numéro dans `suivi/prospects.csv`. **En dehors des heures de collecte FLUXES.**
2. **Toi** : une première maquette complète sur ton PC, pour essai, puis `uv run equerre apercu …`.
3. **Toi** : après chaque appel positif, `uv run equerre maquette <SIREN>`.
4. La suite ne change pas : micro-entreprise, relecture des CGV, premiers rendez-vous.

## 22/12/2026 (suite 3) — Vérifier les prospects sans tableur

### Décisions
1. **La maquette attend un appel positif.** L'étape qui peut rapporter maintenant est la vérification des prospects, puis les appels.
2. **Vérification guidée : `equerre tri`.**
   - Pour chaque prospect « a_verifier », la commande donne un lien Google Maps, puis demande le téléphone et le site actuel.
   - Elle évite Excel, qui peut abîmer le fichier : encodage changé à l'enregistrement, fichier verrouillé.
3. **Nouveau statut `ecarte`** : prospect écarté avant tout contact, la raison étant notée (pas de numéro, ou déjà un site correct).
4. **Aucun numéro inventé** : après trois réponses illisibles, le prospect reste « a_verifier ».

### Fait et vérifié (dans le conteneur de développement, sous Linux)
- **Essai dans un vrai terminal**, avec un fichier imaginaire : un Entrée tapé trop tôt est ignoré, les réponses sont enregistrées, une copie du fichier d'avant est faite, et le prospect suivant reste à vérifier après `q`.
- **Tests** : seules les cases vérifiées changent ; la marque UTF-8, le séparateur et l'ordre des lignes sont gardés ; reprise après un arrêt ; ancien fichier à virgules ; fichier verrouillé ; fichier enregistré hors UTF-8 par Excel.
- **89 tests automatiques réussis**, sous Python 3.14 et 3.13.
- **Adresse du guichet unique corrigée** dans `juridique/demarrage.md` : `formalites.entreprise.gouv.fr`, sans « s ». Je n'ai pas pu ouvrir le site depuis le conteneur de développement, dont l'accès réseau est limité.

### Écrit, mais pas encore vérifié
- **`equerre tri` sur ton PC Windows** : Ctrl+clic sur le lien, enregistrement dans ton vrai fichier.

### Prochaines étapes, dans l'ordre
1. **Toi, cette semaine** : déclarer la micro-entreprise sur le guichet unique. C'est gratuit, et il faut environ 15 jours pour obtenir le SIRET : sans lui, pas de signature.
2. **Toi, cette semaine** : `uv run equerre tri`, 10 à 20 prospects par jour. **En dehors des heures de collecte FLUXES.**
3. **Toi, à partir du lundi 4 janvier** : appeler les prospects `a_contacter` avec le script de `commercial/prospection.md`.
4. **Toi et moi** : une maquette pour chaque appel positif (`equerre maquette`), puis corrections d'après les vraies réponses.

## 22/12/2026 (suite 4) — Nouveau nom : « Site pour tous »

### Décisions
1. **L'offre s'appelle « Site pour tous »**, à la place de « Site d'Équerre ». C'est ton choix.
   - Le nouveau nom s'affiche sur la page de vente, les CGV, le bon de commande et les mentions légales.
   - Il apparaît aussi en bas des sites des clients : « Réalisation : Site pour tous ». La formule « Site réalisé par Site pour tous » répétait le mot « site ».
2. **L'outil garde son nom technique `equerre`** (dossier `equerre`, commandes `uv run equerre …`).
   - Tes clients ne le voient jamais.
   - Le renommer déplacerait le dossier lors du `git pull`, mais tes fichiers privés resteraient dans l'ancien : prospects, fiches clients, identité.
3. **Logo inchangé** : une équerre, l'outil de l'artisan. Il reste cohérent avec la clientèle.

### À vérifier avant d'imprimer ou d'acheter le domaine
- [ ] « Site pour tous » sur data.inpi.fr : aucune marque identique ou proche pour des services de création de sites. C'est gratuit.
- [ ] Disponibilité de `sitepourtous.fr`. Ne l'achète qu'une fois le SIRET obtenu : en attendant, l'adresse gratuite de Cloudflare (`….pages.dev`) suffit.
- [ ] Un nom aussi courant est difficile à protéger comme marque. Il peut servir de nom commercial s'il ne gêne personne dans le même métier.
- [x] Annuaire officiel des entreprises, interrogé le 22/12/2026 : aucune entreprise ne s'appelle exactement « Site pour tous ». Cela ne remplace pas la recherche de marque à l'INPI.

### Prochaines étapes, dans l'ordre
1. **Toi, cette semaine** : `git pull`, puis `uv run equerre tri`, 10 à 20 prospects par jour, **en dehors des heures de collecte FLUXES**.
2. **Toi, cette semaine** : les vérifications d'avant création de la micro-entreprise, puis la déclaration gratuite sur le guichet unique (liste : `juridique/demarrage.md`).
3. **Toi, dès le SIRET reçu** :
   - remplir `vente/identite.toml` ;
   - mettre la page de vente en ligne gratuitement (`docs/mise-en-ligne.md`, encore jamais essayé) ;
   - créer la fiche Google gratuite de « Site pour tous ».
4. **Toi, à partir du lundi 4 janvier** : appeler les prospects `a_contacter`.
5. **Toi et moi** : une maquette pour chaque appel positif (`equerre maquette`).

## 22/12/2026 (suite 5) — `equerre tri` plus clair à l'écran

### Constaté au premier essai réel sur Windows
- La question « Téléphone (Entrée s'il n'y en a pas · q pour arrêter) » ne disait pas où trouver le numéro.
- Le seul indice était un lien à ouvrir par Ctrl+clic, une ligne plus haut.

### Corrigé
1. **Un mode d'emploi en 4 étapes** au démarrage, puis « Appuie sur Entrée pour commencer » : le temps de le lire avant que le navigateur passe devant.
2. **Google Maps s'ouvre tout seul** dans le navigateur, pour chaque prospect. Le lien reste affiché en secours (Ctrl+clic). La recherche contient maintenant le métier, pour mieux trouver une entreprise qui porte le nom de son dirigeant.
3. **L'adresse déclarée** est affichée, pour reconnaître la bonne fiche parmi plusieurs résultats.
4. **Questions plus claires** : « Numéro de téléphone vu sur Google Maps », puis « Son site, s'il en a un sur sa fiche ». Une page Facebook ou PagesJaunes compte comme un site à refaire (`n`).

### Vérifié
- 90 tests sur Python 3.14 et 3.13, dont un nouveau pour l'ouverture du navigateur, y compris quand elle échoue.
- Essai dans un vrai terminal, avec des entreprises imaginaires et un navigateur simulé : écran et enregistrement corrects.

### Pas encore vérifié
- L'ouverture réelle du navigateur sur Windows.

## 22/12/2026 (suite 6) — Test d'un deuxième marché : Djibouti

### Décision
- **Tester Djibouti sans abandonner la France.** La liste française n'est pas touchée. Si le test n'est pas concluant, on revient aux prospects français.

### Fait et vérifié
1. **Source des prospects** : Djibouti n'a pas d'annuaire public des entreprises comparable à celui de la France. On utilise donc les données ouvertes d'**Overture Maps** (version du 16/12/2026).
   - Licences ouvertes, usage commercial permis.
   - À Djibouti, les lieux viennent surtout des pages Facebook des commerces.
2. **`outils/prospects_overture.py`** : il lit seulement la zone du pays dans les 16 fichiers mondiaux (environ 60 Mo au lieu de 13 Go) et écrit `suivi/prospects-djibouti.csv`.
   - Le fichier reste sur le PC et n'est jamais envoyé sur GitHub.
   - Le script a ses propres dépendances (pyarrow) : l'outil principal reste léger.
3. **Essai réel le 22/12/2026** : 1 246 lieux lus, dont 1 128 à Djibouti.
   - **267 entreprises privées sans site indiqué**, dont 220 avec un numéro et 139 avec un e-mail.
   - Écartés :
     - 627 qui ne sont pas des entreprises privées (nature, administrations, écoles publiques…) ;
     - 181 qui ont déjà un site ;
     - 118 hors du pays ;
     - 25 doublons ;
     - 16 dont l'existence est peu probable ;
     - 10 chaînes ;
     - 2 commerces du camp militaire, inaccessibles.
4. **`equerre tri --fichier suivi\prospects-djibouti.csv`** :
   - Google Maps cherche l'entreprise à Djibouti (nom, ville, pays) ;
   - la page Facebook est affichée ;
   - le numéro déjà connu se garde avec Entrée, 0 veut dire « aucun » ;
   - les numéros à 8 chiffres (+253) sont acceptés.
   - Essayé dans un vrai terminal sur la vraie liste, avec un navigateur simulé.
5. **98 tests** sur Python 3.14 et 3.13, dont 8 nouveaux, uniquement avec des entreprises imaginaires.

### Pas encore vérifié
- L'ouverture réelle du navigateur sur Windows, et le script lancé depuis le PC.
- La part des « sans site indiqué » qui n'ont vraiment pas de site : c'est l'objet du test.

### Pas prêt, à faire seulement si le test est bon
- Le prix en francs Djibouti, un script d'appel adapté.
- Le contrat, les CGV et les mentions légales adaptés au droit de Djibouti.
- Le moyen de paiement.

Détails et critères de décision : [docs/test-djibouti.md](docs/test-djibouti.md).

## Fichiers du projet
```
equerre/
├── README.md, JOURNAL.md, pyproject.toml, uv.lock, .gitignore
├── src/equerre/        outil : cli, modele, generateur, images, horaires, themes, icones,
│   │                   metiers, modele_fiche, suivi, vente, contrat, prospects, maquette, tri, pays
│   └── gabarits/       site/ (site client), vente/ (page de vente, CGV),
│                       contrat/ (bon de commande, CGV, rétractation)
├── demos/              3 entreprises fictives (site.toml)
├── vente/              offre.toml (textes de l'offre), identite.exemple.toml, images/
├── docs/               etude-opportunites.md, mise-en-ligne.md, test-djibouti.md
├── outils/             prospects_overture.py (prospects hors de France, données ouvertes)
├── commercial/         client-ideal, prospection, processus-vente, fiche-renseignements
├── juridique/          demarrage.md, contrats.md
├── suivi/              LISEZMOI.md (les CSV réels restent sur ton PC)
├── clients/            LISEZMOI.md (les dossiers clients restent sur ton PC)
└── tests/              98 tests
```
