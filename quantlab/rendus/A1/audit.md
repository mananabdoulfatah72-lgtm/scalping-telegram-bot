# A1. Audit des chiffres de quantlab/RAPPORT.md

Comparaisons : 775 par script (recalc.py, `python3 -B recalc.py`, < 1 s) et environ 40 à la main. Écarts : 11 (1 grave, 3 moyens, 7 légers).
Le script sort 5 lignes d'écart ; elles couvrent les points 1, 2, 4 et 5. Les autres points viennent de la lecture des sources.

## Écarts

1. GRAVE. L13, 590, 716, 874. « 38 offres calculées ». Source : roi/offres.json contient 38 clés, dont « Bulenox option 2 50K avec données et logiciel »,
   simple variante de « Bulenox option 2 50K » (roi/offres.py l.68-71, seul mensuel_finance change). Offres distinctes : 37. Correction : 37 (et « 37 offres perdent toutes »).
2. MOYEN. L874. « 226 règles restent introuvables ». Source : somme des `inconnus` sur les 38 clés. Sur les 37 offres distinctes : 219.
   De plus le plafond de retrait compte jusqu'à 5 fois (f_plafond, _1, _2, _3, _suite) ; compté une fois : 187. Correction : 187 règles (ou 219 champs).
3. MOYEN. L179. « 98 modèles et 828 régressions sur le prix passé ». Source : alpha/docs_corriges/radar/README.md (protocole, « Variables ») : les modèles voient
   104 variables (prix, autres marchés, VIX, DIX, GEX, COT, FINRA, Wikipédia, FRED, sentiment, calendrier) ; le protocole 2 reprend les variables d'avant l'ouverture.
   Correction : « sur plus de cent variables (prix, options, positions, macro, attention) ».
4. MOYEN. L33 et L93. « 101 idées rejetées, 271 expériences ». Source : carte.json : les 101 idées invalidées comptent 212 expériences ; 271 = toutes les expériences
   au statut invalidé, y compris dans des idées classées autrement. Correction : « 101 idées rejetées ; 271 expériences invalidées en tout ».
5. LÉGER. L813. 2 %, t 3,7 : « plus de 99 % ». Recalcul (formule de puissance2.py) : 98,96 %. Cause : rapport.py applique le seuil .985 à la valeur arrondie 0,99. Correction : « 99 % ».
6. LÉGER. L191. Emploi (NFP) « 318 trades ». Source : inventaire COO-20-SE5 : nuit avant NFP ET ISM. Correction : « 318 trades (emploi et ISM) ».
7. LÉGER. L120. « Le prix passé du Nasdaq, en séance : 67 idées et 206 expériences ». Source : carte.json, source PR et marché IA (ES compris, nuits et jours compris).
   En séance (horizons M et J) : 62 idées, 191 expériences. Correction : « des indices américains » sans « en séance », ou 62/191.
8. LÉGER. L40-52. Le tableau totalise 173 idées, pas 177 ; les 4 idées sans source ne sont mentionnées que dans la version HTML. Correction : ajouter la note au Markdown.
9. LÉGER. L237, L455. « élan de clôture de ces marchés (argent, gaz, bitcoin) déjà testé (machines 10 à 12) ». Source : docs_corriges/asie/README.md : les machines 10 à 12
   ne contiennent pas le bitcoin. Correction : « argent et gaz (machines 10 à 12) ; bitcoin : idée 13, 27 marchés » (présence de BITO dans les 27 à confirmer).
10. LÉGER. L817 (15 et 59 ans) et L233 (9 %). Calculés avec t ≥ 3 (puissance2.py `annees(s=3.0)`), seuil non dit et différent du budget d'erreur. À t 2,5 : 11 et 45 ans.
    Correction : écrire « au seuil t 3 ».
11. LÉGER. L121. « plus petits que les frais… 0,2 à 6 pb contre 2 à 9 ». Source : 0,2 à 2 pb contre 2 à 9 (machine 12). Le haut (6,36 pb, argent, grandes journées, machine 11)
    donnait +4,39 pb NET en exploration (t 3,01), puis +0,37 pb (t 0,06) au coffre. Correction : « … et sur l'argent, l'effet net a disparu hors échantillon ».

## Non vérifié
1. L189 : Fed « 11 essais rejetés sur 15 ». Pas de liste. La recherche Fed/FOMC dans l'inventaire donne 14 expériences (10 invalidées) ; avec « Réserve fédérale », la même.
2. L167 et L525 : « 15 séances au plus » de carnet ; ES enregistré depuis le 4 décembre 2026.
3. L527-528 : 119 $ et 79 à 220 $.
4. L125 : Sharpe « 1 à 1,4 » de la meilleure base (ordre de grandeur seulement retrouvé).
5. Fiches LAB-10 (−0,37 %/−0,09 %, Sharpe 1,76/0,5) et LAB-02 (1 033 h, 25 %) : identiques à hypotheses.jsonl, non retrouvées dans les notes.
Aussi : verif_classeur.py non relancé (le compte 799 concorde avec son code) ; comparer.py (120 comparaisons) non relancé.
