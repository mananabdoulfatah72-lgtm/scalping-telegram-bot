"""Rapport du laboratoire : une seule source, deux sorties. HTML prive et Markdown pour la branche de recherche.
Chaque nombre vient d'un fichier de calcul (carte.json, final.jsonl, hypotheses.jsonl, puissance.json, offres.json) ou d'une source citee."""
import collections, json, os, re, sys
ICI = os.path.dirname(os.path.abspath(__file__)); P = os.environ["P"]
sys.path[:0] = [ICI, f"{P}/quantlab/carte", f"{P}/quantlab/livrable"]
from rapport_outils import CSS, JS, dec, ent, figure, lier, pct, table, usd, e
from classement import FAMILLES, MARCHES, SOURCES as INFOS, lire
from manques import lire_manques
from contenu import *
from lire_offres import INFINI, INTRA, OFFRES, SOIR, STATIQUE
from sources import AUTRES, source

# ------------------------------------------------------------ donnees
IDEES = json.load(open(f"{P}/quantlab/carte/carte.json")); EXP = [json.loads(x) for x in open(f"{P}/alpha/inventaire.jsonl")]
F = {(r["offre"], r["lecture"], r["avantage"]): r for r in map(json.loads, open(f"{P}/quantlab/roi/final.jsonl"))}
AN = {(r["offre"], r["avantage"]): r for r in json.load(open(f"{P}/quantlab/roi/annees_types.json"))}
HY = [json.loads(x) for x in open(f"{P}/quantlab/hypotheses/hypotheses.jsonl")]; PU = json.load(open(f"{P}/quantlab/hypotheses/puissance.json")); PC_ = json.load(open(f"{P}/quantlab/hypotheses/puissance_conditions.json"))
ETATS = ("invalidée", "incertaine", "jamais jugée", "référence", "outil"); NI = collections.Counter(r["etat"] for r in IDEES); NX = collections.Counter(s for r in IDEES for s in r["exp"])
assert len(IDEES) == 177 and len(EXP) == 453 == sum(NX.values()) and len(lire()) == 177
gr = lambda **c: [r for r in IDEES if all(r[k] == v for k, v in c.items())]; nx = lambda l: sum(len(r["exp"]) for r in l)
V = dict(n_pr_ia=len(gr(source="PR", marche="IA")), x_pr_ia=nx(gr(source="PR", marche="IA")), n_pr=len(gr(source="PR")), x_pr=nx(gr(source="PR")), n_ia=len(gr(marche="IA")), x_ia=nx(gr(marche="IA")))

# ------------------------------------------------------------ ecriture
html_, md_ = [], []
def md(t):
    t = re.sub(r'<a href="([^"]+)">(.*?)</a>', r"[\2](\1)", str(t)); t = re.sub(r"</?b>", "**", t); return re.sub(r"</?(?!br)[a-z][^>]*>", "", t).replace("\u202f", " ")
def h1(t): html_.append(f"<h1>{t}</h1>"); md_.append(f"# {md(t)}\n")
def h2(i, t): html_.append(f'<h2 id="{i}">{t}</h2>'); md_.append(f"\n## {md(t)}\n")
def h3(t): html_.append(f"<h3>{t}</h3>"); md_.append(f"\n### {md(t)}\n")
def p(t, cls=""): html_.append(f'<p{f" class={cls}" if cls else ""}>{t}</p>'); md_.append(md(t) + "\n")
def ul(l, ol=False): b = "ol" if ol else "ul"; html_.append(f"<{b}{' class=etapes' if ol else ''}>" + "".join(f"<li>{x}</li>" for x in l) + f"</{b}>"); md_.append("\n".join(f"{f'{i}.' if ol else '-'} {md(x)}" for i, x in enumerate(l, 1)) + "\n")
def pile(tete, lignes, num):
    """Tableau large : colonnes sur ordinateur, fiches empilees sur telephone."""
    n = lambda i: ' class="n"' if i in num else ""; deux = len(tete) == 2
    return '<div class="defile" tabindex="0"><table class="large empile' + (" deux-col" if deux else "") + (" dense" if len(tete) > 6 else "") + '"><thead><tr>' + "".join(f'<th{n(i)} scope="col">{t}</th>' for i, t in enumerate(tete)) + "</tr></thead><tbody>" + "".join("<tr>" + "".join(f'<th scope="row">{x}</th>' if i == 0 else f'<td{n(i)} data-l="{re.sub("<.*?>", "", tete[i])}">{x}</td>' for i, x in enumerate(l)) + "</tr>" for l in lignes) + "</tbody></table></div>"
def tab(tete, lignes, num=(), large=True, titre=None, plie=None):
    assert all(len(l) == len(tete) for l in lignes), tete
    t = pile(tete, lignes, set(num)) if large else table(tete, lignes, num=set(num)); html_.append(f'<details class="bloc"><summary>{plie}</summary>{t}</details>' if plie else (f"<p class=leg>{titre}</p>" if titre else "") + t)
    c = lambda x: md(x).replace("|", "/").replace("\n", " "); q = "| " + " | ".join(c(x) for x in tete) + " |\n|" + "|".join("---:" if i in num else "---" for i in range(len(tete))) + "|\n" + "\n".join("| " + " | ".join(c(x) for x in l) + " |" for l in lignes) + "\n"
    md_.append(f"<details><summary>{md(plie)}</summary>\n\n{q}\n</details>\n" if plie else (f"{md(titre)}\n\n" if titre else "") + q)
lien = lambda t, u: f'<a href="{u}">{t}</a>'
def rempli(t, liens={}, **x): return re.sub(r"\{(\w+)\}", lambda m: lien(*liens[m[1]]) if m[1] in liens else str({**V, **x}[m[1]]), t)
def etats(l): c = collections.Counter(r["etat"] for r in l); return ", ".join(f"{c[s]} {s}{'s' if c[s] > 1 and s != 'jamais jugée' else ''}" if s != "jamais jugée" else f"{c[s]} jamais jugée{'s' if c[s] > 1 else ''}" for s in ETATS if c[s])
pl = lambda n, m: f"{n} {m}{'s' if n > 1 else ''}"

# ------------------------------------------------------------ tete
S_ = lambda o, l, a: F[o, l, a]["net"]; LU, SE = "lues", "severe"; VARIANTE = "Bulenox option 2 50K avec données et logiciel"; NOMS = [o for o in OFFRES if o != VARIANTE]
prudent_perdant = all(S_(o, SE, a) < 0 for o in NOMS for a in ("hasard", 0.0)); assert prudent_perdant and len(NOMS) == 37 and len(OFFRES) == 38
CH = {h["id"]: h["chance_selon_statisticien_pct"] for h in HY}; PREMIERS = ("LAB-01", "LAB-05", "LAB-02")
h1("FLUXES, laboratoire de recherche quantitative"); p("28 décembre 2026. Audit de la recherche et nouveau programme. Aucun test lancé sur des prix réels, aucune stratégie modifiée, rien d’acheté. Heures de New York.", "gris")
T = ["<b>Trois expériences vraiment nouvelles méritent d’être lancées. Aucune ne l’a encore été, et aucune ne le sera sans votre accord.</b>",
     f"Sur nos {len(EXP)} expériences, {V['x_ia']} portent sur les indices américains, et {V['x_pr_ia']} n’ont regardé que leur prix passé. La météo, les réserves de gaz et le texte des nouvelles n’ont jamais servi à un test.",
     "Je propose de commencer par trois informations différentes : <b>la nuit contre le jour sur sept matières premières</b>, <b>les grandes actions avant leur indice</b>, <b>les positions forcées du bitcoin</b>. Les données sont gratuites, et les deux premières sont déjà là.",
     "Soyons clairs sur les chances : environ <b>une sur dix</b> que cette première vague donne quelque chose à suivre. Si elle échoue, chaque test dira quoi, et la deuxième vague est prête.",
     f"Pour les firmes : au hasard, <b>les {len(NOMS)} offres calculées perdent toutes de l’argent</b> en lecture prudente. Et rien ne prouve encore que nous faisons mieux que le hasard. Donc pas de challenge maintenant."]
