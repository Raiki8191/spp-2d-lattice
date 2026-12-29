"""Independent validation from exact per-graph references and sampled A,V."""
from pathlib import Path
from collections import defaultdict
import numpy as np,pandas as pd,json
root=Path("output/edge26-fractal")
out=root/'review'
out.mkdir(exist_ok=True)
groups=defaultdict(list)
for fn in sorted((root/'results').glob('*.npz')):
 if fn.name.split('_')[0] not in ('rep','replay','init'):continue
 with np.load(fn) as z:
    m=json.loads(str(z['meta']))
    assert z['costs'][-1,0]==m['M']
    h=z['ref']
    assert abs(h.sum()-m['M'])<1e-7 and h[0]==1 and np.all(h>=0)
    assert np.isclose(h@np.arange(len(h))/(m['M']-1),m['ell'])
    d=z['distance'];s=z['samples'].astype(float)
    assert np.max(abs(np.abs(s[:,:,0]/m['ell']-1).mean(1)-d[:,8]))<1e-6
    assert np.array_equal(d[:,1],np.minimum(m['M'],d[:,0]))
    if m['mode']!='init':groups[m['L'],m['q']].append((h,s,m))
assert len(groups)==76 and sum(len(g) for g in groups.values())==1350
rows=[];points=[];old=[]
radii=np.array([4,8,16,32,64,128])
rng=np.random.default_rng(2026122701)
for (l,q),group in sorted(groups.items()):
 if len(group)!=50:continue
 samples=np.stack([v[1] for v in group])
 ref=np.stack([np.pad(v[0],(0,129))[:129] for v in group])
 A=ref[:,radii];V=ref.cumsum(axis=1)[:,radii]
 E=np.array([v[2]['ell'] for v in group])
 D=A*radii/V
 for i,k in enumerate((8,16,32,64,128,256,512,1024,2048,4096)):
    z=samples[:,i]
    e=z[:,:,0]
    a=z[:,:,2:8];b=z[:,:,8:14]
    w=a*radii/b
    # Construct 1000 synthetic ensembles from 20 independent source draws
    # per fixed graph. Reuse the same 50 topologies, varying only sources.
    sel=rng.integers(100,size=(1000,50,20))
    r=np.arange(50)[None,:,None]
    def combine(v):return v[r,sel].mean((1,2))
    base=E.mean()
    pe=combine(e)/base-1
    single=abs(e/E[:,None]-1)
    row=dict(L=l,q=q,K=k,ell_MRE=single.mean(),ell_hit01=(single<=.01).mean(),ell_hit005=(single<=.005).mean(),pooled_ell_p95=np.quantile(abs(pe),.95))
    vals=[]
    for j,radius in enumerate(radii):
        err=w[:,:,j]-D[:,j,None]
        delta=radius*combine(a[:,:,j])/combine(b[:,:,j])-radius*A[:,j].mean()/V[:,j].mean()
        vals.append(delta)
        points.append(dict(L=l,q=q,K=k,l=radius,ref=radius*A[:,j].mean()/V[:,j].mean(),individual_MAE=abs(err).mean(),individual_hit01=(abs(err)<=.01).mean(),pooled_p95=np.quantile(abs(delta),.95),pooled_hit01=(abs(delta)<=.01).mean(),pooled_hit005=(abs(delta)<=.005).mean(),pooled_bias=delta.mean()))
    delta=np.stack(vals[1:4],axis=1)
    row.update(D_MAE=abs(w[:,:,1:4]-D[:,None,1:4]).mean(),joint_hit01=(np.max(abs(delta),axis=1)<=.01).mean(),joint_hit005=(np.max(abs(delta),axis=1)<=.005).mean())
    rows.append(row)
    df=z[:,:,1];refdf=np.array([v[2]['df'] for v in group])
    if np.isfinite(refdf).any():
        x=combine(np.nan_to_num(df))/combine(np.isfinite(df))-np.nanmean(refdf)
        old.append(dict(L=l,q=q,K=k,df_ref=np.nanmean(refdf),df_pass=np.isfinite(refdf).sum(),df_k=np.nanmean(df),pass_k=np.isfinite(df).mean(),bias=x.mean(),sd=x.std(ddof=1),p025=np.quantile(x,.025),p975=np.quantile(x,.975)))
assert len(rows)==260
for name,v in [('by_condition',rows),('by_radius',points),('old_df',old)]:
 pd.DataFrame(v).to_csv(out/(name+'.csv'),index=False)
s=pd.DataFrame(rows).groupby('K').agg(ell_MRE=('ell_MRE','mean'),D_MAE=('D_MAE','mean'),max_ell95=('pooled_ell_p95','max'),joint_hit01=('joint_hit01','mean'),worst_hit01=('joint_hit01','min'),worst_hit005=('joint_hit005','min'))
s.to_csv(out/'summary.csv');print(s.to_string())
print(pd.DataFrame(old).query('L==256 and K==64 and .07<=q<=.1').to_string(index=False))
