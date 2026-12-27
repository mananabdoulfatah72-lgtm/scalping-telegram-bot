"""Prix du NQ et de l'ES : seances a la minute (9 h 30 - 16 h) et nuits a l'heure (18 h - 9 h 30), rangees par seance du NQ. Lecture seule, depuis l'historique Git.
Aucun prix n'est ecrit dans le depot : le cache vit ailleurs (REGULARITE_CACHE)."""
import datetime as dt, gzip, hashlib, io, os, subprocess
from dataclasses import dataclass, field
from pathlib import Path
import numpy as np, pandas as pd
RACINE = Path(__file__).resolve().parent.parent
CACHE = Path(os.environ.get("REGULARITE_CACHE", Path.home() / ".cache/regularite"))
K = "7f06a9888f2886ce1741845d09ef9778c96e4016"; ROBOT = "f569a717ac66b265b400de388d024a6329c2c8c0"
FICHIERS = {"NQ": (K, "intraday/donnees/nasdaq100_1min.csv.gz"), "ES": (K, "intraday/donnees/sp500_1min.csv.gz"), "NQ_robot": (ROBOT, "zone/robot/nq_1min.csv.gz"), "NQ_nuit": (K, "nuit/donnees/nasdaq100_1h.csv.gz"), "ES_nuit": (K, "nuit/donnees/sp500_1h.csv.gz")}
FED = ("7b74a5a438486427043ab7c1933523c9bf536245", "ml/arene/donnees/fomc.txt")
BASCULE = "2025-09-24"; DERNIERE = "2026-12-23"; MIN = 390; HEURES = [18, 19, 20, 21, 22, 23, 0, 1, 2, 3, 4, 5, 6, 7, 8]      # la barre de 9 h deborde sur la seance : jamais utilisee
NQ_JOUR, ES_JOUR = 28143.5, 7744.25; PT = {"NQ": 2.0, "ES": 5.0}; NOTIONNEL = {"NQ": NQ_JOUR * 2, "ES": ES_JOUR * 5}      # valeur d'un micro au dernier prix connu (NQ 23/12/2026, ES 28/09/2026)


def _git(commit, chemin): return subprocess.run(["git", "-C", str(RACINE), "show", f"{commit}:{chemin}"], capture_output=True, check=True).stdout
def _table(cle): b = _git(*FICHIERS[cle]); return pd.read_csv(io.BytesIO(gzip.decompress(b))), hashlib.sha256(b).hexdigest()


def feries(a):
    """Jours feries de la Bourse de New York, par regle."""
    d = dt.date; lundi = lambda m, n: [x for x in (d(a, m, i) for i in range(1, 29)) if x.weekday() == 0][n - 1]; dernier = max(x for x in (d(a, 5, i) for i in range(25, 32)) if x.weekday() == 0)
    g = a % 19; c = a // 100; h = (c - c // 4 - (8 * c + 13) // 25 + 19 * g + 15) % 30; i = h - (h // 28) * (1 - (29 // (h + 1)) * ((21 - g) // 11)); e = i - (a + a // 4 + i + 2 - c + c // 4) % 7; m = 3 + (e + 40) // 44; paques = d(a, m, e + 28 - 31 * (m // 4))
    obs = lambda x: x - dt.timedelta(1) if x.weekday() == 5 else x + dt.timedelta(1) if x.weekday() == 6 else x
    r = {lundi(1, 3), lundi(2, 3), paques - dt.timedelta(2), dernier, obs(d(a, 7, 4)), lundi(9, 1), [x for x in (d(a, 11, i) for i in range(1, 31)) if x.weekday() == 3][3], obs(d(a, 12, 25))}
    if d(a, 1, 1).weekday() != 5: r.add(obs(d(a, 1, 1)))
    if a >= 2022: r.add(obs(d(a, 6, 19)))
    return r


