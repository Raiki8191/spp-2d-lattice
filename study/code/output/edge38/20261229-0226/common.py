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
V=Path('output/edge36/20261228-200448')
cp=';'.join(map(str,[O/'classes',V/'classes',D/'classes',E/'classes']))
java=['java','-Xmx640m','-Xms32m','-XX:+UseSerialGC','-XX:ActiveProcessorCount=1','-cp',cp]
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
sizes=[64,128,256,512]
qs=[0,100,500,600,700,1000,10000]
fields='graph_seed pair_seed path_seed k ties J J_request Pm Pp Sm Sp position length'.split()
def check(data,i,l,s):
 assert len(data)==10
 n=l*l
 for j,x in enumerate(data):
  assert x['run']==i+'_'+str(j) and int(x['graph_seed'])==s
  assert [int(x[k+'_seed']) for k in ['pair','path','time','mass','order']]==list(range(s+j*10+1,s+j*10+6))
  assert 0<=float(x['Pp'])<float(x['Pm'])<=1 and float(x['Pm'])-float(x['Pp'])==float(x['J'])<=float(x['J_request'])<=1
  assert int(x['ties'])>=1 and 1<=int(x['position'])<=int(x['length']) and 1<=int(x['k'])<=2*n
  assert all(0<=float(x[t])<=n for t in ['Sm','Sp'])
  assert int(x['removed'])==2*n and float(x['rp'])==int(x['k'])/(2*n) and float(x['rm'])==(int(x['k'])-1)/(2*n)
def record(x,i,l,q):
 return dict(L=l,q=q,N=l*l,C=l*l,graph=i,run=x['run'],**{k:x[k] for k in fields+['rm','rp','time_seed','mass_seed','order_seed']})
F={i:next(O.glob(f'{i:02}_*')) for i in range(1,12)}
Lset=[512,64,128,256,1024]
main=[0,100,200,300,400,500,600,700,1000,10000]
extra=[450,525,550,575,650]
R=Path('output/edge37/20261228-2334')
java[1]='-Xmx1200m'
def get(p):
 with zipfile.ZipFile(p) as z:
  def tab(k):return list(csv.DictReader(io.StringIO(z.read(k+'.csv').decode())))
  return tab('stats'),{x['run']:x for x in tab('mass') if x['sources']==str(min(64,int(x['G']))) and int(x.get('cap',64))==64}
