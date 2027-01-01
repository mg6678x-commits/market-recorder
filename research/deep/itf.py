"""ITF: every slice by tour, level, tournament, round, price. Learn Apr-Aug, check Sep-mid Nov, final mid Nov-Dec 31."""
import pickle,json,re,csv,numpy as np,pandas as pd,itertools;from collections import defaultdict
L=pickle.load(open('tennis_all_list.pkl','rb'));I={x['t']:x for s in('KXITFMATCH','KXITFWMATCH') for x in L.get(s,[])};ev=defaultdict(list);[ev[x['e']].append(x) for x in I.values()]
old=pd.read_csv('/home/claude/market-recorder/research/favorites/old_prices.csv');print(list(old.columns));C=pickle.load(open('/home/claude/fav/c.pkl','rb'));R=[]
def add(t,b,a):
  x=I.get(t)
  if not x or not(b>0 and a<1 and a-b<=.06):return
  o=next((z for z in ev[x['e']] if z['t']!=t),None);m=re.search(r'in the (?:20\d\d )?([MW]\d+\+?H?) (.+?) (Round [Oo]f \d+|Quarterfinals?|Semifinals?|Final|Qualif\w*(?: Round \d| Final)?|Round \d)',x['rule'] or '')
  if not m:miss.append((x['rule'] or '')[:150]);return
  R.append((t,x['e'],x['c'],x['s'][5]=='W',m[1].rstrip('H+'),m[2],m[3].lower().replace('quarterfinals','quarterfinal').replace('semifinals','semifinal'),b,a,x['won'],x['name'],o['name'] if o else None))
miss=[];seen=set()
for r in old.itertuples():
  if r.bid==r.bid and r.ask==r.ask:add(r.ticker,r.bid,r.ask);seen.add(I[r.ticker]['e'] if r.ticker in I else None)
n0=len(R)
for e,v in ev.items():
  if e in seen:continue
  v=sorted(v,key=lambda z:z['t']);q=[z for z in C.get(v[0]['t'],[]) if z[0]<=v[0]['c']-4*3600+1]
  if q and q[-1][1] is not None and q[-1][2] is not None and v[0]['c']-4*3600-q[-1][0]<7200:add(v[0]['t'],q[-1][1],q[-1][2])
D=pd.DataFrame(R,columns='t e c wom level place round bid ask won a b'.split());print(len(D),'matches, older',n0,'not parsed',len(miss),miss[:2]);D['day']=pd.to_datetime(D.c-5*3600,unit='s').dt.normalize();D['m']=(D.bid+D.ask)/2;D['place']=D.level+' '+D.place
fav=D.m>=.5;F=D.assign(px=np.where(fav,D.ask,1-D.bid),w=np.where(fav,D.won,1-D.won),p2=np.where(fav,1-D.bid,D.ask));fee=lambda p:.0695*p*(1-p);F['rf']=(F.w-F.px-fee(F.px))/F.px;F['rd']=((1-F.w)-F.p2-fee(F.p2))/F.p2;F['tour']=np.where(F.wom,'women','men');F['band']=pd.cut(F.px,[.5,.6,.7,.75,.8,.85,.9,.97]).astype(str);F.to_pickle('itf.pkl')
P=[F.day<'2026-09-01',(F.day>='2026-09-01')&(F.day<'2026-11-17'),F.day>='2026-11-17'];print([int(p.sum()) for p in P],F.day.min().date(),F.day.max().date())
def st(g,c):
  if len(g)<2:return np.nan,np.nan,0
  d=g.groupby('day')[c].agg(['sum','count']);m=g[c].mean();return m,np.sqrt(((d['sum']-m*d['count'])**2).sum())/len(g),len(g)
def tab(keys,c='rf',mn=150,lo=None,hi=None):
  G=F if lo is None else F[F.px.between(lo,hi)];o=[]
  for k,g in G.groupby(keys):
    if len(g)<mn:continue
    m,s,n=st(g,c);o.append((k if isinstance(k,str) else ' / '.join(map(str,k)),n,round(100*m,1),round(100*(m-1.645*s),1),round(100*(m+1.645*s),1),*[round(100*st(g[p.reindex(g.index)],c)[0],1) for p in P],*[int(p.reindex(g.index).sum()) for p in P]))
  return pd.DataFrame(o,columns=['slice','n','roi','lo','hi','Apr-Aug','Sep-Nov','Nov17+','n1','n2','n3'])
pd.set_option('display.width',200,'display.max_rows',200)
if __name__=='__main__':
  for nm,k in(('tour+level',['level']),('round',['tour','round']),('price band',['tour','band'])):print('\nFAVORITES 75-90c' if k!=['tour','band'] else '\nFAVORITES',nm);print(tab(k,lo=.75 if 'band' not in k else None,hi=.90 if 'band' not in k else None,mn=80).to_string(index=False))
  print('\nUNDERDOGS by level');print(tab(['level'],'rd').to_string(index=False))
