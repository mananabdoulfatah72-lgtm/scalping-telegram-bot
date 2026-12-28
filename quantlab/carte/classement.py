"""Cartographie des 177 idees : famille de la mission, source d'information, marche, horizon.
Classement fait a la main, une ligne par idee ; les totaux doivent redonner 177 idees et 453 experiences."""
import collections, json, os, sys

P = os.environ["P"]
FAMILLES = {
    "A1": "Suivi de tendance", "A2": "Retour à la moyenne", "A3": "Arbitrage statistique, portage",
    "A4": "Élan (momentum)", "A5": "Cassure de volatilité", "A6": "Heures et dates régulières",
    "A7": "Régimes de volatilité", "B1": "Déséquilibre du carnet, microprix", "B2": "Absorption",
    "B3": "Flux d'ordres agressif", "B4": "Profondeur et liquidité", "B5": "Théorie des enchères",
    "C1": "Apprentissage automatique", "C2": "Machines à règles et tournois", "D1": "Annonces économiques, Fed, résultats",
    "D2": "Texte des nouvelles", "D3": "Flux institutionnels à date fixe", "D4": "Relations entre marchés",
    "E1": "Options et gamma", "E2": "Crypto", "E3": "Taille, compte, assemblages", "O": "Outils et robots suivis"}
SOURCES = {"PR": "Prix passé du même marché", "PA": "Prix d'autres marchés", "CA": "Heure ou date connue",
           "EV": "Surprise d'une annonce", "FL": "Flux d'ordres et carnet", "OP": "Options, volatilité implicite",
           "FF": "Flux forcé calculé (fonds, indices, Trésor)", "PO": "Positions, financement, liquidations",
           "PH": "Physique : météo, stocks, récoltes", "TX": "Texte et attention", "MX": "Mélange de plusieurs sources", "--": "Sans objet (outil, taille)"}
MARCHES = {"IA": "Indices actions US", "IX": "Autres indices", "TX": "Taux", "ME": "Métaux", "EN": "Énergie",
           "AG": "Agricoles", "DV": "Devises", "CR": "Crypto", "MU": "Panier de nombreux marchés"}
HORIZONS = {"S": "Secondes", "M": "Minutes à 2 heures", "J": "La séance", "N": "La nuit", "Q": "1 à 10 jours", "W": "Semaines et plus", "-": "Sans objet"}
# numero : famille, source, marches (le premier est le principal), horizon
T = """
1 A5 PR IA J|2 A5 PR IA J|3 A5 MX IA J|4 A2 PR IA J|5 E3 MX IA J|6 B3 FL IA J|7 A2 PR IA Q|8 A2 PR IA Q|9 A7 OP IA N|10 A6 CA IA N
11 A6 CA IA Q|12 A6 CA IA N|13 A4 PR IA M|14 A5 PR IA J|15 C2 PR IA J|16 C2 PR IA J|17 E1 OP IA J|18 C2 PR IA J|19 C1 PR IA J|20 A6 PR MU M
21 C2 PR MU J|22 D4 PA MU J|23 A2 PR MU Q|24 A1 PR IA J|25 D4 PA IA J|26 C2 PR IA J|27 C2 PR MU J|28 C2 PR MU Q|29 B3 FL IA M|30 A6 CA MU J
31 A6 CA MU J|32 B3 FL IA M|33 B2 FL IA M|34 A1 PR MU W|35 A1 PR MU W|36 A3 PA DV W|37 A4 PA MU W|38 D1 CA IA Q|39 A7 PR IA Q|40 A3 PA MU W
41 A3 PA MU Q|42 A4 PA IA W|43 E2 CA CR J|44 E3 -- IA -|45 E3 -- IA -|46 A2 PR IA J|47 D1 EV IA M|48 A2 PR IA M|49 C2 PR MU M|50 C2 PR CR M
51 C1 PR MU J|52 C2 PR MU N|53 E3 PR IA J|54 C2 PR MU M|55 E1 OP IA J|56 D1 EV IA J|57 D3 FF IA J|58 D1 CA IA N|59 B5 PR IA J|60 A2 PR IA J
61 A5 PR IA J|62 A5 PR IA J|63 A5 PR IA J|64 A2 PR IA J|65 A7 PR IA J|66 A4 PR IA J|67 B5 PR IA J|68 A7 PR IA J|69 A4 PR IA J|70 A5 PR IA J
71 A1 PR IA J|72 A2 PR IA J|73 A2 PR IA J|74 A1 PR IA J|75 A4 PR IA J|76 A5 PR IA J|77 O MX MU -|78 A6 CA MU M|79 A5 PR MU J|80 C1 PR IA J
81 E2 PR CR M|82 A2 PR IA J|83 D1 PA IA J|84 A6 CA IA M|85 A5 PR IA J|86 A5 PR ME J|87 D1 CA IA N|88 D4 PA IA J|89 E1 OP IA J|90 E1 OP IA J
91 E1 OP IA Q|92 O PR CR M|93 B3 FL IA M|94 E3 PR IA J|95 D3 FF DV M|96 D3 PO IA W|97 B3 FL IA S|98 B4 FL IA S|99 B1 FL IA M|100 D4 PA IA N
101 D1 PA IA W|102 E1 OP IA Q|103 E1 OP IA J|104 C2 MX IA J|105 C1 MX IA J|106 A5 PR IA J|107 A5 PR IA J|108 C2 PR IA J|109 A1 PR IA J|110 A6 PR IA M
111 A6 CA IA J|112 C1 PA MU -|113 C2 PR IA J|114 C1 PR IA J|115 C1 PR IA J|116 E3 PR IA J|117 A7 PR IA J|118 A1 PR IA J|119 E1 OP IA M|120 A1 PR MU J
121 C1 PR IA J|122 A2 PR IA J|123 A1 PR MU W|124 A4 PR MU W|125 E2 PR CR W|126 A5 OP IA J|127 A4 PR IA M|128 A1 PR IA J|129 A6 CA IA N|130 D4 PA IA M
131 D4 PA IA J|132 C1 PR IA J|133 C1 PR IA J|134 A7 PR IA J|135 A1 PR IA J|136 E3 PR IA J|137 O -- IA -|138 A1 PR IA W|139 A2 PR IA Q|140 O -- MU -
141 A7 FL IA J|142 C2 PR MU J|143 C2 PR IA J|144 D4 PA MU J|145 C1 PR IA J|146 C1 MX IA Q|147 A1 PR IA J|148 E1 OP IA M|149 E1 OP IA M|150 E1 OP IA M
151 B2 FL IA M|152 B3 FL IA M|153 E3 MX IA M|154 C2 MX IA M|155 B3 FL IA M|156 A7 MX IA J|157 E1 OP IA M|158 A1 PR IA M|159 E3 MX IA M|160 A6 CA MU N
161 A6 CA ME N|162 A5 PR MU N|163 D4 PA IX J|164 D3 FF IA Q|165 E1 FF IA Q|166 E1 CA IA Q|167 D3 FF IA J|168 B5 FL IA M|169 E1 CA IA M|170 D3 FF IA J
171 D3 FF IA Q|172 E1 OP IA J|173 D3 FF IA Q|174 A2 PR IA J|175 E1 CA IA J|176 D4 PA IA J|177 C2 PR IA J
"""


