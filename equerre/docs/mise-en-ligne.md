# Mettre en ligne le site d'un client

Coût : **0 €** pour l'hébergement (offre gratuite de Cloudflare Pages), plus le **nom de domaine** du client, environ 7 à 15 € par an pour un .fr selon le bureau d'enregistrement (**à vérifier**).

Les intitulés des menus de Cloudflare changent de temps en temps. Si un bouton n'a pas exactement le nom indiqué ici, cherche le plus proche.

## Une seule fois : ton compte Cloudflare
1. Crée un compte gratuit sur dash.cloudflare.com avec ton adresse professionnelle.
2. Active la **double authentification** dans les paramètres du profil.
3. Avant le premier client, lis les conditions d'utilisation de l'offre gratuite pour un usage professionnel (**à vérifier**). L'offre gratuite accepte environ 100 projets par compte.

## Pour chaque client
1. **Vérifie la fiche**. Dans `site.toml`, mets `demo = false`, puis :
   ```
   uv run equerre verifier clients\nom-du-client
   ```
   Il ne doit rester **aucune erreur**. Le générateur refuse de produire un site en mode production s'il manque une mention obligatoire.
2. **Fabrique l'archive** :
   ```
   uv run equerre zip clients\nom-du-client
   ```
   Elle est créée dans `clients\nom-du-client\nom-du-client-site.zip`.
3. **Crée le projet sur Cloudflare** :
   1. Va dans **Workers & Pages**, clique sur **Créer**, choisis l'onglet **Pages**, puis **Importer des fichiers** (« Upload assets »).
   2. Donne au projet le nom du client (par exemple `plomberie-dupont`).
   3. Glisse le fichier `.zip`, puis clique sur **Déployer**.
   4. Le site est alors visible à l'adresse `plomberie-dupont.pages.dev`. Vérifie-le sur ton téléphone.
4. **Le nom de domaine, au nom du client** :
   1. Achète le domaine (exemple : `plomberie-dupont.fr`) chez un bureau d'enregistrement, en indiquant **l'entreprise du client comme titulaire**.
   2. Note la date d'échéance dans `suivi/ventes.csv`, colonne `renouvellement_domaine`.
   3. Pour relier le domaine au site, le plus simple est de confier le domaine à Cloudflare : dans Cloudflare, **Ajouter un domaine** (offre gratuite), puis remplace chez le bureau d'enregistrement les « serveurs de noms » par les deux adresses que Cloudflare affiche.
   4. Dans le projet Pages, ouvre **Domaines personnalisés**, puis **Configurer un domaine**. Ajoute `plomberie-dupont.fr`, puis `www.plomberie-dupont.fr`.
   5. Le certificat HTTPS est automatique. Il faut compter de quelques minutes à 24 h.
5. **Relie la fiche Google** du client à son site : le client ajoute l'adresse dans son compte Google Business Profile, ou t'invite comme gestionnaire.
6. **Contrôle final** :
   - le site s'ouvre bien en `https://` ;
   - les pages `mentions-legales` et `confidentialite` sont complètes ;
   - le téléphone se compose bien depuis un mobile.

## Mettre à jour un site
1. Modifie `site.toml` ou les photos.
2. Lance `uv run equerre zip clients\nom-du-client`.
3. Dans le projet Pages, ouvre **Déploiements** et clique sur **Créer un déploiement**. Glisse le nouveau zip.

## Si le client part
- Donne-lui son **code de transfert** du domaine : il demande ce code à son bureau d'enregistrement, ou tu le lui transmets.
- Après 12 mois, ou s'il paie le rachat avant, envoie-lui le zip du site. C'est un site statique : n'importe quel hébergeur peut l'héberger.
- Supprime le projet Pages, son dossier `clients\…`, et ses données au-delà des durées de conservation.

## Autres hébergements possibles
Netlify (dépôt par glisser-déposer) accepte aussi ce type de site et lit le même fichier `_headers`. Ses limites gratuites sont **à vérifier**. Si tu changes d'hébergeur, change aussi `hebergeur` dans `site.toml`, avec `hebergeur = "autre"` et le nom, l'adresse et le téléphone de l'hébergeur : ces informations apparaissent dans les mentions légales.
