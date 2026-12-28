"""Textes du rapport du laboratoire. Les nombres tires des fichiers de calcul sont ecrits {ainsi} et remplis par rapport.py."""

# ---------------------------------------------------------------- mots
MOTS = [
    ("Sharpe", "Gain moyen rapporté aux secousses, sur un an. 0 : rien. 1 : bon. 2 : très rare."),
    ("t, t avant frais, t net", "Distance au hasard. Sous 2, rien n’est prouvé. Au-dessus de 3, c’est sérieux. Négatif, la règle perd. « Net » : après frais."),
    ("Point de base (pb)", "0,01 %. Sur une position de 60 000 $, 1 pb vaut 6 $."),
    ("Hors échantillon", "Des séances que la règle n’a jamais vues quand elle a été choisie."),
    ("Puissance", "La chance qu’un test repère un avantage qui existe vraiment. Si elle est faible, un échec n’apprend rien."),
    ("Lecture favorable, lecture prudente", "Favorable : une règle de firme que je n’ai pas trouvée est supposée absente. Prudente : on ne compte qu’un seul retrait par compte financé."),
    ("Micro (MNQ, MCL, MGC…)", "Le petit contrat, en général dix fois plus petit que le contrat normal (NQ, CL, GC…)."),
    ("Drawdown, profit factor, payout", "La pire baisse depuis un sommet. Le total des gains divisé par le total des pertes. Un retrait versé par la firme."),
    ("Zone de bruit, C inverse, K5, FLUXES, confluences", "Vos projets existants. Ils servent de référence et ne sont pas modifiés."),
    ("Positions ouvertes, contrat perpétuel", "Le nombre de contrats encore en cours. Un contrat crypto sans date de fin, souvent joué avec un gros levier."),
    ("Gamma", "Un effet des options : il oblige leurs vendeurs à acheter ou à vendre quand le prix bouge."),
    ("5e centile", "Le niveau sous lequel on ne trouve que 5 % des valeurs passées."),
]

# ---------------------------------------------------------------- lecons
LECONS = [
    ("Le prix passé des indices américains est épuisé.", "{n_pr_ia} idées et {x_pr_ia} expériences l’ont interrogé. Une combinaison de plus relit la même information."),
    ("Des effets réels existent, mais plus petits que les frais.", "L’élan de fin de séance se voit sur le pétrole, l’or, le gaz et les obligations, mais il ne paie pas les frais. Dans notre dernière série : 0,2 à 6 points de base gagnés, 2 à 9 dépensés. Sur l’argent, il dépassait les frais les jours de grand mouvement, puis il a disparu sur les années jamais vues."),
    ("Ce qui est publié s’use.", "La hausse avant les annonces de la Fed a presque disparu après 2015."),
    ("L’agitation se prévoit, la direction non.", "Savoir que la séance sera agitée aide à régler la taille, pas à choisir le sens."),
    ("Trop peu de séances ne prouve rien.", "Avec 131 séances de flux d’ordres, un bon avantage passerait inaperçu."),
    ("Un seul bon avantage ne suffit pas.", "Vos meilleures bases ont un Sharpe de 1 à 1,4, mais sur des séances déjà vues, et tout vient de l’élan du Nasdaq. Il faut plusieurs petits avantages qui ne se ressemblent pas."),
    ("Les règles du compte transforment l’avantage.", "Le même avantage gagne ou perd de l’argent selon la firme. C’est mesuré en partie 7."),
]

