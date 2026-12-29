from gate import *
import concurrent.futures as cf,threading
raw=O/'raw'
def report(stage,**kw):
 x=dict(time=stamp(),pid=os.getpid(),stage=stage,**mem(),**kw)
 atomic(O/'status.json',x)
 with (O/'events.jsonl').open('a',encoding='utf8') as f:print(json.dumps(x),file=f)
def prerequisites():
 K.OpenProcess.restype=ctypes.c_void_p
 p=V/'exit-error.txt'
 done=O/'exit36.json'
 if not done.exists():
  h=ctypes.c_void_p(K.OpenProcess(0x101000,0,26004))
  assert h,'edge36 exit not witnessed'
  try:
   while K.WaitForSingleObject(h,0)==258:
    v=js(V/'status.json');a=js(A/'progress.json');b=js(B/'status.json')
    assert v['pid']==26004 and v['stage'] not in ['blocked','paused'] and not p.exists(),v
    assert not a['errors'] and b['step'] not in ('failed','edge31_hold')
    check_exits(js(V/'exits.json')['processes'])
    report('waiting',edge31=a['done'],edge32=b['step'],edge36=v['stage'],edge36done=v.get('completed'),edge36eta=v.get('eta'),completed=0,remaining=71930,cpu=current_cpu())
    if K.WaitForSingleObject(h,30000)==0:break
   code=ctypes.c_ulong();assert K.GetExitCodeProcess(h,ctypes.byref(code))
   atomic(done,dict(pid=26004,exit=code.value,time=stamp()))
  finally:K.CloseHandle(h)
 assert js(done)['exit']==0
 assert js(V/'status.json')['stage']=='complete' and js(V/'complete.json')['total']==56770
 assert len(js(V/'production.json'))==70 and js(V/'complete.json')['added']==700
 assert (V/'final/REPORT.md').stat().st_size
 for n in ['Results.zip','Figures22.zip']:crc(V/'final'/n)
 with zipfile.ZipFile(V/'final/Figures22.zip') as z:assert len(z.namelist())==22
 assert not (V/'run.err').read_text(errors='ignore').strip() or 'Traceback' not in (V/'run.err').read_text(errors='ignore')
 guard()
def launch():
 return sp.Popen(java+['spp.Worker37'],stdin=sp.PIPE,stdout=sp.PIPE,text=True,creationflags=sp.CREATE_NO_WINDOW|sp.BELOW_NORMAL_PRIORITY_CLASS)
def send(p,x,j):
 p.stdin.write('{L} {q} {seed} '.format(**x)+str(j)+'\n');p.stdin.flush()
 sig=p.stdout.readline().strip();assert sig
 return sig
def close(p):
 p.stdin.close();assert p.wait(timeout=90)==0
def readone(p,x,j):
 l=int(x['L']);s=int(x['seed']);i=x['id']
 vals=p.stdout.readline().split();assert len(vals)==11
 y=dict(zip(fields[3:]+['edge_id'],vals));k=int(y['k'])
 y.update(run=i+'_'+str(j),graph_seed=s,removed=2*l*l,rm=(k-1)/(2*l*l),rp=k/(2*l*l))
 for h,name in enumerate(['pair','path','time','mass','order']):y[name+'_seed']=s+j*10+h+1
 assert 0<=int(y['edge_id'])<2*l*l
 return y
def ready(n,c,m):
 return m['freeMB']>4096+180*n and m['commitMB']>2400+300*n and m['diskGB']>8 and c<88
def room():
 while not ready(0,current_cpu(),mem()):
  report('resource wait');time.sleep(25)
def graphs(plan):
 path=O/'fingerprints.json'
 old=list(rows(O/'reuse.csv'))
 for x in old:assert sha(Path(x['path']))==x['sha']
 cache=js(path) if path.exists() else {}
 p=launch()
 try:
  for k,x in enumerate(old+plan):
   if not float(x['q']):continue
   if x['id'] not in cache:cache[x['id']]=send(p,x,10)
   if k%200==0:
    atomic(path,cache);report('graph checks',checked=k,total=len(old)+len(plan));room()
 finally:close(p)
 assert len(set(cache.values()))==len(cache)
 atomic(path,cache);return cache
def digest(d):return hashlib.sha256(json.dumps(d,sort_keys=True).encode()).hexdigest()
def checkpoint(x):
 path=raw/(x['id']+'.json')
 if not path.exists():return []
 z=js(path);assert digest(z['data'])==z['digest']
 if len(z['data'])==10:check(z['data'],x['id'],int(x['L']),int(x['seed']))
 return z['data']
