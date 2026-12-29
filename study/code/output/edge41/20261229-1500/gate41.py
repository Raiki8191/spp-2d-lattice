"""Independent release checks. No heavy archive reads while upstream is active."""
from inventory41 import O,ROOT,H,F,B,D,PLANS,N,ensure,read,rows,sha,validate_plan
from pathlib import Path
import ctypes, datetime as dt, json, os, time, zipfile
STATES={'edge38':H/'status.json','edge37':B/'after38/state.json','edge39':D/'state.json','edge40':F/'state.json'}
ZIPS={'Professor_L512_fineQ.zip','Professor_AllSizes_fineQ.zip','Analysis_fineQ.zip'}
STOP={'blocked','error','interrupted','failed','paused','aborted'}
K=ctypes.windll.kernel32
K.OpenProcess.restype=ctypes.c_void_p
def stamp(ts=None):
    return dt.datetime.fromtimestamp(ts if ts is not None else time.time()).astimezone().isoformat(timespec='seconds')
def rename(tmp,target,replace=False):
    for n in range(10):
        try:
            if replace:os.replace(tmp,target)
            else:tmp.rename(target)
            return
        except PermissionError:
            if n==9:raise
            time.sleep((n+1)*.3)
def atomic(rel,data,replace=False):
    p=O/rel
    p.parent.mkdir(parents=True,exist_ok=True)
    tmp=p.with_name(p.name+f'.{time.time_ns()}.part')
    with tmp.open('x',encoding='utf8') as f:
        json.dump(data,f,indent=2,ensure_ascii=False,allow_nan=False)
        f.flush();os.fsync(f.fileno())
    rename(tmp,p,replace)
def process_born(handle):
    values=[ctypes.c_ulonglong() for _ in range(4)]
    ensure(K.GetProcessTimes(handle,*(ctypes.byref(i) for i in values)),'GetProcessTimes')
    return values[0].value
def resources():
    m=(ctypes.c_ulonglong*8)()
    m[0]=64
    ensure(K.GlobalMemoryStatusEx(ctypes.byref(m)),'Windows memory query')
    import shutil
    return dict(freeMB=m[2]>>20,commitMB=m[4]>>20,diskGB=shutil.disk_usage(O).free>>30)
def upstream():
    for n in range(5):
        try:return {k:read(p) for k,p in STATES.items()}
        except (OSError,ValueError):
            if n==4:raise
            time.sleep(.3)
def classify(status):
    for name in STATES:
        s=status[name]
        ensure(s.get('stage') and s['stage'] not in STOP and int(s['pid'])>0,(name,s))
    if not all(status[name]['stage']=='complete' for name in STATES):return False
    h,b,d,f=[status[k] for k in STATES]
    ensure(h['completed']==h['total']==5000,h)
    ensure(b['completed']==71930 and b['total']==119000 and b['remaining']==0,b)
    ensure(d['exit']==0 and len(d['archives'])==4,d)
    ensure(f['exit']==0 and f['completed']==f['total']==1500 and not f['remaining'] and set(f['archives'])==ZIPS,f)
    return True
def lean(x):
    return {k:x[k] for k in ('pid','time','stage','L','workers','completed','remaining','total','percent','sizeETA') if k in x}
