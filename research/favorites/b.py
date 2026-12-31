import pickle,re,numpy as np,pandas as pd,bisect
M=pickle.load(open('m.pkl','rb'));C=pickle.load(open('c.pkl','rb'));fee=lambda p:.0695*p*(1-p);R=[]
for m in M:
  c=C.get(m['t'])
  if not c:continue
  t=[x[0] for x in c];r=dict(s=m['s'],t=m['t'],e=m['e'],won=m['won'],c=m['c'],day=pd.Timestamp(m['c'],unit='s').normalize())
  l=re.search(r'\b([MW])(15|25|35|40|50|60|75|80|100)\b',m['rule']);r['lvl']=(l[1]+l[2]) if l else ('ATP Chall' if 'CHALL' in m['s'] and 'ATP' in m['s'] else 'WTA Chall' if 'CHALL' in m['s'] else 'Tour');k=re.search(r'(Round of \d+|Qualif\w*|Quarterfinals?|Semifinals?|Final\b)',m['rule']);r['rd']=k[1] if k else '?'
  for h in(3,4,6,8):
    i=bisect.bisect_right(t,m['c']-h*3600)-1
    r[f'b{h}'],r[f'a{h}']=(c[i][1],c[i][2]) if i>=0 else (np.nan,np.nan)
  R.append(r)
D=pd.DataFrame(R);D.to_pickle('d.pkl');print(D.groupby('s').e.nunique().to_dict(),D.day.min().date(),D.day.max().date())
def st(f,h,n):
  f=f.dropna(subset=[f'a{h}']);r=(f.won-f[f'a{h}']-fee(f[f'a{h}']))/f[f'a{h}']
  if len(f)<8:return
  by=[g.values for _,g in r.groupby(f.day)];rng=np.random.default_rng(1);bs=[np.concatenate([by[i] for i in rng.integers(0,len(by),len(by))]).mean() for _ in range(2000)]
  print(f'{n:44s} n {len(f):4d} price {f[f"a{h}"].mean():.3f} won {100*f.won.mean():.1f}% ROI {100*r.mean():+.1f}% (90% {100*np.quantile(bs,.05):+.1f} to {100*np.quantile(bs,.95):+.1f})')
fav=lambda h,lo=.75,hi=.90,sp=.06:D[(D[f'a{h}']>=lo)&(D[f'a{h}']<=hi)&(D[f'a{h}']-D[f'b{h}']<=sp)]
itf=lambda f:f[f.s.isin(['KXITFMATCH','KXITFWMATCH'])];rule=lambda f:itf(f)[~itf(f).lvl.isin(['M15','W15'])]
if __name__=='__main__':
  print('\nYOUR RULE: ITF favourites 75-90c, no M15/W15')
  for h in(3,4,6,8):st(rule(fav(h)),h,f'price {h}h before the match ended')
  f=fav(4);mid=D.day.min()+(D.day.max()-D.day.min())/2
  st(rule(f)[rule(f).day<mid],4,'  first half');st(rule(f)[rule(f).day>=mid],4,'  second half')
  print('\nby level (4h)');[st(g,4,l) for l,g in f.groupby('lvl')]
  print('\nby price, ITF no 15s');[st(rule(fav(4,a,b)),4,f'{a}-{b}') for a,b in((.5,.6),(.6,.7),(.7,.75),(.75,.8),(.8,.85),(.85,.9),(.9,.95),(.95,.98))]
  print('\nby price, everything');[st(fav(4,a,b),4,f'{a}-{b}') for a,b in((.05,.15),(.15,.25),(.25,.4),(.4,.5),(.5,.6),(.6,.7),(.7,.75),(.75,.8),(.8,.85),(.85,.9),(.9,.95),(.95,.98))]
  print('\nby round, your rule');[st(g,4,l) for l,g in rule(f).groupby('rd')]
