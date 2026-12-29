import numpy as np,pandas as pd
from engine import Q
metrics='Pm Pp Sm Sp J tc t_end J_request rp rm'.split()
labels=metrics+['width']
sign=np.array([-1,-1,1,1,-1,1,1,-1,1,1,-1])
def sample(g,rng):
    a=g[metrics].copy();a['rp2']=a.rp**2
    if g.q.iloc[0]!=0:
        assert g.groupby('graph').size().nunique()==1
        a=a.groupby(g.graph,sort=False).mean()
    u=a.to_numpy()
    # Ticket multiplicities permit a direct weighted-mean bootstrap without large 3D arrays.
    y=np.empty((10001,u.shape[1]));y[0]=u.mean(axis=0)
    for i in range(1,10001,250):
        ix=rng.integers(len(u),size=(250,len(u)))
        w=np.bincount((ix+len(u)*np.arange(250)[:,None]).ravel(),minlength=250*len(u)).reshape(250,-1)
        y[i:i+250]=w@u/len(u)
    y[:,-1]=np.sqrt(np.maximum(y[:,-1]-y[:,8]**2,0)*len(g)/(len(g)-1))
    return y
def profile(x,y,finite):
    # Original-scale RSS, scaled N so the amplitude refers to the first fitted size.
    grid=np.geomspace(.001,3,201)
    t=np.exp(-grid[:,None]*x)
    u=t-t.mean(1,keepdims=True) if finite else t
    best=[]
    for z in np.array_split(y,max(1,len(y)//500)):
        a=(z@u.T)/np.sum(u*u,axis=1)
        c=z.mean(1)[:,None]-a*t.mean(1) if finite else np.zeros_like(a)
        if finite:
            below=c<0
            a[below]=((z@t.T)/np.sum(t*t,axis=1))[below]
            c[below]=0
            above=c>1
            a[above]=(((z-1)@t.T)/np.sum(t*t,axis=1))[above]
            c[above]=1
        else:a=np.maximum(a,0)
        rss=sum((z[:,i,None]-c-a*t[:,i])**2 for i in range(len(x)))
        idx=rss.argmin(1);key=np.arange(len(z)),idx
        best.append(np.column_stack([grid[idx],a[key],c[key],rss[key]]))
    return np.vstack(best)
def compare(q,L,y,models):
    n=len(L);x=np.log((np.array(L)/L[0])**2)
    for finite in [False,True]:
        if finite and n<4:continue
        res=profile(x,y,finite)
        exponent,a,c,rss=res[0]
        k=3 if finite else 2
        err=[]
        for i in range(n):
            keep=np.arange(n)!=i
            e,b,h,_=profile(x[keep],y[:1,keep],finite)[0]
            err.append(y[0,i]-h-b*np.exp(-e*x[i]))
        low,high=np.quantile(res[1:],[.025,.975],axis=0)
        boundary=(res[1:,0]==.001)|(res[1:,0]==3)
        models.append(dict(q=q,Lmin=L[0],Lmax=L[-1],sizes=n,model='finite' if finite else 'zero',
            k=k,exponent=exponent,low=low[0],high=high[0],amplitude=a,Jinf=c,Jlow=low[2],Jhigh=high[2],
            rss=rss,BIC=n*np.log(max(1e-300,rss/n))+(k+1)*np.log(n),
            loo_rmse=np.sqrt(np.mean(np.square(err))),omega_bound_rate=boundary.mean(),
            limit_bound_rate=np.mean((res[1:,2]==0)|(res[1:,2]==1)) if finite else np.nan,
            residuals=' '.join(map(str,y[0]-c-a*np.exp(-exponent*x))),
            unstable=bool(n-k<=1 or exponent in (.001,3) or boundary.mean()>.1 or (finite and (low[2]<=0 or high[2]>=1)) or not low[0]<=exponent<=high[0] or not low[2]<=c<=high[2])))
def estimate(d,out,seed=26261225):
    rng=np.random.default_rng(seed)
    means=[];fits=[];models=[]
    for q,v in d.groupby('q'):
        samples={l:sample(g,rng) for l,g in v.groupby('L')}
        sizes=sorted(samples)
        for l,g in v.groupby('L'):
            y=samples[l]
            row=dict(q=q,L=l,n=len(g),graphs=g.graph.nunique(),**dict(zip(labels,y[0])))
            for k in ('J','rp','rm','width','Pm','Sm'):
                row[k+'_low'],row[k+'_high']=np.quantile(y[1:,labels.index(k)],[.025,.975])
            means.append(row)
        for i in range(len(sizes)):
            for j in range(i+2,len(sizes)+1):
                ls=sizes[i:j];n=len(ls)
                x=np.log(np.square(ls));x-=x.mean()
                y=np.stack([samples[l] for l in ls],axis=1)
                assert (y>0).all()
                z=np.einsum('ijk,j->ik',np.log(y),x)/(x@x)*sign
                for k,r in list(zip(labels,z.T))+[('hyper_m',2*z[:,0]+z[:,2]),('hyper_p',2*z[:,1]+z[:,3]),('alpha_minus_beta',z[:,4]-z[:,0])]:
                    if k in ('rp','rm'):continue
                    lo,hi=np.quantile(r[1:],[.025,.975])
                    if not lo<=r[0]<=hi:raise ValueError((q,ls,k,r[0],lo,hi))
                    fits.append(dict(q=q,Lmin=ls[0],Lmax=ls[-1],sizes=n,metric=k,estimate=r[0],low=lo,high=hi))
                if n>=4 and ls[-1]==sizes[-1]:compare(q,ls,y[:,:,4],models)
    frames=[]
    for name,rows in [('means',means),('exponents',fits),('jump_models',models)]:
        f=pd.DataFrame(rows);f.to_csv(out/(name+'.csv'),index=False);frames.append(f)
    return frames
