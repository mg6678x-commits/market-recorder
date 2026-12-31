"""Rule A exactly as the live bot trades it, on every coin we recorded on Polymarket US."""
import glob,numpy as np,pandas as pd
P='/home/claude/btc-recorder/data/'
A=[]
for f in sorted(glob.glob(P+'alts/*.csv.gz')):
  d=pd.read_csv(f)
  if 'minutes' not in d:d['minutes']=5
  A.append(d)
A=pd.concat(A);B=[]
for f in sorted(glob.glob(P+'*.csv.gz')):
  d=pd.read_csv(f)
  if 'seconds_left' not in d.columns:continue
  d=d.rename(columns={'btc':'price','btc_time':'price_time'});d['coin']='btc';B.append(d)
B=pd.concat(B);print('btc files cols',list(B.columns),pd.to_datetime(B.time.min(),unit='s'),pd.to_datetime(B.time.max(),unit='s'));print('alts',pd.to_datetime(A.time.min(),unit='s'),pd.to_datetime(A.time.max(),unit='s'))
c=['time','coin','minutes','slug','seconds_left','bid','ask','price','price_time','price_to_beat']
D=pd.concat([A[c],B[c]]);
for k in c:
  if k not in('coin','slug'):D[k]=pd.to_numeric(D[k],errors='coerce')
D=D.sort_values(['slug','time']);FEE=lambda p:.0695*p*(1-p);R=[]
def trade(g,left,lo=.85,hi=.95,stop=.30):
  t=g.seconds_left.values;b=np.nan_to_num(g.bid.values,nan=0);a=np.nan_to_num(g.ask.values,nan=1);pr=g.price.values;tb=g.price_to_beat.values
  i=np.where((t<=left)&(t>left-8)&(b<a)&((b>0)|(a<1)))[0]
  if not len(i):return None
  i=i[0];gap=pr[i]-tb[i]
  if np.isnan(gap):return None
  for s in(1,-1):
    ask=a[i] if s==1 else 1-b[i]
    if lo<=round(ask,4)<hi and gap*s>=0:break
  else:return None
  j=np.where(t<=t[i]-2)[0]
  if not len(j):return None
  j=j[0];ask2=a[j] if s==1 else 1-b[j]
  real=ask2<=ask+.0101 and ask2<1
  # winner: last price vs target, only when the recording reaches the end
  if t[-1]>8:return None
  won=int((pr[-1]-tb[-1])*s>=0) if pr[-1]!=tb[-1] else int(s==1)
  q=(b[-1] if s==1 else 1-a[-1]);q2=(a[-1] if s==1 else 1-b[-1])
  if q>=.9:won=1
  elif q2<=.1:won=0
  def res(px,k0):
    sb=b[k0+1:] if s==1 else 1-a[k0+1:]
    ok=(b[k0+1:]>0)|(a[k0+1:]<1);h=np.where((sb<=stop)&(sb>0)&ok)[0]
    if len(h):x=sb[h[0]];return (x-px-FEE(px)-FEE(x))/px,1
    return (won-px-FEE(px))/px,0
  r,st=res(ask,i);r2,_=res(ask2,j) if real else (np.nan,0)
  return dict(ask=ask,won=won,stop=st,roi=r,real=r2,time=g.time.values[i])
for (coin,m,slug),g in D.groupby(['coin','minutes','slug'],sort=False):
  for left in {5:(240,180),15:(720,240),60:(2880,240)}.get(int(m),()):
    x=trade(g,left)
    if x:R.append(dict(coin=coin,min=int(m),left=left//60,**x))
R=pd.DataFrame(R);R['day']=(pd.to_datetime(R.time,unit='s')-pd.Timedelta(hours=5)).dt.date;R.to_pickle('R.pkl')
def row(k,g):
  z=g.real.dropna();h=np.sort(z.index);
  b=[z.sample(len(z),replace=True,random_state=i).mean() for i in range(400)] if len(z)>9 else [np.nan]
  return {'':k,'n':len(g),'won':round(100*g.won.mean(),1),'roi':round(100*g.roi.mean(),1),'filled':len(z),'real_roi':round(100*z.mean(),1),'lo':round(100*np.quantile(b,.05),1),'hi':round(100*np.quantile(b,.95),1)}
print(D.groupby(['minutes','coin']).slug.nunique().unstack().to_string())
since=R[R.time>=A.time.min()]
for m,l in((5,4),(5,3),(15,12),(15,4),(60,48),(60,4)):
  q=since[(since['min']==m)&(since.left==l)]
  if len(q):print(f'--- {m}-minute markets, {l} min left');print(pd.DataFrame([row(k,g) for k,g in q.groupby('coin')]+[row('coins ex btc',q[q.coin!='btc'])]).to_string(index=False))
q=R[(R.coin=='btc')&(R['min']==5)&(R.left==4)];print('BTC 5m all dates');print(pd.DataFrame([row('all',q)]+[row(k,g) for k,g in q.groupby('day')]).to_string(index=False))
