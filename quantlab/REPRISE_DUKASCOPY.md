# Étude Dukascopy : le gaz naturel la nuit, après les prévisions météo

## Statut : EN ATTENTE D'ACCÈS — PRIORITAIRE

**Cette étude n'est ni rejetée, ni abandonnée, ni remplacée.** Elle est arrêtée à une seule étape : les cours de nuit ne sont pas encore accessibles. Tout le reste est prêt.

- Mise en attente : 29 décembre 2026.
- Nom dans le laboratoire : batterie 5, protocole version 2, **pas encore scellé**, aucun gain calculé.
- Elle ne sera close que dans deux cas : les vrais cours de nuit de Dukascopy ont été étudiés, ou un blocage technique documenté rend l'étude impossible.

## 1. Consigne permanente

Texte donné par la personne qui possède le projet, le 29 décembre 2026, recopié mot pour mot :

> **CONSIGNE PERMANENTE — REPRISE OBLIGATOIRE DE LA RECHERCHE DUKASCOPY**
>
> Je veux que tu conserves impérativement la recherche des cours nocturnes Dukascopy comme une piste prioritaire et non abandonnée du projet FLUXES.
>
> Pourquoi cette recherche doit être poursuivie : L'analyse météorologique a produit un t-statistique de 6,92, qui reste à 6,92 même après exclusion des cinq nuits présentant un retard de disponibilité des fichiers. Les deux programmes indépendants ont également reproduit exactement 102 923 positions après correction du protocole. Cela ne prouve pas encore qu'une stratégie soit rentable, mais c'est un signal statistique suffisamment intéressant pour justifier une étude approfondie sur les vrais cours nocturnes.
>
> Ce que tu dois faire dès maintenant
>
> 1. Archive tous les travaux déjà réalisés, les résultats, les protocoles, les empreintes et les scripts nécessaires à la reprise.
> 2. Inscris clairement dans le projet que la recherche Dukascopy est EN ATTENTE D'ACCÈS, et non rejetée ou abandonnée.
> 3. Documente précisément la procédure officielle d'accès au dépôt Amazon S3, les identifiants nécessaires et les paramètres de téléchargement.
> 4. Prépare le script de téléchargement pour qu'il puisse reprendre proprement dès que les accès seront disponibles.
> 5. Conserve les règles de disponibilité des 12 fichiers météo, les contrôles de fuite temporelle et la version 2 du protocole.
> 6. Ne remplace pas cette recherche par les données CME : les deux sources doivent être étudiées séparément et leurs résultats comparés.
>
> Déclencheur de reprise : Lorsque je te communiquerai que j'ai payé et obtenu les accès nécessaires au dépôt Dukascopy, tu devras reprendre automatiquement cette recherche à l'étape exacte où elle s'est arrêtée. Tu devras alors :
>
> * Vérifier les accès sans exposer les identifiants.
> * Télécharger uniquement les données nocturnes nécessaires sur NG.
> * Contrôler leur intégrité, leurs fuseaux horaires et leurs trous de cotation.
> * Reconstituer les prix réellement accessibles après chaque publication météo.
> * Tester les entrées immédiates, différées et sur correction.
> * Intégrer les frais, spreads et slippage.
> * Effectuer les validations statistiques, hors échantillon et indépendantes.
> * Comparer les résultats avec l'étude CME.
>
> Règle de conservation : Ne supprime pas cette piste, ne la remplace pas et ne la considère pas comme terminée tant que les vrais cours nocturnes Dukascopy n'ont pas été étudiés ou qu'un blocage technique documenté ne rend pas cette étude impossible. Continue les autres recherches en attendant, mais garde cette étude en attente prioritaire.
>
> Je veux que cette consigne soit inscrite dans les fichiers permanents du projet FLUXES, dans un document de reprise et dans le journal de recherche, afin qu'une interruption ou une nouvelle session ne fasse pas perdre cette mission. Aucun achat, abonnement ou paiement ne doit être effectué sans mon intervention.

## 2. Ce qu'on sait déjà, et ce que cela veut dire

| Mesure (fonds UNG, 2017-2021) | Valeur |
|---|---|
| Mouvement de la nuit dans le sens de la nouvelle prévision, 317 nuits | t = 6,88, environ 92 points de base |
| Sans les 5 nuits où un fichier est arrivé en retard, 312 nuits | t = 6,92 |
| Même calcul avec la météo d'autres jours, 500 fois | t de 2,57 au plus |
| Années où l'effet est dans le même sens | 5 sur 5 |
| Ce qui reste après 9 h 35 à New York, avant frais | t = 1,29 |
| Le même, après frais | t = −0,57 |

