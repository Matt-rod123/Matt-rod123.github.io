"""Builds site/data/{cells.csv,meta.json,evidence.json} from the feature tables, the value model and the project list."""
import sys; sys.path.insert(0,__import__('os').path.dirname(__import__('os').path.abspath(__file__))+'/')
import value2 as V, numpy as np, pandas as pd, json, math
from scipy.spatial import cKDTree
S=V.S; g=V.g; n=len(g); P=V.P; tree=V.tree; R=V.R; N=V.N; PR=V.PR; FL=V.FL.flood_sus.values; CE=V.CE
DV=pd.read_parquet(S+'out/dev.parquet'); FA=pd.read_parquet(S+'out/f_area.parquet'); AR=pd.read_csv(S+'out/areas.csv')
z=lambda v:(v-np.nanmean(v))/np.nanstd(v)
def near(r): 
    nb=tree.query_ball_point(P,r); return lambda v,w=None:np.array([np.average(v[i],weights=None if w is None else w[i]+1e-9) for i in nb])
s15,s2,s5=near(1500),near(2100),near(5000)

# ---------- 1. value surface
d,XY,F,y,y0,th=V.fit(); X,sd,nm,K=V.build(d,XY,F,th); Ki=np.linalg.inv(K); al=Ki@(y-y0)
Fg=np.column_stack([s15(V.G[c].values) for c in V.G.columns])
def pred(cls,area,resid=True):
    m=n; Xg,_,_=V.feats(Fg,np.array([cls]*m),np.full(m,area),np.zeros(m),np.array(['transaction']*m))
    A=(Xg*sd**2)@X.T; Q=A+(V.kern(P,XY,th,np.full(len(P),2026.97),d.yr.values) if resid else 0); mu=y0+Q@al
    return mu,(Xg,Q)
lv,(Xg,Q)=pred('serviced_residential',5000.); fund,_=pred('serviced_residential',5000.,False)
var=(Xg**2*sd**2).sum(1)+np.exp(2*th[0])-np.einsum('ij,jk,ik->i',Q,Ki,Q); sdv=np.sqrt(np.maximum(var,1e-6))
dv,_=pred('development_acreage',217800.); ag,_=pred('agricultural',217800.)
gap=fund-lv                                                       # >0: evidence sits below what fundamentals support (already shrunk by the model)
C26=1.0; v=np.exp(lv)
b=sd**2*(X.T@al); coef=dict(zip(nm,b)); beta_acc=coef['acc']/V.sd0[list(V.G.columns).index('acc')]
# single-variable access elasticity = upper bound (absorbs everything that travels with access)
G0,P0=V.G,V.PRI; V.G=V.G[['acc']]; V.PRI={'acc':.5}; F1=F[:,[list(G0.columns).index('acc')]]; m0,s0=V.mu0,V.sd0; V.mu0,V.sd0=F1.mean(0),F1.std(0)
X1,sd1,nm1,K1=V.build(d,XY,F1,th); b1=sd1**2*(X1.T@np.linalg.solve(K1,y-y0)); beta_hi=b1[1]/V.sd0[0]; V.G,V.PRI,V.mu0,V.sd0=G0,P0,m0,s0
BETA=round((beta_acc+beta_hi)/2,2); print('access elasticity: with controls %.2f, alone %.2f, used %.2f'%(beta_acc,beta_hi,BETA))

# ---------- 2. masks and weights
E=R.elev.values; build=DV.buildable.values
wat=R.lc_water.values if 'lc_water' in R else np.zeros(n); man=sum(R[c].values for c in R.columns if c in('lc_mangrove','lc_wetland'))
inv=(N.prot.values<.5)&(wat<.5)&(man<.5)&(R.steep.values<.8)&(N.d_road.values<1500)
bc=s15(R.ob2023.values); og=np.where(s15(R.ob2016.values)>.5,(s15(R.ob2023.values)+.5)/(s15(R.ob2016.values)+.5),1)**(1/7)-1
w=np.log1p(R.wp2_2025.values.clip(0) if 'wp2_2025' in R else R.wp2_2030.values.clip(0))+.3

