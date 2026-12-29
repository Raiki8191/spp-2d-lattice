import os,time,json,sys,traceback,msvcrt,platform
from pathlib import Path
O=Path(__file__).resolve().parents[1];A=O.parents[1]/'edge31-audit/20261228-163154'
def status(step,**kw):
 p=O/'status.tmp'
 p.write_text(json.dumps(dict(time=time.strftime('%F %T'),pid=os.getpid(),step=step,**kw),ensure_ascii=False,indent=2),encoding='utf8')
 os.replace(p,O/'status.json')
if not __debug__:raise RuntimeError('assertions required')
def wait():
 while True:
    try:p=json.loads((A/'progress.json').read_text())
    except (PermissionError,FileNotFoundError):time.sleep(15);continue
    if p['stage']=='complete':
        assert p['done']==22400 and p['pending']==0 and not p['errors']
        return
    if p['errors'] or p['stage'] in ('failed','paused'):
        status('edge31_hold',stage=p['stage'],errors=p['errors'])
    else:status('waiting',stage=p['stage'],done=p['done'],pending=p['pending'])
    time.sleep(180)
def verify():
 status('verifying')
 z=A/'audit_complete.zip';c=A/'complete'
 docs=[A/'REPORT.md',c/'RESULT.md',c/'conditions.csv',c/'joined.csv.gz',A/'original.csv',A/'fits.csv',A/'distribution.csv',A/'power_noise.csv',A/'code/trace.py',A/'code/Audit.java']
 assert (A/'error.log').read_bytes().strip()==b''
 with zipfile.ZipFile(z) as f:
    assert f.testzip() is None
    for p in docs:
        name=p.relative_to(A).as_posix()
        assert hashlib.sha256(f.read(name)).hexdigest()==sha(p)
    assert len([k for k in f.namelist() if k.startswith('complete/comparison_') and k.endswith('.png')])==7
 assert '22,400' in (c/'RESULT.md').read_text(encoding='utf8') and 'Edge.java' in (A/'REPORT.md').read_text(encoding='utf8')
 a=read(c/'conditions.csv');assert len(a)==28 and a['count'].sum()==22400 and a[['classFullB','classFullD','classPlotB','classPlotD']].sum().sum()==0
 b=read(c/'joined.csv.gz');d=read(A/'original.csv')
 assert len(b)==22400 and len(d)==36400 and d.run.is_unique and b.run.is_unique and d.pair_seed.is_unique
 assert (d.Pm-d.Pp==d.J).all() and (d.J<=d.J_request).all() and (2*d.J<=d.Pm).all()
 assert set(d.q)==set(Q) and set(d.L)==set(L+[1024])
 for (q,l),g in d.groupby(['q','L']):
    assert len(g)==(200 if l==1024 else 1000)
    if l<128:assert g.run.str.startswith('E').all()
 assert len(d.groupby(['q','L']))==42
 assert b.classFull.isin(['A','C']).all() and b.classPlot.isin(['A','C']).all()
 assert (b.e_b==b.k).all() and (b.e_a==b.k-1).all() and (b.r_J==b.J_request).all()
 orig=d[d.L>=128].set_index('run').sort_index();check=b.set_index('run').sort_index()
 assert orig.index.equals(check.index)
 for col in orig:
    assert np.array_equal(orig[col],check[col]),col
 for col in ['Pm','Sm','Pp','Sp','J']:assert np.array_equal(b[col],b['e_'+col])
 keys=[p+'_'+x for p in ('inv','rnd') for x in ('Pm','Sm','J')]
 assert np.isfinite(b[keys]).all().all()
 inputs={str(p.relative_to(A)):sha(p) for p in docs+[z]}
 if (O/'inputs.json').exists():assert json.loads((O/'inputs.json').read_text())['sha256']==inputs
 else:record('inputs.json',dict(base=str(A),sha256=inputs,levels={'32,64':'stats and trials matched, no replay','128,256,512,1024':'replayed'},counts={'fit':35000,'validation':1400},python=platform.python_version(),numpy=np.__version__,pandas=pd.__version__,java=subprocess.run(['java','-version'],capture_output=True,text=True).stderr,primary='C',K=K,B=B))
 # Integrity checks above cover every row. The training API receives no holdout rows.
 x=d.merge(b[['run']+keys],on='run',how='left',validate='1:1')
 return x[x.L<1024].copy()
def archives():
 for name in ['Summary','Analysis']:
    tmp=O/(name+'.partial')
    with zipfile.ZipFile(tmp,'w',zipfile.ZIP_DEFLATED,compresslevel=5) as f:
        for p in O.rglob('*'):
            if not p.is_file():continue
            r=p.relative_to(O)
            if p.suffix not in ['.csv','.md','.png','.npz','.json','.py','.java','.jsonl'] or p.name.startswith('part') or p.name=='status.json':continue
            if name=='Summary' and r.parts[0] not in ('main','tables','REPORT.md','inputs.json','FROZEN.json'):continue
            if name=='Analysis' and r.parts[0]=='train' and p.name!='draws.npz':continue
            f.write(p,r)
    with zipfile.ZipFile(tmp) as f:assert f.testzip() is None and 'REPORT.md' in f.namelist()
    os.replace(tmp,O/(name+'.zip'))
 record('archives.json',{p.name:sha(p) for p in O.glob('*.zip')})
def main():
 lock=(O/'lock').open('a+b');msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
 if (O/'archives.json').exists():return
 wait()
 import core
 globals().update({k:v for k,v in vars(core).items() if not k.startswith('_')})
 from train import train
 from validate import freeze_check,validation
 from figures import plots
 from report import make
 d=verify()
 subprocess.run(['javac','-encoding','UTF-8',S/'Search.java'],check=True)
 if not (O/'FROZEN.json').exists():train(d)
 freeze_check();status('validation')
 h=read(A/'original.csv').query('L==1024')
 d=pd.concat([d,h],ignore_index=True)
 validation(d)
 prev=read(A/'distribution.csv').query("mode=='raw'")
 shapes=read(O/'all_shape.csv').merge(prev,on=['q','L','var'],suffixes=('_new','_old'))
 assert len(shapes)==56 and np.allclose(shapes.cv_new,shapes.cv_old,rtol=1e-12,atol=1e-14)
 for q in Q:
    status('figures',q=q);plots(d,q)
 status('report');make();freeze_check()
 assert len(list((O/'tables').glob('T*.csv')))==8
 status('packing');archives();status('complete')
if __name__=='__main__':
 try:main()
 except Exception:
    (O/'failure.txt').write_text(traceback.format_exc(),encoding='utf8')
    status('failed',error=traceback.format_exc());raise

