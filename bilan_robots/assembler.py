"""Minutes du NQ depuis 2011 : l'archive jusqu'au 23 septembre 2025, puis les prix deja nettoyes du bilan.
Faux prix (plus de 300 points et de 1 % d'ecart avec ses voisins) : meme regle que l'ancien test sur 15 ans.
Usage : assembler.py <archive.csv.gz> <nq.csv.gz du bilan> <sortie.csv.gz>"""
import csv, gzip, sys

archive, recent, sortie = sys.argv[1:4]
n = corriges = 0; prec = None
with gzip.open(sortie, "wt", newline="", compresslevel=4) as f:
    f.write("t,o,h,l,c,v,contrat\n")
    for source, garde in ((archive, lambda t: t < "2025-09-24"), (recent, lambda t: t >= "2025-09-24")):
        for r in csv.DictReader(gzip.open(source, "rt")):
            t = r["t"]
            if not garde(t): continue
            o, h, l, c = (float(r[k]) for k in "ohlc")
            if prec and prec[0] == t[:10]:
                faux = lambda x: min(abs(x - prec[1]), abs(x - c)) > max(300, 0.01 * c)
                if faux(o): o = prec[1]; corriges += 1
                if faux(h): h = max(o, c); corriges += 1
                if faux(l): l = min(o, c); corriges += 1
            h, l = max(o, h, c), min(o, l, c); prec = (t[:10], c); n += 1
            f.write(f"{t},{o},{h},{l},{c},{r.get('v') or 0},{r.get('contrat') or 0}\n")
print(f"{n} minutes, {corriges} prix corriges")