html_.append('<div class="verdict">' + T[0].replace("<b>", '<b class="titre">') + "".join(f"<p>{x}</p>" for x in T[1:]) + "</div>"); md_.append("\n".join("> " + md(x) + "\n>" for x in T) + "\n")
SEC = [("s0", "L’audit"), ("s1", "1. Familles"), ("s2", "2. Hypothèses"), ("s3", "3. Données"), ("s4", "4. Logiciels"), ("s5", "5. IA et agents"), ("s6", "6. Prop firms"), ("s7", "7. Payouts et ROI"), ("s8", "8. Priorités"), ("s9", "9. Critères"), ("s10", "10. Plan"), ("s11", "Non vérifié")]
html_.append('<nav class="menu">' + "".join(f'<a href="#{i}">{t}</a>' for i, t in SEC) + "</nav>")
tab(["Mot", "Sens"], MOTS, plie="Les mots techniques de ce rapport")

# ------------------------------------------------------------ audit
h2("s0", "L’audit : où nous avons cherché")
TU = [(len(EXP), "expériences", f"pour {len(IDEES)} idées, chacune comptée une fois"), (NI["invalidée"], "idées rejetées", f"et {NX['invalidée']} expériences invalidées en tout"), (NI["incertaine"], "idées incertaines", "ni mortes ni prouvées"), (NI["jamais jugée"], "idées jamais jugées", "données absentes ou trop courtes"), (NI["référence"] + NI["outil"], "références et outils", "à garder tels quels")]
html_.append('<div class="tuiles">' + "".join(f"<div class=tuile><b>{a}</b><span>{b}</span><small>{c}</small></div>" for a, b, c in TU) + "</div>"); md_.append("\n".join(f"- **{a}** {b}, {c}" for a, b, c in TU) + "\n")
so = [s for s in INFOS if s != "--"]; ma = list(MARCHES); so.sort(key=lambda s: -len(gr(source=s))); ma.sort(key=lambda m: -len(gr(marche=m)))
pas = lambda n: 0 if n == 0 else 1 if n < 3 else 2 if n < 10 else 3 if n < 20 else 4
cases = "".join(f'<div class="cn">{INFOS[s]}</div>' + "".join((lambda l: f'<div class="ca c{pas(len(l))}" tabindex="0" data-b="{e(INFOS[s] + chr(10) + MARCHES[m] + chr(10) + pl(len(l), "idée") + ", " + pl(nx(l), "expérience"))}" aria-label="{e(INFOS[s] + ", " + MARCHES[m] + " : " + pl(len(l), "idée"))}">{len(l)}</div>')(gr(source=s, marche=m)) for m in ma) for s in so)
CT = {"IA": "Indices US", "MU": "Paniers", "CR": "Crypto", "DV": "Devises", "ME": "Métaux", "IX": "Autres indices", "TX": "Taux", "EN": "Énergie", "AG": "Agricoles"}
carte = f'<div class="carte" style="--n:{len(ma)}"><div class="cn vide"></div>' + "".join(f'<div class="ct"><span>{CT[m]}</span></div>' for m in ma) + cases + "</div>"
TC = (["Information", *[CT[m] for m in ma], "Total"], [[INFOS[s], *[len(gr(source=s, marche=m)) for m in ma], len(gr(source=s))] for s in so])
hors = len(gr(source="--")); html_.append(figure("Presque tout au même endroit", "Nombre d’idées, selon l’information utilisée (lignes) et le marché principal (colonnes)", carte, table(*TC, num=range(1, len(ma) + 2)), [("c1", "1 à 2"), ("c2", "3 à 9"), ("c3", "10 à 19"), ("c4", "20 et plus")], f"« Paniers » : l’idée porte sur beaucoup de marchés à la fois. {hors} idées sans information propre (outils, taille) ne sont pas dans la carte."))
tete, li = TC; md_.append("Les graphiques sont dans la page laboratoire-fluxes.html. Ici, leurs chiffres sont en tableaux.\n"); md_.append("**Nombre d’idées selon l’information utilisée et le marché principal**\n\n| " + " | ".join(tete) + " |\n|---|" + "---:|" * (len(tete) - 1) + "\n" + "\n".join("| " + " | ".join(map(str, l)) + " |" for l in li) + f"\n\n« Paniers » : l’idée porte sur beaucoup de marchés à la fois. Il manque {hors} idées dans ce tableau : elles n’ont pas d’information propre (outils, taille).\n"); assert sum(l[-1] for l in li) + hors == len(IDEES)
p(f"Une case domine : le prix passé des indices américains, avec {V['n_pr_ia']} idées et {V['x_pr_ia']} expériences. Deux lignes sont vides : la physique et le texte. Trois colonnes aussi : les taux, l’énergie et les produits agricoles n’ont jamais été le sujet principal d’une idée.")
h3("Les familles épuisées")
ep = [(FAMILLES[c], gr(famille=c)) for c in ("A5", "A1", "A2", "C2", "A6", "A4")]
p("Épuisée veut dire : la même question, sur les mêmes séances, a déjà reçu trop de réponses. La reposer ne peut plus rien apprendre. C’est surtout le cas des six familles les plus fouillées : " + ", ".join(f"{n[0].lower() + n[1:]} ({nx(l)} expériences)" for n, l in ep[:-1]) + f" et {ep[-1][0][0].lower() + ep[-1][0][1:]} ({nx(ep[-1][1])} expériences). Une seule est rouverte, sous une autre forme : le retour à la moyenne entre plusieurs marchés, et plus jamais sur un seul (LAB-01). S’y ajoutent, avec moins d’essais mais une réponse claire à notre vitesse : la classification sur les mêmes mesures, les annonces économiques, la Fed, l’emploi et le microprix.")
tab(["Famille", "Idées", "Expériences", "État des idées"], [[n, len(gr(famille=c)), nx(gr(famille=c)), etats(gr(famille=c)) or "rien : seulement deux tests scellés, pas lancés"] for c, n in FAMILLES.items()], num=(1, 2), plie=f"Les {len(FAMILLES)} familles, une par une")
h3("Les résultats invalidés")
p(f"{NI['invalidée']} idées sont rejetées. En comptant les essais ratés des autres idées, {NX['invalidée']} expériences sont invalidées. Quatre raisons reviennent : aucun effet même sans frais ; un effet réel mais plus petit que les frais ; trop peu de séances pour conclure ; trop d’essais sur les mêmes séances. Elles restent toutes au registre.")
h3("Les hypothèses jamais testées")
jj = gr(etat="jamais jugée"); G = [("FLUXES : la fenêtre d’enregistrement n’est pas finie", range(148, 160)), ("Flux obligés et options, dates connues mais jamais calculés", (103, 164, 165, 166, 167, 169, 170, 171, 172, 173, 175, 176)), ("Donnée absente", (98, 168)), ("Programme jamais lancé, ou résultat introuvable", (92, 115, 146, 177))]
assert sorted(n for _, g in G for n in g) == sorted(r["n"] for r in jj)
tab(["Pourquoi", "Nombre", "Idées"], [[t, len(g), " ; ".join(re.sub(r"^FLUXES : ", "", next(r["idee"] for r in jj if r["n"] == n)) for n in g)] for t, g in G], num=(1,), titre=f"{len(jj)} idées ont été écrites sans jamais être jugées.")
h3("Les recherches mal documentées")
MQ, n_ju, T_MQ = lire_manques(); assert n_ju == 332
p(f"Sur {n_ju} expériences qui ont reçu un verdict, {sum(n for n, _ in MQ.values())} ont une case vide, dans {len(MQ)} idées. {T_MQ['résultat corrigé']} n’ont aucun résultat corrigé écrit, {T_MQ['période']} n’indiquent pas la période, {T_MQ['données']} n’indiquent pas les données et {T_MQ['raison du verdict']} ne disent pas pourquoi. Ces verdicts ne sont pas faux pour autant, mais on ne peut pas les refaire à l’identique. Le nouveau registre refuse une expérience incomplète.")
tab(["Idée", "Expériences touchées", "Ce qui manque"], [[next(r["idee"] for r in IDEES if r["n"] == n), k, ", ".join(f"{c} ({v})" for c, v in d.most_common())] for n, (k, d) in sorted(MQ.items(), key=lambda x: (-x[1][0], x[0]))], num=(1,), plie=f"Les {len(MQ)} idées concernées, et ce qui manque")
h3("Ce qui peut encore apporter une information indépendante")
p("Trois choses : des informations peu ou pas lues (positions ouvertes du bitcoin, météo, mouvement de chaque grande action), des comparaisons entre marchés plutôt qu’un marché seul, et des acteurs obligés d’agir. C’est la base des douze hypothèses de la partie 2. Les données qui manquent sont en partie 3.")
h3("Ce que les échecs nous ont appris"); ul([f"<b>{a}</b> {rempli(b)}" for a, b in LECONS], ol=True)

