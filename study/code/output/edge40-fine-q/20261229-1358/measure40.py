"""Sealed Distance38 protocol, all sites from a single seeded replay. No import-time execution."""
import datetime as dt, functools, gzip, itertools, json, math, os, subprocess as sp, time
from pathlib import Path
from source40 import O, ROOT, US, get, rows, sha, js, check

ref=js(O/'p0.json')
Ptargets=[99,95,90,85,80,75,70,65,60,55,50]
pt=[0,5,10,20,30,40,50,*range(100,701,50)]
rt=[25,50,75,90,95,100,105,110]
HEAP={64:128,128:192,256:320,512:600,1024:1280}

def stamp():
    return dt.datetime.now().astimezone().isoformat(timespec='seconds')

def launch(l):
    if not (O/'preflight/source_crc.json').is_file():
        raise RuntimeError('edge40 source release checks have not passed')
    tmp=O/'tmp'
    log=O/'logs'
    tmp.mkdir(exist_ok=True)
    log.mkdir(exist_ok=True)
    cmd=['java',f'-Xmx{HEAP[l]}m','-Xms32m','-XX:+UseSerialGC','-XX:ActiveProcessorCount=1',
         '-XX:-UsePerfData','-Djava.io.tmpdir='+str(tmp),'-cp',str(O/'classes'),'spp.Distance38']
    dest=log/f'java-L{l}-{time.time_ns()}-{os.getpid()}'
    with dest.with_suffix('.err').open('xb') as err:
        p=sp.Popen(cmd,stdin=sp.PIPE,stdout=sp.PIPE,stderr=err,text=True,encoding='ascii',cwd=O,
                   env=dict(os.environ,TMP=str(tmp),TEMP=str(tmp)),creationflags=sp.CREATE_NO_WINDOW|sp.IDLE_PRIORITY_CLASS)
    p.log=dest
    try:
        p.tee=gzip.open(dest.with_suffix('.stdout.gz'),'xt',compresslevel=1,encoding='ascii')
        dest.with_suffix('.json').write_text(json.dumps(dict(pid=p.pid,L=l,start=stamp(),command=cmd)),encoding='utf8')
        return p
    except Exception:
        p.stdin.close()
        p.wait(timeout=45)
        raise

def close(p):
    try:
        try: p.stdin.close()
        except BrokenPipeError: pass
        for line in p.stdout:
            p.tee.write(line)
        rc=p.wait(timeout=90)
    finally:
        p.tee.close()
        p.stdout.close()
        p.log.with_suffix('.exit.json').write_text(json.dumps(dict(pid=p.pid,exit=p.poll(),time=stamp())),encoding='utf8')
    assert rc==0,(rc,p.log)
    return rc

@functools.lru_cache(12)
def source(path,digest):
    src=ROOT/path
    assert sha(src)==digest,src
    return get(src)

def calc(p,x,j):
 reuse=False
 l=int(x['L']);u=int(x['u']);s=int(x['seed']);i=x['id'];n=l*l;m=n*2;p0=ref[str(l)]['p0']
 assert u in US and 0<=j<10
 data,mass=source(x['path'],x['hash']);old=data[j];run=old['run']
 check(data,i,l,s)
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
 edge_check=dict(k=best,Gm=int(head[2]),Gp=int(head[3]),Sm=float(head[4]),Sp=float(head[5]),ties=int(head[6]),J=(int(head[2])-int(head[3]))/n)
 p.tee.flush()
 d=dict(edge_check=edge_check,id=i,L=l,u=u,q=u/10000,N=n,C=n,run=run,best=best,old=old,states=states,loc=loc,cross=cross,bfs=calls,vBFS=vCalls,seconds=time.time()-t,java=int(z[1])/1e9,heap=int(z[2]),spp=int(head[7])/1e9)

 for a in d['states'].values():
  if 'A' not in a:

   sh=a['shell'];v=list(itertools.accumulate(sh));K=a['K']
   D=[i*y/v[i] for i,y in enumerate(sh)]
   a.update(A=[y/K for y in sh],V=[y/K for y in v],D=D,Dmax=max(D),rmax=D.index(max(D)),V0seed=~a['seed'] if a['V0'] and a['short'] else a['seed'],bfsMain=0 if a['cached'] else K,bfsV0=2*min(64,a['V0']) if a['short'] and (a['V0'] or 0)>1 else 0)
 d['states']={str(k):v for k,v in d['states'].items()}
 check_record(d,x,j)
 return d

def writefile(path,d):
    path=Path(path)
    assert path.resolve().is_relative_to(O) and not path.exists(),path
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_suffix('.part')
    with tmp.open('wb') as raw:
        with gzip.open(raw,'wt',compresslevel=3,encoding='utf8') as f:
            json.dump(d,f,allow_nan=False,separators=(',',':'))
        raw.flush()
        os.fsync(raw.fileno())
    assert readfile(tmp)==d
    for attempt in range(9):
        try:
            assert not path.exists(),path
            tmp.rename(path)
            return
        except PermissionError:
            if attempt==8: raise
            time.sleep(min(.2*2**attempt,5))

def readfile(path):
    with gzip.open(path,'rt',encoding='utf8') as f:
        return json.load(f)

def draw_seed(s,j):
    # java.util.SplittableRandom(s+10*j+8).nextLong() before XOR with k
    mask=(1<<64)-1
    z=(s+10*j+8+0x9e3779b97f4a7c15)&mask
    z=((z^(z>>30))*0xbf58476d1ce4e5b9)&mask
    z=((z^(z>>27))*0x94d049bb133111eb)&mask
    z=z^(z>>31)
    return z-(1<<64) if z>>63 else z

