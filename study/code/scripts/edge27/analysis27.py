from core import *
def new():
 return {r.id:(r.id,r.L,r.q10000/10000,r.seed,r.n) for r in pd.read_csv(D/'plan.csv').itertuples()}
def scan(out,smoke=False):
 js=legacy(); planned=new();present={i for i in planned if path(i).exists()}
 common=0
 for g in range(20):
    if all(f'W1024q{u:05}_{g:03}' in present for u in Q):common+=1
    else:break
 hashes=dict(pd.read_csv(D/'inventory.csv')[['id','sha256']].values)
 js.update({i:j for i,j in planned.items() if i in present})
 trials=[];graphs=[];counts=[];by=defaultdict(list)
 for i,j in js.items():
    _,l,q,s,n,*_=j;u=round(q*10000)
    if smoke and (l not in (32,256,512) or u not in focus+[650]):continue
    by[l,u].append(i)
 for (l,u),ids in sorted(by.items()):
    data=defaultdict(list);nmain=0
    for i in sorted(ids):
        p=path(i);j=js[i]
        if i in hashes:assert digest(p)==hashes[i]
        a,b=read(p,j)
        use=l!=1024 or int(i[-3:])<common
        nmain+=10*use
        origin=dict(E='edge25',X='edgeplus',W='edge27')[i[0]]
        graph=i if u else i[:-3]+'000'
        meta=dict(L=l,q=u/10000,q10000=u,origin=origin,graph=graph,block=i,primary=use,hist=str(p)+'!mass.csv')
        for r in b:
            name=r['run'];state='A' if name==i else 'B'
            cap=int(r.get('cap',r['sources']))
            if cap==32:continue
            M=int(r['G']);K=int(r['sources'])
            row=dict(**meta,state=state,cap=cap,K=K,M=M,remaining=2*l*l-int(r['k']),mean_dist=float(r['ell']) if M>1 else None,observed_max=r['maxdist'],saving_pct=100*(1-K/M),inside=r['inside'],shortcuts=r['shortcuts'])
            if state=='A':
                graphs.append(dict(**row,graph_seed=j[3],seed=j[3]+99,q_real=a[0]['q_real']))
            else:
                trials.append(dict(**row,**a[int(name.split('_')[-1])]))
            if use:data[cap,state].append(r['a'])
    total=len(ids)*10;target=200 if l==1024 else 1000
    counts.append([l,u/10000,target,total,total,nmain,total-nmain,target-total,len(data[64,'A']),len(data[256,'B'])])
    if nmain:yield l,u,data
 for name,rows in [('graphs',graphs),('trials',trials)]:
    pd.DataFrame(rows).to_csv(out/(name+'.csv'),index=False)
 c=pd.DataFrame(counts,columns='L q planned complete verified primary surplus unfinished structures highK'.split())
 for u in Q:
    if not ((c.L==1024)&(c.q==u/10000)).any():c.loc[len(c)]=[1024,u/10000,200,0,0,0,0,200,0,0]
 c.to_csv(out/'counts.csv',index=False)
 c[c.surplus+c.unfinished>0].assign(reason='未完または全q共通の完了周回を超過').to_csv(out/'exclusions.csv',index=False)