def witness(note,interval=30):
    snap=upstream()
    classify(snap)
    f=snap['edge40'];pid=int(f['pid'])
    old=O/'exit40.json'
    if old.exists():
        rec=read(old)
        ensure(rec['pid']==pid and rec['exit']==0 and classify(snap) and rec['final']==f,'persisted exit mismatch')
        return rec
    ensure(f['stage']!='complete','No prior witnessed exit for this manager. Inspect actual receipt.')
    handle=ctypes.c_void_p(K.OpenProcess(0x101000,0,pid))
    ensure(handle.value,'No live edge40 manager handle')
    try:
        buf=ctypes.create_unicode_buffer(4096);n=ctypes.c_uint(len(buf))
        ensure(K.QueryFullProcessImageNameW(handle,0,buf,ctypes.byref(n)) and
               Path(buf.value).name.lower()=='python.exe','edge40 executable')
        born=process_born(handle)
        start=dt.datetime.fromisoformat(f['started']).timestamp()
        ensure(-2<=start-(born/1e7-11644473600)<120,'edge40 process start mismatch')
        while True:
            snap=upstream()
            classify(snap)
            f=snap['edge40']
            ensure(f['pid']==pid,'edge40 manager PID changed')
            note('waiting_edge40',production=False,completed=0,remaining=13000,edge40=lean(f),
                 observedBorn=born,upstream={k:lean(v) for k,v in snap.items() if k!='edge40'})
            code=K.WaitForSingleObject(handle,interval*1000)
            if code==258:continue
            exitcode=ctypes.c_ulong()
            ensure(code==0 and K.GetExitCodeProcess(handle,ctypes.byref(exitcode)),'no exit status')
            snap=upstream()
            ensure(exitcode.value==0 and classify(snap) and snap['edge40']['pid']==pid,('manager exit',exitcode.value))
            rec=dict(time=stamp(),pid=pid,born=born,exit=exitcode.value,final=snap['edge40'])
            atomic('exit40.json',rec)
            return rec
    finally:K.CloseHandle(handle)
def verify_seal():
    sealed=read(O/'seal41.json')
    ensure({'Start41.ps1','plan.csv','inventory.csv','sources.json','gate41.py','wait41.py','engine41.py','run41.py',
            'analysis41.py','preflight.json'}<=sealed.keys(),'incomplete seal')
    for rel,digest in sealed.items():
        p=O/rel
        ensure(p.resolve().is_relative_to(O) and sha(p)==digest,p)
    ensure({str(p.relative_to(O)).replace('\\','/') for p in (O/'classes').rglob('*.class')}==
           {k.replace('\\','/') for k in sealed if k.endswith('.class')},'unexpected compiled file')
    ensure(read(O/'preflight.json')['passed'] is True,'preflight')
    return len(sealed)
def archive(p,digest,count):
    ensure(sha(p)==digest,p)
    with zipfile.ZipFile(p) as z:
        ensure(len(z.infolist())==len(set(z.namelist()))==count>0 and z.testzip() is None,p)
def verify_release(rec):
    snap=upstream()
    ensure(classify(snap) and snap['edge40']==rec['final'] and rec['exit']==0 and rec['pid']==snap['edge40']['pid'],'missing clean exit')
    for k,v in read(O/'sources.json')['sources'].items():ensure(sha(ROOT/k)==v,k)
    plan=rows(O/'plan.csv')
    validate_plan(plan)
    c,v=read(F/'complete.json'),read(F/'verified40.json')
    ensure(c['exit']==0 and c['completed']==1500 and c['archives']==rec['final']['archives'],c)
    ensure(v['validated'] is True and v['completed']==v['nControls']==1500 and v['independent_new']==0
           and v['figures']==20 and v['bootstrap']>=2000 and set(v['archives'])==ZIPS,v)
    proof=read(F/'proof40.json');exits=read(F/'exits40.json')
    ensure(len(proof['verified'])==11 and all(proof['prior'][k]==snap[k] and exits['exits'][k] in (0,'persisted')
           for k in ('edge38','edge37','edge39')),'prior results changed')
    ensure(read(H/'managerExit.json')['exit']==read(B/'after38/exit.json')['exit']==read(D/'complete.json')['exit']==0,'prior exits')
    for job in ['early-512','final-0']+['table-'+str(l) for l in (512,64,128,256,1024)]:
        jobrec=read(F/'checkpoints'/(job+'.json'))
        ensure(jobrec['exit']==0 and read(F/'logs'/(jobrec['log']+'.json'))==jobrec,job)
    for p,raw,n in [(PLANS[0],next(H.glob('03_*')),5000),(PLANS[1],F/'production',1500)]:
        keys={x['id']+'_'+str(j) for x in rows(p) for j in range(10)}
        ensure(len(keys)==n and {a.name[:-8] for a in raw.glob('*.json.gz')}==keys,(p,'run ID mismatch'))
    for name in ZIPS:archive(F/name,v['archives'][name],c['archives'][name])
    ensure(snap==upstream(),'upstream changed during verification')
    return dict(time=stamp(),exit40=rec,verified40=v,prior=proof,controllers=snap,seal=sha(O/'seal41.json'))
