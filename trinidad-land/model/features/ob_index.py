import requests, rasterio, json, os
from rasterio.warp import transform_bounds
from concurrent.futures import ThreadPoolExecutor
os.environ.update(GDAL_DISABLE_READDIR_ON_OPEN='EMPTY_DIR',CPL_VSIL_CURL_ALLOWED_EXTENSIONS='.tif',GDAL_HTTP_MULTIRANGE='YES')
S='https://storage.googleapis.com/storage/v1/b/open-buildings-temporal-data/o'
idx=[]
def info(n):
    u='/vsicurl/https://storage.googleapis.com/open-buildings-temporal-data/'+n
    with rasterio.open(u) as s:
        b=transform_bounds(s.crs,4326,*s.bounds)
        return dict(name=n,b=b,crs=str(s.crs),shape=s.shape,ov=s.overviews(1),desc=s.descriptions,res=s.res,dt=s.dtypes,nod=s.nodata,blk=s.block_shapes[0])
names=[]
for t in ['8c354','8c35c','8c364','8c49c','8c4a4']:
    for y in (2016,2023):
        j=requests.get(S,params={'prefix':f'v1/geotiffs/{t}_{y}_06_30/','maxResults':1000,'fields':'items(name,size)'},timeout=30).json().get('items',[])
        names+=[i['name'] for i in j]
print(len(names))
with ThreadPoolExecutor(16) as ex: idx=list(ex.map(info,names))
B=(-61.95,10.02,-60.88,10.87)
hit=[i for i in idx if not(i['b'][2]<B[0] or i['b'][0]>B[2] or i['b'][3]<B[1] or i['b'][1]>B[3])]
json.dump(hit,open('ob_idx.json','w'))
print(len(hit)); print(hit[0]); 
