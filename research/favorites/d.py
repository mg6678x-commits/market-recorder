from b import *
print('----');f=rule(fav(4))
st(f[f.day<'2026-12-19'],4,'BEFORE Dec 19 (rule not chosen yet)');st(f[f.day>='2026-12-19'],4,'Dec 19 on');f3=rule(fav(3));st(f3[f3.day<'2026-12-19'],3,'before Dec 19, 3h price');g=fav(4);g=itf(g);st(g[g.lvl.isin(['M15','W15'])&(g.day<'2026-12-19')],4,'M15/W15 before Dec 19');a=D[D.s=='KXATPCHALLENGERMATCH'];
n=f.groupby('day').size();print('bets per day',n.mean().round(1))
# resting order at the best bid 8h->4h before the end: filled only if someone traded below our price
r=[];CC=C
for x in rule(D[(D.a8>=.75)&(D.a8<=.92)&(D.a8-D.b8<=.06)]).itertuples():
  c=CC[x.t];lo=min((q[5] for q in c if x.c-8*3600<q[0]<=x.c-4*3600 and q[5]),default=9);p=x.b8
  if .74<=p<=.90:r.append((x.day,p,lo<=p-.01,(x.won-p)/p,(x.won-x.a8-fee(x.a8))/x.a8))
r=pd.DataFrame(r,columns=['d','p','fill','roi','taker']);z=r[r.fill];print('resting at the bid: orders',len(r),'filled',len(z),'ROI on filled %+.1f%% (se %.1f)'%(100*z.roi.mean(),100*z.roi.std()/len(z)**.5),'| paying the ask on the same matches %+.1f%%, on the ones that never filled %+.1f%%'%(100*r.taker.mean(),100*r[~r.fill].taker.mean()))
