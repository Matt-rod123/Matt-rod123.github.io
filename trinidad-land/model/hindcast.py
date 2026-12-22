"""Out-of-time test: stand at a cutoff year, use only evidence dated before it, forecast later land prices in real terms."""
import value2 as V, numpy as np, pandas as pd, json
d,XY,F,y,y0,th=V.fit(); X,sd,nm,K=V.build(d,XY,F,th); Ki=np.linalg.inv(K); al=Ki@(y-y0); b=sd**2*(X.T@al); Vb=np.diag(sd**2)-(X*sd**2).T@Ki@(X*sd**2); it,ih=nm.index('trend_real'),nm.index('house_cycle')
# national real land path implied by the fit
ys=np.array([1975,1980,1985,1990,1995,2000,2005,2010,2015,2020,2026.97]); R=np.zeros((len(ys),X.shape[1])); R[:,it]=ys-2026.97; R[:,ih]=V.cyc(ys)
def path_at(R,ys):
    A=(R*sd**2)@X.T+np.exp(2*th[3])*V.tker(ys,d.yr.values); K0=(R*sd**2)@R.T+np.exp(2*th[3])*V.tker(ys,ys); return A@al,K0-A@Ki@A.T
m,S=path_at(R,ys); print('real land path vs 2026 (log):',{int(a):round(q-m[-1],2) for a,q in zip(ys,m)})
gr={}
for a,b_ in ((1975,2026.97),(1985,2026.97),(1995,2026.97),(2005,2026.97),(2010,2026.97),(2015,2026.97),(1995,2005),(1995,2010)):
    i,j=list(ys).index(a),list(ys).index(b_); n=b_-a; g=(m[j]-m[i])/n; s=np.sqrt(S[i,i]+S[j,j]-2*S[i,j])/n; gr[f'{a}-{int(b_)}']=[round(g*100,1),round(s*100,1)]
print('real growth % a year ± 1 sd:',gr)
CI=V.C; out=[]
def run(cut,gap=3,rule='zero'):
    tr=(d.yr<cut).values; te=(d.yr>=cut+gap).values&(d.basis!='x').values
    if te.sum()<8 or tr.sum()<20: return
    D=d[tr].reset_index(drop=True); E=d[te].reset_index(drop=True); hy,hv=V.HY.copy(),V.HV.copy(); keep=hy<cut; V.HY,V.HV=hy[keep],hv[keep]-hv[keep][-1]
    mu,s0=V.mu0,V.sd0; V.mu0,V.sd0=F[tr].mean(0),F[tr].std(0)
    X1,s1,_,K1=V.build(D,XY[tr],F[tr],th); a1=np.linalg.solve(K1,y[tr]-y[tr].mean()); X2,_,_=V.feats(F[te],E.land_class.values,E.area_sqft.values,E.yr.values-2026.97,E.basis.values); XX=X2.copy(); XX[:,it]=cut-2026.97; XX[:,ih]=0
    Q=(XX*s1**2)@X1.T+V.kern(XY[te],XY[tr],th,np.full(te.sum(),float(cut)),D.yr.values)+np.exp(2*th[3])*V.tker(np.full(te.sum(),cut),D.yr.values)+np.exp(2*th[4])*((E.site.values[:,None]==D.site.values[None,:])*np.exp(-np.abs(cut-D.yr.values)/15)[None,:])
    base=y[tr].mean()+Q@a1; v0=(XX**2*s1**2).sum(1)+np.exp(2*th[0])+np.exp(2*th[3])+np.exp(2*th[4])-np.einsum('ij,jk,ik->i',Q,np.linalg.inv(K1),Q)
    V.HY,V.HV=hy,hv; V.mu0,V.sd0=mu,s0; return E,base,v0,y[te],E.yr.values-cut
