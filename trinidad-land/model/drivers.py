"""Growth drivers estimated from the full 1968-2026 land evidence: each driver enters as a level effect and as driver x time.
The interaction is the extra real growth, log points a year, per standard deviation of the driver."""
import value2 as V, numpy as np, pandas as pd, json
d,XY,F,y,y0,th=V.fit(); X,sd,nm,K0=V.build(d,XY,F,th); C_=pd.read_csv(V.S+'out/cells_all.csv'); i=V.tree.query(XY)[1]; inv=C_.inv.values==1
nb=V.tree.query_ball_point(XY,1500); av=lambda v:np.array([np.mean(v[k]) if len(k) else v[j] for k,j in zip(nb,i)])
Q={'building growth forecast':C_.dev.values,'observed building growth':C_.og.values,'scarcity':C_.sca.values,'flood, coast, crime risk':C_.risk.values,'2000-11 population growth':V.CE.popg.values,'access to jobs':V.G.acc.values,'closeness to Port of Spain':V.G.pos.values,'affluence 2011':V.CE.wealth.values}
acc_=np.clip(V.PR.acc.values/np.percentile(V.PR.acc.values[inv],60),0,1); sz=(C_.sca.values/.0025); Q['scarcity where there is demand']=sz*acc_; Q['scarcity, positive part x demand']=np.clip(sz,-1,None)*acc_
z={k:(av(v)-av(v).mean())/av(v).std() for k,v in Q.items()}; t=d.yr.values-2026.97; blk=np.round(XY[:,0]/6000).astype(int)*10000+np.round(XY[:,1]/6000).astype(int)
def post(cols,since=1900,lvl=.4,gr=.02):
    s=d.yr.values>=since; Z=np.column_stack([z[c] for c in cols]+[z[c]*t for c in cols])[s]; ps=np.r_[np.full(len(cols),lvl),np.full(len(cols),gr)]
    A=K0[np.ix_(s,s)]; K=A+Z*ps**2@Z.T; Ki=np.linalg.inv(K); r=y[s]-y0; m=ps**2*(Z.T@Ki@r); Vv=np.diag(ps**2)-(Z*ps**2).T@Ki@(Z*ps**2); L=np.linalg.slogdet(K)[1]; L0=np.linalg.slogdet(A)[1]
    return m,np.sqrt(np.diag(Vv)),-.5*(r@Ki@r+L)+.5*(r@np.linalg.solve(A,r)+L0)
out={}
for since in (1900,1990,2000):
    print('evidence since',since,'n',int((d.yr>=since).sum()))
    for k in z:
        m,s,be=post([k],since); print(f'  {k:28s} growth {m[1]*100:+.2f}% a yr per sd ± {s[1]*100:.2f}  (level {m[0]:+.2f} ± {s[0]:.2f})  log Bayes factor {be:+.1f}'); out[f'{k}|{since}']=[round(m[1]*100,2),round(s[1]*100,2),round(m[0],2),round(be,1)]
cs=['building growth forecast','scarcity','flood, coast, crime risk','closeness to Port of Spain']; m,s,be=post(cs); print('joint'); 
for a,c in enumerate(cs): print(f'  {c:28s} {m[len(cs)+a]*100:+.2f} ± {s[len(cs)+a]*100:.2f}')
out['joint']={c:[round(m[len(cs)+a]*100,2),round(s[len(cs)+a]*100,2)] for a,c in enumerate(cs)}
print('sd at evidence points in grid sd units',{k:round(av(Q[k]).std()/np.average((Q[k][inv]-np.average(Q[k][inv],weights=C_.w.values[inv]))**2,weights=C_.w.values[inv])**.5,2) for k in Q})
for cs2 in (['scarcity where there is demand','building growth forecast','flood, coast, crime risk'],):
    m,s,be=post(cs2); print('joint2',[(c,round(m[3+a]*100,2),round(s[3+a]*100,2)) for a,c in enumerate(cs2)],round(be,1)); out['joint2']={c:[round(m[3+a]*100,2),round(s[3+a]*100,2)] for a,c in enumerate(cs2)}
print('corr',np.corrcoef([z[c] for c in cs]).round(2)); json.dump(out,open(V.S+'out/drivers.json','w'),indent=1)
