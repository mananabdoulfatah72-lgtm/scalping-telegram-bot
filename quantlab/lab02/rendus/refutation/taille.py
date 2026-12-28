# Signal seul (passe) : taille du choc des purges contre chocs ordinaires. Aucun prix d'apres H, aucun gain.
import json,sys,os
from concurrent.futures import ProcessPoolExecutor
import numpy as np,pandas as pd
R='./lab02'; sys.path.insert(0,R+'/essai'); sys.dont_write_bytecode=True
import lecture as L, signaux as S
P=json.load(open(R+'/essai/parametres.json')); D=R+'/donnees/brut'
def une(s):
    pos,_=L.positions(D,s); per=L.bougies(D,'perpetuel',s); M=S.mesures(S.horaire(pos,per),P); a,b=S.evenements(S.chocs(M,P),P)
    z=(M.r.abs()/M.s)
    return [(h,1,z[h]) for h in a]+[(h,0,z[h]) for h in b]
with ProcessPoolExecutor(4) as ex: E=pd.DataFrame([x for l in ex.map(une,P['univers']) for x in l],columns=['h','purge','z'])
E=E[(E.h>='2022-02-01')&(E.h<='2026-12-26 23:00')]
g=E.groupby(['purge','h']).z.mean()
for k in (0,1): 
    x=g[k]; print('purge' if k else 'ordinaire', len(x),'z moyen',round(x.mean(),2),'median',round(x.median(),2),'part z>4',round((x>4).mean(),3),'z^2 moyen',round((x**2).mean(),1))
