# Robot multi-marches : tableau de bord (argent virtuel)

Mis a jour le **2026-12-02**. Deux comptes virtuels de 50 000 $, risque vise 12 %/an (environ 6 000 $). Aucun argent reel n'est engage.

| Compte | Solde | Gain | Etat |
|---|---|---|---|
| Melange 50/50 (tendance + achat permanent) | 48,194 $ | -1,806 $ | 🟡 Dans la zone normale |
| Tendance seule | 50,561 $ | +561 $ | 🟡 Dans la zone normale |

La zone bleue de chaque graphique montre ou tombaient 8 resultats sur 10 dans l'historique 2007-2026, au meme risque. Tant que la ligne reste dedans, le compte se comporte comme prevu. Des semaines negatives sont normales : il faut plusieurs mois pour juger.

## Melange 50/50 (tendance + achat permanent)

Demarre le 2026-09-25. Historique 2007-2026 au meme risque : Sharpe 0,78, environ +9 %/an en moyenne, pire baisse -19 %, 3 annees sur 4 positives.

**🟡 Dans la zone normale : se comporte comme sur les 20 ans d'historique.**

| Mesure | Valeur |
|---|---|
| Solde virtuel | **48,194 $** (depart 50 000 $) |
| Gain depuis le depart | -1,806 $ (-3.6%) |
| Baisse depuis le plus haut | -4.1% |
| Zone normale a ce stade (8 cas sur 10) | de -2,449 $ a +4,198 $ (moyenne +874 $) |
| Challenge Phidias 50K virtuel | en cours : -1,806 $ sur +4 000 $, marge restante 418 $ |

![Gain du compte et zone normale](courbe_melange.svg)

| Contrat | Marche | Sens | Nombre |
|---|---|---|---|
| MET | Ether | Vente | 6 |
| M6E | Euro | Vente | 1 |

<details><summary>10 derniers jours</summary>

| Date | Resultat du jour | Solde |
|---|---|---|
| 2026-12-02 | +29 $ | 48,194 $ |
| 2026-12-01 | +21 $ | 48,165 $ |
| 2026-11-30 | +65 $ | 48,144 $ |
| 2026-11-27 | +57 $ | 48,079 $ |
| 2026-11-25 | -14 $ | 48,035 $ |
| 2026-11-24 | -82 $ | 48,049 $ |
| 2026-11-23 | +62 $ | 48,130 $ |
| 2026-11-20 | -39 $ | 48,068 $ |
| 2026-11-19 | -66 $ | 48,152 $ |
| 2026-11-18 | +3 $ | 48,219 $ |

Journal complet : [journal_melange.csv](journal_melange.csv)

</details>

## Tendance seule

Demarre le 2026-09-25. Historique 2007-2026 au meme risque : Sharpe 0,56, environ +7 %/an en moyenne, pire baisse -23 %, 13 annees sur 20 positives.

**🟡 Dans la zone normale : se comporte comme sur les 20 ans d'historique.**

| Mesure | Valeur |
|---|---|
| Solde virtuel | **50,561 $** (depart 50 000 $) |
| Gain depuis le depart | +561 $ (+1.1%) |
| Baisse depuis le plus haut | -0.2% |
| Zone normale a ce stade (8 cas sur 10) | de -2,696 $ a +3,951 $ (moyenne +628 $) |
| Challenge Phidias 50K virtuel | perdu le 2026-10-22 |

![Gain du compte et zone normale](courbe.svg)

| Contrat | Marche | Sens | Nombre |
|---|---|---|---|
| MET | Ether | Vente | 6 |
| MSF | Franc suisse | Vente | 2 |
| 2YY | Taux 2 ans | Achat | 1 |
| M6E | Euro | Vente | 1 |
| MHG | Cuivre | Vente | 1 |
| MBT | Bitcoin | Vente | 1 |

<details><summary>10 derniers jours</summary>

| Date | Resultat du jour | Solde |
|---|---|---|
| 2026-12-02 | -41 $ | 50,561 $ |
| 2026-12-01 | +225 $ | 50,602 $ |
| 2026-11-30 | +460 $ | 50,377 $ |
| 2026-11-27 | +34 $ | 49,917 $ |
| 2026-11-25 | -293 $ | 49,903 $ |
| 2026-11-24 | +246 $ | 50,196 $ |
| 2026-11-23 | -483 $ | 49,949 $ |
| 2026-11-20 | -144 $ | 50,432 $ |
| 2026-11-19 | +204 $ | 50,618 $ |
| 2026-11-18 | +634 $ | 50,415 $ |

Journal complet : [journal.csv](journal.csv)

</details>

Contrats de taux (2YY, 10Y, 30Y) : le sens indique est celui de l'ordre sur le contrat, inverse de celui des obligations. Methode et resultats historiques : [../README.md](../README.md).