# ------------------------------------------------------------ 1
h2("s1", "1. Les familles de stratégies à explorer")
p("Chaque famille a un mécanisme : quelqu’un paie, et il a une raison de continuer. Sans mécanisme, pas de test.")
def compte(c): return f"{pl(len(gr(famille=c)), 'idée')}, {pl(nx(gr(famille=c)), 'expérience')}" if c in FAMILLES and gr(famille=c) else "aucune expérience" if c in FAMILLES else c
SORT = [("À explorer maintenant", ("Nouvelle", "À rouvrir autrement")), ("Scellées, elles attendent votre feu vert", ("Scellée, en attente",)), ("En cours dans FLUXES", ("En cours, FLUXES",)), ("Bloquées par une donnée absente", ("Donnée manquante",)), ("En réserve ou en observation", ("Réserve", "Observation", "Incertaine", "Plus tard", "Outil, plus tard", "Pas justifiée")), ("Écartées avant de coûter un test", ("Écartée avant test", "Trop petit seul")), ("Épuisées ou closes, à ne plus fouiller", ("Épuisée", "Épuisée, sert de référence", "Close")), ("Outils et méthodes, sans gain à elles seules", ("Outil", "Méthode"))]
ROUV = "À rouvrir autrement"; TOUT = [(f, a) for _, L in FAMILLES_R for f, _, _, _, a in L]; assert sorted(a for _, x in SORT for a in x) == sorted({a for _, a in TOUT}) and sum(a == ROUV for _, a in TOUT) == 3
bas = lambda x: x if re.match(r"[A-Z]{2}|XG|Light|Fed", x) else x[0].lower() + x[1:]
tab(["Où elles en sont", "Familles"], [[t, (lambda q: q[0].upper() + q[1:] + ".")(", ".join([bas(f) for f, a in TOUT if a in x and a != ROUV] + ([" et ".join([", ".join(bas(f) for f, a in TOUT[:] if a == ROUV)]) + " (ces trois familles sous une forme nouvelle seulement)"] if ROUV in x else [])))] for t, x in SORT], titre=f"Les {len(TOUT)} familles étudiées, y compris toutes celles de votre liste")
for g, L in FAMILLES_R: tab(["Famille", "Pourquoi elle pourrait payer", "Ce que nous savons", "Déjà fait", "Avis"], [[f, m, rempli(k, LIENS_FAM), compte(c), f'<span class="etq">{a}</span>'] for f, c, m, k, a in L], plie=f"{g} : mécanisme, constat et avis")
p(f"« Déjà fait » compte les idées de la famille dans notre inventaire. Pour les lignes d’apprentissage et d’annonces, une même expérience peut compter deux fois.", "note")

# ------------------------------------------------------------ 2
h2("s2", "2. Les nouvelles hypothèses")
assert [sum(h["vague"] == v for h in HY) for v in ("1", "2")] == [3, 1] and len(HY) == 12
p("J’en ai écrit douze. Un agent statisticien a eu pour seule mission de les démolir. Il en reste trois pour la première vague et une pour la deuxième. Les autres sont gardées comme briques, en réserve, ou abandonnées avant de coûter un essai.")
RANG = {"1": 0, "2": 1, "brique": 2, "réserve": 3, "observation": 4, "abandon": 5}; NV = {"1": "Première vague", "2": "Deuxième vague", "brique": "Brique du panier", "réserve": "Réserve", "observation": "Observation", "abandon": "Abandonnée"}
essai = lambda h: int(m[1]) if (m := re.search(r"essai (\d)", h["decision"])) else 9; HT = sorted(HY, key=lambda h: (RANG[h["vague"]], essai(h), h["id"]))
tab(["Hypothèse", "Sort", "Chance", "Pourquoi cette décision"], [[f"{h['id']} {h['nom']}", f'<span class="etq">{NV[h["vague"]]}</span>', "sans objet" if h["vague"] == "observation" else f"{h['chance_selon_statisticien_pct']} %", h["raison_decision"]] for h in HT], num=(2,), titre="« Chance » : que l’effet soit vrai et exploitable, selon le statisticien, avant tout test. C’est un jugement, pas une mesure.")
CHAMPS = [("Mécanisme", "mecanisme"), ("Qui paie", "qui_paie"), ("Pour", "preuve"), ("Contre", "contre_preuve"), ("Différence avec nos essais", "difference"), ("Données", "donnees"), ("Observations", "observations"), ("Règle envisagée", "regle_envisagee"), ("Référence au hasard", "reference_au_hasard"), ("Arrêt", "arret"), ("Pour continuer", "suite"), ("Ce que l’échec apprendrait", "ce_que_l_echec_apprend"), ("Compte", "compte"), ("Piège signalé par le statisticien", "piege")]
for h in HT:
    L = [[t, h[k]] for t, k in CHAMPS if h.get(k)]
    if h["modifications"]: L.append(["Corrections après sa relecture", " ".join(h["modifications"])])
    if h["sources"]: L.append(["Sources", ", ".join(lien(re.sub(r"^https?://(www\.)?([^/]+)/.*", r"\2", u), u) for u in h["sources"])])
    tab(["Point", "Contenu"], L, plie=f"{h['id']}. {h['nom']}")

