# LAB-02, second programme : ./lab02/second/second.py
## 1. Ambiguïtés restantes après la version précisée -> lecture choisie
1. « Valeur vide... retirée » : avant ou après les contradictions ? Ordre du texte suivi (après) : vide ou 0 + valeur valide à la même heure -> les deux retirées.
2. Deux bougies « de même heure : la première » -> première lue (zips triés par nom, puis ordre des lignes) ; l'ordre entre fichiers n'est pas dit.
3. r, q et mouvements de 4 h seulement sur la grille ; le prix à H-1h ou H-4h peut précéder la grille.
4. Colonne `symbole` non définie : nom du perpétuel (BTCUSDT, 1000SHIBUSDT).
5. parametres.json non lu (un seul texte). mesures « micro » : moyennes et t retenus après 7 $.
## 2. Résultats sur les jeux inventés (lignes hors en-tête)
rien : episodes 47 372 ; micro 219.
- découverte : heures 2616, jours 813, moy 0.034027433359746, t_simple 1.468875564, t_nw 1.362689873, retenu 1.362689873
- validation : heures 2821, jours 786, moy -0.028833793575990, t_simple -1.296116240, t_nw -1.292765991, retenu -1.292765991
- ensemble : différence -0.004860458699601, t -0.252349352
- micro : retour -0.055175207933666 (t -0.703116438) ; continuation -0.044066563790632 (t -0.565699155)
retour : episodes 47 814 ; micro 216.
- découverte : heures 2628, jours 786, moy 0.344115406231914, t_simple 13.924179495, t_nw 14.729902500, retenu 13.924179495
- validation : heures 2721, jours 826, moy 0.357962391912897, t_simple 17.191585267, t_nw 15.671855039, retenu 15.671855039
- ensemble : différence 0.345427663501019, t 17.593397530
- micro : retour 0.286955604734763 (t 3.491269390) ; continuation -0.387365807546660 (t -4.725976706)
Sorties complètes : second/sortie_rien et second/sortie_retour.
## 3. Durée
rien : 26 s ; retour : 29 s (4 processus).
## 4. Non vérifié
- Aucune comparaison avec l'autre programme ni avec un résultat attendu (je ne l'ai pas lu) ; nombres de la section 4 non contrôlés (vrais prix interdits).
- Les jeux inventés n'ont ni valeur vide ou nulle, ni contradiction, ni heure hors 5 min, ni prix antérieurs aux positions (doublons de bougies non recomptés).
- Calendrier CME : écrit d'après le texte, non confronté à un calendrier officiel. Intervalle, calendrier décalé, compte 50K, indices : non demandés, non programmés.
## 5. Corrections (relancé : episodes.csv et mesures.json identiques à avant sur les deux jeux)
- Changé : lignes identiques = (heure, positions, valeur) ; valeur vide retirée par le filtre final, plus en premier.
- Changé : bougies de même heure -> la première est gardée (avant : arrêt si contradictoires). Règles de lecture essayées sur un petit fichier fabriqué.
- Changé : épisode écarté si H + 4 h dépasse la dernière heure de la grille (après le verrou).
- Changé : micro borné par la date de H en UTC (la séance complète reste exigée).
- Déjà conformes : verrou avant le gain ; période et jour = H en UTC ; pas de G/(G-1) pour purges contre chocs ; 31/12/2021 écarté.