# ---------------------------------------------------------------- 1. familles
# (groupe, [(famille, code ou texte de comptage, mecanisme, constat, etiquette)])
FAMILLES_R = [
    ("A. Approches quantitatives classiques", [
        ("Suivi de tendance", "A1", "Les gros acteurs mettent des jours ou des semaines à changer leurs positions. Le prix suit leur lenteur.", "En séance, c’est épuisé. Sur des semaines et beaucoup de marchés, l’effet est connu, mais il faut garder la nuit : presque aucun compte ne le permet.", "Épuisée"),
        ("Retour à la moyenne", "A2", "Celui qui doit traiter tout de suite paie celui qui accepte d’attendre.", "Un marché contre lui-même, c’est épuisé. Plusieurs marchés comparés entre eux, jamais fait : c’est LAB-01.", "À rouvrir autrement"),
        ("Arbitrage statistique", "A3", "Un gros ordre touche un marché et pas son voisin. L’écart se referme ensuite.", "Paires et portage rejetés. LAB-01 en est une forme nouvelle. Les écarts entre échéances durent des semaines, donc ils attendent un compte qui permet la nuit.", "À rouvrir autrement"),
        ("Élan (momentum)", "A4", "Les retardataires achètent ce qui vient de monter.", "Réel avant frais en fin de séance, nul après. L’argent a en plus échoué au contrôle final.", "Épuisée"),
        ("Cassure de volatilité", "A5", "Une sortie franche de la zone habituelle annonce parfois une journée à sens unique.", "C’est votre meilleure base, la zone de bruit. Elle reste la référence à battre. La fouiller encore n’apprendrait rien.", "Épuisée, sert de référence"),
        ("Heures et dates régulières", "A6", "Certains fonds traitent à heure fixe, quel que soit le prix.", "Heures, jours et dates du Nasdaq : épuisé. Le reste de l’idée vit dans les flux obligés, plus bas.", "Épuisée"),
        ("Régimes de volatilité", "A7", "Une période agitée en annonce une autre.", "C’est vrai, et votre prévision d’agitation le confirme. Mais elle ne donne pas le sens. On la garde pour régler la taille.", "Outil"),
    ]),
    ("B. Carnet et flux d’ordres", [
        ("Déséquilibre du carnet et microprix", "B1", "S’il y a plus d’acheteurs que de vendeurs en attente, le prochain petit mouvement va plus souvent vers le haut.", "Mesuré sur 23 séances de l’ES : un vrai signal avant frais, mais plus petit qu’un tick. Après frais, −2,2 ticks par trade (t −18,9). Les études disent pareil : le signal vit {lien_carnet}. Il peut servir à mieux entrer, pas à gagner seul.", "Close"),
        ("Absorption", "B2", "Un gros acteur encaisse les ordres sans laisser bouger le prix. Quand il a fini, le prix part.", "Rejetée avec des règles simples. La version de FLUXES attend encore ses séances.", "En cours, FLUXES"),
        ("Flux d’ordres agressif", "B3", "Un gros ordre est découpé en morceaux. Les premiers annoncent les suivants.", "Suivre le flux à la minute : rejeté. Le delta de 30 minutes, déjà dans votre robot, reste incertain. FLUXES continue.", "En cours, FLUXES"),
        ("Liquidité et profondeur du marché", "B4", "Quand les ordres en attente se retirent, un petit ordre déplace beaucoup le prix.", "Jamais jugée : 15 séances au plus de carnet à dix niveaux, et seulement sur l’ES. Chaque séance non enregistrée est perdue.", "Donnée manquante"),
        ("Théorie des enchères", "B5", "La clôture est une vraie enchère, avec des volumes obligés.", "La règle des 80 % n’a rien donné (885 trades, t +0,35). Reste l’enchère de clôture elle-même, dont la donnée est payante.", "Donnée manquante"),
    ]),
    ("C. Apprentissage automatique", [
        ("XGBoost", "2 idées", "Un modèle n’a pas d’avantage à lui. Il lit mieux l’information qu’on lui donne, rien de plus.", "Essayé sur le prix passé : t 3,61 sur 2014-2026, mais 1,49 depuis 2023, et l’année 2020 fait la plus grande part du gain. Il ne passe que la correction de ses 10 essais, pas celle de tous les nôtres : incertain.", "Incertaine"),
        ("LightGBM et forêts aléatoires", "aucune expérience", "Même mécanisme que XGBoost.", "Sur les mêmes prix, ils rediraient la même chose. Je les réserve à une information nouvelle (LAB-05, étape 1).", "Plus tard"),
        ("Modèles de Markov cachés", "aucune expérience", "Le marché alterne des périodes calmes et agitées, qui durent.", "Les études y voient un moyen de {lien_regime}, sur des semaines. Aucun gain net trouvé en séance.", "Outil, plus tard"),
        ("Classification probabiliste", "4 idées", "Donner une probabilité plutôt qu’un oui ou un non.", "98 modèles et 828 régressions sur une centaine de mesures (prix, autres marchés, options, positions, sentiment) : aucun retenu.", "Épuisée"),
        ("Modèles séquentiels (réseaux de neurones)", "2 idées", "L’ordre des événements compterait autant que les événements.", "Notre essai : 974 trades, le bon sens 46,5 % du temps. Une étude de 2026 trouve {lien_reseau}. Pas justifié aujourd’hui.", "Pas justifiée"),
    ]),
    ("D. Événements", [
        ("Annonces économiques", "D1", "Le chiffre surprend et tout le monde doit se replacer d’un coup.", "Aucune étude solide trouvée ne montre un mouvement qui dure après la première minute. Trop rapide pour nous.", "Épuisée"),
        ("Fed (FOMC)", "15 expériences", "Peu d’acteurs veulent porter le risque avant l’annonce. Ceux qui le portent seraient payés.", "11 essais rejetés sur 15, filtres compris. La hausse d’avant annonce a {lien_fed}.", "Épuisée"),
        ("Inflation (CPI)", "aucune expérience", "Des sources publiques voient parfois la surprise avant les économistes.", "Étudiée (LAB-08) puis écartée avant test : environ 160 annonces, trop peu pour conclure.", "Écartée avant test"),
        ("Emploi (NFP)", "1 idée", "Prime de risque avant le chiffre.", "318 trades la nuit d’avant l’emploi et l’ISM, t +0,57 : rien.", "Close"),
        ("Texte des nouvelles", "D2", "Une nouvelle écrite demande du temps pour être comprise.", "Zéro expérience à ce jour. Deux tests sont scellés et attendent votre feu vert.", "Scellée, en attente"),
        ("Flux institutionnels", "D3", "Des fonds doivent acheter ou vendre à date fixe, même à mauvais prix.", "Cinq idées sur huit n’ont jamais été jugées. Le test 60/40, scellé, en est la prochaine étape.", "Scellée, en attente"),
        ("Relations entre marchés", "D4", "Une information touche d’abord un marché, puis les autres.", "Entre ES, NQ et bitcoin, c’est rejeté. Deux versions nouvelles : LAB-01 et LAB-05.", "À rouvrir autrement"),
    ]),
    ("E. Ce que votre liste ne contenait pas", [
        ("Information physique", "aucune expérience", "Le froid, les stocks et l’électricité font la demande de gaz. Le prix suit.", "LAB-04, et LAB-10 et LAB-11 en complément. Aucune de vos 177 idées n’a jamais utilisé cette source.", "Nouvelle"),
        ("Positions forcées en crypto", "aucune expérience", "Un compte à levier est fermé de force, sans regarder le prix.", "LAB-02. Les positions ouvertes du bitcoin sont publiques depuis 2020 et jamais lues dans le projet.", "Nouvelle"),
        ("Les actions avant l’indice", "1 idée voisine", "Une information touche d’abord quelques actions, puis l’indice.", "LAB-05. L’idée voisine comptait seulement les hausses et les baisses du matin.", "Nouvelle"),
        ("Écart de prix entre deux bourses", "aucune expérience", "Un gros acheteur américain pousse d’abord la bourse américaine.", "LAB-03, en réserve : aucune étude sérieuse trouvée.", "Réserve"),
        ("Repondération des matières premières", "aucune expérience", "Chaque janvier, les fonds indiciels doivent revenir aux nouveaux poids.", "LAB-07, à observer sans argent du 8 au 14 janvier 2027.", "Observation"),
        ("Obligations : fin de mois et adjudications", "2 idées voisines", "Des fonds et des banques doivent acheter à une heure connue.", "LAB-06 et LAB-12. L’effet est documenté, mais trop petit après frais, ou il demande de garder la nuit.", "Trop petit seul"),
        ("Fonds à effet de levier", "1 idée voisine", "Ils doivent acheter après une hausse et vendre après une baisse, avant la clôture.", "LAB-09, écartée : le flux est {lien_levier}, et c’est le même pari que l’élan de clôture.", "Écartée avant test"),
        ("Portage et courbe des échéances", "2 idées", "Les producteurs paient pour se couvrir.", "Bons chiffres publiés, mais sur des semaines et avec beaucoup de marchés.", "Réserve"),
        ("Peur des aléas (gel, ouragan)", "aucune expérience", "La peur fait monter les prix trop haut.", "Effet publié sur un grand panier de matières premières, gardé longtemps. Pas adapté à un compte fermé chaque soir.", "Réserve"),
        ("Prime des options à zéro jour", "2 idées voisines", "Les acheteurs d’options paient une assurance trop cher.", "La prime est {lien_options} et les pertes rares sont énormes : incompatible avec une perte maximale serrée.", "Écartée avant test"),
        ("Panier de petits avantages", "méthode", "Plusieurs petits avantages indépendants se renforcent.", "Dix avantages de Sharpe 0,4 sans lien valent un Sharpe de 1,3. C’est la vraie destination du programme.", "Méthode"),
        ("Forme des gains adaptée au compte", "méthode", "Une firme ne paie pas l’avantage, elle paie un chemin : tant de jours gagnants, pas de grosse journée isolée.", "À régler seulement après avoir prouvé un avantage, jamais avant.", "Méthode"),
    ]),
]
LIENS_FAM = {
    "lien_carnet": ("quelques secondes à 30 secondes", "https://dspace.cuni.cz/handle/20.500.11956/213492"),
    "lien_regime": ("réduire le risque", "https://arxiv.org/html/2402.05272v3"),
    "lien_reseau": ("un Sharpe de 0,54 contre 0,52 pour un simple panier à parts égales", "https://arxiv.org/html/2607.00475v1"),
    "lien_fed": ("presque disparu après 2015", "https://pmc.ncbi.nlm.nih.gov/articles/PMC7525326/"),
    "lien_levier": ("déjà devancé par d’autres", "https://arxiv.org/pdf/2608.03703"),
    "lien_options": ("minuscule", "https://hulltactical.com/2026/07/08/0dte-options-tiny-edge-huge-distribution/"),
}

