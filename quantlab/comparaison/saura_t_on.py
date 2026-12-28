"""« Si l'effet existe, le prouverait-on ? » Meme calcul pour toutes les pistes, avec les donnees deja en main ou gratuites. Aucun prix n'est lu ici : seulement des nombres de cas, des frais et des bruits deja mesures, et les tailles d'effet ecrites dans les etudes.
t attendu avant frais = effet avant frais / bruit x racine(nombre de cas). Chance = probabilite de depasser le seuil du budget d'erreur.
Taille de l'effet : celle de l'etude s'il y en a une, sinon celle qui laisserait un Sharpe de 1 apres frais (« utile »)."""
import json, math, os
from statistics import NormalDist
N = NormalDist(); P = os.environ["P"]; Q = {(r["id"], r["mesure"]): r for r in json.load(open(f"{P}/quantlab/hypotheses/puissance.json"))["lignes"]}; R5 = json.load(open(f"{P}/quantlab/hypotheses/puissance_conditions.json"))["LAB-05"]; CH = {(x["effet"], x["part_du_choc_ordinaire"]): x for x in json.load(open(f"{P}/lab02/puissance/chances.json"))}
def seuil(*k): return N.inv_cdf(1 - sum(.05 / (i * (i + 1)) for i in k) / len(k))
s34, s56 = seuil(3, 4), seuil(5, 6); r = lambda x: round(x, 2); L = []


def utile(nom, mesure, par_an, s):
    """Effet qui laisse un Sharpe net de 1 : gain net par trade = bruit / racine(trades par an)."""
    q = next(v for k, v in Q.items() if k[0] == nom and k[1].startswith(mesure)); n, b, f = q["observations"], q["bruit_pb"], q["frais_pb"]; net = b / math.sqrt(par_an); brut = net + f; t = brut / b * math.sqrt(n); tn = net / b * math.sqrt(n)
    return dict(piste=nom, taille="Sharpe net de 1", cas=n, effet_avant_frais_pb=round(brut, 1), t_avant_frais=r(t), t_apres_frais=r(tn), seuil=r(s), chance_avant_frais=r(1 - N.cdf(s - t)), chance_apres_frais_t2=r(1 - N.cdf(2 - tn)))


def publie(nom, mesure, s):
    q = next(v for k, v in Q.items() if k[0] == nom and k[1].startswith(mesure)); n, b, f = q["observations"], q["bruit_pb"], q["frais_pb"]; e = q["publie"]["effet_brut_pb"]; t, tn = e / b * math.sqrt(n), (e - f) / b * math.sqrt(n)
    return dict(piste=nom, taille="celle de l'etude", cas=n, effet_avant_frais_pb=e, t_avant_frais=r(t), t_apres_frais=r(tn), seuil=r(s), chance_avant_frais=r(1 - N.cdf(s - t)), chance_apres_frais_t2=r(1 - N.cdf(2 - tn)))


x = CH[(.27, 0.)]; L.append(dict(piste="LAB-02", taille="Sharpe net de 1", cas="4 504 heures de purge", seuil=r(s34), chance_mecanisme=r(x["preuve"]), chance_jusqu_a_suivre=r(x["a_suivre"])))
L += [utile("LAB-04", "gaz", 80, s56), publie("LAB-06", "ZN", s56), dict(piste="LAB-05", taille="celle supposee depuis l'etude, puis la moitie", cas=29400, chance=R5["publie"]["toutes"], chance_si_moitie=R5["moitie"]["toutes"])]
# LAB-10 : Sharpe de 0,5 trouve par les auteurs sur la periode recente ; 540 rapports, 52 par an
t = .5 * math.sqrt(540 / 52); L.append(dict(piste="LAB-10", taille="celle de l'etude (Sharpe 0,5)", cas=540, t_apres_frais=r(t), seuil=r(s56), chance=r(1 - N.cdf(s56 - t))))
# LAB-08 : 160 annonces, critere de 55 % : ce que fait une piece de monnaie
from math import comb
k = math.ceil(.55 * 160); L.append(dict(piste="LAB-08", cas=160, hasard_passe_55_pour_cent=r(sum(comb(160, i) for i in range(k, 161)) / 2 ** 160)))
L += [dict(piste="60/40", taille="Sharpe de 1", chance=.31, source="protocole scelle, section 10"), dict(piste="Nouvelles", taille="Sharpe de 1", chance=.84, source="protocole scelle, section 10")]
for x in L: print(json.dumps(x, ensure_ascii=False))
json.dump(L, open(f"{P}/comparaison/donnees/saura_t_on.json", "w"), indent=1, ensure_ascii=False)
