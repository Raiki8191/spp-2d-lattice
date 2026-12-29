from pathlib import Path
import os,sys,time,subprocess as sp,threading,concurrent.futures as cf,csv,json,zipfile,uuid,shutil,traceback,hashlib,random,msvcrt
os.chdir(Path(__file__).resolve().parents[2])
base=Path('output/edge25')
here=Path('scripts/edge25')
Q=[0,.01,.02,.03,.04,.045,.05,.0525,.055,.0575,.06,.065,.07,.08,.09,.1,.2,.5,1.]
L=[32,64,128,256]
local=threading.local()
workers=[]
def compile_java():
 files=[*Path('app/src/main/java/spp').glob('*.java'),Path('scripts/method1/MethodOne.java'),*[Path('scripts/dec17')/f for f in ['Trial.java','Check.java','ExactFinder.java']],*here.glob('*.java')]
 sp.run(['javac','-encoding','UTF-8','-d',base/'classes',*files],check=True)
def job(l,q,g,reps,sources=64,mode='all',offset=0):
 c=L.index(l)*len(Q)+Q.index(q)
 return (f'E{l}q{round(q*10000):05}_{g:03}',l,q,252500000000000+offset+c*100000+100*g,reps,sources,mode)
def execute(path,j):
 name,l,q,seed,reps,sources,mode=j
 temp=path/(name+uuid.uuid4().hex+'.part')
 if not hasattr(local,'p'):
    local.p=sp.Popen(['java','-Xmx768m','-XX:+UseSerialGC','-cp',base/'classes','spp.Edge'],stdin=sp.PIPE,stdout=sp.PIPE,text=True)
    workers.append(local.p)
 p=local.p
 begin=time.monotonic()
 print(name,l,q,seed,reps,sources,temp,mode,file=p.stdin,flush=True)
 a=p.stdout.readline().split()
 if not a or a[0]!=name:raise RuntimeError(j)
 validate(temp,j)
 final=path/(name+'.zip')
 temp.rename(final)
 return [name,l,q,reps,time.monotonic()-begin,*[int(x)/1e9 for x in a[1:6]],int(a[6]),final.stat().st_size]
def close():
 for p in workers:p.stdin.close();p.wait(timeout=20)
 workers.clear()