# ------------------------------------------------------------ 3
h2("s3", "3. Les données nécessaires"); p("<b>Rien n’est à acheter pour la première vague.</b> Le reste dépend de vous.")
tab(["Donnée", "Pour quoi", "État", "À savoir"], [[a, b, f'<span class="etq">{c}</span>', rempli(d, {"lien_poids": ("Publiés fin octobre", "https://www.morningstar.com/news/pr-newswire/20261029ny83870/bloomberg-commodity-index-2027-target-weights-announced")})] for a, b, c, d in DONNEES])
p("<b>Licence du CME.</b> Vos prix du CME et votre flux Rithmic sont pour votre usage personnel. Les redistribuer est interdit. Or votre dépôt est public. Il ne reçoit donc que du code, des totaux et des empreintes : aucun prix, aucune liste de trades datés. Les autres IA n’en reçoivent pas non plus.")

# ------------------------------------------------------------ 4
h2("s4", "4. Les logiciels"); p("<b>Notre environnement suffit pour tous les tests prévus.</b> Aucun des quatre logiciels ne trouve un avantage à votre place, et je n’ai vu dans aucun un contrôle des essais multiples, qui est pourtant notre plus gros problème.")
tab(["Logiciel", "Ce qu’il apporte", "Ce qui manque", "Prix", "Avis"], [[rempli(x, LIENS_LOG) for x in l] for l in LOGICIELS])
p("Le seul vrai manque est le carnet d’ordres. Aucun logiciel ne le comble : il faut l’enregistrer jour après jour. Je n’ai lu que les pages publiques, sans installer ces logiciels.")

# ------------------------------------------------------------ 5
h2("s5", "5. Les IA et les agents"); AU = json.load(open(f"{ICI}/audit.json"))
tab(["Agent", "Travail", "Rendu"], [[a, rempli(b, **AU), rempli(c, **AU)] for a, b, c in AGENTS], titre="Des missions courtes, une question chacune, pour ménager votre limite d’utilisation. J’ai vérifié chaque rendu avant de l’utiliser.")
tab(["Compétence demandée", "État", "Usage dans cette mission"], SKILLS)
h3("ChatGPT et Gemini"); p("C’est possible par leur API, mais <b>aucun des deux n’est connecté</b>. Je n’en ai simulé aucun.")
tab(["IA", "Aujourd’hui", "Ce qu’il faudrait", "Rôle utile"], [[a, b, rempli(c, LIENS_IA), d] for a, b, c, d in AUTRES_IA])
p("Mon avis : pas nécessaire pour la première vague. Leur meilleur usage serait de contredire un protocole avant de le sceller. On ne leur enverrait ni prix, ni trades, ni clé.")

# ------------------------------------------------------------ 6
h2("s6", "6. Les prop firms"); nf = len({d["firme"] for d in OFFRES.values()} | {a[0] for a in AUTRES}); inc = sum(len({"f_plafond" if x.startswith("f_plafond") else x for x in OFFRES[o]["inconnus"]}) for o in NOMS); assert inc == 187
p(f"J’ai comparé {nf} firmes. {len(NOMS)} offres et tailles ont assez de règles connues pour être calculées, {len(AUTRES)} autres sont décrites sans calcul. Règles relevées le 28 décembre 2026.")
ul(["<b>Votre robot est interdit</b> chez Apex et Take Profit Trader. Phidias n’accepte qu’un robot surveillé, semi-automatique.",
    f"<b>Il est accepté</b> chez Lucid, MyFundedFutures et Bulenox, s’il est à vous et sans haute fréquence. Topstep l’accepte aussi, mais {lien('depuis votre propre ordinateur, pas depuis un serveur', 'https://help.topstep.com/en/articles/11187768-topstepx-api-access')}. Tradeify {lien('demande la preuve qu’il est à vous', 'https://help.tradeify.co/en/articles/10468318-guidelines-for-traders')} et refuse le même robot dans une autre firme.",
    "<b>Je n’ai confirmé pour aucune offre</b> les trois à la fois : perte maximale fixe, nuits permises, robot autorisé. Vos stratégies doivent donc fermer chaque soir.",
    f"<b>Bulenox n’est pas la mieux placée.</b> À avantage égal et bon (Sharpe 1), le modèle donne {usd(S_('Bulenox option 2 50K', LU, 1.0))} par an en lecture favorable, contre {usd(S_('Lucid Flex 50K', LU, 1.0))} chez Lucid Flex. En lecture prudente : {usd(S_('Bulenox option 2 50K', SE, 1.0))} contre {usd(S_('Lucid Flex 50K', SE, 1.0))}.",
    f"<b>Si un avantage est prouvé un jour</b>, j’étudierais d’abord Lucid Flex, en 25K ou en 50K. Ce sont les deux seules offres calculées encore positives en lecture prudente avec un petit avantage (Sharpe 0,5) : {usd(S_('Lucid Flex 25K', SE, .5))} et {usd(S_('Lucid Flex 50K', SE, .5))} par an. Leurs pages ne sont pas datées : il faudra les relire avant tout achat."])
assert sorted(o for o in NOMS if S_(o, SE, .5) > 0) == ["Lucid Flex 25K", "Lucid Flex 50K"]
MO = ["Lucid Flex 25K", "Lucid Flex 50K", "Topstep 50K", "Tradeify Select Flex 50K", "Tradeify Select Daily 50K", "Tradeify Growth 50K", "MFFU Rapid 50K", "MFFU Rapid EOD 50K", "MFFU Pro 50K", "MFFU Signature 10K", "Bulenox option 2 50K", "Phidias Fundamental 50K"]
d0 = lambda x: usd(x, signe=False, d=2 if abs(x - round(x)) > 1e-9 else 0); SUI = {STATIQUE: "fixe", SOIR: "suivie le soir", INTRA: "suivie en séance"}
def vu(o, *champs, texte): return "non trouvé" if any(c in OFFRES[o]["inconnus"] for c in champs) else texte
def perte(v, t, a): return f"{d0(v)}, {SUI[t]}" + ("" if t == STATIQUE or a >= INFINI else ", figée au solde de départ" if a == 0 else f", figée à {usd(a)}")
def montant(mini, plafond):
    m, p_ = d0(mini) if mini else "", "" if plafond >= INFINI else d0(plafond)
    return f"de {m} à {p_}" if m and p_ else f"au moins {m}, plafond non trouvé" if m else f"au plus {p_}, minimum non trouvé" if p_ else "minimum et plafond non trouvés"
LE, LR = [], []
for o in MO:
    r = OFFRES[o]["regles"]; j = pl(int(r.jours_min), "jour") if r.jours_min else "aucun minimum"
    LE.append([o, f"{d0(r.prix)}" + (" par mois" if r.mensuel else "") + (f", puis {d0(r.prix_suivant)}" if r.prix_suivant != r.prix else ""), d0(r.objectif), perte(r.perte, r.type_perte, r.arret), vu(o, "limite_jour", texte="aucune" if r.limite_jour >= INFINI else f"{d0(r.limite_jour)} ({'échec' if r.limite_jour_echec else 'pause'})"), vu(o, "meilleur_jour", texte="aucune limite" if r.meilleur_jour >= INFINI else f"{pct(r.meilleur_jour)} du gain au plus"), vu(o, "jours_min", texte=j) + ("" if r.delai >= INFINI else ", 30 jours pour réussir"), d0(r.activation) if r.activation else "aucune"])
    cond = [x for x in ((f"{int(r.f_jours)} jours" + (f" gagnants d’au moins {d0(r.f_gain_jour)}" if r.f_gain_jour else " de trading")) if r.f_jours else "", f"meilleur jour sous {pct(r.f_meilleur_jour)}" if r.f_meilleur_jour < INFINI else "", f"au moins {d0(r.f_seuil)} de gain" if r.f_seuil else "", f"{d0(r.f_gain_cycle)} de gain par cycle" if r.f_gain_cycle > 0 else "") if x]
    LR.append([o, perte(r.f_perte, r.f_type, r.f_arret), d0(r.f_tampon) if r.f_tampon else "aucune", ", ".join(cond) or "aucune trouvée", montant(r.f_retrait_min, r.f_plafond_1) + (f", au plus {pct(r.f_part_retirable)} du gain" if r.f_part_retirable < 1 else ""), vu(o, "f_nombre_max", texte="sans limite" if r.f_nombre_max >= INFINI else f"{int(r.f_nombre_max)}, puis compte réel ou fin"), pct(r.part), OFFRES[o]["robot"].replace("non : ", "")])
