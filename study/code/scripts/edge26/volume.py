import os,sys,json,csv,zipfile,io,time,hashlib
from pathlib import Path
os.environ['OPENBLAS_NUM_THREADS']='1'
os.environ['MKL_NUM_THREADS']='1'
import numpy as np,pandas as pd
from scipy import sparse
from scipy.sparse.csgraph import shortest_path
os.chdir(Path(__file__).resolve().parents[2])
sys.path.insert(0,'scripts/edge25')
import run as old
root=Path('output/edge26-fractal')
src=Path('scripts/edge26')
data=old.base/'production'
prior=old.base/'analysis-1bdd5492'
Q=old.Q
L=old.L
K=np.array([8,16,32,64,128,256,512,1024,2048,4096])
def dims(a):
    v=a.cumsum(-1)
    l=np.arange(a.shape[-1])
    w=a*l/v
    c=np.full_like(v,np.nan,dtype=float);two=c.copy()
    if len(l)>2:
        c[...,2:]=np.log(v[...,np.minimum(l[2:]+1,l[-1])]/v[...,1:-1])/np.log((l[2:]+1)/(l[2:]-1))
    two[...,1:]=np.log2(v[...,np.minimum(2*l[1:],l[-1])]/v[...,1:])
    return v,w,c,two
def ell(a):
    return (a@np.arange(a.shape[-1]))/np.maximum(a.sum(-1)-1,1)
