from stats import *
rng=np.random.default_rng(311229)
base=read(O/'original.csv');params=read(O/'fits.csv').query('Lmin==128')
arr=[];summary_rows=[];binned=[]
for q in Q:
 frames=[base[(base.q==q)&(base.L==l)].sort_values('run') for l in LS]
 rep=10 if q else 1
 # Same resampled graphs for both observables and OLS.
 weights=[rng.multinomial(len(g)//rep,np.full(len(g)//rep,rep/len(g)),1000) for g in frames]
 for var,sgn in [('P',1),('S',-1)]:
    power=params[(params.q==q)&(params['var']==var)].original.item()
    vals=[g[var+'m'].to_numpy() for g in frames]
    means=np.stack([w@x.reshape(-1,rep).mean(axis=1)/len(w[0]) for w,x in zip(weights,vals)],axis=1)
    powers=-sgn*slope(LS,means)
    cv=np.stack([np.sqrt(np.maximum(0,(w@(x.reshape(-1,rep)**2).mean(axis=1)/len(w[0]))/mu**2-1)*len(x)/(len(x)-1)) for w,x,mu in zip(weights,vals,means.T)],axis=1)
    Z=[x*(l*l)**(sgn*power) for l,x in zip(LS,vals)]
    for i,k in itertools.combinations(range(4),2):
        lo,hi=band(cv[:,k]-cv[:,i])
        summary_rows.append(dict(q=q,var=var,L=LS[i],K=LS[k],CVdiff=summary(vals[k])['cv']-summary(vals[i])['cv'],lo=lo,hi=hi))
    for i,l in enumerate(LS[:-1]):
        # Resample two independent sets of graphs under the reference empirical distribution.
        x=Z[i];y=Z[-1];m=len(x)//rep
        idx=x.argsort();ix=np.r_[np.diff(x[idx])>0,True]
        def cdf(n):
            w=rng.multinomial(n//rep,np.ones(m)/m,1000)
            return w.repeat(rep,axis=1)[:,idx].cumsum(axis=1)[:,ix]/n
        A=cdf(1000)
        for n in [200,400,600,800,1000]:
            ks=np.abs(cdf(n)-A).max(axis=1)
            kw=dist(x,y,np.ones((1,len(x))),np.ones((1,len(y))))[0][0]
            arr.append(dict(q=q,L=l,var=var,n=n,median=np.median(ks),p95=np.quantile(ks,.95),actual200=kw))
        edges=np.linspace(min(map(min,Z)),max(map(max,Z)),31)
        groups=np.array([np.histogram(a,edges)[0] for a in x.reshape(-1,rep)])
        weights2=np.array([groups[rng.choice(m,200//rep,replace=False)].sum(axis=0) for _ in range(500)])
        for j,(a,b) in enumerate(zip(edges,edges[1:])):
            lo,hi=band(weights2[:,j]/200/(b-a))
            binned.append(dict(q=q,L=l,var=var,left=a,right=b,d1000=groups[:,j].sum()/1000/(b-a),lo200=lo,hi200=hi,actual1024=np.histogram(y,edges)[0][j]/200/(b-a)))
dump('power_noise.csv',arr);dump('cv_change.csv',summary_rows);dump('bin_bands.csv',binned)
print(pd.DataFrame(summary_rows).query('lo>0 or hi<0').round(4).to_string(index=False))
print(pd.DataFrame(arr).query('L==512 and n==200').round(4).to_string(index=False))