tab(["Offre", "Prix, puis nouvel essai", "Objectif", "Perte maximale", "Limite du jour", "Meilleur jour", "Durée", "Activation"], LE, plie="Réussir l’évaluation : les règles de douze offres")
tab(["Offre", "Perte maximale", "Réserve à laisser", "Conditions", "Montant d’un retrait", "Nombre de retraits", "Votre part", "Robot"], LR, plie="Être payé : les règles des douze mêmes offres")
tab(["Firme", "Offre", "Robot", "Prix", "Objectif / perte maximale", "À savoir"], [[a, lien(b, u), c, d, f, g] for a, b, c, d, f, g, u, _ in AUTRES], plie=f"{len(AUTRES)} offres décrites sans calcul : une règle ou un prix manque, ou le robot est interdit")
vus = {}; [vus.setdefault(id(source(o)), (o, source(o))) for o in NOMS]
tab(["Offre", "Niveau de preuve", "Date", "Pages"], [[re.sub(r" \d+K.*| option 2.*", "", o), s["niveau"], s["date"], ", ".join(lien(t, u) for t, u in s["liens"])] for o, s in vus.values()], plie="Les sources des règles, avec leur date")
p("« Suivie le soir » : le plancher monte avec votre meilleur solde du soir. « Suivie en séance » : il monte avec le plus haut touché en séance, même si le trade se retourne. C’est la règle la plus dure. Les tableaux complets, toutes tailles, sont dans le classeur Excel (laboratoire-fluxes.xlsx).", "note")

# ------------------------------------------------------------ 7
h2("s7", "7. Le modèle économique des payouts"); p("Cinq choses à ne jamais confondre :"); tab(["Étape", "Où nous en sommes", "À savoir"], ETAPES)
p("<b>ROI = (payouts nets − coûts totaux) ÷ coûts totaux.</b> Les coûts comptent le prix des challenges, les nouveaux essais, l’activation et les abonnements. Les commissions et le glissement sont déjà dans chaque trade. Les payouts sont nets de la part de la firme.")
p("Le simulateur joue une année de bourse : on achète un challenge, on recommence si on échoue, on passe en compte financé si on réussit, on demande les retraits dès que c’est permis. Il rejoue 40 000 années par cas. Les gains sont inventés, avec un avantage que je choisis. Il ne dit donc pas ce que vous gagnerez : il compare les firmes à avantage égal.")
CHO = sorted([o for o in ("Lucid Flex 25K", "Lucid Flex 50K", "Lucid Flex 100K", "Lucid Flex 150K", "Lucid Pro 25K", "Tradeify Select Flex 50K", "Tradeify Growth 50K", "Topstep 50K", "MFFU Rapid 50K", "MFFU Signature 10K", "Bulenox option 2 50K", "Phidias Fundamental 50K")], key=lambda o: -S_(o, SE, 1.0))
A, B = -1500, 3250; X = lambda v: 100 * (v - A) / (B - A); assert all(A < S_(o, l, 1.0) < B for o in CHO for l in (LU, SE)); GR = (-1000, 0, 1000, 2000, 3000)
gri = "".join(f'<i class="{"ref0" if v == 0 else "gr"}" style="left:{X(v):.2f}%"></i>' for v in GR); hal = ""
for o in CHO:
    a, b = S_(o, SE, 1.0), S_(o, LU, 1.0); bu = e(f"{o}, Sharpe 1\nLecture prudente : {usd(a)} par an\nLecture favorable : {usd(b)} par an\nAu hasard, prudente : {usd(S_(o, SE, 'hasard'))}")
    hal += f'<div class="rang"><div class="nom">{o.replace(" option 2", "").replace("Phidias Fundamental 50K", "Phidias 50K (robot surveillé)")}</div><div class="zone hal">{gri}<div class="cible" tabindex="0" data-b="{bu}" aria-label="{bu}" style="top:4px;left:0;width:100%"><i class="trait" style="left:{X(a):.2f}%;width:{X(b) - X(a):.2f}%"></i><i class="pt s2" style="left:{X(a):.2f}%"></i><i class="pt s1" style="left:{X(b):.2f}%"></i><span class="vg" style="left:{X(a):.2f}%">{usd(a)}</span><span class="vd" style="left:{X(b):.2f}%">{usd(b)}</span></div></div></div>'
hal = f'<div class="plan halt">{hal}<div class="axe">' + "".join(f'<span style="left:{X(v):.2f}%">{usd(v)}</span>' for v in GR) + "</div></div>"
RI = {o: max(F[o, l, 1.0][c] / getattr(OFFRES[o]["regles"], q) for l in (LU, SE) for c, q in (("risque_eval", "perte"), ("risque_finance", "f_perte"))) for o in CHO}; TR = [o for o in CHO if RI[o] > .15 + 1e-9]; assert TR == ["MFFU Signature 10K"], RI
html_.append(figure("Le même bon avantage gagne ou perd selon l’offre", "Résultat net moyen par an, avec un Sharpe de 1 que nous n’avons pas aujourd’hui", hal, "", [("s2", "lecture prudente : un seul retrait par compte"), ("s1", "lecture favorable : règle inconnue supposée absente")], f"Le résultat réel dépendra des règles que je n’ai pas trouvées. Un seul compte à la fois. Chaque trade risque au plus 15 % de la perte maximale, sauf {TR[0]}, où un seul contrat en risque déjà {pct(RI[TR[0]])}."))
def seuil(o, l):
    """Sharpe ou la moyenne annuelle passe au-dessus de zero (interpolation entre les cas calcules)."""
    g = [(a, S_(o, l, a)) for a in (0.0, .5, 1.0, 1.5, 2.0, 3.0)]
    assert g[0][1] < 0
    for (a, x), (b, y) in zip(g, g[1:]):
        if x < 0 <= y: z = a - x * (b - a) / (y - x); return "proche de 0" if z < .05 else dec(z, 1)
    return "plus de 3"
