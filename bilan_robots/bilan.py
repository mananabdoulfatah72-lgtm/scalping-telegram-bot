"""Bilan des robots : ce que 50 000 $ virtuels seraient devenus, et leurs chances dans un challenge 50K.
Usage : bilan.py <dossier prepare par refaire.sh> [nombre de tirages au hasard]
1 MNQ = 2 $ le point, 3 $ de frais par aller-retour. Prudence : dans chaque minute, le mieux est compte avant le pire."""
import csv, gzip, random, re, sys
from collections import defaultdict
from multiprocessing import Pool
from pathlib import Path

DOSSIER, TIRAGES = Path(sys.argv[1]), int(sys.argv[2]) if len(sys.argv) > 2 else 60
N, FRAIS, DEBUT, NEUF, DEPARTS = 390, 3.0, "2026-09-28", "2026-11-03", "2025-10-01"   # NEUF : premiere seance que W1 et XGBoost n'ont pas apprise
OBJECTIF, PERTE, BLOQUE = 3000.0, 2500.0, 100.0     # le plancher suit le plus haut du compte et s'arrete a 50 100 $ (Bulenox)
MINUTES = defaultdict(dict)
with gzip.open(DOSSIER / "nq.csv.gz", "rt") as f:
    for r in csv.DictReader(f):
        m = int(r["t"][11:13]) * 60 + int(r["t"][14:16]) - 570
        if 0 <= m < N: MINUTES[r["t"][:10]][m] = tuple(float(r[k]) for k in "ohlc")
JOURS = sorted(MINUTES)


def trade(j, sens, mi, mo, e, s, fin=None):
    """Un trade et son chemin : pour chaque minute vecue, (mieux, pire) en dollars, frais compris. fin : derniere minute vecue."""
    d = MINUTES[j]
    if fin is None: fin = mo - 1 if mo in d and abs(d[mo][0] - s) < 1e-9 else mo      # sortie a l'ouverture de la minute mo
    w = [d[m] for m in range(mi, min(fin, N - 1) + 1) if m in d] or [(e, e, e, e)]
    chemin = [(2 * sens * ((h if sens > 0 else b) - e) - FRAIS, 2 * sens * ((b if sens > 0 else h) - e) - FRAIS, o) for o, h, b, _ in w]
    return dict(j=j, sens=sens, mi=mi, mo=mo, e=e, s=s, fin=fin, chemin=chemin, gain=2 * sens * (s - e) - FRAIS)


def lire(nom):
    if nom.endswith(".csv"):
        return [trade(t["jour"], int(t["sens"]), int(t["m_in"]), int(t["m_out"]), float(t["entree"]), float(t["sortie"]),
                      384 if t["m_out"] == "385" else None) for t in csv.DictReader(open(DOSSIER / nom))]      # 385 : a plat a la cloture de 15 h 54
    l, cur = [], None                                                 # texte du rejeu C# de la zone
    for x in open(DOSSIER / nom):
        a = re.match(r"(\S+) (achat|vente) (\d+)h(\d+) a ([\d.]+)", x)
        b = re.match(r"(\S+) sortie (\d+)h(\d+)(?: 15h59)? a ([\d.]+)", x)
        if "RSI" in x: continue
        if a: cur = (a[1], 1 if a[2] == "achat" else -1, int(a[3]) * 60 + int(a[4]) - 570, float(a[5]))
        elif b and cur: l.append(trade(*cur[:3], min(int(b[2]) * 60 + int(b[3]) - 570, N - 1), cur[3], float(b[4]))); cur = None
    return l


def seances(trades, limite):
    """{jour: [(chemin, gain)]} ; le robot s'arrete pour la journee quand sa perte du jour atteint la limite."""
    g, out = defaultdict(list), {}
    for t in trades: g[t["j"]].append(t)
    for j, ts in g.items():
        jour, l = 0.0, []
        for t in ts:
            chemin, gain, coupe = [c[:2] for c in t["chemin"]], t["gain"], False
            for k, (_, pire, ouverture) in enumerate(t["chemin"]):
                if limite and jour + pire <= -limite:
                    niveau = t["e"] + t["sens"] * (FRAIS - limite - jour) / 2
                    s = min(ouverture, niveau) - 1 if t["sens"] > 0 else max(ouverture, niveau) + 1      # 1 point de glissement
                    gain = 2 * t["sens"] * (s - t["e"]) - FRAIS; coupe = True
                    chemin = chemin[:k] + [(chemin[k][0], min(gain, 0))]; break
            l.append((chemin, gain)); jour += gain
            if coupe: break
        out[j] = l
    return out


def challenge(s, jours, depart, mnq, a_la_minute):
    solde = haut = 0.0
    for j in jours[depart:]:
        for chemin, gain in s.get(j, ()):
            for mieux, pire in chemin:
                if a_la_minute: haut = max(haut, solde + mnq * mieux)
                if solde + mnq * pire <= min(haut - PERTE, BLOQUE): return "perdu"
            solde += mnq * gain
            if solde >= OBJECTIF: return "reussi"
            if solde <= min(haut - PERTE, BLOQUE): return "perdu"
        haut = max(haut, solde)
    return "en cours"


