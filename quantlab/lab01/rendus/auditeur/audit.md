# Audit du rapport LAB-01

**Bilan.** 223 chiffres comparés à `resultats.jsonl` (`verif.py`) : 0 écart. Le verdict « rejetée » suit bien la règle scellée (t avant frais 0,34 < 2 dans les deux sens). Les défauts sont dans les phrases et dans les oublis.

## Faux
1. §6 « Une taille deux fois plus petite ne change rien ». Bulenox passe de 2,8 à 0,5 % (retour) et de 6,0 à 2,3 % (continuation) ; ROI −99 % et −98 %, hors de la fourchette « −36 à −95 % » du tableau d'ouverture. → « Une taille moitié n'améliore rien : le ROI reste négatif (−46 à −99 %). »
2. §9 « La nuit et le jour des futures ressemblent à ceux des fonds cotés : corrélations de 0,77 à 0,92 ». Pour les futures : 0,79 à 0,92 ; 0,77 vient des cotations 2016-2023. → Corriger, ou citer les deux sources.

## Trop fort
3. §2 « Un effet fort, comme celui de la meilleure période de l'étude […] est exclu ». Avec les poids de l'étude (la mesure dans laquelle le protocole §12 exprime ces 29 points), le retour 2024-2026 vaut +9,2 points, intervalle −9,2 à +29,7 : 29 est dedans. → « exclu avec notre pondération, pas avec celle de l'étude ».
4. En-tête « n'apprend rien sur celui du jour », tableau « Nul », §7 « n'a servi à rien ». L'intervalle va jusqu'à 4,4 % (retour) et 5,9 % (continuation), au-dessus des frais de 3,6 % ; le protocole §11 dit que « rejetée » ne veut pas dire « effet impossible ». → « Aucun effet démontré ; un effet modeste reste possible. »
5. §9 « Les heures sont justes […] ne vient donc pas d'une erreur d'heure ou de sens ». Contrôle fait sur 4 marchés sur 7 (ni essence, ni fioul, ni cuivre) ; il ne teste pas le sens des positions (c'est le second programme qui le fait). → Le dire.
6. §3 « le sens s'est inversé depuis 2024 ». Les t sont de −1,31 et −0,43, indistincts du hasard. → « on ne le retrouve plus depuis 2024 ».
7. §10 « Il a beaucoup plus d'observations, donc sa réponse sera plus nette ». Des observations du même jour ne sont pas indépendantes. → « devrait être plus nette, si les observations sont assez indépendantes ».

## Manquant
8. La puissance du test (protocole §12 et §18) : un effet de la taille moyenne de l'étude était rejeté 34 fois sur 100, un effet payant tout juste les frais 69 fois sur 100. C'est la plus forte raison pour laquelle « rejetée » pourrait être une erreur sur le fond. → L'écrire au §2 ou §8.
9. Les limites des données : mélange d'échéances dans le fichier des futures (§4), 451 séances gardées sur 596, période 2012-2023 déjà regardée par un essai voisin (§18). → Trois lignes au §8.
10. Lecture « sans essence ni fioul », promise au protocole §4 : noyée dans « neuf variantes ». → Retour −5,4 %, continuation −2,5 % (t avant frais du retour −0,70).
11. Montants égaux (§10 et §19 : « restent affichés ») et intervalle du gain après frais (§10) : absents. → Montants égaux 2024-2026, retour : −0,9 point avant frais, −5,7 après ; continuation : +0,9 et −3,8. Intervalles nets, en % : retour −9,6 à +0,8 ; continuation −8,1 à +2,3.
12. Taille moitié (§15) : seuls les taux de réussite sont donnés. → Ajouter ROI −99, −98, −46, −61 %.
13. ES/NQ (§14, « dans les deux sens ») : le retour après frais n'est pas montré et n'est pas l'opposé. → Ajouter la colonne (2024-2026 : −1,74 ; +0,85 ; +0,28 ; −1,33 ; −1,11).
14. « Chaque sens n'en remplit qu'une » : laquelle ? Retour : gain 2012-2023 positif (+0,03 %, en pratique zéro). Continuation : gain positif sur les fonds. → Les nommer.
15. §4 « Aucune n'atteint un t de 2 » : l'année fait partie des situations du protocole §13, et 2017 atteint t +2,75. Le gain avant frais par année 2012-2023 manque. → « Hors lecture par année… » et le signaler.

## Clarté
16. §2 « un t de −0,59 […] et de +0,93 » : préciser que c'est le sens retour ; en 2024-2026 le gain avant frais n'est pas « presque nul » avec ces poids (+9,2 points), seulement non démontré.
17. §6 « le ROI est négatif dans tous les cas » : c'est la moyenne. Chez Lucid (retour), 24 % des années simulées sont gagnantes. → « négatif en moyenne ».

## Non vérifiable avec les fichiers autorisés
Sceau (14 programmes, 57 fichiers), empreinte, seuil 2,64, 455 expériences, 6 %, 876, « 7 fois sur 10 », LAB-07. Le « +9,7 % » est cohérent avec le protocole (environ 9,5 %) sans être dans les résultats.

*Lu en plus de la liste : `controles.json`, `accords.jsonl`, `ouvertures.jsonl` et les deux programmes de contrôle. Aucun prix lu, test non relancé, aucun fichier existant modifié.*
