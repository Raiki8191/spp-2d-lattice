"""Read-only lineage checks for fine-q, with CRC of whole archives deferred to release."""
import collections, csv, ctypes, hashlib, io, itertools, json, os, re, sys, zipfile
from pathlib import Path

if sys.flags.optimize:
    raise RuntimeError('Safety checks require unoptimized Python')
O = Path(__file__).resolve().parent
ROOT = O.parents[2]
OUT = ROOT/'output'
H = OUT/'edge38/20261229-0226'
HI = next(H.glob('02_*'))
D = OUT/'edge27-volume/20261227-010649'
Q = OUT/'edge29-fractal-q/20261228-135948'
X = OUT/'edgeplus'
DIRS = dict(E=OUT/'edge25/production', X=X/'production', W=D/'production', Y=Q/'raw')
INDEX = (D/'inventory.csv', X/'plan.csv', D/'plan.csv', Q/'config/plan.csv')
LS, US = (512,64,128,256,1024), (525,550,575)

def rows(p):
    with p.open(encoding='utf-8-sig', newline='') as f:
        yield from csv.DictReader(f)

def js(p):
    return json.loads(p.read_text(encoding='utf-8-sig'))

def sha(p):
    with p.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()

def preserve(p, raw):
    if not p.exists():
        p.parent.mkdir(parents=True, exist_ok=True)
        t=p.with_suffix(p.suffix+'.part')
        t.write_bytes(raw)
        t.rename(p)
    if p.read_bytes()!=raw:
        raise ValueError(f'Existing file differs: {p}')

def csv_bytes(data):
    f=io.StringIO(newline='')
    w=csv.DictWriter(f, data[0].keys())
    w.writeheader()
    w.writerows(data)
    return f.getvalue().encode('utf-8-sig')

def bundle(prepare):
    seal={ROOT/p:s for p,s in js(H/'seal-recovery01.json').items()}
    copies={H/'Distance38.java':O/'Distance38.java',HI/'p0.json':O/'p0.json'}
    classes={}
    for p in seal:
        if p.suffix=='.class' and p.parent.name=='spp':
            classes.setdefault(p.stem,p)
    pending={'Distance38'}
    while pending:
        p=classes[pending.pop()]
        if p in copies:
            continue
        copies[p]=O/'classes'/'spp'/p.name
        pending.update(v.decode() for v in re.findall(rb'spp/([\w$]+)',p.read_bytes()))
    files={}
    for src,dst in copies.items():
        assert sha(src)==seal[src],src
        if prepare:
            preserve(dst,src.read_bytes())
        assert sha(dst)==seal[src],dst
        files[str(dst.relative_to(O))]=seal[src]
    assert {p for p in (O/'classes').rglob('*.class')}=={p for p in copies.values() if p.suffix=='.class'}
    for p in [HI/'anchors.csv', HI/'inventory.csv', HI/'plan.csv', H/'measure.py', H/'inventory.py']:
        assert sha(p)==seal[p],p
    return dict(sorted(files.items()))

def check(data,i,l,s):
    n=l*l
    assert len(data)==10
    for j,x in enumerate(data):
        assert x['run']==f'{i}_{j}' and int(x['graph_seed'])==s
        assert [int(x[t+'_seed']) for t in ('pair','path','time','mass','order')]==list(range(s+j*10+1,s+j*10+6))
        pm,pp=float(x['Pm']),float(x['Pp'])
        assert 0<=pp<pm<=1 and pm-pp==float(x['J'])<=float(x['J_request'])<=1
        assert all((v*n).is_integer() for v in (pm,pp))
        assert int(x['ties'])>=1 and 1<=int(x['position'])<=int(x['length']) and 1<=int(x['k'])<=2*n
        assert all(0<=float(x[t])<=n for t in ('Sm','Sp'))
        assert int(x['removed'])==2*n and float(x['rp'])==int(x['k'])/(2*n) and float(x['rm'])==(int(x['k'])-1)/(2*n)

def get(p, with_mass=True, full_crc=False):
    with zipfile.ZipFile(p) as z:
        names=set(z.namelist())
        assert len(z.infolist())==len(names) and {'mass.csv','stats.csv','curves'}<=names
        assert not names-{'mass.csv','stats.csv','curves','before.bin'},(p,names)
        if full_crc:
            bad=z.testzip()
            assert bad is None,(p,bad)
        def tab(name):
            return list(csv.DictReader(io.StringIO(z.read(name+'.csv').decode('utf-8-sig'))))
        mass={}
        if with_mass:
            for a in tab('mass'):
                if int(a.get('cap',64))==64 and int(a['sources'])==min(64,int(a['G'])):
                    assert mass.setdefault(a['run'],a)==a,(p,a['run'])
        return tab('stats'),mass

def anchor(a,key,k,n,expected=None,pm=None):
    g=int(a['G'])
    assert a['run']==key and k==int(a['k']) and 64<=g<=n
    if pm is not None: assert g==n*pm,key
    shell,cumulative=zip(*(map(int,v.split(':')) for v in a['shell_cumulative'].split()))
    assert shell[0]==64 and cumulative==tuple(itertools.accumulate(shell)) and sum(shell)==64*g,key
    assert all(h>0 for h in shell) and len(shell)==int(a['maxdist'])+1
    ell=sum(i*h for i,h in enumerate(shell))/(64*(g-1))
    assert abs(ell-float(a['ell']))<1e-9
    if expected is not None:
        assert (expected['run'],int(expected['k']),int(expected['G']),float(expected['ell']))==(key,k,g,ell),key
        assert tuple(map(int,expected['shell'].split()))==shell,key

