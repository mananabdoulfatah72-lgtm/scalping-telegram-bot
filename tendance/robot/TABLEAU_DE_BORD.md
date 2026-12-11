# Robot multi-marches : tableau de bord (argent virtuel)

Mis a jour le **2026-12-11**. Deux comptes virtuels de 50 000 $, risque vise 12 %/an (environ 6 000 $). Aucun argent reel n'est engage.

| Compte | Solde | Gain | Etat |
|---|---|---|---|
| Melange 50/50 (tendance + achat permanent) | 47,950 $ | -2,050 $ | 🟡 Dans la zone normale |
| Tendance seule | 50,853 $ | +853 $ | 🟡 Dans la zone normale |

La zone bleue de chaque graphique montre ou tombaient 8 resultats sur 10 dans l'historique 2007-2026, au meme risque. Tant que la ligne reste dedans, le compte se comporte comme prevu. Des semaines negatives sont normales : il faut plusieurs mois pour juger.

## Melange 50/50 (tendance + achat permanent)

Demarre le 2026-09-25. Historique 2007-2026 au meme risque : Sharpe 0,78, environ +9 %/an en moyenne, pire baisse -19 %, 3 annees sur 4 positives.

**🟡 Dans la zone normale : se comporte comme sur les 20 ans d'historique.**

| Mesure | Valeur |
|---|---|
| Solde virtuel | **47,950 $** (depart 50 000 $) |
| Gain depuis le depart | -2,050 $ (-4.1%) |
| Baisse depuis le plus haut | -4.6% |
| Zone normale a ce stade (8 cas sur 10) | de -2,547 $ a +4,527 $ (moyenne +990 $) |
| Challenge Phidias 50K virtuel | perdu le 2026-12-09 |

![Gain du compte et zone normale](courbe_melange.svg)

| Contrat | Marche | Sens | Nombre |
|---|---|---|---|
| MET | Ether | Vente | 10 |
| M6E | Euro | Vente | 1 |
| M6A | Dollar australien | Vente | 1 |
| MCD | Dollar canadien | Achat | 1 |

<details><summary>10 derniers jours</summary>

| Date | Resultat du jour | Solde |
|---|---|---|
| 2026-12-11 | -45 $ | 47,950 $ |
| 2026-12-10 | +377 $ | 48,067 $ |
| 2026-12-09 | -360 $ | 47,689 $ |
| 2026-12-08 | +96 $ | 48,049 $ |
| 2026-12-07 | -190 $ | 47,954 $ |
| 2026-12-04 | -22 $ | 48,144 $ |
| 2026-12-03 | +36 $ | 48,231 $ |
| 2026-12-02 | +29 $ | 48,194 $ |
| 2026-12-01 | +21 $ | 48,165 $ |
| 2026-11-30 | +65 $ | 48,144 $ |

Journal complet : [journal_melange.csv](journal_melange.csv)

</details>

## Tendance seule

Demarre le 2026-09-25. Historique 2007-2026 au meme risque : Sharpe 0,56, environ +7 %/an en moyenne, pire baisse -23 %, 13 annees sur 20 positives.

**🟡 Dans la zone normale : se comporte comme sur les 20 ans d'historique.**

| Mesure | Valeur |
|---|---|
| Solde virtuel | **50,853 $** (depart 50 000 $) |
| Gain depuis le depart | +853 $ (+1.7%) |
| Baisse depuis le plus haut | -0.1% |
| Zone normale a ce stade (8 cas sur 10) | de -2,826 $ a +4,247 $ (moyenne +711 $) |
| Challenge Phidias 50K virtuel | perdu le 2026-10-22 |

![Gain du compte et zone normale](courbe.svg)

| Contrat | Marche | Sens | Nombre |
|---|---|---|---|
| MET | Ether | Vente | 15 |
| MSF | Franc suisse | Vente | 2 |
| 2YY | Taux 2 ans | Achat | 1 |
| M6E | Euro | Vente | 1 |
| M6A | Dollar australien | Vente | 1 |
| M6B | Livre sterling | Achat | 1 |
| MJY | Yen | Vente | 1 |
| MCD | Dollar canadien | Vente | 1 |
| MHG | Cuivre | Vente | 1 |
| MBT | Bitcoin | Vente | 1 |

<details><summary>10 derniers jours</summary>

| Date | Resultat du jour | Solde |
|---|---|---|
| 2026-12-11 | +3 $ | 50,853 $ |
| 2026-12-10 | +1,232 $ | 50,905 $ |
| 2026-12-09 | -998 $ | 49,673 $ |
| 2026-12-08 | +294 $ | 50,671 $ |
| 2026-12-07 | -283 $ | 50,377 $ |
| 2026-12-04 | -15 $ | 50,660 $ |
| 2026-12-03 | +140 $ | 50,701 $ |
| 2026-12-02 | -41 $ | 50,561 $ |
| 2026-12-01 | +225 $ | 50,602 $ |
| 2026-11-30 | +460 $ | 50,377 $ |

Journal complet : [journal.csv](journal.csv)

</details>

Contrats de taux (2YY, 10Y, 30Y) : le sens indique est celui de l'ordre sur le contrat, inverse de celui des obligations. Methode et resultats historiques : [../README.md](../README.md).
