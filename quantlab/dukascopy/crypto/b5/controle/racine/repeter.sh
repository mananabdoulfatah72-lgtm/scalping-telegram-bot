. $P/alpha/env.sh; export OMP_NUM_THREADS=1; R=$P/crypto/b5/controle/racine; export P=$R COFFRE_B5=$R/coffre; cd $R
$PY -W ignore -c "import sys; sys.path.insert(0,'$R/crypto/b5/essai'); import coffre; coffre.sceller('repetition sur cours inventes')" && echo "sceau pose"
$PY -W ignore crypto/b5/essai/lancer.py decouverte 2>&1 | tail -3 | cut -c1-600
echo "--- deuxieme lancement (doit etre refuse)"; $PY -W ignore crypto/b5/essai/lancer.py decouverte 2>&1 | tail -1
echo "--- validation sans concordance (doit etre refusee)"; $PY -W ignore crypto/b5/essai/lancer.py validation 2>&1 | tail -1
echo " " >> crypto/PROTOCOLE_BATTERIE_5.md; rm -f coffre/decouverte.json; echo "--- protocole modifie (doit etre refuse)"; $PY -W ignore crypto/b5/essai/lancer.py decouverte 2>&1 | tail -1