def curve(xs,l,u,state,cap,w,last):
 n=len(xs);a=np.zeros((n,last+1))
 for r,x in zip(a,xs):r[:len(x)]=x
 v=a.cumsum(1);M=v[:,[-1]]
 x=np.arange(last+1);h=a.mean(0);y=v.mean(0)
 group=lambda z:z.reshape(w.shape[1],-1,last+1).mean(1)
 # Only balanced groups. Fixed q=0 A is repeated deterministically.
 if not u and state=='A':boot=np.broadcast_to(h*x/y,(len(w),len(x)))
 else:
    t=w@group(a);boot=t*x/t.cumsum(1)
 dw=h*x/y
 lo,hi=np.quantile(boot,[.025,.975],axis=0)
 c=np.full_like(y,np.nan);d=c.copy()
 c[2:-1]=np.log(y[3:]/y[1:-2])/np.log(x[3:]/x[1:-2])
 k=x[1:last//2+1];d[k]=np.log2(y[2*k]/y[k])
 res=pd.DataFrame(dict(L=l,q=u/10000,q10000=u,state=state,cap=cap,Kmin=min(cap,int(M.min())),Kmax=min(cap,int(M.max())),n=n,groups=1 if not u and state=='A' else w.shape[1],ell=x,A=h,V=y,DW=dw,lo=lo,hi=hi,mean_ratio=(a*x/v).mean(0),central=c,double=d,double_at=np.where(np.isfinite(d),x*np.sqrt(2),np.nan),reach=y/M.mean(),mean_reach=(v/M).mean(0),unsat=(v<M).mean(0)))
 res.loc[0,['DW','lo','hi','mean_ratio']]=np.nan
 return res,boot
def growth(pair):
 rows=[]
 for f in pair:
    for mode in ['same','own']:
        for low in [2,4,8]:
            for cap in [.1,.25,.4]:
                z=f[(f.ell>=low)&((np.maximum(pair[0].reach,pair[1].reach) if mode=='same' else f.reach)<=cap)]
                loss=[np.nan]*2;pick='hold'
                if len(z)>=6 and z.ell.max()>=low*2:
                    y=np.log(z.V)
                    loss=[np.sqrt(np.mean((y-np.polyval(np.polyfit(x,y,1),x))**2)) for x in (np.log(z.ell),z.ell)]
                    pick=['power','exp'][np.argmin(loss)]
                rows.append([f.L[0],f.q[0],f.state[0],f.cap[0],mode,low,cap,len(z),z.ell.max(),*loss,pick])
 return rows
def analyze(out,smoke=False):
 rng=np.random.default_rng(271227);tables=[];fits=[];delta=[];precision=[];cache={}
 for l,u,data in scan(out,smoke):
    last=max(129,max(len(x)-1 for xs in data.values() for x in xs))
    for cap in [64,256]:
        b=data[cap,'B']
        if not b:continue
        n=len(b)//(10 if u else 1)
        w=rng.multinomial(n,np.full(n,1/n),size=2000).astype(float)
        pair=[];boot=[]
        for state in 'AB':
            xs=data[cap,state]
            if not xs:break
            f,t=curve(xs,l,u,state,cap,w,last)
            if cap==256:
                for k in [64,128]:
                    oldxs=data[k,state][-len(xs):] if k==128 else data[k,state]
                    # For mixed 512, ids X sort after W. New histograms are first.
                    oldxs=oldxs[:len(xs)]
                    a,z=curve(oldxs,l,u,state,k,w,last)
                    diff=t-z;lo,hi=np.quantile(diff,[.025,.975],axis=0)
                    precision.append(pd.DataFrame(dict(L=l,q=u/10000,state=state,n=len(xs),K=k,ell=f.ell,D=f.DW,lowD=a.DW,diff=f.DW-a.DW,lo=lo,hi=hi)))
            pair.append(f);boot.append(t)
        if len(pair)!=2:continue
        for f in pair:f['change']=pair[1].DW-pair[0].DW;f['change_lo'],f['change_hi']=np.quantile(boot[1]-boot[0],[.025,.975],axis=0)
        if cap==64 and u==650:cache[l]=pair[1],boot[1]
        if cap==64 and u==1000 and l in cache:
            a,z=cache.pop(l);b=pair[1];m=min(len(a),len(b))
            lo,hi=np.quantile(boot[1][:,:m]-z[:,:m],[.025,.975],axis=0)
            delta.append(pd.DataFrame(dict(L=l,ell=np.arange(m),diff=(b.DW-a.DW)[:m],lo=lo,hi=hi,reach065=a.reach[:m],reach10=b.reach[:m],unsat065=a.unsat[:m],unsat10=b.unsat[:m])))
        tables.extend(pair);fits.extend(growth(pair))
    print('verified analysis',l,u,flush=True)
 f=pd.concat(tables,ignore_index=True)
 f.to_csv(out/'curves.csv.gz',index=False,compression={'method':'gzip','compresslevel':2})
 f[f.ell.isin([4,8,16,32,64,128])].to_csv(out/'points.csv',index=False)
 pd.concat(delta).to_csv(out/'delta.csv',index=False)
 if precision:pd.concat(precision).to_csv(out/'precision.csv.gz',index=False)
 pd.DataFrame(fits,columns='L q state cap mode low reach points upper power_rmse exp_rmse prefer'.split()).to_csv(out/'growth.csv',index=False)
 return f
if __name__=='__main__':
 o=D/('preview-'+uuid.uuid4().hex[:5]);o.mkdir();print(o,flush=True);analyze(o,True)
