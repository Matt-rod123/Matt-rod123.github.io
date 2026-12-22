import numpy as np, pandas as pd, rasterio, time, warnings, glob
from rasterio.merge import merge
from scipy.spatial import cKDTree
from pyproj import Transformer
warnings.filterwarnings('ignore'); t0=time.time()
g=pd.read_csv('../../out/grid.csv'); n=len(g)
T=Transformer.from_crs(4326,32620,always_xy=True)
tree=cKDTree(g[['x','y']].values); R=290.0
def cells(lon,lat):
    x,y=T.transform(lon,lat); d,i=tree.query(np.c_[x,y],distance_upper_bound=R,workers=4); return i   # n == miss
def load(f,band=1,step=1):
    with rasterio.open(f) as s:
        a=s.read(band).astype('f4'); tr=s.transform; nd=s.nodata
    if nd is not None: a[a==nd]=np.nan
    a=a[::step,::step]; h,w=a.shape
    lon=tr.c+(np.arange(w)*step+.5)*tr.a; lat=tr.f+(np.arange(h)*step+.5)*tr.e
    k=(lon>-61.96)&(lon<-60.88); q=(lat>10.0)&(lat<10.88); a=a[q][:,k]; lon=lon[k]; lat=lat[q]
    X,Y=np.meshgrid(lon,lat); return a,X.ravel(),Y.ravel()
def agg(v,i,how='sum'):
    m=(i<n)&np.isfinite(v); s=np.bincount(i[m],v[m],n)
    if how=='sum': return s
    c=np.bincount(i[m],minlength=n); return np.where(c>0,s/np.maximum(c,1),np.nan)
F={}
# DEM
dem,tr=merge(['dem_w062.tif','dem_w061.tif'],bounds=(-61.96,10.0,-60.88,10.88))
dem=dem[0]; h,w=dem.shape; lat=tr.f+(np.arange(h)+.5)*tr.e; lon=tr.c+(np.arange(w)+.5)*tr.a
gy,gx=np.gradient(dem,30.9,30.9*np.cos(np.radians(10.4))); slope=np.degrees(np.arctan(np.hypot(gx,gy)))
X,Y=np.meshgrid(lon,lat); i=cells(X.ravel(),Y.ravel()); d=dem.ravel(); s=slope.ravel()
F['elev']=agg(d,i,'mean'); F['slope']=agg(s,i,'mean'); F['steep']=agg((s>15).astype(float),i,'mean')
F['low3']=agg(((d<3)&(d!=0)).astype(float),i,'mean'); F['low5']=agg((d<5).astype(float),i,'mean'); F['sea']=agg((d==0).astype(float),i,'mean')
np.savez_compressed('dem_clip.npz',dem=dem,tr=np.array(tr)[:6]); print('dem',time.time()-t0)
# landcover (10 m, step 2)
a,X,Y=load('clip_wc_n09w063.tif',step=2); i=cells(X,Y); a=a.ravel()
for k,nm in {10:'tree',20:'shrub',30:'grass',40:'crop',50:'built',60:'bare',80:'water',90:'wetland',95:'mangrove'}.items(): F['lc_'+nm]=agg((a==k).astype(float),i,'mean')
print('wc',time.time()-t0)
# forest loss by epoch
a,X,Y=load('clip_hansen_loss.tif'); i=cells(X,Y); a=a.ravel()
for nm,(p,q) in {'loss0110':(1,10),'loss1118':(11,18),'loss1924':(19,24)}.items(): F[nm]=agg(((a>=p)&(a<=q)).astype(float),i,'mean')
# GHSL built surface m2 per 3ss pixel
for y in (1990,2000,2005,2010,2015,2020,2025):
    f=glob.glob(f'ghs_{y}/*.tif')[0]
    with rasterio.open(f) as sr:
        win=rasterio.windows.from_bounds(-61.96,10.0,-60.88,10.88,sr.transform).round_offsets().round_lengths(); a=sr.read(1,window=win).astype('f4'); tt=sr.window_transform(win)
    h,w=a.shape; X,Y=np.meshgrid(tt.c+(np.arange(w)+.5)*tt.a,tt.f+(np.arange(h)+.5)*tt.e); 
    if y==1990: ig=cells(X.ravel(),Y.ravel())
    v=a.ravel(); v[v>60000]=np.nan; F[f'ghs{y}']=agg(v,ig,'mean')/ (92.6*91.1)  # share of land built
print('ghs',time.time()-t0)
for f,y in [('wp1',2000),('wp1',2005),('wp1',2010),('wp1',2015),('wp1',2020),('wp2',2015),('wp2',2020),('wp2',2025),('wp2',2026),('wp2',2030)]:
    a,X,Y=load(f'{f}_{y}.tif'); a[a<0]=np.nan; F[f'{f}_{y}']=agg(a.ravel(),cells(X,Y))
for y in (2016,2017,2018,2019,2020,2021,2022,2023):
    o=np.load(f'ob_{y}.npy'); i=cells(o[:,0].astype(float),o[:,1].astype(float)); F[f'ob{y}']=agg(o[:,2],i); F[f'obh{y}']=agg(o[:,3]*o[:,4],i)/np.maximum(agg(o[:,4],i),1)
    F[f'oba{y}']=agg(o[:,4],i)
print('ob',time.time()-t0)
# nightlights: nearest pixel + 8-neighbour bilinear
for y in (2000,2005,2010,2014,2015,2017,2019,2020,2022,2024):
    with rasterio.open(f'c_ntl_{y}.tif') as sr: a=sr.read(1).astype('f4'); tt=sr.transform
    from scipy.ndimage import map_coordinates
    c=(g.lon-tt.c)/tt.a-.5; r=(g.lat-tt.f)/tt.e-.5; F[f'ntl{y}']=map_coordinates(a,[r,c],order=1,mode='nearest')
for rp in (20,100):
    with rasterio.open(f'flood_rp{rp}.tif') as sr:
        win=rasterio.windows.from_bounds(-61.96,10.0,-60.88,10.88,sr.transform).round_offsets().round_lengths(); a=sr.read(1,window=win).astype('f4'); tt=sr.window_transform(win); nd=sr.nodata
    a[(a==nd)|(a<0)|(a>1000)]=0; a=np.nan_to_num(a); h,w=a.shape; X,Y=np.meshgrid(tt.c+(np.arange(w)+.5)*tt.a,tt.f+(np.arange(h)+.5)*tt.e); i=cells(X.ravel(),Y.ravel()); v=a.ravel()
    F[f'fl{rp}']=agg((v>0.1).astype(float),i,'mean'); F[f'fld{rp}']=agg(v,i,'mean')
F=pd.DataFrame(F); F.to_parquet('../../out/f_raster.parquet'); print(F.describe().T[['mean','50%','max']].round(3).to_string()); print(time.time()-t0)
print('totals ob',[int(F[f'ob{y}'].sum()) for y in range(2016,2024)],'wp',[int(F[c].sum()) for c in F if c.startswith('wp')])