# ---------- 3. drivers, log points a year, zero-mean over investable land (population weighted)
fs=s2(DV.f_settled.values); dev_raw=-np.clip(fs,*np.nanpercentile(fs[inv],[1,99]))      # faster building nearby = more supply = slower price growth
crop=sum(R[c].values for c in R.columns if c in('lc_grass','lc_shrub','lc_crop','lc_bare')); tree_=R.lc_tree.values if 'lc_tree' in R else 0
free=np.where(inv&(R.steep.values<.3)&(FL<.75),crop+.5*tree_,0); fr5=s5(free); demand=np.clip(PR.acc.values/np.percentile(PR.acc.values[inv],60),0,1); sca_raw=np.clip(-z(np.log(fr5+.03)),-2.5,2.5)*demand     # scarcity only matters where people want to live
# flood: terrain index x reported flooding; coast: near the shore on retreating coasts; crime: division murder rate
fl=np.clip(.6*FL+.4*np.clip(CE.hflood.values/40,0,1),0,1)
ra=pd.read_csv(S+'raw/risk_areas.csv'); er=ra[ra.metric.str.contains('retreat|named_sig')&ra.lat.notna()]; ex,ey=V.T.transform(er.lon.values,er.lat.values); er_v=np.where(er.metric.str.contains('named'),1,np.clip(er.value,0,3)); 
de,ie=cKDTree(np.c_[ex,ey]).query(P); coast=np.exp(-N.d_coast.values/300)*np.exp(-(de/5000)**2)*er_v[ie]
import re
pl=pd.read_csv(S+'out/places.csv'); nmc=[c for c in pl.columns if c.lower() in('name','place')][0]; loc={str(a).lower():(o,l) for a,o,l in zip(pl[nmc],pl.lon,pl.lat)}; loc.update({a.lower():(o,l) for a,o,l in zip(AR.area,AR.lon,AR.lat)})
AL={'besson street':(-61.506,10.650),'central (st vincent st)':(-61.512,10.650),'st clair':(-61.520,10.669),'st barbs':(-61.495,10.655),'four roads':(-61.553,10.700),'west end':(-61.545,10.685),'st margaret\'s (claxton bay)':(-61.458,10.357),'st mary\'s':(-61.430,10.130),'tableland':(-61.265,10.270),'brasso':(-61.300,10.390),'mon repos':(-61.450,10.280),'oropouche':(-61.525,10.220),'cap-de-ville':(-61.708,10.150),'guapo':(-61.660,10.190),'malabar':(-61.270,10.620),'la horquetta':(-61.290,10.610),'maloney':(-61.330,10.625),'pinto':(-61.270,10.640),'maracas st joseph':(-61.405,10.690),'maracas bay':(-61.436,10.757),'santa cruz':(-61.470,10.715),'barataria':(-61.460,10.650),'morvant':(-61.475,10.655),'san juan':(-61.449,10.652),'moruga':(-61.280,10.090),'marabella':(-61.446,10.306),'siparia':(-61.507,10.140)}
mu_=ra[(ra.metric=='murders_reported')&ra.year.between(2021,2025)&~ra.area.str.contains('Tobago')]; rate5=mu_.groupby('area').value.mean(); st=[];sd_=[]
for a,note in mu_.drop_duplicates('area')[['area','note']].values:
    for q in re.sub(r'.*stations:','',note).split(';'):
        q=q.strip().lower(); q=q.split(', and')[0]
        c=AL.get(q) or loc.get(q)
        if c: st.append(V.T.transform(*c)); sd_.append(a)
        elif 'others' not in q: print('station not located:',q)
pop=R.wp2_2025.values.clip(0) if 'wp2_2025' in R else R.wp2_2030.values.clip(0); div=np.array(sd_)[cKDTree(np.array(st)).query(P)[1]]
dp=pd.Series(pop).groupby(div).sum(); dr=(rate5/dp*1e5); print('murders per 100k, 2021-25 mean, divisions inferred from nearest station:',dr.round(0).to_dict(),'pop',int(pop.sum()))
crime=np.log(pd.Series(div).map(dr).values); crime=s5(crime)
risk_raw=.55*z(fl)+.45*z(crime)*.6+.9*coast
wm=lambda v:np.average(v[inv],weights=w[inv])
sdm=lambda v:math.sqrt(np.average((v[inv]-wm(v))**2,weights=w[inv]))
# one standard deviation, log points a year. From drivers.py (177 dated prices), cut to the weakest jackknife value in robust.py
SZ=dict(dev=.0025,sca=.0030,risk=.0010)
sc=lambda v,s:np.clip((v-wm(v))/sdm(v),-2,2)*s
dev,sca,risk=sc(dev_raw,SZ['dev']),sc(sca_raw,SZ['sca']),sc(risk_raw,SZ['risk'])

