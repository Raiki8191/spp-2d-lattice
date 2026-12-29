from gate import *
import concurrent.futures as cf,threading
raw=O/'raw'
def report(stage,**x):
 obj=dict(time=stamp(),pid=os.getpid(),stage=stage,**mem(),**x)
 atomic(O/'status.json',obj)
 with open(O/'events.jsonl','a',encoding='utf8') as f:print(json.dumps(obj,ensure_ascii=False),file=f)
def wait():
 while True:
  x=js(O/'exits.json')
  if check_exits(x['processes']):break
  assert alive(x['pid']) and not (O/'exit-error.txt').exists(),'exit recorder stopped'
  a=js(A/'progress.json');b=js(B/'status.json');e=js(B/'early_status.json')
  assert not a['errors'] and a['stage'] not in ['paused','failed'],a
  assert b['step'] not in ['failed','edge31_hold'] and e['step'] not in ['failed','hold'],(b,e)
  eta=js(B/'eta.json')['scenarios']['central']['finalEstimate']
  report('waiting',edge31=a['done'],early=e['step'],final=b['step'],start_estimate=eta,completed=0,remaining=700)
  time.sleep(25)
 report('checking prerequisites')
 guard()
def room():
 while True:
  m=mem();cpu=current_cpu()
  if healthy(m,cpu,0):return
  report('waiting for resources',cpu=cpu);time.sleep(20)
def signatures(batch):
 if not batch:return {}
 inp=''.join(f"{x['id']} {x['q']} {x['seed']}\n" for x in batch)
 out=sp.run(java+['spp.Compare36','hash'],input=inp,text=True,stdout=sp.PIPE,check=True,creationflags=sp.CREATE_NO_WINDOW)
 z={i:(h,int(n)) for i,h,n in (s.split() for s in out.stdout.splitlines())}
 assert set(z)=={x['id'] for x in batch}
 return z
def graphs():
 # An identical labelled edge set must have the same number of non-nearest edges.
 if (O/'networks.json').exists():return js(O/'networks.json')
 news={}
 for k in range(0,70,10):
  room();report('graph check',graphs=k)
  news.update(signatures(plan()[k:k+10]))
 counts={v[1] for v in news.values()}
 old=[x for x in rows(O/'prior1024.csv') if int(x['nonlocal_edges']) in counts]
 prior=signatures(old)
 assert all(prior[x['id']][1]==int(x['nonlocal_edges']) for x in old)
 assert len(set(h for h,n in news.values()))==70 and set(news.values()).isdisjoint(prior.values())
 atomic(O/'comparison.json',dict(old=450,candidates=prior))
 atomic(O/'networks.json',news)
 return news
def verify(x,p,net):
 a,_=check(p,x['id'],x['L'],x['seed'],True)
 assert list(net)==[a[0]['graph_hash'],int(a[0]['nonlocal'])]
 assert len(set(y['order_hash'] for y in a))==10
 return dict(sha256=sha(p),graph=net[0],inside=sum(int(r['position'])>1 for r in a),diff=sum(float(r['J'])!=float(r['J_request']) for r in a))
def execute(x,p):
 line="{id} {L} {q} {seed} {n} 64 ".format(**x)+str(p.relative_to(Path.cwd()))+" all\n"
 now=time.time()
 with sp.Popen(java+['spp.Measure36'],stdin=sp.PIPE,stdout=sp.PIPE,stderr=sp.PIPE,text=True,creationflags=sp.CREATE_NO_WINDOW|sp.BELOW_NORMAL_PRIORITY_CLASS) as j:
  out,err=j.communicate(line)
  if j.returncode or err.strip():raise RuntimeError((j.returncode,err,out))
 assert out.split()[1]==x['id'],out
 return dict(start=stamp(now),end=stamp(),seconds=time.time()-now,java=out.strip())
def work(x,net):
 i=x['id'];p=raw/(i+'.zip');tmp=raw/(i+'.part');side=raw/(i+'.json')
 assert not p.exists()
 if tmp.exists():
  if side.exists():
   record=js(side);assert verify(x,tmp,net)['sha256']==record['sha256']
   tmp.rename(p);return record
  tmp.rename(raw/(i+str(time.time_ns())+'.interrupted'))
 rec=execute(x,tmp);rec.update(verify(x,tmp,net));atomic(side,rec);tmp.rename(p);return rec
def run():
 job=lock('campaign.lock')
 if (O/'complete.json').exists():return
 try:
  for p,h in js(O/'preflight.json')['files'].items():assert sha(Path(p))==h,p
  wait();room()
  if (O/'stop').exists():report('paused');return
  sig=graphs();raw.mkdir(exist_ok=True)
  done={};todo=[];active={};started=time.time()
  assert set(p.stem for p in raw.glob('*.zip'))<=set(sig)
  for x in plan():
   i=x['id'];p=raw/(i+'.zip')
   if p.exists():
    d=js(p.with_suffix('.json'));assert verify(x,p,sig[i])['sha256']==d['sha256'];done[i]=d
   else:todo.append(x)
  with cf.ThreadPoolExecutor(4) as pool:
   while todo or active:
    for f in list(active):
     if f.done():done[active.pop(f)['id']]=f.result()
    cpu=current_cpu();m=mem()
    if todo and len(active)<4 and not (O/'stop').exists() and healthy(m,cpu,len(active)):
     x=todo.pop(0);active[pool.submit(work,x,sig[x['id']])]=x
    speed=sum(d['seconds'] for d in done.values())/max(1,len(done)) if done else 570
    workers=max(1,len(active)) if done else 4
    eta=stamp(time.time()+speed*math.ceil((70-len(done))/workers)+300)
    report('production' if active else 'resource check',start=stamp(started),cpu=cpu,active=[x['id'] for x in active.values()],completed=10*len(done),remaining=700-10*len(done),eta=eta,mean_seconds_per_block=speed)
    if not active and (O/'stop').exists():report('paused',completed=10*len(done));return
    if active:cf.wait(active,timeout=5 if len(active)<4 and todo else 20,return_when=cf.FIRST_COMPLETED)
    elif todo:time.sleep(15)
  assert len(done)==70 and len({x['graph'] for x in done.values()})==70
  atomic(O/'production.json',done)
  report('analysis',completed=700,remaining=0,eta=stamp(time.time()+300));room()
  if not (O/'final').exists():
   sp.run([sys.executable,'-B',O/'analyse.py'],check=True,creationflags=sp.CREATE_NO_WINDOW)
  for n in ('Figures22.zip','Results.zip'):crc(O/'final'/n)
  atomic(O/'complete.json',dict(time=stamp(),added=700,total=56770))
  report('complete',completed=700,remaining=0,total=56770)
 except Exception:
  report('blocked',reason=traceback.format_exc());raise
if __name__=='__main__':run()
