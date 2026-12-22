"""2011 census community measures -> grid (distance-weighted mean of the 5 nearest located communities)."""
import pandas as pd,numpy as np
from scipy.spatial import cKDTree
from pyproj import Transformer
S='work/'; g=pd.read_csv(S+'out/grid.csv'); T=Transformer.from_crs(4326,32620,always_xy=True)
d=pd.read_csv(S+'raw/demographics.csv'); d=d[(d.level!='municipality')&d.lat.notna()&(d.population>150)].copy()
c={'ac':'pct_hh_air_conditioner_2011','deg':'pct_degree_or_higher_2011','car':'pct_hh_private_vehicle_2011','newb':'pct_dwellings_built_2000_2010','popg':'pct_change_2000_2011','hflood':'pct_hh_flooding_problem_2011','squat':'pct_owner_occupiers_land_squatted_2011','eros':'pct_hh_soil_erosion_problem_2011'}
x,y=T.transform(d.lon.values,d.lat.values); t=cKDTree(np.c_[x,y]); D,i=t.query(g[['x','y']].values,k=5); w=1/(D+400)**2
o=pd.DataFrame({k:(lambda v:np.nansum(w*np.where(np.isfinite(v[i]),v[i],np.nan),1)/np.nansum(w*np.isfinite(v[i]),1))(pd.to_numeric(d[c[k]],errors='coerce').clip(-60,150).values) for k in c}); o['d_comm']=D[:,0]
z=lambda v:(v-np.nanmean(v))/np.nanstd(v); o['wealth']=(z(np.sqrt(o.ac))+z(np.sqrt(o.deg))+z(o.car))/3
o.fillna(o.median()).to_parquet(S+'out/f_census.parquet'); print(len(d),o.describe().round(1).to_string()); print(np.corrcoef(o[['ac','deg','car']].T).round(2))
