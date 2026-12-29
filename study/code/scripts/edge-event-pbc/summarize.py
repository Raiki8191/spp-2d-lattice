"""Summarize the verified campaign and fit descriptive N-axis power laws."""
from pathlib import Path
import numpy as np
import pandas as pd
T_975_DF99 = 1.9842169515086827

out=Path('app/out/pbc/edge-event-L256-20261126')
df=pd.concat([pd.read_csv(p,float_precision='round_trip') for p in sorted(out.glob('C=*/run-*/result.csv'))],ignore_index=True).sort_values(['C','run'])
assert df.seed.nunique()==400 and (df.groupby('C').size()==100).all()
assert set(df.C)=={1,2,3,65536} and (df.groupby('C').run.nunique()==100).all()
metrics=['P_minus','S_minus','r_minus','delta_P_max']
assert np.isfinite(df[metrics+['elapsed_seconds']]).all().all()
df.to_csv(out/'runs.csv',index=False)
rows=[]
for c,g in df.groupby('C'):
    for col in metrics+['elapsed_seconds']:
        x=g[col];mean=x.mean();sd=x.std(ddof=1);half=T_975_DF99*sd/np.sqrt(len(x))
        rows.append(dict(C=c,metric=col,n=len(x),mean=mean,SD=sd,lower=mean-half,upper=mean+half,median=x.median(),minimum=x.min(),maximum=x.max(),run_000=x.iloc[0]))
summary=pd.DataFrame(rows)
summary.to_csv(out/'summary.csv',index=False)
print(summary[['C','metric','mean','SD','lower','upper','median']].round(6).to_string(index=False))
hist=pd.read_csv(out/'historical_runs.csv',float_precision='round_trip')
fits=[]
for mode in [1,2,'N']:
    data=[]
    for L in [16,32,64,256]:
        d=df if L==256 else hist
        c=L*L if mode=='N' else mode
        g=d[(d.L==L)&(d.C==c)].sort_values('seed').set_index('seed')
        data.append(g[['P_minus','S_minus']])
    assert all(np.array_equal(data[0].index,x.index) for x in data[1:3])
    assert not set(data[0].index)&set(data[-1].index)
    rng=np.random.default_rng(20261126)
    samples=[rng.integers(len(d),size=(4000,len(d))) for d in [data[0],data[-1]]]
    for idx,metric in enumerate(['P_minus','S_minus']):
        sign=(-1,1)[idx]
        means=np.array([d[metric].mean() for d in data])
        boot=np.array([d[metric].to_numpy()[samples[int(i==3)]].mean(axis=1) for i,d in enumerate(data)])
        for start in [0,1,2]:
            sizes=np.array([16,32,64,256])[start:]
            x=np.log(sizes**2);weights=(x-x.mean())/sum((x-x.mean())**2)
            est=sign*weights@np.log(means[start:])
            lo,hi=np.percentile(sign*weights@np.log(boot[start:]),[2.5,97.5])
            assert lo<=est<=hi
            fits.append(dict(C=mode,metric=metric,sizes='/'.join(map(str,sizes)),estimate=est,lower=lo,upper=hi))
f=pd.DataFrame(fits);f.to_csv(out/'N_axis_fits.csv',index=False);print(f.round(5).to_string(index=False))

