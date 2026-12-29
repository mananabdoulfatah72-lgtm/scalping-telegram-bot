"""Fait tourner le controle des cours sur un marche invente, pour verifier qu'il ne casse pas."""
import os, sys, runpy, numpy as np, monde as K, cours as C
rng = np.random.default_rng(1); c = K.cours(rng); C.lire = lambda *a: c; sys.argv = ["cours_nuit.py"]; runpy.run_path(os.environ["P"] + "/crypto/b5/audit/cours_nuit.py")