for cut in (2005,2008,2010,2012,2015):
    r=run(cut)
    if r is None: print(cut,'too few'); continue
    E,base,v0,yt,h=r; e=yt-base; sdf=np.sqrt(v0+np.exp(2*th[1])+.65**2*(1-np.exp(-h/8))+(h*.005)**2+h*.04**2)
    imp=np.sum(e/sdf**2*h)/np.sum(h**2/sdf**2); lots=E.land_class.str.contains('serviced').values
    from scipy.stats import spearmanr
    print(cut,'train',int((d.yr<cut).sum()),'test',len(e),'mean h %.1f'%h.mean(),'| rho %.2f lots rho %.2f'%(spearmanr(base,yt)[0],spearmanr(base[lots],yt[lots])[0]),'| mean err %.2f'%e.mean(),'rmse %.2f'%np.sqrt((e**2).mean()),'| implied real growth %.1f%%/yr'%(imp*100),'| 80%% cover %.2f'%np.mean(abs(e/sdf)<1.2816),'| MdAPE lots %.0f%%'%(100*np.median(abs(np.exp(-e[lots])-1))))
    out.append(dict(cut=cut,train=int((d.yr<cut).sum()),test=len(e),h=round(h.mean(),1),rho=round(spearmanr(base,yt)[0],2),rho_lots=round(spearmanr(base[lots],yt[lots])[0],2),bias=round(e.mean(),2),rmse=round(np.sqrt((e**2).mean()),2),real=round(imp*100,1),cover=round(np.mean(abs(e/sdf)<1.2816),2)))
json.dump(dict(path={int(a):round(q-m[-1],3) for a,q in zip(ys,m)},growth=gr,tests=out,coef={n:[round(q,2),round(s,2)] for n,q,s in zip(nm,b,np.sqrt(np.diag(Vb)))}),open(V.S+'out/hindcast.json','w'),indent=1)

# does anything predict which places outperform? later price error against candidate drivers, clustered bootstrap by 6 km block
C_=pd.read_csv(V.S+'out/cells_all.csv'); rng=np.random.default_rng(1); loc=[]
for cut in (2005,2010,2015):
    E,base,v0,yt,h=run(cut); te=((d.yr>=cut+3)).values; e=yt-base; i=V.tree.query(XY[te])[1]
    # catch-up signal at the cutoff: how far local prices sat below fundamentals
    tr=(d.yr<cut).values; Kt=V.kern(XY[te],XY[tr],th,np.full(te.sum(),float(cut)),d.yr.values[tr]); X0,s0,_,K0=V.build(d[tr].reset_index(drop=True),XY[tr],F[tr],th); gapc=-Kt@np.linalg.solve(K0,y[tr]-y[tr].mean())
    blk=np.round(XY[te][:,0]/6000).astype(int)*10000+np.round(XY[te][:,1]/6000).astype(int); ub=np.unique(blk)
    cand={'catch-up gap':gapc,'building growth forecast':C_.dev.values[i],'observed building growth':C_.og.values[i],'scarcity':C_.sca.values[i],'risk':C_.risk.values[i],'2000-11 population growth':V.CE.popg.values[i]}
    for k,q in cand.items():
        q=(q-q.mean())/q.std(); f=lambda s:np.polyfit(q[s],e[s],1)[0]; s0=f(slice(None)); bs=[f(np.concatenate([np.where(blk==u)[0] for u in rng.choice(ub,len(ub))])) for _ in range(400)]
        lo,hi=np.percentile(bs,[10,90]); loc.append(dict(cut=cut,driver=k,slope=round(s0,2),lo=round(lo,2),hi=round(hi,2))); print(cut,f'{k:28s} {s0:+.2f} log per sd, 80% interval {lo:+.2f} to {hi:+.2f}')
    print('   raw gap sd %.2f'%gapc.std(),'slope on raw gap %.2f'%np.polyfit(gapc,e,1)[0])
j=json.load(open(V.S+'out/hindcast.json')); j['local']=loc; json.dump(j,open(V.S+'out/hindcast.json','w'),indent=1)
