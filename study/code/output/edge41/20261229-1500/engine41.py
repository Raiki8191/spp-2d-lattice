"""Mean shortest distances for existing 38/40 observations and seeded history replays."""
import csv
import datetime as dt
import functools
import hashlib
import io
import itertools
import json
import os
from pathlib import Path
import subprocess as sp
import time
import zipfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
P0 = json.loads((HERE/'ref41.json').read_bytes())
PTARGETS = (99,95,90,85,80,75,70,65,60,55,50)
SITES = ('init','jump','p450','t100') + tuple(f'P{i}' for i in PTARGETS)
FIELDS = ('k','G','P','p','K','seed','total','pairs','ell','after')


def must(ok, reason):
    if not ok:
        raise ValueError(str(reason))


def now():
    return dt.datetime.now().astimezone().isoformat(timespec='seconds')


def launch(*, test=False):
    """The small-system test process cannot measure L512."""
    l = 64 if test else 512
    log_dir = HERE / ('preflight41' if test else 'logs') / 'java'
    tmp = HERE / 'tmp41'
    log_dir.mkdir(parents=True,exist_ok=True)
    tmp.mkdir(exist_ok=True)
    dest = log_dir/f'L{l}-{time.time_ns()}-{os.getpid()}'
    cmd = ['java','-Xmx128m' if test else '-Xmx600m','-Xms32m','-XX:+UseSerialGC',
           '-XX:ActiveProcessorCount=1','-XX:-UsePerfData','-Djava.io.tmpdir='+str(tmp),
           '-cp',str(HERE/'classes'),'spp.Distance41']
    with dest.with_suffix('.err').open('xb') as err:
        p = sp.Popen(cmd,cwd=HERE,stdin=sp.PIPE,stdout=sp.PIPE,stderr=err,text=True,
                     encoding='ascii',env=dict(os.environ,TMP=str(tmp),TEMP=str(tmp)),
                     creationflags=sp.CREATE_NO_WINDOW|sp.IDLE_PRIORITY_CLASS)
    p.size41=l
    p.log=dest
    try:
        p.tee=dest.with_suffix('.stdout').open('x',encoding='ascii')
        dest.with_suffix('.json').write_text(json.dumps(dict(pid=p.pid,L=l,start=now(),command=cmd)),encoding='utf8')
        return p
    except Exception:
        p.stdin.close()
        p.wait(timeout=60)
        raise


def close(p):
    try:
        try:
            p.stdin.close()
        except BrokenPipeError:
            pass
        for line in p.stdout:
            p.tee.write(line)
        rc=p.wait(timeout=90)
    finally:
        p.tee.close()
        p.stdout.close()
        p.log.with_suffix('.exit.json').write_text(json.dumps(dict(pid=p.pid,exit=p.poll(),time=now())),encoding='utf8')
    must(rc==0, (rc,p.log))
    return rc


@functools.lru_cache(24)
def anchors(path, digest):
    src=(ROOT/path).resolve()
    must(src.is_relative_to(ROOT),src)
    data=src.read_bytes()
    must(hashlib.sha256(data).hexdigest()==digest,src)
    def table(z,name):
        return csv.DictReader(io.StringIO(z.read(name).decode('utf-8-sig')))
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        old=list(table(z,'stats.csv'))
        saved={}
        for row in table(z,'mass.csv'):
            g=int(row['G'])
            cap=min(64,g)
            if int(row.get('cap',64))!=64 or int(row['sources'])!=cap:
                continue
            shell,cum=zip(*(map(int,v.split(':')) for v in row['shell_cumulative'].split()))
            total=sum(i*c for i,c in enumerate(shell))
            must(shell[0]==cap and cum==tuple(itertools.accumulate(shell)) and cum[-1]==cap*g,src)
            must(g>1 and abs(total/(cap*(g-1))-float(row['ell']))<1e-9,src)
            item=(int(row['k']),g,total)
            must(saved.setdefault(row['run'],item)==item,src)
    return old,saved


