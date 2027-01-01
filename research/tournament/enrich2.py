import pickle,re,sys,difflib,json,numpy as np,pandas as pd,warnings,datetime as dt;from collections import defaultdict;warnings.filterwarnings('ignore')
OUT='/home/claude/cr/tour/';lg=lambda p:np.log(np.clip(p,.005,.995)/(1-np.clip(p,.005,.995)))
def bias(D,key,name,lag=2,k=60):
  """How this kind of market has beaten or missed its price so far, from days already finished (2-day gap)."""
  D['_r']=D.y-(D.bid+D.ask)/2;D['_fav']=D._r*np.sign(D.L);g=D.groupby([key,'day']).agg(s=('_r','sum'),f=('_fav','sum'),n=('_r','size')).sort_index();c=g.groupby(level=0).cumsum().reset_index();c['day']+=lag;c[key]=c[key].astype('int64');c['day']=c['day'].astype('int64')
  X=D[[key,'day']].astype('int64').rename_axis(None).reset_index(names='index').sort_values('day');M=pd.merge_asof(X,c.sort_values('day'),on='day',by=key).set_index('index')
  D[name],D[name+'_f'],D[name+'_n']=M.s/(M.n+k),M.f/(M.n+k),np.log1p(M.n.fillna(0));return D.drop(columns=['_r','_fav'])
MON=dict(zip('JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC'.split(),range(1,13)))
def ratings(G):
  """Team strength before each game: Elo with margin, rest, workload, form, scoring."""
  H={};P=dict(NBA=(20,70,28),NHL=(8,35,250),NCAAMB=(35,80,28),NCAAWB=(40,70,25),NFL=(25,45,25),NCAAF=(40,65,22));E=defaultdict(lambda:1500.);L=defaultdict(list)
  for g in sorted(G.values(),key=lambda g:g['t']):
    k,hfa,per=P[g['lg']];h,a=(g['lg'],g['home'][1]),(g['lg'],g['away'][1]);o={}
    for s,x in(('h',h),('a',a)):
      q=L[x];o[s]=dict(elo=E[x],rest=min(10,(g['t']-q[-1][0])/86400) if q else 10,g7=sum(g['t']-z[0]<7*86400 for z in q),n=len(q),form=np.mean([z[1]-z[2] for z in q[-5:]]) if q else 0,pf=np.mean([z[1] for z in q[-15:]]) if q else np.nan,pa=np.mean([z[2] for z in q[-15:]]) if q else np.nan,sd=np.std([z[1]-z[2] for z in q[-15:]]) if len(q)>3 else np.nan,tv=np.std([z[1]+z[2] for z in q[-15:]]) if len(q)>3 else np.nan)
    hf=0 if g['neutral'] else hfa;d=E[h]+hf-E[a];H[(g['lg'],g['id'])]=dict(o,d=d,mar=d/per)
    if g['done'] and g['home'][2]+g['away'][2]>0:
      m=g['home'][2]-g['away'][2];w=1 if m>0 else 0 if m<0 else .5;u=k*np.log1p(abs(m))*(w-1/(1+10**(-d/400)));E[h]+=u;E[a]-=u;L[h].append((g['t'],g['home'][2],g['away'][2]));L[a].append((g['t'],g['away'][2],g['home'][2]))
  return H
ml=lambda s:(lambda v:100/(v+100) if v>0 else -v/(-v+100))(float(s.replace('EVEN','+100')))
def opening(p):
  try:
    v=p[0];a,b=ml(v['moneyline']['home']['open']['odds']),ml(v['moneyline']['away']['open']['odds']);o=dict(oph=a/(a+b))
  except Exception:o={}
  for k,f in(('osp',lambda:-float(p[0]['pointSpread']['home']['open']['line'])),('oto',lambda:float(p[0]['total']['over']['open']['line'][1:]))):
    try:o[k]=f()
    except Exception:pass
  return o
