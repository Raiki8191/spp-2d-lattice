from pathlib import Path
import os,sys,ctypes,itertools,hashlib,json
if os.name=='nt':
 k=ctypes.windll.kernel32;k.SetPriorityClass(k.GetCurrentProcess(),0x40)
for key in ['OMP_NUM_THREADS','MKL_NUM_THREADS','OPENBLAS_NUM_THREADS','NUMEXPR_NUM_THREADS']:os.environ[key]='1'
import numpy as np,pandas as pd
from scipy.stats import ks_2samp,wasserstein_distance
out=Path(sys.argv[1]);out.mkdir(exist_ok=True,parents=True)
Q=[0,.01,.05,.06,.07,.1,1];L=[32,64,128,256,512,1024]
spec=dict(A=(32,1024),B=(128,1024),C=(256,1024),D=(32,512),H=(128,1024),ER=(128,1024))
def read(p):return pd.read_csv(p,float_precision='round_trip',low_memory=False)
def inputs():
 root=Path('output/edge27-volume/20261227-010649');r=root/'review27'
 paths=[root/'final-6274f55/trials.csv',r/'exponents.csv',r/'jump.csv',r/'summary.py',r/'verify_all.py']
 if paths[0].exists():
    cols='L q graph run Pm Pp Sm Sp J k rm rp primary cap'.split()
    t=pd.concat([b[b.q.isin(Q)&b.primary&(b.cap==64)] for b in pd.read_csv(paths[0],usecols=cols,chunksize=4000,float_precision='round_trip')],ignore_index=True)
    t['N']=t.L**2
    t.to_csv(out/'sample.csv',index=False)
    for p in paths[1:3]:read(p).loc[lambda d:d.q.isin(Q)].to_csv(out/p.name,index=False)
    (out/'inputs.json').write_text(json.dumps({str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths},indent=2))
 else:
    for p in ['sample.csv','exponents.csv','jump.csv']: (out/p).write_bytes((Path(__file__).parent.parent/p).read_bytes())
 t,e,j=[read(out/p) for p in ['sample.csv','exponents.csv','jump.csv']]
 assert len(t)==36400 and t.run.is_unique and (t.Pm-t.Pp==t.J).all() and (t.N==t.L**2).all() and (t.rm*t.N*2==t.k-1).all() and (t.rp*t.N*2==t.k).all()
 assert (t.cap==64).all() and t.primary.all() and set(t.q)==set(Q)
 assert np.allclose(t.groupby(['q','L'])[['Pm','Pp','Sm','Sp','J']].mean(),j.set_index(['q','L']).sort_index()[['Pm','Pp','Sm','Sp','J']],rtol=1e-12)
 return t,e
def measures(y,w):
 # sorted sample, each column of w contains bootstrap multiplicities
 n=len(y);c=np.vstack([np.zeros(w.shape[1],np.int16),w.cumsum(0,dtype=np.int16)])
 mu=y@w/n;v=y*y@w/n-mu**2;sd=np.sqrt(v*n/(n-1));sk=(y**3@w/n-3*mu*v-mu**3)/v**1.5
 d=dict(mean=mu,sd=sd,cv=sd/mu,skew=sk)
 for key,p in zip(['p05','q1','median','q3','p95'],[.05,.25,.5,.75,.95]):
    a=(n-1)*p;i=int(a);get=lambda j:y[(c<=j).sum(0)-1]
    d[key]=get(i)*(1-a+i)+get(i+1)*(a-i)
 return d,c
def entry(d):
 a={}
 for name,v in d.items():
    a[name]=v[0];a[name+'_lo'],a[name+'_hi']=np.quantile(v[1:],[.025,.975])
 return a
def distance(x,y,u,v,m):
 z=np.union1d(x,y);i=x.searchsorted(z[:-1],'right');j=y.searchsorted(z[:-1],'right')
 dx=np.diff(z);base=u[i,0]/len(x)-v[j,0]/len(y)
 ks=abs(base).max();wd=dx@abs(base)
 assert abs(ks-ks_2samp(x,y,method='asymp').statistic)<1e-10 and np.isclose(wd,wasserstein_distance(x,y),rtol=1e-11)
 # centred CDF bootstrap bands, with the same pair scale for both distributions
 k=[];w=[];a=[]
 for b in range(1,len(m),250):
    s=slice(b,b+250);delta=u[i,s]/len(x)-v[j,s]/len(y);err=np.abs(delta-base[:,None])
    k.extend(err.max(0));w.extend(dx@err);a.extend(dx@abs(delta/m[s]-base[:,None]/m[0]))
 row={'scale':m[0]}
 for key,d,err in [('KS',ks,k),('W',wd,w),('Wrel',wd/m[0],a)]:
    rad=np.quantile(err,.95);row[key]=d;row[key+'_lo']=max(0,d-rad);row[key+'_hi']=min({'KS':1,'Wrel':2}.get(key,np.inf),d+rad)
 return row