def lire():
    L = [json.loads(x) for x in open(f"{P}/alpha/inventaire.jsonl")]
    ids = collections.OrderedDict()
    for d in L: ids.setdefault((d["famille"], d["idee"]), []).append(d)
    C = {}
    for x in T.replace("\n", "|").split("|"):
        if x.strip():
            n, f, s, m, h = x.split(); n = int(n)
            assert n not in C and f in FAMILLES and s in SOURCES and m in MARCHES and h in HORIZONS, x
            C[n] = (f, s, m, h)
    assert len(ids) == 177 and sorted(C) == list(range(1, 178)), (len(ids), len(C))
    R = [{"n": n, "code": v[0]["famille"], "idee": k[1], "famille": C[n][0], "source": C[n][1], "marche": C[n][2], "horizon": C[n][3],
          "exp": [x["statut"] for x in v], "ids": [x["id"] for x in v]} for n, (k, v) in enumerate(ids.items(), 1)]
    assert sum(len(r["exp"]) for r in R) == 453
    return R


RANG = ["référence", "incertaine", "invalidée", "jamais jugée", "outil"]   # meme regle que le rapport livre (inventaire.py)


def etat(r):
    """Etat d'une idee, avec la regle du rapport livre : 101 invalidees, 31 incertaines, 30 jamais jugees, 15 outils et references."""
    return "outil" if r["idee"].startswith("Outils, contrôles") else min(r["exp"], key=RANG.index)


if __name__ == "__main__":
    R = lire(); [r.update(etat=etat(r)) for r in R]; json.dump(R, open("carte.json", "w"), ensure_ascii=False, indent=0)
    print("famille | idees | exp | invalidees incertaines jamais reference outil (experiences)")
    for f, nom in FAMILLES.items():
        r = [x for x in R if x["famille"] == f]; c = collections.Counter(s for x in r for s in x["exp"]); e = collections.Counter(etat(x) for x in r)
        print(f"{f} {nom[:38]:38s} {len(r):3d} {sum(c.values()):4d}  exp {c['invalidée']:3d} {c['incertaine']:3d} {c['jamais jugée']:3d} {c['référence']:3d} {c['outil']:3d}   idees {dict(e)}")
    for nom, axe, val in (("source", "source", SOURCES), ("horizon", "horizon", HORIZONS)):
        print(f"\n{nom} x marche (idees/experiences)"); print(" " * 44 + "".join(f"{m:>9s}" for m in MARCHES))
        for s, t in val.items():
            print(f"{t[:43]:44s}" + "".join((lambda a: f"{len(a):4d}/{sum(len(x['exp']) for x in a):<4d}" if a else "     .   ")([x for x in R if x[axe] == s and x["marche"] == m]) for m in MARCHES))
    t = collections.Counter(r["etat"] for r in R); print("total", len(R), sum(len(x["exp"]) for x in R), dict(t))
    assert (t["invalidée"], t["incertaine"], t["jamais jugée"], t["outil"] + t["référence"]) == (101, 31, 30, 15), t
