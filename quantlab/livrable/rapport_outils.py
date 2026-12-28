"""Audit : petits outils de mise en page du rapport (nombres a la francaise, tableaux, graphiques en HTML et CSS, lisibles sans script)."""
import re, html
NB = "\u202f"; e = html.escape


def ent(x, d=0):
    s = f"{abs(x):,.{d}f}".replace(",", NB).replace(".", ","); return s


def usd(x, signe=True, d=0): r = round(x, d); return ("−" if r < 0 else "+" if signe and r > 0 else "") + ent(r, d) + NB + "$"
def pct(x, d=0): return f"{100 * x:.{d}f}".replace(".", ",").replace("-", "−") + NB + "%"
def ic(a, b): return f"{100 * a:.0f} à {100 * b:.0f}" + NB + "%"
def dec(x, d=2): return f"{round(x, d) + 0.0:.{d}f}".replace(".", ",").replace("-", "−")
def date(s): m = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"]; a, b, c = s.split("-"); return f"{'1er' if int(c) == 1 else int(c)} {m[int(b) - 1]}"


def table(tete, lignes, num=None, cls="", legende=None):
    """num : colonnes alignees a droite (toutes sauf la premiere par defaut)."""
    n = len(tete); num = set(range(1, n)) if num is None else set(num); c = lambda i: ' class="n"' if i in num else ""
    h = "".join(f"<th{c(i)} scope=\"col\"{' style=min-width:104px' if len(t) > 20 else ''}>{t}</th>" for i, t in enumerate(tete)); b = "".join("<tr>" + "".join((f"<th scope=\"row\">{x}</th>" if i == 0 else f"<td{c(i)}>{x}</td>") for i, x in enumerate(l)) + "</tr>" for l in lignes)
    return f'{f"<p class=leg>{legende}</p>" if legende else ""}<div class="defile" tabindex="0"><table class="{cls}"><thead><tr>{h}</tr></thead><tbody>{b}</tbody></table></div>'


def figure(titre, sous, corps, chiffres="", legende="", note=""):
    lg = "".join(f'<span class="cle"><i class="{c}"></i>{t}</span>' for c, t in legende) if legende else ""
    return f'<figure><figcaption><b>{titre}</b><span>{sous}</span></figcaption>{f"<div class=legende>{lg}</div>" if lg else ""}{corps}{f"<p class=note>{note}</p>" if note else ""}{f"<details><summary>Les chiffres du graphique</summary>{chiffres}</details>" if chiffres else ""}</figure>'


def echelle(grads, mx, ref=()):
    """Graduations verticales et lignes de reference, en pourcentage de la largeur."""
    g = "".join(f'<i class="gr" style="left:{100 * v / mx:.3f}%"></i>' for v, _ in grads); r = "".join(f'<i class="ref" style="left:{100 * v / mx:.3f}%"></i>' for v, _ in ref); return g, r


def axe(grads, mx, ref=()):
    return '<div class="axe">' + "".join(f'<span style="left:{100 * v / mx:.3f}%">{t}</span>' for v, t in grads) + "</div>"


def lignes_ref(ref, mx): return '<div class="noms-ref">' + "".join(f'<span style="left:{100 * v / mx:.3f}%">{t}</span>' for v, t in ref) + "</div>" if ref else ""


def intervalles(rangs, mx, grads, ref=()):
    """rangs : (nom, [(classe, bas, bas50, milieu, haut50, haut, bulle)]). bas50 = None : simple intervalle."""
    g, r = echelle(grads, mx, ref); o = ""
    for nom, l in rangs:
        o += f'<div class="rang"><div class="nom">{nom}</div><div class="zone" style="height:{18 * len(l) + 6}px">{g}{r}'
        for k, (cl, a, a5, m, b5, b, bulle) in enumerate(l):
            y = 3 + 18 * k; o += f'<div class="cible" tabindex="0" data-b="{e(bulle)}" aria-label="{e(bulle)}" style="top:{y}px;left:0;width:100%"><i class="fil {cl}" style="left:{100 * a / mx:.2f}%;width:{100 * (b - a) / mx:.2f}%"></i>' + (f'<i class="gros {cl}" style="left:{100 * a5 / mx:.2f}%;width:{100 * (b5 - a5) / mx:.2f}%"></i>' if a5 is not None else "") + f'<i class="pt {cl}" style="left:{100 * m / mx:.2f}%"></i></div>'
        o += "</div></div>"
    return f'<div class="plan">{lignes_ref(ref, mx)}{o}{axe(grads, mx)}</div>'


