"""US sports and soccer: Kalshi prices an hour-plus before the start, joined with season stage, playoffs, rest, travel back-to-backs, form and consistency."""
import sys,pickle,re,difflib,datetime as dt,numpy as np,pandas as pd;from collections import defaultdict;from slices import hunt
G=pickle.load(open('espn2.pkl','rb'));LP,PP=sys.argv[1],sys.argv[2];L,X={},{}
for a,b in zip(LP.split(','),PP.split(',')):L.update(pickle.load(open(a,'rb')));X.update(pickle.load(open(b,'rb')))
SER=dict(KXNFLGAME='NFL',KXNBAGAME='NBA',KXNHLGAME='NHL',KXWNBAGAME='WNBA',KXMLBGAME='MLB',KXNCAAFGAME='NCAAF',KXNCAAMBGAME='NCAAMB',KXNCAAWBGAME='NCAAWB',KXNCAABGAME='NCAAMB',KXEPLGAME='EPL',KXMLSGAME='MLS',KXLALIGAGAME='LALIGA',KXSERIEAGAME='SERIEA',KXBUNDESLIGAGAME='BUNDESLIGA',KXLIGUE1GAME='LIGUE1',KXUCLGAME='UCL',KXLIGAMXGAME='LIGAMX');SOC={'EPL','MLS','LALIGA','SERIEA','BUNDESLIGA','LIGUE1','UCL','LIGAMX'}
P=dict(NBA=(20,60),NHL=(8,30),NCAAMB=(32,80),NCAAWB=(36,70),NFL=(25,40),NCAAF=(40,60),WNBA=(20,60),MLB=(5,24));fee=lambda p:.0695*p*(1-p);E=defaultdict(lambda:1500.);H=defaultdict(list);V={};S0={}
for g in sorted(G.values(),key=lambda g:g['t']):
  lg=g['lg'];k,hf=P.get(lg,(20,60));h,a=(lg,g['home'][1]),(lg,g['away'][1]);o={}
  for s,x,y in(('h',h,a),('a',a,h)):
    q=H[x];se=[z for z in q if g['t']-z[0]<200*86400];r=np.array([z[1]-z[2] for z in se[-25:]]);mg=np.array([z[3] for z in se[-25:]]);o[s]=dict(elo=E[x],rest=min(12,(g['t']-q[-1][0])/86400) if q else np.nan,g7=sum(g['t']-z[0]<7*86400 for z in q[-12:]),n=len(se),form=r[-8:].mean() if len(r)>4 else np.nan,cons=mg.std() if len(mg)>7 else np.nan,swing=r.std() if len(r)>7 else np.nan,streak=(lambda w:next((i for i,v in enumerate(w[::-1]) if v!=w[-1]),len(w))*(1 if w and w[-1] else -1))([z[1]>.5 for z in se[-12:]]),road=(lambda w:next((i for i,v in enumerate(w[::-1]) if v),len(w)))([z[4] for z in q[-8:]]))
  d=E[h]+(0 if g['neutral'] else hf)-E[a];p=1/(1+10**(-d/400));V[(lg,g['id'])]=dict(o,p=p)
  if g['done'] and g['st']!=1 and (g['home'][2]+g['away'][2]>0 or lg in SOC):
    m=g['home'][2]-g['away'][2];w=1 if m>0 else 0 if m<0 else .5;u=k*np.log1p(abs(m))*(w-p) if lg!='MLB' else k*(w-p);E[h]+=u;E[a]-=u;H[h].append((g['t'],w,p,m,True));H[a].append((g['t'],1-w,1-p,-m,False))
by=defaultdict(list)
for g in G.values():by[(g['lg'],dt.datetime.fromtimestamp(g['t']-5*3600,dt.timezone.utc).date())].append(g)
sim=lambda a,b:difflib.SequenceMatcher(None,a or '',b or '').ratio();MON=dict(zip('JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC'.split(),range(1,13)));R=[];miss=defaultdict(int)
for s,v in L.items():
  if s not in SER:continue
  lg=SER[s];ev=defaultdict(list);[ev[x['e']].append(x) for x in v]
  for e,z in ev.items():
    m=re.search(r'-(\d\d)([A-Z]{3})(\d\d)(?:\d{4})?([A-Z0-9]+?)(G\d)?$',e)
    if not m:miss['name']+=1;continue
    d=dt.date(2000+int(m[1]),MON.get(m[2],1),int(m[3]));code=m[4];c=max(((max(sim(code,g['away'][0]+g['home'][0]),sim(code,g['home'][0]+g['away'][0])),-abs(g['t']-z[0]['c']),j,g) for dd in(0,) for j,g in enumerate(by[(lg,d+dt.timedelta(dd))])),default=None,key=lambda q:q[:3])
    if not c or c[0]<.7:miss[lg]+=1;continue
    g=c[3];vv=V[(lg,g['id'])];tt=g['t']
    for x in z:
      if x['t'] not in X:continue
      suf=x['t'].split('-')[-1]
      if suf=='TIE':who='tie'
      else:a_,b_=sim(suf,g['home'][0]),sim(suf,g['away'][0]);a_,b_=(a_,b_) if a_!=b_ else (sim(x['name'],g['home'][3]),sim(x['name'],g['away'][3]));who='home' if a_>b_ else 'away'
      q=[k for k in X[x['t']] if k[0]<=tt-1800]
      if not q or tt-q[-1][0]>3*3600+1800 or q[-1][1] is None or q[-1][2] is None:miss['price']+=1;continue
      bid,ask=q[-1][1],q[-1][2]
      if not(bid>0 and ask<1 and ask-bid<=.05):miss['wide']+=1;continue
      e6=[k for k in q if k[0]<=tt-6*3600 and k[1] is not None and k[2] is not None];me,op=(vv['h'],vv['a']) if who!='away' else (vv['a'],vv['h']);R.append(dict(t=x['t'],e=e,lg=lg,c=tt,who=who,bid=bid,ask=ask,won=x['won'],st=g['st'],note=g['note'],neutral=g['neutral'],conf=g['conf'],rkh=g['home'][4],rka=g['away'][4],p=vv['p'] if who=='home' else 1-vv['p'],vol=sum(k[3] or 0 for k in q),drift=(bid+ask)/2-(e6[-1][1]+e6[-1][2])/2 if e6 else np.nan,**me,**{'o'+k:v_ for k,v_ in op.items()}))
