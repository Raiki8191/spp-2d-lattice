from trace import *
import msvcrt,threading,subprocess as sp,datetime as dt,traceback
lock=(O/'lock').open('a+b');msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
tr=O/'events';tr.mkdir(exist_ok=True)
cp=';'.join(map(str,[O/'classes',D/'classes',E/'classes']))
header='run N accepted success_index position length ties req_index'.split()
for prefix in ['e','r','inv','rnd']: 
 header.extend([prefix+'_'+k for k in 'a b Pm Pp Sm Sp J'.split()])
 if prefix=='r':header+=['G0','dfs']
header+='rewired local restored degreeVar'.split()+[f'deg{i}' for i in range(31)]+['heap']
def mem():
 a=(ctypes.c_ulonglong*8)();a[0]=64;assert K.GlobalMemoryStatusEx(a)
 return a[2]//1048576,a[4]//1048576
jobs=[x.split() for x in (O/'jobs.txt').read_text().splitlines()]
blocks=collections.defaultdict(list);done=set();mutex=threading.Lock();active={};errors=[]
base={r['run']:r for r in rows(O/'original.csv') if int(r['L'])>=128}
file=O/'replay.csv'
if file.exists():
 for r in rows(file):assert r['run'] not in done and r['heap'];done.add(r['run'])
writer=open(file,'a',buffering=1)
if not done:print(','.join(header),file=writer)
def halt():return bool(errors) or (O/'pause').exists()
start=time.time();prior=len(done)
for j in jobs:
 i,l,q,seed,pair=j
 if i not in done:blocks[l,q,i[:-2]].append(j)
def report(stage):
 a,b=mem()
 x=dict(stage=stage,now=str(dt.datetime.now()),pid=os.getpid(),done=len(done),pending=22400-len(done),workers=active,errors=errors,freeMB=a,commitMB=b,elapsed=time.time()-start)
 p=O/'progress.tmp';p.write_text(json.dumps(x,indent=2));os.replace(p,O/'progress.json')
 with (O/'monitor.jsonl').open('a') as f:print(json.dumps(x),file=f)
def worker(idx,l,batch,heap):
 try:
    with sp.Popen(['java',f'-Xmx{heap}m','-Xms32m','-XX:+UseSerialGC','-XX:ActiveProcessorCount=1','-cp',cp,'spp.Audit',tr],stdin=sp.PIPE,stdout=sp.PIPE,text=True,creationflags=sp.BELOW_NORMAL_PRIORITY_CLASS|sp.CREATE_NO_WINDOW) as p:
        while True:
            with mutex:
                if not batch or halt():break
                group=batch.pop(0);active[idx]=[p.pid,group[0][0],heap]
            batchline=';'.join(' '.join(j)+' '+str(int(j[0].endswith('_000_0') or (l==128 and j[0][-5:-2] in ['001','002','003','004'] and j[0].endswith('_0')))) for j in group)
            print(batchline,file=p.stdin,flush=True)
            for j in group:
                raw=p.stdout.readline().strip()
                data=dict(zip(header,raw.split(','),strict=True));i=j[0];r=base[i]
                assert data['run']==i
                check={k:data['e_'+k] for k in 'J Pm Pp Sm Sp'.split()}
                check.update(k=data['e_b'],J_request=data['r_J'])
                for k in 'position length success_index accepted rewired ties'.split():check[k]=data[k]
                with mutex:
                    assert i not in done
                    print(raw,file=writer,flush=True);done.add(i)
                    if any(float(r[k])!=float(v) for k,v in check.items()):
                        errors.append([i,check]);break
            if halt():break
        p.stdin.close()
        if not halt():assert p.wait()==0
 except Exception: 
    with mutex:errors.append(traceback.format_exc())
 finally:
    with mutex:active.pop(idx,None)
for l in LS:
 byq=collections.defaultdict(list)
 for (size,q,b),group in blocks.items():
    if int(size)==l:byq[q].append(group)
 batch=[b for row in __import__('itertools').zip_longest(*byq.values()) for b in row if b]
 heap={128:144,256:224,512:448,1024:1080}[l];threads=[]
 while batch or active:
    with mutex:
        a,b=mem()
        limit=2 if dt.datetime.now()<dt.datetime(2026,12,28,18,57) else 6
        reserve=sum(max(0,h+96-(80 if l==128 else 120)) for pid,i,h in active.values())
        if batch and not halt() and len(active)<limit and a>heap+1800 and b>heap+960+reserve:
            idx=len(threads);active[idx]=[0,'starting',heap];t=threading.Thread(target=worker,args=(idx,l,batch,heap));threads.append(t);t.start()
        report('replay '+str(l))
        if halt() and not active:break
    time.sleep(5)
 for t in threads:t.join()
 if halt():break
writer.close()
report('failed' if errors else 'paused' if halt() else 'replayed')
if len(done)==22400 and not halt():
 sp.run([sys.executable,'-B',O/'code/final.py'],check=True)
 report('complete')
