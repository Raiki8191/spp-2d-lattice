"""Manage the 7100 subset under the 10000 campaign's exclusive lock."""
from subset import *
import argparse,concurrent.futures as cf,threading,uuid,shutil
from datetime import datetime

def analyze(main):
 from summarize import summarize
 from analysis import combined,pd
 out=summarize(P,main,output_root=D)
 r=pd.read_csv(out/'runs.csv',float_precision='round_trip')
 ref=pd.DataFrame(main);ref.q=ref.q.astype(float)
 def sortedrows(v):return v[ref.columns].sort_values('run_id').reset_index(drop=True)
 pd.testing.assert_frame_equal(sortedrows(r),sortedrows(ref),check_exact=True)
 require(r.groupby(['q','L']).graph_id.nunique().eq(100).all(),'graph count')
 (out/'source.sha256').write_text(a.sha(D/'plan7100.csv')+'  plan7100.csv\n')
 combined(out,P)

class Manager:
 def __init__(self,base,d,rows,main,workers):
  self.base=base;self.d=d;self.rows=rows;self.main=main;self.workers=workers
  self.ids={x['run_id'] for x in main}
  self.done=set();self.extra=set();self.stop=d/'STOP';self.active={}
  self.log=d/'progress.log'
  self.cost={}
  with (d/'cost.csv').open() as f:
   for t in csv.DictReader(f):
    self.cost[float(t['q']),int(t['L'])]=float(t['job_sec']),float(t['init_sec'])
 def emit(self,state,**kw):
  record=dict(updated=datetime.now().isoformat(timespec='seconds'),state=state,completed=len(self.done),total=len(self.main),
              original_completed=len(self.done)+len(self.extra),original_total=len(self.rows),reserve_saved=len(self.extra),
              active=[x['run_id'] for x in self.active.values()],**kw)
  msg=json.dumps(record)
  def save():
   with self.log.open('a') as f:f.write(msg+'\n')
  a.save_io(self.d,{},'progress',save)
  if state not in ('running','verifying') or (state=='running' and len(self.done)%20==0) or (state=='verifying' and kw['checked']%500==0):print(msg,flush=True)
 def scan(self,repair=False):
  paths={a.result(self.base,x):x for x in self.rows}
  found=a.save_io(self.base,{},'list',lambda:set((self.base/'runs').glob('*/*.zip')))
  require(not found.difference(paths),'unknown archive outside original plan')
  self.done.clear();self.extra.clear()
  missing=[];hashes={};clock=time.monotonic()
  for i,(p,x) in enumerate(paths.items()):
   if i%50==0:self.emit('verifying',checked=i,scan_total=len(paths),eta_hours=round((len(paths)-i)*(time.monotonic()-clock)/i/3600,3) if i else None)
   g=x['graph_id'];rid=x['run_id']
   if g not in hashes:
    hashes[g]=a.graph(self.base,x,False)[1] if a.save_io(self.base,x,'initial',(p.parent/'initial').exists) else None
   if p not in found:
    if rid in self.ids:missing.append(x)
    continue
   require(hashes[g] is not None,'missing initial')
   def check():
    with zipfile.ZipFile(p) as z:a.validate(z,x,hashes[g])
   try:a.save_io(self.base,x,'verify',check)
   except (zipfile.BadZipFile,ValueError,KeyError,a.struct.error,EOFError,a.zlib.error):
    if not repair or rid not in self.ids:raise
    bad=p.with_suffix('.'+uuid.uuid4().hex+'.bad')
    a.save_io(self.base,x,'quarantine',lambda:p.rename(bad))
    missing.append(x);continue
   (self.done if rid in self.ids else self.extra).add(rid)
  self.emit('verifying',checked=len(paths),scan_total=len(paths),eta_hours=0)
  require(len(self.done)+len(missing)==len(self.main),'count')
  return missing
 def weights(self,todo):
  costs={};graphs=set()
  for x in todo:
   job,init=self.cost[float(x['q']),x['L']]
   g=x['graph_id']
   if g not in graphs and not (a.folder(self.base,x)/'initial').exists():job+=init
   graphs.add(g);costs[x['run_id']]=job
  return costs
 def run(self,todo):
  locks={x['graph_id']:threading.Lock() for x in todo}
  weights=self.weights(todo);left=sum(weights.values())
  jobs=iter(todo);failure=None
  def report():self.emit('running',eta_hours=round(max(left,0)/self.workers/3600,3),stopping=self.stop.exists() or failure is not None)
  with cf.ThreadPoolExecutor(self.workers) as pool:
   report()
   while True:
    while failure is None and len(self.active)<self.workers and not self.stop.exists():
     x=next(jobs,None)
     if x is None:break
     require(shutil.disk_usage(self.base).free>2**30,'disk space')
     self.active[pool.submit(a.execute,self.base,x,locks)]=x
    if not self.active:break
    for f in cf.wait(self.active,timeout=30,return_when=cf.FIRST_COMPLETED).done:
     x=self.active.pop(f);rid=x['run_id']
     if f.exception() is None:
      self.done.add(rid);left-=weights[rid]
      failure=failure or f.result()
     else:failure=failure or f.exception()
    report()
  if failure is not None:raise failure
  if self.done==self.ids:
   require(not self.scan(),'unfinished')
   self.emit('verified',eta_hours=0)
  else:self.emit('paused',eta_hours=round(left/self.workers/3600,3))
 def handle(self,action):
  try:
   todo=self.scan(action=='Retry')
   eta=sum(self.weights(todo).values())/self.workers/3600
   if action in ('DryRun','Resume','Retry') and todo:a.space(self.base,self.main,todo)
   print('main pending',len(todo),'full history','workers',self.workers,'eta hours',round(eta,3),flush=True)
   if action in ('Resume','Retry') and todo:self.run(todo)
   else:
    self.emit('paused' if todo else 'verified',eta_hours=round(eta,3))
    if action=='Analyze' and not todo:analyze(self.main)
  except BaseException as e:
   self.emit('failed',error=str(e));raise
  if action in ('Analyze','Verify'):require(not todo,'unfinished')
def cli():
 parser=argparse.ArgumentParser()
 parser.add_argument('action',choices=['Status','Stop','DryRun','Resume','Retry','Verify','Analyze'])
 parser.add_argument('-Workers',type=int,default=6,choices=range(1,7))
 args=parser.parse_args();action=args.action
 stop=D/'STOP'
 if action=='Status':
  log=D/'progress.log'
  if log.exists():
   with log.open('rb') as f:
    f.seek(max(0,log.stat().st_size-8192));print(f.readlines()[-1].decode())
  print('reduced STOP',stop.exists());return
 if action=='Stop':
  a.save_io(D,{},'stop',stop.touch);print('Reduced stop requested');return
 with lock():
  rows,main=plans()
  if action in ('Resume','Retry'):
   if stop.exists():a.save_io(D,{},'archive stop',lambda:stop.rename(D/('stop-'+uuid.uuid4().hex)))
   # Same source fingerprint, compiler and classes as the original Resume.
   require(a.prepare(P,False)==rows,'original plan')
  Manager(P,D,rows,main,args.Workers).handle(action)
if __name__=='__main__':cli()
