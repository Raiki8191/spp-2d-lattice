from core import *
def block(d,l,q):
 a=d[(d.q==q)&(d.L==l)].sort_values('run')
 n=200 if l==1024 else 1000
 assert len(a)==n and a.run.is_unique
 if q:
    x=a.graph.to_numpy().reshape(-1,10);assert (x==x[:,0,None]).all() and len(np.unique(x))==len(x)
 return a
def resample(d,q,l,idx):
 a=block(d,l,q);fields=['Pm','Sm','J']+(['inv_Pm','inv_Sm','inv_J','rnd_Pm','rnd_Sm','rnd_J'] if l in L[2:] else [])
 X=a[fields].values.astype(float)[idx]
 assert np.isfinite(X).all() and (X>=0).all()
 y=X[:,:,:2];means=X.mean(1);cv=X.std(1,ddof=1)/means
 data=np.stack([means[:,[j,j+1,j+2]] for j in range(0,len(fields),3)],axis=1)
 cvs=np.stack([cv[:,[j,j+1]] for j in range(0,len(fields),3)],axis=1)
 z=np.sort(y,axis=1)
 quant=np.quantile(z,prob,axis=1).transpose(1,2,0)
 return np.concatenate([data,cvs],axis=2),quant,z
def boot(d,q,folder):
 folder.mkdir(parents=True,exist_ok=True);out=folder/'draws.npz'
 if out.exists():return
 gen=[rng(q,l) for l in L];arrays=[];t=time.time()
 for start in range(0,B,200):
    p=folder/f'part{start}.npz'
    indices=[sample(q,l,1000,200,r) for l,r in zip(L,gen)]
    if p.exists():continue
    throttle()
    estimates=[];quant=[];sorted_xy=[]
    for l,idx in zip(L,indices):
        if start==0:idx=np.vstack([np.arange(1000),idx])
        a,b,c=resample(d,q,l,idx);estimates.append(a[:,0]);quant.append(b);sorted_xy.append(c)
        if l==128:ordered=[a]
        elif l>128:ordered.append(a)
    data=dict(metrics=np.stack(estimates,axis=1),quant=np.stack(quant,axis=1),order=np.stack(ordered,axis=1))
    if start<K:
        X=np.stack(sorted_xy,axis=1)
        data['opt']=np.stack([optimize(X[:,:,:,j],sign) for j,sign in enumerate([1,-1])],axis=2)
    tmp=folder/'part.tmp.npz';np.savez_compressed(tmp,**data);os.replace(tmp,p)
    status('bootstrap',q=q,n=start+200,ks=min(K,start+200),elapsed=time.time()-t)
 for start in range(0,B,200):
    with np.load(folder/f'part{start}.npz') as z:arrays.append(dict(z))
 data={k:np.concatenate([x[k] for x in arrays if k in x]) for k in arrays[0]}
 assert len(data['opt'])==K+1 and len(data['metrics'])==B+1
 np.savez_compressed(folder/'draws.tmp.npz',**data);os.replace(folder/'draws.tmp.npz',out)
