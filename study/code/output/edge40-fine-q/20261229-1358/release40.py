"""Run only through the verified controller. All analysis writes stay in this run."""
import os,sys,time,zipfile,hashlib,csv,json
from pathlib import Path
import wait40 as gate
from wait40 import require,sha,write,read,RUN,stamp
DATA=RUN/'data'
_last=0
def guard():
    global _last
    if _last and time.monotonic()-_last<10:return
    while True:
        m=gate.sample_resources()
        if gate.enough(m) and not gate.other_busy(owner=os.getppid()):
            _last=time.monotonic()
            return
        print('waiting for capacity',m,flush=True)
        time.sleep(20)
def digest_files(paths):
    return {p.relative_to(RUN).as_posix():sha(p) for p in paths}
def bundle(root,filename,files,poll):
    out=root/filename
    temp=root/(filename+'.part')
    names={}
    with zipfile.ZipFile(temp,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=3) as z:
        for p in sorted(files):
            poll()
            require(p.is_file() and p.stat().st_size and p.resolve().is_relative_to(root),p)
            k=p.relative_to(root).as_posix()
            require(k not in names,('archive collision',k))
            names[k]=sha(p)
            z.write(p,k,compress_type=zipfile.ZIP_STORED if p.suffix in ('.gz','.png','.npz') else zipfile.ZIP_DEFLATED)
    with zipfile.ZipFile(temp) as z:
        require(len(z.infolist())==len(names)>0 and set(z.namelist())==set(names),filename)
        for k,digest in names.items():
            poll()
            # Stream-decompress every member to EOF to verify its CRC and content, without
            # making a second copy of the research output in the working tree.
            with z.open(k) as stream:require(hashlib.file_digest(stream,'sha256').hexdigest()==digest,k)
    for i in range(10):
        try:os.replace(temp,out);break
        except PermissionError:
            if i==9:raise
            time.sleep(.3*(i+1))
    return sha(out)
def validate_size(l):
    import stats40 as a
    summary=a.read(DATA/f'summary{l}.csv')
    require(len(summary)==246 and set(summary.u)==set(a.Q),l)
    require(set(summary.site)==set(a.SITES) and not summary.duplicated(['site','u']).any(),l)
    require((summary[summary.site.isin(['init','jump']+a.MAJOR)].n==100).all(),'incomplete main')
    require((summary[summary.site.isin(a.MAJOR)].RshortN>0).all(),l)
    require(summary.loc[summary.site.isin(set(a.POINTS)-set(a.MAJOR)),'Rshort'].isna().all(),'incidental R')
    for u in a.Q:
        g=summary[summary.u==u]
        require((g.graphs<=(1 if not u else 10)).all() and (g.n<=100).all(),u)
    h=a.read(DATA/f'histories{l}.csv')
    require(h.run.is_unique and len(h)==600 and (h.source=='edge40').sum()==300,l)
    require((h.Pm-h.Pp==h.J).all(),l)
    sens=a.read(DATA/f'sensitivity{l}.csv')
    require(len(sens)==594 and set(sens.subset)==set(a.SUB),l)
    names=[DATA/f'{name}{l}.csv' for name in ['summary','sensitivity','locations','histories','checks','influence']]
    for u in a.Q:
        names.extend([DATA/f'curves{l}_{u}.csv.gz',DATA/f'draws{l}_{u}.npz'])
    require(len(names)==18 and all(p.stat().st_size>0 for p in names),l)
    write(f'checkpoints/analysed{l}.json',dict(L=l,files=digest_files(names),time=stamp(),replayed=300,control=300))
def validate_plots(figdir,paths,early):
    with open(figdir/'plots40.csv',encoding='utf-8-sig') as f:manifest=list(csv.DictReader(f))
    require(len(paths)==len(manifest)==(10 if early else 20),'figures')
    require({p.name for p in paths}=={row['file'] for row in manifest},'plot list')
    for row in manifest:
        require(all(x in row['file'] for x in ['0.0500','0.0525','0.0550','0.0575','0.0600']),row)
        require(float(row['dpi'])>=330 and row['legend_checked']==row['series_checked']=='True',row)
        for name in row['source'].split('|'):require((DATA/name).stat().st_size>0,name)