workers=[];local=threading.local()
def work(x,signatures):
 if not hasattr(local,'p'):local.p=launch();workers.append(local.p)
 p=local.p;i=x['id'];data=checkpoint(x);start=time.time()
 sig=send(p,x,len(data))
 if float(x['q']):assert sig==signatures[i]
 for j in range(len(data),10):
  data.append(readone(p,x,j))
  atomic(raw/(i+'.json'),dict(data=data,digest=digest(data),graph=sig))
 check(data,i,int(x['L']),int(x['seed']))
 return time.time()-start
def production(plan,signatures):
 raw.mkdir(exist_ok=True)
 todo=collections.deque(x for x in plan if len(checkpoint(x))<10)
 expected={x['L']:float(x['seconds']) for x in rows(O/'timing.csv')}
 rates=collections.defaultdict(list);active={};start=stamp();last=0
 try:
  with cf.ThreadPoolExecutor(6) as pool:
   while active or todo:
    for f in list(active):
     if f.done():rates[active.pop(f)['L']].append(f.result())
    if time.time()-last>=12:
     cpu=current_cpu();m=mem();last=time.time()
     left=collections.Counter(x['L'] for x in list(todo)+list(active.values()))
     remaining=sum(left.values())*10
     secs=sum(n*(sum(rates[l][-80:])/len(rates[l][-80:]) if rates[l] else expected[l]) for l,n in left.items())
     report('production',start=start,cpu=cpu,active=[x['id'] for x in active.values()],completed=71930-remaining,remaining=remaining,percent=round(100*(1-remaining/71930),3),eta=stamp(time.time()+secs/(max(1,len(active)) if active else 6)),blocksBySize=left,secondsPerBlock={l:sum(t[-80:])/len(t[-80:]) for l,t in rates.items() if t})
    while todo and len(active)<6 and ready(len(active),cpu,mem()) and not (O/'stop').exists():
     x=todo.popleft();active[pool.submit(work,x,signatures)]=x
    if active:cf.wait(active,timeout=4,return_when=cf.FIRST_COMPLETED)
    elif (O/'stop').exists():report('paused');return False
    elif todo:time.sleep(10)
 finally:
  for p in workers:close(p)
 added=[]
 for x in plan:
  data=checkpoint(x);assert len(data)==10
  for y in data:added.append(dict(record(y,x['id'],int(x['L']),float(x['q'])),edge_id=y['edge_id']))
 assert len(added)==71930
 save(O/'added.csv',added)
 old=list(rows(O/'existing.csv'))
 for y in old:y['edge_id']=''
 allrows=old+added
 for k in ['pair_seed','path_seed','run']:assert len(set(str(y[k]) for y in allrows))==119000
 counts=collections.Counter((float(y['q']),int(y['L'])) for y in allrows)
 actual=list(rows(O/'counts.csv'))
 for x in actual:
  x['actual']=counts[float(x['q']),int(x['L'])];assert x['actual']==int(x['target'])
 save(O/'actual.csv',actual);save(O/'all.csv',allrows)
 return True
def analyses():
 todo=[u for u in qs if not (O/f'boot{u}/done.json').exists()]
 active={};now=time.time()
 while todo or active:
  for u,p in list(active.items()):
   if p.poll()!=None:
    assert p.returncode==0,u
    del active[u]
  cpu=current_cpu()
  if todo and len(active)<3 and ready(len(active),cpu,mem()) and mem()['commitMB']>3800:
   u=todo.pop(0);active[u]=sp.Popen([sys.executable,'-B',O/'statistics37.py',str(u)],creationflags=sp.CREATE_NO_WINDOW|sp.BELOW_NORMAL_PRIORITY_CLASS)
  n=sum(len(list((O/f'boot{u}').glob('[0-9]*.npz'))) for u in qs)
  report('analysis',completed=71930,remaining=0,cpu=cpu,active=list(active),chunks=n,total=707,eta=stamp(time.time()+max(0,707-n)*(time.time()-now)/max(1,n)+90))
  if active or todo:time.sleep(8)
 room();report('frozen and validation preparation',completed=71930,remaining=0)
 sp.run([sys.executable,'-B',O/'finish.py'],check=True)
 for n in ['DataCollapse_OLS.zip','Results.zip']:crc(O/'final'/n)
 report('complete',completed=71930,remaining=0,total=119000,percent=100)
if __name__=='__main__':
 guardlock=lock('manager.lock')
 try:
  if (O/'final/Results.zip').exists() and js(O/'status.json')['stage']=='complete':sys.exit()
  prerequisites()
  for path,h in js(O/'seal.json').items():assert sha(Path(path))==h,path
  room();plan=list(rows(O/'plan.csv'));assert len(plan)==7193
  signatures=graphs(plan);room()
  if production(plan,signatures):analyses()
 except Exception:
  report('blocked',reason=traceback.format_exc());raise
