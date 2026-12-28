"""Sources des offres modelisees, relevees le 28 decembre 2026 par des recherches limitees aux sites officiels (extraits de pages d'aide, pages non ouvertes en entier)."""
T, L, F, M, B, X = "https://help.topstep.com/en/articles/", "https://support.lucidtrading.com/en/articles/", "https://help.tradeify.co/en/articles/", "https://help.myfundedfutures.com/en/articles/", "https://bulenox.com/", "https://phidiaspropfirm.com/"
SOURCES = {
    "Topstep": dict(niveau="officiel", date="pages d'environ le 19 au 23 décembre 2026", liens=[("prix", T + "14289835-topstep-pricing-and-payment-questions"), ("évaluation", T + "8284197-trading-combine-parameters"), ("compte financé", T + "8284215-express-funded-account-parameters"), ("retraits", T + "8284233-topstep-payout-policy")]),
    "Lucid Flex": dict(niveau="officiel (prix du 25K : site tiers)", date="pages de 2026, dates exactes non affichées", liens=[("prix", "https://lucidtrading.com/product-category/lucidflex/"), ("évaluation", L + "12945790-lucidflex-evaluation-account"), ("retraits", L + "12945796-lucidflex-payouts")]),
    "Lucid Pro": dict(niveau="officiel", date="pages de 2026, dates exactes non affichées", liens=[("prix", "https://lucidtrading.com/"), ("retraits", L + "12890092-lucidpro-payouts")]),
    "Tradeify Select": dict(niveau="officiel", date="plafonds en vigueur pour les comptes achetés depuis le 1er septembre 2026", liens=[("prix", F + "14369021-tradeify-pricing-reference"), ("retraits", F + "12853966-select-flex-and-select-daily-payout-policies"), ("activation", F + "10468246-are-there-activation-fees")]),
    "Tradeify Growth": dict(niveau="officiel", date="offre lancée fin 2026", liens=[("règles et prix", F + "19080820-growth-gauntlet-faq")]),
    "MFFU Rapid": dict(niveau="officiel (prix des tailles 25K, 100K et 150K : site tiers)", date="part de 90 % depuis le 12 janvier 2026", liens=[("règles", M + "13134709-rapid-plan-50k-a-comprehensive-look"), ("prix", "https://myfundedfutures.com/plans/rapid")]),
    "MFFU Rapid EOD": dict(niveau="officiel (prix : 157 à 275 $ selon la page)", date="page de 2026", liens=[("règles", M + "16158363-rapid-eod-50k-a-comprehensive-look")]),
    "MFFU Pro": dict(niveau="officiel (prix : site tiers)", date="offre refondue en 2026", liens=[("règles", M + "17573707-comprehensive-look-into-redesigned-pro-plan")]),
    "MFFU Signature": dict(niveau="officiel", date="options de partage ajoutées le 17 décembre 2026", liens=[("règles et prix", M + "18543937-signature-plans-a-comprehensive-guide")]),
    "Bulenox": dict(niveau="officiel (limite du jour, réserve et plafonds : sites tiers)", date="conditions mises à jour en octobre 2026", liens=[("prix", B + "accounts-pricing"), ("évaluation", B + "help-center/qualification"), ("retraits (tiers)", "https://www.quantvps.com/blog/bulenox-payout-rules")]),
    "Phidias": dict(niveau="officiel", date="prix avec code promotionnel, vu en octobre 2026", liens=[("règles", X + "rules")]),
}


def source(cle):
    """La cle la plus longue qui ouvre le nom de l'offre."""
    c = [k for k in SOURCES if cle.startswith(k)]; assert c, cle; return SOURCES[max(c, key=len)]


