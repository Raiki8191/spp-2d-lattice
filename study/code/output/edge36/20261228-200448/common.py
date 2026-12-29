from pathlib import Path
import csv,gzip,io,json,zipfile,hashlib,os,sys,ctypes,time,datetime as dt,collections,subprocess as sp,shutil,math,traceback,msvcrt
assert sys.flags.optimize==0
O=Path(__file__).resolve().parent
os.chdir(O.parents[2])
for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):os.environ[k]='1'
K=ctypes.windll.kernel32
assert K.SetPriorityClass(ctypes.c_void_p(-1),64)
D=Path('output/edge27-volume/20261227-010649')
Q=Path('output/edge29-fractal-q/20261228-135948')
A=Path('output/edge31-audit/20261228-163154');B=Path('output/edge32-scaling/20261228-165418')
P=Path('output/edge35-precision/20261228-192023')
X=Path('output/edgeplus');E=Path('output/edge25')
dirs={'W':D/'production','E':E/'production','X':X/'production','Y':Q/'raw','Z':O/'raw'}
cp=';'.join(map(str,[O/'classes',D/'classes',E/'classes']))
java=['java','-Xmx1080m','-Xms32m','-XX:+UseSerialGC','-XX:ActiveProcessorCount=1','-cp',cp]
def stamp(t=None):return dt.datetime.fromtimestamp(t or time.time()).astimezone().isoformat(timespec='seconds')
def mem():
 v=(ctypes.c_ulonglong*8)();v[0]=64;assert K.GlobalMemoryStatusEx(ctypes.byref(v))
 return dict(freeMB=v[2]>>20,commitMB=v[4]>>20,diskGB=shutil.disk_usage('.').free>>30)
def light():
 while mem()['commitMB']<2000 or mem()['freeMB']<4096:time.sleep(20)
def atomic(p,data):
 t=p.with_suffix('.tmp');t.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf8')
 for _ in range(20):
  try:os.replace(t,p);return
  except PermissionError:time.sleep(.2)
 raise PermissionError(p)
def js(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def sha(p):
 with open(p,'rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def rows(p):
 with (gzip.open if p.suffix=='.gz' else open)(p,'rt',encoding='utf-8-sig') as f:yield from csv.DictReader(f)
def save(p,x):
 with p.open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.DictWriter(f,x[0]);w.writeheader();w.writerows(x)
def lock(name):
 f=(O/name).open('a+b');msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1);return f
def plan():
 return [dict(id=f'Z36L1024q{u:05}_{j:03}',L=1024,q=u/10000,seed=280360000000000+idx*100000+j*100,n=10) for idx,(u,n) in enumerate([(700,30),(600,20),(500,20)]) for j in range(n)]
def check(p,i,l,seed,new=False):
 import numpy as np
 with zipfile.ZipFile(p) as z:
  if new:assert z.testzip() is None
  s,h=[list(csv.DictReader(io.StringIO(z.read(f+'.csv').decode()))) for f in ['stats','mass']]
 assert len(s)==10
 n=l*l
 for j,x in enumerate(s):
  assert x['run']==i+'_'+str(j) and int(x['graph_seed'])==seed and int(x['removed'])==2*n
  assert [int(x[k+'_seed']) for k in ['pair','path','time','mass','order']]==list(range(seed+j*10+1,seed+j*10+6))
  assert 0<=float(x['Pp'])<float(x['Pm'])<=1 and float(x['Pm'])-float(x['Pp'])==float(x['J'])<=float(x['J_request'])
  assert int(x['ties'])>=1 and 1<=int(x['position'])<=int(x['length']) and 1<=int(x['k'])<=2*n
  assert all(0<=float(x[t])<=n for t in ['Sm','Sp'])
  assert int(x['t_end'])==int(x['accepted'])+int(x['failures'])
  if new:assert int(x['edge_id']) in range(n*2) and x['order_hash'] and x['graph_hash']==s[0]['graph_hash']
 expected={x['run']:(int(x['k'])-1,float(x['Pm'])*n) for x in s}
 expected[i]=(0,None);seen=set();caps=set()
 for r in h:
  k,g=expected[r['run']];M=int(r['G']);K=int(r['sources']);cap=int(r.get('cap',K))
  assert int(r['k'])==k and (g is None or M==g) and K==min(cap,M)
  assert (r['run'],cap) not in seen;seen.add((r['run'],cap));caps.add(cap)
  if cap==64 or new:
   a,v=np.fromstring(r['shell_cumulative'].replace(':',' '),sep=' ',dtype=np.int64).reshape(-1,2).T
   assert len(a)==int(r['maxdist'])+1 and a[0]==K and np.array_equal(a.cumsum(),v) and v[-1]==M*K
   assert abs(a@np.arange(len(a))/(K*(M-1))-float(r['ell']))<1e-8
 assert 64 in caps and seen=={(r,c) for r in expected for c in caps}
 if new:assert caps=={64}
 return s,caps