tab(["Offre", "Coût moyen par an", "Au hasard, favorable", "Au hasard, prudente", "Sharpe 1, favorable", "Sharpe 1, prudente", "ROI à Sharpe 1, favorable puis prudent", "Sharpe minimal, prudente"], [[o, usd(F[o, LU, 1.0]["cout"], signe=False), usd(S_(o, LU, "hasard")), usd(S_(o, SE, "hasard")), usd(S_(o, LU, 1.0)), usd(S_(o, SE, 1.0)), f"{pct(F[o, LU, 1.0]['roi'])} ; {pct(F[o, SE, 1.0]['roi'])}", seuil(o, SE)] for o in CHO], num=range(1, 8), plie="Les douze offres en chiffres : coût, hasard, Sharpe 1, ROI et avantage minimal")
p("« Au hasard » : des trades sans aucune information, frais payés. C’est ce qu’il faut supposer tant que rien n’est prouvé. « Sharpe minimal » : l’avantage à partir duquel la lecture prudente ne perd plus. Le coût est celui de la lecture favorable.", "note")
lf, ls = F["Lucid Flex 50K", LU, "hasard"], F["Lucid Flex 50K", SE, "hasard"]
ul(["<b>L’offre compte autant que la stratégie.</b> " + f"Au même Sharpe de 1, le résultat favorable va de {usd(min(S_(o, LU, 1.0) for o in NOMS))} à {usd(max(S_(o, LU, 1.0) for o in NOMS))} par an sur les {len(NOMS)} offres.",
    f"<b>Le 50K n’est pas toujours le meilleur choix.</b> Lucid Flex 25K coûte {usd(F['Lucid Flex 25K', LU, 1.0]['cout'], signe=False)} par an contre {usd(F['Lucid Flex 50K', LU, 1.0]['cout'], signe=False)}, pour un ROI proche ({pct(F['Lucid Flex 25K', LU, 1.0]['roi'])} contre {pct(F['Lucid Flex 50K', LU, 1.0]['roi'])}). Les grands comptes perdent leur intérêt dès que l’avantage est faible.",
    f"<b>Un piège du modèle.</b> En pur hasard, Lucid Flex 50K montre {usd(lf['net'])} par an en lecture favorable, mais {usd(ls['net'])} en lecture prudente. Ce n’est pas un filon. Le premier chiffre suppose que la firme paie toujours, sans refus et sans règle cachée.",
    f"<b>Un coût à ajouter.</b> Je n’ai pas trouvé le prix des données et du logiciel chez la plupart des firmes : il n’est pas compté. Chez Bulenox, il est affiché : 216 $ par mois de compte financé. En le comptant, son résultat favorable tombe de {usd(S_('Bulenox option 2 50K', LU, 1.0))} à {usd(S_('Bulenox option 2 50K avec données et logiciel', LU, 1.0))} par an. Le classeur a une case pour l’ajouter.",
    "<b>Un piège des règles.</b> Avec « cinq jours gagnants de 150 $ », un robot qui gagne 147 $ par bon jour n’est jamais payé, même s’il est rentable.",
    "<b>Risquer plus par trade améliore le plus souvent ce modèle</b>, car la perte est limitée au prix du challenge. Je ne le suis pas : vous avez demandé de ne pas gonfler les profits avec la taille."])
CA = [("aucun_challenge", "o1", "aucun challenge réussi"), ("sans_retrait", "o2", "réussi, mais aucun retrait"), ("un_retrait", "o3", "un seul retrait"), ("plusieurs", "o4", "plusieurs retraits")]; FI = ("Lucid Flex 25K", "Lucid Flex 50K", "Topstep 50K", "Tradeify Select Flex 50K", "Bulenox option 2 50K"); li = ""
for o in FI:
    for a, n in (("hasard", "au hasard"), (1.0, "Sharpe 1")):
        r = AN[o, a]; assert abs(sum(r[k] for k, *_ in CA) - 1) < 1e-9; li += f'<div class="rang"><div class="nom">{o.replace(" option 2", "")}, {n}</div><div class="pile">' + "".join(f'<div class="seg {c}" tabindex="0" data-b="{e(f"{o}, {n}{chr(10)}{t[0].upper() + t[1:]} : {pct(r[k])} des années{chr(10)}Résultat moyen de ces années : {usd(r["net_" + k])}")}" aria-label="{e(f"{o}, {n}, {t} : {pct(r[k])}")}" style="flex:{r[k]:.4f} 1 0">{f"<span>{pct(r[k])}</span>" if r[k] >= .10 else ""}</div>' for k, c, t in CA if r[k] >= .004) + "</div></div>"
TA = (["Offre", "Avantage", *[t[0].upper() + t[1:] for *_, t in CA]], [[o, n, *[f"{pct(AN[o, a][k])} ({usd(AN[o, a]['net_' + k])})" for k, *_ in CA]] for o in FI for a, n in (("hasard", "aucun, au hasard"), (1.0, "Sharpe 1"))])
html_.append(figure("Comment se terminent les années, en lecture favorable", "Part des 40 000 années simulées selon leur issue, un compte à la fois", f'<div class="plan annees">{li}</div>', table(*TA, num=range(2, 6)), [(c, t) for _, c, t in CA], f"Un seul retrait ne suffit souvent pas : chez Topstep, même avec un Sharpe de 1, ces années finissent en moyenne à {usd(AN['Topstep 50K', 1.0]['net_un_retrait'])}. Lecture favorable : la réalité sera moins bonne."))
md_.append("**Comment se terminent les années, en lecture favorable** (résultat moyen de ces années entre parenthèses)\n\n| " + " | ".join(TA[0]) + " |\n|---|---|---:|---:|---:|---:|\n" + "\n".join("| " + " | ".join(md(x) for x in l) + " |" for l in TA[1]) + "\n")
TX = lambda o, a: F[o, LU, a]["reussites"] / F[o, LU, a]["tentatives"]; TE = ("Lucid Flex 25K", "Lucid Flex 50K", "Topstep 50K", "Tradeify Select Flex 50K", "MFFU Rapid 50K", "Phidias Fundamental 50K", "Bulenox option 2 50K")
assert all(abs(TX(o, a) - F[o, SE, a]["reussites"] / F[o, SE, a]["tentatives"]) < .01 for o in TE for a in ("hasard", 1.0))
tab(["Offre", "Une tentative, au hasard", "Une tentative, Sharpe 1", "Tentatives dans l’année, Sharpe 1", "Au moins un challenge réussi dans l’année, au hasard", "Au moins un challenge réussi dans l’année, Sharpe 1"], [[o, pct(TX(o, "hasard")), pct(TX(o, 1.0)), dec(F[o, LU, 1.0]["tentatives"], 1), *["plus de 99 %" if 1 - AN[o, a]["aucun_challenge"] >= .995 else pct(1 - AN[o, a]["aucun_challenge"]) for a in ("hasard", 1.0)]] for o in TE], num=range(1, 6), titre="Réussir un challenge : le taux par tentative, puis après une année d’essais (40 000 années simulées par cas)")
p(f"<b>Ne confondez pas les deux.</b> Au hasard, une tentative réussit {pct(min(TX(o, 'hasard') for o in TE))} à {pct(max(TX(o, 'hasard') for o in TE))} du temps. Mais à force d’en acheter, on en réussit au moins un dans {pct(min(1 - AN[o, 'hasard']['aucun_challenge'] for o in TE))} à {pct(max(1 - AN[o, 'hasard']['aucun_challenge'] for o in TE))} des années, toujours au hasard. Réussir un challenge ne prouve donc pas un avantage. Une tentative encore en cours à la fin de l’année compte comme non réussie.")
AV = ("hasard", 0.0, .5, 1.0, 1.5, 2.0); r = {(l, a): F["Lucid Flex 50K", l, a] for l in (LU, SE) for a in AV}
tab(["Avantage réel", "Favorable, par an", "Prudente, par an", "Au moins un retrait", "Année gagnante", "Une mauvaise année sur dix finit sous"], [["Pur hasard" if a == "hasard" else f"Sharpe {dec(a, 1)}", usd(r[LU, a]["net"]), usd(r[SE, a]["net"]), pct(r[LU, a]["un_retrait"]), pct(r[LU, a]["annee_gagnante"]), usd(r[LU, a]["net_p10"])] for a in AV], num=range(1, 6), plie="Lucid Flex 50K : du pur hasard à un avantage exceptionnel")
p("« Pur hasard » : aucune information, donc les frais font perdre peu à peu. « Sharpe 0 » : un tout petit avantage, qui paie juste les frais. C’est pourquoi les deux lignes diffèrent.", "note")
p("<b>Conclusion : pas de challenge maintenant.</b> Aucune stratégie du projet n’a un Sharpe prouvé au-dessus de zéro, une fois comptés tous nos essais. Dans le classeur Excel, vous pouvez changer l’offre, l’avantage et la part des retraits vraiment versés : tout se recalcule.")