# ---------------------------------------------------------------- 3. donnees
DONNEES = [
    ("Futures à l’heure, 41 marchés", "LAB-01", "En main", "Mai 2024 à octobre 2026 : 596 séances communes."),
    ("Fonds cotés toutes les 5 minutes", "Contrôle de LAB-01, LAB-04", "En main", "Depuis 2016, mais seulement de 9 h 30 à 16 h."),
    ("Dix plus grosses actions du Nasdaq, par demi-heure", "LAB-05, étape 0", "En main", "2016 à septembre 2026. Choisies après coup : ce biais sera signalé."),
    ("Cinquante actions toutes les 5 minutes", "LAB-05, étape 1", "Gratuit, votre accord nécessaire", "Le robot de collecte du projet peut les prendre. Elles ne doivent jamais aller dans le dépôt public."),
    ("Positions ouvertes et financement du bitcoin", "LAB-02", "Gratuit, accès vérifié", "Archive publique de Binance, depuis 2020, toutes les 5 minutes."),
    ("Prévisions météo d’origine", "LAB-04", "Gratuit, accès vérifié", "Archive publique américaine depuis 2017. Environ 5 à 10 Go."),
    ("Poids officiels des indices de matières premières", "LAB-07", "Gratuit", "{lien_poids}."),
    ("Carnet du NQ et de l’ES", "Liquidité, qualité d’entrée", "À enregistrer", "Le carnet passé ne s’invente pas. L’ES est enregistré depuis le 4 décembre 2026, pas le NQ."),
    ("Enchère de clôture", "Théorie des enchères", "Payant, prix à demander", "Pas maintenant."),
    ("Contrats ouverts par prix d’exercice", "Murs d’options", "Payant, environ 119 $", "Pas maintenant."),
    ("NQ à la minute, 1999 à 2010", "Vérifier vos stratégies actuelles sur des années jamais vues", "Payant, 79 à 220 $", "Utile, mais c’est votre décision."),
    ("Chiffres attendus des annonces, datés", "LAB-08", "Introuvable gratuitement", "Une raison de plus pour l’écarter."),
]

