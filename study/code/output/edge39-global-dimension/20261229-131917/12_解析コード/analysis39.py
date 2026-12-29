"""The only production entry is wait39.py. Analysis never starts a simulator."""
from estimate39 import *
from wait39 import DELIVERABLES
from models39 import models
import zipfile,sys

def load_inputs(guard):
    stats=next(H.glob('10_*'))
    fits=next(H.glob('08_*'))/'fits.csv'
    files=[next(H.glob('02_*'))/'plan.csv',fits,H/'final38.py',H/'analyse38.py',H/'complete.json']
    records=[]; byq={q:{} for q in QS}; audits=[]
    for l in LS:
        batch=[]
        files.extend([stats/f'{name}{l}.csv' for name in ('audit','locations','summary','sensitivity')])
        files.append(stats/f'done{l}.json')
        for q in QS:
            guard('checking measured histories',L=l,q=q,total=5000,completed=1000*LS.index(l)+100*QS.index(q))
            rows,y,z=inputs(l,q,guard)
            records.extend(rows)
            byq[q].update({(mode,site,l):v for (mode,site),v in y.items()})
            batch.append(z)
            files.append(stats/f'draws{l}_{round(q*10000)}.npz')
        audits.append(inputs.cache['audit'])
        save(pd.concat(batch),F[2]/f'paired{l}.csv.gz')
    a=pd.concat(audits,ignore_index=True)
    check(len(a)==5000 and a.run.is_unique and a.pair_seed.is_unique and a.path_seed.is_unique,'run or stream overlap')
    check((a.groupby(['L','q']).size()==100).all() and a.groupby(['L','q']).ngroups==50,'design')
    check((a.groupby(['L','q','id']).size()==10).all(),'incomplete graph batches')
    save(a,F[2]/'inventory.csv')
    manifest=[]
    for p in files:
        guard()
        manifest.append(dict(source=str(p.relative_to(H)),bytes=p.stat().st_size,sha256=sha(p)))
    save(pd.DataFrame(manifest),F[2]/'sources.csv')
    df=pd.DataFrame(records)
    check(len(df)==3400 and not df.duplicated(['q','L','site','subset']).any(),'incomplete measurements')
    for l in LS:
        row=df[(df.L==l)&(df.q==0)&(df.site=='init')].iloc[0]
        close([row.G,row.ell],[l*l,l**3/(2*(l*l-1))],'periodic lattice without self-pairs')
    return df,byq,fits

def contrast(values,signs,what):
    values=np.array(values)
    if what=='D':
        if any(estimate(z)['status']!='ok' for z in values):
            return {'D':np.nan,'DLo':np.nan,'DHi':np.nan,'Dn':0}
        values=np.divide(1,values,out=np.full_like(values,np.nan),where=values>0)
    d=np.asarray(signs)@values
    lo,hi=ci(d)
    return {what:d[0],what+'Lo':lo,what+'Hi':hi,what+'n':int(np.isfinite(d[1:]).sum())}

def changes(draws):
    items=[]
    for site in SITES:
        def add(q,name,vals,signs):
            items.append(dict(q=q,site=site,contrast=name,**contrast(vals,signs,'b'),**contrast(vals,signs,'D')))
        for q,y in draws.items():
            for name,a,b in [('large-small','512-1024','64-128'),('last-step','512-1024','256-512'),
                             ('C-A','C','A')]:
                add(q,name,[y[site,a],y[site,b]],[1,-1])
            if q:
                for tag in ('A','512-1024'):
                    add(q,'minus-q0-'+tag,[y[site,tag],draws[0][site,tag]],[1,-1])
        add(np.nan,'gap-change',[draws[q][site,s] for q in (.06,.05) for s in ('512-1024','64-128')],[1,-1,-1,1])
    return pd.DataFrame(items)

def check_intervals(df,names,label):
    for k in names:
        v=df[k]
        t=1e-10*(1+v.abs())
        bad=(v<df[k+'Lo']-t)|(v>df[k+'Hi']+t)
        check(not bad.any(),('point outside percentile interval',label,k,df[bad].head(4).to_dict('records')))

