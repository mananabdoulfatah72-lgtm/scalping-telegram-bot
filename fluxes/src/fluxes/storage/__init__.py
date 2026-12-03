"""Storage: raw archive (exact bytes), audit chain, and the on-disk layout contract.

Raw, normalised and analytical data live in separate trees; each tree is split by data mode
so that LIVE, REPLAY, SIMULATED and SYNTHETIC_TEST records can never be mixed.
"""
