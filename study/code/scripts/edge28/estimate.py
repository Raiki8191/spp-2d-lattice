from plots import *
from manage import parse,dest,gen,low
import itertools
rng=np.random.default_rng(281227)
def weights(n):
 return rng.multinomial(n,np.full(n,1/n),2000).astype(float)/n
def ci(x):return list(np.quantile(x,[.025,.975]))
def slope(x,y):
 w=x-x.mean()
 return (y@w)/(w@w)
def growth(p,label):
 out=[]
 for (l,q,state),g in p.groupby(['L','q','state']):
    for i,t in itertools.product([2,4,8],[.05,.10,.25]):
        a=g[(g.r>=i)&(g.A>0)&(g.reach<=t)]
        row=dict(source=label,L=l,q=q,state=state,first=i,limit=t,last=a.r.max(),points=len(a),reason='short')
        if len(a)>=8:
            x=a.r.values.astype(float);y=np.log(a.A.values)
            b=slope(x,y);w=slope(np.log(x),y)
            def rmse(z,s):return np.mean((y-y.mean()-s*(z-z.mean()))**2)**.5
            exp=rmse(x,b);power=rmse(np.log(x),w)
            local=np.diff(y);cv=np.std(local)/max(abs(local.mean()),1e-12)
            reason='nonpositive' if b<=0 else 'power' if power<=exp else 'unstable' if cv>.25 or local.min()<=0 else 'accepted'
            row.update(b=b,power=w,cv=cv,exp_rmse=exp,power_rmse=power,reason=reason,growth_length=1/b if reason=='accepted' else np.nan)
        out.append(row)
 return pd.DataFrame(out)
