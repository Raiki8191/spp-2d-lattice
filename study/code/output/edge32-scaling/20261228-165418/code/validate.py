from train import *
def freeze_check():
 freeze=json.loads((O/'FROZEN.json').read_text())
 assert freeze['sizes']==L and freeze['primary']=='C'
 for k,v in freeze['hashes'].items():assert sha(O/'locked'/k)==v
def validation(d):
 with exclusive(O/'training.lock'):
    assert identify(d)==json.loads((O/'FROZEN.json').read_text())['inputDigest']
 freeze_check()
 fits=read(O/'locked/fits.csv');old=read(A/'fits.csv').query('Lmin==128')
 valid=[];history=[];last=[];pairs=[];local=[];res=[];cv=[]
 for q in Q:
    h=block(d,1024,q)
    r=rng(q,1024)
    draw=sample(q,1024,len(h),B,r);raw=h[['Pm','Sm']].values
    a=raw[np.vstack([np.arange(len(h)),draw])]
    mu=a.mean(1);sd=a.std(1,ddof=1);coef=sd/mu
    folder=O/'train'/f'q{round(q*100):03}'/'boot'
    with np.load(folder/'draws.npz') as z:m=z['metrics']
    np.savez_compressed(O/f'holdout_{q:g}.npz',mean=mu,cv=coef)
    for j,var in enumerate(V):
        sign=[1,-1][j];fix=fixed(q,j);y=np.sort(raw[:,j])
        xs=[np.sort(block(d,l,q)[var+'m'].values) for l in L]
        tag=dict(q=q,var=var)
        local.append(dict(**tag,L=512,upper=1024,**ci(-sign*np.log(mu[:,j]/m[:,-1,j])/np.log(4))))
        last.append(dict(**tag,L=1024,**ci(mu[:,j],'mean'),**ci(coef[:,j],'cv'),**{'p'+str(round(p*100)):v for p,v in zip(prob,np.quantile(y,prob))}))
        cv.append(dict(**tag,**ci(coef[:,j]-m[:,-1,3+j],'cvChange'),**ci(coef[:,j]/m[:,-1,3+j],'cvRatio')))
        z0=old[(old.q==q)&(old['var']==var)].iloc[0];xx=np.log(np.square(L[2:]+[1024]))
        yy=np.log([x.mean() for x in xs[2:]+[y]])
        err=yy-yy.mean()+sign*z0.original*(xx-xx.mean())
        history.append(dict(**tag,range='A',ols=z0.original,ols_lo=z0.oldLow,ols_hi=z0.oldHigh,R2=1-err@err/np.sum((yy-yy.mean())**2)))
        for l,e in zip(L[2:]+[1024],err):res.append(dict(**tag,range='A',L=l,logResidual=e))
        for name,i in R.items():
            f=fits[(fits.q==q)&(fits['var']==var)&(fits.range==name)].iloc[0]
            for method,p in [('OLS',f.ols),('KS',f.opt),('fixed',fix),('unit',0)]:
                if p is None or (method in ('fixed','unit') and name!='C'):continue
                ls=L[i:];code=name+'_'+method
                scaled=[x/x.mean() if method=='unit' else x*(l*l)**(sign*p) for l,x in zip(ls+[1024],xs[i:]+[y])]
                target=scaled[-1];scores=[]
                for l,x in zip(ls,scaled):
                    row=dict(**tag,model=code,L=l,KS=ks(x,target),relW=2*wasserstein_distance(x,target)/(x.mean()+target.mean()))
                    scores.append(row);pairs.append(row)
                prediction=np.exp(np.mean([np.log(x.mean()) for x in scaled[:-1]]))/(1024**2)**(sign*p) if method!='unit' else np.nan
                valid.append(dict(**tag,model=code,exp=p if method!='unit' else np.nan,mean=y.mean(),pred=prediction,relativeError=prediction/y.mean()-1,KS512=scores[-1]['KS'],KSmean=np.mean([r['KS'] for r in scores]),W512=scores[-1]['relW'],Wmean=np.mean([r['relW'] for r in scores])))
        for l,x in zip(L[:1],xs[:1]):
            u=x/x.mean();v=y/y.mean()
            pairs.append(dict(**tag,model='D_unit',L=l,KS=ks(u,v),relW=wasserstein_distance(u,v)))
 for k,x in dict(holdout=valid,history=history,history_residual=res,holdout_pairs=pairs,cv_holdout=cv).items():save(k+'.csv',x)
 save('all_shape.csv',pd.concat([read(O/'locked/shape.csv'),pd.DataFrame(last)]))
 save('all_local.csv',pd.concat([read(O/'locked/local.csv'),pd.DataFrame(local)]))
 densities=[];ecdf=[]
 for q in Q:
    for var in V:
        unit={}
        for l in L+[1024]:
            x=block(d,l,q)[var+'m'].values
            unit[l]=np.sort(x/x.mean())
        e=np.linspace(min(v[0] for v in unit.values()),max(v[-1] for v in unit.values()),31)
        for l,x in unit.items():
            counts=np.histogram(x,e)[0];density=counts/len(x)/np.diff(e)
            densities.append(pd.DataFrame(dict(q=q,var=var,L=l,left=e[:-1],right=e[1:],count=counts,density=density)))
            u,ct=np.unique(x,return_counts=True)
            ecdf.append(pd.DataFrame(dict(q=q,var=var,L=l,x=u,ecdf=np.cumsum(ct)/len(x))))
 save('unit_density.csv',pd.concat(densities));save('unit_ecdf.csv',pd.concat(ecdf))
 freeze_check()

