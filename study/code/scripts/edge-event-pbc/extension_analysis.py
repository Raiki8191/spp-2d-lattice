from pathlib import Path
import csv
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from scipy.stats import t
base=Path('app/out/pbc')
out=base/'edge-event-extension-20261126'
old=base/'edge-event-L256-20261126'
rows=[]
for p in out.glob('L=*/C=*/run-*/result.csv'):
    with p.open() as f: rows.extend(csv.DictReader(f))
new=pd.DataFrame(rows)
for k in new:
    if k!='boundary':new[k]=pd.to_numeric(new[k])
assert len(new)==new.seed.nunique()==900 and new.groupby(['L','C']).size().eq(100).all()
assert (new.boundary=='PBC').all() and (new.q==0).all() and (new.N==new.L**2).all() and (new.M==2*new.N).all()
assert (new.loss>=new.final_largest//2).all() and np.allclose(new.delta_P_max,new.loss/new.N) and np.allclose(new.r_minus,(new.j-1)/new.M)
h=pd.read_csv(old/'historical_runs.csv')
d=pd.concat([h[h.L==64],pd.read_csv(old/'runs.csv'),new],ignore_index=True)
assert not set(new.seed)&set(d.seed.iloc[:-900])
metrics=['P_minus','S_minus','r_minus','delta_P_max']
a=[];fits=[]
fig,ax=plt.subplots(figsize=(8,5))
for c in [1,2,3,'N']:
    means=[];boots=[];ns=[]
    for L in [64,128,256,512]:
        g=d[(d.L==L)&(d.C==(L*L if c=='N' else c))]
        assert len(g)==g.seed.nunique() and len(g)>=50 and np.isfinite(g[metrics]).all().all()
        v=g[metrics].to_numpy();m=v.mean(0);half=v.std(0,ddof=1)*t.ppf(.975,len(g)-1)/len(g)**.5
        for i,k in enumerate(metrics):a.append([c,L,len(g),k,m[i],m[i]-half[i],m[i]+half[i]])
        means.append(m);ns.append(len(g))
        rng=np.random.default_rng(20261127+L+int(g.C.iloc[0]))
        boots.append(v[rng.integers(len(v),size=(5000,len(v)))].mean(1))
    sub=[r for r in a if r[0]==c and r[3]=='r_minus']
    ax.errorbar([r[1] for r in sub],[r[4] for r in sub],yerr=[r[6]-r[4] for r in sub],marker='o',capsize=3,label=f'C={c}')
    for ids in [[0,1,2,3],[1,2,3],[0,1],[1,2],[2,3]]:
        sizes=np.array([64,128,256,512])[ids];x=np.log(sizes**2);w=(x-x.mean())/sum((x-x.mean())**2)
        for j,sign in enumerate([-1,1]):
            est=sign*w@np.log(np.array(means)[ids,j]);lo,hi=np.percentile(sign*w@np.log(np.array(boots)[ids,:,j]),[2.5,97.5])
            assert lo<=est<=hi
            fits.append([c,'/'.join(map(str,sizes)),'/'.join(str(ns[i]) for i in ids),metrics[j],est,lo,hi])
ax.set(xscale='log',xlabel='L',ylabel='Mean removed-edge fraction immediately before maximum drop')
ax.set_xticks([64,128,256,512],labels=['64','128','256','512']);ax.legend();fig.tight_layout();fig.savefig(out/'r_minus.png',dpi=180)
pd.DataFrame(a,columns=['C','L','n','metric','mean','low','high']).to_csv(out/'means.csv',index=False)
pd.DataFrame(fits,columns=['C','L','n','metric','estimate','low','high']).to_csv(out/'fits.csv',index=False)
new.to_csv(out/'new_runs.csv',index=False)

# Cross-condition contrasts. Stratify by seed-sharing pattern at each size.
# Resample matched historical seeds jointly and independent runs separately.
rng=np.random.default_rng(20261128)
diffs=[]
for c in [2,3]:
    paired=[];points=[]
    for L in [64,128,256,512]:
        z=d[(d.L==L)&d.C.isin([1,c])].pivot(index='seed',columns='C',values=['P_minus','S_minus'])
        arrays=[z.xs(k,axis=1,level=1).to_numpy() for k in (1,c)]
        masks=[np.isfinite(v[:,0]) for v in arrays]
        sums=np.zeros((2,5000,2))
        for mask in [masks[0]&masks[1],masks[0]&~masks[1],~masks[0]&masks[1]]:
            size=mask.sum()
            if not size:continue
            picks=rng.integers(size,size=(5000,size))
            for i,v in enumerate(arrays):
                if masks[i][mask][0]:sums[i]+=v[mask][picks].sum(axis=1)
        avg=sums/np.array([m.sum() for m in masks])[:,None,None]
        paired.append(np.log(avg[1]/avg[0]))
        points.append(np.log(np.nanmean(arrays[1],axis=0)/np.nanmean(arrays[0],axis=0)))
    for start in [0,1]:
        x=np.log(np.array([64,128,256,512])[start:]**2);w=(x-x.mean())/sum((x-x.mean())**2)
        for j,sign in enumerate([-1,1]):
            lo,hi=np.percentile(sign*w@np.array(paired)[start:,:,j],[2.5,97.5])
            est=sign*w@np.array(points)[start:,j]
            assert lo<=est<=hi
            diffs.append([c,start,metrics[j],est,lo,hi])
pd.DataFrame(diffs,columns=['C_minus_C1','omit_L64','metric','estimate','low','high']).to_csv(out/'contrasts.csv',index=False)
def interval(r):
    return f"{r['mean']:.5g} [{r.low:.5g}, {r.high:.5g}]"
table=pd.read_csv(out/'means.csv')
table['mean [95% CI]']=table.apply(interval,axis=1)
report=table.pivot(index=['C','L','n'],columns='metric',values='mean [95% CI]').to_html()
ff=pd.read_csv(out/'fits.csv')
ff['estimate [95% CI]']=ff.apply(lambda r:f"{r.estimate:.4f} [{r.low:.4f}, {r.high:.4f}]",axis=1)
report+='<h2>Effective exponent ratios on the N axis</h2>'+ff.pivot(index=['C','L','n'],columns='metric',values='estimate [95% CI]').rename(columns={'P_minus':'beta / nu-bar','S_minus':'gamma / nu-bar'}).to_html()
(out/'tables.html').write_text('<!doctype html><meta charset="utf-8"><title>Square torus edge events</title><style>body{font:16px system-ui;margin:3em}table{border-collapse:collapse}th,td{padding:.4em .8em;text-align:right;border:1px solid #ccd}h1,h2{color:#234}</style><h1>Square torus, q=0</h1><p>Arithmetic means and two-sided 95% Student t intervals. n denotes trials per size. Sizes in the fit table follow the same order as the trial counts.</p>'+report+'<p>Equal-weight log-log fits of size means, 5000 within-size bootstrap replicates, percentile 95% intervals. Two-size fits are secant slopes. Intervals reflect trial sampling only.</p><img src="r_minus.png" width="780" alt="Mean pre-event position by size and budget">',encoding='utf-8')
