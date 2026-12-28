"""Le texte et les reglages scelles disent-ils la meme chose ? Chaque nombre du protocole est compare a parametres.json. Aucun prix n'est lu. usage : texte_et_reglages.py <protocole> <parametres>"""
import json, sys
u = open(sys.argv[1], encoding="utf-8").read().replace("\u202f", " ").replace("\xa0", " "); Q = json.load(open(sys.argv[2])); n = lambda x: f"{x:,}".replace(",", " "); v = []; ok = lambda nom, c: v.append((nom, bool(c)))
for p in ("decouverte", "validation"):
    for k in ("purges", "ordinaires"):
        for x, y in Q["annonces"][p][k].items():
            if (k, x) != ("ordinaires", "jours"): ok(f"{p}, {k}, {x} : {n(y)}", n(y) in u)
s, c, S, I = Q["signal"], Q["contrat"], Q["seuils"], Q["intervalle"]
ok("choc de 2 ecarts-types", s["ecarts_types"] == 2 and "**2 écarts-types**" in u); ok("volatilite 720 et 480 heures", (s["volatilite_heures"], s["volatilite_minimum"]) == (720, 480) and "H − 720 h" in u and "480 valeurs" in u)
ok("centile 5 sur 2 160 et 1 440 heures", (s["centile"], s["centile_heures"], s["centile_minimum"]) == (5, 2160, 1440) and "H − 2 160 h" in u and "1 440 valeurs" in u and "**5 % les plus fortes baisses**" in u); ok("entree 10 minutes, duree 4 heures", Q["trade"] == dict(attente_minutes=10, duree_heures=4) and "H + 4 h 10" in u)
ok("frais 7 $ et 15 $", abs(c["commission_aller_retour"] + c["ecart_glissement"] - 7) < 1e-9 and abs(c["commission_aller_retour"] + c["ecart_glissement_severe"] - 15) < 1e-9 and "**7,00 $**" in u and "**15,00 $**" in u); ok("contrat de 8 500 $", c["valeur_dollars"] == 8500 and "8 500 $" in u); ok("de 18 h a 11 h", (c["premiere_heure_ny"], c["derniere_heure_ny"]) == (18, 11) and "entre 18 h et 11 h" in u)
ok("seuils 2,72 et 2", S["t_preuve"] == 2.72 and all(S[k] == 2 for k in ("t_confirmation", "t_arret", "t_controle", "t_net_contrat")) and "**2,72**" in u); ok("aucun seuil de t sous 2", min(x for k, x in S.items() if k.startswith("t_")) >= 2); ok("95 % des calendriers, 5 meilleurs jours", S["hasard"] == .95 and S["meilleurs_jours_retires"] == 5 and "sans les 5 meilleurs jours" in u)
ok("blocs de 10 jours, 5 000 tirages, 5 retards", (I["bloc"], I["tirages"], I["retards_nw"]) == (10, 5000, 5) and "blocs de 10 jours, 5 000 tirages" in u); ok("periodes", Q["periodes"]["decouverte"] == ["2022-02-01", "2024-06-29"] and Q["periodes"]["validation"] == ["2024-07-01", "2026-12-26"] and "1er février 2022 au 29 juin 2024" in u and "1er juillet 2024 au 26 décembre 2026" in u)
ok("trente cryptomonnaies", len(Q["univers"]) == 30 and all(x.replace("USDT", "") in u for x in Q["univers"])); ok("300 $ et 600 $ par trade", Q["compte"]["risques"] == [300, 600] and "300 $ de mouvement habituel" in u); ok("500 tirages au hasard, 20 000 annees", (Q["compte"]["sens_au_hasard"], Q["compte"]["annees"]) == (500, 20000) and "20 000 années" in u and "500 tirages" in u)
ok("indices : 0,5 et 1,15 point de base, t 3", (Q["indices"]["NQ"]["frais_pb"], Q["indices"]["ES"]["frais_pb"], Q["indices"]["t_signale"]) == (.5, 1.15, 3) and "1,15 sur MES" in u); ok("regimes : 60 jours, 5 cryptomonnaies", (Q["regimes"]["tendance_jours"], Q["regimes"]["large"]) == (60, 5) and "sur 60 jours" in u)
for a, b in v: print("ok   " if b else "ECART", a)
print(sum(b for _, b in v), "sur", len(v)); sys.exit(0 if all(b for _, b in v) else 1)
