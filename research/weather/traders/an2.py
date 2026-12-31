import pickle,pandas as pd,numpy as np,re
from zoneinfo import ZoneInfo
T=pd.read_pickle('T.pkl');K=pickle.load(open('takers.pkl','rb'))
k=pd.DataFrame([x for v in K.values() for x in v],columns=['ev','cid','w','side','oi','size','price','ts','pay','tx','slug'])
key=['tx','w','cid','side','oi','size','price'];k['tk']=1;k=k.drop_duplicates(key)[key+['tk']]
T=T.merge(k,on=key,how='left');T['tk']=T.tk.fillna(0).astype(int);print('taker rows',T.tk.sum(),'of',len(T))
Z={'munich':'Europe/Berlin','warsaw':'Europe/Warsaw','london':'Europe/London','paris':'Europe/Paris','seoul':'Asia/Seoul','ankara':'Europe/Istanbul','wellington':'Pacific/Auckland','lucknow':'Asia/Kolkata','tel-aviv':'Asia/Jerusalem','tokyo':'Asia/Tokyo','hong-kong':'Asia/Hong_Kong','shanghai':'Asia/Shanghai','singapore':'Asia/Singapore','milan':'Europe/Rome','madrid':'Europe/Madrid','taipei':'Asia/Taipei','chongqing':'Asia/Shanghai','beijing':'Asia/Shanghai','wuhan':'Asia/Shanghai','chengdu':'Asia/Shanghai','shenzhen':'Asia/Shanghai','moscow':'Europe/Moscow','istanbul':'Europe/Istanbul','busan':'Asia/Seoul','amsterdam':'Europe/Amsterdam','helsinki':'Europe/Helsinki','kuala-lumpur':'Asia/Kuala_Lumpur','jeddah':'Asia/Riyadh','cape-town':'Africa/Johannesburg','guangzhou':'Asia/Shanghai','qingdao':'Asia/Shanghai','karachi':'Asia/Karachi','manila':'Asia/Manila','nyc':'America/New_York','miami':'America/New_York','atlanta':'America/New_York','toronto':'America/Toronto','austin':'America/Chicago','dallas':'America/Chicago','chicago':'America/Chicago','houston':'America/Chicago','sao-paulo':'America/Sao_Paulo','buenos-aires':'America/Argentina/Buenos_Aires','seattle':'America/Los_Angeles','los-angeles':'America/Los_Angeles','san-francisco':'America/Los_Angeles','denver':'America/Denver','mexico-city':'America/Mexico_City'}
x=T.ev.str.extract(r'^(highest|lowest)-temperature-in-(.+)-on-(\w+-\d+-\d{4})$');T['kind'],T['city']=x[0],x[1];d=pd.to_datetime(x[2],format='%B-%d-%Y')
u={}
for (c,dd) in set(zip(T.city,d)):
  if isinstance(c,str):u[(c,dd)]=pd.Timestamp(dd,tz=ZoneInfo(Z.get(c,'UTC'))).timestamp()
print('no tz',{c for c in T.city.dropna().unique() if c not in Z})
T['h']=(T.ts-[u.get(z,np.nan) for z in zip(T.city,d)])/3600   # hours after local midnight of the weather day
T['q']=np.where(T.side=='BUY',T.price,1-T.price);T['win']=np.where(T.side=='BUY',T.pay,1-T.pay);T['cost']=T['size']*T.q
T['us']=T.city.isin(['nyc','miami','atlanta','austin','dallas','chicago','houston','seattle','los-angeles','san-francisco','denver'])
T.to_pickle('T2.pkl')
def tab(g,by):
  a=g.groupby(by,observed=True).agg(cost=('cost','sum'),pl=('pl','sum'),n=('pl','size'));a['roi%']=(100*a.pl/a.cost).round(2);return a.round(0).assign(**{'roi%':a['roi%']})
T['role']=np.where(T.tk==1,'pays asking price','resting order');T['pb']=pd.cut(T.q,[0,.02,.1,.3,.5,.7,.9,.98,1.0]);T['hb']=pd.cut(T.h,[-99,-24,-12,0,6,12,15,18,24,72])
print(tab(T,'role'));print(tab(T,['role','pb']));print(tab(T[T.tk==1],'hb'));print(tab(T[T.tk==0],'hb'));print(tab(T,['us','role']))
