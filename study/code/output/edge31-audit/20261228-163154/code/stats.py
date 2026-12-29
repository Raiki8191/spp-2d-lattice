from trace import *
import numpy as np,pandas as pd,math,itertools
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
def read(p):return pd.read_csv(p,float_precision='round_trip')
def slope(ls,y):
 x=np.log(np.square(ls));x-=x.mean()
 return np.log(y)@x/(x@x)
def summary(x):
 z=np.quantile(x,[.1,.25,.5,.75,.9])
 return dict(mean=x.mean(),sd=x.std(ddof=1),variance=x.var(ddof=1),cv=x.std(ddof=1)/x.mean(),iqr=z[3]-z[1],**dict(zip(['p10','p25','median','p75','p90'],z)))
def dist(x,y,wx,wy):
 u=np.union1d(x,y);dx=np.diff(u)
 def cdf(x,w):
    ix=x.argsort();r=np.searchsorted(x[ix],u,side='right')
    return np.pad(w[:,ix].cumsum(axis=1),((0,0),(1,0)))[:,r]/w.sum(axis=1)[:,None]
 a=np.abs(cdf(x,wx)-cdf(y,wy))
 return a.max(axis=1),a[:,:-1]@dx
def band(x):return np.quantile(x,[.025,.975])
def main():
 rng=np.random.default_rng(311228)
 a=read(O/'original.csv');h=read(T/'hist.csv').query("side=='m' and mode=='B' and bins==30")
 e=read(R/'exponents.csv');v=read(T/'scaled.csv.gz').query("side=='m' and mode=='B'").set_index('run')
 assert v.index.is_unique and len(v)==22400
 fit=[];stats=[];checks=[];pairs=[];bins=[];samples=[]
 for q in Q:
    fig,axs=plt.subplots(2,3,figsize=(13,7),layout='constrained')
    for j,var in enumerate('PS'):
        sgn=[1,-1][j];metric=['beta_m','gamma_m'][j]
        sizes=[32,64]+LS
        means=[];boot=[];weights={};blocks={};raw={}
        for l in sizes:
            g=a[(a.q==q)&(a.L==l)].sort_values('run')
            mat=g[var+'m'].to_numpy().reshape(-1,10 if q else 1)
            if q:assert (g.groupby('graph').size()==10).all() and (g.graph.to_numpy().reshape(-1,10)==g.graph.to_numpy()[::10,None]).all()
            raw[l]=mat.ravel();blocks[l]=g
            means.append(math.fsum(raw[l])/mat.size)
            m=len(mat);w=rng.multinomial(m,np.ones(m)/m,2000)
            boot.append(w@mat.mean(axis=1)/m)
            weights[l]=np.vstack([np.ones(mat.size),w[:400].repeat(mat.shape[1],axis=1)])
        for i in range(4):
            exp=-sgn*slope(sizes[i:],means[i:]);lo,hi=band(-sgn*slope(sizes[i:],np.array(boot[i:]).T))
            row=dict(q=q,var=var,Lmin=sizes[i],estimate=exp,low=lo,high=hi)
            if i==2:
                r=e[(e.q==q)&(e.metric==metric)&(e.Lmin==128)&(e.Lmax==1024)].iloc[0]
                assert abs(exp-r.estimate)<1e-13 and r.low<=exp<=r.high
                power=float(r.estimate);row.update(original=power,oldLow=r.low,oldHigh=r.high)
            else:row.update(original='',oldLow='',oldHigh='')
            fit.append(row)
        scaled={};ref=None
        for l in LS:
            x=raw[l];factor=(l*l)**(sgn*power);y=scaled[l]=x*factor;g=blocks[l]
            z=v.loc[g.run];assert (z.q==q).all() and (z.L==l).all() and np.array_equal(y,z[var])
            b=h[(h.q==q)&(h['var']==var)&(h.L==l)]
            edges=np.r_[b.left,b.right.iloc[-1]];width=np.diff(edges)
            if ref is None:ref=edges
            assert np.array_equal(ref,edges) and np.array_equal(edges[1:],b.right) and edges[0]<=min(y)<=max(y)<=edges[-1]
            def freq(a,u):return np.diff(np.r_[0,np.searchsorted(np.sort(a),u[1:-1]),len(a)])
            c=freq(y,edges);c0=freq(x,edges/factor)
            assert np.array_equal(c,b['count']) and np.array_equal(c,c0)
            dy=c/width/len(x);df=c0/np.diff(edges/factor)/len(x)/factor
            assert np.allclose(dy,b.density,rtol=1e-12,atol=1e-12) and np.allclose(df,dy,rtol=1e-12,atol=1e-12)
            checks.append(dict(q=q,L=l,var=var,run=g.run.iloc[0],raw=x[0],exponent=power,factor=factor,result=y[0],n=len(x),area=b.density@width,maxDensityError=max(abs(df-b.density)),maxXError=max(abs(y-z[var]))))
        assert np.allclose(ref,np.linspace(min(map(min,scaled.values())),max(map(max,scaled.values())),31))
        for mode,data in [('raw',raw),('scaled',scaled)]:
            for l in LS:
                x=data[l];stats.append(dict(q=q,L=l,var=var,mode=mode,**summary(x)))
                axs[j,int(mode=='scaled')].step(np.sort(x),np.arange(1,len(x)+1)/len(x),where='post',label=str(l))
            for l,k in itertools.combinations(LS,2):
                x,y=data[l],data[k];ks,w=dist(x,y,weights[l],weights[k]);nw=w/((x.mean()+y.mean())/2)
                pairs.append(dict(q=q,var=var,L=l,K=k,mode=mode,KS=ks[0],KSlo=band(ks[1:])[0],KShi=band(ks[1:])[1],W=w[0],relativeW=nw[0],Wlo=band(nw[1:])[0],Whi=band(nw[1:])[1]))
        for l in LS[:-1]:
            x=scaled[l];y=scaled[1024];r=10 if q else 1
            ids=np.array([rng.choice(1000//r,200//r,replace=False) for _ in range(500)])
            sub=x.reshape(-1,r)[ids].reshape(500,200)
            def diff(s,t,edges):
                def probs(a):return np.diff(np.r_[0,np.searchsorted(np.sort(a),edges[1:-1]),len(a)])/len(a)
                p=probs(t);return np.array([abs(probs(a)-p).sum()/2 for a in s])
            u=np.unique(x);target=np.searchsorted(np.sort(x),u,side='right')/len(x)
            ks=np.array([max(abs(np.searchsorted(np.sort(s),u,side='right')/200-target)) for s in sub])
            samples.append(dict(q=q,var=var,L=l,KSmedian=np.median(ks),KS95=np.quantile(ks,.95),actualKS=dist(x,y,weights[l][:1],weights[1024][:1])[0][0]))
            for nb in [10,15,20,25,30,40,50]:
                edges=np.linspace(ref[0],ref[-1],nb+1)
                for shift in [0,.5]:
                    u=edges if not shift else np.r_[edges[0],(edges[1:]+edges[:-1])/2,edges[-1]]
                    tv=diff(sub,x,u);actual=diff([x],y,u)[0]
                    bins.append(dict(q=q,var=var,L=l,bins=nb,shift=shift,TVmedian=np.median(tv),TV95=np.quantile(tv,.95),actualTV=actual))
                    if nb==30 and shift==0:
                        axs[j,2].scatter([l],[actual],color='black',marker='D')
                        axs[j,2].vlines(l,*band(tv),color='steelblue',lw=5)
                        axs[j,2].scatter(l,np.median(tv),color='orange',zorder=4)
        for ax,title in zip(axs[j],['raw ECDF','scaled ECDF','TV: 200 vs 1000 (95%) | diamond: L vs 1024']):
            ax.set_title(var+'   '+title,fontsize=10)
        axs[j,0].legend(title='L',fontsize=8);axs[j,2].set_xticks(LS[:-1]);axs[j,2].set_xlabel('L')
    fig.suptitle(f'Edge pre-jump   q = {q:g}');fig.savefig(O/f'ecdf_{q:g}.png',dpi=160);plt.close(fig)
 for name,arr in zip(['fits','distribution','transform','distances','bin_sensitivity','subsample'],[fit,stats,checks,pairs,bins,samples]):dump(name+'.csv',arr)
if __name__=='__main__':main()
