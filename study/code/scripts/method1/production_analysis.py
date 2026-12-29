from pathlib import Path
import csv
import numpy as np
import pandas as pd
from scipy.stats import t

root=Path('app/out/method1-production-20261126')
pbc=Path('app/out/pbc')
def read_one(path):
    with path.open() as f:return next(csv.DictReader(f))
def summary(v):
    n=len(v);m=np.mean(v);h=t.ppf(.975,n-1)*np.std(v,ddof=1)/np.sqrt(n) if n>1 else np.nan
    return n,m,m-h,m+h
def main():
    dirs=sorted(f.parent for f in root.glob('L=*/q=*/C=*/run-*/verified'))
    new=pd.DataFrame([read_one(d/'result.csv') for d in dirs]).apply(pd.to_numeric)
    assert len(new)==new.seed.nunique()==2400 and new.groupby(['L','q','C']).size().eq(100).all()
    expected={(L,q,c) for L in [128,256,512] for q in [.01,1.] for c in [1,2,3,L*L]}
    assert set(new.groupby(['L','q','C']).groups)==expected
    assert all({p.name for p in d.parent.glob('run-*')}=={'run-%03d'%i for i in range(100)} for d in dirs[::100])
    assert np.all(new.N==new.L**2) and np.all(new.M==2*new.N)
    assert (new.shortcuts<=new.selected).all() and (new[new.q==1].selected==new[new.q==1].M).all()
    pilot={int(read_one(f)['seed']) for f in Path('app/out/method1-preflight-20261126').glob('L*/result.csv')}
    assert not pilot.intersection(new.seed)
    old=pd.concat([pd.read_csv(pbc/'edge-event-L256-20261126/runs.csv'),pd.read_csv(pbc/'edge-event-extension-20261126/new_runs.csv')])
    old=old[old.L.isin([128,256,512])]
    assert len(old)==1200 and not set(old.seed)&set(new.seed)
    new.to_csv(root/'runs.csv',index=False)
    data=pd.concat([old,new],ignore_index=True);data['budget']=np.where(data.C==data.N,'N',data.C.astype(str))
    metrics=['P_minus','S_minus','r_minus','delta_P_max']
    rows=[];fits=[];diff=[];closer=[];rng=np.random.default_rng(20261129)
    sets=[[0,1,2],[0,1],[1,2]]
    for c,g in data.groupby('budget'):
        byq={}
        for q,h in g.groupby('q'):
            ms=[];bs=[]
            for L,z in h.groupby('L',sort=True):
                assert len(z)==100 and np.isfinite(z[metrics]).all().all()
                for metric in metrics:rows.append([c,q,L,metric,*summary(z[metric])])
                v=z[metrics[:2]].to_numpy();ms.append(v.mean(0));bs.append(v[rng.integers(100,size=(5000,100))].mean(1))
            slopes=[]
            for ix in sets:
                sizes=np.array([128,256,512])[ix];x=np.log(sizes**2);w=(x-x.mean())/sum((x-x.mean())**2)
                est=(w@np.log(np.array(ms)[ix]))*[-1,1]
                boot=np.einsum('i,ibm->bm',w,np.log(np.array(bs)[ix]))*[-1,1]
                sizes='/'.join(map(str,sizes))
                for k,metric in enumerate(metrics[:2]):
                    lo,hi=np.percentile(boot[:,k],[2.5,97.5]);assert lo<=est[k]<=hi
                    fits.append([c,q,sizes,metric,est[k],lo,hi])
                slopes.append((sizes,est,boot))
            byq[q]=slopes
        for (s,a,b),(_,c0,b0),(_,c1,b1) in zip(byq[.01],byq[0],byq[1]):
            absolute_gap=np.abs(a-c0)-np.abs(a-c1)
            draws=np.abs(b-b0)-np.abs(b-b1)
            for k,metric in enumerate(metrics[:2]):
                lo,hi=np.percentile(draws[:,k],[2.5,97.5])
                closer.append([c,s,metric,absolute_gap[k],lo,hi])
        for ref in [0,1]:
            for (s,a,b),(_,e,f) in zip(byq[.01],byq[ref]):
                for k,metric in enumerate(metrics[:2]):
                    lo,hi=np.percentile(b[:,k]-f[:,k],[2.5,97.5])
                    assert lo<=a[k]-e[k]<=hi
                    diff.append([c,ref,s,metric,a[k]-e[k],lo,hi])
    pd.DataFrame(rows,columns=['C','q','L','metric','n','mean','low','high']).to_csv(root/'means.csv',index=False)
    for name,values,qcol in [('exponents',fits,'q'),('differences',diff,'reference_q')]:
        pd.DataFrame(values,columns=['C',qcol,'sizes','metric','estimate','low','high']).to_csv(root/(name+'.csv'),index=False)
    pd.DataFrame(closer,columns=['C','sizes','metric','absolute_distance_to_0_minus_to_1','low','high']).to_csv(root/'closeness.csv',index=False)
    curves=[]
    for path in dirs:
        if not (path/'survival.csv').exists():continue
        r=read_one(path/'result.csv');z=pd.read_csv(path/'survival.csv');z['L']=int(r['L']);z['C']=int(r['C']);z['difference']=z.shortcut_survival-z.local_survival
        z['local_minus_expected']=z.local_survival-(1-z.r);z['shortcut_minus_expected']=z.shortcut_survival-(1-z.r);curves.append(z)
    rows=[]
    for key,z in pd.concat(curves).groupby(['L','C','axis','grid']):
        for col in ['difference']+(['local_minus_expected','shortcut_minus_expected'] if key[1]==1 and key[2]=='r' else []):
            v=z[col].dropna();rows.append([*key,col,len(v)==100,*summary(v)])
    pd.DataFrame(rows,columns=['L','C','axis','grid','metric','all_observed','n','mean','low','high']).to_csv(root/'survival_summary.csv',index=False)
    from production_report import report
    report(root)
if __name__=='__main__':main()




