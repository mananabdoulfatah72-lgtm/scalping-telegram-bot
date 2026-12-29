"""Premiere et derniere date de chaque serie gratuite de l'archive publique. Aucun prix n'est lu."""
import re, sys, requests, concurrent.futures as cf
B = "https://s3-ap-northeast-1.amazonaws.com/data.binance.vision"
def bornes(p):
    n = 0; prem = der = None; tok = None; octets = 0
    while True:
        r = requests.get(B, params={"list-type": "2", "prefix": p, "max-keys": "1000", **({"continuation-token": tok} if tok else {})}, timeout=30).text
        k = [(a, int(s)) for a, s in re.findall(r"<Key>([^<]+)</Key>.*?<Size>(\d+)</Size>", r) if a.endswith(".zip")]
        if k: prem = prem or k[0][0]; der = k[-1][0]; n += len(k); octets += sum(s for _, s in k)
        m = re.search(r"<NextContinuationToken>([^<]+)<", r)
        if not m: break
        tok = m.group(1)
    f = lambda x: x and re.findall(r"\d{4}-\d{2}(?:-\d{2})?", x)[-1]
    return p, n, f(prem), f(der), round(octets / 1e6, 1)
L = [x.strip() for x in sys.stdin if x.strip()]
with cf.ThreadPoolExecutor(12) as ex:
    for p, n, a, b, o in ex.map(bornes, L): print(f"{p:78} {n:5} fichiers {a} -> {b} {o:9} Mo", flush=True)
