import json,re,collections,math,sys,os
os.environ.setdefault('P','.');sys.dont_write_bytecode=True
from statistics import NormalDist
N=NormalDist()
L='quantlab'
R=open(L+'/livrable/RAPPORT.md',encoding='utf-8').read().split('\n')
C=json.load(open(L+'/carte/carte.json'));E=[json.loads(x) for x in open(L+'/../alpha/inventaire_final.jsonl')]
F={(r['offre'],r['lecture'],r['avantage']):r for r in map(json.loads,open(L+'/roi/final.jsonl'))}
AN={(r['offre'],r['avantage']):r for r in json.load(open(L+'/roi/annees_types.json'))}
O=json.load(open(L+'/roi/offres.json'))['offres']
H=[json.loads(x) for x in open(L+'/hypotheses/hypotheses.jsonl')];PU=json.load(open(L+'/hypotheses/puissance.json'))
ncmp=0;bad=[]
def chk(label,rep,calc):
    global ncmp; ncmp+=1
    if str(rep)!=str(calc): bad.append((label,rep,calc))
def norm(s): return s.replace('\u202f','').replace('\xa0',' ').replace('−','-').replace('’',"'")
def num(s): return float(norm(s).replace(' ','').replace(',','.').replace('+','').replace('$','').replace('%',''))
def rows(start):
    i=next(k for k,l in enumerate(R) if l.startswith(start)); out=[]
    for l in R[i+2:]:
        if not l.startswith('|'): break
        out.append([c.strip() for c in l.strip('|').split('|')])
    return out
# ---- audit
ni=collections.Counter(c['etat'] for c in C);nx=collections.Counter(s for c in C for s in c['exp'])
sel=lambda **k:[c for c in C if all(c[a]==b for a,b in k.items())];X=lambda l:sum(len(c['exp']) for c in l)
chk('idees',177,len(C));chk('exp',453,len(E));chk('exp carte',453,sum(nx.values()))
chk('exp IA',387,X(sel(marche='IA')));chk('exp PR IA',206,X(sel(source='PR',marche='IA')));chk('idees PR IA',67,len(sel(source='PR',marche='IA')))
chk('rejetees',101,ni['invalidée']);chk('exp invalidees (statut)',271,nx['invalidée']);chk('incert',31,ni['incertaine']);chk('jamais',30,ni['jamais jugée']);chk('ref+outil',15,ni['référence']+ni['outil'])
print('experiences des 101 idees invalidees:',X(sel(etat='invalidée')))
cols=['IA','MU','CR','ME','DV','IX','TX','EN','AG']
src={'Prix passé du même marché':'PR','Heure ou date connue':'CA',"Prix d’autres marchés":'PA','Options, volatilité implicite':'OP','Flux d’ordres et carnet':'FL','Mélange de plusieurs sources':'MX','Flux forcé calculé (fonds, indices, Trésor)':'FF','Surprise d’une annonce':'EV','Positions, financement, liquidations':'PO','Physique : météo, stocks, récoltes':'PH','Texte et attention':'TX'}
tot=0
for r in rows('| Information |'):
    s=src[r[0]]
    for m,v in zip(cols,r[1:10]): chk(f'carte {s} {m}',int(v),len(sel(source=s,marche=m)))
    chk(f'carte total {s}',int(r[10]),len(sel(source=s)));tot+=int(r[10])
print('somme tableau carte',tot,'idees sans source',len(sel(source='--')))
import importlib.util,os
sys.path.insert(0,L+'/carte');from classement import FAMILLES
code={v.replace("'",'’'):k for k,v in FAMILLES.items()}
ETATS=("invalidée","incertaine","jamais jugée","référence","outil")
for r in rows('| Famille | Idées |'):
    l=sel(famille=code[r[0]]);chk('fam idees '+r[0],int(r[1]),len(l));chk('fam exp '+r[0],int(r[2]),X(l))
    c=collections.Counter(x['etat'] for x in l)
    s=', '.join(f"{c[e]} {'jamais jugée'+('s' if c[e]>1 else '') if e=='jamais jugée' else e+('s' if c[e]>1 else '')}" for e in ETATS if c[e]) or 'rien : seulement deux tests scellés, pas lancés'
    chk('fam etat '+r[0],r[3],s)
