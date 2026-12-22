# annual building count / height / presence at ~32 m from Google Open Buildings 2.5D Temporal (CC BY 4.0)
import rasterio, os, sys, json, requests, numpy as np
from concurrent.futures import ThreadPoolExecutor
os.environ.update(GDAL_DISABLE_READDIR_ON_OPEN='EMPTY_DIR',GDAL_HTTP_MAX_RETRY='3',GDAL_HTTP_RETRY_DELAY='1')
from pyproj import Transformer
T=Transformer.from_crs(32620,4326,always_xy=True)
hit=json.load(open('ob_idx.json')); base=[h for h in hit if '_2023_' in h['name']]
S='https://storage.googleapis.com/storage/v1/b/open-buildings-temporal-data/o'
y=int(sys.argv[1])
names=[h['name'].replace('_2023_',f'_{y}_') for h in base]
def rd(n):
    u='/vsicurl/https://storage.googleapis.com/open-buildings-temporal-data/'+n
    for k in range(3):
        try:
            with rasterio.open(u,overview_level=8) as s:
                a=s.read([1,2,3]); r=s.res[0]; tr=s.transform; break
        except Exception as e: err=e
    else: return ('ERR',n,str(err)[:100])
    a=np.where(a==-99,np.nan,a)
    cnt=np.nan_to_num(a[0])*(r/0.5)**2; m=cnt>0.002
    jj,ii=np.where(m); x=tr.c+(ii+.5)*r; yy=tr.f-(jj+.5)*r
    lon,lat=T.transform(x,yy)
    return np.c_[lon,lat,cnt[m],np.nan_to_num(a[1])[m],np.nan_to_num(a[2])[m]*(r**2)].astype('f4')
with ThreadPoolExecutor(12) as ex: out=list(ex.map(rd,names))
bad=[o for o in out if isinstance(o,tuple)]; ok=[o for o in out if not isinstance(o,tuple)]
A=np.vstack(ok); np.save(f'ob_{y}.npy',A); print(y,len(ok),'bad',bad[:2],A.shape,'bldgs',A[:,2].sum())