D=pd.DataFrame(R);print(len(D),'prices joined',D.groupby('lg').size().to_dict(),'missed',dict(miss));D['day']=pd.to_datetime(D.c-5*3600,unit='s').dt.normalize();D.to_pickle('sports.pkl');D=D[(D.st!=1)|D.lg.isin(SOC)]
U=D[~D.lg.isin(SOC)].drop_duplicates('e').copy();mid=(U.bid+U.ask)/2;fv=(mid>=.5).values;U['px'],U['dx']=np.where(fv,U.ask,1-U.bid),np.where(fv,1-U.bid,U.ask);U['w']=np.where(fv,U.won,1-U.won);U['rf']=(U.w-U.px-fee(U.px))/U.px;U['rd']=(1-U.w-U.dx-fee(U.dx))/U.dx
U['fav_is']=np.where(U.neutral,'neutral site',np.where((U.who=='home').values==fv,'home','away'));U['stage']=np.where(U.st==3,'playoffs or bowls','regular season');F=lambda c:np.where(fv,U[c],U['o'+c]);O=lambda c:np.where(fv,U['o'+c],U[c]);q=lambda v,n=3:pd.Series(pd.qcut(pd.Series(v,index=U.index).groupby(U.lg).rank(pct=True),n,labels=False,duplicates='drop'),index=U.index).map(lambda k:None if k!=k else 'third %d'%(k+1));A=['lg','stage','fav_is','band','month','weekday']
U['band']=pd.cut(U.px,[.5,.6,.7,.8,.9,.97]).astype(object).map(str);U['month']=U.day.dt.month.astype(str);U['weekday']=U.day.dt.dayofweek.astype(str);fr,do=F('rest'),O('rest');U['rest']=np.where(np.isnan(fr)|np.isnan(do),None,np.where((fr<1.4)&(do>=1.4),'fav on back-to-back',np.where((do<1.4)&(fr>=1.4),'dog on back-to-back',np.where(fr-do>2,'fav much more rest',np.where(do-fr>2,'dog much more rest','even')))));A.append('rest')
for n,c in dict(consistency='cons',swings='swing',form='form',games7='g7',streak='streak',road_trip='road').items():
  U['fav_'+n],U['dog_'+n]=q(F(c)),q(O(c));A+=['fav_'+n,'dog_'+n]
U['our_edge']=q(np.where(fv,U.p,1-U.p)-np.where(fv,mid,1-mid));U['price_move']=q(np.where(fv,U.drift,-U.drift));U['volume']=q(U.vol);U['conf_game']=U.conf.map({True:'yes',False:'no'});A+=['our_edge','price_move','volume','conf_game'];U.to_pickle('us.pkl')
Z=D[D.lg.isin(SOC)].copy()
if len(Z):
  Z['ra']=(Z.won-Z.ask-fee(Z.ask))/Z.ask;nb=1-Z.bid;Z['rno']=(1-Z.won-nb-fee(nb))/nb;Z['band']=pd.cut(Z.ask,[0,.15,.25,.35,.5,.65,.8,.97]).astype(object).map(str);Z['month']=Z.day.dt.month.astype(str);qq=lambda v:pd.qcut(v.rank(pct=True),3,labels=False,duplicates='drop').map(lambda k:None if k!=k else 'third %d'%(k+1))
  for c in('cons','form','rest','drift','vol','ocons','oform'):Z['q_'+c]=qq(Z[c])
  Z['q_edge']=np.where(Z.who=='tie',None,qq(Z.p-(Z.bid+Z.ask)/2));Z.to_pickle('soccer.pkl')
if len(sys.argv)>3:
  c=tuple(pd.Timestamp(x) for x in sys.argv[3:5]);hunt(U,A,c,bets=('rf','rd'),name='US sports');[hunt(g,[a for a in A if a!='lg'],c,bets=('rf','rd'),name=l) for l,g in U.groupby('lg') if len(g)>900]
  if len(Z):hunt(Z,['lg','who','band','month']+[c for c in Z if c.startswith('q_')],c,bets=('ra','rno'),name='Soccer')