def check_record(d,x,j):
    l,u,s=int(x['L']),int(x['u']),int(x['seed'])
    n=l*l
    m=n*2
    p0=ref[str(l)]['p0']
    i=x['id']
    data,mass=source(x['path'],x['hash'])
    check(data,i,l,s)
    old=data[j]
    run=old['run']
    assert 0<=j<10 and d['run']==run and d['id']==i and d['old']==old,run
    assert (d['L'],d['u'],d['q'],d['N'],d['C'])==(l,u,u/10000,n,n),run
    k,loc,cross=d['best'],d['loc'],d['cross']
    states={int(t):v for t,v in d['states'].items()}
    assert len(states)==len(d['states']) and k==int(old['k']) and states[k-1]['P']==float(old['Pm']),run
    if u in US:
        assert d['edge_check']==dict(k=k,Gm=int(float(old['Pm'])*n),Gp=int(float(old['Pp'])*n),
                                      Sm=float(old['Sm']),Sp=float(old['Sp']),ties=int(old['ties']),J=float(old['J'])),run
    else:
        assert u in (500,600) and d['origin']=='production',run
    sites={'init':0,'jump':k-1}
    for t in pt: sites['p'+str(t)]=int(t*m/1000+.5)
    for t in rt: sites['t'+str(t)]=int(p0*m*t/100+.5)
    needed=set(sites.values())
    v0={v for name,v in sites.items() if not name.startswith('t') or name in ('t50','t90','t100')}
    assert set(cross)=={'P'+str(t) for t in Ptargets}
    for name,c in cross.items():
        target=int(name[1:])
        if states[0]['G']*100<target*n:
            assert c==dict(stage='initial_below'),run
            continue
        a,b=c['left'],c['right']
        assert b==a+1
        da=states[a]['G']*100-target*n
        db=target*n-states[b]['G']*100
        assert da>=0 and db>0
        assert c==dict(stage='before' if b<k else 'jump' if b==k else 'after',left=a,right=b,
                       leftError=da/(100*n),rightError=-db/(100*n)),run
        sites[name]=a if da<=db else b
        needed.update((a,b))
        if target%10==0: v0.update((a,b))
    assert sites==loc and set(states)==needed,run
    seed0=draw_seed(s,j)
    first=int(old['rewired'])
    assert states[0]['short']==first
    prev=n
    for t,a in sorted(states.items()):
        g,cap,sh=a['G'],a['K'],a['shell']
        assert 0<g<=prev and cap==min(g,64)==sh[0] and sum(sh)==cap*g and min(sh)>0,run
        prev=g
        assert a['k']==t and a['P']==g/n and a['p']==t/m and a['after']==int(t>=k)
        eg,sc,sg=a['edgesG'],a['short'],a['shortG']
        assert g-1<=eg<=m-t and 0<=a['farG']<=sg<=eg and sg<=sc<=first and a['farG']<=a['far']<=sc,run
        assert a['initialShort']==first and a['degree']==2*eg/g
        assert a['density']==(sg/eg if eg else None) and a['shortRate']==(sc/first if first else None)
        assert a['localRate']==((m-t-sc)/(m-first) if first<m else None)
        assert a['seed']==(s+99 if not t else s+10*j+4 if t==k-1 else seed0^t),run
        if u in US: assert not a['cached']
        if t in (0,k-1):
            original=mass[i if t==0 else run]
            assert int(original['k'])==t and int(original['G'])==g
            assert sh==[int(v.split(':')[0]) for v in original['shell_cumulative'].split()],(run,t)
            assert math.isclose(a['ell'],float(original['ell']),abs_tol=1e-9)
        total=sum(r*h for r,h in enumerate(sh))
        pairs=cap*(g-1)
        assert (a['total'],a['pairs'],a['ell'],a['maxr'])==(total,pairs,total/pairs if pairs else None,len(sh)-1)
        v=list(itertools.accumulate(sh))
        dim=[r*h/v[r] for r,h in enumerate(sh)]
        assert a['A']==[h/cap for h in sh] and a['V']==[b/cap for b in v] and a['D']==dim
        assert a['Dmax']==max(dim) and a['rmax']==dim.index(max(dim))
        size=a['V0']
        assert (size is not None)==(t in v0), (run,t)
        assert a['retained']==(size/g if size else None) and (not size or 0<size<=g)
        assert a['V0seed']==(~a['seed'] if size and sc else a['seed'])
        assert a['bfsMain']==(0 if a['cached'] else cap)
        assert a['bfsV0']==(2*min(64,size) if sc and (size or 0)>1 else 0)
        w,b,r=a['withEll'],a['withoutEll'],a['Rshort']
        if (size or 0)>1:
            assert 0<w<=b and 0<=r<=1 and math.isclose(r,1-w/b,abs_tol=1e-12), (run,t)
        else:
            assert w is b is r is None
    assert d['bfs']==sum(a['bfsMain'] for a in states.values())
    assert d['vBFS']==sum(a['bfsV0'] for a in states.values())
    return True

def bench(l):
    x=next(row for row in rows(O/'bench_plan.csv') if int(row['L'])==l)
    assert not any(r['id']==x['id'] for r in rows(O/'plan.csv'))
    path=O/'benchmark'/f'bench{l}.json.gz'
    if path.exists():
        d=readfile(path)
        assert d['origin']=='benchmark'
        check_record(d,x,0)
    else:
        p=launch(l)
        try:
            d=calc(p,x,0)
            d.update(origin='benchmark',worker=p.pid,finished=stamp())
        finally:
            close(p)
        writefile(path,d)
    return dict(bytes=path.stat().st_size,states=len(d['states']),
                **{k:d[k] for k in ['id','run','L','u','q','seconds','java','heap','spp','bfs','vBFS']})
