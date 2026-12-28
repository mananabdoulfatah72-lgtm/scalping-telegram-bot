"""Blocs de page : chacun rend (html, texte Markdown). Repris du rapport du premier test."""
import html, os, re, sys
sys.path.insert(0, os.environ["OUTILS"]); import rapport_outils as O


def gras(t, h): t = html.escape(t, quote=False) if h else t; return re.sub(r"\[([^\]]+)\]\((https?://[^)]+)\)", r'<a href="\2">\1</a>', re.sub(r"`([^`]+)`", r'<code style="word-break:break-all">\1</code>', re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", t))) if h else t
def P(t): return f"<p>{gras(t, 1)}</p>", t + "\n"
def H(t): return f"<h3>{gras(t, 1)}</h3>", f"### {t}\n"
def L(l, num=False): b = "ol" if num else "ul"; return f"<{b}>" + "".join(f"<li>{gras(x, 1)}</li>" for x in l) + f"</{b}>", "\n".join((f"{i}. " if num else "- ") + x for i, x in enumerate(l, 1)) + "\n"


def T(titre, tetes, lignes, chiffres=None, cls="fixe"):
    ch = set(range(1, len(tetes))) if chiffres is None else set(chiffres); assert all(len(l) == len(tetes) for l in lignes), titre; brut = lambda x: x[0] if isinstance(x, tuple) else gras(str(x), 1); mot = lambda x: x[1] if isinstance(x, tuple) else str(x); c = lambda i, x, b: f'<{b}{" class=n" if i in ch else ""}{f' data-l="{html.escape(mot(tetes[i]))}"' if b == "td" and cls == "large" else ""}>{brut(x)}</{b}>'
    h = f'<div class="defile" tabindex="0"><table class="{cls}">{f"<caption>{gras(titre, 1)}</caption>" if titre else ""}<thead><tr>{"".join(c(i, x, "th") for i, x in enumerate(tetes))}</tr></thead><tbody>' + "".join("<tr>" + f'<th scope="row">{brut(l[0])}</th>' + "".join(c(i + 1, x, "td") for i, x in enumerate(l[1:])) + "</tr>" for l in lignes) + "</tbody></table></div>"
    return h, (f"*{titre}*\n\n" if titre else "") + "| " + " | ".join(mot(x) for x in tetes) + " |\n|" + "|".join("---:" if i in ch else "---" for i in range(len(tetes))) + "|\n" + "\n".join("| " + " | ".join(mot(x) for x in l) + " |" for l in lignes) + "\n"


def FIG(titre, sous, corps, table, legende=(), note=""): return O.figure(titre, sous, corps, table[0], legende, note), table[1] + (f"\n{note}\n" if note else "")
def REPLI(titre, blocs): return f'<details class="bloc"><summary>{gras(titre, 1)}</summary>{"".join(b[0] for b in blocs)}</details>', f"**{titre}**\n\n" + "\n".join(b[1] for b in blocs)
