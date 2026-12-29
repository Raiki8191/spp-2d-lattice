"""Edge 40: paired graph bootstrap, conditional on the 100 designated histories in each cell."""
import os
for key in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','OMP_NUM_THREADS','BLIS_NUM_THREADS'):
    os.environ[key]='1'
import collections,csv,gzip,json,math
from pathlib import Path
import numpy as np
import pandas as pd

ROOT=Path(__file__).resolve().parent
H=ROOT.parents[1]/'edge38/20261229-0226'
W=ROOT.parents[1]/'edge39-global-dimension/20261229-131917'
OLD=next(H.glob('10_*'))
Q=[0,500,525,550,575,600]
NEW=Q[2:5]
LS=[64,128,256,512,1024]
POINTS=['P'+str(i) for i in (99,95,90,85,80,75,70,65,60,55,50)]
MAJOR=['P90','P80','P70','P60','P50']
PRIMARY=['init','jump']+POINTS
SITES=PRIMARY+['p'+str(i) for i in [0,5,10,20,30,40,50,*range(100,701,50)]]+['t'+str(i) for i in (25,50,75,90,95,100,105,110)]
SUB=['0.01','0.02','pre','post','cross_before','cross_jump','cross_after','left','right']
B=2000
SCALARS='G ell P p after short shortG edgesG density far farG degree shortRate initialShort localRate gccRate'.split()
V0='V0 withEll withoutEll Rshort retained'.split()
def require(c,t):
    if not c: raise ValueError(str(t))
def equal(a,b,ctx,tol=2e-10):
    if not np.allclose(a,b,atol=tol,rtol=tol,equal_nan=True):raise ValueError((ctx,str(a)[:120],str(b)[:120]))
