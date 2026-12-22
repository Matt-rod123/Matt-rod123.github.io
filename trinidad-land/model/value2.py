"""Land value surface. One Gaussian process: priors on every coefficient + spatial residual + basis-specific noise.
Closed-form leave-one-out and leave-area-out errors. Target: log TT$/sq ft in Dec-2026 dollars (CPI-deflated)."""
import pandas as pd, numpy as np, os, json, warnings, sys
from scipy.spatial import cKDTree
from scipy.optimize import minimize
from scipy.stats import spearmanr
from pyproj import Transformer
warnings.filterwarnings('ignore'); S=__import__('os').path.dirname(__import__('os').path.abspath(__file__))+'/'
g=pd.read_csv(S+'out/grid.csv'); N=pd.read_parquet(S+'out/f_net.parquet'); R=pd.read_parquet(S+'out/f_raster.parquet'); FL=pd.read_parquet(S+'out/f_flood.parquet'); PR=pd.read_parquet(S+'out/f_proj2.parquet')
T=Transformer.from_crs(4326,32620,always_xy=True); P=g[['x','y']].values; tree=cKDTree(P)
nb=tree.query_ball_point(P,2100); sm=lambda v:np.array([np.mean(v[i]) for i in nb])
CE=pd.read_parquet(S+'out/f_census.parquet')
G=pd.DataFrame({'acc':np.log(PR.acc.values+.02),'pos':np.exp(-PR.t_pos.values/25),'dens':np.log1p(sm(R.ob2023.values)),'ntl':np.log1p(sm(R.ntl2024.values)),'shop':np.log1p(N.n2_shop.values),'coast':np.exp(-N.d_coast.values/1500),'flood':FL.flood_sus.values,'slope':np.minimum(R.slope.values,25)/10,'wealth':CE.wealth.values,'sando':np.exp(-PR.t_sando.values/15)})
CPI=None
def cpi():
    d=pd.read_csv(S+'raw/macro.csv'); d=d[(d.indicator=='cpi_index')&(d.is_projection==0)].set_index('year').value.sort_index(); d=d[~d.index.duplicated()]
    last=d.index.max(); 
    for y in range(int(last)+1,2028): d.loc[y]=d.loc[y-1]*1.01     # 2026 inflation about 1%
    return d
C=cpi()
def house():
    h=pd.read_csv(S+'raw/price_history.csv'); h=h[h.series_id=='CBTT_MEDIAN_3BR']; y=h.date.astype(str).str[:4].astype(int).values; v=np.log(h.value.values.astype(float))-np.log(C.loc[y].values/C.loc[2026]); return y+.5,v-v[-1]
HY,HV=house()
cyc=lambda yr:np.interp(yr,HY,HV)
def load():
    D=[]
    for f in ('comps_published.csv','comps_court.csv'):
        p=S+'raw/'+f
        if os.path.exists(p): d=pd.read_csv(p); d['src']=f[6:-4]; D.append(d)
    d=pd.concat(D,ignore_index=True); mt=pd.read_csv(S+'raw/comps_court_meta.csv'); d['q']=''; d['case']=None
    k=d.src=='court'; d.loc[k,'q']=mt.quality.values; d.loc[k,'case']=mt.case_ref.values
    d['basis0']=d.basis; d['basis']=d.basis.replace({'contract_price':'transaction','court_accepted':'transaction','compensation':'valuation'})
    d=d[(d.q!='C')&(d.land_class!='unknown')]                                          # rejected valuations, sitting-tenant prices, disputed deals
    d=d[d.lat.notna()&d.lon.notna()].copy()
    for c in('ttd_per_sqft','area_sqft'): d[c]=pd.to_numeric(d[c],errors='coerce')
    d=d[d.ttd_per_sqft>0]; ds=d.date.astype(str); d['yr']=ds.str[:4].astype(float)+(pd.to_numeric(ds.str[5:7],errors='coerce').fillna(6)-.5)/12
    d=d[d.basis!='government_price']                                                   # administered, not market
    d=d[~(d.place.str.contains('Eden Gardens')&(d.yr>2012)&(d.yr<2013))]                # disputed in litigation
    d=d[~((d.place.str.contains('13 Queen'))&(d.ttd_per_sqft>2000))]                   # unexplained outlier
    d=d[~d.place.str.contains('T&TEC offer|State offer|overpass farmland')]                             # offers contested as too low
    d['site']=pd.factorize(d.lat.round(3).astype(str)+'_'+d.lon.round(3).astype(str))[0]
    return d.reset_index(drop=True)