# ---------------------------------------------------------------- 4. logiciels
LOGICIELS = [
    ("Python scientifique (ce que nous avons)", "Tous les tests, les corrections pour essais multiples, le simulateur de comptes.", "Pas de vraie file d’attente du carnet sans données de carnet.", "Gratuit", "On garde"),
    ("Quantower Algo", "Exécution et enregistrement avec Rithmic. Vos robots sont écrits pour lui.", "{lien_qt_tests}. {lien_qt_carnet}.", "Licence actuelle non trouvée", "On garde pour l’exécution"),
    ("Sierra Chart ACSIL", "{lien_sc_carnet}, historique téléchargeable.", "Rang dans la file {lien_sc_file}. Durée de l’historique : deux sources se contredisent (90 jours ou 9 mois).", "{lien_sc_prix} avec Rithmic, bourse en plus", "Seulement si le carnet devient une piste sérieuse"),
    ("NinjaTrader Strategy Analyzer", "{lien_nt_marche}.", "Remplissage {lien_nt_barres}. Rien contre les essais multiples.", "99 $ par mois ou 1 499 $, prix rapportés", "Inutile pour nous"),
    ("QuantConnect LEAN", "Historique de futures depuis 2009, dans leur nuage.", "{lien_qc}, donc pas de passage vers la plupart des firmes.", "Offre payante en local, montant non trouvé", "Inutile pour nous"),
    ("hftbacktest (bibliothèque Python)", "{lien_hft} : file d’attente et délais.", "Il faut nos propres enregistrements.", "Gratuit", "À ajouter quand le carnet sera enregistré"),
]
LIENS_LOG = {
    "lien_qt_tests": ("Les tests se font sur barres ou sur ticks", "https://help.quantower.com/quantower/quantower-algo/backtest-and-optimize"),
    "lien_qt_carnet": ("Le test sur carnet est seulement prévu", "https://www.quantower.com/roadmap"),
    "lien_sc_carnet": ("Lit la profondeur du carnet", "https://www.sierrachart.com/index.php?page=doc%2Fc_ACSILDepthBars.php"),
    "lien_sc_file": ("seulement estimé", "https://www.sierrachart.com/index.php?page=doc%2FTradeSimulation.php"),
    "lien_sc_prix": ("36 $ par mois", "https://www.sierrachart.com/?l=doc%2FPackages.php"),
    "lien_nt_marche": ("Validation glissante intégrée", "https://host1.ninjatrader.com/support/helpGuides/nt8/walk_forward_optimize_a_strate.htm"),
    "lien_nt_barres": ("reconstruit à partir des barres", "https://static.ninjatrader.com/support/helpGuides/nt8/understanding_historical_fill_.htm"),
    "lien_qc": ("Ni Rithmic ni Tradovate dans leur liste", "https://www.quantconnect.com/brokerages"),
    "lien_hft": ("Rejoue le carnet ordre par ordre", "https://pypi.org/project/hftbacktest/"),
}