# ------------------------------------------------------------ 8
h2("s8", "8. Les trois expériences prioritaires"); H = {h["id"]: h for h in HY}; PL = {(l["id"], l["mesure"].split(",")[0]): l for l in PU["lignes"]}; p1 = PL["LAB-01", "panier de 7 marchés"]; p5 = next(l for l in PU["lignes"] if l["id"] == "LAB-05"); p2 = next(l for l in PU["lignes"] if l["id"] == "LAB-02")
QU = {"LAB-01": "Les marchés qui ont trop bougé la nuit reviennent-ils pendant la journée, par rapport à leurs voisins ?", "LAB-05": "Le dernier mouvement de chaque grande action annonce-t-il la demi-heure suivante du Nasdaq ?", "LAB-02": "Quand des comptes sont fermés de force, le bitcoin rebondit-il plus qu’après un choc ordinaire ?"}
Q1, Q5 = PC_["LAB-01"], PC_["LAB-05"]; CO = {"LAB-01": f"Si l’effet est aussi fort que dans l’étude : {pct(Q1['publie']['toutes'])} au plus. S’il a fondu de moitié : {pct(Q1['moitie']['toutes'])} au plus.", "LAB-05": f"{pct(Q5['publie']['toutes'])} si le Sharpe est de 1,5 avant frais. C’est mon hypothèse : l’étude ne donne que 0,98 après frais. S’il a fondu de moitié : {pct(Q5['moitie']['toutes'])}. C’est voulu : un effet si petit ne paierait plus les frais.", "LAB-02": f"Aucun chiffre publié fiable. Avec {p2['observations']} épisodes, il faut un effet d’environ {round(p2['plus_petit_effet_brut_visible_pb'])} points de base pour le voir."}
PS = {"LAB-01": f"t d’au moins {dec(p1['seuil_t'], 1)} après frais, mieux que 95 % des tirages mélangés, même signe chaque année.", "LAB-05": f"t d’au moins {dec(p5['seuil_t'], 1)}, et une corrélation d’au moins {dec(p5['correlation_utile'], 3)} : en dessous, les frais mangent tout.", "LAB-02": f"t d’au moins {dec(p2['seuil_t'])} contre les chocs ordinaires, dans les deux moitiés de la période."}
C8 = {"LAB-01": "Seulement trois micros possibles : pétrole, or et cuivre. L’effet devra tenir aussi sur ces trois-là.", "LAB-05": "1 MNQ, fermé chaque soir.", "LAB-02": "Micro bitcoin, si la firme l’accepte."}
tab(["", *[f"{H[i]['id']}. {H[i]['nom']}" for i in PREMIERS]], [["Question", *[QU[i] for i in PREMIERS]], ["Données", *[f"{H[i]['etat_donnees'][0].upper() + H[i]['etat_donnees'][1:]}. {H[i]['observations'][0].upper() + H[i]['observations'][1:]}" + ("" if H[i]['observations'].endswith(".") else ".") for i in PREMIERS]], ["Règle", *[H[i]["regle_envisagee"] for i in PREMIERS]], ["Sur un compte 50K", *[C8[i] for i in PREMIERS]], ["Référence au hasard", *[H[i]["reference_au_hasard"] for i in PREMIERS]], ["Arrêt rapide", *[H[i]["arret"] for i in PREMIERS]], ["Pour continuer", *[PS[i] for i in PREMIERS]], ["Chance que le test le voie", *[CO[i] for i in PREMIERS]], ["Chance que ce soit vrai et exploitable", *[f"{CH[i]} %" for i in PREMIERS]], ["Si ça échoue, nous saurons que", *[H[i]["ce_que_l_echec_apprend"] for i in PREMIERS]]])
p("<b>Pourquoi cet ordre ?</b> D’abord les deux tests qui ont le plus de chances de voir un effet s’il est aussi fort que prévu. Ils ne coûtent rien. LAB-02 vient après, car aucun chiffre publié n’est fiable.")
p("<b>Ma réserve principale.</b> Pour LAB-01, l’étude trie les marchés à l’ouverture même. Nous entrerions une heure plus tard. Une partie de l’effet peut déjà être partie. Je n’ai lu que des extraits de cette étude, et je n’ai trouvé aucun chiffre après frais.")

# ------------------------------------------------------------ 9
h2("s9", "9. Les critères de validation et d’invalidation"); p("Une piste doit passer dix portes, dans l’ordre. Une seule porte fermée suffit pour l’arrêter.")
tab(["Porte", "Ce qu’on demande", "Ce qui l’arrête"], [[a, b, c or "Vous seul décidez."] for a, b, c in PORTES])
tab(["Verdict", "Quand"], VERDICTS, titre="Trois verdicts possibles. Le mot « validée » n’est pas utilisé pour un simple bon profit passé.")
h3("Le budget d’erreur"); SE_ = PU["tables"]["seuils"]
p(f"Plus on essaie, plus le hasard produit de faux succès. Avec 453 essais jugés à t 2, il en donnerait une dizaine à lui seul. La règle est donc : <b>la barre monte à chaque essai et ne redescend jamais</b>. Le premier essai doit atteindre t {dec(SE_['1'], 1)}, le quatrième {dec(SE_['4'])}, le douzième {dec(SE_['12'])}. Le risque d’un seul faux succès reste ainsi sous 5 % pour tous les essais de ce laboratoire. Les tests 60/40 et nouvelles, scellés avant, ont leur propre budget. Et cette règle ne rattrape pas les 453 essais passés : aucun de leurs résultats ne sert de preuve ici.")
tab(["Essai numéro", *[str(k) for k in range(1, 13)]], [["t minimal", *[dec(SE_[str(k)]) for k in range(1, 13)]]], num=range(1, 13), large=False)
VR = PU["tables"]["vrai_si_positif"]; tab(["Chance de départ", *[f"t {k.replace('.', ',')}" for k in ("2.0", "2.5", "3.0", "3.7")]], [[k, *["plus de 99 %" if VR[k][t] >= .995 else pct(VR[k][t]) for t in ("2.0", "2.5", "3.0", "3.7")]] for k in VR], num=range(1, 5), large=False, titre="Un test réussi n’est pas une preuve. Chance qu’il montre un vrai effet, selon la chance de départ et la barre franchie, pour un test qui voit un vrai effet une fois sur deux :")
AN80 = PU["tables"]["annees_pour_80"]; p(f"Autre limite à connaître : avec un seul marché et une règle jouée tous les jours, il faut environ {ent(AN80['1.0'], 0)} ans de données pour prouver un Sharpe de 1 (t d’au moins 3, vu huit fois sur dix), et {ent(AN80['0.5'], 0)} ans pour un Sharpe de 0,5. C’est pourquoi les briques trop petites ne sont jamais jugées seules, et pourquoi le suivi futur est obligatoire.")
tab(["Votre point 7", "Où il est appliqué"], [[f"{i}. {a}", b] for i, (a, b) in enumerate(METHODE, 1)], plie="Vos neuf exigences de méthode, une par une")