def analysis(l):
    from stats40 import analyse_size
    analyse_size(l,DATA,guard)
    validate_size(l)
def publish(early):
    from compare40 import compare
    from plots40 import draw
    out=RUN/'figures'/('L512' if early else 'all')
    compare(DATA,guard,early)
    paths=draw(DATA,out,guard,early)
    validate_plots(out,paths,early)
    name='Professor_L512_fineQ.zip' if early else 'Professor_AllSizes_fineQ.zip'
    contents=paths+[out/'plots40.csv']
    if early:
        contents+= [DATA/n for n in ['L512.md','summary512.csv','sensitivity512.csv','influence512.csv',
                                     'adjacent_q.csv','main.csv','graph_sensitivity.csv']]
        contents+= list(DATA.glob('curves512_*.csv.gz'))
        for k in ['main','adjacent_q','graph_sensitivity']:
            # Preserve the exact early tables when all-size aggregation later completes.
            os.replace(DATA/(k+'.csv'),DATA/(k+'_512.csv'))
        contents=[p.with_name(p.stem+'_512.csv') if p.stem in ('main','adjacent_q','graph_sensitivity') else p for p in contents]
    result=bundle(RUN,name,contents,guard)
    if early:
        write('checkpoints/early.json',dict(time=stamp(),completed=300,archive=result,figures=len(paths)))
        return
    from run40 import check_seal
    check_seal()
    archives={name:result,'Professor_L512_fineQ.zip':read(RUN/'checkpoints/early.json')['archive']}
    raw=list((RUN/'production').glob('*.json.gz'))
    require(len(raw)==1500,len(raw))
    manifest=[]
    for path in sorted(raw):
        guard()
        x=read(RUN/'checkpoints'/(path.name[:-8]+'.json'))
        require(x['run']==path.name[:-8] and x['sha256']==sha(path),path)
        manifest.append(x)
    from stats40 import save
    save(DATA/'raw_manifest.csv',manifest)
    for l in gate.SIZES:
        for key,digest in read(RUN/f'checkpoints/analysed{l}.json')['files'].items():require(sha(RUN/key)==digest,key)
    other=[p for p in RUN.iterdir() if p.suffix in ('.md','.py','.java','.ps1','.csv','.json') and p.name not in
           ('state.json','verified40.json','complete.json')]
    other.extend([RUN/'preflight/source_crc.json'])
    for folder in (DATA,RUN/'figures',RUN/'classes'):
        other.extend(p for p in folder.rglob('*') if p.is_file() and p.suffix in
                     ('.csv','.md','.gz','.png','.npz','.class'))
    other.extend(p for p in (RUN/'checkpoints').glob('*.json') if not p.name.endswith(tuple(f'_{j}.json' for j in range(10))))
    require((DATA/'REPORT.md').stat().st_size>1000 and (DATA/'checks39.csv').stat().st_size>1000,'missing analysis')
    archives['Analysis_fineQ.zip']=bundle(RUN,'Analysis_fineQ.zip',other,guard)
    write('verified40.json',dict(validated=True,time=stamp(),completed=1500,independent_new=0,
          nControls=1500,archives=archives,figures=len(paths),bootstrap=2000))
if __name__=='__main__':
    phase,ls,pid=sys.argv[1:]
    require(os.getppid()==int(pid)==int(read(RUN/'state.json')['pid']),'launch through controller')
    require(read(RUN/'proof40.json')['verified'] and (RUN/'preflight/source_crc.json').is_file(),'release')
    guard()
    if phase=='table':analysis(int(ls))
    elif phase in ('early','final'):publish(phase=='early')
    else:raise ValueError(phase)
