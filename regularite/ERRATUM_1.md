# Erratum 1 — la sortie de la zone au VWAP (27 décembre 2026)

**Ce qui est écrit.** Le protocole (§5, famille F1) dit que la zone de bruit sort « au plus serré de la limite et du VWAP ».

**Ce qui est joué.** Quand le prix est entre la limite et le VWAP, la règle demande de sortir, puis la même décision rachète aussitôt, parce que le prix est encore au-dessus de la limite. La sortie au VWAP n'a donc aucun effet dans ce cas.
- Dans `familles.py` (ligne 91 puis 93), la position reste ouverte, sans frais en plus.
- Dans `existant/strategies.py` (lignes 74 à 80), le trade est fermé puis rouvert au même prix : un aller-retour de frais en plus.

**Ce que cela change.** Les résultats publiés de F1, de K1 à K5 (qui s'en servent) et de la zone existante mesurent la règle **jouée**, pas la règle écrite. Ils restent exacts pour la règle jouée. Rien ne dit si la règle écrite aurait fait mieux ou moins bien : ce n'est pas mesuré.

**Pourquoi le code n'est pas changé.** `familles.py` est gelé pour le test futur qui commence le 28 décembre 2026, et `existant/strategies.py` est la copie fidèle d'une stratégie qu'il ne faut pas modifier. Changer l'un ou l'autre créerait une nouvelle stratégie.

**Suite possible.** Mesurer la règle écrite (rentrer seulement si le prix dépasse aussi le VWAP) serait une expérience nouvelle. Elle demande une hypothèse écrite avant le calcul, un essai de plus au compteur, et elle ne peut pas s'appuyer sur 2011-2026 comme preuve indépendante. Elle n'est pas lancée.
