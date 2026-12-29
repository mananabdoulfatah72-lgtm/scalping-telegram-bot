import os,sys,glob,json,numpy as np,pandas as pd
B=os.environ["P"]+"/crypto/b5/"; sys.path.insert(0,B+"essai"); import meteo as W
H=pd.concat([pd.read_csv(f,parse_dates=["passe"]) for f in sorted(glob.glob(B+"donnees/heures_*.csv.gz"))])
for c in ("premier","dernier"): H[c]=pd.to_datetime(H[c],utc=True).dt.tz_localize(None)
H["passe"]=pd.to_datetime(H.passe,utc=True).dt.tz_localize(None) if H.passe.dt.tz is not None else H.passe
H=H[(H.passe>="2018-09-01")&(H.passe<"2022-01-01")&(H.k<=12)]; H["lag"]=(H.dernier-H.passe).dt.total_seconds()/60
p=H.pivot(index="passe",columns="k",values="lag")
for n in (12,9):
    m=p.loc[:,1:n].max(axis=1); e=m-p[n]; ok=p[n]<=540
    print("jour",n,"passes",len(p),"fichier anterieur plus tardif que jour n :",int(((e>0)&ok).sum()),"de >5min",int(((e>5)&ok).sum()),"de >60min",int(((e>60)&ok).sum()),"| lag<=195:",int((p[n]<=195).sum()),"min",p[n].min().round())
    era=p.index< "2020-09-23"; print("  part >prudent avant v12",round((p[n][era]>(360 if n==12 else 350)).mean(),4)," apres",round((p[n][~era]>(360 if n==12 else 350)).mean(),4), "absents >540",int((p[n]>540).sum()))
    for h in (0,6,12,18): x=p[n][p.index.hour==h]; print("   passe",h,"med",round(x.median()),"q01",round(x.quantile(.01)),"q99",round(x.quantile(.99)), "part>360(avant v12)",round((x[x.index<"2020-09-23"]>360).mean(),4))
F=sorted(glob.glob(B+"donnees/meteo/*.npz")); Z=[np.load(f) for f in F]; j=pd.DatetimeIndex(np.concatenate([z["jours"] for z in Z])); Hs=np.stack([np.concatenate([z["heures"] for z in Z]),np.concatenate([z["heures9"] for z in Z])],-1); T=np.concatenate([z["moyenne"] for z in Z])
P=json.load(open(B+"essai/parametres.json"))["demande"]; h=W.mise_en_ligne(j,Hs,P); w=np.ones(50)
S=W.signaux(j,T.astype(float),Hs,pd.read_csv(os.environ["P"]+"/crypto/b3/donnees/villes.csv").millions.to_numpy(float),P)
for nom,(a,b,_) in W.SIGNAUX.items():
    x=S[nom]; z=x["z"]; line=[nom,"n z",int(np.isfinite(z).sum()),"|z|>=1",int((np.abs(z)>=1).sum()),"sd r lundi/autres",round(np.nanstd(x["revision"][j.dayofweek==0]),2),round(np.nanstd(x["revision"][j.dayofweek!=0]),2)]
    if b-a>1:
        inter=h[:,a+1:b,0]; late=((inter>x["connu"][:,None])|np.isnan(inter)).any(1)&np.isfinite(x["connu"]); line+=["passe interm. pas lisible avant",int(late.sum())]
    print(*line)

print("--- anticipation : fichiers des jours 1..n mis en ligne apres l'heure retenue")
mx={n:p.loc[:,1:n].max(axis=1) for n in (12,9)}
late={}
for n,ix in ((12,0),(9,1)):
    M=np.full((len(j),4),np.nan)
    for r,e in enumerate((-12,-6,0,6)):
        q=j+pd.Timedelta(hours=e); v=mx[n].reindex(q).to_numpy(); M[:,r]=q.to_numpy().astype("datetime64[m]").astype(np.int64)+v
    late[n]=M
for nom,(a,b,lus) in W.SIGNAUX.items():
    x=S[nom]; c=x["connu"]; e0=5*np.ceil((c+5)/5); vrai=np.fmax(late[12][:,a], late[12 if lus==12 else 9][:,b])
    for q in range(a+1,b): vrai=np.fmax(vrai,late[12][:,q])
    bad=np.isfinite(c)&(vrai>e0)&(j<="2021-12-31"); s1=bad&(np.abs(x["z"])>=1)
    print(nom,"seances",int(bad.sum()),"dont |z|>=1",int(s1.sum()),"retard >60 min",int((s1&(vrai-e0>60)).sum()), "ex",[str(d.date()) for d in j[s1][:4]])
d=(mx[12]-p[12]); print(p[(d>60)&(p[12]<=540)][[1,6,12]].assign(max=mx[12]).head(8).round().to_string()); print(pd.Series(p[(d>60)&(p[12]<=540)].index.date).astype(str).str[:7].value_counts().sort_index().to_dict())
