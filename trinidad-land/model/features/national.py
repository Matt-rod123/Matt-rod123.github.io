import pandas as pd, numpy as np, json
S='work/'
def wb(i):
    d=json.load(open(S+f'out/wb_{i}.json'))[1]; return pd.Series({int(x['date']):x['value'] for x in d if x['value'] is not None}).sort_index()
cpi=wb('FP.CPI.TOTL'); gdp=wb('NY.GDP.MKTP.KN'); pop=wb('SP.POP.TOTL'); ngdp=wb('NY.GDP.MKTP.CN'); fx=wb('PA.NUS.FCRF')
print('last yrs',cpi.index.max(),gdp.index.max(),pop.index.max()); print((cpi.pct_change()*100).round(1).tail(12).to_dict()); print((gdp.pct_change()*100).round(1).tail(14).to_dict())
h=pd.read_csv(S+'raw/price_history.csv'); h=h[h.series_id=='CBTT_MEDIAN_3BR']; P=pd.Series(h.value.values,h.date.astype(int)).sort_index()
lp=np.log(P); lc=np.log(cpi).reindex(lp.index); real=lp-lc; g=lp.diff(); 
def cagr(a,b,s=lp): return np.exp((s[b]-s[a])/(b-a))-1
for a,b in [(1971,2017),(1971,1985),(1985,1991),(1991,2007),(2007,2017)]: print(a,b,'nom %.1f%% real %.1f%%'%(100*cagr(a,b),100*cagr(a,b,real)))
print('real gr sd annual',real.diff().std(),'ar1',real.diff().autocorr())
# empirical distribution of h-year real and nominal growth
out={}
for H in (5,10,15):
    n=pd.Series({y:lp[y+H]-lp[y] for y in lp.index if y+H in lp.index}); r=pd.Series({y:real[y+H]-real[y] for y in real.dropna().index if y+H in real.dropna().index})
    out[H]=dict(n=len(n),nom_q=[round(float(np.exp(q)-1),2) for q in n.quantile([.1,.5,.9])],real_q=[round(float(np.exp(q)-1),2) for q in r.quantile([.1,.5,.9])],real_sd=float(r.std()),share_real_neg=float((r<0).mean())); print(H,out[H])
# rolling-origin forecast rules, info up to origin only
R=[]
for H in (5,10,15):
    for y in lp.index:
        if y-10<lp.index.min() or y+H>lp.index.max(): continue
        act=real[y+H]-real[y]; hist=real[:y].diff().dropna(); trend=real[y]-np.polyval(np.polyfit(real[:y].index,real[:y].values,1),y)
        f={'inflation only':0.,'long-run real mean':H*hist.mean(),'last 5-yr momentum':H*(real[y]-real[y-5])/5,'half mean, half reversion':0.5*H*hist.mean()-trend*(1-.5**(H/5))*.6}
        for k,v in f.items(): R.append((H,y,k,v,act))
R=pd.DataFrame(R,columns=['H','y','rule','f','a']); T=R.assign(e=(R.f-R.a)).groupby(['H','rule']).e.agg(rmse=lambda e:np.sqrt((e**2).mean()),bias='mean',n='size'); print(T.round(3))
json.dump(dict(series=[[int(y),float(v),None if np.isnan(real[y]) else float(np.exp(real[y]-real[2015])*P[2015])] for y,v in P.items()],dist=out,rules=T.reset_index().to_dict('records')),open('national.json','w'))
for a in range(2016,2026):
    if a in gdp.index: pass
