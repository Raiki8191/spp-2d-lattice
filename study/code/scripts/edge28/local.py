from estimate import *
def derivative(z,y,d=2):
    return (1+slope(np.log(z),np.log(y)))/d
def diagnostic(result,units,pa):
    x=np.array([.1,.2,.4,.8,1.6]);assert abs(derivative(x,3*x**(-.4))-.3)<1e-12
    assert np.isclose(derivative(x,1/x),0)
    sq=result[result.source=='low'].copy()
    p=pa[(pa.state=='A')&(pa.q1<.01)]
    series=[];allow=[]
    for k,g in sq.groupby('x2'):
        x=np.sqrt(k/1e9);h=p[np.isclose(p.x,x)]
        ok=len(g)>1 and len(h)==len(g)*(len(g)-1)//2 and h.lo.min()>-5 and h.hi.max()<5
        series.append([k,x,len(g),h.lo.min(),h.hi.max(),ok])
        if ok:allow.append(k)
    checks=pd.DataFrame(series,columns='x2 x n min_lo max_hi eligible'.split())
    checks.to_csv(D/'support.csv',index=False)
    print(checks)
    rows=[]
    for k in allow:
        for a in [1,2]:
            keys=[k*4**j for j in range(-a,a+1)]
            if not set(keys)<=set(allow):continue
            g=sq[sq.x2.isin(keys)]
            for leave in [0,*sorted(g.L.unique())]:
                u=g[g.L!=leave]
                if u.x2.nunique()!=len(keys):continue
                x=[];ys=[]
                for j,z in u.groupby('x2'):
                    x.append(np.sqrt(j/1e9))
                    ys.append(np.mean([units['A',r.L,r.code][:,0]/r.L for r in z.itertuples()],axis=0))
                v=derivative(np.array(x),np.array(ys).T);lo,hi=ci(v[1:])
                safe=not (lo<=0<=hi or abs(v[0])<.02)
                rows.append([np.sqrt(k/1e9),a,leave,min(x),max(x),len(u),len(x),u.L.nunique(),u.q.nunique(),v[0],lo,hi,*([1/v[0],1/hi,1/lo] if safe else [np.nan]*3)])
    table=pd.DataFrame(rows,columns='x halfwindow omitL left right n nx nL nq inverse lo_inv hi_inv D lo hi'.split())
    table.to_csv(D/'derivative.csv',index=False)
    fig,axs=plt.subplots(1,2,figsize=(12,4.5))
    if len(table):
        z=table[(table.omitL==0)&(table.halfwindow==1)]
        for w in [1,2]:
            v=table[(table.omitL==0)&(table.halfwindow==w)]
            if len(v):axs[0].errorbar(v.x,v.D,yerr=[v.D-v.lo,v.hi-v.D],fmt='s',mfc='white',label=f'左右各{w}段')
        h=sq.merge(z,on='x',suffixes=('_ell',''))
        for q,v in h.groupby('q'):
            axs[1].errorbar(v.ell,v.D,yerr=[v.D-v.lo,v.hi-v.D],fmt='s',mfc='white',label='q='+('%0.9f'%q).rstrip('0'))
        for ax,xlabel in zip(axs,['x = L√q','実測平均距離 ℓ']):
            ax.set(xscale='log',xlabel=xlabel,ylabel='D 全体（条件付き）',title='A　式(27)の候補　白四角')
            ax.legend(frameon=False,fontsize=8);ax.grid(alpha=.2)
        save(fig,'F27',pd.concat([h,table]))
    else:
        plt.close(fig)
    fig,ax=plt.subplots(figsize=(8,4.5))
    for i,(name,h) in enumerate([('低 q',p),('既存 q',pa[(pa.q1==.04)&(pa.q2==.01)&(pa.state=='A')])]):
        ax.errorbar(h.x,h.pct,yerr=[h.pct-h.lo,h.hi-h.pct],fmt='o',ms=4,alpha=.65,color=colors[i],label=name)
    ax.axhspan(-5,5,color='#eeeeee',zorder=-1);ax.axhline(0,color='gray',lw=.8)
    ax.set(xscale='log',xlabel='x = L√q',ylabel='相対差 (%)',title='A　同じ x で小さい L の ℓ/L を分母に比較')
    ax.legend();save(fig,'support',pa[(pa.state=='A')&((pa.q1<.01)|((pa.q1==.04)&(pa.q2==.01)))])