@dataclass
class Marche:
    """Prix [seance, minute] ; nuit : prix d'ouverture de chaque heure (18 h a 9 h, 16 points) puis 9 h 30 ; plus haut, plus bas, cloture des 15 barres de 18 h a 8 h."""
    nom: str; o: np.ndarray; h: np.ndarray; l: np.ndarray; c: np.ndarray; v: np.ndarray; contrat: np.ndarray; complete: np.ndarray; no: np.ndarray; nh: np.ndarray; nl: np.ndarray; nc: np.ndarray; nuit: np.ndarray


@dataclass
class Donnees:
    J: np.ndarray; court: np.ndarray; NQ: Marche; ES: Marche; mois: np.ndarray; expiration: np.ndarray; veille_ferie: np.ndarray; fed: np.ndarray; empreintes: dict = field(default_factory=dict)


def _faux_prix(d):
    """Meme correction que l'audit : ouverture, haut ou bas a plus de 300 points et de 1 % des deux clotures voisines."""
    j = d.t.str[:10]; avant = d.c.where(j == j.shift(-1)).shift(1); n = 0
    for col in ("o", "h", "l"):
        e = pd.concat([(d[col] - avant).abs(), (d[col] - d.c).abs()], axis=1).min(axis=1, skipna=False); x = e > np.maximum(300.0, .01 * d.c); n += int(x.sum()); d.loc[x, col] = avant[x] if col == "o" else np.nan
    d["h"] = d[["o", "h", "c"]].max(axis=1); d["l"] = d[["o", "l", "c"]].min(axis=1); return n


def _ranger(d, J):
    m = d.t.str[11:13].astype(int) * 60 + d.t.str[14:16].astype(int) - 570; d = d[(m >= 0) & (m < MIN)]; m = m[d.index].to_numpy(); s = np.searchsorted(J, d.t.str[:10].to_numpy()); X = {}
    assert len(np.unique(s * MIN + m)) == len(d), "minutes en double"
    for k in "ohlcv": x = np.full((len(J), MIN), np.nan); x[s, m] = d[k].to_numpy(float); X[k] = x
    vu = ~np.isnan(X["c"]); ct = np.zeros(len(J), np.int64); ct[s] = d.contrat.to_numpy(); assert (ct[s] == d.contrat.to_numpy()).all()
    ok = vu[:, 0] & vu[:, -1] & (vu.sum(1) >= 370); c = pd.DataFrame(X["c"]).ffill(axis=1).to_numpy(); return *(np.where(vu, X[k], c) for k in "ohl"), c, np.nan_to_num(X["v"]), ct, ok


def _nuits(d, J, o, ct):
    t = pd.to_datetime(d.t); h = t.dt.hour.to_numpy(); s = np.where(h >= 18, (t + pd.Timedelta(days=1)).dt.strftime("%Y-%m-%d"), t.dt.strftime("%Y-%m-%d")); i = np.searchsorted(J, s); i = np.where((i < len(J)) & (J[np.minimum(i, len(J) - 1)] == s), i, -1)
    pos = {x: k for k, x in enumerate(HEURES + [9])}; k = np.array([pos.get(x, -1) for x in h]); g = (i >= 0) & (k >= 0); S = len(J); no = np.full((S, 17), np.nan); nh, nl, nc = (np.full((S, 15), np.nan) for _ in range(3)); cc = np.zeros((S, 16), np.int64)
    no[i[g], k[g]] = d.o.to_numpy(float)[g]; cc[i[g], k[g]] = d.contrat.to_numpy()[g]; q = g & (k < 15)
    for x, y in ((nh, "h"), (nl, "l"), (nc, "c")): x[i[q], k[q]] = d[y].to_numpy(float)[q]
    no[:, 16] = o[:, 0]; ok = ~np.isnan(no).any(1) & (cc == ct[:, None]).all(1); return no, nh, nl, nc, ok