- **Ce n'est pas du hasard**, et aucune fuite n'a été trouvée.
- **Mais ce t mesure une réaction, pas une prévision.** La fenêtre va de la clôture de la veille à 9 h 35 : elle contient la publication elle-même. Une partie du mouvement est donc déjà faite quand on peut entrer.
- **La question que les cours de nuit doivent trancher : que reste-t-il après la publication ?** Il faut qu'il reste au moins 10 % du mouvement pour payer les frais sur NG (16 % sur MNG), et 30 à 40 % pour le prouver avec un t de 2.
- Chance de succès écrite dans le protocole avant tout calcul : 5 à 8 %.

## 3. Où l'étude s'est arrêtée

| Étape | État |
|---|---|
| 1. Protocole version 2, relu par un contradicteur | fait |
| 2. Météo 2017-2026 et heures réelles de publication | fait, dans l'archive |
| 3. Deux programmes écrits séparément | fait : 102 923 positions identiques |
| 4. Contrôles sur cours inventés (fuites, marchés sans avantage, avantage caché, répétition du sceau) | fait, tous réussis |
| 5. Script de téléchargement, essayé sur un faux dépôt | fait : 21 contrôles réussis sur 21 |
| **6. Accès aux cours de nuit** | **EN ATTENTE : c'est ici que l'étude reprend** |
| 7. Contrôle des cours, sans aucun signal | à faire |
| 8. Protocole version 3 (partie 7), relecture, sceau | à faire |
| 9. Découverte 2017-2021, comparaison des deux programmes | à faire |
| 10. Confirmation, une seule fois, seulement s'il y a une candidate | à faire |
| 11. Comparaison avec l'étude sur le contrat du CME | à faire |

## 4. L'accès

### Ce que dit la source

