from base29 import *
from scipy.optimize import curve_fit
rng=np.random.default_rng(291228)
B=2000
fixed=[2,4,8,16,32,64,128,256,512]
tables=defaultdict(list);curves=[];resids=[];dist={}
def ci(x):return np.quantile(x,[.025,.975],axis=0)
def stats(meta,key,x,w):
 y=x.reshape(w.shape[1],-1).mean(1) if len(x)>1 else x
 b=w@y if len(x)>1 else np.full(B,x[0])
 tables['statistics'].append(dict(**meta,metric=key,n=len(x),mean=x.mean(),sd=x.std(ddof=int(len(x)>1)),se=b.std(ddof=1),lo=ci(b)[0],hi=ci(b)[1]))
 return b
def fits(meta,x,reach,h,z):
 for cap in [.05,.10,.20]:
    for start in [2,4]:
        idx=np.where((x>=start)&(reach<=cap)&(h>0))[0]
        m=dict(**meta,cap=cap,start=start,end=idx[-1] if len(idx) else None,points=len(idx))
        if len(idx)<6:
            tables['growth'].append(dict(**m,winner='insufficient'));continue
        y=np.log(h[idx]);boot=np.log(z[:,idx])
        results=[]
        for model,t in [('power',np.log(idx)),('exp',idx)]:
            t=t.astype(float);v=t-t.mean();v/=v@v
            slope=y@v;inter=y.mean()-slope*t.mean()
            sb=boot@v;ab=boot.mean(1)-sb*t.mean()
            e=y-inter-slope*t;loss=np.sqrt(np.mean(e**2))
            low,high=ci(sb);al,ah=ci(np.exp(ab))
            results.append(dict(**m,model=model,a=np.exp(inter),a_lo=al,a_hi=ah,b=slope,b_lo=low,b_hi=high,scale=1/slope if model=='exp' and slope>0 else None,rmse=loss,r2=1-loss**2/y.var() if y.var()>0 else None))
            resids.append(pd.DataFrame(dict(**m,model=model,r=idx,residual=e)))
        for row in results:
            best=min(results,key=lambda r:r['rmse'])
            row['winner']=best['model'] if best['b']>0 else 'no_growth'
            tables['growth'].append(row)
def matrix(xs,last):
 a=np.zeros((len(xs),last+1))
 for row,x in zip(a,xs):row[:len(x)]=x
 return a
