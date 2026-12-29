"""Second programme, batterie 5 (gaz la nuit), ecrit a partir de PROTOCOLE.md seul."""
import argparse, glob, os
import numpy as np
import pandas as pd

ICI = os.path.dirname(os.path.abspath(__file__))
METEO = os.path.join(ICI, "..", "donnees", "meteo")
VILLES = os.path.join(ICI, "..", "..", "b3", "donnees", "villes.csv")
DEBUT, FIN = "2017-01-03", "2021-12-31"
DEBUT_HEURES = "2018-09-01"
# passes : 0 = 12 h (veille), 1 = 18 h (veille), 2 = 0 h, 3 = 6 h
DECAL = [-720, -360, 0, 360]            # debut de passe, minutes depuis 0 h UTC de D
SIGNAUX = {                             # nom : (a, b, composantes, nb jours, minimum)
    "18h": (0, 1, [(0, 1)], 12, 8), "0h": (1, 2, [(1, 2)], 12, 8),
    "6h": (2, 3, [(2, 3)], 12, 8), "18h+0h": (0, 2, [(0, 1), (1, 2)], 12, 8),
    "18h+0h+6h": (0, 3, [(0, 1), (1, 2), (2, 3)], 12, 8),
    "18h, 9 jours": (0, 1, [(0, 1)], 9, 6), "0h, 9 jours": (1, 2, [(1, 2)], 9, 6),
    "6h, 9 jours": (2, 3, [(2, 3)], 9, 6),
}
BASE = list(SIGNAUX)[:5]
SIMPLES = BASE[:3]
PARTIELS = list(SIGNAUX)[5:]
SORTIES = [15, 30, 60, 120, "prochaine"]


def variantes():
    v = []
    def ajoute(fam, sig, d, s, sens):
        v.append(dict(numero=81 + len(v), famille=fam, signal=sig, delai=d, sortie=s, sens=sens))
    for fam, sigs, delais, sorties, sens in [
        ("Deux sens", BASE, [0, 30, 60], SORTIES, ["direct", "inverse"]),
        ("Achat seul", BASE, [0, 30, 60], SORTIES, ["achat"]),
        ("Vente seule", BASE, [0, 30, 60], SORTIES, ["vente"]),
        ("Après confirmation", SIMPLES, [0], SORTIES, ["direct", "inverse"]),
        ("Sur correction", SIMPLES, [0], [60, 120, "prochaine"], ["direct"]),
        ("Passes d'accord", BASE[3:], [0], SORTIES, ["direct", "inverse"]),
        ("Publication partielle", PARTIELS, [0], SORTIES, ["direct", "inverse"]),
    ]:
        for sig in sigs:
            for d in delais:
                for s in sorties:
                    for x in sens:
                        ajoute(fam, sig, d, s, x)
    assert len(v) == 389
    return v


def est_pleine(j):
    """Exclut les demi-seances : 3 juillet, lendemain de Thanksgiving, 24 decembre."""
    if (j.month, j.day) in ((7, 3), (12, 24)):
        return False
    nov = pd.Timestamp(j.year, 11, 1)
    thanksgiving = 1 + (3 - nov.weekday()) % 7 + 21
    return not (j.month == 11 and j.day == thanksgiving + 1)


class Cours:
    def __init__(self, dossier):
        fichiers = sorted(glob.glob(os.path.join(dossier, "*.npz")))
        assert fichiers, "aucun cours dans " + dossier
        t, x = [], []
        for f in fichiers:
            z = np.load(f)
            t.append(z["t"]); x.append(z["x"])
        self.t = np.concatenate(t).astype(np.int64)
        x = np.concatenate(x).astype(np.float64)
        o = np.argsort(self.t, kind="stable")
        self.t, x = self.t[o], x[o]
        assert np.all(np.diff(self.t) > 0)
        self.bo, self.bh, self.bl = x[:, 0], x[:, 1], x[:, 2]
        self.ao, self.ah, self.al = x[:, 4], x[:, 5], x[:, 6]
        self.mo = (self.bo + self.ao) / 2
        self.mh = (self.bh + self.ah) / 2
        self.ml = (self.bl + self.al) / 2

    def a(self, instant):
        """Indice de la premiere minute cotee dans [instant, instant+5] (bornes comprises), ou None."""
        i = int(np.searchsorted(self.t, instant))
        return i if i < len(self.t) and self.t[i] <= instant + 5 else None


