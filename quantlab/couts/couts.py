"""Faisabilite par marche : bruit d'une seance et cout d'un aller-retour. AUCUN signal, AUCUNE direction, AUCUN rendement moyen :
seulement des ecarts-types et des prix de niveau. Sert a savoir ou un petit avantage peut survivre aux frais.
Frais = 2 commissions + 2 ticks sur le plus petit contrat (hypothese prudente : on paie l'ecart a l'entree et a la sortie)."""
import csv, gzip, json, math, os, statistics as st
P = os.environ["P"]
DEB = "2023-10-21"   # trois dernieres annees : le bruit d'aujourd'hui, pas celui de 2016
# etf, yahoo, contrat, $ par unite de prix Yahoo, tick en unite Yahoo, commission par ordre, famille
M = [("SPY","ES","MES",5,.25,1,"Indices"),("QQQ","NQ","MNQ",2,.25,1,"Indices"),("DIA","YM","MYM",.5,1,1,"Indices"),("IWM","RTY","M2K",5,.1,1,"Indices"),
     ("TLT","ZB","ZB",1000,1/32,2.5,"Taux"),("IEF","ZN","ZN",1000,1/64,2.5,"Taux"),("IEI","ZF","ZF",1000,1/128,2.5,"Taux"),("SHY","ZT","ZT",2000,1/256,2.5,"Taux"),
     ("GLD","GC","MGC",10,.1,1,"Métaux"),("SLV","SI","SIL",1000,.005,1,"Métaux"),("CPER","HG","MHG",2500,.0005,1,"Métaux"),("PPLT","PL","PL",50,.1,2.5,"Métaux"),
     ("USO","CL","MCL",100,.01,1,"Énergie"),("UNG","NG","MNG",1000,.001,1,"Énergie"),("UGA","RB","RB",42000,.0001,2.5,"Énergie"),
     ("FXE","6E","M6E",12500,.0001,1,"Devises"),("FXY","6J","MJY",1250000,.000001,1,"Devises"),("FXB","6B","M6B",6250,.0001,1,"Devises"),("FXA","6A","M6A",10000,.0001,1,"Devises"),
     ("FXC","6C","MCD",10000,.0001,1,"Devises"),("FXF","6S","MSF",12500,.0001,1,"Devises"),
     ("CORN","ZC","MZC",5,.5,1,"Céréales"),("SOYB","ZS","MZS",5,.5,1,"Céréales"),("WEAT","ZW","MZW",5,.5,1,"Céréales"),("BITO","BTC","MBT",.1,5,2.5,"Crypto")]
def seances(etf):
    """ecart-type (pb) ouverture 9 h 30 -> 16 h. 300 seances au moins : precision de 4 % sur un ecart-type (1 sur racine de 2n)"""
    j = {}
    with gzip.open(f"{P}/quantlab/donnees/etf5/{etf}.csv.gz", "rt") as h:
        for r in csv.DictReader(h):
            d, t = r["t"].split(" ")
            if d >= DEB and "09:30" <= t < "16:00": j.setdefault(d, []).append((t, float(r["o"]), float(r["c"])))
    R = [math.log(b[-1][2] / b[0][1]) * 1e4 for d, b in sorted(j.items()) if b[0][0] <= "09:45" and b[-1][0] >= "15:40"]   # fonds peu echanges : premiere et derniere barres a 15 minutes pres
    assert len(R) > 300, (etf, len(R)); return st.pstdev(R), len(R)
def jour(f):
    with gzip.open(f"{P}/quantlab/donnees/jour/{f}.csv.gz", "rt") as h: L = [(r["t"], float(r["c"])) for r in csv.DictReader(h) if r["c"] not in ("", "nan")]
    L = [x for x in L if x[0] >= DEB]; assert len(L) > 600 and L[-1][0] >= "2026-10-15", (f, len(L), L[-1])
    R = [math.log(b[1] / a[1]) * 1e4 for a, b in zip(L, L[1:])]; return L[-1][1], st.pstdev(R), len(R)
S = []
for etf, y, k, mult, tick, com, fam in M:
    sig, n = seances(etf); prix, sj, nj = jour(y); val = prix * mult; cout = 2 * com + 2 * tick * mult; pb = cout / val * 1e4
    S.append(dict(marche=y, contrat=k, famille=fam, prix=prix, valeur=round(val), cout_dollars=round(cout, 2), cout_pb=round(pb, 2), bruit_seance_pb=round(sig, 1), bruit_jour_pb=round(sj, 1),
        seances=n, bruit_seance_dollars=round(sig * val / 1e4), bruit_jour_dollars=round(sj * val / 1e4), frais_sur_bruit=round(pb / sig, 4), sharpe_perdu_si_1_par_seance=round(pb / sig * 252 ** .5, 2),
        sharpe_perdu_si_1_par_semaine=round(pb / (sj * 5 ** .5) * 52 ** .5, 2)))
S.sort(key=lambda r: r["sharpe_perdu_si_1_par_seance"])
json.dump(dict(depuis=DEB, regle="2 commissions + 2 ticks, plus petit contrat ; 1 $ par ordre sur un micro, 2,50 $ sur un standard et sur le micro bitcoin", marches=S), open(f"{P}/quantlab/couts/couts.json", "w"), ensure_ascii=False, indent=1)
print(f"{'marche':6} {'contrat':6} {'valeur $':>9} {'cout $':>7} {'cout pb':>7} {'bruit seance pb':>15} {'bruit $':>8} {'Sharpe perdu 1/seance':>21} {'1/semaine':>9}")
for r in S: print(f"{r['marche']:6} {r['contrat']:6} {r['valeur']:9,} {r['cout_dollars']:7} {r['cout_pb']:7} {r['bruit_seance_pb']:15} {r['bruit_seance_dollars']:8} {r['sharpe_perdu_si_1_par_seance']:21} {r['sharpe_perdu_si_1_par_semaine']:9}")
