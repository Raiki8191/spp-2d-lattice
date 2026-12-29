from volume import *
import subprocess as sp,tempfile,functools
sys.path.insert(0,'scripts/edgeplus')
from distance import fit
core=[0,.01,.04,.05,.0525,.055,.0575,.06,.07,.08,.09,.1,1.]
def graphid(l,q,i):
    return f'E{l}q{round(q*10000):05}_{i:03}'
def tasks():
    for mode in ['rep','init']:
        for l in L:
            for q in Q:yield (mode,l,q,0)
    for i in range(1,50):
        for l in [128,256]:
            for q in core:yield ('replay',l,q,i)
    for workers in [4,6,8]:
        for i,q in enumerate([0,.05,.08,.1,1.,.05,.08,1.][:workers]):yield ('speed',128,q,workers*100+i)
    for l in [128,256,512,1024]:
        for q in [0,.05,.08,.1,1.]:yield ('bench',l,q,0)
    for l in L:
        for q in Q:yield ('ctrl',l,q,0)
def key(j):return j[0]+'_'+graphid(*j[1:])
def schedule(j):
    mode,l,q,i=j
    return 267000000000000+list(['rep','init','replay','bench','ctrl','speed']).index(mode)*10**9+([32,64,128,256,512,1024].index(l)*19+Q.index(q))*1000000+i*1000
def raw(j,tmp,limit=None):
    mode,l,q,i=j;name=graphid(l,q,i);p=data/(name+'.zip')
    seed=schedule(j);run=name+'_0'
    if mode in ['bench','speed']:
        gs=seed+400;ps=seed+401;bseed=seed+410
    else:
        with zipfile.ZipFile(p) as z:
            r=next(csv.DictReader(io.StringIO(z.read('stats.csv').decode())))
            assert r['run']==run
            gs=int(r['graph_seed']);ps=int(r['pair_seed'])
            assert gs==old.job(l,q,i,10)[3] and ps==gs+1
            bseed=gs+99 if mode=='init' else int(r['mass_seed'])
            mass={int(h['sources']):h for h in csv.DictReader(io.StringIO(z.read('mass.csv').decode())) if h['run']==(name if mode=='init' else run)}
    if mode=='ctrl':bseed=seed+500
    limit=limit or (2048 if mode in ['bench','speed'] else l*l)
    args=['java','-XX:+UseSerialGC','-Xmx1800m','-cp',str(root/'classes')+';'+str(old.base/'classes'),'spp.Probe',l,q,gs,ps,mode,p,tmp,bseed,limit]
    log=sp.check_output(list(map(str,args)),text=True)
    costs=[];fields={}
    meta=dict(mode=mode,L=l,q=q,id=key(j),source=run if mode not in ('bench','speed') else '',graph_seed=gs,pair_seed=ps,bfs_seed=bseed,seed=seed)
    if mode=='ctrl':return meta,log
    for line in log.splitlines():
        k,*v=line.split()
        if k=='cost':costs.append(list(map(int,v)))
        else:fields[k]=v
    gen,spp,restore,k,rewired=map(int,fields['info'])
    M,short,inside,depth,peak=map(int,fields['net'])
    meta.update(M=M,short=short,inside=inside,k=k,peak=peak,gen=gen/1e9,spp=spp/1e9,restore=restore/1e9)
    start=time.perf_counter()
    x=np.fromfile(tmp,'>i4')
    assert x[0]==M and x[1]==min(M,limit)
    h=np.zeros((int(x[1]),depth),np.int32);a=2
    for idx in range(len(h)):
        d=int(x[a]);h[idx,:d]=x[a+1:a+1+d];a+=d+1
    assert a==len(x) and (h[:,0]==1).all() and (h.sum(1)==M).all() and h.min()>=0
    if mode not in ['bench','speed']:
        assert rewired==int(r['rewired'])
        for b,u in mass.items():
            sh=np.fromstring(u['shell_cumulative'].replace(':',' '),sep=' ',dtype=np.int64).reshape(-1,2)[:,0]
            assert np.array_equal(h[:b].sum(0),np.pad(sh,(0,depth-len(sh))))
            assert (k,M,short,inside)==tuple(int(u[t]) for t in ['k','G','shortcuts','inside'])
        if mode!='init':assert k==int(r['k'])-1 and M==float(r['Pm'])*l*l
        if mode=='replay':
            expected=[float(r[t])*l*l for t in ['J','J_request','Pm','Pp']]+[float(r[t]) for t in ['Sm','Sp','accepted','tc','t_end','ties','max_path_length','success_index','position','length']]
            assert list(map(float,fields['trial']))==expected
    meta['read']=time.perf_counter()-start
    return meta,h,np.array(costs)
