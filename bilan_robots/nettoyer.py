"""Copie propre des minutes du Nasdaq : corrige les faux prix (ecart de plus de 300 points et de plus de 1 %) et retire
la derniere seance si elle n'est pas finie. Usage : nettoyer.py <source.csv.gz> <copie.csv.gz>"""
import csv, gzip, sys
src, dst = sys.argv[1], sys.argv[2]
with gzip.open(src, "rt", newline="") as f:
    rows = list(csv.DictReader(f))
dernier = rows[-1]["t"][:10]
if rows[-1]["t"][11:16] < "15:55":          # seance en cours, ou demi-seance : elle comptera au prochain passage
    rows = [r for r in rows if r["t"][:10] != dernier]; print("derniere seance retiree, pas finie :", dernier)
fixes = 0
for i, r in enumerate(rows):
    o, h, l, c = (float(r[k]) for k in "ohlc")
    if i and rows[i - 1]["t"][:10] == r["t"][:10]:
        pc = float(rows[i - 1]["c"])
        vals = {"o": o, "h": h, "l": l}
        for col in ("o", "h", "l"):
            ecart = min(abs(vals[col] - pc), abs(vals[col] - c))
            if ecart > 300 and ecart > 0.01 * c:
                print(f"faux prix corrige : {r['t']} {col}={vals[col]} (cloture d'avant {pc}, cloture {c})")
                fixes += 1
                vals[col] = pc if col == "o" else None
        o = vals["o"]
        h = vals["h"] if vals["h"] is not None else max(o, c)
        l = vals["l"] if vals["l"] is not None else min(o, c)
    h, l = max(h, o, c), min(l, o, c)
    r["o"], r["h"], r["l"] = f"{o:.2f}", f"{h:.2f}", f"{l:.2f}"
with gzip.open(dst, "wt", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
    w.writeheader(); w.writerows(rows)
print(f"{len(rows)} minutes, {fixes} valeur(s) corrigee(s), de {rows[0]['t']} a {rows[-1]['t']}")