for k,v in (('A5',91),('A1',39),('A2',35),('C2',28),('A6',24),('A4',21)): chk('epuisee '+k,v,X(sel(famille=k)))
for i,l in enumerate(R):
    if l.startswith('| Famille | Pourquoi'):
        for r in R[i+2:]:
            if not r.startswith('|'):break
            r=[c.strip() for c in r.strip('|').split('|')];m=re.match(r'(\d+) idées?, (\d+) exp',r[3])
            if m and r[0] in code: l2=sel(famille=code[r[0]]);chk('deja idees '+r[0],int(m[1]),len(l2));chk('deja exp '+r[0],int(m[2]),X(l2))
            else: print('Deja fait hors famille:',r[0],'->',r[3])
print('36 familles lignes',sum(1 for l in R[145:215] if l.startswith('| ') and not l.startswith('| Famille |')))
# jamais jugees / documentation
G=[list(range(148,160)),[103,164,165,166,167,169,170,171,172,173,175,176],[98,168],[92,115,146,177]]
rs=rows('| Pourquoi | Nombre |')
for g,r in zip(G,rs): chk('jj '+r[0][:20],int(r[1]),len(g))
chk('jj ensemble',sorted(sum(G,[])),sorted(c['n'] for c in C if c['etat']=='jamais jugée'))
vide=lambda v:not v or str(v).lower().startswith('non disponible')
J=[d for d in E if d['statut'] in('invalidée','incertaine')];chk('verdicts',332,len(J))
for k,v in (('resultat_corrige',44),('periode',26),('donnees',21),('motif',10)): chk('vide '+k,v,sum(vide(d[k]) for d in J))
# ---- hypotheses
chk('nb fiches',12,len(H));hy={h['id']:h for h in H}
for r in rows('| Hypothèse | Sort |'):
    h=hy[r[0][:6]]
    chk('chance '+h['id'],r[2],'sans objet' if h['vague']=='observation' else f"{h['chance_selon_statisticien_pct']} %")
    chk('raison '+h['id'],norm(r[3]),norm(h['raison_decision']))
for h in H:
    i=next(k for k,l in enumerate(R) if l.startswith(f"<details><summary>{h['id']}."))
    d={}
    for l in R[i+1:]:
        if l.startswith('</details>'):break
        if l.startswith('| '): c=[x.strip() for x in l.strip('|').split('|')];d[c[0]]=c[1]
    for t,k in (('Observations','observations'),('Règle envisagée','regle_envisagee'),('Pour','preuve'),('Données','donnees'),('Arrêt','arret'),('Pour continuer','suite')):
        chk(f'fiche {h["id"]} {k}',norm(d[t]).rstrip('.'),norm(h[k]).rstrip('.'))
# ---- offres
chk('offres calculees',38,len({k[0] for k in F if 'données et logiciel' not in k[0]}));chk('cas',532,len(F))
sys.path.insert(0,L+'/livrable');from sources import AUTRES,SOURCES
chk('non calculees',15,len(AUTRES))
base={k:v for k,v in O.items() if 'données et logiciel' not in k}
print('offres.json',len(O),'sans variante',len(base),'firmes calc',sorted({o['firme'] for o in base.values()}))
print('firmes total',len({o['firme'] for o in base.values()}|{a[0] for a in AUTRES}),sorted({o['firme'] for o in base.values()}|{a[0] for a in AUTRES}))
names=list(dict.fromkeys(k[0] for k in F));print('noms F',len(names))
NOMS=[n for n in names if 'données et logiciel' not in n]
print('inconnus 38',sum(len(O[n]['inconnus']) for n in NOMS),'inconnus uniques',collections.Counter(x for n in NOMS for x in O[n]['inconnus']))
# rules
INF=1e11
d0=lambda x:(f"{x:,.2f}" if abs(x-round(x))>1e-9 else f"{x:,.0f}").replace(',',' ').replace('.',',')+' $'
def perte(v,t,a): return f"{d0(v)}, "+{0:'fixe',1:'suivie le soir',2:'suivie en séance'}[t]+('' if t==0 or a>=INF else ', figée au solde de départ' if a==0 else f', figée à +{d0(a)}')
def vu(o,c,t): return 'non trouvé' if c in O[o]['inconnus'] else t
pl=lambda n:f"{n} jour{'s' if n>1 else ''}"
for r in rows('| Offre | Prix, puis'):
    o=r[0];g=O[o]['regles'];r=[norm(x) for x in r]
    e=[d0(g['prix'])+(' par mois' if g['mensuel'] else '')+(f", puis {d0(g['prix_suivant'])}" if g['prix_suivant']!=g['prix'] else ''),d0(g['objectif']),perte(g['perte'],g['type_perte'],g['arret']),
      vu(o,'limite_jour','aucune' if g['limite_jour']>=INF else f"{d0(g['limite_jour'])} ({'échec' if g['limite_jour_echec'] else 'pause'})"),
      vu(o,'meilleur_jour','aucune limite' if g['meilleur_jour']>=INF else f"{g['meilleur_jour']*100:.0f} % du gain au plus"),
      vu(o,'jours_min',pl(g['jours_min']) if g['jours_min'] else 'aucun minimum')+('' if g['delai']>=INF else ', 30 jours pour réussir'),d0(g['activation']) if g['activation'] else 'aucune']
    for k,(a,b) in enumerate(zip(r[1:],e)): chk(f'eval {o} col{k+1}',a,norm(b))
