# prix 100 % inventes, heures inventees ; aucun acces au dossier donnees
import sys,json,tempfile,os
E='./lab01/essai'; sys.path.insert(0,E)
import numpy as np,pandas as pd, calendrier as K, donnees as D, inventes as F, regle as R, mesures as M
P=json.load(open(E+'/parametres.json')); V=P['paniers']['validation']['marches']
ouv=K.jours_ouvres('2024-05-30','2026-10-21')
t=pd.DatetimeIndex([j+pd.Timedelta(hours=h-24 if h>=18 else h) for j in ouv for h in list(range(18,24))+list(range(0,17))])
# 1) le defaut plante par inventes.py est-il hors de la fenetre calendaire ?
for m in V: assert set(K.fenetre(m,'2024-05-30','2026-10-21',3,0))<=set(K.fenetre(m,'2024-05-30','2026-10-21',3,1))
print('defaut plante : 100 % dans la fenetre deja exclue')
for k,dans in [(0,False),(0.5,False),(0.9,False),(1.2,False),(2,False),(4,False)]:
  res=[]; det=[]
  for g in range(8):
    rng=np.random.default_rng(g); Q=F.marches({m:t for m in V},0.,rng,60)
    with tempfile.TemporaryDirectory() as tmp:
      for m in V:
        d=Q[m].copy(); amp=np.median(np.log(d.h/d.l)); j=(d.index+pd.Timedelta(hours=6)).normalize()
        # seances hors fenetre : 2 a 6 jours ouvres apres le pivot ; bloc fin de nuit -> milieu de journee sur l'autre echeance
        cible=set(K.fenetre(m,'2024-05-30','2026-10-21',-2,6)); w=np.zeros(len(d),bool)
        for x in cible:
          i=np.flatnonzero(j==x)
          if len(i): a=rng.integers(8,16); w[i[a:a+rng.integers(4,9)]]=True   # indices 13=7h, 15=9h
        d.loc[w,list('ohlc')]*=np.exp(k*amp); F.ecrire(d,t,f'{tmp}/heure/{m}.csv.gz',v=1)
      T={m:D.futures(tmp,m,P) for m in V}
    X=R.preparer(T,V,R.frais_futures(P,1.),P); W=R.positions(X['z'],2,4); _,b,f=R.gains(W,X,True)
    res.append(float(M.t_prudent(b,P))); det.append(np.mean([T[m].attrs['comptes']['melange_detecte'] for m in V]))
  print(f'ecart={k} amplitude : t brut RETOUR moyen {np.mean(res):+.2f} (8 jeux) ; seances exclues pour melange {np.mean(det):.0f}',flush=True)
