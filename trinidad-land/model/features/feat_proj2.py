"""Travel-time gains per future road. Roads OSM still tags 'construction' but that are open are treated as open."""
import numpy as np, pandas as pd, geopandas as gpd, warnings, json, time
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import dijkstra, connected_components
from scipy.spatial import cKDTree
from pyproj import Transformer
warnings.filterwarnings('ignore'); t0=time.time()
S='work/'
g=pd.read_csv(S+'out/grid.csv'); xy=g[['x','y']].values
r=gpd.read_file(S+'raw/geo/v_roads/roads.gpkg'); r=r[r.geometry.type.isin(['LineString','MultiLineString'])].to_crs(32620).explode(index_parts=False)
r=r[r.geometry.centroid.y<1205000]; T=Transformer.from_crs(4326,32620,always_xy=True)
SP=dict(motorway=65,motorway_link=40,trunk=55,trunk_link=35,primary=38,primary_link=30,secondary=34,secondary_link=28,tertiary=30,tertiary_link=25,unclassified=25,residential=20,living_street=15,service=14,track=9)
cen=gpd.GeoSeries(r.geometry.centroid,crs=32620).to_crs(4326); lon,lat=cen.x.values,cen.y.values; con=(r.highway=='construction').values
debe=con&(lon>-61.549)&(lon<-61.455)&(lat<10.2075)&(lat>10.15)      # Debe-Mon Desir leg, not built
print('unbuilt Debe-Mon Desir km (both carriageways + links):',round(r.length[debe].sum()/1000,1),'| treated as open km:',round(r.length[con&~debe].sum()/1000,1))
def edges(mask,speed=None):
    e=[]
    for hw,geom,m in zip(r.highway,r.geometry,mask):
        if not m: continue
        s=speed or SP.get(hw)
        if s is None: continue
        c=np.asarray(geom.coords)[:,:2]; e.append(np.c_[c[:-1],c[1:],np.full(len(c)-1,s)])
    return np.vstack(e)
base=np.vstack([edges(~con),edges(con&~debe,65)])
bn=np.unique(np.vstack([base[:,:2],base[:,2:4]]),axis=0); bt=cKDTree(bn)
maj=np.vstack([edges(r.highway.isin(['motorway','trunk','primary','secondary','tertiary']).values)]); mn=np.unique(maj[:,:2],axis=0); mt=cKDTree(mn)
def line(coords,s=65):   # hand-drawn line: junction at each vertex, linked to nearest main road
    p=np.array([T.transform(*c) for c in coords]); e=[np.c_[p[:-1],p[1:],np.full(len(p)-1,s)]]
    j=mn[mt.query(p)[1]]; e.append(np.c_[p,j,np.full(len(p),35)]); return np.vstack(e)
C={c['id']:c for c in json.load(open(S+'raw/catalysts.json'))}
L=lambda i:line(C[i]['coords'])
OPT={'debe':edges(debe,65),'may1':L('road_sfm_seg1'),'may23':np.vstack([L('road_sfm_seg1'),L('road_sfm_seg2'),L('road_sfm_seg3')]),'manz':L('road_crh_manzanilla')}
ctr={'pos':(-61.516,10.652),'sando':(-61.462,10.281),'chag':(-61.411,10.516),'arima':(-61.283,10.637),'piarco':(-61.344,10.597),'ptlisas':(-61.470,10.405)}
W={'pos':1.0,'sando':.45,'chag':.5,'ptlisas':.25,'piarco':.3,'arima':.3}
def times(e):
    k=np.round(np.vstack([e[:,:2],e[:,2:4]]),1); u,inv=np.unique(k,axis=0,return_inverse=True); inv=inv.ravel(); m=len(e)
    w=np.hypot(e[:,0]-e[:,2],e[:,1]-e[:,3])/(e[:,4]/3.6)/60+1e-6
    A=coo_matrix((w,(inv[:m],inv[m:])),shape=(len(u),)*2).tocsr()
    nc,lab=connected_components(A,directed=False); keep=np.where(lab==np.bincount(lab).argmax())[0]; tr=cKDTree(u[keep]); d0,i0=tr.query(xy); out={}
    for q,(lo,la) in ctr.items():
        s=keep[tr.query(T.transform(lo,la))[1]]; out[q]=dijkstra(A,directed=False,indices=s)[keep][i0]+d0/1000/12*60
    return pd.DataFrame(out)
pot=lambda D:sum(w*np.exp(-D[k]/30) for k,w in W.items())
now=times(base); F=pd.DataFrame({'acc':pot(now)}); 
for q in ctr: F['t_'+q]=now[q]
pl=pd.read_parquet(S+'out/f_area.parquet').area_id.values; an=pd.read_csv(S+'out/areas.csv').area.values
prev=None
for k,e in OPT.items():
    D=times(np.vstack([base,e])); a=pot(D); F['x_'+k]=np.log(a+.02)-np.log(F.acc+.02); F['sv_'+k]=(now-D[now.columns]).max(axis=1)
    q=F.groupby(pl)['x_'+k].mean().sort_values(ascending=False).head(8); print(k,{an[i]:round(v,3) for i,v in q.items()},'min',F['x_'+k].min().round(4))
F['x_may23']=np.maximum(F.x_may23-F.x_may1,0)   # increment over segment 1
F.to_parquet(S+'out/f_proj2.parquet'); print(F.describe().round(3).to_string(),round(time.time()-t0))
