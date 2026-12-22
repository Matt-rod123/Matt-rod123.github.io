import numpy as np, geopandas as gpd, json, warnings
from affine import Affine
from rasterio.warp import reproject, Resampling, calculate_default_transform
from rasterio.features import rasterize
from scipy.ndimage import gaussian_filter
import matplotlib; matplotlib.use('Agg'); from PIL import Image
warnings.filterwarnings('ignore')
z=np.load('dem_clip.npz'); dem=z['dem']; tr=Affine(*z['tr']); h,w=dem.shape
W=2200; dst_tr,dw,dh=calculate_default_transform('EPSG:4326','EPSG:3857',w,h,tr.c,tr.f+h*tr.e,tr.c+w*tr.a,tr.f,dst_width=W,dst_height=int(W*h/w*1.017))
out=np.zeros((dh,dw),'f4'); reproject(dem,out,src_transform=tr,src_crs='EPSG:4326',dst_transform=dst_tr,dst_crs='EPSG:3857',resampling=Resampling.average)
px=dst_tr.a*np.cos(np.radians(10.4)); s=gaussian_filter(out,0.7)
def shade(az,alt,zf):
    gy,gx=np.gradient(s*zf,px); sl=np.arctan(np.hypot(gx,gy)); asp=np.arctan2(-gx,gy); a=np.radians(az); al=np.radians(alt)
    return np.clip(np.sin(al)*np.cos(sl)+np.cos(al)*np.sin(sl)*np.cos(a-np.pi/2-asp+np.pi/2),0,1)
hs=.6*shade(315,40,2.2)+.25*shade(270,55,2)+.15*shade(0,55,2)
kb=gpd.read_file('kontur_b.gpkg'); isl=kb[(kb.admin_level==4)&(kb.name!='Tobago')].to_crs(3857)
mask=rasterize([(x,255) for x in isl.geometry],out_shape=(dh,dw),transform=dst_tr).astype('u1')
v=np.clip((hs-.35)/.55,0,1)
np.savez_compressed('../../out/hill.npz',v=(v*255).astype('u1'),mask=mask,elev=out)
from pyproj import Transformer
T=Transformer.from_crs(3857,4326,always_xy=True); l,b=T.transform(dst_tr.c,dst_tr.f+dh*dst_tr.e); r,t=T.transform(dst_tr.c+dw*dst_tr.a,dst_tr.f)
json.dump([l,b,r,t],open('../../out/hill_bounds.json','w')); print(dw,dh,[l,b,r,t])
Image.fromarray((v*255*(mask>0)).astype('u1')).resize((1000,int(1000*dh/dw))).save('../../out/hill_prev.png')