class Base:
    def __init__(self, dossier):
        fichiers = sorted(glob.glob(os.path.join(METEO, "*.npz")))
        m = [np.load(f) for f in fichiers]
        jours = np.concatenate([z["jours"] for z in m]).astype(str)
        garde = (jours >= DEBUT) & (jours <= FIN)
        self.jours = jours[garde]
        assert np.all(self.jours[1:] > self.jours[:-1])
        temp = np.concatenate([z["moyenne"] for z in m])[garde].astype(np.float64)
        h = {12: np.concatenate([z["heures"] for z in m])[garde],
             9: np.concatenate([z["heures9"] for z in m])[garde]}
        self.N = len(self.jours)
        dates = pd.to_datetime(self.jours)
        self.pleine = np.array([est_pleine(j) for j in dates])
        minuit = dates.values.astype("datetime64[m]").astype(np.int64)
        ny = (dates + pd.Timedelta(hours=9, minutes=35)).tz_localize("America/New_York")
        self.prochaine = ny.tz_convert("UTC").tz_localize(None).values.astype("datetime64[m]").astype(np.int64)
        self.depart = minuit[:, None] + np.array(DECAL)
        # demande prevue par (seance, passe, jour)
        pop = pd.read_csv(VILLES)["millions"].values
        dj = np.abs(temp * 9 / 5 + 32 - 65)
        self.demande = dj @ pop / pop.sum()     # NaN si une ville manque
        # heure de publication (minute UTC), NaN si passe absente
        seuil = np.datetime64(DEBUT_HEURES, "m").astype(np.int64)
        present = np.isfinite(self.demande).any(axis=2)
        self.pub = {}
        for n, prudent in ((12, 360), (9, 350)):
            connue = self.depart >= seuil
            p = np.where(connue, h[n].astype(float), self.depart + prudent)
            p[connue & (h[n] < 0)] = np.nan
            p[(p - self.depart) > 540] = np.nan
            p[~present] = np.nan
            self.pub[n] = p
        self.cours = Cours(dossier)
        self.signaux = {s: self._signal(s) for s in SIGNAUX}
        self._fen, self._reac = {}, {}

    def revision(self, a, b, nj, mini):
        """Revision a -> b, NaN si passe absente, ordre non respecte ou trop peu de jours."""
        diff = self.demande[:, b, :nj] - self.demande[:, a, :nj]
        nb = np.isfinite(diff).sum(1)
        r = np.where(nb >= mini, np.nansum(diff, 1), np.nan)
        # reference a : publication du fichier complet ; b : publication utilisee par le signal
        ok = self.pub[12][:, a] < self.pub[nj if nj == 9 else 12][:, b]
        return np.where(ok, r, np.nan)

    def _signal(self, nom):
        a, b, comp, nj, mini = SIGNAUX[nom]
        r = self.revision(a, b, nj, mini)
        z = np.full(self.N, np.nan)
        for i in range(self.N):
            h = r[max(0, i - 60):i]
            h = h[np.isfinite(h)]
            if len(h) >= 36 and np.isfinite(r[i]):
                sd = h.std(ddof=1)
                if sd > 0:
                    z[i] = (r[i] - h.mean()) / sd
        accord = np.ones(self.N, bool)
        for ca, cb in comp:
            rc = self.revision(ca, cb, nj, mini)
            accord &= np.sign(np.nan_to_num(rc)) == np.sign(np.nan_to_num(z))
        return dict(z=z, b=b, nj=nj, accord=accord, existe=np.isfinite(r))

    def e0(self, b, nj):
        p = self.pub[nj][:, b]
        return np.where(np.isfinite(p), np.ceil((np.nan_to_num(p) + 5) / 5) * 5, -1).astype(np.int64)

    def habituel(self, var):
        """RMS des 30 dernieres variations presentes (au moins 20), seances pleines precedentes."""
        out = np.full(self.N, np.nan)
        passe = []
        for i in range(self.N):
            if not self.pleine[i]:
                continue
            if len(passe) >= 20:
                out[i] = np.sqrt(np.mean(np.square(passe[-30:])))
            if np.isfinite(var[i]):
                passe.append(var[i])
        return out

    def fenetre(self, nom, delai, sortie):
        s = self.signaux[nom]
        b, nj = s["b"], s["nj"]
        cle = (nom, delai, sortie)
        if cle in self._fen:
            return self._fen[cle]
        c, e0 = self.cours, self.e0(b, nj)
        ie = np.full(self.N, -1); ix = np.full(self.N, -1); var = np.full(self.N, np.nan)
        for i in np.flatnonzero(self.pleine & s["existe"] & (e0 >= 0)):
            t = e0[i] + delai
            fin = self.prochaine[i] if sortie == "prochaine" else t + sortie
            if fin <= t:
                continue
            j, k = c.a(t), c.a(fin)
            if j is None or k is None or k <= j:
                continue
            ie[i], ix[i] = j, k
            var[i] = c.mo[k] / c.mo[j] - 1
        self._fen[cle] = dict(ie=ie, ix=ix, var=var, hab=self.habituel(var))
        return self._fen[cle]

    def reaction(self, nom):
        if nom in self._reac:
            return self._reac[nom]
        s = self.signaux[nom]
        b, nj = s["b"], s["nj"]
        c, e0 = self.cours, self.e0(b, nj)
        var = np.full(self.N, np.nan); p0 = var.copy()
        for i in np.flatnonzero(self.pleine & s["existe"] & (e0 >= 0)):
            j = int(np.searchsorted(c.t, self.depart[i, b] + 195))
            k = c.a(e0[i])
            if k is None or j >= len(c.t) or c.t[j] >= e0[i]:
                continue
            p0[i] = c.mo[j]
            var[i] = c.mo[k] / c.mo[j] - 1
        self._reac[nom] = dict(var=var, p0=p0, e0=e0, hab=self.habituel(var))
        return self._reac[nom]

    def trades(self, v):
        """Liste de (seance, position, minute entree, minute sortie, prix, habituel, gain brut, gain cfd)."""
        c = self.cours
        s = self.signaux[v["signal"]]
        z = s["z"]
        fam = v["famille"]
        f = self.fenetre(v["signal"], v["delai"], v["sortie"])
        joue = self.pleine & np.isfinite(z) & (np.abs(np.nan_to_num(z)) >= 1) & np.isfinite(f["hab"]) & (f["hab"] > 0)
        sz = np.sign(np.nan_to_num(z))
        if fam == "Achat seul":
            joue &= sz > 0
        if fam == "Vente seule":
            joue &= sz < 0
        if fam == "Passes d'accord":
            joue &= s["accord"]
        if fam in ("Après confirmation", "Sur correction"):
            r = self.reaction(v["signal"])
            x, h = np.nan_to_num(r["var"]), np.nan_to_num(r["hab"])
            joue &= (h > 0) & (np.sign(x) == sz) & (np.abs(x) >= 0.5 * h)
        sens = -1 if v["sens"] == "inverse" else 1
        out = []
        for i in np.flatnonzero(joue):
            pos = int(sz[i]) * sens
            if fam == "Sur correction":
                L = r["p0"][i] * (1 + r["var"][i] / 2)
                e0 = r["e0"][i]
                u, w = np.searchsorted(c.t, [e0, e0 + 120])
                if pos > 0:
                    touche = np.flatnonzero(c.ml[u:w] <= L - 0.001 + 1e-9)
                else:
                    touche = np.flatnonzero(c.mh[u:w] >= L + 0.001 - 1e-9)
                if not len(touche):
                    continue
                j = u + touche[0]
                fin = self.prochaine[i] if v["sortie"] == "prochaine" else c.t[j] + v["sortie"]
                if fin <= c.t[j]:
                    continue
                k = c.a(fin)
                if k is None or k <= j:
                    continue
                prix = L
                # prix CFD a l'entree : limite plus un demi-ecart de la minute d'execution
                pe = L + pos * (c.ao[j] - c.bo[j]) / 2
            else:
                j, k = f["ie"][i], f["ix"][i]
                if j < 0:
                    continue
                prix = c.mo[j]
                pe = c.ao[j] if pos > 0 else c.bo[j]
            ps = c.bo[k] if pos > 0 else c.ao[k]
            out.append((i, pos, int(c.t[j]), int(c.t[k]), prix, f["hab"][i],
                        pos * (c.mo[k] / prix - 1), pos * (ps / pe - 1)))
        return out

    def t_stat(self, seances, x):
        n = len(x)
        if n < 2:
            return np.nan
        m = x.mean()
        u = np.zeros(self.N)
        u[seances] = x - m
        u = u[self.pleine]
        g0 = u @ u
        nw = g0 + 2 * sum((1 - l / 6) * (u[l:] @ u[:-l]) for l in range(1, 6))
        ts = [m / np.sqrt(q / n**2 * n / (n - 1)) for q in (g0, nw) if q > 0]
        return min(ts, key=abs) if ts else np.nan


