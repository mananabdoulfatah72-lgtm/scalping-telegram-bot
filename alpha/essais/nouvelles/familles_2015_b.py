"""2015, sans aucun prix : quelles familles de mots et quelle mesure reconnaissent les jours de grande nouvelle economique ? Reperes connus d'avance : jours de Fed (liste officielle) et premiers vendredis (emploi)."""
import gzip, json, os, re, glob, datetime as dt, pickle
from urllib.parse import urlsplit, unquote
from concurrent.futures import ProcessPoolExecutor
D = os.environ["ALPHA_CACHE"] + "/urls"
F = {
 "fed": r"(?<!grass )(?<!well )(?<!spoon )(?<!corn )(?<!force )(?<!breast )fed(?! (?:up|to|by|with|the|his|her|their|cup|ex|on|a|into|from)\b)|fomc|federal reserve|central banks?",
 "inflation": r"inflation|deflation|(?:consumer|producer) prices?|price index|(?:us|core|headline) cpi|cpi (?:data|report|inflation|rises?|rose|falls?|fell)",
 "emploi": r"payrolls?|unemployment|jobs report|jobs data|job growth|job gains|jobless claims",
 "taux": r"interest rates?|(?:fed|key|benchmark|policy) rates?|rate (?:hike|cut|decision)s?|(?:bond|treasury) yields?|treasur(?:y|ies) (?:bond|note)s?|borrowing costs?",
 "douane": r"(?:import|export|trade|steel|trump|china|chinese|us|new|retaliatory|reciprocal|auto|car|eu|mexico|canada) tariffs?|tariffs? (?:on|against|war|threat|deal|exemption|pause|hike on)|trade (?:war|deal|talks|deficit|pact|agreement)s?|import dut(?:y|ies)",
 "croissance": r"gdp|recession|economic growth|retail sales|consumer (?:spending|confidence|sentiment)|factory (?:orders|output|activity)|industrial (?:output|production)|durable goods",
 "guerre": r"war|missiles?|invasion|airstrikes?|air strikes?|ceasefire|troops", "petrole": r"crude|opec|oil (?:price|output|supply|production|glut)s?|barrels?"}
B = re.compile(r"\b(?:stocks?|markets?|wall street|dow|nasdaq|s p 500|sp500|shares|futures|equities|investors?|traders?|trading|rally|rallies|selloff|sell off|plunges?|slumps?|tumbles?|bourse|ftse|dax|nikkei)\b"); X = {k: re.compile(rf"\b(?:{v})\b") for k, v in F.items()}; S = re.compile(r"[^a-z0-9]+")
def une(f):
    j = os.path.basename(f)[:10]; U = set(); n = 0
    for r in json.load(gzip.open(f, "rt", encoding="utf-8")):
        if r["etat"] == "lu":
            p = dt.datetime.fromisoformat(r["depot"])
            if p.date().isoformat() == j and p.time() <= dt.time(10, 55): n += 1; U |= set(r["urls"])
    a = dict.fromkeys(F, 0); s = {k: set() for k in F}; sites = set(); ex = {k: [] for k in F}
    for u in U:
        z = urlsplit(u); h = z.netloc.lower().removeprefix("www."); sites.add(h); t = S.sub(" ", unquote(z.path).lower())
        k = [f_ for f_, x in X.items() if x.search(t)]
        if k and not B.search(t):
            for f_ in k:
                a[f_] += 1; s[f_].add(h)
                if len(ex[f_]) < 2: ex[f_].append(t.strip()[-90:])
    return dict(jour=j, fichiers=n, articles=len(U), sites=len(sites), a=a, s={k: len(v) for k, v in s.items()}, ex=ex)
if __name__ == "__main__":
    with ProcessPoolExecutor(4) as e: R = list(e.map(une, sorted(glob.glob(D + "/2015-*.json.gz")), chunksize=8))
    pickle.dump(R, open(os.environ["ALPHA_CACHE"] + "/dev2015_d.pkl", "wb")); print(len(R)); r = R[130]; print(r["jour"], r["articles"], r["sites"], r["a"], r["s"]); [print(k, v) for k, v in r["ex"].items()]