def barres(rangs, mx, grads=(), ref=(), cl="s1"):
    """rangs : (nom, valeur, etiquette, bulle)."""
    g, r = echelle(grads, mx, ref); o = "".join(f'<div class="rang"><div class="nom">{nom}</div><div class="zone" style="height:22px">{g}{r}<div class="cible" tabindex="0" data-b="{e(b)}" aria-label="{e(b)}" style="top:2px;left:0;width:100%"><i class="barre {cl}" style="width:{100 * v / mx:.2f}%"></i><span class="val" style="left:{100 * v / mx:.2f}%">{t}</span></div></div></div>' for nom, v, t, b in rangs)
    return f'<div class="plan valeurs">{lignes_ref(ref, mx)}{o}{axe(grads, mx) if grads else ""}</div>'


def empilees(rangs, grads, seuil=.13):
    """rangs : (nom, [(classe, part, texte, bulle)]). Le texte n'est ecrit dans le segment que s'il tient."""
    o = ""
    for nom, l in rangs:
        o += f'<div class="rang"><div class="nom">{nom}</div><div class="pile">' + "".join(f'<div class="seg {c}" tabindex="0" data-b="{e(b)}" aria-label="{e(b)}" style="flex:{max(v, 0):.4f} 1 0">{f"<span>{t}</span>" if v >= seuil else ""}</div>' for c, v, t, b in l if v >= .004) + "</div></div>"
    return f'<div class="plan">{o}{axe(grads, 1)}</div>'


def colonnes(vals, mx, grads, h=150, ref=()):
    """vals : (nom, valeur, bulle, etiquette ou '')."""
    g = "".join(f'<i class="gh" style="bottom:{100 * v / mx:.2f}%"></i><span class="gt" style="bottom:{100 * v / mx:.2f}%">{t}</span>' for v, t in grads); r = "".join(f'<i class="rh" style="bottom:{100 * v / mx:.2f}%"></i><span class="rt" style="bottom:{100 * v / mx:.2f}%">{t}</span>' for v, t in ref)
    c = "".join(f'<div class="col" tabindex="0" data-b="{e(b)}" aria-label="{e(b)}"><i class="barre-v s1" style="height:{100 * v / mx:.2f}%"></i>{f"<em style=bottom:{100 * v / mx:.2f}%>{t}</em>" if t else ""}</div>' for _, v, b, t in vals); n = "".join(f"<span>{x}</span>" for x, *_ in vals)
    return f'<div class="cols"><div class="cadre" style="height:{h}px">{g}{r}<div class="rangee">{c}</div></div><div class="sous-cols">{n}</div></div>'


def courbes(series, xs, xn, mx, grads, ref=(), h=210):
    """series : (classe, nom, valeurs, bulles). Points relies ; x de gauche a droite dans l'ordre donne. Noms ecrits au premier point."""
    n = len(xs) - 1; X = lambda i: 100 * i / n; Y = lambda v: 100 - 100 * v / mx; g = "".join(f'<i class="gh" style="bottom:{100 * v / mx:.2f}%"></i><span class="gt" style="bottom:{100 * v / mx:.2f}%">{t}</span>' for v, t in grads); r = "".join(f'<i class="rh" style="bottom:{100 * v / mx:.2f}%"></i><span class="rt" style="bottom:{100 * v / mx:.2f}%">{t}</span>' for v, t in ref)
    l = "".join(f'<polyline class="{c}" points="{" ".join(f"{X(i):.2f},{Y(v):.2f}" for i, v in enumerate(vs))}"/>' for c, _, vs, _ in series); p = "".join(f'<i class="pt {c}" style="left:{X(i):.2f}%;top:{Y(v):.2f}%"></i>' for c, _, vs, _ in series for i, v in enumerate(vs))
    z = "".join(f'<div class="bande" tabindex="0" data-b="{e(b)}" aria-label="{e(b)}" style="left:{X(i) - 50 / n:.2f}%;width:{100 / n:.2f}%"></div>' for i, b in enumerate(xn))
    return f'<div class="lignes"><div class="cadre" style="height:{h}px">{g}{r}<svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">{l}</svg>{p}{z}</div><div class="sous-lignes">' + "".join(f'<span style="left:{X(i):.2f}%">{x}</span>' for i, x in enumerate(xs)) + "</div></div>"


