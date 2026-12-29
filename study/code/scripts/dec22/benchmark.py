from design import *
import ctypes as c, threading,time,zipfile,csv,subprocess as sp,concurrent.futures as cf,sys
B=BASE/sys.argv[1];B.mkdir(parents=True)
files=[*Path('app/src/main/java/spp').glob('*.java'),Path('scripts/method1/MethodOne.java'),*[Path('scripts/dec17')/f for f in ['ExactFinder.java','Trial.java','Check.java']]]
sp.run(['javac','-encoding','UTF-8','-d',B/'classes',*files],check=True)
lock=threading.Lock()
def mem():
 b=(c.c_ulonglong*8)();b[0]=64
 assert c.windll.kernel32.GlobalMemoryStatusEx(c.byref(b))
 return b[2]/2**30
print('available',mem(),flush=True)
workers=6 if mem()>10 else max(1,int((mem()-3)/2.7))
if sys.argv[1]=="bench6":CONDITIONS=CONDITIONS+[("0.07",1024)]
def invoke(l,d,*args):
 t=time.perf_counter();peak=0
 with sp.Popen(['java',HEAP,'-XX:ActiveProcessorCount=2','-cp',B/'classes','spp.Trial',str(l),d,*map(str,args)]) as p:
  while p.poll() is None:
   buf=(c.c_size_t*10)()
   if c.windll.psapi.GetProcessMemoryInfo(c.c_void_p(int(p._handle)),buf,c.sizeof(buf)):peak=max(peak,buf[2])
   time.sleep(.06)
  assert p.returncode==0
 return time.perf_counter()-t,peak/2**20
def job(i):
 q,l=CONDITIONS[i];d=B/str(i);d.mkdir();g=d/'initial';g.mkdir();seed=PREFIX+9000000+i*100+(100000 if sys.argv[1]=='bench6' else 0)
 init,ram=invoke(l,g,seed,q)
 wall,rss=invoke(l,d,seed+1,g/'graph.bin',64,True,True)
 row=next(csv.DictReader((d/'stats.csv').open()))
 v=[i,q,l,workers,seed,init,wall,ram,rss]
 if sys.argv[1]=='bench6':
  sub=d/'compact';sub.mkdir()
  noTrace,_=invoke(l,sub,seed+1,g/'graph.bin',64,False,True)
  for fn in ['curve.bin','P.bin','hist.bin']:assert (sub/fn).read_bytes()==(d/fn).read_bytes()
  (d/'compact_seconds.txt').write_text(str(noTrace))
 for full in [False,True]:
  t=time.perf_counter();p=d/(str(full)+'.zip')
  with zipfile.ZipFile(p,'x',zipfile.ZIP_DEFLATED) as z:
   for name in ['P.bin','hist.bin','curve.bin','stats.csv']+(['paths.bin'] if full else []):z.write(d/name,name)
  with zipfile.ZipFile(p) as z:assert z.testzip()==None
  v.extend([p.stat().st_size,time.perf_counter()-t])
 v.extend([row.get(k) for k in cols[13:]])
 with lock:
  with (B/'times.csv').open('a',newline='') as f:csv.writer(f).writerow(v)
  print(v,flush=True)
cols='index q L workers seed init wall initMiB trialMiB compact compact_s full full_s spp bfs_before_64 paired_seconds control elapsed_time'.split()
with (B/'times.csv').open('x',newline='') as f:csv.writer(f).writerow(cols)
with cf.ThreadPoolExecutor(workers) as pool:
 for size in [128,1024]:
  start=time.perf_counter();jobs=[pool.submit(job,i) for i,(_,l) in enumerate(CONDITIONS) if l==size];free=mem()
  while not all(f.done() for f in jobs):free=min(free,mem());time.sleep(.15)
  for f in jobs:f.result()
  print('batch',size,time.perf_counter()-start,'lowest available GiB',free,flush=True)