for r in rows('| Offre | Perte maximale | Réserve'):
    o=r[0];g=O[o]['regles'];r=[norm(x) for x in r]
    cond=[x for x in ((f"{g['f_jours']} jours"+(f" gagnants d'au moins {d0(g['f_gain_jour'])}" if g['f_gain_jour'] else ' de trading')) if g['f_jours'] else '',f"meilleur jour sous {g['f_meilleur_jour']*100:.0f} %" if g['f_meilleur_jour']<INF else '',f"au moins {d0(g['f_seuil'])} de gain" if g['f_seuil'] else '',f"{d0(g['f_gain_cycle'])} de gain par cycle" if g['f_gain_cycle']>0 else '') if x]
    m=d0(g['f_retrait_min']) if g['f_retrait_min'] else '';p='' if g['f_plafond_1']>=INF else d0(g['f_plafond_1'])
    mt=f'de {m} à {p}' if m and p else f'au moins {m}, plafond non trouvé' if m else f'au plus {p}, minimum non trouvé' if p else 'minimum et plafond non trouvés'
    if g['f_part_retirable']<1: mt+=f", au plus {g['f_part_retirable']*100:.0f} % du gain"
    e=[perte(g['f_perte'],g['f_type'],g['f_arret']),d0(g['f_tampon']) if g['f_tampon'] else 'aucune',', '.join(cond) or 'aucune trouvée',mt,vu(o,'f_nombre_max','sans limite' if g['f_nombre_max']>=INF else f"{g['f_nombre_max']:.0f}, puis compte réel ou fin"),f"{g['part']*100:.0f} %",O[o]['robot'].replace('non : ','')]
    for k,(a,b) in enumerate(zip(r[1:],e)): chk(f'paye {o} col{k+1}',a,norm(b))
ra=rows('| Firme | Offre |')
for r,a in zip(ra,AUTRES):
    for x,y in zip([r[0],r[2],r[3],r[4],r[5]],[a[0],a[2],a[3],a[4],a[5]]): chk('autres '+a[0]+' '+a[1][:15],x,y)
# ---- economie
def usd(x,s=True): v=round(x);return ('-' if v<0 else '+' if s and v>0 else '')+f"{abs(v):,}".replace(',',' ')+' $'
def pct(x): return f"{round(100*x)} %"
def seuil(o):
    g=[(a,F[o,'severe',a]['net']) for a in (0.0,.5,1,1.5,2,3)]
    if g[0][1]>=0: return 'deja positif a 0'
    for (a,x),(b,y) in zip(g,g[1:]):
        if x<0<=y: z=a-x*(b-a)/(y-x); return 'proche de 0' if z<.05 else f'{z:.1f}'.replace('.',',')
    return 'plus de 3'
rs=rows('| Offre | Coût moyen')
for r in rs:
    o=r[0];a,b=F[o,'lues',1.0],F[o,'severe',1.0]
    e=[usd(a['cout'],False),usd(F[o,'lues','hasard']['net']),usd(F[o,'severe','hasard']['net']),usd(a['net']),usd(b['net']),f"{pct(a['roi'])} ; {pct(b['roi'])}",seuil(o)]
    for k,(x,y) in enumerate(zip(r[1:],e)): chk(f'eco {o} col{k+1}',norm(x).replace(' ',''),y.replace(' ',''))