CSS = """
:root{color-scheme:light;--plan:#f9f9f9;--carte:#fff;--encre:#191919;--gris:#5f5f5f;--grille:#e7e7e7;--axe:#c2c2c2;--bord:rgba(11,11,11,.10);--s1:#257de0;--s2:#f47230;--s3:#00b894;--neutre:#c9c9c9;--sur-neutre:#191919;--o1:#84b9f3;--o2:#338ced;--o3:#1b64be;--o4:#0e3d7e;--sur-o1:#0b0b0b;--fond-b:#eef5fd;--bien:#006c10;--mal:#b3261e}
@media (prefers-color-scheme:dark){:root:not([data-theme=light]){color-scheme:dark;--plan:#0b0b0b;--carte:#191919;--encre:#efefef;--gris:#a8a8a8;--grille:#303030;--axe:#474747;--bord:rgba(255,255,255,.12);--s1:#338ced;--s2:#e76624;--s3:#00a888;--neutre:#4a4a4a;--sur-neutre:#efefef;--o1:#1757ac;--o2:#257de0;--o3:#6aabf1;--o4:#b6d5f8;--sur-o1:#fff;--fond-b:#16263a;--bien:#53c556;--mal:#ff8a80}}
:root[data-theme=dark]{color-scheme:dark;--plan:#0b0b0b;--carte:#191919;--encre:#efefef;--gris:#a8a8a8;--grille:#303030;--axe:#474747;--bord:rgba(255,255,255,.12);--s1:#338ced;--s2:#e76624;--s3:#00a888;--neutre:#4a4a4a;--sur-neutre:#efefef;--o1:#1757ac;--o2:#257de0;--o3:#6aabf1;--o4:#b6d5f8;--sur-o1:#fff;--fond-b:#16263a;--bien:#53c556;--mal:#ff8a80}
*{box-sizing:border-box}body{margin:0;background:var(--plan);color:var(--encre);font:16px/1.55 system-ui,-apple-system,"Segoe UI",sans-serif;-webkit-text-size-adjust:100%}
main{max-width:860px;margin:0 auto;padding:28px 18px 64px}h1{font-size:1.75rem;line-height:1.2;margin:0 0 6px}h2{font-size:1.3rem;line-height:1.25;margin:44px 0 10px}h3{font-size:1.05rem;margin:26px 0 6px}p{margin:0 0 12px;max-width:70ch}ul,ol{padding-left:1.3em;margin:0 0 14px;max-width:70ch}li{margin:0 0 7px}a{color:var(--s1)}.gris{color:var(--gris)}
.verdict{background:var(--fond-b);border-radius:12px;padding:18px 18px 8px;margin:20px 0}.verdict b.titre{display:block;font-size:1.25rem;line-height:1.3;margin-bottom:8px}
.tuiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:10px;margin:16px 0}.tuile{background:var(--carte);border:1px solid var(--bord);border-radius:12px;padding:14px}.tuile b{display:block;font-size:2rem;font-weight:600;line-height:1.1}.tuile span{display:block;font-weight:600;margin:4px 0 2px}.tuile small{color:var(--gris);font-size:.86rem;line-height:1.4;display:block}
.defile{overflow-x:auto;margin:10px 0 16px;border:1px solid var(--bord);border-radius:10px;background:var(--carte)}table{border-collapse:collapse;width:100%;font-size:.88rem;line-height:1.4}caption{text-align:left;padding:10px 12px 0;color:var(--gris)}th,td{padding:8px 12px;text-align:left;vertical-align:top;border-bottom:1px solid var(--grille)}tbody tr:last-child>*{border-bottom:0}thead th{color:var(--gris);font-weight:600;font-size:.8rem;vertical-align:bottom}tbody th{font-weight:600;min-width:130px}.n{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}table.large td:not(.n){min-width:200px}table.fixe thead th.n{white-space:normal;min-width:62px}table.fixe tbody th,table.fixe thead th:first-child{position:sticky;left:0;background:var(--carte);z-index:1;min-width:120px;max-width:170px}.oui{color:var(--bien);font-weight:600}.non{color:var(--mal);font-weight:600}
.leg{color:var(--gris);font-size:.88rem;line-height:1.45;margin:16px 0 6px}.leg+.defile{margin-top:0}.menu{display:flex;flex-wrap:wrap;gap:6px;margin:14px 0 0}.menu a{border:1px solid var(--axe);border-radius:999px;padding:5px 11px;font-size:.84rem;color:var(--encre);text-decoration:none;background:var(--carte)}.menu a:hover{border-color:var(--gris)}h2{scroll-margin-top:12px}.fiches{list-style:none;padding:0;max-width:none;margin:12px 0 18px}.fiches>li{background:var(--carte);border:1px solid var(--bord);border-radius:10px;padding:12px 14px;margin:0 0 8px}.fiches p{margin:4px 0 0}.fiches .tt{display:flex;flex-wrap:wrap;gap:4px 10px;align-items:center}.fiches .gris{font-size:.86rem}.fiches .chif{color:var(--gris);font-size:.9rem}.crit{display:grid;gap:2px 16px}@media(min-width:760px){.crit{grid-template-columns:200px 190px 1fr;align-items:baseline}.crit p{margin:0}}.etq{display:inline-block;font-size:.76rem;font-weight:700;letter-spacing:.01em;border:1px solid var(--axe);border-radius:6px;padding:2px 7px;white-space:nowrap}
figure{background:var(--carte);border:1px solid var(--bord);border-radius:12px;padding:16px 16px 12px;margin:16px 0}figcaption b{display:block;line-height:1.35}figcaption span{display:block;color:var(--gris);font-size:.86rem;margin:2px 0 10px}.note{color:var(--gris);font-size:.84rem;margin:10px 0 4px}details{margin-top:8px}summary{cursor:pointer;color:var(--gris);font-size:.86rem;padding:4px 0}details.bloc{margin:12px 0}details.bloc summary{color:var(--encre);font-weight:600;font-size:.95rem}
.legende{display:flex;flex-wrap:wrap;gap:4px 16px;font-size:.84rem;color:var(--gris);margin:0 0 10px}.cle{display:inline-flex;align-items:center;gap:6px}.cle i{width:12px;height:12px;border-radius:3px;display:inline-block}
.s1{--c:var(--s1)}.s2{--c:var(--s2)}.s3{--c:var(--s3)}.nt{--c:var(--neutre)}.o1{--c:var(--o1)}.o2{--c:var(--o2)}.o3{--c:var(--o3)}.o4{--c:var(--o4)}.cle i,.seg,.barre,.barre-v,.pt,.fil,.gros{background:var(--c)}
.plan{position:relative}.rang{display:grid;grid-template-columns:200px 1fr;gap:12px;align-items:center;margin:0 0 6px}.nom{font-size:.86rem;line-height:1.3}.zone{position:relative}.valeurs .zone,.valeurs+.x{margin-right:44px}.gr,.ref{position:absolute;top:-3px;bottom:-3px;width:1px;background:var(--grille)}.ref{width:0;background:none;border-left:1.5px dashed var(--gris)}.cible{position:absolute;height:18px}.fil{position:absolute;top:8px;height:2px;border-radius:2px}.gros{position:absolute;top:5px;height:8px;border-radius:4px}.pt{position:absolute;width:10px;height:10px;border-radius:50%;box-shadow:0 0 0 2px var(--carte)}.zone .pt{top:4px;margin-left:-5px}.barre{position:absolute;left:0;top:1px;height:16px;border-radius:0 4px 4px 0;min-width:2px}.val{position:absolute;top:0;font-size:.82rem;line-height:18px;padding-left:6px;white-space:nowrap;font-variant-numeric:tabular-nums}
.axe,.noms-ref{position:relative;height:18px;margin-left:212px;font-size:.76rem;color:var(--gris)}.valeurs .axe,.valeurs .noms-ref{margin-right:44px}.axe span,.noms-ref span{position:absolute;transform:translateX(-50%);white-space:nowrap}.axe span:first-child{transform:none}.axe span:last-child{transform:translateX(-100%)}
.pile{display:flex;gap:2px;height:24px}.seg{border-radius:4px;min-width:3px;color:#fff;font-size:.8rem;line-height:24px;overflow:visible;white-space:nowrap}.seg span{padding:0 7px}.seg.nt{color:var(--sur-neutre)}.seg.s2{color:#1a1a19}.seg.o1{color:var(--sur-o1)}
.cols,.lignes{padding-left:44px;position:relative}.lignes{padding-right:14px}.cadre{position:relative;border-bottom:1px solid var(--axe)}.gh,.rh{position:absolute;left:0;right:0;height:1px;background:var(--grille)}.rh{height:0;background:none;border-top:1.5px dashed var(--gris);z-index:1}.gt,.rt{position:absolute;font-size:.76rem;color:var(--gris);transform:translateY(50%)}.gt{right:100%;padding-right:8px;white-space:nowrap}.rt{right:0;transform:translateY(-2px);background:var(--carte);padding:0 3px;z-index:1}.rangee{position:absolute;inset:0;display:flex;gap:2px}.col{flex:1;position:relative}.barre-v{position:absolute;bottom:0;left:50%;transform:translateX(-50%);width:min(24px,82%);border-radius:4px 4px 0 0;min-height:2px}.col em{position:absolute;left:0;right:0;text-align:center;font-style:normal;font-size:.72rem;color:var(--gris)}.sous-cols{display:flex;gap:2px;font-size:.72rem;color:var(--gris);margin-top:4px}.sous-cols span{flex:1;text-align:center}
.lignes svg{position:absolute;inset:0;width:100%;height:100%;overflow:visible;z-index:2}.lignes polyline{fill:none;stroke:var(--c);stroke-width:2;vector-effect:non-scaling-stroke;stroke-linejoin:round;stroke-linecap:round}.lignes .pt{margin:-5px 0 0 -5px;z-index:3}.bande{position:absolute;top:0;bottom:0;z-index:4}.bande:hover,.bande:focus{background:linear-gradient(var(--axe),var(--axe)) center/1px 100% no-repeat;outline:0}.sous-lignes{position:relative;height:20px;font-size:.76rem;color:var(--gris);margin-top:4px}.sous-lignes span{position:absolute;transform:translateX(-50%);white-space:nowrap}
.cible:hover .pt,.cible:focus .pt,.cible:hover .barre,.cible:focus .barre,.seg:hover,.seg:focus,.col:hover .barre-v,.col:focus .barre-v{filter:brightness(1.12)}.cible:focus,.seg:focus,.col:focus{outline:2px solid var(--gris);outline-offset:2px;border-radius:4px}
#bulle{position:fixed;z-index:9;max-width:260px;background:var(--encre);color:var(--carte);font-size:.82rem;line-height:1.4;padding:8px 10px;border-radius:8px;pointer-events:none;white-space:pre-line;opacity:0;transition:opacity .1s}
@media (max-width:640px){main{padding:20px 14px 48px}h1{font-size:1.5rem}figure{padding:14px 12px 10px}.rang{grid-template-columns:1fr;gap:3px;margin-bottom:10px}.axe,.noms-ref{margin-left:0}.sous-cols span:nth-child(even){visibility:hidden}th,td{padding:7px 9px}table{font-size:.84rem}}
@media print{body{background:#fff}.defile{overflow:visible}figure,.verdict,table{break-inside:avoid}}
"""
JS = """
(function(){var b=document.createElement('div');b.id='bulle';document.body.appendChild(b);function m(t,x,y){b.textContent=t;b.style.opacity=1;var r=b.getBoundingClientRect(),l=Math.min(Math.max(8,x-r.width/2),innerWidth-r.width-8),h=y-r.height-14;if(h<8)h=y+18;b.style.left=l+'px';b.style.top=h+'px'}function c(){b.style.opacity=0}
document.querySelectorAll('[data-b]').forEach(function(n){n.addEventListener('pointermove',function(v){m(n.dataset.b,v.clientX,v.clientY)});n.addEventListener('pointerleave',c);n.addEventListener('focus',function(){var r=n.getBoundingClientRect();m(n.dataset.b,r.left+r.width/2,r.top)});n.addEventListener('blur',c)});addEventListener('scroll',c,{passive:true})})();
"""


def lier(h):
    """Espaces insecables dans le texte seulement : nombres, unites, ponctuation francaise."""
    N, F_ = "\u00a0", "\u202f"
    def f(t):
        t = re.sub(r"(?<=\d) (?=\d{3}(?!\d))", F_, t); t = re.sub(r"(?<=\d) (?=(?:\$|%|MNQ|séances?|jours?|mois|ans?|minutes?|points?|fois|sur \d|h\b|septembre|octobre|novembre|décembre|juin|mai)\b|[$%])", N, t)
        t = re.sub(r"(?<=[\w»)%$’]) (?=[:;?!»])", N, t); t = re.sub(r"« ", "«" + N, t); return re.sub(r"\b(Q|C|p) (?=[=<])", r"\1" + N, t)
    return "".join(x if x.startswith("<") else f(x) for x in re.split(r"(<[^>]*>)", h))


def page(titre, corps): corps = lier(corps); return f'<!DOCTYPE html>\n<html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{titre}</title><style>{CSS}</style></head><body><main>{corps}</main><script>{JS}</script></body></html>\n'
