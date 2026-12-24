"""La liste des trades du Supertrend depuis le 28 septembre 2026, avec le solde apres chaque trade.
Usage : python3 bilan_robots/trades.py <dossier prepare par refaire.sh> [<sortie json>]
Chaque prix d'entree et de sortie est compare aux minutes du NQ : un ecart arrete le script."""
import json, sys
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo
SORTIE = sys.argv.pop(2) if len(sys.argv) > 2 else None      # bilan.py lit aussi les arguments
from bilan import DEBUT, MINUTES, baisses, lire, seances


def paris(jour, minute):
    t = datetime.fromisoformat(jour).replace(hour=9, minute=30, tzinfo=ZoneInfo("America/New_York")) + timedelta(minutes=minute)
    return t.astimezone(ZoneInfo("Europe/Paris")).strftime("%H:%M")


trades = [t for t in lire("supertrend.csv") if t["j"] >= DEBUT]; solde, lignes = 50000.0, []
for n, t in enumerate(trades, 1):
    d = MINUTES[t["j"]]; fin = t["mo"] == 385
    assert abs(d[t["mi"]][0] - t["e"]) < 1e-9 and abs((d[384][3] if fin else d[t["mo"]][0]) - t["s"]) < 1e-9, f"prix faux : trade {n}"
    solde += t["gain"]
    lignes.append(dict(n=n, jour=t["j"], sens="Achat" if t["sens"] > 0 else "Vente", heure_entree=paris(t["j"], t["mi"]), prix_entree=t["e"], heure_sortie=paris(t["j"], t["mo"]), prix_sortie=t["s"],
                       sortie="Fin de séance" if fin else "Retournement", resultat=t["gain"], solde=solde, issue="Gagnant" if t["gain"] > 0 else "Perdant"))
total, soir, minute = baisses(seances(trades, None), DEBUT); assert abs(50000 + total - solde) < 1e-6
g = [x["resultat"] for x in lignes if x["issue"] == "Gagnant"]; p = [x["resultat"] for x in lignes if x["issue"] == "Perdant"]
print(f"{len(lignes)} trades en {len({x['jour'] for x in lignes})} seances, tous les prix verifies ; solde {solde:.2f} $")
print(f"{len(g)} gagnants, {sum(g):+.2f} $, {sum(g) / len(g):+.0f} $ en moyenne ; {len(p)} perdants, {sum(p):+.2f} $, {sum(p) / len(p):+.0f} $ en moyenne")
for x in ("Fin de séance", "Retournement"):
    q = [y["resultat"] for y in lignes if y["sortie"] == x]; print(f"{x} : {len(q)} trades, {sum(y > 0 for y in q)} gagnants, {sum(q):+.2f} $")
print(f"pire baisse a la minute {minute[0]:+.2f} $ ({minute[1]} -> {minute[2]}), le soir {soir[0]:+.2f} $ ({soir[1]} -> {soir[2]})")
for x in lignes: print(f"{x['n']:3d} {x['jour']} {x['sens']} {x['heure_entree']} a {x['prix_entree']:.2f}, sortie {x['heure_sortie']} a {x['prix_sortie']:.2f} ({x['sortie']}) : {x['resultat']:+9.2f} $, solde {x['solde']:9.2f} $")
if SORTIE:
    code = dict(label="trades.py", value=Path(__file__).read_text(), type="code", lang="python"); prix = dict(label="Prix", value=f"Minutes du NQ, du {lignes[0]['jour']} au {lignes[-1]['jour']}")
    vues = [dict(vue=v, montant=x[0], du=x[1], au=x[2]) for v, x in (("a la minute", minute), ("le soir", soir))]
    json.dump(dict(rows=lignes, baisses=vues, meta=[code, prix]), open(SORTIE, "w"), ensure_ascii=False)
