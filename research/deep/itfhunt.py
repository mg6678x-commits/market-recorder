from itf import *;from slices import hunt
# consistency and workload from each player's own ITF record so far (only earlier matches)
H=defaultdict(list);rows={}
for r in F.sort_values('c').itertuples():
  f,d=(r.a,r.b) if r.m>=.5 else (r.b,r.a);o=[]
  for p in(f,d):
    h=[z for z in H[p] if z[0]<r.c-6*3600];x=np.array([z[1]-z[2] for z in h[-20:]]);o+=[len(h),x.mean() if len(x)>3 else np.nan,x.std() if len(x)>5 else np.nan,sum(r.c-z[0]<3*86400 for z in h),sum(r.c-z[0]<14*86400 for z in h),(r.c-h[-1][0])/86400 if h else np.nan]
  rows[r.Index]=o;m=max(r.m,1-r.m);H[f].append((r.c,r.w,m));H[d].append((r.c,1-r.w,1-m))
K=['seen','beats_price','consistency','last3d','last14d','days_off'];N=pd.DataFrame.from_dict(rows,orient='index',columns=['fav_'+k for k in K]+['dog_'+k for k in K]);G=F.join(N)
for c in N:G[c]=pd.qcut(G[c],3,labels=False,duplicates='drop').map(lambda k:None if k!=k else 'third %d'%(k+1))
G['kind']=np.where(G['round'].str.contains('qual'),'qualifying','main');G['month']=G.day.dt.quarter.astype(str);G['weekday']=G.day.dt.dayofweek.astype(str)
R=hunt(G,['tour','level','round','kind','place','band','weekday']+list(N),(pd.Timestamp('2026-09-01'),pd.Timestamp('2026-11-01')),bets=('rf','rd'),name='ITF')