# ---------- 4. approval odds and raw acreage price
settled=np.clip(s2(R.ob2023.values)/np.nanpercentile(s2(R.ob2023.values)[inv],80),0,1); logit=-1.05+2.1*settled-1.6*np.clip(FL-.35,0,1)-2.2*np.clip(R.slope.values/20-.3,0,1.2)+.5*np.exp(-N.d_main.values/800)-1.2*np.clip(N.prot.values,0,1)
ap=1/(1+np.exp(-logit)); lraw=np.log(ap*np.exp(dv)+(1-ap)*np.exp(ag))     # raw price already contains the market's odds of conversion

# ---------- 5. evidence density
dist=np.hypot(P[:,None,0]-XY[None,:,0],P[:,None,1]-XY[None,:,1]); qb=d.basis.map({'transaction':1.3,'auction':1.2,'valuation':1.,'asking':.8}).values*np.exp(-(2026.97-d.yr.values).clip(0)/18)
wl=CE.wealth.values; i0=tree.query(XY)[1]; qb=qb*np.where(d.land_class.isin(['commercial','industrial']),.35,np.where(d.land_class=='agricultural',.6,1.))
sim=np.exp(-.5*((wl[:,None]-wl[i0][None,:])/.8)**2)                  # evidence from a much richer or poorer place counts for little
ne=(np.exp(-.5*(dist/3000)**2)*sim*qb).sum(1); cf=100*(1-np.exp(-ne/1.5))*np.clip(1.25-sdv,.55,1)*np.where(R.slope.values>18,.7,1)

# ---------- 6. projects
J={c['id']:c for c in json.load(open(S+'raw/catalysts.json'))}
def K_(i,short,cat,p,yr,eff=None,r=None,road=None,name=None,ids=None,why='',pts=None):
    j=J[i]; q=pts or [c for k in (ids or [i]) for c in J[k]['coords']]
    o=dict(id=i,name=name or j['name'],short=short,cat=cat,status=j['status'].replace('_',' ').capitalize(),p=p,yr=yr,pts=[[round(a,4),round(b_,4)] for a,b_ in q],why=why,src=[s if isinstance(s,str) else s.get('url','') for s in (j['sources'] or [])][:2])
    if road is None: o.update(eff=eff,r=r)
    else: o.update(road=road,beta=BETA)
    return o
