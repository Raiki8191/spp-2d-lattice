"""Freeze a deterministic 100-block-per-q subset of archived production only."""
from pathlib import Path
import collections, csv, ctypes, hashlib, io, itertools, json, os, zipfile
O = Path(__file__).resolve().parent
ROOT = O.parents[2]
OUT = ROOT/'output'
H = OUT/'edge38/20261229-0226'
F = OUT/'edge40-fine-q/20261229-1358'
B = OUT/'edge37/20261228-2334'
D = OUT/'edge39-global-dimension/20261229-131917'
W = OUT/'edge27-volume/20261227-010649'
X = OUT/'edgeplus'
Y = OUT/'edge29-fractal-q/20261228-135948'
PLANS = [next(H.glob('02_*/plan.csv')), F/'plan.csv']
US=(0,100,200,300,400,500,525,550,575,600,700,1000,10000)
FINE=(525,550,575)
PATHS={'X':X/'production','W':W/'production','Y':Y/'raw'}
INDEX=[W/'inventory.csv',W/'plan.csv',X/'plan.csv',Y/'config/plan.csv']
N=512*512
def ensure(b,reason):
    if not b: raise ValueError(str(reason))
def read(p):
    return json.loads(p.read_bytes())
def rows(p):
    with p.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def put(p,b):
    if p.exists():ensure(p.read_bytes()==b,p)
    else:
        with p.open('xb') as f:f.write(b)
def table(data):
    s=io.StringIO(newline='')
    w=csv.DictWriter(s,data[0].keys())
    w.writeheader();w.writerows(data)
    return s.getvalue().encode('utf-8-sig')
def check_source(x,deep=False):
    path=ROOT/x['path']
    i=x['id'];u=int(x['u']);s=int(x['seed'])
    ensure(path==PATHS[i[0]]/(i+'.zip') and path.resolve().is_relative_to(OUT) and int(x['L'])==512 and u in US,i)
    ensure(sha(path)==x['hash'],path)
    with zipfile.ZipFile(path) as z:
        ensure(len(z.namelist())==len(set(z.namelist())) and {'stats.csv','curves','mass.csv'}<=set(z.namelist()),path)
        if deep:ensure(z.testzip() is None,path)
        def tab(k):return list(csv.DictReader(io.StringIO(z.read(k+'.csv').decode('utf-8-sig'))))
        stats=tab('stats')
        ensure(len(stats)==10,i)
        if deep:
            mass={}
            for a in tab('mass'):
                if int(a.get('cap',64))==64 and int(a['sources'])==64:
                    ensure(mass.setdefault(a['run'],a)==a,i)
    for j,r in enumerate(stats):
        key=i+'_'+str(j)
        ensure((r['run'],int(r['graph_seed']))==(key,s),key)
        ensure([int(r[v+'_seed']) for v in ('pair','path','time','mass','order')]==list(range(s+10*j+1,s+10*j+6)),key)
        k=int(r['k']);pm,pp=float(r['Pm']),float(r['Pp'])
        ensure(0<=pp<pm<=1 and pm-pp==float(r['J'])<=float(r['J_request'])<=1 and int(r['ties'])>=1,key)
        ensure(int(r['removed'])==2*N and 0<k<=2*N and float(r['rm'])==(k-1)/(2*N) and float(r['rp'])==k/(2*N),key)
        ensure(1<=int(r['position'])<=int(r['length']) and 0<=float(r['Sm'])<=N and 0<=float(r['Sp'])<=N,key)
        if deep:
            for akey,ak in [(key,k-1)]+([(i,0)] if not j and (u or i in mass) else []):
                a=mass[akey];g=int(a['G'])
                ensure(int(a['k'])==ak and (akey==i or g==pm*N),akey)
                sh,vol=zip(*(map(int,pair.split(':')) for pair in a['shell_cumulative'].split()))
                ensure(sh[0]==64 and sum(sh)==64*g and tuple(itertools.accumulate(sh))==vol,akey)
                ensure(abs(sum(r*v for r,v in enumerate(sh))/(64*(g-1))-float(a['ell']))<1.e-9,akey)
    return stats
def validate_plan(xlist):
    ensure(len(xlist)==len({x['id'] for x in xlist})==len({x['hash'] for x in xlist})==1300,'source identity')
    ss=sorted(int(x['seed']) for x in xlist)
    ensure(all(b-a>=100 for a,b in zip(ss,ss[1:])),'overlapping seed blocks')
    for u in US:
        want='edge40' if u in FINE else 'edge38'
        ensure(collections.Counter(x['method'] for x in xlist if int(x['u'])==u)=={want:10,'replay':90},u)
    for method,path in zip(('edge38','edge40'),PLANS):
        chosen=[{k:str(v) for k,v in x.items() if k!='method'} for x in xlist if x['method']==method]
        ensure(sorted(chosen,key=lambda x:x['id'])==sorted([x for x in rows(path) if int(x['L'])==512],key=lambda x:x['id']),method)
def prepare():
    index={};digests={}
    for file in INDEX:
        for x in rows(file):
            u=int(x['q10000']) if 'q10000' in x else round(float(x['q'])*10000)
            if int(x['L'])!=512 or u not in US:continue
            i=x['id'];s=int(x['seed'])
            ensure(index.setdefault(i,(u,s))==(u,s),i)
            if x.get('sha256'):digests[i]=x['sha256']
    want={x['id']:m for m,p in zip(('edge38','edge40'),PLANS) for x in rows(p) if int(x['L'])==512}
    ref={round(10000*float(x['q'])):int(x['available']) for x in rows(next(H.glob('02_*/inventory.csv'))) if x['L']=='512'}
    plan=[];inv=[]
    for u in US:
        ids=sorted(i for i,(v,s) in index.items() if v==u and (PATHS[i[0]]/(i+'.zip')).is_file())
        ensure(len(ids)>=100 and len(ids)*10==ref[u],(u,len(ids),ref[u]))
        for i in ids[:100]:
            p=PATHS[i[0]]/(i+'.zip')
            digest=sha(p)
            ensure(digests.get(i,digest)==digest,i)
            x=dict(id=i,L='512',u=str(u),seed=str(index[i][1]),path=str(p.relative_to(ROOT)),hash=digest,method=want.get(i,'replay'))
            check_source(x,True);plan.append(x)
        inv.append(dict(q=f'{u/1e4:.4f}',L=512,available=len(ids)*10,selected=1000,structures=100 if u else 1,
                        repeats=10 if u else 1000,edge38=0 if u in FINE else 100,edge40_expected=100 if u in FINE else 0,
                        additional_measurements=900,new_independent=0))
        print(u,len(ids),flush=True)
    validate_plan(plan)
    refs={str(p.relative_to(ROOT)):sha(p) for p in INDEX+PLANS+[F/'p0.json',next(H.glob('02_*/p0.json')),H/'seal-recovery01.json',F/'seal40.json']}
    ensure(read(F/'p0.json')==read(next(H.glob('02_*/p0.json'))),'inconsistent square reference')
    put(O/'plan.csv',table(plan));put(O/'inventory.csv',table(inv))
    put(O/'sources.json',json.dumps(dict(sources=refs,selection='lexicographically first 100 available blocks per q with all 10 repetitions; no selection by outcome',count=13000,sourceCRC=1300,independentNew=0,origin38=1000,origin40Expected=300,measure=11700,p0=read(F/'p0.json')['512']),indent=2).encode())
if __name__=='__main__':
    ctypes.windll.kernel32.SetPriorityClass(ctypes.c_void_p(-1),64)
    prepare()
