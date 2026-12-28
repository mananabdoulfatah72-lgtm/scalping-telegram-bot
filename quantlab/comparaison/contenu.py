"""Les notes des pistes sur les six criteres, avec la raison de chaque note. Une seule source pour la page, le texte et le registre."""
F, M, B = "fort", "moyen", "faible"
CRITERES = ("Mécanisme", "Données", "Nouveau", "Test sérieux", "ES ou NQ", "Compte 50K")
QUESTIONS = ("Mécanisme économique", "Données", "Nouveau dans FLUXES", "Test statistique sérieux", "Transfert vers ES/MES ou NQ/MNQ", "Potentiel dans un challenge 50K")
PISTES = [
    ("LAB-02", "Purges de positions", [
        (M, "Des positions sont fermées de force : quelqu'un vend sans l'avoir choisi. C'est réel et mesuré. Mais aucune étude trouvée ne dit ce que fait le bitcoin dans les heures qui suivent."),
        (F, "Gratuites et déjà figées : de fin 2021 à fin 2026, et dès 2020 pour le bitcoin. Les heures sont justes pour 50 816 jours sur 50 888."),
        (F, "Aucune de nos 455 expériences n'a utilisé les positions ouvertes heure par heure."),
        (F, "4 504 heures de purge. Si l'effet dépasse nettement les frais et vaut pour les trente cryptomonnaies, le mécanisme serait vu presque à coup sûr. Pour tout le chemin, contrat compris : 69 chances sur 100 avec un vrai Sharpe de 1."),
        (B, "Les études trouvées disent que l'information va surtout des actions vers les cryptomonnaies. Ce sera une simple lecture, sur 148 à 188 cas."),
        (B, "Micro bitcoin seulement, environ 63 trades par an. Avec un vrai Sharpe de 1 : 40 % de réussite par tentative chez Topstep (12 % au hasard), mais 1 % chez Bulenox. Même alors, le gain simulé reste modeste.")]),
    ("60/40", "Rééquilibrage 60/40", [
        (F, "Des fonds doivent vendre ce qui a trop monté. Étude lue en entier : Sharpe de 1,11 chez les auteurs. Une copie indépendante perd en 2026."),
        (F, "En main et contrôlées : l'ES à la minute depuis 2011."),
        (M, "La version de fin de mois a déjà été rejetée ici, et l'ES a beaucoup servi."),
        (B, "Un vrai Sharpe de 1 donnerait un simple indice 31 fois sur 100, et une preuve solide 3 fois sur 100."),
        (F, "C'est directement l'ES et le MES."),
        (M, "Fermé chaque soir. Avec un vrai Sharpe de 1 et 1 MNQ : 13 % de réussite par tentative chez Bulenox (8 % au hasard), 51 % sans la limite de 30 jours (34 % au hasard).")]),
    ("Nouvelles", "Texte des nouvelles", [
        (B, "Il faudrait que le Nasdaq mette des heures à comprendre une nouvelle. C'est possible, mais peu probable."),
        (M, "Gratuites depuis 2015, heures vérifiées. Mais un programme choisit les sujets des articles, et il se trompe parfois."),
        (F, "Aucune de nos expériences n'a lu le texte des nouvelles."),
        (M, "Un vrai Sharpe de 1 donnerait un simple indice 84 fois sur 100, et une preuve solide 33 fois sur 100."),
        (F, "C'est directement le NQ."),
        (M, "Fermé chaque soir. Avec un vrai Sharpe de 1 et 1 MNQ : 8 % de réussite par tentative chez Bulenox (5 % au hasard), 51 % sans la limite de 30 jours (32 % au hasard).")]),
    ("LAB-04", "Météo et gaz", [
        (M, "La météo change vraiment la demande de gaz. Mais aucune étude trouvée ne dit ce qu'il reste à prendre après 10, 30 ou 60 minutes."),
        (M, "Gratuites mais lourdes. L'heure de publication est à reconstituer, et nos prix du gaz ne commencent qu'à 9 h 30 avant mai 2024."),
        (F, "Aucune de nos 177 idées n'utilise une information physique."),
        (M, "Environ 780 séances avec un vrai changement de prévision. Un vrai Sharpe de 1 serait reconnu 56 fois sur 100. Mais l'horaire d'entrée changerait en 2024, ce qui coupe le test en deux."),
        (B, "Le gaz n'annonce ni le S&P ni le Nasdaq."),
        (B, "Le micro contrat de gaz coûte environ 14 points de base par aller-retour, contre 8 pour le micro bitcoin.")]),
    ("LAB-05", "Actions avant l'indice", [
        (B, "L'effet est connu de 1 à 15 minutes. À 30 minutes, la durée de nos données, les études ne trouvent presque rien."),
        (M, "En main, mais seulement dix actions, choisies parmi les gagnantes d'aujourd'hui."),
        (M, "Lire chaque action séparément est nouveau. Les dates du Nasdaq, elles, ont déjà servi des centaines de fois."),
        (M, "Environ 29 000 demi-heures. L'effet serait vu 82 fois sur 100 s'il a la taille espérée, 8 fois sur 100 s'il est deux fois plus petit."),
        (F, "C'est directement le NQ."),
        (M, "Le NQ a les frais les plus bas de tous nos marchés, et tout est fermé le soir. Mais l'effet attendu est minuscule.")]),
    ("LAB-06", "Fin de mois des obligations", [
        (F, "Le dernier jour du mois, les fonds indiciels doivent acheter des obligations plus longues."),
        (F, "En main."),
        (M, "Le tournant du mois a déjà été essayé, mais sans séparer les obligations ni regarder l'heure."),
        (B, "129 fins de mois. À la taille publiée : 9 chances sur 100 de le prouver."),
        (B, "Le lien avec les actions n'est pas établi."),
        (B, "12 trades par an.")]),
    ("LAB-10", "Rapport des stocks de gaz", [
        (M, "Les producteurs paieraient pour se couvrir avant le rapport de la semaine."),
        (F, "En main."),
        (M, "Le rapport du pétrole a déjà été rejeté ici. Celui du gaz n'a jamais été essayé."),
        (B, "Environ 540 rapports. À la taille trouvée récemment par les auteurs : 9 chances sur 100."),
        (B, "Aucun lien attendu."),
        (B, "Une fois par semaine, avec des frais élevés.")]),
    ("LAB-07", "Indices de matières premières", [
        (M, "Du 8 au 14 janvier 2027, des fonds devront acheter et vendre. Mais tout le monde connaît les dates : l'étude trouvée mesure un gain moyen nul."),
        (F, "Gratuites : les nouveaux poids sont publiés d'avance."),
        (F, "Jamais étudié ici."),
        (B, "Un seul événement par an : ce n'est pas un test."),
        (B, "Aucun lien attendu."),
        (B, "Une observation, sans aucun ordre.")])]
