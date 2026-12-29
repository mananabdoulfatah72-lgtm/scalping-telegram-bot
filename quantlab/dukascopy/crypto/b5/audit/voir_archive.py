import sys, os, collections; sys.path.insert(0, os.environ["P"]+"/crypto/b5/donnees"); import heures as H, re
for j in ("20170110","20180110","20180901","20180910","20190110","20200110","20200701","20200922","20200924","20210110"):
    for h in ("00","18"):
        c=collections.defaultdict(list)
        for k,q in H.liste(f"gefs.{j}/{h}/gep01"): c["racine "+re.sub(r"\d{2,3}(\.idx)?$",r"NN\1",k.split("/")[-1])].append(q)
        for k,q in H.liste(f"gefs.{j}/{h}/pgrb2a/gep01"): c["pgrb2a/ "+re.sub(r"\d{2,3}(\.idx)?$",r"NN\1",k.split("/")[-1])].append(q)
        for k,q in H.liste(f"gefs.{j}/{h}/atmos/pgrb2ap5/geavg"): c["atmos geavg "+re.sub(r"\d{3}(\.idx)?$",r"NNN\1",k.split("/")[-1])].append(q)
        print(j,h,{k:(len(v),min(v)[:16],max(v)[:16]) for k,v in c.items() if not k.endswith(".idx")})