def bilan(v):
    s = haut = pire = 0.0
    for x in v: s += x; haut = max(haut, s); pire = min(pire, s - haut)
    return s, pire


def baisses(s, debut):
    """(resultat, pire baisse vue le soir, pire baisse vue a la minute avec les gains en cours), chacune avec ses deux dates."""
    solde = haut = haut_soir = 0.0; minute = soir = (0.0, debut, debut); jh = js = debut
    for j in (x for x in JOURS if x >= debut):
        for chemin, gain in s.get(j, ()):
            for mieux, pire in chemin:
                if solde + mieux > haut: haut, jh = solde + mieux, j
                if solde + pire - haut < minute[0]: minute = (solde + pire - haut, jh, j)
            solde += gain
        if solde > haut_soir: haut_soir, js = solde, j
        if solde - haut_soir < soir[0]: soir = (solde - haut_soir, js, j)
    return solde, soir, minute


ROBOTS = {"Supertrend, sans limite": ("supertrend.csv", None), "Supertrend, limite 400 $": ("supertrend.csv", 400), "Zone de bruit": ("zone.txt", 1000),
          "Zone, reglages du 1er nov.": ("zone_1er_nov.txt", 1000), "W1, limite 400 $": ("W1.csv", 400), "XGBoost, limite 400 $": ("XGBoost.csv", 400)}


def chances(nom):
    fichier, limite = ROBOTS[nom]; trades = [t for t in lire(fichier) if t["j"] >= DEPARTS]
    jours = [j for j in JOURS if j >= DEPARTS]; departs = range(len(jours) - 22)      # au moins un mois devant chaque depart
    taux = lambda s, n, m, d: sum(challenge(s, jours, k, n, m) == "reussi" for k in d) / len(d)
    vrai = seances(trades, limite); contre = [trade(t["j"], -t["sens"], t["mi"], t["mo"], t["e"], t["s"], t["fin"]) for t in trades]
    alea = random.Random(7); lot = {True: [], False: []}
    for _ in range(TIRAGES):                                           # meme robot, sens de chaque trade a pile ou face
        s = seances([a if alea.random() < .5 else b for a, b in zip(trades, contre)], limite)
        for m in lot: lot[m].append(taux(s, 1, m, departs[::3]))
    return [f"{nom:28s} perte suivie {'a la minute  ' if m else 'en fin de jour'} : 1 MNQ {taux(vrai, 1, m, departs):4.0%}, 2 MNQ {taux(vrai, 2, m, departs):4.0%} ; pile ou face {sum(lot[m]) / TIRAGES:.0%}, "
            f"aussi bon dans {sum(x >= taux(vrai, 1, m, departs[::3]) for x in lot[m]) / TIRAGES:.0%} des tirages" for m in lot]


if __name__ == "__main__":
    print(f"1. 50 000 $ virtuels, jusqu'au {JOURS[-1]}")
    for nom, (fichier, limite) in ROBOTS.items():
        s = seances(lire(fichier), limite)
        for d in (NEUF,) if nom[:2] in ("W1", "XG") else (DEBUT, DEPARTS):
            total, soir, minute = baisses(s, d)
            print(f"{nom:28s} depuis le {d} : {total:+8.0f} $ -> {50000 + total:7.0f} $ ; pire baisse le soir {soir[0]:+.0f} $ ({soir[1]} -> {soir[2]}), a la minute {minute[0]:+.0f} $ ({minute[1]} -> {minute[2]})")
    for nom, fichier in (("Tendance seule", "tendance_robot_journal.csv"), ("Melange", "tendance_robot_journal_melange.csv"), ("Version 7", "version7_robot_journal.csv"), ("Compte de challenge", "zone_robot_journal.csv")):
        l = list(csv.DictReader(open(DOSSIER / fichier))); soldes = [float(x["solde"]) for x in l]
        print(f"{nom:28s} journal du robot au {l[-1]['date']} : {soldes[-1]:7.0f} $ ({soldes[-1] - 50000:+.0f} $)")
    for nom, col in (("Zone de bruit (journal)", "gain_1_mnq"), ("RSI(2)", "gain_rsi2_1_mnq"), ("Rebond", "gain_rebond_1_mnq")):
        s, pire = bilan(float(x[col] or 0) for x in csv.DictReader(open(DOSSIER / "zone_robot_journal.csv")))
        print(f"{nom:28s} journal du robot : {s:+8.0f} $ -> {50000 + s:7.0f} $ ; pire baisse {pire:+.0f} $")
    print(f"\n2. Challenge : +3 000 $ avant -2 500 $, un depart a chaque seance depuis le {DEPARTS}")
    with Pool(3) as p:
        for lignes in p.imap(chances, [n for n in ROBOTS if n[:2] not in ("W1", "XG")]): print("\n".join(lignes))
