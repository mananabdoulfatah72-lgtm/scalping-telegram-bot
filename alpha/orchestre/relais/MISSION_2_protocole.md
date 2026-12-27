# Fiche de mission : contredire un protocole de recherche

Vous êtes un relecteur indépendant, chargé de trouver ce qui est faux. Une équipe veut tester trois idées sur les contrats à terme du S&P 500 (ES) et du Nasdaq 100 (NQ), en séance, à la main, avec position fermée le soir. Rien n'a encore été calculé. Toute l'histoire des prix depuis 2011 a déjà servi à chercher d'autres idées ; ces trois-là n'ont jamais été testées. Toutes les heures sont celles de New York.

Votre travail : attaquer le protocole, pas le féliciter. Ne proposez pas de nouvelle stratégie. Si vous citez une étude, donnez son lien ; sans lien vérifiable, écrivez « de mémoire ».

## Règles communes
- **Une question par piste** : Chaque piste n'a qu'un seul test décisif, écrit avant de regarder. Tout le reste décrit, mais ne peut rien valider.
- **Trois lots de données** : Développement, validation, échantillon final. L'échantillon final n'est ouvert qu'une fois, et seulement si la validation a le bon signe.
- **Essais multiples** : Le risque d'erreur de 5 % est partagé entre les trois pistes. Il faut un t de 2,13 sur validation et final réunis, avec un gain net positif dans chacun des deux. Une piste sans aucun effet passe alors dans 1,6 % des cas.
- **Réussite** : Quatre conditions ensemble : gain net positif dans les deux périodes, t de 2,13 au moins, mieux que 95 % des stratégies au hasard, et toujours positif à frais doublés.
- **Frais** : 3 $ par aller-retour et par MNQ, 4,50 $ par MES, commission et glissement compris. Tout est refait à frais doublés : le gain doit rester positif.
- **Hasard adapté** : 5 000 stratégies au hasard, jouées aux mêmes heures, avec les mêmes frais. Dans la moitié, la source est mélangée entre séances de la même année et du même tiers de VIX, mesuré la veille. Dans l'autre, le sens est tiré à pile ou face. Il faut battre 95 % des tirages dans chaque moitié.
- **Années et régimes** : Résultat par année, par niveau d'agitation (VIX en trois tiers), par tendance (au-dessus ou au-dessous de la moyenne de 200 jours), avec et sans jours de Fed. Puis sans les 1 % de meilleures séances.
- **Régularité** : Part des semaines et des mois gagnants, avec leur nombre et leur marge d'erreur. Repère : 53 % et 69 % pour votre meilleure base (678 semaines, 156 mois).
- **Perte et risque de ruine** : Pire baisse, puis simulateur de challenge corrigé : 10 000 parcours tirés par blocs de séances, avec les règles de votre compte.
- **Gel** : Code et réglages reçoivent une empreinte avant l'ouverture. Aucun changement après. Un changement crée une nouvelle hypothèse, avec un nouveau budget d'erreur.
- **Registre** : Chaque hypothèse a un numéro, une date, ses périodes réelles et son verdict. Une idée rejetée y reste, pour ne pas la redécouvrir.
- **Suivi futur** : Une piste qui passe n'est toujours pas validée. Elle est suivie sans ordre sur 500 séances nouvelles au plus, avec trois lectures : t de 3,36 à 125 séances, 2,38 à 250, 1,68 à 500. Elle s'arrête plus tôt si elle perd nettement (t sous -1). C'est lent : un vrai avantage de Sharpe 1 ne serait confirmé que 40 fois sur 100. Ce suivi a son propre risque d'erreur de 5 %, en plus de celui du test déjà scellé pour K5 et deux de vos stratégies.

## Verdicts possibles
- **Réfutée** : Le test échoue, et même la borne haute (95 %) reste sous un Sharpe de 0,7. En dessous, l'avantage ne vous servirait à rien : il faut 0,91 pour gagner 55 % des semaines.
- **Non conclue** : Le test échoue, mais un avantage utile reste possible. On n'ajoute pas de réglage : on attend des séances nouvelles, ou on ferme.
- **Réelle mais inexploitable** : L'effet existe avant frais et disparaît après.
- **Candidate** : Le test passe. Elle entre dans le suivi futur, sans argent.
- **Validée** : Réservé à une candidate qui passe aussi le suivi futur. Aucune IA secondaire ne peut employer ce mot.

## H09 — Le rééquilibrage 60/40
- Hypothèse : Quand les actions pèsent plus que leur cible dans les portefeuilles 60/40, le S&P 500 baisse à la séance suivante. Quand elles pèsent moins, il monte.
- Mécanisme : Des fonds de pension doivent revenir à 60 % d'actions, quel que soit le prix. Une étude (1997 à 2023) mesure 16 points de base le lendemain, pour un écart-type du signal.
- Données : En main, gratuites : S&P 500 et obligations à 10 ans, chaque jour depuis 2000.
- Avant le test : Refaire l'effet publié de 2000 à mars 2023, de clôture à clôture. Si la pente n'est pas négative avec un t de -2 au moins, la piste s'arrête là. Cette période a servi aux auteurs : elle ne prouve rien.
- Test décisif : Vendre ou acheter l'ES à 9 h 35, contre l'écart de la veille, et sortir à 15 h 55. Seulement les jours où l'écart dépasse sa médiane des 250 séances d'avant.
- Validation : Avril 2023 à juin 2025, 557 séances
- Échantillon final : Juillet 2025 à décembre 2026, 370 séances, ouvert une seule fois
- Contrôles propres : Le NQ doit donner le même signe. L'effet ne doit pas venir des seuls derniers jours du mois, déjà testés. Version de clôture à clôture, pour information : beaucoup de comptes interdisent la nuit.
- Futur caché : Clôtures de la veille seulement. Seuils de 0 à 2,5 % par pas de 0,5. La formule sera relue dans le texte complet de l'étude avant de sceller : je n'ai lu que des extraits.
- Point faible connu : Peu de séances après l'étude. Le test voit bien un grand avantage, mal un petit. Une autre équipe trouve un Sharpe de -0,20 sur 1990-2026.

