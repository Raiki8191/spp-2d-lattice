"""Fixed nonproduction workload, using the archived benchmark topologies."""
import concurrent.futures as cf,ctypes as c,csv,zipfile,time,sys,subprocess as sp,threading
from launch import BASE,require,sha
base=BASE/sys.argv[1]
base.mkdir()
active=set()
lock=threading.Lock()
kernel=c.windll.kernel32
def cpu():
    a,b,d=c.c_ulonglong(),c.c_ulonglong(),c.c_ulonglong()
    require(kernel.GetSystemTimes(c.byref(a),c.byref(b),c.byref(d)),"cpu")
    return a.value,b.value+d.value
def memory():
    total=0
    with lock:
        for p in active:
            buf=(c.c_size_t*10)()
            if c.windll.psapi.GetProcessMemoryInfo(c.c_void_p(int(p._handle)),buf,c.sizeof(buf)):
                total+=buf[2]
    return total/2**20
def one(job):
    i,q,rep=job
    graph=BASE/"bench2"/str(q)/"graph/graph.bin"
    dest=folder/str(i);dest.mkdir()
    seed=(20270001000039992 if q==1 else 830000000000+10*q)+1+2*rep
    start=time.perf_counter()
    with sp.Popen(["java","-Xmx1g","-XX:ActiveProcessorCount=2","-cp",BASE/"v2classes","spp.Trial","512",dest,str(seed),graph,"64","false","true"]) as p:
        with lock:active.add(p)
        try:require(p.wait()==0,job)
        finally:
            with lock:active.remove(p)
    with zipfile.ZipFile(dest/"data.zip","x",zipfile.ZIP_DEFLATED) as z:
        for k in ("stats.csv","hist.bin","curve.bin","P.bin"):z.write(dest/k,k)
    with zipfile.ZipFile(dest/"data.zip") as z:require(z.testzip() is None,job)
    elapsed=time.perf_counter()-start
    a=next(csv.DictReader((dest/"stats.csv").open()))
    return dict(i=i,q=q,rep=rep,seed=seed,wall=elapsed,storage=(dest/"data.zip").stat().st_size,**a)
qs=[100,50,1,20,15,2,3,4,5,6,7,8,9,10,100,50,1,20,2,5,6,7,8,10]
jobs=[(i,q,qs[:i].count(q)) for i,q in enumerate(qs)]
for workers in (3,4,5,6,8):
    folder=base/str(workers);folder.mkdir()
    idle,ticks=cpu();start=time.perf_counter();peak=0
    with cf.ThreadPoolExecutor(workers) as pool:
        tasks=[pool.submit(one,j) for j in jobs]
        while not all(f.done() for f in tasks):
            peak=max(peak,memory());time.sleep(.15)
        records=[f.result() for f in tasks]
    elapsed=time.perf_counter()-start
    a,b=cpu()
    keys=list(dict.fromkeys(k for rec in records for k in rec))
    with (folder/"results.csv").open("x",newline="") as f:
        w=csv.DictWriter(f,keys);w.writeheader();w.writerows(records)
    row=[workers,elapsed,len(jobs)*3600/elapsed,100*(1-(a-idle)/(b-ticks)),peak,sum(r['wall'] for r in records)/workers/elapsed]
    with (base/"speed.csv").open("a",newline="") as f:csv.writer(f).writerow(row)
    print(row,flush=True)
