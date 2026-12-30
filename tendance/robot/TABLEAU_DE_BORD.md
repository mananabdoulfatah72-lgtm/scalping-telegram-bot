# Robot multi-marches : tableau de bord (argent virtuel)

Mis a jour le **2026-12-29**. Deux comptes virtuels de 50 000 $, risque vise 12 %/an (environ 6 000 $). Aucun argent reel n'est engage.

| Compte | Solde | Gain | Etat |
|---|---|---|---|
| Melange 50/50 (tendance + achat permanent) | 47,989 $ | -2,011 $ | 🟡 Dans la zone normale |
| Tendance seule | 51,181 $ | +1,181 $ | 🟡 Dans la zone normale |

La zone bleue de chaque graphique montre ou tombaient 8 resultats sur 10 dans l'historique 2007-2026, au meme risque. Tant que la ligne reste dedans, le compte se comporte comme prevu. Des semaines negatives sont normales : il faut plusieurs mois pour juger.

## Melange 50/50 (tendance + achat permanent)

Demarre le 2026-09-25. Historique 2007-2026 au meme risque : Sharpe 0,78, environ +9 %/an en moyenne, pire baisse -19 %, 3 annees sur 4 positives.

**🟡 Dans la zone normale : se comporte comme sur les 20 ans d'historique.**

| Mesure | Valeur |
|---|---|
| Solde virtuel | **47,989 $** (depart 50 000 $) |
| Gain depuis le depart | -2,011 $ (-4.0%) |
| Baisse depuis le plus haut | -4.5% |
| Zone normale a ce stade (8 cas sur 10) | de -2,707 $ a +5,150 $ (moyenne +1,221 $) |
| Challenge Phidias 50K virtuel | perdu le 2026-12-09 |

![Gain du compte et zone normale](courbe_melange.svg)

| Contrat | Marche | Sens | Nombre |
|---|---|---|---|
| MET | Ether | Achat | 9 |
| M6E | Euro | Vente | 1 |
| M6A | Dollar australien | Vente | 1 |
| MJY | Yen | Vente | 1 |
| MBT | Bitcoin | Vente | 1 |

<details><summary>10 derniers jours</summary>

| Date | Resultat du jour | Solde |
|---|---|---|
| 2026-12-29 | +75 $ | 47,989 $ |
| 2026-12-28 | +116 $ | 47,914 $ |
| 2026-12-24 | -53 $ | 47,797 $ |
| 2026-12-23 | +49 $ | 47,850 $ |
| 2026-12-22 | -264 $ | 47,801 $ |
| 2026-12-21 | -115 $ | 48,066 $ |
| 2026-12-18 | +75 $ | 48,181 $ |
| 2026-12-17 | -124 $ | 48,178 $ |
| 2026-12-16 | +168 $ | 48,302 $ |
| 2026-12-15 | +27 $ | 48,133 $ |

Journal complet : [journal_melange.csv](journal_melange.csv)

</details>

## Tendance seule

Demarre le 2026-09-25. Historique 2007-2026 au meme risque : Sharpe 0,56, environ +7 %/an en moyenne, pire baisse -23 %, 13 annees sur 20 positives.

**🟡 Dans la zone normale : se comporte comme sur les 20 ans d'historique.**

| Mesure | Valeur |
|---|---|
| Solde virtuel | **51,181 $** (depart 50 000 $) |
| Gain depuis le depart | +1,181 $ (+2.4%) |
| Baisse depuis le plus haut | -1.9% |
| Zone normale a ce stade (8 cas sur 10) | de -3,051 $ a +4,805 $ (moyenne +877 $) |
| Challenge Phidias 50K virtuel | perdu le 2026-10-22 |

![Gain du compte et zone normale](courbe.svg)

| Contrat | Marche | Sens | Nombre |
|---|---|---|---|
| MCD | Dollar canadien | Vente | 2 |
| MSF | Franc suisse | Vente | 2 |
| MBT | Bitcoin | Vente | 2 |
| 2YY | Taux 2 ans | Achat | 1 |
| M6E | Euro | Vente | 1 |
| M6A | Dollar australien | Vente | 1 |
| MJY | Yen | Vente | 1 |
| MHG | Cuivre | Vente | 1 |
| MET | Ether | Achat | 1 |

<details><summary>10 derniers jours</summary>

| Date | Resultat du jour | Solde |
|---|---|---|
| 2026-12-29 | +367 $ | 51,181 $ |
| 2026-12-28 | +323 $ | 50,814 $ |
| 2026-12-24 | -273 $ | 50,491 $ |
| 2026-12-23 | +86 $ | 50,763 $ |
| 2026-12-22 | -627 $ | 50,678 $ |
| 2026-12-21 | -412 $ | 51,304 $ |
| 2026-12-18 | +268 $ | 51,716 $ |
| 2026-12-17 | -637 $ | 51,510 $ |
| 2026-12-16 | +316 $ | 52,147 $ |
| 2026-12-15 | +108 $ | 51,831 $ |

Journal complet : [journal.csv](journal.csv)

</details>

Contrats de taux (2YY, 10Y, 30Y) : le sens indique est celui de l'ordre sur le contrat, inverse de celui des obligations. Methode et resultats historiques : [../README.md](../README.md).