# ---------------------------------------------------------------- 5. IA et agents
SKILLS = [
    ("Deep Research", "Utilisée", "Cinq recherches sur les familles, quatre sur les firmes, une sur les logiciels."),
    ("Statistical Analysis", "Utilisée", "Critères, seuils et puissance des douze hypothèses."),
    ("Data Analysis", "Utilisée", "Sa liste de contrôle, appliquée à ce rapport et au classeur."),
    ("Scientific Coding", "Utilisée", "Simulateur de comptes : aucune valeur cachée, arrêt à la première erreur."),
    ("Data Visualization", "Utilisée", "Les trois graphiques de la page, couleurs vérifiées par programme."),
    ("Excel", "Utilisée", "Le classeur, avec ses formules vivantes."),
    ("Code Review", "Installée, pas utilisée cette fois", "J’ai préféré plus fort : un second simulateur, écrit à part sans voir le premier."),
    ("Machine Learning (14 compétences)", "Installées, pas utilisées", "Aucun modèle n’est entraîné avant votre accord. Elles serviront pour LAB-05."),
    ("Économétrie, finance quantitative, microstructure", "N’existent pas", "Recherche faite, aucun résultat. Je les remplace par des bibliothèques Python reconnues."),
]
AGENTS = [
    ("Chercheur d’hypothèses", "5 missions", "43 pistes, chacune avec ses preuves et ses contre-preuves."),
    ("Chercheur de firmes et de logiciels", "5 missions", "Règles, prix et conditions, avec lien et date."),
    ("Développeur", "1 mission", "Second simulateur indépendant. Sur 120 comparaisons, aucun désaccord hors du hasard du tirage."),
    ("Statisticien, chargé de réfuter", "1 mission", "Douze remarques sur mes fiches, toutes vérifiées, fiches corrigées. Six pistes proposées à l’abandon."),
    ("Auditeur", "{audit_missions}", "{audit_texte}"),
    ("Décision", "moi seul", "Aucun autre agent ne peut déclarer une piste validée."),
]
AUTRES_IA = [
    ("ChatGPT", "Pas connecté. Aucun connecteur trouvé.", "Une clé payante, {lien_gpt}, et l’accès réseau à leur site.", "Second avis pour réfuter une hypothèse."),
    ("Gemini", "Pas connecté. Leur site est joignable d’ici.", "Une clé à votre nom. {lien_gemini}.", "Même rôle."),
]
LIENS_IA = {
    "lien_gpt": ("facturée à part de l’abonnement ChatGPT", "https://www.nops.io/blog/openai-api-pricing/"),
    "lien_gemini": ("En formule gratuite, Google peut utiliser vos textes", "https://ai.google.dev/gemini-api/docs/pricing"),
}