CAT=[
 K_('road_pf_debe_mondesir','Debe to Mon Desir highway','road',.25,9,road=0,name='Debe to Mon Desir highway (unbuilt leg)',why='The 2027 budget speech promised to fix it, but the capital programme shows no construction money.'),
 K_('road_sfm_seg1','San Fernando to Princes Town highway','road',.35,6,road=1,name='San Fernando to Princes Town highway',why='About 11 km. Interest invited 16 December 2026, closing 4 February 2027. Unfunded; needs private finance.'),
 K_('road_sfm_seg2','Princes Town to Mayaro highway','road',.12,11,road=2,name='Princes Town to Mayaro highway',ids=['road_sfm_seg2','road_sfm_seg3'],why='About 53 km in the same request for interest. Unfunded, and a stage behind the first leg.'),
 K_('road_crh_manzanilla','Sangre Grande to Manzanilla highway','road',.12,11,road=3,name='Sangre Grande to Manzanilla highway',why='Absent from the 2027 capital programme.'),
 K_('road_crh_p1','Cumuto to Sangre Grande highway','road',.9,-1.7,eff=.06,r=5,name='Cumuto to Sangre Grande highway (open)',why='Opened April 2025. The effect shown is what I assume is not yet in prices.'),
 K_('road_pf_vance_dunlop','Point Fortin highway','road',.9,-3.2,eff=.03,r=3.5,name='Mon Desir to Point Fortin highway (open)',ids=['road_pf_mondesir_labrea','road_pf_vance_dunlop'],why='Opened September and October 2023. Mostly priced.'),
 K_('road_chaguanas_ring','Chaguanas ring road','road',.3,8,eff=.07,r=4,why='TT$20 million for surveys and design only.'),
 K_('edu_uwi_debe','UWI Debe campus','urban',.5,3,eff=.06,r=3,why='TT$60 million in the 2027 programme. Built but not open.'),
 K_('ind_debe_sez','Debe special economic zone','industry',.15,7,eff=.10,r=4,why='Non-binding data-centre agreements signed July 2026. No designation order found.'),
 K_('ind_ptl_expansion','Point Lisas expansion','industry',.25,8,eff=.08,r=4,why='500 acres announced. Depends on gas supply.'),
 K_('ind_steel','Point Lisas steel restart','industry',.3,3,eff=.04,r=4,why='US$250 million first phase promised in the budget speech. No construction start verified.'),
 K_('en_nutrien','Point Lisas plant closures','energy',.6,0,eff=-.08,r=6,name='Point Lisas plant closures become permanent',why='Nutrien closed indefinitely in October 2026; Methanex is idle.'),
 K_('en_refinery','Refinery restart','energy',.2,5,eff=.08,r=5,why='Closed since November 2018. Operator prequalification opened 14 December 2026.'),
 K_('ind_phoenix_park','Phoenix Park estate','industry',.9,-2.9,eff=.03,r=4,name='Phoenix Park Industrial Estate (open)',why='Opened January 2024.'),
 K_('ind_labidco','La Brea industrial estate','industry',.2,5,eff=.06,r=4,why='Government is considering a sale.'),
 K_('ind_tamana_park','Tamana InTech Park and UTT','industry',.5,3,eff=.05,r=4,why='TT$50 million for the university campus in the 2027 programme.'),
 K_('port_galeota','Galeota port and Manatee base','energy',.5,2,eff=.05,r=7,why='Port upgrade named in the 2025 blueprint, no funded contract verified. Manatee first gas is due in late 2027.'),
 K_('port_toco','Toco port','road',.05,13,eff=.15,r=6,why='Absent from the 2027 capital programme.'),
 K_('urb_invaders','Invaders Bay','urban',.5,5,eff=.07,r=2.5,why='TT$1.75 billion, named developer, sod turned November 2026. Construction due from mid-2027.'),
 K_('port_pos','Port of Spain port city','urban',.25,8,eff=.05,r=2.5,why='TT$16.2 million for wharf works; the port city itself is a concept.'),
 K_('urb_beetham','Beetham landfill phase-out','urban',.25,8,eff=.10,r=3,why='The regulator says talks aim to stop dumping within two years. Needs a replacement site.'),
 K_('urb_sando_waterfront','San Fernando waterfront','urban',.4,4,eff=.06,r=2,why='Work resumed in August 2026 after stalling in 2025.'),
 K_('urb_tarouba_hotel','Tarouba hotel','urban',.6,3,eff=.03,r=3,why='Sod turned April 2026, TT$220 million, due 2028.'),
 K_('urb_trincity','Trincity and Piarco retail','urban',.9,1,eff=.05,r=3,why='Private money, already being built.'),
 K_('urb_aranguez','Aranguez retail strip','urban',.9,-.5,eff=.04,r=2,why='New private plazas are open on former farmland.'),
 K_('hlt_sgrande','Sangre Grande hospital','urban',.9,-2.7,eff=.02,r=4,name='Sangre Grande Hospital (open)',why='Opened April 2024.'),
 K_('hou_petit_morne','Petit Morne lot supply','supply',.8,2,eff=-.05,r=3,name='Petit Morne: 1,176 new lots',why='State lots under construction. New supply holds nearby prices down.'),
 K_('hou_edinburgh','Chaguanas housing supply','supply',.5,3,eff=-.03,r=3,name='State housing, Edinburgh and Chaguanas',why='About 600 units planned. The State delivered 393 homes nationally in fiscal 2026.'),
 K_('hou_savonetta','Couva housing supply','supply',.5,3,eff=-.03,r=3,name='State housing, Couva',why='About 920 units planned.'),
 K_('hou_arima','Arima housing supply','supply',.5,3,eff=-.03,r=3,name='State housing, Arima',why='About 1,070 units planned.')]
# ---------- 7. roads for drawing
import geopandas as gpd, warnings; warnings.filterwarnings('ignore')
r=gpd.read_file(S+'raw/geo/v_roads/roads.gpkg'); r=r[r.highway.isin(['motorway','trunk','primary'])|((r.highway=='construction')&r.name.astype(str).str.contains('Clarke-Allen|De Leon'))]; r=r[r.geometry.type.isin(['LineString','MultiLineString'])].to_crs(32620)
r=r.dissolve().line_merge().simplify(90).to_crs(4326).explode(index_parts=False); rd=[]
for gm in r.geometry:
    c=[[round(a,4),round(b_,4)] for a,b_ in np.asarray(gm.coords)[:,:2]]
    if gm.length>.006 and c[0][1]<10.9: rd.append({'p':c,'c':0})
