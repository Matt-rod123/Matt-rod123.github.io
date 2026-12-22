import numpy as np, pandas as pd, geopandas as gpd, warnings, time
from affine import Affine
from rasterio.features import rasterize
from scipy.ndimage import distance_transform_edt, minimum_filter, gaussian_filter
from scipy.spatial import cKDTree
from pyproj import Transformer
warnings.filterwarnings('ignore'); t0=time.time()
z=np.load('dem_clip.npz'); dem=z['dem']; tr=Affine(*z['tr']); h,w=dem.shape
rv=gpd.read_file('rivers.gpkg'); print([c for c in rv.columns if 'UPLAND' in c.upper() or 'dis' in c][:6],len(rv))
up=[c for c in rv.columns if 'UPLAND' in c.upper()][0]; big=rv[rv[up]>15]
ww=gpd.read_file('v_waterways/waterways.gpkg'); ow=ww[ww.waterway.isin(['river','canal'])&ww.geometry.type.str.contains('Line')]
m=rasterize([(x,1) for x in list(big.to_crs(4326).geometry)+list(ow.geometry)],out_shape=(h,w),transform=tr,all_touched=True)
d,(ii,jj)=distance_transform_edt(m==0,return_indices=True)
lo=minimum_filter(dem,3); hand=np.maximum(lo-lo[ii,jj],0); dist=d*30.5
sus=(np.clip(1-hand/5,0,1)*np.clip(1-dist/3000,0,1)); sus[dem<=0]=0
g=pd.read_csv('../../out/grid.csv'); n=len(g); T=Transformer.from_crs(4326,32620,always_xy=True)
X,Y=np.meshgrid(tr.c+(np.arange(w)+.5)*tr.a,tr.f+(np.arange(h)+.5)*tr.e); x,y=T.transform(X.ravel(),Y.ravel())
q,i=cKDTree(g[['x','y']].values).query(np.c_[x,y],distance_upper_bound=290,workers=4); k=i<n
f=np.bincount(i[k],sus.ravel()[k],n)/np.bincount(i[k],minlength=n); pd.DataFrame({'flood_sus':f}).to_parquet('../../out/f_flood.parquet')
print(pd.Series(f).describe())
g['f']=f; g['place']=pd.read_parquet('../../out/f_net.parquet').place
for nm in ['Caroni','Bamboo','Kelly Village','Oropouche','South Oropouche','Barrackpore','Penal','Debe','Sangre Grande','Maraval','Chaguanas','Mayaro','Saint Helena','Woodland','El Socorro','Valencia']:
    s=g[g.place==nm]; print(nm,len(s),round(s.f.mean(),2) if len(s) else None,end=' | ')
print(time.time()-t0)
