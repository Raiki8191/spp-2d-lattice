from pathlib import Path
import csv
import numpy as np
import pandas as pd
from scipy.stats import t
from q010_counts import out,old,base

def ci(v):
    m=v.mean();h=t.ppf(.975,len(v)-1)*v.std(ddof=1)/len(v)**.5
    return [m,m-h,m+h]
def interval(estimate,draws):
    lo,hi=np.quantile(draws,[.025,.975])
    assert lo<=estimate<=hi,(estimate,lo,hi)
    return [estimate,lo,hi]

paths=sorted(out.glob('L=*/q=*/C=*/run-*/verified'))
def read(f):
    with f.open() as fp:return next(csv.DictReader(fp))
new=pd.DataFrame([read(f.parent/'result.csv') for f in paths]).apply(pd.to_numeric)
plan=pd.read_csv(base/'method1-q010-pilot/candidate_plan.csv')
assert len(new)==new.seed.nunique()==1200 and new.groupby(['L','C']).size().eq(100).all()
keys=['L','N','C','q','seed']
assert set(new[keys].itertuples(index=False,name=None))==set(plan[keys].itertuples(index=False,name=None))
for f in paths:
    assert int(read(f.parent/'result.csv')['seed'])==int(plan[(plan.L==int(f.parts[-5][2:]))&(plan.C==int(f.parts[-3][2:]))&(plan.run==int(f.parts[-2][4:]))].seed.iloc[0])
new.to_csv(out/'runs.csv',index=False)
pbc=base/'pbc'
df=pd.concat([new,pd.read_csv(old/'runs.csv'),pd.read_csv(pbc/'edge-event-L256-20261126/runs.csv'),pd.read_csv(pbc/'edge-event-extension-20261126/new_runs.csv')])
df=df[df.L.isin([128,256,512])].copy()
assert len(df)==df.seed.nunique()==4800
df['budget']=np.where(df.C==df.N,'N',df.C.astype(str))
rng=np.random.default_rng(20261130)
means=[];fits=[];contrasts=[];changes=[]
metrics=['P_minus','S_minus','r_minus','delta_P_max']
for c,cond in df.groupby('budget'):
    slopes={};groups={}
    for q,g in cond.groupby('q'):
        point=[];bs=[]
        for L,series in g.groupby('L'):
            v=series[metrics].to_numpy()
            assert len(v)==100 and np.isfinite(v).all()
            avg=v.mean(0);boot=v[rng.integers(100,size=(5000,100))].mean(1)
            point.append(avg);bs.append(boot);groups[q,L]=avg,boot
            for i,k in enumerate(metrics):means.append([c,L,q,k,*ci(v[:,i])])
        for ix in [[0,1,2],[0,1],[1,2]]:
            sizes=np.array([128,256,512])[ix];label='/'.join(map(str,sizes));x=np.log(sizes**2);w=(x-x.mean())/np.sum((x-x.mean())**2)
            est=(w@np.log(np.array(point)[ix,:2]))*[-1,1];draw=np.einsum('i,ibm->bm',w,np.log(np.array(bs)[ix,:,:2]))*[-1,1]
            slopes[q,label]=est,draw
            for i,k in enumerate(metrics[:2]):fits.append([c,q,label,k,*interval(est[i],draw[:,i])])
    for label in ['128/256/512','128/256','256/512']:
        a,b=slopes[.01,label];e,f=slopes[.1,label];ref,rb=slopes[1,label]
        for i,k in enumerate(metrics[:2]):
            est=abs(a[i]-ref[i])-abs(e[i]-ref[i])
            dist=np.abs(b[:,i]-rb[:,i])-np.abs(f[:,i]-rb[:,i])
            contrasts.append([c,label,k,'old_distance_minus_new_distance_to_ER',*interval(est,dist)])
            contrasts.append([c,label,k,'q0.1_minus_q0.01',*interval(e[i]-a[i],f[:,i]-b[:,i])])
    for L in [128,256,512]:
        a,b=groups[.01,L];e,f=groups[.1,L]
        for i,k in enumerate(metrics):changes.append([c,L,k,*interval(e[i]-a[i],f[:,i]-b[:,i])])
for data,name,cols in [(means,'means','C L q metric'),(fits,'exponents','C q sizes metric'),(changes,'same_size_changes','C L metric'),(contrasts,'exponent_contrasts','C sizes metric contrast')]:
    pd.DataFrame(data,columns=(cols+' estimate low high').split()).to_csv(out/(name+'.csv'),index=False)
counts=pd.concat([pd.read_csv(out/'prior_counts.csv'),pd.read_csv(out/'new_counts.csv')]);counts=counts[counts.C==counts.L**2]
assert len(counts)==600
summary=counts.groupby(['L','q']).agg(n=('seed','size'),initial=('short_initial','mean'),u_count=('short_u','mean'),u_fraction=('frac_u','mean'),event_count=('short_event','mean'),event_fraction=('frac_event','mean'),removed_mean=('removed_between','mean'),zero_removals=('removed_between',lambda v:(v==0).sum()))
summary.to_csv(out/'shortcut_summary.csv')
loc=counts[counts.L==512][['q','seed','short_event','short_in_largest','largest_ties','trigger_short']]
loc.to_csv(out/'location_runs.csv',index=False)
checks=[]
for f in paths:
    r=read(f.parent/'result.csv')
    if int(r['C'])!=1:continue
    z=pd.read_csv(f.parent/'survival.csv');z=z[z.axis=='r'].copy();z['L']=int(r['L'])
    for col in ['local_survival','shortcut_survival']:z[col]-=1-z.r
    checks.append(z)
rows=[]
for (L,k),g in pd.concat(checks).groupby(['L','grid']):
    for col in ['local_survival','shortcut_survival']:rows.append([L,k,col,len(g),*ci(g[col])])
pd.DataFrame(rows,columns=['L','grid','type','n','mean_minus_expected','low','high']).to_csv(out/'c1_fixed_r.csv',index=False)