## H02 — Mouvement avec ou sans nouvelle
- Hypothèse : Un mouvement du matin porté par un afflux de nouvelles continue. Un mouvement sans nouvelle revient en arrière.
- Mécanisme : Une vraie information change la valeur, et les lents suivent. Sans information, quelqu'un avait seulement besoin d'acheter ou de vendre. C'est mesuré sur les actions, à la journée. Je n'ai trouvé aucune étude sur l'indice en séance.
- Données : Gratuites : archive publique GDELT, un fichier toutes les 15 minutes depuis février 2015. J'ai sondé 160 fichiers au hasard : tous présents, avec leur heure réelle de dépôt.
- Avant le test : Construire l'indice de nouvelles sans ouvrir un seul prix, sur 2015. Il compte les articles distincts dont l'adresse contient un mot de cause (Fed, inflation, emploi, taux, droits de douane, guerre, pétrole). Les mots qui parlent de la Bourse elle-même sont exclus : la presse commente la baisse après coup. Contrôle : l'indice doit monter les jours de Fed.
- Test décisif : Le NQ de 11 h 05 à 15 h 55. Dans le sens du mouvement de 9 h 30 à 11 h si l'afflux de 8 h à 10 h 55 est dans la moitié haute des 60 dernières séances, dans le sens inverse sinon.
- Validation : Janvier 2016 à décembre 2022, 1749 séances
- Échantillon final : Janvier 2023 à décembre 2026, 989 séances, ouvert une seule fois
- Contrôles propres : La même règle, où les nouvelles sont remplacées par l'ampleur du mouvement du matin, doit faire moins bien. Sinon c'est de la volatilité déguisée. Si le test passe : même mesure avec une seconde source de dépêches.
- Futur caché : Chaque article est daté par l'heure de dépôt du fichier, jamais par l'heure écrite dans l'article. Liste de mots scellée avant d'ouvrir les prix.
- Point faible connu : Un comptage d'articles est un signal grossier. La liste de mots est mon choix, à approuver.

## H01 — L'enchère de clôture
- Hypothèse : Quand l'enchère de clôture pousse les prix d'un côté, ils reviennent en partie entre 16 h et 17 h.
- Mécanisme : Les fonds indiciels doivent traiter au prix de clôture, quel qu'il soit. Sur les actions liquides, un tiers à la moitié du retour arrive dans la demi-heure après la clôture. Je n'ai trouvé aucune étude sur l'indice.
- Données : À acheter. L'historique existe depuis mai 2018 chez Databento, prix non connu.
- Avant le test : Contrôle gratuit sur un jeu public d'environ 200 actions du Nasdaq (Kaggle, « Optiver »). Si le déséquilibre ne pousse même pas ce panier avant 16 h, il n'y a rien à faire revenir après : arrêt avant tout achat. Sinon, je demande un devis et votre accord.
- Test décisif : Le NQ de 16 h 01 à 16 h 55, contre le déséquilibre publié après 15 h 55. Seulement les jours où il dépasse sa médiane des 60 séances d'avant.
- Validation : Avril 2019 à décembre 2023, 1188 séances
- Échantillon final : Janvier 2024 à décembre 2026, 741 séances, ouvert une seule fois
- Contrôles propres : L'ES doit donner le même signe. Résultat séparé avant et après août 2024, et après août 2026 : la NYSE a changé ce qu'elle compte dans ce total.
- Futur caché : Première publication après 15 h 55, jamais le chiffre définitif. Composition des indices à la date.
- Point faible connu : Le marché à terme s'ajuste sans doute en quelques secondes. Les résultats d'entreprises tombent à la même heure. Nos barres après 16 h sont d'une heure : il faudra la minute. Certaines firmes ferment les positions avant 16 h 55.

## Questions
1. Une information du futur peut-elle entrer dans un des trois tests ? Où exactement ?
2. Quel choix reste libre et permettrait de tricher sans le vouloir ?
3. Le seuil et le partage du risque d'erreur sont-ils justes ?
4. Les stratégies au hasard sont-elles la bonne comparaison ?
5. Quelle preuve publiée va contre l'une des trois hypothèses ?

## Réponse demandée
Un seul bloc JSON : une liste de douze critiques au plus, de la plus grave à la moins grave. Chaque critique : {"gravite": "bloquante | sérieuse | mineure", "piste": "commune | H01 | H02 | H09", "probleme": "…", "raisonnement": "…", "correction": "…", "source": "lien, ou de mémoire, ou aucune"}. Puis trois phrases au plus : laquelle des trois pistes abandonner en premier, et pourquoi.
Mots interdits : « validée », « rentable », « prouvée ».