def sports():
  G=pickle.load(open(OUT+'espn.pkl','rb'));O=pickle.load(open(OUT+'odds.pkl','rb'));H=ratings(G);by=defaultdict(list)
  for k,g in G.items():by[(k[0],dt.datetime.fromtimestamp(g['t']-5*3600,dt.timezone.utc).date())].append(g)
  D=pd.read_pickle(OUT+'all.pkl').reset_index(drop=True);R=[];hit={};sim=lambda a,b:difflib.SequenceMatcher(None,a,b).ratio();n=m=0
  for i,(tk,hr) in enumerate(zip(D.key,D.hours)):
    q=re.match(r'KX(NBA|NHL|NCAAMB|NCAAWB|NFL|NCAAF)([A-Z0-9]*)-(\d\d)([A-Z]{3})(\d\d)([A-Z]+)-?(.*)$',tk)
    if not q:continue
    lgue,typ,yy,mo,dd,code,suf=q.groups();n+=1;ek=(lgue,mo+dd,code)
    if ek not in hit:
      d=dt.date(2000+int(yy),MON[mo],int(dd));c=[(max(sim(code,g['away'][0]+g['home'][0]),sim(code,g['home'][0]+g['away'][0])),j,g) for j,g in enumerate(by[(lgue,d)])];b=max(c,key=lambda x:x[:2],default=None);hit[ek]=b[2] if b and b[0]>=.72 else None
    g=hit[ek]
    if not g:continue
    m+=1;h=H[(g['lg'],g['id'])];s=re.match(r'([A-Z]*)(-?[\d.]*)',suf);team,num=s.groups();num=float(num) if num not in('','-','.') else np.nan;home=None
    if team and team not in('TIE','OVER','YES','NO'):a_,b_=sim(team,g['home'][0]),sim(team,g['away'][0]);home=1 if a_>b_ else 0 if b_>a_ else None
    me,op=(h['h'],h['a']) if home!=0 else (h['a'],h['h']);sg=1 if home!=0 else -1;fr=.5 if re.match('1H|2H',typ) else .25 if re.match('[1-4]Q',typ) else 1/3 if re.match('[1-3]P',typ) else 1;tot='TOTAL' in typ;spr='SPREAD' in typ;tt='TEAMTOTAL' in typ
    et=np.nanmean([me['pf']+op['pa'],op['pf']+me['pa']]) if me['n']>2 and op['n']>2 else np.nan;tv=np.nanmean([me['tv'],op['tv']]);o=opening(O.get((g['lg'],g['id']))) if (hr==4 or lgue in('NFL','NCAAF')) else {}
    oph=o.get('oph',np.nan);oph=oph if home!=0 else 1-oph;osp=sg*o.get('osp',np.nan);oto=o.get('oto',np.nan);mar=sg*h['mar'];ex=(et/2+mar/2)*fr if tt else et*fr if tot else mar*fr
    R.append((i,-1 if home is None else home,sg*h['d'],me['rest'],op['rest'],me['rest']-op['rest'],me['g7'],op['g7'],me['form']-op['form'],me['form'],mar,num,fr,ex-num if (tot or spr) else np.nan,(oto/2+osp/2)*fr-num if tt else oto*fr-num if tot else osp*fr-num if spr else np.nan,lg(oph),me['sd'],op['sd'],tv,min(me['n'],op['n']),et,int(tot),int(spr),int(tt)))
  X=pd.DataFrame(R,columns='i home elo rest orest drest g7 og7 dform form mar strike frac ex_gap line_gap oph sd osd tsd games etot tot sprd tt'.split()).set_index('i');S=D.loc[X.index].join(X);S['line_diff']=np.where((S.tot==0)&(S.sprd==0)&S.is_game.eq(1),S.oph-S.L,np.nan);S=bias(S,'ser','sb');S.to_pickle(OUT+'sports2.pkl');print('US sports',n,'rows, matched',m,S.shape,'games',sum(v is not None for v in hit.values()),'of',len(hit),'| elo vs price corr',round(S[S.is_game==1].elo.corr(S[S.is_game==1].L),2),'open line vs price',round(S[S.is_game==1].oph.corr(S[S.is_game==1].L),2),flush=True)
  D=bias(D,'ser','sb');D=bias(D,'cat','cb');D.to_pickle(OUT+'all2.pkl');print('all',D.shape,flush=True)