def new_curves(data):
    curves=[];ep=[];ring=[];length=[]
    for (kind,l,u),g in data.groupby(['model','L','code']):
        p=u/1e9;xs=[]
        for row in g.itertuples():
            j=kind,l,u,row.seed,64
            xs.append(parse(dest(j),j)[1])
        a=np.zeros((len(xs),max(map(len,xs))))
        for v,x in zip(a,xs):v[:len(x)]=x
        h=a.mean(0);v=h.cumsum();r=np.arange(len(h))
        w=weights(len(g))
        parts=[]
        for lowr in range(0,len(r),160):
            sub=slice(lowr,lowr+160)
            shell=w@a[:,sub];mass=shell.cumsum(1)+(w@a[:,:lowr].sum(1))[:,None]
            parts.append(np.quantile(shell*r[sub]/mass,[.025,.975],axis=0))
        lo,hi=np.hstack(parts)
        z=pd.DataFrame(dict(model=kind,L=l,q=p,code=u,state='A',n=len(g),r=r,A=h,V=v,reach=v/g.M.mean(),DW=r*h/v,lo=lo,hi=hi))
        z['D_excl']=r*h/(z.V-1).replace(0,np.nan)
        z['central']=np.log(z.V.shift(-1)/z.V.shift(1))/np.log((z.r+1)/(z.r-1).where(z.r>1))
        z.loc[0,['DW','lo','hi']]=np.nan
        if kind=='NW':
            y=4*p*r;z['theoryA']=np.where(y<=12,2*np.exp(np.minimum(y,12)),np.nan)
            z['theoryV']=np.where(y<=12,np.expm1(np.minimum(y,12))/(2*p),np.nan)
            z['theoryD']=y/(-np.expm1(-y)).clip(min=1e-30)
            x=l*p;f=.25*(1+1.825*x)/(1+1.991*x+.301*x*x)
            ring.append([l,p,x,len(g),g.ell.mean()/l,*ci(w@g.ell.values/l),f])
            mask=(y>=.1)&(y<=1)&(z.reach.to_numpy()<.1)
            if mask.sum()>5:
                b=slope(r[mask],np.log(h[mask]))
                bt=slope(r[mask],np.log((w@a[:,mask]).clip(min=1e-12)))
                length.append([l,p,r[mask].min(),r[mask].max(),b,4/b,*ci(4/bt),1/p])
        else:
            e=g.nearest.dropna().values
            conf=ci(weights(len(e))@e) if len(e) else [np.nan]*2
            ep.append([l,p,len(g),g.changed.mean(),(g.changed==0).mean(),g.changed.mean()/(2*l*l),g.endpoints.mean()/l**2,len(e),1-len(e)/len(g),e.mean() if len(e) else np.nan,*conf])
        curves.append(z)
    f=pd.concat(curves,ignore_index=True);f.to_csv(D/'new_curves.csv.gz',index=False)
    sq=f[f.model=='SQ']
    growth(sq,'SQ').to_csv(D/'growth_low.csv',index=False)
    ep=pd.DataFrame(ep,columns='L q n changed zero effective_q endpoint_density defined undefined nearest lo hi'.split())
    ep.to_csv(D/'endpoints.csv',index=False)
    fig,ax=plt.subplots(figsize=(8,4.4))
    for i,(l,g) in enumerate(ep.groupby('L')):
        ax.errorbar(g.q,g.nearest,yerr=[g.nearest-g.lo,g.hi-g.nearest],fmt='o-',color=colors[i],label=f'L={l}')
    ax.set(xscale='log',yscale='log',xlabel='張り替え確率 q',ylabel='最寄り端点への格子距離',title='A　端点がある生成に限定した平均')
    ax.legend();save(fig,'endpoints',ep)
    ring=pd.DataFrame(ring,columns='L phi x n y lo hi pade'.split())
    length=pd.DataFrame(length,columns='L phi first last b xi lo hi theory'.split())
    length.to_csv(D/'NW_xi.csv',index=False)
    nw=f[f.model=='NW']
    for i,g in [(3,nw[(nw.code==10000000)&(nw.L!=100000)]),(4,nw[nw.L==100000]),(6,nw[nw.L==1000000])]:
        fig,ax=plt.subplots(figsize=(8,4.5))
        for c,((l,q),z) in enumerate(g.groupby(['L','q'])):
            z=z[z.r>0]
            label=f'L={l}  φ={q:g}'
            if i==6:
                ax.plot(z.r,z.DW,color=colors[0],lw=1,label=label)
                a=z[z.theoryD<9];ax.plot(a.r,a.theoryD,'k--',label='式(25)');ax.set(xscale='log',ylim=(0,9),xlim=(1,10000),ylabel='近傍次元 D')
            else:
                ax.plot(z.r,z.A,color=colors[c],label=label)
                ax.set(yscale='log',xlim=(0,200 if i==3 else 5000),ylim=(1,4000),ylabel='平均殻 A(r)')
        if i==3:ax.plot(z.r,z.theoryA,'k--',label='式(9)')
        ax.set(xlabel='距離 r',title='1次元の短絡辺追加（k=1、各40生成）');ax.legend(fontsize=8);save(fig,'NW'+str(i),g)
    fig,ax=plt.subplots(figsize=(7,4.3));z=length[length.L==100000]
    ax.errorbar(z.phi,z.xi,yerr=[z.xi-z.lo,z.hi-z.xi],fmt='o',label='4 / b')
    ax.plot(z.phi,z.theory,'k--',label='1 / φ');ax.set(xscale='log',yscale='log',xlabel='φ',ylabel='ξ',title='1次元　L=100000、k=1、各40生成');ax.legend();save(fig,'NW4_inset',z)
    fig,ax=plt.subplots(figsize=(7,4.3));z=ring.sort_values('x')
    ax.errorbar(z.x,z.y,yerr=[z.y-z.lo,z.hi-z.y],fmt='o',mfc='white',label='実測')
    ax.plot(z.x,z.pade,'k--',label='3次 Padé');ax.set(xscale='log',xlabel='φL',ylabel='ℓ / L',title='1次元　k=1、各40生成');ax.legend();save(fig,'NW5',z)
if __name__=='__main__':
    diagnostic(*aggregate(True))
    new_curves(pd.read_csv(D/'data.csv'))
