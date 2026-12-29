from common import *
import functools
plan=list(rows(F[2]/'plan.csv'))
ref=js(F[2]/'p0.json')
Ptargets=[99,95,90,85,80,75,70,65,60,55,50]
pt=[0,5,10,20,30,40,50,*range(100,701,50)]
rt=[25,50,75,90,95,100,105,110]
def launch(l):
 cmd=java.copy();cmd[1]='-Xmx'+str({64:128,128:192,256:320,512:600,1024:1280}[l])+'m'
 proc=sp.Popen(cmd+['spp.Distance38'],stdin=sp.PIPE,stdout=sp.PIPE,text=True,creationflags=sp.CREATE_NO_WINDOW|sp.IDLE_PRIORITY_CLASS)
 proc.log=O/'recovery01'/f'java-{proc.pid}-{time.time_ns()}'
 proc.tee=gzip.open(str(proc.log)+'.stdout.gz','wt',compresslevel=1)
 atomic(Path(str(proc.log)+'.json'),dict(pid=proc.pid,L=l,start=stamp(),exit=None))
 return proc
def close(p):
 try:p.stdin.close()
 except BrokenPipeError:pass
 rc=p.wait(timeout=90);p.tee.close()
 atomic(Path(str(p.log)+'.exit.json'),dict(pid=p.pid,exit=rc,time=stamp()))
 assert rc==0,rc
def runpath(x,j):return F[3]/(x['id']+'_'+str(j)+'.json.gz')
@functools.lru_cache(12)
def source(path,digest):
 assert sha(Path(path))==digest
 return get(Path(path))
