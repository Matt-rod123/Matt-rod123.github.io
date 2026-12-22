import value2 as V, numpy as np, pandas as pd, json, subprocess
from scipy.stats import spearmanr, norm
d,XY,F,y,y0,th=V.fit(); X,sd,nm,K0=V.build(d,XY,F,th); C_=pd.read_csv(V.S+'out/cells_all.csv'); i=V.tree.query(XY)[1]; nb=V.tree.query_ball_point(XY,1500); av=lambda v:np.array([np.mean(v[k]) if len(k) else v[j] for k,j in zip(nb,i)])
q=av(C_.sca.values); q=(q-q.mean())/q.std(); t=d.yr.values-2026.97; blk=np.round(XY[:,0]/6000).astype(int)*10000+np.round(XY[:,1]/6000).astype(int)
def g(s):
    Z=np.c_[q,q*t][s]; ps=np.array([.4,.02]); K=K0[np.ix_(s,s)]+Z*ps**2@Z.T; Ki=np.linalg.inv(K); r=y[s]-y0; return (ps**2*(Z.T@Ki@r))[1]*100, np.sqrt((ps**2-ps**4*np.einsum('ij,ik,kj->j',Z,Ki,Z))[1])*100
a=np.ones(len(y),bool); J=[(g(blk!=u)[0],int((blk==u).sum()),d.place[blk==u].iloc[0]) for u in np.unique(blk)]; J.sort()
print('all',g(a),'jackknife by 6 km block: min',J[:3],'max',J[-2:]); print('no asking prices',g((d.basis!='asking').values),'lots only',g(d.land_class.str.contains('serviced').values),'south of 10.6 only',g((d.lat<10.6).values),'court only',g((d.src=='court').values),'published only',g((d.src=='published').values))
out=dict(all=g(a),jack=[J[0][0],J[-1][0]],noask=g((d.basis!='asking').values),lots=g(d.land_class.str.contains('serviced').values),south=g((d.lat<10.6).values))
# independent check: Central Bank registered-house index by ward, four quarters to 2026 Q1, against the model's relative forecast
P=pd.read_csv(V.S+'raw/price_history.csv'); P=P[P.series_id.str.startswith('CBTT_TTRPPI_YOY_')&P.lat.notna()]; w=P.groupby('geography').agg(yoy=('value','median'),lat=('lat','first'),lon=('lon','first')); x,yy=V.T.transform(w.lon.values,w.lat.values)
rel=(C_.dev+C_.sca-C_.risk).values; inv=C_.inv.values==1; w['rel']=[np.average(rel[k][inv[k]],weights=C_.w.values[k][inv[k]])*100 for k in [np.array(j) for j in V.tree.query_ball_point(np.c_[x,yy],4000)]]; w=w[~w.index.str.contains('Tobago|Other')]
print(w.sort_values('rel').round(2).to_string()); r=spearmanr(w.yoy,w.rel); print('ward check rho %.2f p %.2f n %d'%(r[0],r[1],len(w))); out['ward']=[round(r[0],2),round(r[1],2),len(w)]
json.dump(out,open(V.S+'out/robust.json','w'),indent=1,default=float)
