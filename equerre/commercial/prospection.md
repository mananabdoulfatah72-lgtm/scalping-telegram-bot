# Prospection : méthode, scripts et règles

## Règles à respecter (France, 2026)
- **Uniquement des professionnels**, contactés **à propos de leur activité** : un site internet pour leur entreprise.
- **Téléphone** :
  - appelle les numéros professionnels publiés : fiche Google, site, annuaire ;
  - pas d'automate d'appel, pas de SMS en masse ;
  - depuis le 11/08/2026, appeler un **particulier** exige son accord préalable. Nos prospects sont des entreprises, mais ne démarche jamais un particulier.
- **E-mail** :
  - autorisé sans accord préalable vers un professionnel, si le message concerne son métier ;
  - à chaque fois : dire qui tu es, et proposer un moyen simple de ne plus être contacté ;
  - un e-mail **personnalisé** à la fois, jamais d'envoi en masse.
- **Un refus est définitif** : passe le statut à `ne_pas_recontacter` dans le suivi, et ne recontacte jamais.
- **Aucune fausse promesse** :
  - jamais « premier sur Google » ;
  - jamais de fausse urgence (« offre valable aujourd'hui seulement ») ;
  - jamais de faux avis.
- **Données des prospects** :
  - ne note que des informations professionnelles ;
  - garde-les au plus 3 ans après le dernier contact ;
  - le fichier `suivi/prospects.csv` reste sur ton PC et n'est jamais envoyé sur GitHub.

## Trouver des prospects vérifiables
0. **Le plus rapide : l'outil.**
   ```
   uv run equerre prospects --metier plombier --departement 35 --apercu
   ```
   - Il interroge l'annuaire officiel et ajoute dans `suivi/prospects.csv` les artisans actifs, de 0 à 5 salariés, créés depuis au moins 2 ans.
   - Il **exclut les entreprises qui ont refusé la prospection**. Leurs données ne doivent pas servir à démarcher. Le refus apparaît de deux façons :
     - la « diffusion partielle » de l'Insee (articles R123-232-1 et A123-96 du Code de commerce) ;
     - l'opposition inscrite au registre national des entreprises (article R123-320 du Code de commerce, article 21 du RGPD).

     Lors de l'essai réel du 22/12/2026, environ **une entreprise sur trois** avait fait opposition. **Ne contacte donc jamais une entreprise trouvée ailleurs sans vérifier ce point** : sur l'annuaire en ligne, la fiche de l'entreprise l'indique.
   - Les codes d'activité changent le 1er janvier 2027 (nouvelle nomenclature NAF 2025). L'outil connaît les deux séries et choisit seul celle que l'annuaire accepte.
   - Ensuite, vérifie-les un par un, sans tableur :
     ```
     uv run equerre tri
     ```
     - Pour chaque prospect, la commande ouvre Google Maps dans ton navigateur, ou affiche le lien à ouvrir par Ctrl+clic. Elle demande ensuite le numéro et le site lus sur sa fiche. Tu consultes Google Maps toi-même, aucun robot ne le copie.
     - Elle passe le statut à `a_contacter`, ou à `ecarte` s'il n'a pas de numéro ou déjà un site correct, avec la raison dans les notes.
     - Tout est enregistré au fur et à mesure ; `q` arrête, et la fois suivante reprend où tu en étais. Une copie du fichier d'avant est gardée dans `suivi/sauvegardes/`.
   - Au premier contact, dis où tu as trouvé ses coordonnées (« l'annuaire des entreprises » ou « votre fiche Google »). C'est une obligation d'information du RGPD (article 14). Si la personne ne veut plus être contactée, passe-la en `ne_pas_recontacter`.
1. **Annuaire officiel** : [annuaire-entreprises.data.gouv.fr](https://annuaire-entreprises.data.gouv.fr).
   - Cherche par métier et par commune. Exemples : « plombier Bruz », « électricien Cesson ».
   - L'annuaire confirme que l'entreprise est **active**, avec son SIRET et sa date de création.
2. **Google Maps**, consulté à la main : cherche « plombier » autour d'une commune.
   - Ouvre chaque fiche et note celles **sans bouton « Site Web »** ou avec un site vieillissant.
   - Ne copie pas Google Maps avec un robot : c'est interdit par ses conditions d'utilisation.
3. Note chaque prospect dans `suivi/prospects.csv` avec la source et le statut `a_contacter`.

Objectif de la première semaine : **30 prospects notés, 3 maquettes préparées**.

## La maquette personnalisée : ton meilleur argument
1. Pour un prospect intéressé, prépare la fiche en une commande, avec son SIREN noté dans `suivi/prospects.csv` :
   ```
   uv run equerre maquette 123456789
   ```
   - Elle reprend ses **informations publiques** de l'annuaire officiel et le téléphone que tu as noté.
   - Relis les textes proposés et corrige les accents.
   - Si l'annuaire indique une **opposition à la prospection**, la commande te prévient : ne continue que si c'est l'entreprise qui t'a demandé la maquette.
   - Entreprise absente de l'annuaire : `uv run equerre nouveau clients/nom-du-prospect --metier plombier`, puis remplis la fiche à la main.
2. Laisse `demo = "maquette"` : le site porte alors un bandeau « Maquette », n'est pas indexé par Google, et ses liens d'appel sont désactivés.
3. Montre-la **sur ton téléphone**, en face à face, ou envoie des captures d'écran. **Ne publie jamais une maquette** à une adresse publique comme si c'était son site.
4. S'il ne donne pas suite, **supprime la maquette**.

## Script téléphone (2 minutes)
> Bonjour, [prénom] [nom], je crée des sites internet pour les artisans du secteur de [commune]. Je vous appelle parce que j'ai vu votre fiche Google, avec de bons avis, mais sans site internet. Je ne vous dérange pas plus de deux minutes ?
>
> *(Si oui)* Aujourd'hui, quand quelqu'un vous recommande, la personne vous cherche sur son téléphone. Je vous propose de vous préparer gratuitement une maquette de votre site, avec vos services et votre secteur. Vous la regardez, et si elle vous plaît, on la met en ligne : 39 € par mois, sans engagement, rien à payer avant. Ça vous dit que je vous la prépare ?
>
> *(Si oui)* Parfait. Quels sont vos trois services principaux ? Jusqu'où vous déplacez-vous ? Je vous la montre jeudi : je passe vous voir ou je vous l'envoie ?

Fin d'appel, toujours :
- note le résultat dans le suivi ;
- fixe la date de la prochaine action.

## Script de visite (atelier ou commerce)
> Bonjour, je suis [prénom], je fais des sites internet pour les artisans d'ici. Je ne viens pas vous faire signer quoi que ce soit aujourd'hui. Je vous laisse ma carte, et si vous voulez, je vous prépare une maquette gratuite de votre site pour la semaine prochaine.

## E-mail (un par un, personnalisé)
Objet : Une maquette de site pour [Nom de l'entreprise] ?

> Bonjour [Madame/Monsieur Nom],
>
> Je crée des sites internet pour les artisans du secteur de [commune]. En consultant votre fiche Google, j'ai vu vos avis clients, mais pas de site internet.
>
> Je peux vous préparer gratuitement une maquette avec vos services et vos communes d'intervention. Si elle vous plaît, la mise en ligne coûte 39 € par mois, sans engagement, et rien n'est payé avant la mise en ligne.
>
> Exemples de sites : [lien vers votre page de vente, rubrique exemples]
>
> Je peux vous appeler en fin de journée cette semaine ?
>
> [Prénom Nom] — Site pour tous — [téléphone]
>
> *Vous ne souhaitez plus recevoir de message de ma part ? Répondez simplement « stop » : je ne vous recontacterai plus.*

## Relance (une seule, 5 à 7 jours après)
> Bonjour, je reviens vers vous au sujet de la maquette de site pour [entreprise]. Voulez-vous que je vous la prépare, ou préférez-vous que je ne vous recontacte pas ? Les deux me vont très bien.

## Réponses aux objections
| Il dit | Tu réponds |
|---|---|
| « J'ai assez de travail. » | Tant mieux. Le site sert aussi à choisir vos chantiers : ceux qui vous trouvent voient ce que vous faites et où vous intervenez. Et vous ne payez rien avant d'avoir vu le résultat. |
| « Je n'ai pas le temps. » | Il me faut 15 minutes de votre temps. Je m'occupe du reste. |
| « Les sites, c'est une arnaque. » | Je comprends, certains contrats engagent pour 4 ans. Chez moi : pas de durée minimale, rien à payer avant la mise en ligne, et le nom de domaine est à votre nom. |
| « Facebook me suffit. » | Facebook est utile, mais vous n'y êtes pas chez vous, et beaucoup de clients n'y vont pas. Le site renvoie vers votre page Facebook : les deux se complètent. |
| « C'est trop cher. » | 39 € par mois : un seul chantier trouvé grâce au site le rembourse pour l'année. Et vous pouvez arrêter quand vous voulez. |
| « Mon neveu peut me le faire. » | Très bien ! Vérifiez juste qu'il pense aux mentions légales, au médiateur de la consommation et à l'affichage sur téléphone. Si un jour il n'a plus le temps, je suis là. |
