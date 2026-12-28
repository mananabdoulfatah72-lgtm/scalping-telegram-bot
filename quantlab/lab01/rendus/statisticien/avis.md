# Avis du statisticien réfutateur, LAB-01
Aucun vrai prix lu. Aucun défaut bloquant. Simulations : sim_melange.py et sim_seuils.py (même dossier).

## 1. Sens favorisé
Rien dans le code (seuils, frais, hasard, égalités : symétriques). Seul risque : un mélange d'échéances non détecté, qui favorise le retour (voir 2).

## 2. Futur et sélection
- **À corriger.** §4, « 3,6 → 0,2 ». Preuve circulaire : `inventes.fabriquer` plante le défaut de −3 à 0 jour du pivot, entièrement dans la fenêtre calendaire exclue (−3 à +1), vérifié pour les 7 marchés. Le détecteur de sauts n'est donc pas éprouvé. Mon essai hors fenêtre : sous 1 amplitude, rien n'est détecté, biais retour faible (environ +0,2 en t) ; à 1,2 et plus, des séances sont exclues. Correction : le dire et ajouter un contrôle hors fenêtre.
- **À corriger.** §5.4 et annexe : la séance J est écartée selon des prix postérieurs à l'entrée (J après 9 h, J+1). Règle non jouable en direct ; l'écart-type de J en dépend aussi (`controles.regard` s'arrête à 299 pour une coupure à 300). Par symétrie des sauts, cela ne fabrique pas de gain sur du pur bruit, mais peut retirer de vraies journées agitées. Correction : l'écrire, et publier le résultat sans cette exclusion, à titre descriptif.

## 3. Seconde voie
Acceptable sans effet : par sens 0,62 % (voie 1) + 0,03 % (voie 2) ; 1,3 % pour les deux sens, avant solidité.
- **Remarque.** Si l'effet a existé en 2012-2023 puis disparu, la voie 2 laisse passer jusqu'à 5 % par sens. §12 « le seuil est de 2,5 » : préciser l'exception 1,65.

## 4. Rejet et solidité
- **À corriger.** §11 « validation seule » : elle dépend aussi du passé (rejet 2, conditions 3 et 4). Pour un effet apparu en 2024, le rejet 2 tombe environ 6 fois sur 10 (hypothèses : frais 0,025, erreur type 0,0115). Correction : l'annoncer, ou remplacer « rejetée » par « non tranchée » pour ce critère.
- **Remarque.** Conditions 1 (hasard) et 7 (sans 5 meilleures) quasi inutiles : sachant t ≥ 2,5, la 7 passe à 100 % (simulation jouet) ; le 95e centile du hasard net est sous 1,65. La condition 2 élimine 4 à 8 % des réussites.
- **Remarque.** Condition 5 : écarte un effet porté par RB, HO ou PL. C'est un choix de compte, pas de preuve ; le dire.
- **Remarque.** `puissance.py` omet la condition 1 et tire fonds et cotations indépendamment : à signaler avec CHANCES_ICI.

## 5. Suivi
Correct : risque 4,8 % par sens (4,7 % avec queues épaisses). Puissance : 62 % si le t attendu à 250 vaut 2.

## 6. Texte
- **À corriger.** Annexe et §5.1 : « jours fériés américains » n'est pas défini. Le code prend le Vendredi saint, pas Columbus ni Veterans Day, et Juneteenth dès 2022. Un second programme peut trouver d'autres séances et pivots. Correction : lister les règles.
- **À corriger.** §5.4 : « séance d'avant/après » = séance pleine dans le code ; un mélange détecté un jour férié ou une demi-séance est ignoré (`reindex` avant `shift`). Le préciser.
- **À corriger.** §4 : « ne dépendent que de la présence des prix » est faux pour les futures : la détection dépend de leurs valeurs.
- **À corriger.** §12 : « les 453 expériences passées sont rappelées en section 17 » ; elle en cite six lignes. Écrire « les plus proches ».

## 7. Plus forte raison de se tromper
**Manque de puissance.** t attendu ≈ 1,34 × Sharpe net annuel (453 séances). Avec un Sharpe de 1, la voie 1 réussit environ 12 % du temps, avant les conditions. Un effet réel modéré finira surtout « non tranché ».
