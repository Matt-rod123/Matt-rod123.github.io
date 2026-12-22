import numpy as np, pandas as pd, lightgbm as lgb, warnings, json
from scipy.stats import spearmanr
from sklearn.model_selection import GroupKFold
from scipy.spatial import cKDTree
warnings.filterwarnings('ignore')
g=pd.read_csv('grid.csv'); R=pd.read_parquet('f_raster.parquet'); N=pd.read_parquet('f_net.parquet'); n=len(g)
xy=g[['x','y']].values; t=cKDTree(xy); nb=t.query_ball_point(xy,520); nb2=t.query_ball_point(xy,2100)
sm=lambda v,b: np.array([v[i].mean() for i in b])
ntl={2016:'ntl2015',2019:'ntl2019',2020:'ntl2020',2023:'ntl2022',2017:'ntl2017'}
stat=['elev','slope','steep','low3','low5','lc_mangrove','lc_wetland','lc_water']
net=['t_pos','t_sando','t_chag','t_arima','t_piarco','t_ptlisas','t_sgrande','d_road','road_km','d_mway','d_main','d_sch','n2_sch','d_hea','d_fin','n2_shop','prot','d_coast']
# NB: network/amenity layers are 2026 snapshots -> flagged leak risk; also test a version without them
def X(y0,yp,use_net=True):
    c0=R[f'ob{y0}'].values; cp=R[f'ob{yp}'].values
    D=pd.DataFrame({'c':np.log1p(c0),'c_nb':np.log1p(sm(c0,nb)),'c_2k':np.log1p(sm(c0,nb2)),'h':R[f'obh{y0}'].values,'ntl':R[ntl[y0]].values})
    D['dc_nb']=sm(c0-cp,nb)/(y0-yp); D['dc_2k']=sm(c0-cp,nb2)/(y0-yp); D['dc']=(c0-cp)/(y0-yp)
    D=pd.concat([D,R[stat]],axis=1)
    if use_net: D=pd.concat([D,N[net]],axis=1)
    return D
Y=lambda a,b: (R[f'ob{b}']-R[f'ob{a}']).values/(b-a)
par=dict(n_estimators=350,learning_rate=.03,num_leaves=24,min_child_samples=60,subsample=.7,subsample_freq=1,colsample_bytree=.7,reg_lambda=5,verbose=-1,n_jobs=4)
buildable=(R.prot<.5 if 'prot' in R else N.prot<.5)&(R.lc_water<.5)&(R.steep<.8)
b=buildable.values; print('buildable',b.sum())
# smooth target over the 7-cell neighbourhood to suppress detector noise
def S(v): return sm(v,nb)
res={}
def ev(name,p,y,mask):
    q=p[mask]; z=y[mask]; k=max(1,int(.1*len(q))); top=np.argsort(-q)[:k]
    res[name]=dict(spearman=round(spearmanr(q,z)[0],3),r2=round(1-((q-z)**2).sum()/((z-z.mean())**2).sum(),3),top10_share=round(z[top].sum()/z[z>0].sum() if z.sum() else 0,3),n=int(mask.sum())); print(name,res[name])

Xt=X(2017,2016); Xv=X(2020,2017); Xf=X(2023,2020)
gr=(g.x//10000).astype(int)*1000+(g.y//10000).astype(int)
LG=lambda a,b_: S(np.log(20+R[f'ob{b_}'])-np.log(20+R[f'ob{a}']))/(b_-a)
out={}
for tag,yt,yv in (('count',S(Y(2017,2020)),S(Y(2020,2023))),('pct',LG(2017,2020),LG(2020,2023)),('settled',LG(2017,2020),LG(2020,2023))):
    mask=b&(sm(R.ob2020.values,nb)>{'pct':3,'settled':25}[tag]) if tag!='count' else b
    print('==',tag,mask.sum())
    m=lgb.LGBMRegressor(**par).fit(Xt[mask],yt[mask]); pv=m.predict(Xv); ev(f'{tag}|out_of_time',pv,yv,mask)
    oof=np.zeros(n)
    ii=np.where(mask)[0]
    for a,c in GroupKFold(8).split(ii,ii,gr.values[ii]):
        # spatial AND temporal holdout: train early window elsewhere, test late window here
        mm=lgb.LGBMRegressor(**par).fit(Xt.iloc[ii[a]],yt[ii[a]]); oof[ii[c]]=mm.predict(Xv.iloc[ii[c]])
    ev(f'{tag}|space_and_time',oof,yv,mask)
    ev(f'{tag}|baseline_momentum',(LG(2017,2020) if tag!='count' else Xv.dc_nb.values),yv,mask)
    sg=np.sign(spearmanr(Xt.c_nb.values[mask],yt[mask])[0]); ev(f'{tag}|baseline_density',sg*Xv.c_nb.values,yv,mask)
    imp=pd.Series(m.booster_.feature_importance('gain'),Xt.columns).sort_values(ascending=False); print((imp/imp.sum()).head(8).round(3).to_dict())
    res[tag+'|importance']={k:float(round(v,3)) for k,v in (imp/imp.sum()).head(10).items()}
    q=pd.qcut(pv[mask],10,labels=False,duplicates='drop'); res[tag+'|deciles']=[float(round(yv[mask][q==k].mean(),4)) for k in range(int(q.max())+1)]; print(res[tag+'|deciles'])
    mf=lgb.LGBMRegressor(**par).fit(pd.concat([Xt[mask],Xv[mask]]),np.r_[yt[mask],yv[mask]]); f=mf.predict(Xf); f[~mask]=0
    out['f_'+tag]=f; out['o_'+tag]=yv; out['p_'+tag]=pv
json.dump(res,open('dev_backtest.json','w'),indent=1,default=float)
O=pd.DataFrame(out); O['buildable']=b; O.to_parquet('dev.parquet')
gg=g.assign(f=O.f_pct,fc=O.f_count,place=N.place,c=R.ob2023); gg=gg[(gg.c>20)&b]
print(gg.groupby('place').agg(pct=('f','mean'),cnt=('fc','sum'),c=('c','sum'),k=('c','size')).query('k>4').sort_values('pct',ascending=False).head(25).round(4))