def source(x,j,old):
    data,mass=anchors(x['path'],x['hash'])
    must(len(data)==10 and 0<=j<10 and old==data[j],x['id'])
    init=mass.get(x['id'])
    if init is None and not int(x['u']):
        l=int(x['L'])
        n=l*l
        init=(0,n,64*n*l//2)
    return init,mass.get(old['run'])


def draw_seed(s,j):
    mask=(1<<64)-1
    z=(s+10*j+8+0x9e3779b97f4a7c15)&mask
    z=((z^(z>>30))*0xbf58476d1ce4e5b9)&mask
    z=((z^(z>>27))*0x94d049bb133111eb)&mask
    z=z^(z>>31)
    return z-(1<<64) if z>>63 else z


def fixed(l,k):
    m=l*l*2
    return dict(init=0,jump=k-1,p450=int(450*m/1000+.5),t100=int(P0[str(l)]['p0']*m*100/100+.5))


def from_crossings(l,best,states,right):
    loc=fixed(l,best)
    cross={}
    n=l*l
    required=set(loc.values())
    for target,k in zip(PTARGETS,right,strict=True):
        name=f'P{target}'
        if k==0:
            must(states['0']['G']*100<target*n,name)
            cross[name]=dict(stage='initial_below')
            continue
        a,b=states[str(k-1)]['G']*100-target*n,target*n-states[str(k)]['G']*100
        must(a>=0 and b>0,name)
        loc[name]=k-1 if a<=b else k
        cross[name]=dict(stage='before' if k<best else 'jump' if k==best else 'after',
                         left=k-1,right=k,leftError=a/(100*n),rightError=-b/(100*n))
        required.update((k-1,k))
    return loc,cross,required


def validate(d,x,j,old):
    l,u,s=int(x['L']),int(x['u']),int(x['seed'])
    n=l*l
    run=f"{x['id']}_{j}"
    must(d['id']==x['id'] and d['old']==old and d['run']==old['run']==run and int(old['graph_seed'])==s,run)
    must([int(old[t+'_seed']) for t in ('pair','path','time','mass','order')]==list(range(s+10*j+1,s+10*j+6)),run)
    must((d['L'],d['u'],d['q'],d['N'],d['C'])==(l,u,u/10000,n,n),run)
    k=d['best']
    states=d['states']
    must(1<=k==int(old['k'])<=2*n and states[str(k-1)]['P']==float(old['Pm']),run)
    must(float(old['Pm'])-float(old['Pp'])==float(old['J'])<=float(old['J_request']),run)
    right=[d['cross'][f'P{t}'].get('right',0) for t in PTARGETS]
    loc,cross,required=from_crossings(l,k,states,right)
    must(loc==d['loc'] and cross==d['cross'] and set(states)=={str(t) for t in required},run)
    seed=draw_seed(s,j)
    prev=n
    for t in sorted(required):
        a=states[str(t)]
        g=a['G']
        must(0<=t<=2*n and 1<g<=prev and a['k']==t and a['P']==g/n and a['p']==t/(2*n),run)
        prev=g
        must(a['seed']==(s+99 if not t else s+j*10+4 if t==k-1 else seed^t),run)
        must(a['K']==min(64,g) and a['pairs']==a['K']*(g-1) and a['after']==int(t>=k),run)
        must(a['pairs']<=a['total']<=a['pairs']*(g-1) and a['ell']==a['total']/a['pairs'],run)
    if not u:
        must(states['0']['G']==n and states['0']['total']==64*n*l//2,run)
    for t,saved in zip((0,k-1),source(x,j,old)):
        a=states[str(t)]
        must(saved is None or saved==(t,a['G'],a['total']),run)
    return True


def extract(d):
    """Project a previously measured 38/40 production record to the 41 schema."""
    a={key:d[key] for key in ('id','L','u','q','N','C','run','best','old','cross')}
    a['loc']={key:d['loc'][key] for key in SITES if key in d['loc']}
    needed=set(a['loc'].values())
    for info in d['cross'].values():
        if info['stage']!='initial_below':
            needed.update([info['left'],info['right']])
    a['states']={}
    for t in sorted(needed):
        v=d['states'][str(t)]
        sh=v['shell']
        must(sh[0]==v['K'] and sum(sh)==v['K']*v['G'] and sum(r*h for r,h in enumerate(sh))==v['total'],d['run'])
        a['states'][str(t)]={name:v[name] for name in FIELDS}
    return a


def measure(p,x,j,old):
    l,u,s=int(x['L']),int(x['u']),int(x['seed'])
    must(l==p.size41 and l in (64,512),x['id'])
    init,jump=source(x,j,old)
    n=l*l
    k=int(old['k'])
    run=old['run']
    t0=time.monotonic()
    p.stdin.write(f"{l} {u} {s} {j} {fixed(l,k)['t100']} {int(init is not None)} {int(jump is not None)}\n")
    p.stdin.flush()
    def line():
        raw=p.stdout.readline()
        must(raw,(run,p.poll(),p.log))
        p.tee.write(raw)
        return raw.strip().split(',')
    h=line()
    must(len(h)==13 and h[0]=='BEGIN' and int(h[1])==k and int(h[6])==int(old['ties']),run)
    must([int(h[2])/n,int(h[3])/n,float(h[4]),float(h[5])]==[float(old[t]) for t in ('Pm','Pp','Sm','Sp')],run)
    must(int(h[9])/n==float(old['J_request']) and list(map(int,h[10:]))==[int(old[t]) for t in ('success_index','position','length')],run)
    states={}
    calls=0
    while True:
        row=line()
        if row[0]=='END':
            break
        t,g,seed,total=map(int,row)
        must(str(t) not in states and g>1,run)
        cap=min(g,64)
        pairs=cap*(g-1)
        if total==-1:
            anchor=init if not t else jump if t==k-1 else None
            must(anchor and anchor[:2]==(t,g),run)
            total=anchor[2]
        else:
            calls+=cap
        states[str(t)]=dict(k=t,G=g,P=g/n,p=t/(2*n),K=cap,seed=seed,total=total,pairs=pairs,ell=total/pairs,after=int(t>=k))
    p.tee.flush()
    loc,cross,_=from_crossings(l,k,states,map(int,h[8].split()))
    d=dict(id=x['id'],L=l,u=u,q=u/10000,N=n,C=n,run=run,best=k,old=old,states=states,loc=loc,cross=cross,
           seconds=time.monotonic()-t0,spp=int(h[7])/1e9,java=int(row[1])/1e9,heap=int(row[2]),bfs=calls)
    validate(d,x,j,old)
    return d