def run():
 t,e=inputs();rng=np.random.default_rng(301228);stats=[];pairs=[];used=[];hist=[];scaled=[];slopes=[]
 for q in Q:
    blocks={};weights={}
    for l in L:
        g=t[(t.q==q)&(t.L==l)].sort_values(['graph','run']);blocks[l]=g
        reps=10 if q else 1;n=len(g)//reps
        assert len(g)==(200 if l==1024 else 1000) and (g.groupby('graph').size()==(10 if q else len(g))).all()
        weights[l]=np.repeat(np.vstack((np.ones(n),rng.multinomial(n,np.full(n,1/n),size=2000))).T.astype(np.int16),reps,axis=0)
    for side in ['m','p']:
     for var in 'PS':
        col=var+side;metric=('beta_' if var=='P' else 'gamma_')+side;sgn=1 if var=='P' else -1
        data={}
        for l,g in blocks.items():
            val=g[col].to_numpy();ind=val.argsort();y=val[ind];d,c=measures(y,weights[l][ind]);data[l]=(y,d,c)
            assert np.isclose(d['sd'][0],val.std(ddof=1)) and np.isclose(d['median'][0],np.median(val))
        for mode,(lo,hi) in dict(raw=(32,1024),**spec).items():
            if (mode=='H' and q>.07) or (mode=='ER' and q!=1):continue
            meta=dict(q=q,side=side,var=var,mode=mode)
            if mode in ['raw','H','ER']:
                exponent=dict(raw=(0,0),H=(0,1),ER=(.21,.55))[mode][var=='S'];low=high=np.nan
            else:
                rec=e[(e.q==q)&(e.metric==metric)&(e.Lmin==lo)&(e.Lmax==hi)]
                assert len(rec)==1
                r=rec.iloc[0];exponent=r.estimate;low=r.low;high=r.high
                assert low<=exponent<=high
            ls=[l for l in L if l>=lo];values={};means={}
            used.append(dict(**meta,metric=metric,estimate=exponent,low=low,high=high,Lmin=lo if mode in 'ABCD' else None,Lmax=hi if mode in 'ABCD' else None,plot_min=lo))
            for l in ls:
                y,d,c=data[l];factor=(l*l)**(sgn*exponent);values[l]=y*factor;means[l]=d['mean']*factor
                stats.append(dict(**meta,L=l,N=l*l,n=len(y),units=len(y)//(10 if q else 1),factor=factor,**entry({k:v if k in ['cv','skew'] else v*factor for k,v in d.items()})))
                if mode!='raw':scaled.append(pd.DataFrame(dict(**meta,L=l,run=blocks[l].run,value=blocks[l][col]*factor)))
            if mode=='B':
                x=np.log(np.square(ls));x-=x.mean()
                slope=-sgn*x@np.log(np.stack([data[l][1]['sd'] for l in ls]))/(x@x)
                slopes.append(dict(**meta,mean_exp=exponent,**entry(dict(sd_exp=slope,difference=slope-exponent)),ratio=stats[-1]['sd']/stats[-4]['sd']))
            for l,h in itertools.combinations(ls,2):
                pairs.append(dict(**meta,L1=l,L2=h,**distance(values[l],values[h],data[l][2],data[h][2],(means[l]+means[h])/2)))
            for bins in ([20,30,40,60] if mode=='B' else [30]):
                sub=ls[2:] if mode=='raw' else ls
                edges=np.histogram_bin_edges(np.concatenate([values[l] for l in sub]),bins=bins)
                for l in sub:
                    a=np.histogram(values[l],edges)[0];density=a/(len(values[l])*np.diff(edges))
                    assert sum(a)==len(values[l]) and abs(density@np.diff(edges)-1)<1e-12
                    hist.append(pd.DataFrame(dict(**meta,L=l,bins=bins,left=edges[:-1],right=edges[1:],count=a,density=density)))
    print(q,flush=True)
 for name,items in [('summary',stats),('pairs',pairs),('used',used),('width',slopes)]:
    pd.DataFrame(items).to_csv(out/(name+'.csv'),index=False)
 pd.concat(hist).to_csv(out/'hist.csv',index=False)
 pd.concat(scaled).pivot(index=['q','side','mode','L','run'],columns='var',values='value').to_csv(out/'scaled.csv.gz')
if __name__=='__main__':run()
