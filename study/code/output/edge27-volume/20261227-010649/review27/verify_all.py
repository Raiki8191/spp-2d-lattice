from pathlib import Path
import sys,json,zipfile,os,hashlib,csv
R=Path(__file__).resolve().parent;D=R.parent;F=D/'final-6274f55'
sys.path.insert(0,'scripts/edge27')
from analysis27 import new,legacy,read,path,np,pd
def check():
 js={**legacy(),**new()}
 assert len(js)==9880
 assert {p.stem for p in (D/'production').glob('*.zip')}==set(new())
 assert not list((D/'production').glob('*.part'))
 hashes=dict(pd.read_csv(D/'inventory.csv')[['id','sha256']].values)
 g=pd.read_csv(F/'graphs.csv');t=pd.read_csv(F/'trials.csv',low_memory=False,float_precision='round_trip')
 assert not t.duplicated(['run','cap']).any() and not g.duplicated(['graph','cap']).any()
 assert set(t.state)=={'B'} and set(g.state)=={'A'}
 assert t.primary.all() and g.primary.all()
 assert (t.M==t.Pm*t.L**2).all() and (t.remaining==2*t.L**2-t.k+1).all()
 assert (g.remaining==2*g.L**2).all()
 assert (t.K==np.minimum(t.M,t.cap)).all() and (g.K==np.minimum(g.M,g.cap)).all()
 h=t[t.cap==64];a=g[g.cap==64]
 assert len(h)==98800 and len(a)==9366
 assert h.run.is_unique and a.graph.is_unique
 seeds=np.r_[h[['pair_seed','path_seed','time_seed','mass_seed','order_seed']].values.ravel(),h.graph_seed.unique(),a.seed]
 assert len(seeds)==len(np.unique(seeds%2**48))
 assert len(h.graph_seed.unique())==9880
 assert (h.groupby('block').size()==10).all()
 assert (h[h.q!=0].groupby('graph').size()==10).all()
 summary={};cnt=0;A={};B={}
 for i,j in js.items():
    p=path(i)
    if i in hashes:assert hashlib.sha256(p.read_bytes()).hexdigest()==hashes[i]
    rows,hist=read(p,j)
    for row in rows:B[row['run']]=[int(row[k]) for k in ['k','pair_seed','path_seed','position']]+[float(row['J'])]
    for r in hist:
        cap=int(r.get('cap',r['sources']))
        if cap==32:continue
        key=(j[1],round(j[2]*10000),'A' if r['run']==i else 'B',cap)
        if key not in summary:summary[key]=np.zeros(130)
        x=r['a'];summary[key][:min(len(x),129)]+=x[:129];summary[key][-1]+=1
        if r['run']==i:A[i]=int(r['G'])
        cnt+=1
 assert cnt==len(t)+len(g)
 assert A==dict(zip(a.graph,a.M))
 assert B==dict(zip(h.run,h[['k','pair_seed','path_seed','position','J']].values.tolist()))
 points=pd.read_csv(F/'points.csv')
 errors=[]
 for r in points.itertuples():
    x=summary[r.L,r.q10000,r.state,r.cap]
    assert x[-1]==r.n
    errors.append(abs(r.DW-r.ell*x[r.ell]/x[:r.ell+1].sum()))
 assert max(errors)<1e-10
 v=dict(files=len(js),histograms=cnt,runs=len(B),structures=len(A),unique_seeds=len(seeds),middle=int((h.position>1).sum()),different_J=int((h.J!=h.J_request).sum()),checked_points=len(errors),max_error=max(errors),by_K_B=t.groupby('cap').size().to_dict(),by_K_A=g.groupby('cap').size().to_dict(),errors=0)
 print(v);(R/'validation.json').write_text(json.dumps(v,indent=2))
if __name__=='__main__':check()
