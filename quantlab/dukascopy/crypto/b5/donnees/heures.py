"""Heures reelles de mise en ligne des previsions GEFS dans l'archive publique (champ LastModified de chaque fichier), pour les quatre passes de chaque jour. Aucun prix, aucune valeur meteo.
Une ligne par passe et par jour prevu k (temperature a 0 h UTC, k jours apres la fin de la passe) : heure du premier et du dernier fichier (tous les membres). Les index (.idx) sont ignores : ils ont ete refaits en avril 2024. usage : heures.py AAAA-MM-JJ AAAA-MM-JJ sortie.csv.gz"""
import os, re, sys, threading, time, xml.etree.ElementTree as X
import numpy as np, pandas as pd, requests
from concurrent.futures import ThreadPoolExecutor
B = "https://noaa-gefs-pds.s3.amazonaws.com/"; NS = "{http://s3.amazonaws.com/doc/2006-03-01/}"; NEUF = pd.Timestamp("2020-09-23 12:00"); loc = threading.local()


def session():
    if not hasattr(loc, "s"): loc.s = requests.Session(); loc.s.mount("https://", requests.adapters.HTTPAdapter(max_retries=requests.adapters.Retry(total=8, backoff_factor=.5, status_forcelist=(500, 502, 503, 504))))
    return loc.s


def liste(prefixe):
    jeton = None
    while True:
        q = {"list-type": "2", "prefix": prefixe, **({"continuation-token": jeton} if jeton else {})}
        for i in range(6):
            try: r = session().get(B, params=q, timeout=60); r.raise_for_status(); break
            except (requests.exceptions.ConnectionError, requests.exceptions.Timeout, requests.exceptions.ChunkedEncodingError):
                if i == 5: raise
                time.sleep(2 ** i)
        x = X.fromstring(r.content)
        for c in x.iter(NS + "Contents"): yield c.find(NS + "Key").text, c.find(NS + "LastModified").text
        if x.find(NS + "IsTruncated").text != "true": return
        jeton = x.find(NS + "NextContinuationToken").text


def passe(t):
    j, H = t.strftime("%Y%m%d"), f"{t.hour:02d}"; base = f"gefs.{j}/{H}/"; neuf = t >= NEUF
    if neuf: L, m = list(liste(base + f"atmos/pgrb2ap5/geavg.t{H}z.pgrb2a.0p50.f")), re.compile(r"/(geavg)\.t\d\dz\.pgrb2a\.0p50\.f(\d{3})$")
    else:
        m = re.compile(r"/(gec00|gep\d\d)\.t\d\dz\.pgrb2af(\d{2,3})$"); L = list(liste(base + "pgrb2a/")) or [x for y in ["gec00"] + [f"gep{i:02d}" for i in range(1, 21)] for x in liste(base + f"{y}.t{H}z.pgrb2af")]
    d = {}
    for cle, quand in L:
        r = m.search(cle)
        if r: d.setdefault(int(r[2]), {}).setdefault(r[1], []).append(quand)
    out = []; premier = (24 - t.hour) % 24 or 24                       # premiere echeance a 0 h UTC
    for k in range(1, 14):
        h = premier + 24 * (k - 1); e = d.get(h, {})
        if e: q = [max(v) for v in e.values()]; out.append((str(t), k, h, len(e), min(q), max(q)))
    return out


if __name__ == "__main__":
    a, b, f = sys.argv[1:]; T = [x + pd.Timedelta(hours=h) for x in pd.date_range(a, b) for h in (0, 6, 12, 18)]; t0 = time.time()
    with ThreadPoolExecutor(48) as e: R = [y for z in e.map(passe, T, chunksize=4) for y in z]
    d = pd.DataFrame(R, columns=["passe", "k", "echeance", "fichiers", "premier", "dernier"]); d.to_csv(f, index=False); print(len(T), "passes demandees,", d.passe.nunique(), "trouvees,", len(d), "lignes,", round(time.time() - t0), "s")