def lire(cache=True):
    f = CACHE / "donnees.npz"
    if cache and f.exists():
        z = np.load(f, allow_pickle=True); M = lambda n: Marche(n, *(z[f"{n}_{k}"] for k in ("o", "h", "l", "c", "v", "contrat", "complete", "no", "nh", "nl", "nc", "nuit"))); return Donnees(z["J"], z["court"], M("NQ"), M("ES"), z["mois"], z["expiration"], z["veille_ferie"], z["fed"], z["empreintes"].item())
    T = {k: _table(k) for k in FICHIERS}; col = ["t", "o", "h", "l", "c", "v", "contrat"]; a, b = T["NQ"][0], T["NQ_robot"][0]; nq = pd.concat([a.loc[a.t < BASCULE, col], b.loc[b.t >= BASCULE, col]], ignore_index=True); nq = nq[nq.t.str[:10] <= DERNIERE].reset_index(drop=True); _faux_prix(nq)
    J = np.unique(nq.t.str[:10].to_numpy()).astype("U10"); es = T["ES"][0][col].copy(); es = es[np.isin(es.t.str[:10].to_numpy(), J)].reset_index(drop=True); R = {}
    for n, d in (("NQ", nq), ("ES", es)): x = _ranger(d, J); R[n] = Marche(n, *x, *_nuits(T[f"{n}_nuit"][0], J, x[0], x[5]))
    D = [dt.date.fromisoformat(j) for j in J]; F = set().union(*(feries(y) for y in range(2010, 2028))); un = dt.timedelta(1)
    def court(d):          # memes regles que le robot de la zone : feries ou le future cote quand meme, et veilles de fete a seance courte
        m, n, w = d.month, d.day, d.weekday(); return d in F or (m == 7 and w < 5 and (n == 3 or (n in (4, 5) and d in F))) or (m == 11 and w == 4 and 23 <= n <= 29) or (m == 12 and n == 24)
    ouvre = lambda d: d.weekday() < 5 and d not in F
    def suivant(d):
        d += un
        while not ouvre(d): d += un
        return d
    def precedent(d):
        d -= un
        while not ouvre(d): d -= un
        return d
    dernier = np.array([suivant(d).month != d.month for d in D]); debut = np.array([precedent(d).month != d.month or precedent(precedent(d)).month != d.month or precedent(precedent(precedent(d))).month != d.month for d in D])
    v3 = lambda d: [x for x in (dt.date(d.year, d.month, i) for i in range(15, 22)) if x.weekday() == 4][0]; exp = np.array([d - dt.timedelta(d.weekday()) <= v3(d) <= d + dt.timedelta(4 - min(d.weekday(), 4)) for d in D])
    def vf(d):
        x = d + un
        while x.weekday() >= 5: x += un
        return x in F
    fed = np.isin(J, [x.strip() for x in _git(*FED).decode().splitlines() if x[:1].isdigit()]); r = Donnees(J, np.array([court(d) for d in D]), R["NQ"], R["ES"], dernier | debut, exp, np.array([vf(d) for d in D]), fed, {k: v[1] for k, v in T.items()})
    CACHE.mkdir(parents=True, exist_ok=True); t = f.with_suffix(f".{os.getpid()}.npz"); np.savez(t, J=J, court=r.court, mois=r.mois, expiration=r.expiration, veille_ferie=r.veille_ferie, fed=r.fed, empreintes=np.array(r.empreintes, dtype=object), **{f"{n}_{k}": getattr(R[n], k) for n in R for k in ("o", "h", "l", "c", "v", "contrat", "complete", "no", "nh", "nl", "nc", "nuit")}); t.replace(f); return r


if __name__ == "__main__":
    D = lire(False); print(len(D.J), D.J[0], D.J[-1], "| completes NQ", D.NQ.complete.sum(), "ES", D.ES.complete.sum(), "| nuits NQ", D.NQ.nuit.sum(), "ES", D.ES.nuit.sum(), "| courtes", D.court.sum(), "| mois", D.mois.sum(), "expiration", D.expiration.sum(), "veille", D.veille_ferie.sum(), "fed", D.fed.sum())