# ---------------------------------------------------------------- 7. etapes
ETAPES = [
    ("Backtest rentable", "Oui, plusieurs", "Aucun ne reste solide une fois comptés tous nos essais."),
    ("Challenge réussi", "0 réel", "Seulement des simulations."),
    ("Compte financé", "0 réel", "Seulement des simulations."),
    ("Payout simulé", "Oui, dans ce modèle", "Sur des gains inventés, pour comparer les firmes. Ce n’est pas une prévision."),
    ("Payout réellement encaissé", "0 $", "La seule ligne qui compte. La feuille « Suivi réel » du classeur l’attend."),
]

# ---------------------------------------------------------------- 9. criteres
PORTES = [
    ("0. Mécanisme", "Qui paie, et pourquoi il continuera. Différence écrite avec les 177 idées passées.", "Pas de mécanisme, ou idée déjà faite : pas de test."),
    ("1. Données et puissance", "Données datées, licence claire, chance de conclure calculée avant.", "Un échec n’apprendrait rien : pas de test."),
    ("2. Protocole scellé", "Règle, marchés, dates, frais et seuil écrits, puis empreinte.", "Un changement après coup devient un nouvel essai, compté."),
    ("3. Effet avant frais", "Arrêt rapide et bon marché.", "t inférieur à 1 : piste arrêtée."),
    ("4. Effet après frais", "Réglages appris sur le passé seulement, année après année. t au-dessus du seuil du budget d’erreur.", "Sous le seuil : rejetée."),
    ("5. Hasard", "Mêmes séances, même nombre de trades, signal mélangé.", "Ne bat pas 95 % des tirages : rejetée."),
    ("6. Robustesse", "Frais doublés, entrée retardée, réglages voisins, sans les meilleures séances, même signe chaque année.", "Un seul de ces points fait tout tomber : rejetée."),
    ("7. Suivi sans argent", "Séances futures, jamais vues. C’est la seule vraie preuve.", "Résultat contraire : rejetée."),
    ("8. Challenge simulé", "Chaque tentative avec sa propre perte maximale, comparée au hasard sous les mêmes règles.", "Retraits attendus inférieurs aux coûts en lecture prudente : pas de challenge."),
    ("9. Votre décision", "Aucun achat et aucun ordre sans votre accord.", ""),
]
VERDICTS = [
    ("Rejetée", "Elle tombe à une porte. Elle reste au registre pour ne pas être redécouverte sous un autre nom."),
    ("À suivre sans argent", "Elle passe les portes 0 à 6. Ce n’est pas une stratégie validée. Un t de 3,7 ou plus la rend prioritaire, sans la dispenser du suivi."),
    ("Solide", "Elle passe aussi le suivi futur, sur des séances jamais vues. Jamais sur le passé seul."),
]
METHODE = [
    ("Définir le mécanisme économique", "Porte 0"), ("Vérifier les données disponibles", "Porte 1"), ("Définir les conditions avant le test", "Porte 2"),
    ("Mesurer les coûts réels", "Portes 3 et 4 : frais mesurés sur 3 ans pour chaque marché"), ("Effectuer les validations temporelles", "Porte 4"), ("Contrôler la sélection et les essais multiples", "Porte 4 : budget d’erreur"),
    ("Comparer à une référence aléatoire", "Porte 5"), ("Tester la robustesse", "Porte 6"), ("Suivi prospectif sans argent réel", "Porte 7"),
]