G_ALL=G; SEL=['acc','pos','dens','coast']; G=G[SEL]   # chosen by leave-area-out score from ten candidate sets (variants.py)
CL=['agricultural','development_acreage','unserviced_residential','commercial','industrial']
def design(d):
    x,y=T.transform(d.lon.values,d.lat.values); XY=np.c_[x,y]; i=tree.query(XY)[1]; nb1=tree.query_ball_point(XY,1500)
    F=np.array([G.values[k if len(k) else [j]].mean(0) for k,j in zip(nb1,i)]); return XY,F
mu0,sd0=None,None
def feats(F,cls,area,t,basis):
    """columns with prior sd on the log scale; reference = serviced 5,000 sq ft lot, transaction, Dec 2026"""
    Z=(F-mu0)/sd0; A=np.log(np.where(np.isfinite(area)&(area>0),area,np.nan)/5000)
    dflt={'agricultural':np.log(40),'development_acreage':np.log(40)}; A=np.array([a if np.isfinite(a) else dflt.get(c,0) for a,c in zip(A,cls)]); A=np.clip(A,-1,6.5)
    cols=[];sd=[];nm=[]
    def add(v,s,n): cols.append(v);sd.append(s);nm.append(n)
    add(np.ones(len(Z)),5,'const')
    for j,c in enumerate(G.columns): add(Z[:,j],PRI[c],c)
    raw=np.isin(cls,['agricultural','development_acreage'])*1.
    for c in CL: add((cls==c)*1.,1.5,c)
    add(raw*Z[:,0],.5,'raw_x_access'); add((1-raw)*A,.25,'size_lot'); add(raw*A,.35,'size_acre')
    add(t,.02,'trend_real'); add(cyc(t+2026.97),.6,'house_cycle'); add(np.isin(basis,['asking'])*1.,.25,'asking'); add((basis=='valuation')*1.,.25,'valuation')
    return np.array(cols).T,np.array(sd),nm
PRI=dict(acc=.5,pos=.4,dens=.4,ntl=.4,shop=.3,coast=.25,flood=.2,slope=.2,wealth=.4,sando=.3)
def noise(d,th): 
    b=d.basis.values; s=np.where(b=='asking',1.,np.where(b=='valuation',1.1,1.)); s=s*np.where(d.src.values=='court',1.1,1.)
    return (np.exp(th[1])*s)**2
def kern(A,B,th,ta,tb):      # local price differences fade: a 1975 sale says little about 2026
    D=np.hypot(A[:,None,0]-B[None,:,0],A[:,None,1]-B[None,:,1]); return np.exp(2*th[0])*np.exp(-D/np.exp(th[2]))*np.exp(-np.abs(np.asarray(ta)[:,None]-np.asarray(tb)[None,:])/20)
def tker(a,b): return np.exp(-np.abs(a[:,None]-b[None,:])/6)
def build(d,XY,F,th):
    X,sd,nm=feats(F,d.land_class.values,d.area_sqft.values,d.yr.values-2026.97,d.basis.values)
    si=d.site.values; tt=d.yr.values; K=X*sd**2@X.T+kern(XY,XY,th,tt,tt)+np.exp(2*th[3])*tker(tt,tt)+np.exp(2*th[4])*(si[:,None]==si[None,:])*np.exp(-np.abs(tt[:,None]-tt[None,:])/15)+np.diag(noise(d,th)); return X,sd,nm,K
