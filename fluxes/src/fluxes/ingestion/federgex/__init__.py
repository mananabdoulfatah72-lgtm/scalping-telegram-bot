"""FederGEX Elite adapter: configuration-driven HTTP client, raw capture, schema discovery.

Status: CONNECTED, NOT YET NORMALISED. URL, path, authentication and rate limits come from the
user's FederGEX documentation; the first real probe (2026-12-03, SPX and SPY) returned 6/6 valid
snapshots, whose structure is inventoried in docs/02_contrats_de_donnees.md. The versioned
raw->canonical mapping is Phase 2 (see docs/07_blocages_et_dependances.md for open questions).
"""
