"""Version 6 de la fiche LAB-01 : le resultat du test du 28 decembre 2026. Tous les chiffres viennent de resultats.jsonl. Les onze autres fiches ne changent pas ; la version 5 est gardee dans hypotheses_v5.jsonl.
Ecrit aussi essais.jsonl : le registre des essais du laboratoire, une ligne par essai, jamais modifiee ensuite."""
import json, os, shutil
P = os.environ["P"]; D = f"{P}/quantlab/hypotheses"; V5 = f"{D}/hypotheses_v5.jsonl"
if not os.path.exists(V5): shutil.copyfile(f"{D}/hypotheses.jsonl", V5)
H = [json.loads(x) for x in open(V5)]; h = next(x for x in H if x["id"] == "LAB-01"); assert len(H) == 12 and h["version"] == 5
R = {x["etape"]: x for x in map(json.loads, open(f"{P}/lab01/coffre/resultats.jsonl"))}; V, C = R["validation"]["resultat"], R["decouverte"]["resultat"]["cotations"]; F = V["futures"]
assert all(V["verdict"][s]["issue"] == "rejetee" for s in ("retour", "continuation")); n = lambda x, d=2: f"{x:+.{d}f}".replace(".", ",").replace("-", "−")
SEAU = json.load(open(f"{P}/lab01/coffre/sceau.json")); SHA = SEAU["protocole"]
h["resultat"] = {s: dict(verdict="rejetée", seances=F["seances"], trades=4 * F["seances"], t_brut=round(F[s]["brut"]["t_retenu"], 2), t_net=round(F[s]["net"]["t_retenu"], 2), gain_brut_part_du_mouvement=round(F[s]["brut"]["moyenne"], 4), gain_net_part_du_mouvement=round(F[s]["net"]["moyenne"], 4),
    intervalle_brut=[round(F[s]["brut"]["bas"], 4), round(F[s]["brut"]["haut"], 4)], sharpe_net=round(F[s]["net"]["sharpe_an"], 2), decouverte_t_brut=round(C[s]["brut"]["t_retenu"], 2)) for s in ("retour", "continuation")}
h.update(decision="rejetée dans les deux sens le 28 décembre 2026 ; ne pas rejouer sur ces dates", vague="terminée", version=6,
    ce_que_l_echec_apprend=f"Sur ces 7 marchés et à ces heures, le classement de la nuit ne donne aucun avantage démontré : t avant frais de {n(F['retour']['brut']['t_retenu'])} pour le retour et de {n(F['continuation']['brut']['t_retenu'])} pour la continuation. Un effet moyen, comme celui de l'étude, était rejeté 34 fois sur 100 : l'échec ne ferme donc pas toute la famille. Les frais de quatre trades par jour coûtent à eux seuls 0,7 à 1,0 de Sharpe par an.",
    modifications=[*h["modifications"], "Version 6, après le test : résultat inscrit. La règle n'a pas été touchée et ne sera pas rejouée sur ces dates."])
open(f"{D}/hypotheses.jsonl", "w").write("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in H))
E = [dict(essai=i, id="LAB-01", sens=s, scelle=SEAU["heure"] if "heure" in SEAU else "2026-12-28T13:27:17Z", empreinte=SHA, lance=R["validation"]["heure"], seuil_t=2.5, seuil_rejet_t=2.0, **{k: v for k, v in h["resultat"][s].items()}) for i, s in enumerate(("retour", "continuation"), 1)]
f = f"{D}/essais.jsonl"; assert not os.path.exists(f), "registre deja commence : on ajoute, on n'efface pas"; open(f, "w").write("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in E)); print("LAB-01 version 6 ;", len(E), "essais"); print(open(f).read())