def tests():
    def bfs(adj,s):
        dist={s:0};order=[s]
        for x in order:
            for v in adj[x]:
                if v not in dist:order.append(v);dist[v]=dist[x]+1
        return np.bincount(list(dist.values()))
    for dim,n in [(1,2048),(2,256)]:
        adj=[[(i+1)%n,(i-1)%n] for i in range(n)] if dim==1 else [[(i+n)%(n*n),(i-n)%(n*n),i//n*n+(i+1)%n,i//n*n+(i-1)%n] for i in range(n*n)]
        a=bfs(adj,0);v,w,c,t=dims(a)
        r=np.arange(1,n//2);u=1+2*r if dim==1 else 1+2*r*(r+1)
        h=2+0*r if dim==1 else 4*r
        assert np.array_equal(a[r],h) and np.array_equal(v[r],u)
        assert np.array_equal(w[r],r*h/u)
        print('torus',dim,n,'absolute W discrepancy',abs(w[r]-r*h/u).max(),'last',w[r[-1]])
    adj=[[] for _ in range(8191)]
    for i in range(1,len(adj)):adj[(i-1)//2].append(i);adj[i].append((i-1)//2)
    a=bfs(adj,0);assert np.array_equal(a,2**np.arange(13)) and np.all(np.diff(dims(a)[1])>0)
    print('binary tree root',dims(a)[1][-1])
    adj=[[1,2],[0,2],[0,1,3],[2,4],[3,5],[4]]
    g=np.zeros((6,6))
    for i,b in enumerate(adj):g[i,b]=1
    d=shortest_path(sparse.csr_matrix(g),method='FW',directed=False,unweighted=True)
    h=np.zeros((6,5))
    for i in range(6):
        a=bfs(adj,i);h[i,:len(a)]=a
    a=h.mean(0);v,w,c,t=dims(a)
    for i in range(len(a)):
        assert np.isclose(a[i],(d==i).sum()/6) and np.isclose(v[i],(d<=i).sum()/6)
        assert np.isclose(w[i],i*(d==i).sum()/(d<=i).sum())
        if i>=2:assert np.isclose(c[i],np.log((d<=i+1).sum()/(d<=i-1).sum())/np.log((i+1)/(i-1)))
        if i:assert np.isclose(t[i],np.log2((d<=2*i).sum()/(d<=i).sum()))
    assert np.isclose(ell(a),d.sum()/30) and d.max()==4 and np.isclose(a.sum(),6) and np.allclose(np.diff(v),a[1:])
    assert ell(np.array([1]))==0 and dims(np.array([1]))[1][0]==0
    print('independent Floyd-Warshall, M=1, identities PASS')
def units(mat,q,state):
    return mat.reshape(-1,10,mat.shape[1]).mean(1) if state=='B' and q else mat
def ci(x):
    return x.std(0,ddof=1)*1.96/np.sqrt(len(x)) if len(x)>1 else np.full(x.shape[1],np.nan)
def curves(records,l,q,state,k):
    a=np.zeros((len(records),max(map(len,records))))
    for i,h in enumerate(records):a[i,:len(h)]=h
    a/=k
    m=a.sum(1)
    r=np.arange(a.shape[1])
    v,w,c,t=dims(a)
    av=a.mean(0);V,W,C,T=dims(av)
    aa=units(a,q,state);vv=units(v,q,state)
    active=v<m[:,None]
    # Linearized influence functions of ratios and differences of log means.
    b=vv/V
    ic=np.zeros_like(b)
    if len(r)>2:ic[:,2:]=(b[:,np.minimum(r[2:]+1,r[-1])]-b[:,1:-1])/np.log((r[2:]+1)/(r[2:]-1))
    err={'W':ci((aa*r-W*vv)/V),'A':ci(aa),'V':ci(vv),'C':ci(ic),'D2':ci((b[:,np.minimum(2*r,r[-1])]-b)/np.log(2)),'fraction':ci((vv-V*vv[:,-1:]/V[-1])/V[-1])}
    z=dict(L=l,q=q,state=state,K=k,n=len(a),units=len(aa),l=r,D2_l=np.sqrt(2)*r,A=av,V=V,W=W,C=C,D2=T,
        fraction=V/V[-1],unsaturated=active.mean(0),n_unsat=active.sum(0),W_unsat=np.divide((w*active).sum(0),active.sum(0),out=np.full_like(V,np.nan),where=active.sum(0)>0),
        W2=w.mean(0),C2=c.mean(0),D22=t.mean(0),W_no_self=np.divide(r*av,V-1,out=np.full_like(V,np.nan),where=V>1),
        ell=ell(a).mean(),ell_ci=ci(units(ell(a)[:,None],q,state))[0])
    for key,e in err.items():z[key+'_lo']=z[key]-e;z[key+'_hi']=z[key]+e
    return pd.DataFrame(z)
def summarize():
    assert old.signature()==(data/'fingerprint').read_text()
    m=pd.read_csv(prior/'mass.csv.gz',usecols='run k L q G state sources hi power power_rss exp_rss r2 drift df ell shortcuts inside'.split())
    x=m[(m.state=='B')&(m.sources==64)].copy()
    x['reason']=np.select([x.hi<16,x.power<=0,x.power_rss>=x.exp_rss,x.r2<.985,x.drift>=.25*x.power],['range','nonpositive','exp','R2','drift'],default='pass')
    assert ((x.reason=='pass')==x.df.notna()).all()
    x['M_band']=pd.cut(x.G,[0,127,255,511,767,1023,2047,4095,8191,16383,32767,65536])
    x['hi_band']=pd.cut(x.hi,[-1,7,11,15,19,31,63,127,255,65536])
    for key in ['q','M_band','hi_band']:
        x.groupby(['L',key,'reason'],observed=True).size().unstack(fill_value=0).to_csv(root/('failure_'+key+'.csv'))
    x.groupby(['L','q','M_band','hi_band','reason'],observed=True).size().to_csv(root/'failure_joint.csv')
    df=pd.read_csv(prior/'trials.csv.gz')
    x=x.merge(df[['run','rewired','graph','J','rm']],on='run',validate='1:1')
    x['density']=x.inside/x.G
    x['survival']=x.shortcuts/x.rewired.replace(0,np.nan)
    x.groupby(['L','q'])[['J','rm','ell','shortcuts','inside','density','survival','df']].agg(['mean','count']).to_csv(root/'shortcuts.csv')
    files=[];count=0
    for l in L:
        for q in Q:
            group={(s,k):[] for s in 'AB' for k in [32,64]}
            for p in sorted(data.glob(f'E{l}q{round(10000*q):05}_*.zip')):
                with zipfile.ZipFile(p) as z:
                    for row in csv.DictReader(io.StringIO(z.read('mass.csv').decode())):
                        v=np.fromstring(row['shell_cumulative'].replace(':',' '),sep=' ',dtype=np.int64).reshape(-1,2)
                        k=int(row['sources']);s='B' if int(row['k']) else 'A'
                        h=v[:,0];count+=1
                        assert h[0]==k and np.array_equal(h.cumsum(),v[:,1]) and h.sum()==int(row['G'])*k and len(h)-1==int(row['maxdist'])
                        assert abs(ell(h/k)-float(row['ell']))<1e-9
                        group[s,k].append(h)
            for (s,k),recs in group.items():
                assert len(recs)==(1000 if s=='B' else (100 if q else 1))
                files.append(curves(recs,l,q,s,k))
    assert count==166408
    out=pd.concat(files,ignore_index=True)
    out.to_csv(root/'volume.csv.gz',index=False)
    models=[]
    for key,v in out.groupby(['L','q','state','K']):
        for lo in [2,4,6]:
            for sat in [.1,.25,.4]:
                r=v[(v.l>=lo)&(v.fraction<=sat)]
                u=dict(zip(['L','q','state','K'],key),lo=lo,sat=sat,n=len(r),hi=r.l.max(),l50=v[v.fraction>=.5].l.min(),l90=v[v.fraction>=.9].l.min(),status='短区間')
                if len(r)>=5 and r.l.max()>=2*lo:
                    y=np.log(r.V.to_numpy());x=r.l.to_numpy()
                    for name,z in [('power',np.log(x)),('exp',x)]:
                        slope,b0=np.polyfit(z,y,1)
                        u[name]=slope;u[name+'_RMSE']=np.sqrt(np.mean((y-b0-slope*z)**2))
                    u['change']=r.W.iloc[-1]-r.W.iloc[0]
                    u['status']='べき優位' if u['power_RMSE']<.8*u['exp_RMSE'] else '指数優位' if u['exp_RMSE']<.8*u['power_RMSE'] else '判別困難'
                    u['Wmean']=r.W.mean();u['order_difference']=abs(r.W-r.W2).mean()
                models.append(u)
    pd.DataFrame(models).to_csv(root/'growth.csv',index=False)
    print(count,len(out))
if __name__=='__main__':
 root.mkdir(exist_ok=True)
 with (root/'tests.txt').open('x') as f:
    import contextlib
    with contextlib.redirect_stdout(f):tests()
 print((root/'tests.txt').read_text(),flush=True)
 summarize()
