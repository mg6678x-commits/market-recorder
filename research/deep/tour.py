"""ATP, WTA and Challenger: Kalshi prices joined with surface, level, round, rank, age, consistency, form and fatigue."""
import sys,pickle,re,numpy as np,pandas as pd;from collections import defaultdict;from slices import hunt;exec(open('tfeat.py').read().split("A=[]")[0].split("S='/home")[0]);import unicodedata
def norm(s):s=unicodedata.normalize('NFKD',str(s)).encode('ascii','ignore').decode().lower();return ' '.join(sorted(re.sub(r'[^a-z ]',' ',s).split()))
LP,PP=sys.argv[1:3];L=pickle.load(open(LP,'rb'));X=pickle.load(open(PP,'rb'));T=pd.read_pickle('tfeat.pkl');ix=defaultdict(list)
for i,(w,l) in enumerate(zip(T.wk,T.lk)):ix[frozenset((w,l))].append(i)
ser={'KXATPMATCH':'ATP','KXWTAMATCH':'WTA','KXATPCHALLENGERMATCH':'CH','KXWTACHALLENGERMATCH':'W125'};R=[];nop=noj=0;d0=(T.d0-pd.Timestamp('1970-01-01')).dt.total_seconds().values
fee=lambda p:.0695*p*(1-p)
for s,v in L.items():
  if s not in ser:continue
  ev=defaultdict(list);[ev[x['e']].append(x) for x in v]
  for e,z in ev.items():
    if len(z)!=2:continue
    a,b=sorted(z,key=lambda x:x['t']);h=6 if re.search('Men Singles',a['rule'] or '') and re.search('Open|Wimbledon',a['rule'] or '') else 4;q=[k for k in X.get(a['t'],[]) if k[0]<=a['c']-h*3600+1]
    if not q or q[-1][1] is None or q[-1][2] is None or a['c']-h*3600-q[-1][0]>7200:nop+=1;continue
    bid,ask=q[-1][1],q[-1][2]
    if not(bid>0 and ask<1 and ask-bid<=.06):nop+=1;continue
    m=re.search(r'in the (?:20\d\d )?(.+?)(?:,? then| after a ball)',a['rule'] or '');t=m[1] if m else '';rd=re.search(r'(Qualif\w*(?: Round)?(?: \d| Final)?|Round [Oo]f \d+|Quarterfinals?|Semifinals?|Final)\b',t);w6=[k for k in q if k[0]<=a['c']-(h+8)*3600 and k[1] is not None and k[2] is not None];na,nb=norm(a['name']),norm(b['name']);j=[i for i in ix.get(frozenset((na,nb)),[]) if -2*86400<=a['c']-d0[i]<=22*86400]
    r=dict(t=a['t'],c=a['c'],tour=ser[s],place=re.sub(r'\s*(Men|Women)? ?Singles.*| Qualif.*| Round.*| Quarterf.*| Semif.*| Final.*','',t)[:40],round=(rd[1].lower().rstrip('s') if rd else 'other'),bid=bid,ask=ask,won=a['won'],vol=sum(k[3] or 0 for k in q),drift=((bid+ask)/2-(w6[-1][1]+w6[-1][2])/2) if w6 else np.nan,na=na,nb=nb)
    if j:
      f=T.iloc[j[-1]];me,op=('w_','l_') if f.wk==na else ('l_','w_');W,LO=('winner_','loser_') if f.wk==na else ('loser_','winner_');r.update(surface=f.surface,indoor=f.indoor,level=f.tourney_level,p=f.p if f.wk==na else 1-f.p,h2h=f.h2h if f.wk==na else -f.h2h,best=f.best_of,rk=f[W+'rank'],ork=f[LO+'rank'],age=f[W+'age'],oage=f[LO+'age'],ht=f[W+'ht'],oht=f[LO+'ht'],hand=f[W+'hand'],ohand=f[LO+'hand'],ent=f[W+'entry'],oent=f[LO+'entry'],**{k[2:]:f[k] for k in T if k.startswith(me)},**{'o'+k[2:]:f[k] for k in T if k.startswith(op)})
    else:noj+=1
    R.append(r)
D=pd.DataFrame(R);print('matches with a price',len(D),'no price',nop,'not in results database',noj,D.groupby('tour').size().to_dict());D['day']=pd.to_datetime(D.c-5*3600,unit='s').dt.normalize();mid=(D.bid+D.ask)/2;fv=mid>=.5;D['px']=np.where(fv,D.ask,1-D.bid);D['dx']=np.where(fv,1-D.bid,D.ask);D['w']=np.where(fv,D.won,1-D.won);D['rf']=(D.w-D.px-fee(D.px))/D.px;D['rd']=(1-D.w-D.dx-fee(D.dx))/D.dx
S=np.where(fv,1,-1);P=[c for c in 'elo selo form cons swing slip upset smatch sres tmin tsets tn w14 off sp rp n'.split() if c in D]
pick=lambda c:(np.where(fv,D[c],D['o'+c]),np.where(fv,D['o'+c],D[c]))
for c in P+['age','ht']:
  a,b=pick(c);D['F_'+c],D['D_'+c]=a,b;D['d_'+c]=a-b
a,b=pick('rk');D['F_rk'],D['D_rk']=a,b;D['rkr']=np.log(b/a);D['pf']=np.where(fv,D.p,1-D.p);D['edge']=D.pf-np.where(fv,mid,1-mid);D['F_h2h']=D.h2h*S;D['F_drift']=D.drift*S
cutq=lambda c:pd.qcut(D[c],4,labels=False,duplicates='drop').map(lambda k:None if k!=k else 'quarter %d'%(k+1))
D['band']=pd.cut(D.px,[.5,.6,.7,.8,.9,.97]).astype(object).map(str);D['month']=D.day.dt.month.map(lambda m:'Q%d'%((m+2)//3))
Q={'fav_consistency':'F_cons','dog_consistency':'D_cons','fav_slips':'F_slip','dog_upsets':'D_upset','fav_form':'F_form','dog_form':'D_form','fav_minutes_so_far':'F_tmin','dog_minutes_so_far':'D_tmin','minutes_gap':'d_tmin','fav_last14_load':'F_w14','fav_days_off':'F_off','dog_days_off':'D_off','fav_age':'F_age','dog_age':'D_age','height_gap':'d_ht','fav_serve':'F_sp','dog_serve':'D_sp','fav_return':'F_rp','dog_return':'D_rp','surface_skill_gap':'d_sres','rank_gap':'rkr','our_edge':'edge','price_move':'F_drift','betting_volume':'vol'}
for k,c in Q.items():
  try:D[k]=cutq(c)
  except Exception as e:print(k,repr(e)[:60])
D['h2h_lead']=np.where(D.F_h2h.isna(),None,np.where(D.F_h2h>0,'fav leads',np.where(D.F_h2h<0,'dog leads','even')));D['hands']=np.where(D.hand.isna(),None,np.where((D.hand=='L')|(D.ohand=='L'),'lefty in it','both right'));D['women']=np.where(D.tour.isin(['WTA','W125']),'women','men');D['lvl']=D.tour+' '+D.level.fillna('').astype(str);D['qual']=np.where(D['round'].str.contains('qual'),'qualifying','main draw');D.to_pickle('tour.pkl')
if len(sys.argv)>3:
  A=['tour','women','lvl','round','qual','surface','indoor','place','band','month','h2h_lead','hands']+list(Q);A=[x for x in A if x in D];hunt(D,A,tuple(pd.Timestamp(x) for x in sys.argv[3:5]),name='ATP/WTA/Challenger')