# ---------------------------------------------------------------- 10. plan
PLAN = [
    ("1", "LAB-01, nuit contre jour entre matières premières", "Lire l’étude en entier, sceller la règle, vous la montrer, puis tester.", "Je vous remets le rapport avant de continuer."),
    ("2", "LAB-05, étape 0, les actions avant l’indice", "Sceller, vous montrer la règle, puis un seul modèle, jugé hors échantillon.", "Si elle passe : votre accord pour collecter 50 actions."),
    ("3", "LAB-02, positions forcées du bitcoin", "Compter d’abord les épisodes. Moins de 150 : arrêt sans test. Sinon, sceller, vous montrer la règle, puis tester.", "Bilan de la première vague."),
    ("4", "LAB-04, météo et gaz", "Mesurer d’abord si le gaz a déjà réagi avant 9 h.", "Presque toute la réaction avant 9 h : on arrête cette piste."),
    ("5", "Panier", "Assembler seulement ce qui est passé, avec les briques LAB-06 et LAB-10.", "Suivi sans argent."),
    ("6", "Compte", "Choisir la firme et la taille avec le modèle de la partie 7.", "Votre décision, jamais la mienne."),
]
PARALLELE = [
    ("Avant le 8 janvier 2027", "LAB-07 : écrire et sceller les sens attendus, puis seulement regarder.", "Un exercice sans argent. Passé cette date, il faut attendre un an."),
    ("8 janvier au 9 mars 2027", "FLUXES : premiers verdicts possibles de vos configurations et des quatre confluences.", "Rien n’est modifié. Il faut seulement enregistrer chaque séance."),
    ("Vers le 24 mars 2027", "Première lecture du suivi de K5 et des versions de la zone de bruit.", "Déjà prévu, rien à faire."),
    ("Quand vous voudrez", "Test 60/40, puis les deux tests sur les nouvelles.", "Scellés le 28 décembre 2026, avec leur propre budget d’erreur. Ils n’attendent que votre feu vert."),
]

LIMITES = [
    "<b>Règles des firmes.</b> J’ai lu des extraits de leurs pages d’aide, pas les pages entières. {inconnues} règles restent introuvables sur les {offres} offres calculées. Avant tout achat, il faut relire la page officielle le jour même.",
    "<b>Votre pays.</b> Certaines firmes n’acceptent pas toutes les régions. {lien_pays} a changé ses conditions pour certaines régions le 15 décembre 2026. À vérifier par vous.",
    "<b>Études.</b> Ce sont aussi des extraits. Chaque étude sera lue en entier avant de sceller un test. Le site de celle de LAB-01 m’est fermé : il faudra m’envoyer le PDF, ou autoriser son adresse dans les réglages réseau.",
    "<b>Modèle économique.</b> Il joue un trade par séance, avec des gains inventés. L’argent encore dans les comptes à la fin de l’année est compté comme perdu. Les impôts ne sont pas comptés.",
    "<b>Chances données pour chaque piste.</b> C’est un jugement écrit avant les tests, pas une mesure.",
    "<b>Classement des 177 idées.</b> Fait à la main, une ligne par idée. Les totaux sont vérifiés, les frontières entre familles restent discutables.",
]
