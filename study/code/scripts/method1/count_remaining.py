from pathlib import Path
import csv
import numpy as np
import pandas as pd
base=Path('app/out/method1-production-20261126')
out=Path('app/out/method1-shortcut-counts')
out.mkdir(exist_ok=True)
rows=[]
for f in base.glob('L=*/q=0.01/C=*/run-*/verified'):
    d=f.parent
    with (d/'result.csv').open() as fp:r=next(csv.DictReader(fp))
    L,c,m,j=map(int,[r['L'],r['C'],r['M'],r['j']])
    edges=np.fromfile(d/'edges.bin',dtype='>i4').reshape(-1,2)
    a,b=edges.T
    dr=abs(a//L-b//L);dc=abs(a%L-b%L)
    short=np.minimum(dr,L-dr)+np.minimum(dc,L-dc)!=1
    ns=int(short.sum());assert ns==int(r['shortcuts']) and len(edges)==m
    trace=np.fromfile(d/'paths.bin',dtype='>i4')
    i=0;ids=[]
    while i<len(trace):
        length=int(trace[i+2]);ids.append(trace[i+3:i+3+length]);i+=3+length
    order=np.concatenate(ids)
    gone=np.r_[0,np.cumsum(short[order])]
    with (d/'survival.csv').open() as fp:
        saved={x['axis']:x for x in csv.DictReader(fp) if x['axis']=='event' or (x['axis']=='u' and float(x['grid'])==.8)}
    for phase,k in [('u',(j-1)*4//5),('event',j-1)]:
        s=ns-gone[k];g=m-k-s
        assert int(saved[phase]['removed'])==k and np.allclose([s/ns,g/(m-ns)],[float(saved[phase][z]) for z in ['shortcut_survival','local_survival']],atol=1e-14,rtol=0)
        rows.append([L,c,r['seed'],phase,k,ns,m-ns,s,g,s/ns,g/(m-ns)])
df=pd.DataFrame(rows,columns='L C seed phase removed short_initial local_initial short_left local_left short_fraction local_fraction'.split())
assert df.seed.nunique()==1200 and df.groupby(['L','C','phase']).size().eq(100).all() and len(df)==2400
df.to_csv(out/'runs.csv',index=False)
z=df.groupby(['L','C','phase']).agg(n=('seed','size'),**{k+'_mean':(k,'mean') for k in df.columns[5:]},median=('short_left','median'),Q1=('short_left',lambda x:x.quantile(.25)),Q3=('short_left',lambda x:x.quantile(.75)),zero_fraction=('short_left',lambda x:(x==0).mean()))
z.to_csv(out/'summary.csv');print(z.loc[512].round(4).to_string())