def stats(v,t,relative=False):
    y=np.asarray(v);e=y-t
    a=np.abs(e);rel=np.divide(a,np.abs(t),out=np.full_like(a,np.nan),where=np.abs(t)>1e-8)
    score=rel if relative else a
    vals=[y.mean(),np.mean(e),a.mean(),rel[np.isfinite(rel)].mean() if np.isfinite(rel).any() else np.nan,np.sqrt(np.mean(e*e)),*np.percentile(score,[50,90,95,99]),e.std(ddof=1),score.mean(),score.std(ddof=1)*1.96/np.sqrt(len(y))]
    vals.extend([(score<=z).mean() for z in ([.05,.02,.01,.005] if relative else [.05,.02,.01,.005])])
    return vals
cols='mean bias MAE MRE RMSE median p90 p95 p99 sd score half95 hit05 hit02 hit01 hit005'.split()
def evaluate(j,h,meta,costs,save):
    start=time.perf_counter();m,depth=h.shape
    assert m==meta['M']
    ref=h.mean(0);v,w,_,_=dims(ref);refe=ell(ref);refdf=fit(v,.25)[-1]
    # A new permutation of ALL sources for each replicate; K values are nested.
    draws=np.empty((len(K),100,depth))
    for i in range(100):
        idx=np.random.default_rng(meta['seed']+i).permutation(m)[:K[-1]]
        a=0;acc=np.zeros(depth)
        for ki,b in enumerate(K):
            b=min(m,b);acc+=h[idx[a:b]].sum(0);draws[ki,i]=acc/b;a=b
    r=np.arange(depth);bands=np.searchsorted([.01,.05,.1,.25,.5,.75,.9],v/m,side='right')
    curves=[];rows=[];est=[];samples=[]
    for ki,k in enumerate(K):
        a=draws[ki];vv,ww,_,_=dims(a);e=ell(a)
        df=np.array([fit(y,.25)[-1] for y in vv])
        est.append([k,min(k,m),refe,refdf,np.isfinite(df).sum(),*stats(e,refe,True)])
        def add(tag,beta,x,y):
            rows.append([k,min(k,m),tag,beta,*stats(x,y)])
        if np.isfinite(refdf) and np.isfinite(df).sum()>1:add('df',-1,df[np.isfinite(df)],refdf)
        # Repeat-wise means over radii, then Monte Carlo intervals over 100 draws.
        for tag,y,z in [('A',a,ref),('V',vv,v),('W',ww,w)]:
            err=y-z
            for b in [-1,*range(8)]:
                keep=(r>0)&((bands==b) if b!=-1 else (r>0))
                if not keep.any():continue
                u=y[:,keep];t=z[keep]
                ab=abs(u-t);res=stats(u,t)
                res[9]=np.std((u-t).mean(1),ddof=1)
                res[11]=ab.mean(1).std(ddof=1)*.196
                rows.append([k,min(k,m),tag,b,*res])
            curves.append(np.stack([y.mean(0),err.mean(0),abs(err).mean(0),np.sqrt((err**2).mean(0)),y.std(0,ddof=1),*np.percentile(abs(err),[50,90,95,99],axis=0)]).astype('f4'))
        # Matched radii for estimating the source component of pooled means.
        idx=np.minimum([4,8,16,32,64,128],depth-1)
        aa=a[:,idx].copy();aa[:,np.array([4,8,16,32,64,128])>=depth]=0
        samples.append(np.column_stack((e,df,aa,vv[:,idx])))
    meta.update(analysis=time.perf_counter()-start,ell=refe,df=refdf)
    np.savez_compressed(save,meta=json.dumps(meta),costs=costs,ref=ref,curves=curves,errors=np.array(rows,dtype='U24'),distance=est,samples=np.array(samples,dtype='f4'))
def compute(j,save,folder):
    start=time.perf_counter()
    with tempfile.TemporaryDirectory(dir=folder) as temp:
        result=raw(j,Path(temp)/'hist.bin')
        meta=result[0]
        if j[0]=='ctrl':np.savez_compressed(save,meta=json.dumps(meta),ctrl=result[1])
        elif j[0] in ['bench','speed']:
            _,h,c=result
            times=[]
            for b in c[:,0]:
                ts=time.perf_counter();a=h[:b].mean(0);v,w,cc,t=dims(a);ell(a);fit(v,.25)
                times.append(time.perf_counter()-ts)
            np.savez_compressed(save,meta=json.dumps(meta),costs=c,times=times,ref=a)
        else:evaluate(j,result[1],meta,result[2],save)
    return time.perf_counter()-start
if __name__=='__main__':
 for j in [('rep',32,0,0),('init',32,.05,0),('replay',128,.08,1),('ctrl',32,.05,0)]:
    dest=root/('test_'+key(j)+'.npz')
    with dest.open('xb') as f:elapsed=compute(j,f,root)
    with np.load(dest) as u:print(elapsed,u['meta'])
