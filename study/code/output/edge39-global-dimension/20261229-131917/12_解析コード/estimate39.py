"""SPP edge38 -> edge39. Read only the sealed measurement campaign."""
import os
for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','BLIS_NUM_THREADS','VECLIB_MAXIMUM_THREADS'):
    os.environ[key]='1'
import numpy as np
import pandas as pd
from pathlib import Path
import hashlib, json, gzip, csv, math, collections
ROOT=Path(__file__).resolve().parents[1]
H=ROOT.parents[1]/'edge38/20261229-0226'
F={i:next(ROOT.glob('%02d_*'%i)) for i in range(1,14)}
LS=[64,128,256,512,1024]
QS=[0.,.01,.02,.03,.04,.05,.06,.07,.10,1.]
P=['P'+str(i) for i in (99,95,90,85,80,75,70,65,60,55,50)]
SITES=['init']+P+['jump']
MAJOR=['init','P90','P80','P70','P60','P50']
SUB=['0.01','0.02','pre','left','right']
B=2000
def sha(p):
    with open(p,'rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def check(ok,detail):
    if not ok:raise ValueError(str(detail))
def read(p):return pd.read_csv(p,float_precision='round_trip')
def js(p):return json.loads(p.read_text('utf-8-sig'))
def save(df,p):
    tmp=p.with_suffix('.part')
    df.to_csv(tmp,index=False,encoding='utf-8-sig',compression={'method':'gzip','compresslevel':3} if p.suffix=='.gz' else None)
    os.replace(tmp,p)
def ci(v):
    a=v[1:];a=a[np.isfinite(a)]
    if not len(a):return np.nan,np.nan
    return tuple(np.percentile(a,[2.5,97.5]))
def weights(l,q):
    g=10 if q else 100
    rng=np.random.default_rng([3800,l,round(q*10000)])
    return np.vstack([np.ones(100),np.repeat(rng.multinomial(g,np.full(g,1/g),B),100//g,axis=1)])
def avg(w,x):
    ok=np.isfinite(x)
    den=w@ok.astype(float)
    return np.divide(w@np.where(ok,x,0.),den,where=den>0,out=np.full(len(w),np.nan))
def close(a,b,desc):
    if not np.allclose(a,b,rtol=1e-10,atol=1e-11,equal_nan=True):raise ValueError((desc,str(a)[:140],str(b)[:140]))
def rawblock(files,l,q,ids,guard):
    out=[]
    for j,i in enumerate(ids):
        if j%20==0:guard()
        p=files/(i+'.json.gz')
        with gzip.open(p,'rt',encoding='utf8') as st:x=json.load(st)
        check(x['run']==i and x['origin']=='production' and x['L']==l and x['q']==q and x['C']==x['N']==l*l,i)
        check(x['loc']['jump']==x['best']-1 and x['loc']['init']==0,i)
        for name in P:
            c=x['cross'][name]
            if c['stage']=='initial_below':
                check(name not in x['loc'] and x['states']['0']['P']<int(name[1:])/100,i)
                continue
            j1,j2=c['left'],c['right']
            check(c['stage']==('before' if j2<x['best'] else 'jump' if j2==x['best'] else 'after'),(i,name,'crossing'))
            a=x['states'][str(j1)];b=x['states'][str(j2)]
            target=int(name[1:])
            check(j1+1==j2 and a['G']*100>=target*l*l>b['G']*100,(i,name))
            check(x['loc'][name]==(j1 if (a['G']+b['G'])*100<=2*target*l*l else j2),(i,name))
            out.append((i,name,j1,j2,a['G'],a['ell'],b['G'],b['ell']))
    return pd.DataFrame(out,columns='run site leftK rightK leftG leftell rightG rightell'.split()).set_index(['run','site'])
def inputs(l,q,guard,raw=True):
    """One q and size. Match exact design and row order, never concatenate sites as independent trials."""
    t=next(H.glob('10_*'));u=round(q*10000)
    check(js(t/f'done{l}.json')['count']==1000,l)
    # CSV reads are cached only within this size.
    if getattr(inputs,'size',None)!=l:
        inputs.cache={}
        for name in ('locations','summary','sensitivity','audit'):
            p=t/f'{name}{l}.csv'
            cols='id run graph_seed pair_seed path_seed L q site K best k G P ell after stage Rshort retained'.split()
            kw=dict(usecols=cols,low_memory=False) if name=='locations' else {}
            inputs.cache[name]=pd.read_csv(p,float_precision='round_trip',**kw)
        inputs.size=l
    def table(name):
        d=inputs.cache[name]
        return d[(d.q==q)&(d.L==l)]
    audit=table('audit')
    ids=audit.run.tolist()
    plan=read(next(H.glob('02_*'))/'plan.csv')
    group=plan[(plan.u==u)&(plan.L==l)]
    check(ids==[f'{i}_{j}' for i in group.id for j in range(10)] and len(set(ids))==100,(l,q))
    check(np.array_equal(audit.graph_seed,np.repeat(group.seed.values,10)),(l,q,'order'))
    z=table('locations');z=z[z.site.isin(SITES)].set_index(['run','site'])
    idx=pd.MultiIndex.from_product([ids,SITES],names=['run','site'])
    check(z.index.is_unique and len(z)==1300 and z.index.difference(idx).empty,(l,q))
    z=z.reindex(idx)
    check((z.G.isna()==(z.stage=='initial_below')).all(),(l,q,'missing'))
    ok=z[z.G.notna()]
    check((ok.K==np.minimum(64,ok.G)).all() and (ok.ell>0).all() and (ok.G<=l*l).all(),(l,q,'ranges'))
    close(ok.G/(l*l),ok.P,'G/N')
    check((ok.after==(ok.k>=ok.best)).all(),(l,q,'event side'))
    check((z.xs('jump',level='site').k==audit.best.values-1).all() and (z.xs('init',level='site').k==0).all(),(l,q,'anchor'))
    if raw:
        z=z.join(rawblock(next(H.glob('03_*')),l,q,ids,guard),validate='one_to_one').reindex(idx)
    sub=table('sensitivity').set_index(['site','subset'])
    edge=table('summary').set_index('site')
    w=weights(l,q);records=[];samples={}
    with np.load(t/f'draws{l}_{u}.npz') as boot:
        for site in SITES:
            a=z.xs(site,level='site').reindex(ids);m=a.G.notna().to_numpy()
            target=int(site[1:])/100 if site in P else np.nan
            dev=np.abs(a.P.to_numpy()-target)
            if site in P:
                check(a.loc[m,'stage'].isin(['before','jump','after']).all(),site)
                if raw:
                    check(np.array_equal(a.loc[m,'leftK']+1,a.loc[m,'rightK']),site)
                    check(np.array_equal(a.loc[m,'stage'],np.where(a.loc[m,'rightK']<a.loc[m,'best'],'before',
                          np.where(a.loc[m,'rightK']==a.loc[m,'best'],'jump','after'))),site)
                    check(((a.loc[m,'k']==a.loc[m,'leftK'])|(a.loc[m,'k']==a.loc[m,'rightK'])).all(),site)
                    close(a.loc[m,'G'],np.where(a.loc[m,'k']==a.loc[m,'leftK'],a.loc[m,'leftG'],a.loc[m,'rightG']),site)
                    close(a.loc[m,'ell'],np.where(a.loc[m,'k']==a.loc[m,'leftK'],a.loc[m,'leftell'],a.loc[m,'rightell']),site)
            for mode in ['main']+(SUB if site in P else []):
                if mode in ('left','right') and not raw:continue
                keep=m.copy()
                if mode in ('0.01','0.02'):keep &= dev<=float(mode)+1e-12
                if mode=='pre':keep &= a.after.to_numpy()==0
                side=mode if mode in ('left','right') else ''
                arr=a[[side+'G',side+'ell']].to_numpy(dtype=float,copy=True)
                arr[~keep,:]=np.nan
                y=np.column_stack([avg(w,x) for x in arr.T])
                ref=edge.loc[site] if mode=='main' else sub.loc[(site,mode)]
                n=int(keep.sum());graphs=a.id[keep].nunique() if q else int(n>0)
                check(n==int(ref.n) and graphs==int(ref.graphs),(q,l,site,mode))
                if n:
                    check(np.isfinite(arr[keep]).all(),(q,l,site,mode))
                    for j,k in enumerate(('G','ell')):
                        close(y[0,j],ref[k],(q,l,site,mode,k))
                        close(ci(y[:,j]),[ref[k+'Lo'],ref[k+'Hi']],(q,l,site,mode,k,'CI'))
                        if mode=='main':
                            old=boot[site+'_'+k]
                            close(y[1:,j],old,(q,l,site,k,'draws'))
                            y[1:,j]=old
                            y[0,j]=ref[k]
                samples[mode,site]=y
                kval=a[side+'K' if side else 'k'].to_numpy()
                row=dict(q=q,L=l,site=site,subset=mode,n=n,graphs=graphs,units=graphs if q else n,
                         missing=int((~m).sum()),targetP=target,P=y[0,0]/(l*l),
                         MAE=np.mean(np.abs(arr[keep,0]/(l*l)-target)) if n else np.nan,
                         afterFraction=np.mean(kval[keep]>=a.best.to_numpy()[keep]) if n else np.nan,
                         validDraws=np.isfinite(y[1:,0]).sum(),**{k:int((a.stage[keep]==k).sum()) for k in ('before','jump','after')})
                for j,k in enumerate(('G','ell')):
                    row[k]=y[0,j];row[k+'Lo'],row[k+'Hi']=ci(y[:,j])
                if mode=='main':
                    for k in ['Rshort','retained']:
                        for suffix in ('','Lo','Hi','N'):
                            row[k+suffix]=ref.get(k+suffix,np.nan) if site in MAJOR or site=='jump' else np.nan
                records.append(row)
    return records,samples,z.reset_index()
def slopes(stack):
    # B+1 rows, sizes, 2 coordinates. Incomplete draws are excluded as pairs.
    x,y=np.moveaxis(np.log(stack),2,0)
    dx=x-x.mean(axis=1,keepdims=True)
    num=np.sum(dx*(y-y.mean(axis=1,keepdims=True)),1)
    den=np.sum(dx*dx,1)
    good=(np.diff(x,axis=1)>0).all(1)&(den>0)
    return np.divide(num,den,out=np.full(len(x),np.nan),where=good)
def estimate(b):
    lo,hi=ci(b)
    n=int(np.isfinite(b[1:]).sum())
    status=('missing' if not np.isfinite(b[0]) else 'insufficient_draws' if n<2 else
            'nonpositive' if b[0]<=0 else 'crosses_zero' if lo<=0 else 'ok')
    r=dict(b=b[0],bLo=lo,bHi=hi,status=status,validDraws=n,nonpositiveDraws=int((b[1:]<=0).sum()),
           D=np.nan,DLo=np.nan,DHi=np.nan)
    if status=='ok':
        r.update(D=1/b[0],DLo=1/hi,DHi=1/lo)
    return r
def dimensions(q,samples):
    out=[];draws={}
    for site in SITES:
        for mode in ['main']+(SUB if site in P else []):
            if (mode,site,LS[0]) not in samples:continue
            stack=np.stack([samples[mode,site,l] for l in LS],axis=1)
            for tag,lo,hi in [('A',0,4),('B',1,4),('C',2,4)]+[(f'{l}-{h}',j,j+1) for j,(l,h) in enumerate(zip(LS,LS[1:]))]:
                b=slopes(stack[:,lo:hi+1])
                r=estimate(b)
                if mode=='main' and np.isfinite(b[0]):
                    independent=np.polyfit(*np.log(stack[0,lo:hi+1]).T,1)[0]
                    close(b[0],independent,(q,site,tag))
                row=dict(q=q,site=site,subset=mode,span=tag,low=LS[lo],high=LS[hi],
                         mid=np.sqrt(LS[lo]*LS[hi]) if hi==lo+1 else np.nan,**r)
                out.append(row)
                if mode=='main':draws[site,tag]=b
    return out,draws
def differences(draws):
    out=[]
    for key,x in draws[.05].items():
        y=draws[.06][key]
        b=y-x
        r=dict(site=key[0],span=key[1],bDiff=b[0],Ddiff=np.nan,DdiffLo=np.nan,DdiffHi=np.nan,Dvalid=0)
        r['bDiffLo'],r['bDiffHi']=ci(b)
        if estimate(x)['status']==estimate(y)['status']=='ok':
            ok=(x>0)&(y>0)
            d=np.full(len(x),np.nan);d[ok]=1/y[ok]-1/x[ok]
            r['Dvalid']=int(ok[1:].sum());r['Ddiff']=d[0]
            r['DdiffLo'],r['DdiffHi']=ci(d)
        out.append(r)
    return pd.DataFrame(out)