chk('ordre eco',[r[0] for r in rs],sorted([r[0] for r in rs],key=lambda o:-F[o,'severe',1.0]['net']))
chk('min fav S1',-339,round(min(F[o,'lues',1.0]['net'] for o in NOMS)));chk('max fav S1',3018,round(max(F[o,'lues',1.0]['net'] for o in NOMS)))
chk('prudent hasard tous perdants',0,sum(F[o,'severe',a]['net']>=0 for o in NOMS for a in('hasard',)))
chk('severe .5 positives',['Lucid Flex 25K','Lucid Flex 50K'],sorted(o for o in NOMS if F[o,'severe',.5]['net']>0))
chk('LF25 sev .5',190,round(F['Lucid Flex 25K','severe',.5]['net']));chk('LF50 sev .5',176,round(F['Lucid Flex 50K','severe',.5]['net']))
for k,v in ((('Bulenox option 2 50K','lues'),1065),(('Lucid Flex 50K','lues'),2318),(('Bulenox option 2 50K','severe'),-513),(('Lucid Flex 50K','severe'),511),(('Bulenox option 2 50K avec données et logiciel','lues'),56)): chk('phrase '+str(k),v,round(F[k+(1.0,)]['net']))
for r in rows('| Offre | Avantage |'):
    o=r[0];a=AN[o,'hasard' if 'hasard' in r[1] else 1.0]
    for c,k in zip(r[2:],('aucun_challenge','sans_retrait','un_retrait','plusieurs')): chk(f'annee {o} {r[1]} {k}',norm(c).replace(' ',''),f"{pct(a[k])}({usd(a['net_'+k])})".replace(' ',''))
for r in rows('| Avantage réel |'):
    a='hasard' if 'hasard' in r[0] else float(r[0].split()[1].replace(',','.'));l,s=F['Lucid Flex 50K','lues',a],F['Lucid Flex 50K','severe',a]
    for c,y in zip(r[1:],[usd(l['net']),usd(s['net']),pct(l['un_retrait']),pct(l['annee_gagnante']),usd(l['net_p10'])]): chk(f'LF50 {a}',norm(c).replace(' ',''),y.replace(' ',''))
# ---- priorites / criteres
r=rows('| Essai numéro')[0]
for k in range(1,13):
    s=max(2.5,N.inv_cdf(1-.05/(k*(k+1))));chk(f'seuil {k}',r[k],f'{s:.2f}'.replace('.',','))
for row in rows('| Chance de départ'):
    p=num(row[0])/100
    for c,t in zip(row[1:],(2,2.5,3,3.7)):
        v=p*.5/(p*.5+(1-p)*(1-N.cdf(t)))
        rep=norm(c)
        chk(f'vrai {row[0]} t{t} (exact {100*v:.3f} %)',rep,'plus de 99 %' if v>0.99 else pct(v))
for s,v in ((1,15),(0.5,59)): chk(f'annees sharpe {s}',v,round(((3+.8416)/s)**2))
print('annees si seuil 2.5:',[round(((2.5+.8416)/s)**2,1) for s in (1,.5)])
print('453 essais à t2 :',453*(1-N.cdf(2)))
P={(l['id'],l['mesure'][:6]):l for l in PU['lignes']}
p1=next(l for l in PU['lignes'] if l['id']=='LAB-01');p5=next(l for l in PU['lignes'] if l['id']=='LAB-05');p2=next(l for l in PU['lignes'] if l['id']=='LAB-02')
for lab,v,c in (('p1 pub',98,p1['publie']['chance_de_passer']*100),('p1 moit',27,p1['moitie']['chance_de_passer']*100),('p5 pub',99,p5['publie']['chance_de_passer']*100),('p5 moit',44,p5['moitie']['chance_de_passer']*100),('p2 pb',38,p2['plus_petit_effet_brut_visible_pb']),('p2 n',300,p2['observations']),('p5 corr',22,p5['correlation_utile']*1000),('p5 n ~29000',29000,round(p5['observations'],-3))): chk(lab,v,round(c))
print('pile/face 55% n=160:',sum(math.comb(160,k) for k in range(89,161))/2**160, sum(math.comb(160,k) for k in range(88,161))/2**160)
print('10 x 0.4 ->',.4*10**.5)
chk('sum crit eco',0,0);ncmp-=1

# ---- ecarts de fond
chk('offres distinctes (hors variante donnees et logiciel)',38,len(NOMS))
chk('regles introuvables, offres distinctes',226,sum(len(O[n]['inconnus']) for n in NOMS))
fus=lambda x:'f_plafond' if x.startswith('f_plafond') else x
print('regles introuvables, plafonds comptes une fois:',sum(len(set(map(fus,O[n]['inconnus']))) for n in NOMS))
chk('experiences des idees rejetees',271,X(sel(etat='invalidée')))
chk('MBT couts : frais gaz micro (fiche LAB-01)',13,round(json.load(open(L+'/couts/bruit_panier.json'))['marches']['NG']['cout_pb']))
chk('argent micro par seance',940,round(json.load(open(L+'/couts/bruit_panier.json'))['marches']['SI']['bruit_dollars'],-1))
print('\nCOMPARAISONS',ncmp,'ECARTS',len(bad))
for b in bad: print(b)
