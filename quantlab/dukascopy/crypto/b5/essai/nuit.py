"""Batterie 5 : jouer le gaz la nuit, apres la mise en ligne reelle des previsions. Grille de variantes ecrite d'avance ; statistiques : memes formules que la batterie 1, importees sans modification.
Une minute = une minute UTC depuis 1970. E0 = premiere minute multiple de 5 situee au moins `traitement` minutes apres la mise en ligne. Gains en mouvements habituels de la fenetre jouee."""
import os, sys
import numpy as np, pandas as pd
P_ = os.environ["P"]; sys.path.append(P_ + "/crypto/essai")
import mesure as M, donnees as B1          # programmes scelles de la batterie 1
import cours as C, meteo as W

SEANCE = "séance"; SENS = {"direct": 1, "inverse": -1}; DOSSIER = P_ + "/crypto/b5/donnees"; VILLES = P_ + "/crypto/b3/donnees/villes.csv"


def taille(r, H):
    """Mouvement habituel avant chaque seance : racine de la moyenne des carres des 30 dernieres variations presentes, seances precedentes seulement. Egal a la fonction `habituel` des batteries 1 a 4 les jours ou la variation existe ; defini aussi les autres jours."""
    s = pd.Series(r) ** 2; return np.sqrt(s.dropna().rolling(H["seances"], min_periods=H["minimum"]).mean()).reindex(s.index).ffill().shift(1).to_numpy()


def variantes(P):
    """Liste complete des essais, dans l'ordre de leurs numeros."""
    g = P["grille"]; V = []; add = lambda **k: V.append(k)
    for s in g["signaux"]:
        for d in g["delais"]:
            for h in g["horizons"]:
                for q in SENS: add(famille="deux sens", signal=s, delai=d, horizon=h, sens=q)
    for f in ("achat seul", "vente seule"):
        for s in g["signaux"]:
            for d in g["delais"]:
                for h in g["horizons"]: add(famille=f, signal=s, delai=d, horizon=h, sens="direct")
    for s in g["passes_seules"]:
        for h in g["horizons"]:
            for q in SENS: add(famille="après confirmation", signal=s, delai=0, horizon=h, sens=q)
    for s in g["passes_seules"]:
        for h in g["horizons_correction"]: add(famille="sur correction", signal=s, delai=0, horizon=h, sens="direct")
    for s in g["passes_reunies"]:
        for h in g["horizons"]:
            for q in SENS: add(famille="passes d'accord", signal=s, delai=0, horizon=h, sens=q)
    for s in g["publications_partielles"]:
        for h in g["horizons"]:
            for q in SENS: add(famille="publication partielle", signal=s, delai=0, horizon=h, sens=q)
    for i, v in enumerate(V): v["numero"] = P["premier_essai"] + i; v["cle"] = f"{v['signal']} | {v['famille']} | +{v['delai']} | {v['horizon']} | {v['sens']}"
    return V


def charger(P, etape, meteo=None, cours=None):
    coupe = P["periodes"][etape][1]; j, T, H, w = meteo(coupe) if meteo else W.lire(DOSSIER + "/meteo", VILLES, coupe); x = cours(coupe) if cours else C.lire(DOSSIER + "/duka/mois", coupe)
    pleines = set(B1.seances(str(j[0].date()), coupe)); ny = (j + pd.Timedelta(hours=P["prochaine_seance"][0], minutes=P["prochaine_seance"][1])).tz_localize("America/New_York").tz_convert("UTC").tz_localize(None)
    return dict(jours=j, T=T, H=H, poids=w, cours=x, pleine=np.array([d in pleines for d in j]), seance=ny.to_numpy().astype("datetime64[m]").astype(np.int64).astype(float), pause=np.r_[False, np.diff(j.to_numpy()).astype("timedelta64[D]").astype(int) > 1])