# ------------------------------------------------------------ 10
h2("s10", "10. Le plan de recherche hiérarchisé"); tab(["Ordre", "Étape", "Travail", "Décision à la fin"], PLAN, titre="Aucun test sur des prix réels avant votre accord sur ce programme. Ensuite, une étape après l’autre, avec un rapport à la fin de chaque test, bon ou mauvais.")
p("<b>Le même rapport après chaque test.</b> Vos onze points : nombre de trades, profit factor, Sharpe, espérance par trade, drawdown maximal, taux de réussite, challenges réussis et échoués, pourcentage de réussite, résultats hors échantillon, résistance aux frais, comparaison avec le hasard. J’y ajoute la taille de l’effet, sa fourchette d’incertitude et le nombre d’observations.")
h3("En parallèle, sans rien modifier"); tab(["Quand", "Quoi", "À savoir"], PARALLELE)
h3("Si la première vague ne donne rien"); p("Ce ne sera pas la preuve qu’aucune stratégie n’existe. On saura seulement que ces trois règles-là, sur ces marchés et à ces heures, ne paient pas. Chaque fiche dit ce que son échec apprend, et ce qu’il n’apprend pas. On passe alors à l’information physique (LAB-04), puis au carnet, à condition de l’avoir enregistré.")
h3("La protection de FLUXES"); p("Les quatre confluences, les configurations gelées, les données et les protocoles scellés n’ont pas été touchés. Le laboratoire vit sur sa propre branche. Aucun ordre, aucun achat, aucune dépense.")

# ------------------------------------------------------------ limites
h2("s11", "Ce que je n’ai pas vérifié"); ul([rempli(x, {"lien_pays": ("Topstep", "https://help.topstep.com/en/articles/8284116-am-i-eligible-to-trade-with-topstep")}, inconnues=inc, offres=len(NOMS)) for x in LIMITES])
p("<b>Contrôles faits.</b> Totaux de la cartographie vérifiés par programme. Simulateur comparé à une seconde version écrite à part. Classeur : aucune erreur de formule, 957 valeurs comparées au simulateur, toutes identiques." + (f" {AU['controle']}" if AU["controle"] else ""), "note")

# ------------------------------------------------------------ sorties
PLUS = open(f"{P}/quantlab/livrable/plus.css").read() + """
.nb{white-space:nowrap}.carte{display:grid;grid-template-columns:minmax(150px,1.6fr) repeat(var(--n),1fr);gap:2px;font-size:.84rem}.cn{line-height:1.25;padding:5px 8px 5px 0;align-self:center}.ct{color:var(--gris);font-size:.74rem;line-height:1.2;text-align:center;align-self:end;padding-bottom:4px}.ca{min-height:32px;border-radius:4px;display:flex;align-items:center;justify-content:center;font-variant-numeric:tabular-nums}
.c0{color:var(--gris);background:var(--plan);box-shadow:inset 0 0 0 1px var(--grille)}.c1{--c:var(--o1);--t:var(--t1)}.c2{--c:var(--o2);--t:var(--t2)}.c3{--c:var(--o3);--t:var(--t3)}.c4{--c:var(--o4);--t:var(--t4)}.ca:not(.c0){background:var(--c);color:var(--t);font-weight:600}.ca:focus{outline:2px solid var(--gris);outline-offset:1px}
:root{--t1:#0b0b0b;--t2:#0b0b0b;--t3:#fff;--t4:#fff}@media (prefers-color-scheme:dark){:root:not([data-theme=light]){--t1:#fff;--t2:#0b0b0b;--t3:#0b0b0b;--t4:#0b0b0b}}:root[data-theme=dark]{--t1:#fff;--t2:#0b0b0b;--t3:#0b0b0b;--t4:#0b0b0b}
.annees .seg.o1{color:var(--t1)}.annees .seg.o2{color:var(--t2)}.annees .seg.o3{color:var(--t3)}.annees .seg.o4{color:var(--t4)}
.hal{height:26px;margin:0 62px 0 58px}.halt .axe{margin-left:270px;margin-right:62px}.trait{position:absolute;top:8px;height:2px;background:var(--axe)}.ref0{position:absolute;top:-3px;bottom:-3px;width:1.5px;background:var(--gris)}.vg,.vd{position:absolute;top:0;font-size:.78rem;line-height:18px;white-space:nowrap;font-variant-numeric:tabular-nums}.vg,.vd{background:var(--carte);line-height:16px;top:1px}.vg{transform:translateX(-100%);margin-left:-9px;padding-left:2px}.vd{margin-left:9px}.halt .axe span:first-child,.halt .axe span:last-child{transform:translateX(-50%)}
.n .etq,.etq{white-space:normal}table.large td:not(.n){min-width:120px}table.large thead th.n{white-space:normal;min-width:74px}table.large tbody th{min-width:120px}@media(min-width:641px){table.dense{font-size:.82rem}table.dense td,table.dense th{padding:8px 8px}table.large.dense td:not(.n){min-width:80px}table.large.dense tbody th{min-width:92px}table.large.dense td.n{white-space:normal}}figure table{font-size:.82rem}figure table th,figure table td{padding:7px 8px}figure table tbody th{min-width:110px}figure table thead th.n{white-space:normal}
@media (max-width:640px){.carte{grid-template-columns:repeat(var(--n),1fr)}.cn{grid-column:1/-1;padding:6px 0 1px}.cn.vide{display:none}.ct{font-size:.62rem;height:62px;position:relative}.ct span{writing-mode:vertical-rl;transform:rotate(180deg);white-space:nowrap}.ct{display:flex;justify-content:center;align-items:flex-end}.ca{min-height:28px}.hal{margin:0 54px 0 50px}.halt .axe{margin-left:50px;margin-right:54px}.halt .axe span:nth-child(4){display:none}}
"""
def soigner(x):
    """Texte affiche seulement : vrai signe moins, apostrophes courbes, heures et valeurs de t insecables."""
    x = re.sub(r"(?<![\w-])-(?=\d)", "−", x).replace("'", "’"); x = re.sub(r"(?<=\d) h(?: (?=\d\d\b))?", lambda m: m[0].replace(" ", "\u00a0"), x); x = re.sub(r"\b(t|p) (?=[−=\d])", "\\1\u00a0", x); return re.sub(r"\bLAB-\d\d\b", r'<span class="nb">\g<0></span>', x)
corps = lier(re.sub(r">[^<]+<", lambda m: soigner(m[0]), "\n".join(html_))); out = os.environ.get("SORTIE", ICI)
page = f'<!DOCTYPE html>\n<html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>FLUXES, laboratoire de recherche quantitative</title><style>{CSS}{PLUS}</style></head><body><main>{corps}</main><script>{JS}</script></body></html>\n'
t = re.sub(r"(?<=[^\W\d_])'(?=\w)", "’", "\n".join(md_)); assert not re.search(r"\{\w+\}", corps + t), re.search(r".{30}\{\w+\}.{30}", corps + t)[0]
open(f"{out}/laboratoire-fluxes.html", "w", encoding="utf-8").write(page); open(f"{out}/RAPPORT.md", "w", encoding="utf-8").write(t); print("page", len(page) // 1024, "Ko, texte", len(t) // 1024, "Ko")