def positions(base, sortie):
    V = variantes()
    pd.DataFrame(V).to_csv(os.path.join(sortie, "variantes.csv"), index=False)
    T, lignes = {}, []
    for v in V:
        T[v["numero"]] = base.trades(v)
        for i, pos, te, ts, prix, hab, _, _ in T[v["numero"]]:
            lignes.append((v["numero"], base.jours[i], pos, te, ts, prix, hab))
    df = pd.DataFrame(lignes, columns=["numero", "seance", "position", "entree", "sortie", "prix", "habituel"])
    df.to_csv(os.path.join(sortie, "positions.csv.gz"), index=False)
    print("variantes", len(V), "| jouées", df.numero.nunique(), "| positions", len(df))
    return V, T


def gains(base, sortie, V, T):
    res = []
    for v in V:
        tr = T[v["numero"]]
        d = dict(numero=v["numero"], trades=len(tr))
        if tr:
            a = np.array(tr, float)
            s = a[:, 0].astype(int)
            prix, hab, brut, cfd = a[:, 4], a[:, 5], a[:, 6], a[:, 7]
            net = (brut - 25 / (10000 * prix)) / hab
            mng = (brut - 4 / (1000 * prix)) / hab
            pertes = -net[net < 0].sum()
            d.update(brut=(brut / hab).mean(), net=net.mean(), t_net=base.t_stat(s, net),
                     net_mng=mng.mean(), t_mng=base.t_stat(s, mng),
                     net_severe=((brut - 50 / (10000 * prix)) / hab).mean(),
                     net_cfd=(cfd / hab).mean(),
                     net_mng_severe=((brut - 8 / (1000 * prix)) / hab).mean(), taux_reussite=(net > 0).mean(),
                     facteur_profit=net[net > 0].sum() / pertes if pertes > 0 else np.nan)
        res.append(d)
    cols = ["numero", "trades", "brut", "net", "t_net", "net_mng", "t_mng", "net_severe",
            "net_cfd", "taux_reussite", "facteur_profit", "net_mng_severe"]
    df = pd.DataFrame(res, columns=cols)
    df.to_csv(os.path.join(sortie, "gains.csv"), index=False)
    print(df.describe().loc[["count", "mean", "min", "max"]].T.to_string())


def restes(base, sortie):
    res = []
    for nom, s in base.signaux.items():
        z = s["z"]
        fen = [("premiere_reaction", base.reaction(nom))]
        fen += [(str(x), base.fenetre(nom, 0, x)) for x in SORTIES]
        for f, w in fen:
            y = w["var"] / w["hab"]
            ok = base.pleine & np.isfinite(z) & np.isfinite(y)
            pente = np.polyfit(z[ok], y[ok], 1)[0] if ok.sum() > 2 else np.nan
            res.append((nom, f, pente, int(ok.sum())))
    df = pd.DataFrame(res, columns=["signal", "fenetre", "pente", "n"])
    df.to_csv(os.path.join(sortie, "restes.csv"), index=False)
    print(df.to_string(index=False))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("commande", choices=["positions", "gains", "restes"])
    p.add_argument("--cours", default=os.path.join(ICI, "cours_inventes"))
    p.add_argument("--sortie", default=ICI)
    a = p.parse_args()
    os.makedirs(a.sortie, exist_ok=True)
    base = Base(a.cours)
    if a.commande == "restes":
        restes(base, a.sortie)
    else:
        V, T = positions(base, a.sortie)
        if a.commande == "gains":
            gains(base, a.sortie, V, T)
