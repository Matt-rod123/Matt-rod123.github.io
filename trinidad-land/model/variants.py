import value2 as V, numpy as np, pandas as pd
base=dict(V.PRI); full=V.G_ALL.copy()
sets={'full':list(full.columns),'no wealth':[c for c in full if c!='wealth'],'no sando':[c for c in full if c!='sando'],'no wealth/sando':[c for c in full if c not in('wealth','sando')],'lean(acc,pos,dens,coast,wealth,sando)':['acc','pos','dens','coast','wealth','sando'],'lean(acc,pos,dens,coast)':['acc','pos','dens','coast'],'acc only':['acc'],'pos,sando,dens,wealth,coast,slope':['pos','sando','dens','wealth','coast','slope'],'acc,pos,shop,dens':['acc','pos','dens','shop'],'no spatial feats':['flood']}
for n,cs in sets.items():
    V.G=full[cs]; V.PRI={c:base[c] for c in cs}
    d,XY,F,y,y0,th=V.fit(); blk=(np.round(XY[:,0]/6000).astype(int)*10000+np.round(XY[:,1]/6000).astype(int))
    site=pd.factorize(d.lat.round(2).astype(str)+d.lon.round(2).astype(str))[0]; r=d.land_class.str.contains('serviced').values; out=[]; r=r&(d.yr.values>=2010)
    for gp in (site,blk):
        m,s=V.cv(d,XY,F,y,y0,th,gp); e=y-m; ls=(-.5*(e/s)**2-np.log(s)).mean(); out+= ['ls %.2f R2 %.2f lots R2 %.2f MdAPE %2.0f%%'%(ls,1-(e**2).sum()/((y-y.mean())**2).sum(),1-(e[r]**2).sum()/((y[r]-y[r].mean())**2).sum(),100*np.median(abs(np.exp(-e[r])-1)))]
    print(f'{n:40s}',' | '.join(out),np.exp(th).round(2))