def read(p):return pd.read_csv(p,encoding='utf-8-sig',float_precision='round_trip',low_memory=False)
def rows(p):
    with open(p,encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def save(p,df):
    t=p.with_name(p.name+'.part')
    if not isinstance(df,pd.DataFrame):df=pd.DataFrame(df)
    df.to_csv(t,index=False,encoding='utf-8-sig',compression={'method':'gzip','compresslevel':3} if p.suffix=='.gz' else None)
    os.replace(t,p)
def weights(l,u):
    g=100 if u==0 else 10
    rng=np.random.default_rng([3800,l,u])
    return np.repeat(rng.multinomial(g,np.full(g,1/g),B),100//g,axis=1).astype(float)
def bounds(x):
    finite=x[np.isfinite(x)]
    return np.percentile(finite,[2.5,97.5]) if len(finite) else (np.nan,np.nan)
def add_ci(row,key,y,point=None,check=True):
    lo,hi=bounds(y)
    if point is not None:
        row[key]=point
        if check and np.isfinite(point) and np.isfinite(lo):
            eps=1e-9*(1+abs(point))
            require(lo-eps<=point<=hi+eps,('outside percentile interval',key,point,lo,hi,
                     {k:row.get(k) for k in ['L','u','site','subset']}))
    row[key+'Lo']=lo;row[key+'Hi']=hi
def divide(a,b):
    return np.divide(a,b,where=b>0,out=np.full(np.broadcast_shapes(np.shape(a),np.shape(b)),np.nan))
def vsite(s):
    return s in MAJOR+['init','jump','t50','t90','t100'] or s.startswith('p')
def state_data(d,k):
    a=d['states'][str(k)]
    return {key:v for key,v in a.items() if key not in ('A','V','D','shell')}|{'shell':np.asarray(a['shell'],dtype=np.float64)}
def gather(d,i,sites,sub,logs,history):
    n=d['N'];u=d['u'];l=d['L'];kstar=d['best']
    old=d['old']
    require(d['origin']=='production' and n==d['C']==l*l and d['loc']['jump']==int(old['k'])-1==kstar-1
            and d['loc']['init']==0 and old['run']==d['run'],d['run'])
    require(set(d['cross'])==set(POINTS) and set(d['loc'])|set(POINTS)==set(SITES),d['run'])
    base={k:d[k] for k in ['run','id','L','q','u','N','C','best','seconds','bfs','vBFS']}
    base.update({k:old[k] for k in ['graph_seed','pair_seed','path_seed','k','Pm','Pp','Sm','Sp','ties','J']})
    history.append(dict(base,source='edge40' if u in NEW else 'edge38'))
    base.pop('k')
    compact={int(k):state_data(d,k) for k in d['states']}
    for k,a in compact.items():
        require(a['k']==k and a['K']==min(a['G'],64) and a['P']==a['G']/n and
                a['p']==k/(2*n) and a['after']==int(k>=kstar),d['run'])
        a['gccRate']=a['shortG']/a['initialShort'] if a['initialShort'] else None
        if a['Rshort'] is not None:
            equal(a['Rshort'],1-a['withEll']/a['withoutEll'],d['run'])
            equal(a['retained'],a['V0']/a['G'],d['run'])
    used=[]
    for s in SITES:
        if s not in d['loc']:
            require(d['cross'][s]['stage']=='initial_below' and compact[0]['P']<int(s[1:])/100,s)
            logs.append(dict(base,site=s,stage='initial_below',targetP=int(s[1:])/100))
            continue
        a=compact[d['loc'][s]]
        used.append(s)
        sites[s].append((i,a))
        log=dict(base,site=s,**{k:v for k,v in a.items() if k!='shell'})
        log['V0planned']=vsite(s)
        if s in POINTS:
            t=int(s[1:])/100
            c=d['cross'][s];left=compact[c['left']];right=compact[c['right']]
            stage='before' if c['right']<kstar else 'jump' if c['right']==kstar else 'after'
            require(left['P']>=t>right['P'] and c['left']+1==c['right'] and c['stage']==stage,s)
            require(a['k']==(c['left'] if (left['G']+right['G'])*100<=2*int(s[1:])*n else c['right']),s)
            if s in MAJOR:require(all(x['V0'] for x in (left,right)),('missing V0',s,d['run']))
            e=a['P']-t;log.update(targetP=t,error=e,**c)
            for tol in (.01,.02):
                if abs(e)<=tol+1e-12:sub[s,str(tol)].append((i,a))
            sub[s,'post' if a['after'] else 'pre'].append((i,a))
            sub[s,'cross_'+stage].append((i,a))
            for side,x in [('left',left),('right',right)]:
                sub[s,side].append((i,x))
                log.update({side+'_'+k:x[k] for k in ['P','G','ell','after','shortG','density',*V0]})
        logs.append(log)
    return used

def calc(l,u,s,entries,w,draws=None,curves=None,subset='main'):
    ix=np.array([i for i,_ in entries],int)
    a=[v for _,v in entries];n=len(a);graphs=len(np.unique(ix//10)) if u else int(n>0)
    row=dict(L=l,q=u/10000,u=u,site=s,subset=subset,n=n,graphs=graphs,units=graphs if u else n,
             missing=100-n if subset=='main' else None,plannedV0=vsite(s),validDraws=0)
    if not n:return row
    wt=w[:,ix];den=wt.sum(1)
    row['validDraws']=int((den>0).sum())
    keys=SCALARS+(V0 if vsite(s) else [])
    z=np.array([[d.get(k) for k in keys] for d in a],float)
    ok=np.isfinite(z)
    pooled=divide(wt@np.nan_to_num(z),wt@ok.astype(float))
    for j,k in enumerate(keys):
        m=ok[:,j];row[k+'N']=int(m.sum())
        if not m.any():continue
        x=z[m,j].mean();b=pooled[:,j]
        add_ci(row,k,b,x,check=subset=='main' and k in ('G','ell','Rshort','retained'))
        if draws is not None and k in ['G','ell','Rshort','retained','shortG','density']:draws[s+'_'+k]=b
    if s in POINTS:
        target=int(s[1:])/100
        err=z[:,keys.index('P')]-target
        row.update(targetP=target,MAE=np.abs(err).mean(),bias=err.mean(),
                   within01=int((np.abs(err)<=.01+1e-12).sum()),within02=int((np.abs(err)<=.02+1e-12).sum()))
    if curves is None:return row
    width=max(len(d['shell']) for d in a)
    shells=np.zeros((n,width))
    for j,d in enumerate(a):shells[j,:len(d['shell'])]=d['shell']/d['K']
    A=shells.mean(axis=0);V=A.cumsum();r=np.arange(width);D=r*A/V
    equal(V[-1],row['G'],s)
    equal((shells@r)/(shells.sum(1)-1),z[:,keys.index('ell')],s)
    frame=dict(L=l,q=u/10000,u=u,site=s,r=r,n=n,graphs=graphs,support=(shells>0).sum(0),A=A,V=V,D=D,fraction=V/V[-1])
    for name in ['A','V','D','fraction']:
        for suffix in ['Lo','Hi']:frame[name+suffix]=np.empty(width)
    wnorm=divide(wt,den[:,None])
    vol=shells.cumsum(1)
    end=wnorm@vol[:,-1]
    best=np.full(B,-np.inf);where=np.zeros(B,int)
    for j in range(0,width,128):
        sl=slice(j,j+128)
        a1=wnorm@shells[:,sl];v1=wnorm@vol[:,sl];d1=r[sl]*a1/v1
        idx=np.argmax(d1,1);mx=d1[np.arange(B),idx];change=mx>best
        where[change]=(idx+j)[change];best[change]=mx[change]
        for name,val in [('A',a1),('V',v1),('D',d1),('fraction',v1/end[:,None])]:
            pct=np.percentile if np.isfinite(val).all() else np.nanpercentile
            frame[name+'Lo'][sl],frame[name+'Hi'][sl]=pct(val,[2.5,97.5],axis=0)
    best[den==0]=np.nan
    # Selection of the maximum and its discrete location is non-smooth; also give
    # the envelope of pointwise bands and the fraction reached at the peak.
    add_ci(row,'Dmax',best,D.max(),check=False)
    add_ci(row,'rmax',np.where(den>0,where,np.nan),D.argmax(),check=False)
    row.update(peakFraction=V[D.argmax()]/V[-1],peakShift=np.nanmean(best)-D.max(),
               peakOutside=not (row['DmaxLo']-1e-9<=D.max()<=row['DmaxHi']+1e-9))
    for k in (8,16,32,64,128):
        row[f'D{k}']=D[k] if k<width else 0.
        row[f'fraction{k}']=V[min(k,width-1)]/V[-1]
        row[f'saturated{k}']=bool(k>=width-1)
    if draws is not None:draws[s+'_Dmax']=best
    curves.append(pd.DataFrame(frame))
    return row

def analyse_group(l,u,records,dest,guard,refs,anchors,verify=True):
    sites=collections.defaultdict(list);sub=collections.defaultdict(list)
    logs=[];history=[];summary=[];sens=[];curves=[];draws={};influence=[];checks=[]
    for i,d in enumerate(records):
        if i%10==0:guard()
        require(d['L']==l and d['u']==u and d['q']==u/10000,(l,u))
        gather(d,i,sites,sub,logs,history)
    ids=[x['id'] for x in history]
    require(len(ids)==100 and len(set(ids))==10 and all(ids[i]==ids[i//10*10] for i in range(100)),ids)
    for seed in ['pair_seed','path_seed','run']:require(len(set(a[seed] for a in history))==100,seed)
    if u:require(len(set(a['graph_seed'] for a in history))==10,'graphs')
    w=weights(l,u)
    prior=refs if u not in NEW else anchors
    for s in SITES:
        guard()
        a=calc(l,u,s,sites[s],w,draws,curves)
        summary.append(a)
        if s in POINTS:
            for mode in SUB:
                part=calc(l,u,s,sub[s,mode],w,subset=mode)
                sens.append(part)
                if mode.startswith('cross_'):a[mode]=part['n']
            require(sum(a['cross_'+k] for k in ('before','jump','after'))==a['n'],s)
        if s in MAJOR and u:
            for group in range(10):
                for key in ['ell','G','retained','Rshort','shortG']:
                    vals=[x[key] for i,x in sites[s] if i//10!=group and x.get(key) is not None]
                    y=np.mean(vals) if vals else np.nan
                    influence.append(dict(L=l,u=u,q=u/10000,site=s,excluded=ids[10*group],metric=key,
                                          n=len(vals),estimate=y,delta=y-a.get(key,np.nan)))
        if not verify or (u in NEW and s not in ('init','jump')):continue
        old=prior.loc[(u,s)]
        require(a['n']==int(old.n) and a['graphs']==int(old.graphs),(l,u,s))
        if not a['n']:continue
        keys=['G','ell','Dmax','rmax']+(['shortG','density','retained','Rshort'] if u not in NEW else [])
        for k in keys:
            if not np.isfinite(old.get(k,np.nan)):continue
            if k in V0 and not vsite(s):continue
            for suffix in ([''] if k=='rmax' else ['','Lo','Hi']):
                f=k+suffix
                equal(a[f],old[f],(l,u,s,f),2e-8)
            checks.append(dict(L=l,u=u,q=u/10000,site=s,metric=k,reference=old[k],actual=a[k],delta=a[k]-old[k]))
    if verify:
        frame=read(OLD/f'curves{l}_{u}.csv.gz')
        for c in curves:
            s=c.site.iloc[0]
            if u in NEW and s not in ('init','jump'):continue
            old=frame.loc[frame.site==s]
            for key in ['r','A','V','D','fraction']:
                equal(c[key].to_numpy(),old[key].to_numpy(),(l,u,s,key),2e-8)
        if u not in NEW:
            with np.load(OLD/f'draws{l}_{u}.npz') as archive:
                for key in draws:
                    if key in archive:equal(archive[key],draws[key],(l,u,key),2e-8)
    save(dest/f'curves{l}_{u}.csv.gz',pd.concat(curves,ignore_index=True))
    p=dest/f'draws{l}_{u}.npz'
    with open(p.with_suffix('.tmp'),'wb') as stream:np.savez_compressed(stream,**draws)
    os.replace(p.with_suffix('.tmp'),p)
    return summary,sens,logs,history,influence,checks

def input_records(l,u):
    source=ROOT if u in NEW else next(H.glob('02_*'))
    folder=ROOT/'production' if u in NEW else next(H.glob('03_*'))
    group=[x for x in rows(source/'plan.csv') if int(x['u'])==u and int(x['L'])==l]
    require(len(group)==10,(l,u))
    for x in group:
        for j in range(10):
            run=x['id']+'_'+str(j)
            with gzip.open(folder/(run+'.json.gz'),'rt',encoding='utf8') as inp:d=json.load(inp)
            require(d['run']==run and d['id']==x['id'] and int(d['old']['graph_seed'])==int(x['seed']),(x['id'],j))
            yield d
def reference(name,l):
    df=read(OLD/f'{name}{l}.csv').copy()
    return df.assign(u=(df.q*10000).round().astype(int)).set_index(['u','site'],verify_integrity=True).sort_index()
def analyse_size(l,dest,guard):
    tables=['summary','sensitivity','locations','histories','influence','checks']
    acc=[[] for _ in tables]
    refs=reference('summary',l);anchors=reference('anchors',l)
    for u in Q:
        guard()
        print('aggregate',l,u,flush=True)
        out=analyse_group(l,u,input_records(l,u),dest,guard,refs,anchors)
        for a,b in zip(acc,out):a.extend(b)
    require(len(acc[0])==246 and len(acc[3])==600 and len({x['run'] for x in acc[3]})==600,l)
    for name,t in zip(tables,acc):save(dest/f'{name}{l}.csv',t)