def nll(th,d,XY,F,y):
    X,sd,nm,K=build(d,XY,F,th); L=np.linalg.cholesky(K+1e-9*np.eye(len(y))); a=np.linalg.solve(L,y)
    return .5*a@a+np.log(np.diag(L)).sum()+ ((th[0]-np.log(.35))/.5)**2/2+((th[1]-np.log(.35))/.4)**2/2+((th[2]-np.log(4000))/.6)**2/2+((th[3]-np.log(.2))/.5)**2/2+((th[4]-np.log(.35))/.5)**2/2
def fit():
    global mu0,sd0
    d=load(); XY,F=design(d); nb0=F; mu0,sd0=F.mean(0),F.std(0)
    y=np.log(d.ttd_per_sqft.values)-np.log(np.interp(d.yr.values,C.index.values+.5,C.values)/C.loc[2026]); y0=3.9; 
    o=minimize(nll,[np.log(.35),np.log(.35),np.log(4000),np.log(.2),np.log(.35)],args=(d,XY,F,y-y0),method='L-BFGS-B'); th=o.x
    return d,XY,F,y,y0,th
def cv(d,XY,F,y,y0,th,groups):
    X,sd,nm,K=build(d,XY,F,th); m=np.zeros(len(y));s=np.zeros(len(y)); nz=noise(d,th)
    for gr in np.unique(groups):
        te=groups==gr; tr=~te; Ki=np.linalg.inv(K[np.ix_(tr,tr)]); Q=K[np.ix_(te,tr)]
        m[te]=y0+Q@Ki@(y[tr]-y0); s[te]=np.sqrt(np.diag(K[np.ix_(te,te)]-Q@Ki@Q.T))
    return m,s
if __name__=='__main__':
    d,XY,F,y,y0,th=fit(); print(len(d),d.src.value_counts().to_dict(),d.land_class.value_counts().to_dict(),d.basis.value_counts().to_dict()); print('spatial sd, noise sd, range m, time sd, site sd',np.exp(th).round(2))
    X,sd,nm,K=build(d,XY,F,th); Ki=np.linalg.inv(K); b=sd**2*(X.T@Ki@(y-y0)); V=np.diag(sd**2)-(X*sd**2).T@Ki@(X*sd**2)
    for n,q,v in zip(nm,b,np.sqrt(np.diag(V))): print(f'  {n:24s}{q:7.2f} ±{v:.2f}')
    blk=(np.round(XY[:,0]/6000).astype(int)*10000+np.round(XY[:,1]/6000).astype(int))
    site=pd.factorize(d.lat.round(2).astype(str)+d.lon.round(2).astype(str))[0]; new=d.yr.values>=2010
    for n,gp in (('point',np.arange(len(y))),('same-place',site),('6 km block',blk)):
        m,s=cv(d,XY,F,y,y0,th,gp); e=y-m; res=d.land_class.str.contains('serviced').values
        print(n,'2010+ lots: MdAPE %.0f%% n %d |'%(100*np.median(abs(np.exp(m[res&new]-y[res&new])-1)),(res&new).sum()),'groups',len(np.unique(gp)),'R2 %.2f'%(1-(e**2).sum()/((y-y.mean())**2).sum()),'| residential lots: R2 %.2f rho %.2f MdAPE %.0f%% rmse %.2f'%(1-(e[res]**2).sum()/((y[res]-y[res].mean())**2).sum(),spearmanr(m[res],y[res])[0],100*np.median(abs(np.exp(m[res]-y[res])-1)),np.sqrt((e[res]**2).mean())),'| 80%% cover %.2f'%np.mean(abs(e/s)<1.2816))
    m,s=cv(d,XY,F,y,y0,th,site); q=d.assign(z=(y-m)/s,pred=np.exp(m))[['place','date','land_class','area_sqft','ttd_per_sqft','pred','z']]; print(q.reindex(q.z.abs().sort_values(ascending=False).index).head(16).round(2).to_string())