def tennis():
  M=pickle.load(open('/home/claude/fav/m.pkl','rb'));C=pickle.load(open('/home/claude/fav/c.pkl','rb'));ev=defaultdict(list)
  for x in M:ev[x['e']].append(x)
  E=sorted((v for v in ev.values() if len(v)==2),key=lambda v:v[0]['c']);elo=defaultdict(lambda:1500.);P=defaultdict(list);h2=defaultdict(int);R=[];TC={'KXITFMATCH':0,'KXITFWMATCH':1,'KXATPCHALLENGERMATCH':2,'KXWTACHALLENGERMATCH':3,'KXATPMATCH':4,'KXWTAMATCH':5}
  def px(t,ts):
    q=[z for z in C.get(t,[]) if z[0]<=ts+1];return q
  RD=[('Final',6),('Semifinal',5),('Quarterfinal',4),('Round of 16',3),('Round of 32',2),('Round of 64',1),('Qualif',0)];pend=[]
  for v in E:
    a,b=sorted(v,key=lambda x:x['t']);c=a['c'];ru=a['rule'] or '';lv=re.search(r'\b[MW](15|25|35|40|50|60|75|80|100|125)\b',ru);rnd=next((n for k,n in RD if k in ru),-1);tour=re.sub(r'.*in the ','',ru)[:40]
    for hb in(8,4):
      ts=c-hb*3600
      while pend and pend[0][0]<=ts-0:                     # only results that were finished by then
        _,x,y,w,pr=pend.pop(0);d=elo[x]-elo[y];u=40*(w-1/(1+10**(-d/400)));elo[x]+=u;elo[y]-=u;P[x].append((_,w,pr));P[y].append((_,1-w,1-pr));h2[(x,y)]+=2*w-1;h2[(y,x)]-=2*w-1
      for me,op in((a,b),):
        q=px(me['t'],ts)
        if not q or q[-1][1] is None or q[-1][2] is None or ts-q[-1][0]>7200:continue
        bid,ask=q[-1][1],q[-1][2];m=(bid+ask)/2
        if not(.03<m<.97) or ask-bid>.06 or bid<=0 or ask>=1:continue
        back=lambda h:(lambda z:lg((z[-1][1]+z[-1][2])/2) if z and z[-1][1] is not None and z[-1][2] is not None else np.nan)([k for k in q if k[0]<=ts-h*3600+1])
        mids=[(z[1]+z[2])/2 for z in q if z[1] is not None and z[2] is not None];vol=sum(z[3] or 0 for z in q);v3=sum(z[3] or 0 for z in q[-3:]);f=[]
        for p in(me['name'],op['name']):
          h=P[p];l=h[-1] if h else None;f.append((elo[p],len(h),sum(ts-z[0]<3*86400 for z in h),sum(ts-z[0]<7*86400 for z in h),sum(ts-z[0]<14*86400 for z in h),min(240,(ts-l[0])/3600) if l else 240,np.mean([z[1]-z[2] for z in h[-8:]]) if h else 0,np.mean([lg(z[2]) for z in h[-8:]]) if h else np.nan,(l[1]-l[2]) if l else 0))
        L=lg(m);n=[z for z in C[me['t']] if ts+1<z[0]<=ts+3601];R.append((me['e'],me['t'],TC[me['s']],hb,bid,ask,me['won'],L,ask-bid,L-back(1),L-back(4),L-back(10),np.std(np.diff(lg(np.array(mids)))) if len(mids)>3 else np.nan,np.log1p(vol),np.log1p(v3),float(lv[1]) if lv else np.nan,rnd,h2[(me['name'],op['name'])],*f[0],*f[1],len(q),ts,n[0][5] if n and len(n[0])>5 else np.nan,n[0][4] if n and len(n[0])>4 else np.nan))
    pr=px(a['t'],c-4*3600);pr=(pr[-1][1]+pr[-1][2])/2 if pr and pr[-1][1] is not None and pr[-1][2] is not None else .5;pend.append((c,a['name'],b['name'],a['won'],pr));pend.sort(key=lambda z:z[0])
  n=['elo','n','g3','g7','g14','since','beat','str','lastbeat'];D=pd.DataFrame(R,columns='grp key cat left bid ask y L spread d1 d4 d10 pvol lv lv3 level round h2h'.split()+n+['o'+k for k in n]+['age','ts','nlo','nhi'])
  for k in n:D['d_'+k]=D[k]-D['o'+k]
  D['elo_gap']=D.d_elo*np.log(10)/400-D.L;D['str_gap']=D.d_str-D.L;D['day']=(D.ts-5*3600)//86400;D['hr']=((D.ts-5*3600)%86400)/3600;D['dow']=D.day%7;D['t']=D.ts/60;D['xb']=D['xa']=np.nan;D=bias(D,'cat','sb');D=D.drop(columns=['ts']);D.to_pickle(OUT+'tennis2.pkl');print('tennis',D.shape,'matches',D.grp.nunique(),'elo/price corr',round(D.d_elo.corr(D.L),2),'past-strength/price',round(D.d_str.corr(D.L),2),flush=True)
if __name__=='__main__':
  for f in sys.argv[1:]:globals()[f]()