def cvtest(xs,q,j):
 gen=np.random.default_rng([324,round(q*100)])
 folds=[]
 for x in xs:
    r=10 if q else 1
    folds.append(np.repeat(gen.permutation(len(x)//r)%5,r))
 sign=[1,-1][j];res=[]
 for f in range(5):
    X=[np.sort(x[a!=f]) for x,a in zip(xs,folds)]
    Y=[np.sort(x[a==f]) for x,a in zip(xs,folds)]
    best=optimize(np.array(X)[None],sign)[0]
    for k,(name,i) in enumerate(R.items()):
        avg=regress(np.array([[x.mean() for x in X[i:]]]),L[i:],-sign)[0]
        for method,p in [('OLS',avg),('KS',best[k])]:
            z=[x*(l*l)**(sign*p) for l,x in zip(L[i:],Y[i:])]
            res.append(dict(fold=f,range=name,method=method,exponent=p,**summarize(metrics(z))))
 return res
def runq(d,q,out):
 folder=out/'boot';boot(d,q,folder)
 with np.load(folder/'draws.npz') as file:z=dict(file)
 m=z['metrics'];o=z['order'];opt=z['opt'];quant=z['quant']
 results={}
 def add(tab,**kw):results.setdefault(tab,[]).append(dict(q=q,**kw))
 for j,var in enumerate(V):
    sign=[1,-1][j];fix=fixed(q,j);mu=m[:,:,j];cv=m[:,:,3+j]
    xs=[block(d,l,q)[var+'m'].values for l in L]
    X=list(map(np.sort,xs))
    best,curve=grid(X,sign)
    assert np.array_equal(best,opt[0,:,j])
    for a in curve:add('grid',var=var,**a)
    for a in cvtest(xs,q,j):add('crossvalidation',var=var,**a)
    for i,l in enumerate(L):
        add('shape',var=var,L=l,**ci(mu[:,i],'mean'),**ci(cv[:,i],'cv'),**{'p'+str(round(100*p)):quant[0,i,j,h] for h,p in enumerate(prob)})
        if i:
            add('local',var=var,L=L[i-1],upper=l,**ci(-sign*np.log(mu[:,i]/mu[:,i-1])/np.log(4)))
            add('cv_diff',var=var,L=L[i-1],upper=l,**ci(cv[:,i]-cv[:,i-1],'diff'),**ci(cv[:,i]/cv[:,i-1],'ratio'))
    for i in (1,2):add('cv_diff',var=var,L=L[i],upper=512,**ci(cv[:,4]-cv[:,i],'diff'),**ci(cv[:,4]/cv[:,i],'ratio'))
    for k,(name,i) in enumerate(R.items()):
        ls=L[i:];x=np.log(np.square(ls));y=np.log(mu[0,i:])
        est=regress(mu[:,i:],ls,-sign);ksopt=opt[:,k,j]
        line=y.mean()-sign*est[0]*(x-x.mean());err=y-line
        sst=((y-y.mean())**2).sum()
        keys=dict(var=var,range=name)
        for l,r in zip(ls,err):add('residual',**keys,L=l,logResidual=r)
        fine=[r for r in curve if r['range']==name and r['phase']=='fine']
        minimum=min(r['meanKS'] for r in fine);tie=[r['exp'] for r in fine if r['meanKS']==minimum]
        add('fits',**keys,**ci(est,'ols'),**ci(ksopt,'opt'),**ci(ksopt-est[:K+1],'gap'),R2=1-err@err/sst if sst else np.nan,rmsLog=np.sqrt(np.mean(err**2)),tieMin=min(tie),tieMax=max(tie),ties=len(tie),**ci(regress(cv[:,i:],ls),'delta'),monotoneDown=np.mean((np.diff(cv[1:,i:],axis=1)<0).all(axis=1)))
        add('stability',**keys,**ci(ksopt[:1001],'initial1000'),**ci(ksopt,'final5000'),**ci(est-regress(mu[:,1:],L[1:],-sign),'olsMinusC'),**ci(ksopt-opt[:,1,j],'optMinusC'))
        if fix is not None:add('fixed',**keys,candidate=fix,**ci(est-fix,'olsDiff'),**ci(ksopt-fix,'optDiff'))
        qp=[]
        for h,p in enumerate(prob):
            v=regress(quant[:,i:,j,h],ls,-sign);qp.append(v)
            add('quantile',**keys,percent=round(100*p),**ci(v),**ci(v-est,'minusOLS'))
        add('tails',**keys,**ci(qp[-1]-qp[0],'p90minus10'))
        for method,value in [('OLS',est[0]),('KS',ksopt[0]),('fixed',fix),('unit',0)]:
            if value is None:continue
            a=[w/w.mean() if method=='unit' else w*(l*l)**(sign*value) for w,l in zip(X[i:],ls)]
            pairs=metrics(a)
            add('scores',**keys,method=method,exponent=value if method!='unit' else np.nan,**summarize(pairs))
            for h,t,u,v in pairs:add('pairs',**keys,method=method,L=ls[h],upper=ls[t],KS=u,relW=v)
 for h,label in enumerate(['source','reverse','shuffle']):
    for k,col in enumerate(['Pm','Sm','J','CV_P','CV_S']):
        for i,l in enumerate(L[2:]):
            vals=o[:,i,h,k]
            add('order_means',order=label,L=l,metric=col,**ci(vals),**ci(vals-o[:,i,0,k],'paired'))
        if k<=2:
            val=regress(o[:,:,h,k],L[2:],1 if k==1 else -1)
            ref=regress(o[:,:,0,k],L[2:],1 if k==1 else -1)
            add('order_fits',order=label,metric=col,**ci(val),**ci(val-ref,'paired'))
 for name,a in results.items():save(out/(name+'.csv'),a)
 record(out/'ready.json',dict(q=q,K=K,B=B))
def identify(d):
 cols=['run','q','L','graph','graph_seed','pair_seed','path_seed','Pm','Sm','Pp','Sp','J','k']+[p+'_'+x for p in ('inv','rnd') for x in ('Pm','Sm','J')]
 a=d[d.L<=512].sort_values('run')[cols]
 return hashlib.sha256(a.to_csv(index=False,float_format='%.17g').encode()).hexdigest()
def train(d):
 with exclusive(O/'training.lock'):
    if (O/'FROZEN.json').exists():return
    fit_only(d)
def fit_only(d):
 assert set(d.L)==set(L)
 if (O/'early_inputs.json').exists():assert identify(d)==json.loads((O/'early_inputs.json').read_text())['inputDigest']
 for q in Q:
    folder=O/'train'/f'q{round(q*100):03}'
    if not (folder/'ready.json').exists():runq(d,q,folder)
 files=list((O/'train').glob(f'q{round(Q[0]*100):03}/*.csv'))
 for p in files:save('locked/'+p.name,pd.concat([read(g) for g in sorted((O/'train').glob('q*/'+p.name))]))
 f=read(O/'locked/fits.csv');assert len(f)==6*len(Q) and np.isfinite(f[['ols','opt','delta']]).all().all()
 for key in ['ols','opt','delta','gap']:
    bad=f[(f[key]<f[key+'_lo'])|(f[key]>f[key+'_hi'])]
    if len(bad):
        save('interval_alert.csv',bad)
        raise ValueError('inspect estimate outside percentile interval: '+key)
 hashes={p.name:sha(p) for p in (O/'locked').glob('*.csv')}
 record('FROZEN.json',dict(time=time.strftime('%F %T'),primary='C',sizes=L,hashes=hashes,inputDigest=identify(d)))

