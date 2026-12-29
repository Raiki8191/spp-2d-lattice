"""Only lightweight tests. Deterministic numerical examples; no simulator or production writes."""
import os,sys,ctypes,time,json
from pathlib import Path
from wait40 import sample_resources, classify, RUN, PACKS39
def drygate():
    h={'stage':'measuring','pid':1,'total':5000,'completed':4013}
    w={'stage':'waiting','pid':2};d={'stage':'waiting_edge38','pid':3}
    st={'edge38':h,'edge37':w,'edge39':d}
    assert classify(st)=='waiting_edge38'
    h.update(stage='complete',completed=5000)
    assert classify(st)=='waiting_edge37'
    w.update(stage='complete',completed=71930,total=119000,remaining=0)
    assert classify(st)=='waiting_edge39'
    d.update(stage='complete',exit=0,archives=dict.fromkeys(PACKS39,1))
    assert classify(st)=='finished'
    for x in (w,h,d):
        x.update(stage='blocked')
        try:classify(st)
        except RuntimeError:pass
        else:raise AssertionError('failed open')
        x.update(stage='complete')
def fixture():
    import stats40 as a, compare40 as c,release40 as release
    import numpy as np
    folder=RUN/'preflight'/('test_'+str(time.time_ns()))
    folder.mkdir(parents=True)
    print(folder)
    # Exact two-dimensional scaling, including a check of the zero-growth case.
    z=[]
    for l in a.LS:
        info=[];sensitivity=[];influence=[];h=[]
        for u in a.Q:
            q=u/10000
            values={}
            for s in a.PRIMARY:
                p=int(s[1:])/100 if s in a.POINTS else 1
                row=dict(L=l,q=q,u=u,site=s,graphs=10 if u else 1,n=100,P=p,MAE=0.,cross_jump=0,after=0.,
                      within01=100,within02=100,RshortN=100,D16=1.5,fraction16=.15)
                for k,v in dict(G=l*l*p,ell=l*p**.5,Rshort=q**2,retained=1-q,Dmax=2.,shortG=u,density=q).items():
                    row[k]=row[k+'Lo']=row[k+'Hi']=v
                    values[s+'_'+k]=np.full(2000,v)
                info.append(row);z.append(row)
                if s in a.MAJOR:
                    for mode in ['left','right']:sensitivity.append(dict(row,subset=mode))
                    if u:
                        for g in range(10):influence.append(dict(L=l,u=u,site=s,metric='Rshort',estimate=q*q,delta=0))
            for j in range(100):
                key=f'test_{l}_{u}_{j}';h.append(dict(run=key,u=u,pair_seed=key+'a',path_seed=key+'b'))
            np.savez_compressed(folder/f'draws{l}_{u}.npz',**values)
        for k,tab in [('summary',info),('sensitivity',sensitivity),('histories',h),('influence',influence)]:
            a.save(folder/f'{k}{l}.csv',tab)
    c.compare(folder,lambda:None,True,False)
    c.compare(folder,lambda:None,False,False)
    local=a.read(folder/'local.csv')
    assert len(local)==312 and np.allclose(local.D,2)
    tab=a.pd.DataFrame(z);tab['ell']=1.
    vectors={(r.L,r.u,r.site,k):np.full(2000,getattr(r,k)) for r in tab.itertuples() for k in ['G','ell']}
    unstable=folder/'unstable';unstable.mkdir()
    assert c.dimensions(tab,vectors,unstable,False).D.isna().all()
    release.bundle(folder,'fixture.zip',[folder/'L512.md',folder/'REPORT.md',folder/'local.csv'],lambda:None)
    # One existing measurement: check both sides of all major P crossings and raw shell.
    import measure40 as m
    x=next(x for x in a.rows(next(a.H.glob('02_*/plan.csv'))) if int(x['L'])==64 and int(x['u'])==500)
    y=next(a.input_records(64,500))
    m.check_record(y,x,0)
    dest=folder/'fixture.json.gz'
    m.writefile(dest,y)
    assert m.readfile(dest)==y
    try:m.writefile(dest,y)
    except AssertionError:pass
    else:raise RuntimeError('overwrite allowed')
    print('PASS: fixture reports, 312 slopes, zero growth, archive, protected IO',flush=True)
if __name__=='__main__':
    assert ctypes.windll.kernel32.SetPriorityClass(ctypes.c_void_p(-1),64)
    if sample_resources()['commitMB']<1000:sys.exit('Defer test')
    for k in ('TEMP','TMP','TMPDIR','MPLCONFIGDIR'):os.environ[k]=str(RUN/'preflight')
    drygate();fixture()