ECARTEES = [
    ("Nuit contre jour (LAB-01)", "testée et rejetée dans les deux sens. Elle ne sera pas rejouée sur ces dates."),
    ("Prime du bitcoin aux États-Unis (LAB-03)", "elle monte avec le prix du matin. On rejouerait l'élan sous un autre nom. À reprendre seulement si la piste 1 donne quelque chose."),
    ("Surprise d'inflation (LAB-08)", "160 annonces seulement. Une pièce de monnaie passerait le critère 12 fois sur 100. Et plusieurs firmes limitent les annonces."),
    ("Fonds à effet de levier (LAB-09)", "le même pari que l'élan de clôture, déjà testé : réel avant frais, nul après."),
    ("Électricité produite au gaz (LAB-11)", "des données corrigées après coup, et le même pari que la météo."),
    ("Adjudications du Trésor (LAB-12)", "il faut garder la position plusieurs nuits : interdit dans presque tous les comptes.")]
RANGS = [
    ("1. Purges de positions", "Beaucoup : c'est le test qui a le plus de chances de trancher.", "Oui : données figées, règle scellée.", "Peu : micro bitcoin seulement, gain simulé modeste.", "Positions, ordres forcés, cryptomonnaies"),
    ("2. Rééquilibrage 60/40", "Peu en cas d'échec : un vrai Sharpe de 1 serait manqué 2 fois sur 3.", "Oui : règle déjà scellée.", "Oui : directement l'ES et le MES.", "Flux des fonds, S&P 500"),
    ("3. Texte des nouvelles", "Assez : un vrai Sharpe de 1 laisserait un indice 84 fois sur 100.", "Oui : deux règles déjà scellées.", "Oui : directement le NQ.", "Texte, Nasdaq"),
    ("4. Météo et gaz, première étape", "Le premier contrôle coûte peu : si plus de 80 % de la réaction a lieu avant 9 h, on s'arrête là.", "Non : données à préparer.", "Peu : frais élevés.", "Météo, gaz"),
    ("5. Actions avant l'indice", "Moyen : tout dépend de la taille de l'effet.", "En partie : dix actions en main.", "Oui pour le marché, le NQ. Mais l'effet attendu est minuscule.", "Prix des actions, Nasdaq")]