class Nuit:
    """Tout ce qui ne depend pas du sens joue : signaux, minutes d'entree et de sortie, variations. `retard` : minutes ajoutees a toutes les entrees (controle d'execution)."""

    def __init__(self, D, P, seuil=None, memoire=None, jours=None, retard=0):
        p = P["demande"]; self.D, self.P, self.seuil = D, P, seuil or p["seuil"]; self.S = W.signaux(D["jours"], D["T"], D["H"], D["poids"], p, memoire, jours); self.E0 = {}
        for s, x in self.S.items(): self.E0[s] = 5 * np.ceil((x["connu"] + P["traitement"]) / 5) + retard
        self.fen = {}

    def _r(self, a, b, tol=None):
        """Variation du milieu entre deux rangs de minute, seances pleines seulement."""
        c = self.D["cours"]; return np.where((a >= 0) & (b > a) & self.D["pleine"], c.prix(b) / c.prix(a) - 1, np.nan)

    def fenetre(self, s, d, h):
        """Fenetre d'un signal : rangs d'entree et de sortie, variation, mouvement habituel de cette meme fenetre sur les 30 seances precedentes."""
        k = (s, d, h)
        if k not in self.fen:
            c, tol = self.D["cours"], self.P["tolerance"]; e = self.E0[s] + d; a = c.indice(e, tol); b = c.indice(self.D["seance"] if h == SEANCE else e + h, tol); r = self._r(a, b); self.fen[k] = dict(a=a, b=b, r=r, u=taille(r, self.P["mouvement_habituel"]))
        return self.fen[k]

    def reaction(self, s):
        """Premiere reaction : du debut possible de la publication (premiere minute cotee) jusqu'a E0, et sa taille habituelle."""
        k = (s, "reaction")
        if k not in self.fen:
            c = self.D["cours"]; q = W.SIGNAUX[s][1]; debut = self.D["jours"].to_numpy().astype("datetime64[m]").astype(np.int64) + 60. * W.PASSES[q] + self.P["debut_publication"]; a = c.indice(debut, 1e9); b = c.indice(self.E0[s], self.P["tolerance"]); r = self._r(a, b); self.fen[k] = dict(a=a, b=b, r=r, u=taille(r, self.P["mouvement_habituel"]))
        return self.fen[k]

    def correction(self, s, h, sens):
        """Ordre d'achat (ou de vente) a mi-chemin de la premiere reaction, valable `attente` minutes. Execute seulement si le milieu depasse la limite d'un pas de cotation ; le prix paye est la limite."""
        P, c = self.P, self.D["cours"]; x = self.reaction(s); n = len(sens); e, f = np.full(n, -1), np.full(n, np.nan); tick = P["pas"]
        for i in np.flatnonzero((sens != 0) & np.isfinite(x["r"]) & np.isfinite(x["u"]) & (sens * x["r"] >= P["reaction_minimale"] * x["u"])):
            p0 = c.milieu[x["a"][i]]; L = p0 * (1 + x["r"][i] / 2); g = x["b"][i]; z = slice(g, min(g + P["attente_correction"], c.n - 1)); t = c.bas[z] <= L - tick if sens[i] > 0 else c.haut[z] >= L + tick; q = np.flatnonzero(t)
            if len(q): e[i], f[i] = g + q[0], L
        minute = np.where(e >= 0, e + c.t0, np.nan); b = c.indice(self.D["seance"] if h == SEANCE else minute + h, P["tolerance"]); ok = (e >= 0) & (b > e); return np.where(ok, e, -1), np.where(ok, b, -1), np.where(ok, f, np.nan)

    def position(self, v):
        """Position voulue du sens direct : signe de z si |z| atteint le seuil, puis filtre de la famille."""
        x = self.S[v["signal"]]; z = x["z"]; s = np.where(np.isfinite(z) & (np.abs(z) >= self.seuil), np.sign(z), 0.); f = v["famille"]
        if f == "achat seul": return np.maximum(s, 0)
        if f == "vente seule": return np.minimum(s, 0)
        if f == "passes d'accord": return np.where((np.sign(x["morceaux"]) == s[:, None]).all(1), s, 0.)
        if f == "après confirmation":
            r = self.reaction(v["signal"])
            with np.errstate(invalid="ignore"): return np.where(s * r["r"] >= self.P["reaction_minimale"] * r["u"], s, 0.)
        return s

    def jouer(self, v):
        """Une ligne par seance : position jouee, gain brut (milieu), frais du contrat NG, frais du micro-contrat MNG, frais severes, gain aux prix acheteur/vendeur du CFD ; le tout en mouvements habituels de la fenetre."""
        P, c = self.P, self.D["cours"]; q = SENS[v["sens"]]; w = self.fenetre(v["signal"], v["delai"], v["horizon"]); s = self.position(v)
        if v["famille"] == "sur correction": a, b, pe = self.correction(v["signal"], v["horizon"], s); m = (c.prix(a, "vo") - c.prix(a, "ao")) / 2; pa, pv = pe - m, pe + m   # CFD : la limite, plus ou moins un demi-ecart
        else: a, b = w["a"], w["b"]; pe, pa, pv = c.prix(a), c.prix(a, "ao"), c.prix(a, "vo")
        pos = q * s; px = c.prix(b); u = w["u"]; ok = (pos != 0) & (a >= 0) & (b > a) & self.D["pleine"] & np.isfinite(pe) & np.isfinite(px) & np.isfinite(u) & (u > 0); g = lambda y: np.where(ok, y, 0.)
        with np.errstate(invalid="ignore", divide="ignore"):
            brut = g(pos * (px / pe - 1) / u); ng, mng = (g(x["frais_dollars"] / (x["taille"] * pe) / u) for x in (P["contrats"]["NG"], P["contrats"]["MNG"])); cfd = g(np.where(pos > 0, c.prix(b, "ao") / pv - 1, 1 - c.prix(b, "vo") / pa) / u)
        return dict(position=np.where(ok, pos, 0.), brut=brut, cout=ng, mng=mng, severe=ng * P["frais_severes"], cfd=cfd, joue=ok.astype(float), u=np.where(ok, u, np.nan), entree=np.where(ok, a, -1), sortie=np.where(ok, b, -1), prix=np.where(ok, pe, np.nan))
