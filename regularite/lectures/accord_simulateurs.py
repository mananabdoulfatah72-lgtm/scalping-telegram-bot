"""Accord entre les deux simulateurs de comptes : celui des candidates (challenge.py) et celui de l'audit (existant/propfirm.py), sur les memes strategies existantes et les memes tirages. Puis accord des chemins minute par minute."""
import chemins
import os, sys; sys.path.insert(0, os.environ["AUD"]); os.chdir(os.environ["AUD"])
from base import *
sys.modules.pop("prix", None); sys.path.insert(0, os.environ["REG"]); import challenge as Cp, prix as PR, familles as Fa, moteur as M
D = PR.lire(); assert (D.J == J).all(); X = Fa.contexte(D.NQ, D.court); an = np.array([int(j[:4]) for j in J]); i = np.flatnonzero(X.ok & (an >= 2014)); s = i[Cp.blocs(1, 10_000, 504, len(i), 20.0)]; dates = np.zeros(len(J), np.int64); zero = np.zeros((1, 1), np.int16)
t, inv = A.supertrend(S); Z = A.zone(S, q1=True, c2=True); f32 = lambda x: np.ascontiguousarray(x, np.float32)
for nom, T in (("Zone + C2 + Q1", Z), ("Supertrend 10-3", t), ("C inverse", t[inv])):
    for n in (1, 2):
        a = A.journees(S, T, n=n, limite=1000.0); r = F.simuler(F.Jeu(a), s, G); u = Cp.Jeu([(f32(a[0]), f32(a[1]), a[2], a[3])]).simuler(s, "Référence", zero, dates); m = ((r[:, 0] == u[:, 0]) & ((r[:, 1] == u[:, 1]) | (r[:, 0] == F.EN_COURS))).mean(); v = lambda x: f"3 mois {((x[:, 0] == 2) & (x[:, 1] <= 63)).mean():.2%}, total {(x[:, 0] == 2).mean():.2%}, perdu {(x[:, 0] == 1).mean():.2%}"; print(f"{nom}, {n} MNQ : meme issue et meme jour {m:.2%} | audit {v(r)} | candidates {v(u)}", flush=True)
P = np.zeros((len(J), 390), np.float32)
for x in Z: P[int(x[0]), int(x[2]):int(x[3]) + 1] = x[1]
lo, hi, g, nt = Cp.chemins(D, dict(jour=P), i); a = A.journees(S, Z, limite=1e12); e = g - a[2][i]; print("gain par seance, sans arret du jour : ecart moyen", round(float(e.mean()), 3), "$, ecart le plus grand", round(float(np.abs(e).max()), 2), "$, somme", round(float(g.sum())), "contre", round(float(a[2][i].sum())), "| correlation", round(float(np.corrcoef(g, a[2][i])[0, 1]), 6), "| pire minute, ecart median", round(float(np.median(np.abs(lo.min(1) - a[0][i].min(1)))), 3), "$")
