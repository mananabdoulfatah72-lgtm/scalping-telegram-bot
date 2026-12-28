import numpy as np
r=np.random.default_rng(1); N=400000
# suivi : sommes de gains normalises, 2 lectures
a=r.standard_normal(N); b=r.standard_normal(N)
for t250 in [0,1,2,2.5,3]:
  mu=t250/2**.5; z1=a+mu; z2=(a+b)/2**.5+t250
  s1=z1>=2.373; ab=(~s1)&(z1<0); s=s1|((~s1)&(~ab)&(z2>=1.678)); s0=s1|((~s1)&(z2>=1.678))
  print(f't attendu a 250={t250}: solide {s.mean():.2%} (sans abandon {s0.mean():.2%}) abandon {ab.mean():.1%}')
# t petit echantillon, queues epaisses, t prudent
def tp(x,L=5):
  n=x.shape[1]; e=x-x.mean(1,keepdims=True); v=(e*e).sum(1); w=v.copy()
  for k in range(1,L+1): w+=2*(1-k/6)*(e[:,k:]*e[:,:-k]).sum(1)
  A=x.mean(1)/np.sqrt(v/(n-1)/n); B=x.mean(1)/(np.sqrt(w)/n); return np.where(abs(A)<abs(B),A,B)
M=100000; x=r.standard_t(4,(M,250)); z1=tp(x[:,:125]); z2=tp(x); s1=z1>=2.37
print('suivi nul, queues t4, t prudent :',(s1|((~s1)&(x[:,:125].mean(1)>=0)&(z2>=1.68))).mean())
# conditions de solidite sachant la voie 1 (jouet : ecart-type 0.6, queues t5, 453 seances)
n=453; yr=[(0,89),(89,293),(293,453)]; M=40000
for Et in [1.25,2.5,3.5]:
  x=r.standard_t(5,(M,n))*.6*(3/5)**.5+Et*.6/n**.5
  v1=tp(x)>=2.5; an=np.all([x[:,i:j].mean(1)>0 for i,j in yr],0); s5=np.sort(x,1)[:,:-5].mean(1)>0
  print(f't attendu {Et}: voie1 {v1.mean():.1%}; sachant voie1 : annees {an[v1].mean():.1%}, sans5 {s5[v1].mean():.1%}; sans condition voie1 : annees {an.mean():.1%}, sans5 {s5.mean():.1%}')