for i in ('road_pf_debe_mondesir','road_sfm_seg1','road_sfm_seg2','road_sfm_seg3','road_crh_manzanilla'): rd.append({'p':J[i]['coords'],'c':1})
print('road paths',len(rd),'points',sum(len(q['p']) for q in rd))
# ---------- 8. write
D=dict(infl=.021,real=0.,fx=.02,sN=.65,tauN=8.,sDrift=.005,sI=.04,kLoc=1.2,bond=.068,wDev=1.,wSca=1.,wGap=.5,wRisk=1.,wCat=1.,hlGap=9.,tauDev=8.,scn='base')
SC={'bear':{'name':'Gas drought','d':'Plants stay shut, the TT$ slides 5% a year, state projects stall and land loses 3% a year after inflation.','a':{'infl':.03,'real':-.03,'fx':.05},'pm':{'road':.4,'industry':.5,'energy':1,'urban':.6,'supply':.6}},
    'base':{'name':'Base','d':'Land keeps pace with inflation nationally, as it did on average from 1971 to 2017.','a':{}},
    'bull':{'name':'Gas returns','d':'Manatee gas arrives, funded projects finish and land gains 3% a year after inflation, half the pace of 1995 to 2010.','a':{'infl':.025,'real':.03,'fx':.01},'pm':{'road':1.6,'industry':1.7,'energy':.8,'urban':1.4,'supply':1}}}
U=dict(years=3,**{'yield':.6},sell=.08,infra=40,soft=.15,irr=.15,apMult=1.,cost=.06)
co=pd.DataFrame(dict(lon=g.lon.round(4),lat=g.lat.round(4),a=FA.area_id.astype(int),v=v.round(1),raw=np.exp(lraw).round(2),sdv=sdv.round(3),gap=gap.round(3),dev=dev.round(5),sca=sca.round(5),risk=risk.round(5),x0=PR.x_debe.round(3),x1=PR.x_may1.round(3),x2=PR.x_may23.round(3),x3=PR.x_manz.round(3),cf=cf.round(0).astype(int),ap=(ap*100).round(0).astype(int),inv=inv.astype(int),w=w.round(2),fl=(fl*100).round(0).astype(int),og=(og*100).round(2),op=(free*100).round(0).astype(int)))
co.to_csv(S+'out/cells_all.csv',index=False); co[inv].drop(columns='inv').to_csv(S+'../data/cells.csv',index=False)
LB=[('Port of Spain',-61.516,10.655,17),('Chaguanas',-61.411,10.516,15),('San Fernando',-61.462,10.281,16),('Arima',-61.283,10.637,14),('Couva',-61.451,10.421,13),('Princes Town',-61.381,10.271,13),('Point Fortin',-61.683,10.175,13),('Sangre Grande',-61.129,10.587,13),('Siparia',-61.507,10.140,13),('Mayaro',-61.011,10.299,13),('Rio Claro',-61.175,10.305,13),('Toco',-60.95,10.83,13)]
regs=sorted(AR.region.unique()); # acres of open, gentle, drier land by satellite. St Clair's is the Queen's Park Savannah, a public park, so it counts as none.
oa=pd.Series(free*61.8)[inv].groupby(FA.area_id.values[inv]).sum(); oa.loc[[i for i in oa.index if AR.area.values[i].startswith('St Clair')]]=0
areas=[dict(name=a.area,lon=round(a.lon,4),lat=round(a.lat,4),r=regs.index(a.region),open=int(round(oa.get(i,0)))) for i,a in enumerate(AR.itertuples())]
hb=json.load(open(S+'out/hill_bounds.json'))
ev=d.assign(psf=d.ttd_per_sqft); EV=[dict(place=q.place,lat=q.lat,lon=q.lon,date=str(q.date)[:7],psf=round(q.psf,2),basis=q.basis,cls=q.land_class.replace('_',' '),url=q.source_url,src=q.src) for q in ev.itertuples()]
json.dump(EV,open(S+'../data/evidence.json','w'),indent=0,ensure_ascii=False)
json.dump(dict(year=2026,built='2026-12-22',areas=areas,regions=regs,catalysts=CAT,defaults=D,unlock=U,scenarios=SC,relief=hb,roads=rd,labels=[dict(n=a,lon=b_,lat=c,s=e) for a,b_,c,e in LB],start=0,beta=[round(beta_acc,2),round(beta_hi,2),BETA],sizes=SZ),open(S+'../data/meta.json','w'),indent=0,ensure_ascii=False)
print('evidence rows',len(d)); print('cells',len(co),'investable',int(inv.sum()),'NaN',int(co.isna().sum().sum())); print(co[inv].describe().round(3).to_string())
ai=FA.area_id.values; t=pd.DataFrame(dict(a=ai,v=np.log(v),raw=lraw,gap=gap,cf=cf,ap=ap,dev=dev,sca=sca,risk=risk,fl=fl,og=og,sdv=sdv))[inv]; t=t.groupby('a').mean(); t['v']=np.exp(t.v); t['raw']=np.exp(t.raw); t['name']=AR.area.values[t.index]
print(t.sort_values('v',ascending=False).round(3).to_string())