# firmes et offres non calculees : il manque un prix, une regle, ou le robot est interdit
AUTRES = [
    ("Apex Trader Funding", "Intraday ou fin de journée, 25K à 150K", "Interdit : chaque ordre doit être passé à la main", "219 $ (25K intraday), 21,90 $ avec un code ; autres prix non trouvés", "1 500 à 9 000 $ / 1 000 à 4 000 $", "Paiement unique, 30 jours, aucun nouvel essai à prix réduit. 6 retraits par compte, meilleur jour sous 50 %.", "https://dashboard.apextraderfunding.com/agreement/user-agreement", "officiel"),
    ("Take Profit Trader", "Intraday, Classic ou EOD, 25K, 50K, 150K", "Interdit à tous les stades", "110 à 499 $ par mois, activation 130 $", "1 500 à 9 000 $ / 1 000 à 4 500 $", "Réserve égale à la perte maximale, part de 80 %. Nouvelle grille depuis le 23 novembre 2026.", "https://takeprofittraderhelp.zendesk.com/hc/en-us/articles/34431153546397-TakeProfitTrader-Universal-Trading-Policies-UTP", "officiel"),
    ("Topstep", "Best Trading Combine, 5K à 50K, série limitée", "Autorisé", "à partir de 79 $ ; prix par taille non trouvé", "6 000 $ / 3 000 $ fixes (50K)", "Perte fixe, sans limite du jour ni règle du meilleur jour, retrait dès 125 $, part de 80 %. À surveiller.", "https://www.topstep.com/blog/best-trading-combine", "officiel"),
    ("FundedNext Futures", "Flex 50K", "Autorisé, stratégie personnelle", "non trouvé", "2 500 $ / 1 500 $ en fin de journée", "Part de 95 %, paiement unique, sans activation.", "https://fundednext.com/futures/flex", "officiel"),
    ("FundedNext Futures", "Bolt 50K", "Autorisé, stratégie personnelle", "99,99 $ une fois", "3 000 $ / 2 000 $", "Limite du jour 1 000 $ (pause), part de 80 %. Conditions de retrait non trouvées.", "https://fundednext.com/futures/bolt", "officiel"),
    ("Lucid Trading", "Daily, 25K à 150K", "Autorisé, haute fréquence interdite", "non trouvé", "1 250 à 9 000 $ / 1 000 à 4 500 $", "Retrait chaque jour dès 500 $, mais réserve obligatoire et perte suivie en séance. Annonces américaines interdites.", L + "15997244-luciddaily-funded-account", "officiel"),
    ("Lucid Trading", "Direct, 25K à 150K, sans évaluation", "Autorisé, haute fréquence interdite", "515 $ (50K, site tiers)", "aucun / 1 000 à 5 000 $", "Meilleur jour limité à 20 % par cycle.", L + "12890164-luciddirect-payout-objectives", "officiel"),
    ("MyFundedFutures", "Builder 50K", "Autorisé, haute fréquence interdite", "153 $ (site tiers)", "3 000 $ / 2 000 $", "Plafond de 2 000 $ par cycle, compte réel après le 5e retrait.", M + "14290805-builder-plan-50k-a-comprehensive-guide", "officiel"),
    ("Bulenox", "Momentum, 25K à 150K", "Autorisé si le robot est le vôtre", "94, 143, 248, 358 $", "1 500 à 9 000 $ / 1 000 à 4 500 $", "Sans activation, 30 jours. Conditions de retrait non trouvées.", B + "help-center/momentum", "officiel"),
    ("Bulenox", "Fast Track, sans évaluation", "Autorisé si le robot est le vôtre", "338 $ (25K) à 788 $ (150K)", "aucun / 1 000 à 5 500 $", "Meilleur jour 20 %, puis 25 %, puis 30 %.", B + "help-center/fast-track", "officiel"),
    ("Phidias", "Express to Live, perte fixe", "Règle non trouvée pour cette offre", "69,25 à 225 $ avec code", "1 500 à 4 500 $ / 500 à 1 000 $", "La perte fixe la plus complète trouvée, mais très petite.", X + "phidias-2-0", "officiel"),
    ("Phidias", "Premium, positions de nuit permises", "Robot automatique interdit", "144,60 $ avec code (50K)", "4 000 $ / 2 500 $", "La seule offre de cette liste qui permet clairement la nuit en 50K.", X + "rules", "officiel"),
    ("Elite Trader Funding", "Static, 10K à 50K", "Accord écrit nécessaire", "147, 277, 497 $ par mois", "4 000 $ / 2 000 $ fixes (50K)", "Perte fixe, mais abonnement mensuel élevé.", "https://elitetraderfunding.com/static/", "officiel"),
    ("BluSky", "Static Growth, 150K à 300K", "Règle actuelle non trouvée", "non trouvé", "non trouvé / 1 000 à 5 000 $ fixes", "Perte fixe très serrée pour la taille.", "https://help.blusky.pro/en/articles/12433986-static-growth-plan", "officiel"),
    ("Alpha Futures", "Toutes", "Interdit selon son propre comparatif", "non étudié", "non étudié", "Écartée.", "https://alpha-futures.com/resources/alpha-futures-vs-myfundedfutures-2026", "officiel"),
]
