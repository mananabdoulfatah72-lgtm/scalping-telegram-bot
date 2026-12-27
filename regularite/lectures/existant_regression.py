"""Lectures sans effet sur le verdict : (1) ce que M2 gagne et que les strategies existantes n'expliquent pas ; (2) le repere mixte du protocole. Gains des strategies existantes : moteur de l'audit, 1 MNQ."""
import chemins
import os, sys, json; sys.path.insert(0, os.environ["AUD"]); os.chdir(os.environ["AUD"])
from base import *
sys.path.append(os.environ["REG"] + "/../labo"); sys.path.append(os.environ["REG"])
import importlib.util as iu
def mod(n): s = iu.spec_from_file_location(n + "_reg", f"{os.environ['REG']}/{n}.py"); m = iu.module_from_spec(s); s.loader.exec_module(m); return m
Me = mod("mesures"); z = np.load(os.environ["REGULARITE_CACHE"] + "/ouverture_controle.npz"); assert (z["J"] == J).all(); an = np.array([int(j[:4]) for j in J]); ok = z["ok"]; I = ok & (an >= 2014); PERI = {"2014-2026": (2014, 2026), "2014-2018": (2014, 2018), "2019-2022": (2019, 2022), "2023-2026": (2023, 2026)}
t, inv = A.supertrend(S); E = {"Zone + C2 + Q1": reel(jeu("Zone + C2 + Q1"))[0], "Zone + Q1, Supertrend en secours": reel(jeu("Zone + Q1, Supertrend en secours"))[0], "Supertrend": reel(F.Jeu(A.journees(S, t, limite=1000.0)))[0], "C inverse": reel(F.Jeu(A.journees(S, t[inv], limite=1000.0)))[0]}
import statsmodels.api as sm
def regression(y, X):
    r = sm.OLS(y, sm.add_constant(np.column_stack(X))).fit(cov_type="HAC", cov_kwds=dict(maxlags=8)); return dict(alpha=float(r.params[0]), t_alpha=float(r.tvalues[0]), pentes=[round(float(v), 2) for v in r.params[1:]], r2=float(r.rsquared))
R = {}; Y = {"K5, 250 $": z["K5_250"], "M2, fractions": z["source_M2"] , "K2, 250 $": z["K2_250"]}
for n, y in Y.items():
    for p, (a, b) in PERI.items(): i = I & (an >= a) & (an <= b); R[f"{n} | {p}"] = regression(y[i], [E[k][i] for k in ("Zone + C2 + Q1", "Supertrend", "C inverse")])
for k, v in R.items(): print(k, {a: (round(b, 2) if not isinstance(b, list) else b) for a, b in v.items()})
i = I; print("correlations 2014-2026 :"); print(pd.DataFrame({**{k: v[i] for k, v in E.items()}, "K5": z["K5_250"][i], "M2 fractions": z["source_M2"][i], "nuit": z["source_F12"][i]}).corr().round(2).to_string())
def parts(L):
    """Parts de risque egales : chaque source divisee par son ecart-type mesure sur le passe, chaque 1er janvier."""
    g = np.zeros(len(J))
    for a in range(2014, 2027): av = ok & (an < a); q = ok & (an == a); g[q] = sum(x[q] / x[av].std() for x in L)
    return g
MIX = {"Zone + C2 + Q1 seule": [E["Zone + C2 + Q1"]], "Zone + C2 + Q1, M, nuit (repere du protocole)": [E["Zone + C2 + Q1"], z["source_M"], z["source_F12"]], "Zone + C2 + Q1, M2, nuit": [E["Zone + C2 + Q1"], z["source_M2"], z["source_F12"]], "Zone + C2 + Q1, M2": [E["Zone + C2 + Q1"], z["source_M2"]], "Zone + Q1 avec Supertrend en secours, M2": [E["Zone + Q1, Supertrend en secours"], z["source_M2"]], "Zone + Q1 avec Supertrend en secours seule": [E["Zone + Q1, Supertrend en secours"]]}; L = []
for n, l in MIX.items():
    g = parts(l)
    for p, (a, b) in PERI.items(): q = I & (an >= a) & (an <= b); r = Me.resume(g[q], J[q]); L.append(dict(melange=n, periode=p, **{c: round(float(r[c]), 3) for c in ("t", "sharpe", "semaines", "mois", "pf", "part10")}))
d = pd.DataFrame(L); print("melanges en fractions (contrats entiers non appliques) :"); print(d.pivot(index="melange", columns="periode", values="sharpe").to_string()); print(d[d.periode == "2014-2026"].to_string(index=False)); json.dump(dict(regressions=R, melanges=L), open(os.environ["REG"] + "/resultats/lectures_existant.json", "w"), ensure_ascii=False, indent=1)