def compute(f,df,byq,fits,guard):
    outputs=[];draws={};main={}
    for q in QS:
        guard('global and adjacent OLS',q=q)
        dataset=byq.pop(q)
        main.update({(q,s,l):v for (mode,s,l),v in dataset.items() if mode=='main'})
        r,d=dimensions(q,dataset)
        outputs.extend(r);draws[q]=d
    dim=pd.DataFrame(outputs)
    means=df[df.subset=='main'].copy()
    full=dim[dim.subset=='main']
    local=full[full.mid.notna()]
    glob=full[full.mid.isna()]
    check((len(means),len(local),len(glob))==(650,520,390),'grid')
    for key,d in [('global',glob),('local',local)]:
        check_intervals(d,['D','b'],key)
    check_intervals(means,['G','ell'],'measured')
    diff=differences(draws)
    delta=changes(draws)
    check_intervals(diff,['bDiff','Ddiff'],'independent q')
    # Differences in measured means also preserve G,ell pairing and observation positions.
    md=[]
    for site in SITES:
        for l in LS:
            vals=main[.06,site,l]-main[.05,site,l]
            r=dict(L=l,site=site)
            for k,v in zip(('G','ell'),vals.T):
                r[k]=v[0];r[k+'Lo'],r[k+'Hi']=ci(v)
            md.append(r)
    for i,name,data in [
        (2,'means',means),(3,'global',glob),(4,'local',local),
        (5,'inverse',full.drop(columns=['D','DLo','DHi'])),
        (6,'by_q',local.sort_values(['site','low','q'])),(6,'size_change',delta),
        (7,'by_P',local[local.site.isin(P)].assign(targetP=lambda d:d.site.str[1:].astype(int)/100)
           .sort_values(['low','q','targetP'],ascending=[True,True,False])),
        (9,'differences',diff),(9,'mean_differences',pd.DataFrame(md)),
        (9,'focus',means[means.q.isin([0,.05,.06])]),
        (10,'crossings',means[means.site.isin(P)]),(10,'sensitivity_means',df[df.subset!='main']),
        (10,'sensitivity_dimensions',dim[dim.subset!='main']),(10,'unstable',dim[dim.status!='ok'])]:
        save(data,f[i]/(name+'.csv'))
    guard('model comparison')
    model=models(f,means,main,fits,guard)
    if fits is not None:
        comp=read(f[8]/'edge38_check.csv')
        check(len(comp)==len(model[model.source=='edge38'])>0,'no usable native fits')
    return means,local,glob,diff,delta,model

def package(f,guard,test=False):
    root=f[1].parent
    allfiles=sorted(p for folder in f.values() for p in folder.iterdir()
                    if p.is_file() and p.suffix in ('.csv','.md','.py','.ps1','.txt','.png','.gz','.json'))
    figs=[p for p in allfiles if p.suffix=='.png' and p.parent!=f[11]]
    prof=[p for p in allfiles if p.suffix=='.png' and p.parent==f[11]]
    check(test or (len(figs)==81 and len(prof)==15),('graphics count',len(figs),len(prof)))
    for p in prof:
        check(any(a.name==p.name and sha(a)==sha(p) for a in figs),p)
    filesets=[prof,figs,[p for p in allfiles if p.suffix!='.png'],allfiles]
    for i,(name,paths) in enumerate(zip(DELIVERABLES,filesets)):
        guard('archiving',archive=name)
        check(len(paths)>0,name)
        temp=root/(name+'.part')
        with zipfile.ZipFile(temp,'x' if not temp.exists() else 'w',compression=zipfile.ZIP_DEFLATED,compresslevel=3) as z:
            for p in paths:
                guard()
                z.write(p,p.name if i==0 else p.relative_to(root).as_posix(),
                        compress_type=zipfile.ZIP_STORED if p.suffix in ('.png','.gz') else zipfile.ZIP_DEFLATED)
        with zipfile.ZipFile(temp) as z:
            check(len(set(z.namelist()))==len(paths) and z.testzip() is None,name)
        os.replace(temp,root/name)

def finish(f,frames,guard,test=False):
    from report39 import report
    from plots39 import draw
    guard('Japanese research report')
    report(f,*frames,test=test)
    guard('rendering')
    made=draw(f,*frames[:3],guard,test=test)
    check(test or len(made)==81,len(made))
    package(f,guard,test=test)
    return made

def run(guard):
    guard('validating edge38')
    inputs39=load_inputs(guard)
    result=compute(F,*inputs39,guard)
    finish(F,result,guard)
