"""Player strength before every ATP / Challenger / WTA match since 2022: overall and surface Elo, consistency, form, fatigue, serve and return, head to head."""
import pandas as pd,numpy as np,pickle,re,unicodedata;from collections import defaultdict
S='/home/claude/cr/sack/tml_';RO={r:i for i,r in enumerate('Q1 Q2 Q3 RR R128 R64 R32 R16 QF SF BR F'.split())}
def norm(s):s=unicodedata.normalize('NFKD',str(s)).encode('ascii','ignore').decode().lower();return ' '.join(sorted(re.sub(r'[^a-z ]',' ',s).split()))
A=[]
for y in range(2022,2027):
  for k,t in(('','ATP'),('_challenger','CH'),('_wta','WTA')):d=pd.read_csv(f'{S}{y}{k}.csv',low_memory=False);d['tour']=t;A.append(d)
D=pd.concat(A,ignore_index=True);D['ro']=D['round'].map(RO).fillna(3);D['d0']=pd.to_datetime(D.tourney_date.astype(str),errors='coerce');D=D[D.d0.notna()].sort_values(['d0','tourney_id','ro','match_num'],kind='stable').reset_index(drop=True)
D['wk'],D['lk']=D.winner_name.map(norm),D.loser_name.map(norm);D['sets']=D.score.astype(str).str.count(r'\d+-\d+');D['ret']=D.score.astype(str).str.contains('RET|W/O|DEF',case=False);f=lambda c:pd.to_numeric(D[c],errors='coerce')
D['wsp']=(f('w_1stWon')+f('w_2ndWon'))/f('w_svpt');D['lsp']=(f('l_1stWon')+f('l_2ndWon'))/f('l_svpt')
E=defaultdict(lambda:1500.);SE=defaultdict(lambda:1500.);H=defaultdict(list);HH=defaultdict(int);N=defaultdict(int);R=[];LV={'G':5,'M':4,'1000':4,'F':4,'500':3,'250':2,'A':2,'D':1,'C':1,'O':3}
def view(p,sx,day,surf,tid,g):
  h=H[(g,p)];y=[x for x in h if (day-x[0]).days<=365];r=np.array([x[1]-x[2] for x in y]);ex=np.array([x[2] for x in y]);w=np.array([x[1] for x in y]);here=[x for x in h[-12:] if x[6]==tid];ld=next((x[0] for x in reversed(h) if x[6]!=tid),None);m14=[x for x in h[-25:] if (day-x[0]).days<=14 and x[6]!=tid]
  sf=[x for x in y if x[5]==surf];sp=[x[7] for x in y[-25:] if x[7]==x[7]];rp=[x[8] for x in y[-25:] if x[8]==x[8]]
  fv=ex>=.65;dg=ex<=.35
  return dict(elo=E[(g,p)],selo=SE[(g,p,surf)],n=len(y),form=r[-10:].mean() if len(r) else 0,cons=r.std() if len(r)>7 else np.nan,swing=np.abs(np.diff(r[-20:])).mean() if len(r)>7 else np.nan,slip=1-w[fv].mean()-(1-ex[fv]).mean() if fv.sum()>5 else np.nan,upset=w[dg].mean()-ex[dg].mean() if dg.sum()>5 else np.nan,smatch=len(sf),sres=np.mean([x[1]-x[2] for x in sf]) if len(sf)>4 else np.nan,tmin=sum(x[3] for x in here if x[3]==x[3]),tsets=sum(x[4] for x in here),tn=len(here),w14=sum(x[3] for x in m14 if x[3]==x[3]),off=(day-ld).days if ld is not None else 99,sp=np.mean(sp) if len(sp)>4 else np.nan,rp=np.mean(rp) if len(rp)>4 else np.nan,ret=sum(x[9] for x in y))
for i,x in enumerate(D.itertuples()):
  g='W' if x.tour=='WTA' else 'M';a,b=x.wk,x.lk;va,vb=view(a,0,x.d0,x.surface,x.tourney_id,g),view(b,1,x.d0,x.surface,x.tourney_id,g);d=.5*(va['elo']-vb['elo'])+.5*(va['selo']-vb['selo']);p=1/(1+10**(-d/400))
  if x.d0.year>=2025:R.append((i,p,HH[(g,a,b)],va,vb))
  kk=(g,a),(g,b);ka,kb=(250/(N[k]+5)**.4 for k in kk);mw=.7 if x.ret else 1;e0=1/(1+10**(-(E[kk[0]]-E[kk[1]])/400));e1=1/(1+10**(-(SE[(g,a,x.surface)]-SE[(g,b,x.surface)])/400))
  E[kk[0]]+=ka*mw*(1-e0);E[kk[1]]-=kb*mw*(1-e0);SE[(g,a,x.surface)]+=ka*mw*(1-e1);SE[(g,b,x.surface)]-=kb*mw*(1-e1);N[kk[0]]+=1;N[kk[1]]+=1;HH[(g,a,b)]+=1;HH[(g,b,a)]-=1
  H[kk[0]].append((x.d0,1,p,x.minutes,x.sets,x.surface,x.tourney_id,x.wsp,1-x.lsp if x.lsp==x.lsp else np.nan,0));H[kk[1]].append((x.d0,0,1-p,x.minutes,x.sets,x.surface,x.tourney_id,x.lsp,1-x.wsp if x.wsp==x.wsp else np.nan,int(x.ret)))
O=D.iloc[[r[0] for r in R]].reset_index(drop=True)[['tour','tourney_id','tourney_name','surface','indoor','tourney_level','draw_size','d0','round','ro','best_of','wk','lk','winner_rank','loser_rank','winner_rank_points','loser_rank_points','winner_age','loser_age','winner_ht','loser_ht','winner_hand','loser_hand','winner_entry','loser_entry','winner_seed','loser_seed','ret','minutes']];O['p']=[r[1] for r in R];O['h2h']=[r[2] for r in R]
W,L=pd.DataFrame([r[3] for r in R]).add_prefix('w_'),pd.DataFrame([r[4] for r in R]).add_prefix('l_');O=pd.concat([O,W,L],axis=1);O.to_pickle('tfeat.pkl')
q=O[(O.w_n>10)&(O.l_n>10)];print(len(O),'matches 2025-26; Elo picks the winner',{t:round((g.p>.5).mean(),3) for t,g in q.groupby('tour')},'by ranking',{t:round((g.winner_rank<g.loser_rank).mean(),3) for t,g in q.groupby('tour')});print('log loss',round(-np.log(q.p).mean(),4))
