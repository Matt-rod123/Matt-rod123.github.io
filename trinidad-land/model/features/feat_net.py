import numpy as np, pandas as pd, geopandas as gpd, warnings, time
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import dijkstra, connected_components
from scipy.spatial import cKDTree
warnings.filterwarnings('ignore'); t0=time.time()
g=pd.read_csv('../../out/grid.csv'); n=len(g); xy=g[['x','y']].values
r=gpd.read_file('v_roads/roads.gpkg'); r=r[r.geometry.type.isin(['LineString','MultiLineString'])].to_crs(32620).explode(index_parts=False)
r=r[r.geometry.centroid.y<1205000]
# inferred typical daytime speeds (km/h) incl. congestion
SP=dict(motorway=65,motorway_link=40,trunk=55,trunk_link=35,primary=38,primary_link=30,secondary=34,secondary_link=28,tertiary=30,tertiary_link=25,unclassified=25,residential=20,living_street=15,service=14,track=9)
FUT=dict(construction=65)
def build(future):
    sp=dict(SP); 
    if future: sp.update(FUT)
    e=[]; 
    for hw,geom in zip(r.highway,r.geometry):
        s=sp.get(hw)
        if s is None: continue
        c=np.asarray(geom.coords)[:,:2]; e.append(np.c_[c[:-1],c[1:],np.full(len(c)-1,s)])
    e=np.vstack(e); k=np.round(np.vstack([e[:,:2],e[:,2:4]]),1)
    u,inv=np.unique(k,axis=0,return_inverse=True); inv=inv.ravel(); m=len(e); a,b=inv[:m],inv[m:]
    d=np.hypot(e[:,0]-e[:,2],e[:,1]-e[:,3]); w=d/(e[:,4]/3.6)/60
    A=coo_matrix((w,(a,b)),shape=(len(u),)*2).tocsr(); return u,A
ctr={'pos':(-61.516,10.652),'sando':(-61.462,10.281),'chag':(-61.411,10.516),'arima':(-61.283,10.637),'piarco':(-61.344,10.597),'ptlisas':(-61.470,10.405),'sgrande':(-61.129,10.587),'ptfortin':(-61.683,10.183),'princes':(-61.381,10.271),'couva':(-61.451,10.421),'trincity':(-61.350,10.632),'mayaro':(-61.011,10.299)}
from pyproj import Transformer
T=Transformer.from_crs(4326,32620,always_xy=True)
def times(future):
    u,A=build(future); nc,lab=connected_components(A,directed=False); big=np.bincount(lab).argmax(); keep=np.where(lab==big)[0]; tr=cKDTree(u[keep])
    d0,i0=tr.query(xy); walk=d0/1000/12*60  # off-road access at 12 km/h
    out={}
    for k,(lo,la) in ctr.items():
        s=keep[tr.query(T.transform(lo,la))[1]]; D=dijkstra(A,directed=False,indices=s); out[k]=D[keep][i0]+walk
    return pd.DataFrame(out),d0
now,d_road=times(False); fut,_=times(True); print('net',time.time()-t0)
F=now.add_prefix('t_').join(fut.add_prefix('tf_')); F['d_road']=d_road
def dens(cls):
    pts=[]
    for ge in r[r.highway.isin(cls)].geometry:
        L=ge.length; k=max(1,int(L//50)); pts+= [ge.interpolate((i+.5)/k,normalized=True).coords[0]+(L/k,) for i in range(k)]
    return np.array(pts)
allp=dens(['motorway','trunk','primary','secondary','tertiary','residential','unclassified','living_street'])
tg=cKDTree(xy); dd,ii=tg.query(allp[:,:2],distance_upper_bound=290); m=ii<n; F['road_km']=np.bincount(ii[m],allp[m,2],n)/1000
for nm,cl in {'d_mway':['motorway','trunk'],'d_main':['primary','motorway','trunk','secondary']}.items(): F[nm]=cKDTree(dens(cl)[:,:2]).query(xy)[0]
jn=r[r.highway.isin(['motorway_link','trunk_link'])]; F['d_ramp']=cKDTree(np.array([c for ge in jn.geometry for c in ge.coords])[:,:2]).query(xy)[0]
con=r[(r.highway=='construction')&(r.length>500)]; F['d_constr']=cKDTree(np.vstack([np.asarray(ge.coords)[:,:2] for ge in con.geometry])).query(xy)[0]
def pts(f): 
    q=gpd.read_file(f).to_crs(32620); q['geometry']=q.geometry.centroid; q=q[q.geometry.y<1205000]; return q
for nm,f in dict(sch='education_facilities',hea='health_facilities',poi='points_of_interest',fin='financial_services').items():
    q=pts(f'v_{f}/{f}.gpkg'); c=np.c_[q.geometry.x,q.geometry.y]; t=cKDTree(c)
    F['d_'+nm]=t.query(xy)[0]; F['n2_'+nm]=[len(z) for z in t.query_ball_point(xy,2000)]
    if nm=='poi':
        sh=q[q['shop'].notna()|q['amenity'].isin(['restaurant','fast_food','cafe','bank','pharmacy','fuel','marketplace'])]; t2=cKDTree(np.c_[sh.geometry.x,sh.geometry.y]); F['n2_shop']=[len(z) for z in t2.query_ball_point(xy,2000)]
G=gpd.GeoDataFrame(g,geometry=gpd.points_from_xy(g.x,g.y),crs=32620)
hexb=G.copy(); hexb['geometry']=G.buffer(250)
w=gpd.read_file('wdpca.geojson').to_crs(32620); print(w[[c for c in w.columns if c.upper() in('NAME','NAME_ENG','DESIG_ENG','IUCN_CAT','REP_AREA','STATUS')]].to_string()[:3500])
w['geometry']=w.buffer(0); from shapely.ops import unary_union
U=unary_union(w.geometry); import shapely; shapely.prepare(U); F['prot']=shapely.area(shapely.intersection(hexb.geometry.values,U))/hexb.area.values
isl=gpd.read_file('../../out/island.gpkg'); F['d_coast']=shapely.distance(G.geometry.values,isl.geometry.iloc[0].exterior)
fa=gpd.read_file('faults.geojson',bbox=(-62.5,9.8,-60.5,11.2)).to_crs(32620); print(fa[['name','slip_type']].to_string()); F['d_fault']=shapely.distance(G.geometry.values,unary_union(fa.geometry))
pp=gpd.read_file('v_populated_places/populated_places.gpkg'); pp=pp[pp.place.notna()].to_crs(32620); pp['geometry']=pp.geometry.centroid; pp=pp[pp.geometry.y<1205000]
pp=pp[pp.name.notna()]; tp=cKDTree(np.c_[pp.geometry.x,pp.geometry.y]); d,i=tp.query(xy); F['place']=pp.name.values[i]; F['d_place']=d
pl=pp.to_crs(4326); pd.DataFrame(dict(name=pp.name.values,place=pp.place.values,lon=pl.geometry.x.values,lat=pl.geometry.y.values)).to_csv('../../out/places.csv',index=False)
F.to_parquet('../../out/f_net.parquet'); print(F.describe().T[['mean','50%','max']].round(2).to_string()); print(time.time()-t0)
