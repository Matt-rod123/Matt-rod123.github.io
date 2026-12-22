"""Everything the report charts need: cross-validated predictions, hindcasts, driver estimates, national series."""
import value2 as V, numpy as np, pandas as pd, json
from scipy.stats import spearmanr
S=V.S; d,XY,F,y,y0,th=V.fit(); blk=np.round(XY[:,0]/6000).astype(int)*10000+np.round(XY[:,1]/6000).astype(int); m,s=V.cv(d,XY,F,y,y0,th,blk)
lots=d.land_class.str.contains('serviced').values; new=lots&(d.yr.values>=2010); e=y-m; f=lambda k:dict(n=int(k.sum()),r2=round(1-(e[k]**2).sum()/((y[k]-y[k].mean())**2).sum(),2),rho=round(spearmanr(m[k],y[k])[0],2),mdape=round(100*np.median(abs(np.exp(m[k]-y[k])-1))),cover=round(np.mean(abs(e[k]/s[k])<1.2816),2))
A=np.ones(len(y),bool); cv=dict(all=f(A),lots=f(lots),recent=f(new),blocks=int(len(np.unique(blk)))); print(cv)
pts=[[round(float(np.exp(a)),2),round(float(np.exp(b)),2),('serviced' in c)*1,p,str(t)[:4]] for a,b,c,p,t in zip(m,y,d.land_class,d.place,d.date)]
mm=pd.read_csv(S+'raw/macro.csv'); gdp=mm[(mm.indicator=='real_gdp_growth')&(mm.is_projection==0)].drop_duplicates('year').set_index('year').value; r=pd.Series(V.HV,index=(V.HY-.5).astype(int)); q=pd.concat([gdp.rolling(3).mean(),r.shift(-5)-r],axis=1).dropna(); q.columns=['g','f']
reg=[dict(k=n,n=int(k.sum()),med=round((np.exp(q.f[k].median())-1)*100),pos=int((q.f[k]>0).sum())) for n,k in (('Below 1%',q.g<1),('1% to 4%',(q.g>=1)&(q.g<4)),('Above 4%',q.g>=4))]; print(reg)
print('low-growth start years',list(q.index[q.g<1]))
v=r.values; nat=[]
for h in (5,10,15):
    g=np.array([v[i+h]-v[i] for i in range(len(v)-h)]); sd=np.sqrt(.65**2*(1-np.exp(-h/8))+(h*.005)**2); nat.append(dict(h=h,n=len(g),cover=round(np.mean(abs(g)<1.2816*sd),2),lose=round(np.mean(g<0),2),p10=round((np.exp(np.quantile(g,.1))-1)*100),p90=round((np.exp(np.quantile(g,.9))-1)*100)))
print(nat); D=json.load(open(S+'out/drivers.json')); H=json.load(open(S+'out/hindcast.json')); J=json.load(open(S+'out/robust.json'))
g0={k.split('|')[0]:v for k,v in D.items() if k.endswith('|1900')}; g0={k:v[:2] for k,v in g0.items() if 'positive part' not in k and k!='scarcity'}
json.dump(dict(cv=cv,pts=pts,reg=reg,nat=nat,house=[[int(a),round(float(np.exp(b)),3)] for a,b in r.items()],gdp3=[[int(a),round(float(b),2)] for a,b in gdp.rolling(3).mean().dropna().items() if a>=1971],hind=H['tests'],path=H['path'],growth=H['growth'],drivers=g0,robust=J,basis=d.basis.value_counts().to_dict(),src=d.src.value_counts().to_dict(),years=[int(d.yr.min()),int(d.yr.max())]),open(S+'../data/backtest.json','w'),ensure_ascii=False,default=float)
