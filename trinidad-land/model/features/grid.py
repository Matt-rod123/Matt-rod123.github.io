import numpy as np, geopandas as gpd, pandas as pd, rasterio, warnings, glob, time
from shapely.geometry import Point, Polygon, box
from shapely.ops import unary_union
from scipy.spatial import cKDTree
from rasterio.merge import merge
warnings.filterwarnings('ignore'); t0=time.time()
D=500.0 # flat-to-flat spacing m
adm=gpd.read_file('v_admin/tto_admin1.geojson').to_crs(32620)
# prefer OSM/Kontur boundaries (finer coast); keep COD names
kb=gpd.read_file('kontur_b.gpkg'); kb=kb[kb.admin_level==4].to_crs(32620)[['name','geometry']]
kb=kb[kb.name!='Tobago']; 
land=gpd.read_file('v_admin/tto_admin0.geojson').to_crs(32620)
cod=adm[adm.adm1_name!='Tobago'][['adm1_name','geometry']]
isl=unary_union(cod.geometry.buffer(0)); 
minx,miny,maxx,maxy=isl.bounds
print('area km2',isl.area/1e6, 'kontur area',kb.area.sum()/1e6)
dx=D; dy=D*np.sqrt(3)/2; P=[]
r=0; y=miny
while y<=maxy+dy:
    x=minx+(dx/2 if r%2 else 0)
    while x<=maxx+dx: P.append((x,y,r,int(round((x-minx)/dx*2)))); x+=dx
    y+=dy; r+=1
P=pd.DataFrame(P,columns=['x','y','row','col'])
g=gpd.GeoDataFrame(P,geometry=gpd.points_from_xy(P.x,P.y),crs=32620)
j=gpd.sjoin(g,cod,how='inner',predicate='within').drop(columns='index_right')
j=j[~j.index.duplicated()].reset_index(drop=True)
# keep the main island + near islets (drop pieces far offshore)
main=max(isl.geoms,key=lambda a:a.area) if isl.geom_type=='MultiPolygon' else isl
j=j[j.within(main.buffer(10))].reset_index(drop=True)
ll=j.to_crs(4326); j['lon']=ll.geometry.x; j['lat']=ll.geometry.y
print(len(j),'cells',time.time()-t0)
j.rename(columns={'adm1_name':'region'},inplace=True)
j.drop(columns='geometry').to_csv('../../out/grid.csv',index=False)
gpd.GeoSeries([main],crs=32620).to_file('../../out/island.gpkg')
print(j.region.value_counts())