- Le serveur habituel de Dukascopy refuse maintenant les programmes : une seule demande, sans déguisement, a reçu la réponse 429 et un renvoi vers la [page officielle « Historical Price Data »](https://wiki.dukascopy.com/en/development/data-export). Aucun contournement n'a été tenté, et il ne faut pas en tenter.
- La voie officielle pour les programmes est un dépôt Amazon S3 où **celui qui télécharge paie**.

| Paramètre | Valeur |
|---|---|
| Dépôt | `cfg-public-proper-wallaby` |
| Région | `eu-west-1` (Irlande) |
| Paiement | « Requester Pays » : chaque demande porte l'en-tête `x-amz-request-payer: requester` ([documentation d'Amazon](https://docs.aws.amazon.com/AmazonS3/latest/userguide/ObjectsinRequesterPaysBuckets.html)) |
| Dossier du gaz | `GASCMDUSD` (GAS.CMD/USD), à confirmer par la commande `noms GAS` |
| Bougies d'une minute | `GASCMDUSD/AAAA/MM/JJ/BID_candles_min_1.bi5` et `ASK_candles_min_1.bi5` |
| Cotations une par une | `GASCMDUSD/AAAA/MM/JJ_ticks.bi5` |
| Mois | **comptés à partir de 00** : janvier = `00`, décembre = `11` |
| Heure | UTC ; un fichier par jour UTC |
| Contenu | LZMA, puis 24 octets par bougie, gros-boutiste : secondes depuis 0 h, ouverture, clôture, bas, haut (entiers), volume (réel) |
| Prix | entier ÷ 10 000 |
| Premier jour en bougies d'une minute | 2 septembre 2012 |

La page officielle décrit les fichiers de cotations. L'emplacement des bougies vient d'un [outil public non officiel](https://pypi.org/project/fx-tick-fetch/) et de [dukascopy-node](https://github.com/Leo4815162342/dukascopy-node) ; il est identique à celui de l'ancien serveur. La commande `devis` le vérifie avant tout téléchargement.

### Identifiants nécessaires

Un **compte Amazon Web Services** (aucun compte Dukascopy), avec un moyen de paiement. Puis une clé qui ne peut **que** lire ce dépôt :

1. Console IAM d'Amazon, « Create user », sans accès à la console.
2. Sur cet utilisateur, « Add permissions », « Create inline policy », onglet JSON :

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {"Effect": "Allow", "Action": "s3:ListBucket", "Resource": "arn:aws:s3:::cfg-public-proper-wallaby"},
    {"Effect": "Allow", "Action": "s3:GetObject", "Resource": "arn:aws:s3:::cfg-public-proper-wallaby/*"}
  ]
}
```

3. « Security credentials », « Create access key ». On obtient deux valeurs : `AWS_ACCESS_KEY_ID` et `AWS_SECRET_ACCESS_KEY`.
4. Mettre une alerte de budget sur le compte (1 $ suffit).
5. **Supprimer la clé** quand le téléchargement est fini.

**Les clés ne doivent jamais être écrites dans la conversation, dans un fichier du projet ou dans ce dépôt, qui est public.** Deux endroits possibles :

- dans les réglages de l'environnement infonuagique, comme variables d'environnement, à saisir par la personne elle-même. Elles ne sont lues que par une **nouvelle session**. Elles y sont gardées en clair : d'où la clé limitée à ce seul dépôt ;
- ou sur l'ordinateur de la personne, où elle lance elle-même le script, puis joint les fichiers à la conversation. Les clés ne quittent alors jamais son ordinateur.

### Coût

Tarifs relevés en décembre 2026, à relire sur la [page d'Amazon](https://aws.amazon.com/s3/pricing/) : 0,0004 $ pour 1 000 fichiers, 0,005 $ pour 1 000 listes, 0,02 à 0,09 $ par gigaoctet.

| Ce qu'on télécharge | Fichiers | Taille estimée | Coût estimé |
|---|---|---|---|
| Bougies d'une minute, acheteur et vendeur, décembre 2016 → décembre 2021 | environ 3 200 | 30 Mo | moins de 1 centime de dollar |
| Les mêmes, janvier 2022 → octobre 2026 | environ 3 000 | 30 Mo | moins de 1 centime de dollar |

Ce sont des estimations. La commande `devis` donne la vraie taille avant tout téléchargement, et le script refuse de dépasser le plafond donné.

### Voie gratuite, sans Amazon

La [page d'export de Dukascopy](https://www.dukascopy.com/swiss/english/marketwatch/historical/) permet de télécharger à la main : GAS.CMD/USD, bougies d'une minute, heure GMT, format CSV, une fois BID et une fois ASK. Les fichiers se lisent avec `lire_export.py`. Ils se joignent à la conversation, jamais au dépôt public.

### Conditions d'utilisation

Les [conditions de Dukascopy](https://www.dukascopy.com/swiss/english/legal-pages/terms-of-use/) parlent d'un usage personnel non commercial et interdisent de redistribuer les données. Les cours ne doivent donc jamais être mis dans ce dépôt.

## 5. Reprendre : les commandes

Depuis la racine du dépôt, sur la branche de recherche. L'archive `quantlab/dukascopy/` est complète : elle a été recopiée dans un dossier vide et les contrôles y ont été relancés avec succès.

```bash
export P="$PWD/quantlab/dukascopy" OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
```

```bash
pip install numpy==2.5.5 pandas==3.1.2 scipy==1.18.1 boto3
```

Les trois fichiers de prix de contrôle ne sont pas publics. Ils sont dans l'archive privée remise à la personne, sous `labo/donnees/` : les recopier au même endroit, sous `$P`. Un fichier `.gitignore` empêche d'enregistrer par erreur un prix ou un coffre dans le dépôt public.

1. Les clés marchent-elles ? (une demande, aucune clé affichée)

```bash
python3 $P/crypto/b5/acces/telecharger_s3.py acces
```

2. Combien de fichiers, quelle taille, quel coût ? Rien n'est téléchargé.

```bash
python3 $P/crypto/b5/acces/telecharger_s3.py devis 2016-12-01 2021-12-31
```

3. Télécharger la période de découverte **seulement**. Après une coupure, relancer la même commande : elle ne reprend que ce qui manque.

```bash
python3 $P/crypto/b5/acces/telecharger_s3.py telecharger 2016-12-01 2021-12-31 --plafond-mo 200 --plafond-dollars 0.10
```

4. Tout est-il là et entier ?

```bash
python3 $P/crypto/b5/acces/telecharger_s3.py controler
```

5. Ranger par mois.

```bash
python3 $P/crypto/b5/donnees/duka.py lire 2016-12 2021-12
```

6. Contrôler les cours **sans aucun signal météo** : trous de cotation, écart acheteur-vendeur par heure, fuseau horaire (comparé au fonds UNG, semaines de changement d'heure comprises), sauts de changement d'échéance, niveau comparé au contrat NG.

```bash
python3 $P/crypto/b5/audit/cours_nuit.py 2021-12-31
```

7. Écrire la version 3 (partie 7), refaire les contrôles, la faire relire, puis poser le sceau et publier son empreinte :

```bash
COFFRE_B5=$P/crypto/b5/coffre python3 -c "import os, sys; sys.path.insert(0, os.environ['P'] + '/crypto/b5/essai'); import coffre; coffre.sceller('consigne permanente du 29 decembre 2026')"
```

**Seulement ensuite**, la découverte :

```bash
COFFRE_B5=$P/crypto/b5/coffre python3 $P/crypto/b5/essai/lancer.py decouverte
```

8. Second programme sur les mêmes cours, puis `controle/comparer.py`. La confirmation ne s'ouvre qu'une fois, et seulement s'il reste une candidate.

## 6. Règles à garder telles quelles

**Disponibilité des 12 fichiers météo.**

- Une révision additionne 12 jours prévus, donc 12 fichiers. Elle n'est connue que lorsque **le plus tardif** des 12 est en ligne.
- E0, première entrée possible : premier multiple de 5 minutes, au moins 5 minutes après cette mise en ligne.
- Avant le 1er septembre 2018, l'heure réelle est inconnue : on prend une heure prudente, 6 heures après le début de la passe (5 h 50 pour les 9 premiers jours).
- Une passe complète plus de 9 heures après son début est absente, jamais devinée.
- Pas de signal si la passe de référence n'était pas en ligne avant la nouvelle.

**Contrôles de fuite temporelle**, à relancer avant le sceau : `controle/futur.py` (tout ce qui suit l'entrée est remplacé par n'importe quoi : aucune décision ne doit changer) et `controle/fichiers.py` (la même chose, fichier par fichier, d'après les heures relevées).

**Protocole version 2** : `quantlab/dukascopy/crypto/PROTOCOLE_BATTERIE_5.md`, empreinte SHA-256 `da7810759e465c0b77c0c31d17df9d48968f8cad16e15d0d9e8ea355b9200898`. Il ne se modifie pas : la version 3 sera un nouveau fichier.

## 7. À changer dans la version 3, avant le sceau

1. **Numéros d'essai** : reprendre au premier numéro libre du registre. Les numéros 81 et suivants sont pris par la batterie 6. Recalculer le t demandé pour « retenue ».
2. **Période de confirmation** : l'étude CME regarde les mêmes signaux la nuit depuis le 31 mai 2024. Ces nuits ne seront plus neuves. La confirmation indépendante sur Dukascopy devient **3 janvier 2022 → 30 mai 2024**. Les nuits suivantes ne servent qu'à comparer les deux sources. Refaire le calcul des chances de détection.
3. **Phrase sur la météo** (partie 8) : la météo de 2022 à 2026 est maintenant téléchargée, pour la batterie 6. Les cours de nuit de Dukascopy, eux, ne le sont pas.
4. **Découverte** (partie 8) : écrire ce que la batterie 6 a regardé dans 2017-2021 (le fonds UNG, en séance).
5. **Contrôle des cours** (partie 10) et **règle de changement d'échéance du CFD** (partie 5) : à remplir après l'étape 6 ci-dessus, sans aucun signal.

## 8. Comparaison avec l'étude CME

Les deux études restent séparées : protocoles, essais et conclusions différents. L'une ne remplace pas l'autre.

| | Étude Dukascopy (batterie 5) | Étude CME (batterie 6, volet de nuit) |
|---|---|---|
| Prix | CFD du courtier, acheteur et vendeur, à la minute | vrai contrat NG, à l'heure |
| Nuits | 2017 → 2026 | 31 mai 2024 → 20 octobre 2026 |
| Force | long historique, vitesse de réaction à la minute | le vrai contrat, celui des prop firms |
| Faiblesse | ce n'est pas le prix du CME | peu de nuits, pas de détail sous l'heure |

Sur les nuits communes, comparer : la réaction par unité de surprise, la corrélation des gains trade par trade, l'écart acheteur-vendeur, les trous de cotation, et la conclusion de chacune.

## 9. L'archive

| Où | Contenu |
|---|---|
| `quantlab/dukascopy/crypto/PROTOCOLE_BATTERIE_5.md` | le protocole version 2 |
| `quantlab/dukascopy/crypto/b5/essai/` | le premier programme |
| `quantlab/dukascopy/crypto/b5/second/` | le second programme et ses choix |
| `quantlab/dukascopy/crypto/b5/acces/` | le téléchargement officiel, la lecture des CSV, leurs essais |
| `quantlab/dukascopy/crypto/b5/donnees/` | la météo par mois (NOAA, données publiques) et les heures de publication relevées |
| `quantlab/dukascopy/crypto/b5/controle/` | les contrôles et leurs sorties |
| `quantlab/dukascopy/crypto/b5/audit/` | l'explication du t de 6,88 et le contrôle des cours |
| `quantlab/dukascopy/crypto/b5/contradiction/` | la contre-lecture |
| `quantlab/dukascopy/EMPREINTES.sha256` | l'empreinte de chaque fichier |

L'archive privée, remise à la personne, contient la même chose et les trois fichiers de prix de contrôle.

## 10. Interdits

- Aucun achat, abonnement ou paiement sans intervention de la personne.
- Aucun faux navigateur, faux en-tête ou jeton pour passer la protection de Dukascopy.
- Aucune clé ni aucun cours dans ce dépôt public.
- Aucun gain calculé avant le sceau de la version 3.