def inventory(prepare):
    files=bundle(prepare)
    jobs={}
    hashes={}
    for path in INDEX:
        for x in rows(path):
            i=x['id']
            u=int(x['q10000']) if 'q10000' in x else round(float(x['q'])*10000)
            spec=(int(x['L']),u,int(x['seed']))
            assert jobs.setdefault(i,spec)==spec
            if x.get('sha256'): hashes[i]=x['sha256']
    seeds=sorted(s for _,_,s in jobs.values())
    assert all(b-a>=100 for a,b in zip(seeds,seeds[1:]))
    groups=collections.defaultdict(list)
    for i,(l,u,s) in jobs.items():
        if l in LS and u in US:
            p=DIRS[i[0]]/(i+'.zip')
            if p.is_file(): groups[l,u].append((i,p,s))
    info={(int(x['L']),round(float(x['q'])*10000)):x for x in rows(HI/'inventory.csv')}
    refs={}
    for x in rows(HI/'anchors.csv'):
        if int(x['u']) in US:
            assert x['run'] not in refs
            refs[x['run']]=x
    assert len(refs)==1650
    prior={x['id'] for x in rows(HI/'plan.csv')}
    actual={p.name[:-8] for p in next(H.glob('03_*')).glob('*.json.gz')}
    plan,bench,inventory_rows=[],[],[]
    seen=set()
    for l in LS:
        for u in US:
            batch=sorted(groups[l,u])
            ref=info[l,u]
            assert int(ref['available'])==len(batch)*10==int(ref['jump64'])==int(ref['init64'])*10
            assert ref['scope']=='supp' and int(ref['anchorRows'])==110
            assert ref['source']==''.join(sorted({i[0] for i,_,_ in batch}))
            for ix,(i,p,s) in enumerate(batch):
                prod=ix<10
                benchmark=ix==10 and u==550
                if not prepare and not(prod or benchmark):
                    continue
                data,mass=get(p,prod or benchmark,not prepare)
                check(data,i,l,s)
                assert i not in prior
                for x in data:
                    key=x['run']
                    assert key not in seen and key not in actual,key
                    seen.add(key)
                if not(prod or benchmark): continue
                digest=sha(p)
                assert i not in hashes or digest==hashes[i],p
                row=dict(id=i,L=l,u=u,seed=s,path=str(p.relative_to(ROOT)),hash=digest)
                (plan if prod else bench).append(row)
                for phase,key,k,pm in [('init',i,0,None)]+[('jump',x['run'],int(x['k'])-1,float(x['Pm'])) for x in data]:
                    a=refs.pop(key) if prod else None
                    if a is not None: assert (a['phase'],a['id'],int(a['L']),int(a['u']))==(phase,i,l,u)
                    anchor(mass[key],key,k,l*l,a,pm)
            inventory_rows.append(dict(L=l,q=f'{u/10000:.4f}',u=u,available=len(batch)*10,graphs=len(batch),
                                       source=ref['source'],selected_graphs=10,anchors=110,complete_reused=0,
                                       replay=100,supplement=0,new_independent=0,benchmark_excluded=int(u==550)))
    assert len(plan)==150 and len(bench)==5 and not refs
    assert len({r['hash'] for r in plan+bench})==155
    for name,data in [('plan',plan),('bench_plan',bench),('inventory',inventory_rows)]:
        target=O/(name+'.csv')
        if prepare: preserve(target,csv_bytes(data))
        assert target.read_bytes()==csv_bytes(data),target
    proof=dict(edge38=H.name,selection='lexicographic first 10 available IDs in each (L,u), all 10 runs; benchmark=11th block, run 0, u=550 only',
               candidate_runs=sum(r['available'] for r in inventory_rows),selected=1500,anchors=1650,
               order='seed replay required; curves are aggregate, before.bin is one snapshot only',
               seed_audit='all graph ranges [seed,seed+99] disjoint; all candidate stats run IDs, five seed streams checked',
               original={str(p.relative_to(ROOT)):sha(p) for p in [*INDEX,HI/'anchors.csv',HI/'inventory.csv',HI/'plan.csv',H/'seal-recovery01.json']},
               local=files,CRC='selected archive CRC deferred until gate')
    if prepare: preserve(O/'sources40.json',json.dumps(proof,ensure_ascii=False,indent=2).encode('utf8'))
    assert js(O/'sources40.json')==proof
    return list(rows(O/'plan.csv'))

def verify_sources():
    """Call only after release. Check all selected ZIP members and one real record per comparison size/q."""
    plan=inventory(False)
    from measure40 import check_record,readfile
    prior=list(rows(HI/'plan.csv'))
    audits=[]
    for l in LS:
        for u in (500,600):
            x=next(v for v in prior if int(v['u'])==u and int(v['L'])==l)
            d=readfile(next(H.glob('03_*'))/(x['id']+'_0.json.gz'))
            assert d['origin']=='production'
            check_record(d,x,0)
            audits.append(d['run'])
    (O/'preflight').mkdir(exist_ok=True)
    proof=dict(production_archives_crc=150,benchmark_archives_crc=5,anchors=1650,checked_edge38_runs=audits,
               plan=sha(O/'plan.csv'),source=sha(O/'sources40.json'))
    preserve(O/'preflight/source_crc.json',json.dumps(proof,indent=2).encode('utf8'))
    return plan

if __name__=='__main__':
    assert ctypes.windll.kernel32.SetPriorityClass(ctypes.c_void_p(-1),64)
    print(len(inventory(True)), 'planned blocks; no replay, benchmark or full CRC')