def calc(p,x,j,reuse=True):
 l=int(x['L']);u=int(x['u']);s=int(x['seed']);i=x['id'];n=l*l;m=n*2;p0=ref[str(l)]['p0']
 data,mass=source(x['path'],x['hash']);old=data[j];run=old['run']
 ini=mass.get(i)
 if ini is None:
  assert u==0
  ini=dict(G=n,shell_cumulative=' '.join(str(64*(1 if r in (0,l) else 2*l-2 if r==l//2 else 4*min(r,l-r)))+':0' for r in range(l+1)),ell=l*n/(2*(n-1)))
 before=mass[run]
 t=time.time()
 p.stdin.write(f'{l} {u/10000} {s} {j} {p0} {int(reuse)}\n');p.stdin.flush()
 def line():
  v=p.stdout.readline().strip();print(v,file=p.tee);assert v,(run,p.poll())
  return v.split(',')
 head=line();assert head[0]=='BEGIN'
 best=int(head[1]);assert best==int(old['k']) and int(head[6])==int(old['ties'])
 assert [int(head[2])/n,int(head[3])/n,float(head[4]),float(head[5])]==[float(old[k]) for k in ('Pm','Pp','Sm','Sp')]
 states={};calls=0;vCalls=0
 while True:
  z=line()
  if z[0]=='END':break
  k,g,eg,sc,sg,far,fg,seed,total,nv,withS,without=map(int,z[:-1])
  assert k not in states and 0<g<=n and 0<=fg<=sg<=eg<=m-k and nv<=g
  K=min(g,64);pairs=K*(g-1)
  anchor=ini if k==0 else before if k==best-1 else None
  if anchor:
   assert int(anchor['G'])==g
   expected=[int(v.split(':')[0]) for v in anchor['shell_cumulative'].split()]
  if not z[-1]:
   assert reuse and anchor
   shell=expected;total=sum(r*h for r,h in enumerate(shell))
  else:
   shell=list(map(int,z[-1].split()));calls+=K
   if anchor:assert shell==expected,(run,k)
  assert shell[0]==K and sum(shell)==K*g and sum(r*h for r,h in enumerate(shell))==total
  ell=total/pairs if pairs else None
  if pairs:
   assert abs(ell-math.fsum(r*h/K for r,h in enumerate(shell))/(g-1))<1e-8
   if anchor:assert abs(ell-float(anchor['ell']))<1e-8
  if k==0 and not u:
   assert g==n and len(shell)==l+1 and all(h==K*(1 if r in (0,l) else 2*l-2 if r==l//2 else 4*min(r,l-r)) for r,h in enumerate(shell))
  if withS==-1:withS=without=total
  if sc and nv>1:vCalls+=2*min(nv,64)
  den=min(nv,64)*(nv-1)
  assert not den or 0<withS<=without
  states[k]=dict(k=k,G=g,P=g/n,p=k/m,edgesG=eg,degree=2*eg/g,short=sc,shortG=sg,density=sg/eg if eg else None,far=far,farG=fg,K=K,seed=seed,total=total,pairs=pairs,ell=ell,maxr=len(shell)-1,shell=shell,V0=nv or None,retained=nv/g if nv else None,withEll=withS/den if den else None,withoutEll=without/den if den else None,Rshort=1-withS/without if den else None,after=int(k>=best),cached=bool(anchor and reuse))
 iniS=states[0]['short'];assert iniS==int(old['rewired'])
 for k,a in states.items():
  a.update(initialShort=iniS,shortRate=a['short']/iniS if iniS else None,localRate=(m-k-a['short'])/(m-iniS) if iniS<m else None)
 loc={'init':0,'jump':best-1};cross={}
 for r in rt:loc['t'+str(r)]=int(p0*m*r/100+.5)
 for r in pt:loc['p'+str(r)]=int(r*m/1000+.5)
 for r,k in zip(Ptargets,map(int,head[8].split())):
  name='P'+str(r)
  if not k:
   assert states[0]['G']*100<r*n;cross[name]=dict(stage='initial_below');continue
  a=states[k-1]['G']*100-r*n;b=r*n-states[k]['G']*100;assert a>=0 and b>0
  loc[name]=k-1 if a<=b else k
  cross[name]=dict(stage='before' if k<best else 'jump' if k==best else 'after',left=k-1,right=k,leftError=a/(100*n),rightError=-b/(100*n))
 assert set(loc.values())<=states.keys() and len(cross)==11
 return dict(id=i,L=l,u=u,q=u/10000,N=n,C=n,run=run,best=best,old=old,states=states,loc=loc,cross=cross,bfs=calls,vBFS=vCalls,seconds=time.time()-t,java=int(z[1])/1e9,heap=int(z[2]),spp=int(head[7])/1e9)
def writefile(path,d):
 tmp=path.with_suffix('.part')
 for a in d['states'].values():
  if 'A' not in a:
   import itertools
   sh=a['shell'];v=list(itertools.accumulate(sh));K=a['K']
   D=[i*y/v[i] for i,y in enumerate(sh)]
   a.update(A=[y/K for y in sh],V=[y/K for y in v],D=D,Dmax=max(D),rmax=D.index(max(D)),V0seed=~a['seed'] if a['V0'] and a['short'] else a['seed'],bfsMain=0 if a['cached'] else K,bfsV0=2*min(64,a['V0']) if a['short'] and (a['V0'] or 0)>1 else 0)
 d['states']={str(k):v for k,v in d['states'].items()}
 with gzip.open(tmp,'wt',compresslevel=3) as f:json.dump(d,f,allow_nan=False,separators=(',',':'))
 assert readfile(tmp)==d
 for attempt in range(9):
  try:
   assert not path.exists() or path.parent==F[10]
   os.replace(tmp,path);return
  except PermissionError:
   traceback.print_exc()
   if attempt==8:raise
   time.sleep(min(.2*2**attempt,5))
def readfile(path):
 with gzip.open(path,'rt') as f:return json.load(f)
def bench(l,us):
 p=launch(l);res=[]
 try:
  for u in us:
   x=next(x for x in plan if int(x['L'])==l and int(x['u'])==u)
   a=calc(p,x,0,False)
   path=F[10]/f'bench{l}_{u}.gz';writefile(path,a)
   row={k:a[k] for k in ['L','q','seconds','java','heap','spp','bfs','vBFS']}
   row.update(bytes=path.stat().st_size,states=len(a['states']),**mem())
   print(row,flush=True);res.append(row)
 finally:close(p)
 save(F[10]/f'bench{l}.csv',res);return res
if __name__=='__main__':
 for l in [64,128,256]:
  if mem()['commitMB']<1100:break
  bench(l,[0,500,10000] if l<256 else [600])
