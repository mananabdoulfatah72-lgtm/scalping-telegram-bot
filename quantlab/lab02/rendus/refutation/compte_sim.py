# Critere 4 du contrat sur trades INVENTES (bruit 1,45, t5, chemin brownien, mouvement habituel tire autour de 100 pb). Aucun vrai prix.
import json,sys,time
import numpy as np,pandas as pd
R='./lab02'; sys.path.insert(0,R+'/essai'); sys.dont_write_bytecode=True
import compte as C, calendrier as K
P=json.load(open(R+'/essai/parametres.json')); B=P['periodes']['bitcoin']; J=K.seances_pleines(*B); rng=np.random.default_rng(11); t0=time.time()
offs=P['compte']['offres_sans_limite']
for g in (.2,.27,.35):
    res=[]; i=0
    while i<60 and time.time()-t0<(([.2,.27,.35].index(g)+1)*17):
        i+=1; se=np.sort(rng.choice(len(J),377,replace=False)); s=.01*np.exp(.4*rng.standard_normal(377)-.0)
        h=pd.DatetimeIndex(J[se]); T=pd.DataFrame(dict(h=h,s=s,seance=h))
        inc=rng.standard_normal((377,48)); inc*=(rng.standard_t(5,377)/np.sqrt(5/3)/np.abs(rng.standard_normal(377)).mean()*0+np.sqrt(3/rng.chisquare(5,377)))[:,None]
        c=np.cumsum(inc*1.45/np.sqrt(48)+g/48,axis=1); y=c[:,-1]
        W=dict(variation=np.exp(y*s)-1,pire_achat=np.exp(np.minimum(c.min(1),0)*s)-1,pire_vente=np.minimum(1-np.exp(np.maximum(c.max(1),0)*s),0))
        net=y-C.frais_pb(P)/(s*1e4); tn=net.mean()/net.std(ddof=1)*np.sqrt(377)
        o123=tn>=2 and net[:229].mean()>0 and net[229:].mean()>0 and (y-15/8500/s).mean()>0
        G,Bas=C.seances_dollars(T,W,B,300.,P,np.ones(377))
        roi={o:C.bilan(o,G,Bas,400,5,P)['roi'] for o in offs}
        pos=any(v>0 for v in roi.values())
        res.append((o123,pos,o123 and pos,net.mean()>.137, o123 and net.mean()>.137))
    a=np.array(res).mean(0); print(g,'n',i,'cond1-3 %.2f | ROI>0 %.2f | 1-3+ROI>0 %.2f | proxy %.2f | 1-3+proxy %.2f'%tuple(a))
