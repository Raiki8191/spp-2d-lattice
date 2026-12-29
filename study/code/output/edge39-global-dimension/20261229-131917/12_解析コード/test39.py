"""Deterministic fixtures, no trajectory simulation. Never writes to production folders."""
import ctypes,time
from datetime import datetime
from pathlib import Path
import wait39 as w

def test_gate():
    h={'stage':'measuring','completed':1000,'total':5000}
    s={'stage':'waiting'}
    assert w.classify(h,s)=='waiting_edge38'
    h.update(stage='complete',completed=5000)
    assert w.classify(h,s)=='waiting_edge37'
    s.update(stage='production',active=['batch'],completed=0)
    assert w.classify(h,s)=='waiting_edge37'
    s.update(completed=1)
    assert w.classify(h,s)=='ready'
    s.update(stage='complete',completed=71930,remaining=0)
    assert w.classify(h,s)=='ready'
    s.update(stage='blocked')
    try:w.classify(h,s)
    except RuntimeError:pass
    else:raise AssertionError('Failed open')
    assert not w.enough(dict(cpu=30,freeMB=6000,commitMB=2000,diskGB=100))
    assert not w.enough(dict(cpu=90,freeMB=6000,commitMB=5000,diskGB=100))
    assert w.enough(dict(cpu=30,freeMB=6000,commitMB=6000,diskGB=100))

def test_all():
    test_gate()
    root=ROOT/'preflight'/datetime.now().strftime('%Y%m%d_%H%M%S_%f')
    print(root,flush=True)
    f={i:root/v.name for i,v in F.items()}
    for p in f.values():p.mkdir(parents=True)
    assert estimate(np.array([-.2,-.1,-.2]))['status']=='nonpositive'
    assert estimate(np.array([.1,-.1,.2]))['status']=='crosses_zero'
    assert estimate(np.array([np.nan,.1,.2]))['status']=='missing'
    close(weights(512,.05)[:,0],weights(512,.05)[:,9],'blocks')
    assert not np.array_equal(weights(512,.05),weights(256,.05))
    byq={q:{} for q in QS};rows=[];native=[]
    z=np.arange(2001)
    for q in QS:
        for site in SITES:
            frac=(int(site[1:])/100 if site in P else 1. if site=='init' else .48)
            k=0 if q==1 and site=='P99' else 100
            for l in LS:
                G=l*l*frac
                ell=G**.5/2 if q==0 else 1+(1+frac)*np.log(G)/(1+q)
                if not k:G=ell=np.nan
                r=dict(L=l,q=q,site=site,subset='main',n=k,graphs=10 if q else 1,units=10 if q else k,
                       G=G,ell=ell,P=frac,MAE=0,afterFraction=0,jump=0,Rshort=q*.3,retained=1-q*.3)
                for key in ['G','ell','Rshort','retained']:
                    r[key+'Lo']=r[key]*.993;r[key+'Hi']=r[key]*1.007
                rows.append(r)
                v=np.column_stack([np.full(len(z),G),ell*(1+.005*np.sin(z*l*(1+q)))])
                byq[q]['main',site,l]=v
                if site in P:
                    for sub in SUB:byq[q][sub,site,l]=v
            if not k:continue
            for sizes in [LS,LS[1:]]:
                x,y=np.array([byq[q]['main',site,l][0] for l in sizes]).T
                for kind in ('log','power'):
                    b,a=np.polyfit(np.log(x),np.log(y) if kind=='power' else y,1)
                    pred=a+b*np.log(x)
                    if kind=='power':pred=np.exp(pred)
                    for l,yp,err in zip(sizes,pred,y-pred):
                        native.append(dict(q=q,site=site,model=kind,Lmin=sizes[0],Lmax=1024,L=l,
                            intercept=a,slope=b,prediction=yp,residual=err,rmse=np.mean((y-pred)**2)**.5))
    def guard(*args,**kw):
        if args: print(*args,kw,flush=True)
    p=root/'synthetic_fits.csv'
    save(pd.DataFrame(native),p)
    frames=compute(f,pd.DataFrame(rows),byq,p,guard)
    m,l,g,d,t,a=frames
    close(g[g.q==0].D,2,'known D')
    close(l[l.q==0].D,2,'pair D')
    close(a[(a.q>0)&(a.model=='log')&(a.status=='ok')].rmse,0,'exact log')
    assert (l[(l.q==1)&(l.site=='P99')].status=='missing').all()
    assert (a.source=='edge38').sum()==516
    assert len(read(f[10]/'sensitivity_dimensions.csv'))==3850
    made=finish(f,frames,guard,True)
    assert len(made)==8
    print('PASS',root,len(made),flush=True)

if __name__=='__main__':
    assert ctypes.windll.kernel32.SetPriorityClass(ctypes.c_void_p(-1),64)
    from analysis39 import *
    test_all()