def aggregate(extra=False):
 units={};records=[];adj=[];pairs=[];ks=[]
 def add(l,u,state,g,w,origin):
    d=g[['mean_dist','M','density']].values
    assert len(d)==w.shape[1] and np.isfinite(d).all()
    z=np.vstack([d.mean(0),w@d])
    constant=np.ptp(d,axis=0)==0
    z[:,constant]=d[0,constant]
    units[state,l,u]=z
    rec=dict(L=l,code=u,q=u/1e9,state=state,source=origin,units=len(g),x=l*np.sqrt(u/1e9),ell=z[0,0],M=z[0,1],fraction=z[0,1]/l**2,density=z[0,2],y=z[0,0]/l)
    rec['lo'],rec['hi']=ci(z[1:,0])
    if g.density.std()>1e-12 and g.mean_dist.std()>1e-12:rec['corr_density_ell']=g.density.corr(g.mean_dist)
    records.append(rec)
 A=pd.read_csv(F/'graphs.csv');B=pd.read_csv(F/'trials.csv',low_memory=False)
 for frame in [A,B]:
    assert frame.primary.all() and not frame.mean_dist.isna().any()
    frame['density']=frame.inside/frame.M
    frame['id']=frame['graph'] if 'run' not in frame else frame.run
    v=frame.pivot(index=['L','q','state','id'],columns='cap',values='mean_dist').dropna()
    for (l,q,state),g in v.groupby(level=[0,1,2]):
        for k in [64,128]:ks.append([l,q,state,len(g),k,(g[k]-g[256]).mean(),(g[k]-g[256]).abs().mean(),g[256].mean()])
 pd.DataFrame(ks,columns='L q state n K signed absmean ell256'.split()).to_csv(D/'K_ell.csv',index=False)
 for (l,u),b in B[B.cap==64].groupby(['L','q10000']):
    a=A[(A.cap==64)&(A.L==l)&(A.q10000==u)].set_index('graph').sort_index()
    if u:
        assert b.groupby('graph').size().eq(10).all()
        b=b.groupby('graph').mean(numeric_only=True)
        assert b.index.equals(a.index)
    w=weights(len(b))
    add(l,u*100000,'A',a,w if u else np.ones((2000,1)),'old')
    add(l,u*100000,'B',b,w,'old')
 if extra:
    sq=pd.read_csv(D/'data.csv').query('model=="SQ"')
    for (l,u),g in sq.groupby(['L','code']):
        assert (g.M==g.N).all()
        g=g.assign(mean_dist=g.ell,density=g.changed/g.M)
        add(l,u,'A',g,weights(len(g)),'low')
 result=pd.DataFrame(records)
 bounds=pd.read_csv(D/'bounds.csv')
 result=result.merge(bounds.drop(columns='n'),on=['L','q','state'],how='left')
 result['weighted']=result.weighted.fillna(result.ell)
 result['bias']=result.weighted-result.ell
 for (state,l,u),z in units.items():
    if (state,2*l,u) in units:
        h=units[state,2*l,u]
        dell=np.log(h[:,0]/z[:,0])
        for k,num in [('N',np.full(len(h),np.log(4))),('M',np.log(h[:,1]/z[:,1]))]:
            inv=dell/num;lo,hi=ci(inv[1:])
            adj.append([state,l,2*l,u/1e9,k,np.sqrt(z[0,0]*h[0,0]),inv[0],lo,hi,*([np.nan]*3 if lo<=0<=hi else [1/inv[0],1/hi,1/lo])])
    for ratio in [2,4,8,16,32]:
        if u and u%(ratio**2)==0 and (state,l*ratio,u//ratio**2) in units:
            h=units[state,l*ratio,u//ratio**2]
            a=z[:,0]/l;b=h[:,0]/(l*ratio)
            rel=100*(b-a)/a
            pairs.append([state,l,l*ratio,u/1e9,u/1e9/ratio**2,l*np.sqrt(u/1e9),a[0],b[0],rel[0],*ci(rel[1:]),100*(b[0]-a[0])/b[0],200*(b[0]-a[0])/(b[0]+a[0])])
 pa=pd.DataFrame(pairs,columns='state L1 L2 q1 q2 x denom_y1 y2 pct lo hi pct_y2 pct_mid'.split())
 pa.to_csv(D/'pairs.csv',index=False)
 result['x2']=result.L**2*result.code
 result['residual']=result.y-result.groupby(['state','x2']).y.transform('mean')
 result.loc[(result.code==0)|(result.groupby(['state','x2']).y.transform('size')==1),'residual']=np.nan
 result.to_csv(D/'scaling.csv',index=False)
 ad=pd.DataFrame(adj,columns='state L1 L2 q numerator geo_ell inverse lo_inv hi_inv D lo hi'.split());ad.to_csv(D/'adjacent.csv',index=False)
 fig,axes=plt.subplots(1,2,figsize=(12,4.5))
 for ax,(state,g) in zip(axes,result.groupby('state')):
    for i,(l,v) in enumerate(g.groupby('L')):
        z=v[v.q>0].sort_values('x')
        ax.errorbar(z.x,z.y,yerr=[z.y-z.lo/l,z.hi/l-z.y],fmt='os^DvP'[i],ms=5,mfc='white',color=colors[i],label=f'L={l}')
        ax.axhline(float(v.y[v.q==0].iloc[0]),lw=.6,alpha=.4,color=colors[i],ls=':')
    ax.set(xscale='log',xlabel='x = L√q',ylabel='平均距離 ℓ / L',title=state+('　初期' if state=='A' else '　直前（初期 q による参考図）'))
    ax.legend(frameon=False,ncol=2,fontsize=9);ax.grid(alpha=.15)
 save(fig,'F5' if extra else 'F5_existing',result)
 if not extra:
    p=pd.read_csv(D/'curves64.csv.gz');growth(p,'old').to_csv(D/'growth_old.csv',index=False)
    print(pa.query('state=="A" and q1==0.04 and q2==0.01'))
    for state in 'AB':
        fig,axes=plt.subplots(1,2,figsize=(12,4.5))
        for ax,k in zip(axes,['N','M']):
            for q in [0,.01,.05,.08,.1,1]:
                v=ad[(ad.state==state)&(ad.numerator==k)&(ad.q==q)].sort_values('L1')
                ax.plot(v.geo_ell,v.D,'o-',label=f'q={q:g}')
            ax.set(xlabel='平均距離の幾何平均 ℓ',ylabel='隣接サイズの次元',title=f'{state}　分子 Δlog {k}   L=32/64 ～ 512/1024',xscale='log')
            ax.legend(fontsize=8,ncol=2,frameon=False)
        save(fig,'adjacent_'+state,ad[ad.state==state])
 return result,units,pa
if __name__=='__main__':aggregate()