def validate(path,j):
 name,l,q,seed,reps,sources,mode=j
 with zipfile.ZipFile(path) as z:
    if z.testzip() or z.getinfo('curves').file_size!=8*(4097*5+513*3):raise ValueError(path)
    rows=list(csv.DictReader(z.read('stats.csv').decode().splitlines()))
    assert len(rows)==reps
    for i,r in enumerate(rows):
        assert r['run']==name+'_'+str(i) and int(r['graph_seed'])==seed
        assert [int(r[k+'_seed']) for k in ['pair','path','time','mass','order']]==list(range(seed+i*10+1,seed+i*10+6))
        assert int(r['removed'])==2*l*l and int(r['accepted'])+int(r['failures'])==int(r['t_end'])
        assert 0<float(r['Pp'])<float(r['Pm'])<=1 and float(r['Pm'])-float(r['Pp'])==float(r['J'])<=float(r['J_request'])
        assert 0<=float(r['rm'])<float(r['rp'])<=1 and float(r['rp'])*2*l*l==int(r['k'])
        assert int(r['last_success'])<int(r['tc'])<=int(r['t_end']) and 1<=int(r['position'])<=int(r['length'])
        assert all(0<=float(r[k])<=l*l for k in ['Sm','Sp'])
        assert int(r['ties'])>=1 and int(r['previous_t'])==int(r['tc'])-1
        assert 1<=int(r['success_index'])<=int(r['accepted'])<=2*l*l
        assert 0<=float(r['q_real'])<=1 and float(r['q_real'])*2*l*l==int(r['rewired'])
        assert int(r['rewired'])==int(rows[0]['rewired'])
        if q in (0,1):assert float(r['q_real'])==q
    h=list(csv.DictReader(z.read('mass.csv').decode().splitlines()))
    expected={r['run']:(int(r['k'])-1,int(float(r['Pm'])*l*l)) for r in rows[:reps if mode=='all' else 1]}
    if q or name.endswith('_000'):expected[name]=(0,None)
    assert set(expected)=={r['run'] for r in h}
    assert {(r['run'],int(r['sources'])) for r in h}=={(r['run'],min(int(r['G']),s)) for r in h for s in [sources//2,sources]}
    for r in h:
        k,g=expected[r['run']]
        assert int(r['k'])==k and (g is None or g==int(r['G']))
        assert int(r['shell_cumulative'].split()[-1].split(':')[1])==int(r['sources'])*int(r['G'])
    if name.endswith('_000'):assert z.getinfo('before.bin').file_size==20*l*l
def benchmark():
 compile_java()
 folder=base/('bench'+uuid.uuid4().hex[:6]);folder.mkdir()
 jobs=[job(l,q,0,2,offset=20000000) for l in reversed(L) for q in [0,.05,.06,.1,1.]]
 with (folder/'times.csv').open('w',newline='') as f:
    w=csv.writer(f);w.writerow('id L q reps seconds spp observe clock mass save peak_bytes bytes threads'.split())
    for threads in [6,1]:
        d=folder/str(threads);d.mkdir()
        start=time.monotonic()
        with cf.ThreadPoolExecutor(threads) as pool:
            for a in pool.map(lambda j:execute(d,j),jobs):w.writerow(a+[threads]);f.flush()
        close()
        print(folder,threads,time.monotonic()-start,flush=True)
 (base/'latest').write_text(folder.name)

def plan():
 rng=random.Random(251225)
 for g in range(100):
    batch=[job(l,q,g,10) for l in L for q in Q]
    rng.shuffle(batch)
    yield from batch
def signature():
 h=hashlib.sha256()
 for p in sorted([*here.glob('*.py'),*here.glob('*.java'),*(base/'classes').rglob('*.class'),*Path('app/src/main/java/spp').glob('*.java'),Path('scripts/method1/MethodOne.java'),Path('scripts/dec17/Trial.java'),Path('scripts/dec17/ExactFinder.java'),base/'conditions.csv']):
    h.update(p.read_bytes())
 return h.hexdigest()
def dry():
 base.mkdir(exist_ok=True,parents=True)
 jobs=list(plan())
 assert len(set(j[0] for j in jobs))==7600
 assert len({(j[3]+k)%2**48 for j in jobs for k in [0,99]+[10*i+b for i in range(10) for b in range(1,6)]})==7600*52
 with (base/'conditions.csv').open('w',newline='') as f:
    w=csv.writer(f);w.writerow('batch L q seed reps sources scope'.split());w.writerows(jobs)
 print('76 conditions, 76000 trials, distinct seed slots')
 with (base/'design.csv').open('w',newline='') as f:
    w=csv.writer(f);w.writerow('L N M0 C q graphs repeats total'.split())
    for l in L:
        for q in Q:w.writerow([l,l*l,2*l*l,l*l,q,100 if q else 1,10 if q else 1000,1000])
def scan(d,jobs,recover=False):
 done=set()
 for j in jobs:
    p=d/(j[0]+'.zip')
    if not p.exists():continue
    try:validate(p,j)
    except Exception:
        if not recover:raise
        p.rename(p.with_suffix('.bad'+uuid.uuid4().hex));continue
    done.add(j[0])
 return done
def writejson(p,data):
 tmp=p.with_suffix('.tmp')
 tmp.write_text(json.dumps(data,indent=1))
 for i in range(10):
    try:tmp.replace(p);return
    except PermissionError:time.sleep(.1)
 raise IOError(p)
def campaign(d,jobs,hours=22,smoke=False):
 d.mkdir(exist_ok=True)
 start=time.time()
 (d/'runner.pid').write_text(str(os.getpid()))
 (d/'errors.log').touch()
 done=scan(d,jobs,True)
 completed=len(done)
 counts={j[0][:-4]:0 for j in jobs}
 for j in jobs:
    if j[0] in done:counts[j[0][:-4]]+=j[4]
 pending=iter(j for j in jobs if j[0] not in done)
 def status(stage):
    elapsed=time.time()-start
    eta=elapsed*(len(jobs)-len(done))/(len(done)-completed) if len(done)>completed else None
    writejson(d/'progress.json',dict(stage=stage,pid=os.getpid(),started=start,updated=time.time(),elapsed=elapsed,eta_seconds=eta,completed=sum(counts.values()),conditions=counts))
 status('running')
 def stopped():
    return (d/'stop').exists() or time.time()-start>=hours*3600
 def work():
    with cf.ThreadPoolExecutor(6) as pool,(d/'progress.log').open('a') as log:
        active={}
        while True:
            while len(active)<6 and not stopped():
                j=next(pending,None)
                if j is None:break
                active[pool.submit(execute,d,j)]=j
            if not active:break
            ready,_=cf.wait(active,timeout=10,return_when=cf.FIRST_COMPLETED)
            if time.time()-start>hours*3600+3000:
                for p in workers:p.kill()
                raise TimeoutError('worker deadline')
            for f in ready:
                j=active.pop(f);metrics=f.result()
                done.add(j[0]);counts[j[0][:-4]]+=j[4]
                print(time.time(),*metrics,file=log,flush=True)
            status('draining' if stopped() else 'running')
 try:work()
 finally:close()
 if len(done)<len(jobs) or stopped():status('paused');return
 status('verifying')
 assert len(scan(d,jobs))==len(jobs)
 if not smoke:
    status('analyzing')
    analyze(d,min(3300,int(23*3600-(time.time()-start)-60)))
 status('complete')
def analyze(d,timeout=3300):
 out=base/('analysis-'+uuid.uuid4().hex[:8])
 sp.run([sys.executable,here/'analysis.py',d,out],check=True,timeout=timeout)
 (base/'analysis_path.txt').write_text(str(out))
def test():
 compile_java();dry()
 with (base/'validation.log').open('w') as f:
    for name in ['Check','Validate']:
        sp.run(['java','-cp',base/'classes','spp.'+name,base],stdout=f,check=True)
 b=base/(base/'latest').read_text()
 for p in (b/'6').glob('*.zip'):
    with zipfile.ZipFile(p) as a,zipfile.ZipFile(b/'1'/p.name) as c:
        assert all(a.read(k)==c.read(k) for k in a.namelist())
        import struct
        r=next(csv.DictReader(a.read('stats.csv').decode().splitlines()))
        l=int(p.name[1:].split('q')[0])
        adj=[[] for _ in range(l*l)]
        for u,v,shortcut,active in struct.iter_unpack('>ii??',a.read('before.bin')):
            if active:adj[u].append(v);adj[v].append(u)
        assert sum(map(len,adj))==2*(2*l*l-int(r['k'])+1)
        sizes=[];seen=set()
        for v in range(l*l):
            if v in seen:continue
            queue=[v];seen.add(v)
            for u in queue:
                for w in adj[u]:
                    if w not in seen:seen.add(w);queue.append(w)
            sizes.append(len(queue))
        assert max(sizes)==float(r['Pm'])*l*l
        sizes.remove(max(sizes))
        assert sum(x*x for x in sizes)/max(1,sum(sizes))==float(r['Sm'])
 d=base/('test'+uuid.uuid4().hex[:6]);d.mkdir()
 jobs=[job(32,q,0,2,offset=40000000) for q in [0,.05]]
 campaign(d,jobs,0,True)
 assert json.loads((d/'progress.json').read_text())['stage']=='paused'
 campaign(d,jobs,smoke=True)
 p=d/(jobs[0][0]+'.zip')
 original=zipfile.ZipFile(p).read('stats.csv')
 p.write_bytes(b'corrupt test fixture')
 campaign(d,jobs,smoke=True)
 assert zipfile.ZipFile(p).read('stats.csv')==original and len(list(d.glob('*.bad*')))==1
 sp.run([sys.executable,here/'analysis.py',b/'6',d/'analysis','test'],check=True)
 (base/'passed').write_text(signature())
 print('PASS',d)
def main(action):
 base.mkdir(exist_ok=True,parents=True)
 if sys.flags.optimize:raise RuntimeError('Use Python without -O')
 d=base/'production'
 if action=='Status':print((d/'progress.json').read_text());return
 if action=='Stop':(d/'stop').touch();return
 lock=(base/'lock').open('a+b')
 msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
 if action=='Benchmark':benchmark();return
 if action=='DryRun':dry();return
 if action=='Test':test();return
 assert sys.flags.optimize==0 and signature()==(base/'passed').read_text()
 jobs=list(plan())
 if action in ['Verify','Analyze']:
    assert len(scan(d,jobs))==len(jobs)
    if action=='Analyze':analyze(d)
    else:print('76000 verified')
    return
 if action not in ['Start','Resume']:raise ValueError(action)
 assert shutil.disk_usage(base).free>6e9
 if action=='Start':
    d.mkdir();(d/'fingerprint').write_text(signature())
 else:
    assert (d/'fingerprint').read_text()==signature()
    if (d/'stop').exists():(d/'stop').rename(d/('stop-'+uuid.uuid4().hex))
 try:campaign(d,jobs)
 except BaseException:
    with (d/'errors.log').open('a') as f:traceback.print_exc(file=f)
    if (d/'progress.json').exists():writejson(d/'progress.json',dict(json.loads((d/'progress.json').read_text()),stage='error'))
    raise
if __name__=='__main__':main(sys.argv[1])

