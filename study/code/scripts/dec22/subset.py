"""Select only by original condition and repetition slot. No simulation."""
import launch as a
import csv,msvcrt,contextlib,io,json,zipfile,time
from collections import Counter
from pathlib import Path
from launch import require
P=a.BASE/'production'
D=a.BASE/'reduced7100'
SHA='f6bc3181180a6452b37a5d7842cadf298f2d1f92ccbe4b120ff346f6ba653a8e'
def reps(x):
 return 10 if x['L']==128 else {'0.07':6,'0.08':4,'0.09':4,'0.10':4,'1.00':3}[x['q']]
def selected(x):return x['run_id']%10<reps(x)
@contextlib.contextmanager
def lock():
 with (P/'lock').open('r+b') as f:
  msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
  yield
def write(p,rows,fields=None):
 with p.open('x',newline='',encoding='utf8') as f:
  w=csv.DictWriter(f,fieldnames=fields or list(rows[0]));w.writeheader();w.writerows(rows)
def original():
 p=P/'plan.csv'
 require(a.sha(p)==SHA and (P/'history.txt').read_text().strip()=='Full','original plan/history')
 a.MODE='Full'
 files=sorted(Path("app/src/main/java/spp").glob("*.java"))+[Path("scripts/method1/MethodOne.java"),a.SCI/"ExactFinder.java",a.SCI/"Trial.java"]
 sig=a.hashlib.sha256(''.join(map(a.sha,[p,a.HERE/'launch.py',a.HERE/'design.py',*files])).encode()).hexdigest()
 require((P/'fingerprint.txt').read_text()==sig,'source mismatch')
 rows=list(a.plan())
 checkcsv(p,rows)
 return rows
def checkcsv(path,rows):
 with path.open(newline='') as f:
  reader=csv.DictReader(f)
  require(reader.fieldnames==a.FIELDS and list(reader)==[{k:str(v) for k,v in r.items()} for r in rows],path)
def plans(create=False):
 rows=original()
 main=[x for x in rows if selected(x)]
 spare=[x for x in rows if not selected(x)]
 counts=Counter(x['graph_id'] for x in main)
 require(len(main)==7100 and len(spare)==2900 and len(counts)==1000 and all(counts[x['graph_id']]==reps(x) for x in rows),'design')
 if create:
  D.mkdir()
  (D/'original.sha256').write_text(SHA+'  ../production/plan.csv\n')
 for name,t in [('plan7100',main),('reserve2900',spare)]:
  path=D/(name+'.csv')
  if create:
   write(path,t)
   (D/(name+'.sha256')).write_text(a.sha(path)+'  '+path.name+'\n')
  checkcsv(path,t)
  require(a.sha(path)==(D/(name+'.sha256')).read_text().split()[0],name)
 return rows,main
def snapshot():
 status=json.loads((P/'progress.log').read_text().splitlines()[-1])
 require(status['state']=='paused' and not status['active'],'must pause')
 rows=original()
 # Validate before defining subset files
 pending=a.scan(P,rows)
 known={x['run_id'] for x in pending}
 require(len(rows)-len(pending)==status['completed'],'count')
 rows,main=plans(True)
 done=[];graphs={};miss=[]
 for x in rows:
  g=x['graph_id'];p=a.result(P,x);d=p.parent/'initial'
  if g not in graphs:
   graphs[g]=dict(q=x['q'],L=x['L'],graph_id=g,initial=int(d.exists()),target=reps(x),saved=0,reuse=0,extra=0,remaining=reps(x))
  if x['run_id'] in known:
   miss.append(dict(x,scope='main' if selected(x) else 'reserve'));continue
  with zipfile.ZipFile(p) as z:
   r,=csv.DictReader(io.StringIO(z.read('stats.csv').decode()))
  rec=graphs[g];rec['saved']+=1;rec['reuse']+=int(selected(x));rec['extra']+=int(not selected(x));rec['remaining']-=int(selected(x))
  init=(d/'manifest.json').stat().st_mtime-(d/'java.log').stat().st_ctime
  done.append(dict(x,main=int(selected(x)),elapsed=float(r['elapsed_time']),init=init,zip_s=p.stat().st_mtime-p.stat().st_ctime,zip_bytes=p.stat().st_size,initial_bytes=sum(f.stat().st_size for f in d.iterdir()),sha=a.sha(p),manifest=a.sha(d/'manifest.json'),F0=r['V0_fraction'],ell=r['ell_before_64'],P=r['P_before'],S=r['S_before']))
 write(D/'saved.csv',done);write(D/'graphs.csv',list(graphs.values()));write(D/'unrun.csv',miss)
 temp=[dict(path=str(f.relative_to(P)),size=f.stat().st_size,sha=a.sha(f)) for f in P.glob('runs/*/*/*') if f.parent.name!='initial' and f.is_file()]
 write(D/'interrupted.csv',temp,['path','size','sha'])
 (D/'stopped.json').write_text(json.dumps(status))
 print('verified',len(done),'temp',len(temp),'main sha256',a.sha(D/'plan7100.csv'))
if __name__=='__main__':
 with lock():snapshot()