def process(l,u,js):
 q=u/10000;data=defaultdict(list);info=defaultdict(list);extra=defaultdict(list);count=0
 for j in js:
    i=j[0];p=locate(i);a,b=read(p,j);count+=10
    if i[0]=='Y':tables['timing'].append(json.loads(p.with_suffix('.json').read_text()))
    for r in b:
        cap=int(r.get('cap',r['sources']));st='A' if r['run']==i else 'B'
        if i[0]=='Y':extra[st,cap].append(r['a'])
        if cap!=64 or (st=='A' and not u and data['A']):continue
        t=a[0 if st=='A' else int(r['run'][-1])]
        M=int(r['G']);k=int(r['k']);sh=int(r['shortcuts']);inside=int(r['inside'])
        assert 0<=inside<=sh<=int(t['rewired']) and (st=='B' or sh==int(t['rewired']))
        row=dict(M=M,fraction=M/l**2,ell=float(r['ell']),selected0=int(t['rewired']),long0=int(t['nonlocal']),remaining_selected=sh,inside=inside,density=inside/M,original_remaining=2*l*l-k-sh,removed=k,observed=int(r['maxdist']))
        if st=='B':row.update(J=float(t['J']),rm=float(t['rm']),rp=float(t['rp']),position=int(t['position']))
        info[st].append(row);data[st].append(r['a'])
        tables['measurements'].append(dict(L=l,q=q,state=st,id=r['run'],block=i,seed=j[3] if st=='A' else t['pair_seed'],**row))
 n=count//10 if u else count
 assert len(data['B'])==count and len(data['A'])==(n if u else 1)
 w=rng.multinomial(n,np.full(n,1/n),size=B).astype(float)/n
 last=max(512,max(len(a)-1 for xs in [*data.values(),*extra.values()] for a in xs))
 for st in 'AB':
    meta=dict(L=l,q=q,state=st)
    a=matrix(data[st],last);v=a.cumsum(1);M=v[:,-1];x=np.arange(last+1)
    f=pd.DataFrame(info[st]);h=a.mean(0);y=h.cumsum();reach=y/y[-1];d=h*x/y
    assert np.array_equal(M,f.M) and np.allclose((M[:,None]-v).sum(1)/(M-1),f.ell,atol=1e-8,rtol=0)
    bs={key:stats(meta,key,f[key].values,w) for key in f}
    dist[q,st,l]=(f.ell.mean(),bs['ell'],M.mean(),bs['M'])
    if not u and st=='A':
        k=x[1:l//2]
        assert np.all(h[k]==4*k) and np.all(y[k]==1+2*k*(k+1)) and np.allclose(d[k],4*k*k/(1+2*k*(k+1))) and abs(f.ell[0]-l/2*l**2/(l**2-1))<1e-9
    za=w@a.reshape(n,-1,last+1).mean(1) if len(a)>1 else np.broadcast_to(h,(B,len(h)))
    zv=za.cumsum(1);zd=za*x/zv
    assert np.allclose(x*(1-np.r_[0,y[:-1]]/y),d)
    for key,value,z in [('A',h,za),('V',y,zv)]:fits(dict(**meta,quantity=key),x,reach,value,z)
    ratios=a*x/v
    g=dict(**meta,r=x,A=h,V=y,DW=d,mean_ratio=ratios.mean(0),reach=reach,mean_reach=(v/M[:,None]).mean(0),saturated=reach>=.9)
    for key,z,raw in [('A',za,a),('V',zv,v),('DW',zd,ratios)]:
        g[key+'_sd']=raw.std(0,ddof=int(len(a)>1));g[key+'_se']=z.std(0,ddof=1)
        g[key+'_lo'],g[key+'_hi']=ci(z)
    g['central']=np.full(len(x),np.nan)
    g['central'][2:-1]=np.log(y[3:]/y[1:-2])/np.log(x[3:]/x[1:-2])
    for width in [5,9,17]:
        t=np.lib.stride_tricks.sliding_window_view(np.log(x[1:]),width)
        t=t-t.mean(1,keepdims=True)
        g['local'+str(width)]=np.pad((t*np.lib.stride_tricks.sliding_window_view(np.log(y[1:]),width)).sum(1)/(t*t).sum(1),(width//2+1,width//2),constant_values=np.nan)
    if st=='A':base=zd;baseline=d
    else:
        g['change']=d-baseline;g['change_lo'],g['change_hi']=ci(zd-base)
    peak=np.argmax(d);pre=np.argmax(np.where(reach<=.2,d,-1))
    row=dict(**meta,histories=count,old=sum(j[0][0]!='Y' for j in js)*10,graphs=n if u else 1,units=n if u or st=='B' else 1,K=64,measurements=len(a),M=M.mean(),fraction=M.mean()/l**2,ell=f.ell.mean(),ell_lo=ci(bs['ell'])[0],ell_hi=ci(bs['ell'])[1],r_peak=h.argmax(),A_peak=h.max(),maxdist=f.observed.max(),Dmax=d[peak],r_max=peak,Dpre=d[pre],r_pre=pre,density=f.density.mean(),saving_pct=100*(1-64/M).mean(),x=l*np.sqrt(q),scaled=f.ell.mean()/l)
    for pct in [5,10,20,50,90]:
        k=np.searchsorted(reach,pct/100);row['r'+str(pct)]=k;row['D'+str(pct)]=d[k]
        row['lo'+str(pct)],row['hi'+str(pct)]=ci(zd[:,k])
    tables['conditions'].append(row)
    if st=='B' and u:
        for key in ['ell','J','rm','M','D8','D16']:
            z=ratios[:,int(key[1:])] if key.startswith('D') else f[key].values
            t=f.density.values.reshape(n,-1).mean(1);zz=z.reshape(n,-1).mean(1)
            tables['associations'].append(dict(**meta,metric=key,correlation=np.corrcoef(t,zz)[0,1] if min(t.std(),zz.std())>0 else None))
    if extra[st,64]:
        def sample(cap):
            aa=matrix(extra[st,cap],last);vv=aa.cumsum(1)
            return aa*x/vv,aa.mean(0)*x/vv.mean(0),(aa@x)/(vv[:,-1]-1)
        b0,c0,e0=sample(64)
        for cap in [128,256]:
            b1,c1,e1=sample(cap)
            for k in [0,*fixed]:
                delta=e0-e1 if not k else b0[:,k]-b1[:,k]
                tables['precision'].append(dict(**meta,cap=cap,r=k,metric='ell' if not k else 'DW',n=len(delta),minK=min(cap,int(min(sum(z) for z in extra[st,cap]))),diff=(e0-e1).mean() if not k else c0[k]-c1[k],rms=np.sqrt(np.mean(delta**2)),reach=reach[k] if k else None))
    curve=pd.DataFrame(g);curve.loc[0,['DW','mean_ratio','DW_lo','DW_hi']+(['change','change_lo','change_hi'] if st=='B' else [])]=np.nan
    curves.append(curve)
    del a,v,za,zv,zd,ratios,z,raw
 print(l,q,count,flush=True)
def scaling():
 for u in U:
    q=u/10000
    for st in 'AB':
        ls=sorted(targets)
        e,b,m,c=map(np.array,zip(*(dist[q,st,l] for l in ls)))
        for j in range(5):
            t=np.log(b[j+1]/b[j]);s=np.log(e[j+1]/e[j])
            for key,p,ps in [('N',np.log(4),np.log(4)),('M',np.log(m[j+1]/m[j]),np.log(c[j+1]/c[j]))]:
                valid=ci(t)[0]>.01 and s>.01
                low,high=ci(ps/t) if valid else (None,None)
                tables['global'].append(dict(q=q,state=st,base=key,L1=ls[j],L2=ls[j+1],ell=np.sqrt(e[j]*e[j+1]),den=s,stable=valid,D=p/s if valid else None,lo=low,hi=high))
        for j in [0,2,3]:
            for name,fun in [('log',lambda l,a,b:a+b*np.log(l)),('power',lambda l,a,b:a*l**b)]:
                p=curve_fit(fun,np.array(ls[j:],float),e[j:],p0=[1.,.5],maxfev=5000)[0]
                tables['size_models'].append(dict(q=q,state=st,Lmin=ls[j],model=name,a=p[0],b=p[1],rmse=np.mean((fun(np.array(ls[j:],float),*p)-e[j:])**2)**.5))
def main(out,preview):
 js=prior();oldhash=pd.read_csv(H/'old.csv');groups=defaultdict(list)
 for row in oldhash.itertuples():
    if row.u in U:
        assert digest(path(row.id))==row.sha256
        groups[row.L,row.u].append(js[row.id])
 if not preview:
    assert not list(F.glob('*.part'))
    for j in plan29():
        if locate(j[0]).exists():groups[j[1],round(10000*j[2])].append(j)
    assert len(list(F.glob('*.zip')))==sum(i[0][0]=='Y' for a in groups.values() for i in a)
 for (l,u),a in sorted(groups.items()):process(l,u,a)
 assert len(groups)==42
 scaling()
 df=pd.concat(curves,ignore_index=True)
 df.to_csv(out/'curves.csv.gz',index=False)
 df[df.r.isin(fixed)].to_csv(out/'fixed.csv',index=False)
 pd.concat(resids).to_csv(out/'residuals.csv.gz',index=False)
 for name,items in tables.items():
    d=pd.DataFrame(items)
    if name=='measurements':
        assert d.id.is_unique and d.seed.is_unique
    d.to_csv(out/(name+('.csv.gz' if name=='measurements' else '.csv')),index=False)
 import plot29
 plot29.draw(out)
 import report29
 report29.finish(out,preview)
if __name__=='__main__':
 preview='preview' in sys.argv
 out=R/'preview' if preview else T
 if (out/'conditions.csv').exists():out=R/('reanalysis-'+uuid.uuid4().hex[:7])
 out.mkdir(exist_ok=True)
 main(out,preview)
