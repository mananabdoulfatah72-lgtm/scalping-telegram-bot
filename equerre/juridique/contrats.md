# Bon de commande, CGV et rétractation

**Ces documents sont un modèle rédigé le 22/12/2026. Aucun juriste ne les a encore relus.** Fais-les relire avant la première signature :
- par un avocat ;
- ou pendant une permanence juridique de la CCI, de la CMA ou d'un barreau. Les conditions et la gratuité de ces permanences sont **à vérifier** auprès de chacune.

## Préparer le document d'un client
```
uv run equerre contrat clients\plomberie-dupont
```
La commande crée `clients\plomberie-dupont\contrat-plomberie-dupont.html` et l'ouvre dans le navigateur. Le document contient :
1. **Le bon de commande**, prérempli avec la fiche du client (nom, forme, SIRET, adresse, dirigeant, domaine) et ton identité. Ce qui manque reste en pointillés, à remplir à la main.
2. **Les conditions générales de vente** (CGV).
3. **Les informations sur le droit de rétractation et le formulaire de rétractation.**

Imprime-le en **2 exemplaires** (`Ctrl+P`), ou choisis « Enregistrer au format PDF » dans la fenêtre d'impression. Chacun signe les deux exemplaires et en garde un.

Tant que `vente\identite.toml` est incomplet (pas encore de SIRET…), le document porte un bandeau rouge « MODÈLE — NE PAS FAIRE SIGNER ».

Les mêmes CGV sont publiées sur ta page de vente, à la page `cgv.html`. La loi impose de les communiquer à tout client professionnel qui les demande (article L441-1 du Code de commerce).

## Ce que prévoient les CGV, en bref
| Sujet | Règle |
|---|---|
| Clients | Uniquement des professionnels, pour leur activité. |
| Prix | 39 €/mois ou 390 €/an, mise en service offerte. Les prix viennent de `vente/offre.toml`. |
| Première facture | Après validation du site en ligne, **jamais avant le 8e jour** suivant la signature. |
| Paiement | Virement sous 10 jours. Retard : pénalités (taux BCE + 10 points) et 40 € d'indemnité forfaitaire (art. L441-10 et D441-5 du Code de commerce). |
| Résiliation | Formule mensuelle : à tout moment, effet à la fin du mois en cours, sans frais. Formule annuelle : mois commencés décomptés à 39 €, solde remboursé. |
| Rétractation | **14 jours pour tous les clients**, quel que soit le lieu de signature : c'est un choix commercial. La loi ne l'impose que hors établissement et pour 5 salariés au plus (art. L221-3 du Code de la consommation). Rien n'est dû en cas de rétractation. |
| Nom de domaine | Au nom du client. Code de transfert remis sur simple demande. |
| Fichiers du site | Remis gratuitement après 12 mois payés, ou contre 190 € avant. Le client reçoit le droit de les utiliser et de les modifier pour sa propre activité. |
| Responsabilité | Obligation de moyens, plafonnée aux sommes payées sur 12 mois. Aucun classement Google garanti. |
| Données | Pour les visiteurs du site, tu es **sous-traitant** du client. L'annexe prévue par l'article 28 du RGPD est incluse. |
| Litiges | Droit français, recherche d'une solution amiable, possibilité de saisir le Médiateur des entreprises. |

**Changement d'offre décidé le 22/12/2026** : le « préavis d'un mois » a été remplacé par « arrêt à la fin du mois en cours ». C'est plus simple à appliquer, plus clair pour le client et plus honnête avec la promesse « sans engagement ».

## À vérifier avant la première signature
- [ ] **Texte officiel du formulaire de rétractation et des informations qui l'accompagnent.**
  - Je l'ai repris du modèle annexé au Code de la consommation, tel que je le connais.
  - Un décret du 5 janvier 2026 (n° 2026-3) a modifié ces annexes, et je n'ai pas pu lire la version en vigueur : Légifrance bloque les accès automatiques par une page anti-robot.
  - À faire, en 5 minutes :
    1. Ouvre legifrance.gouv.fr dans ton navigateur.
    2. Cherche « Annexe à l'article R221-1 » dans le Code de la consommation.
    3. Compare avec la partie « Formulaire de rétractation » du document généré, ou copie-colle-moi le texte officiel et je corrige le modèle.
- [ ] La relecture des CGV par un juriste (voir plus haut).
- [ ] Si tu n'es pas en franchise de TVA, mets `franchise_tva = false` dans `vente\identite.toml`.
- [ ] À chaque modification des CGV, change `version_cgv` dans `vente\offre.toml`.

## Pour la facture (rappel)
Chaque facture doit porter :
- les mentions de [demarrage.md](demarrage.md) ;
- la date d'échéance ;
- le taux des pénalités de retard ;
- l'indemnité forfaitaire de 40 € ;
- la mention « Pas d'escompte pour paiement anticipé ».
