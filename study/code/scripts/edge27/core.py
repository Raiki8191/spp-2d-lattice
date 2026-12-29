from pathlib import Path
import time,datetime as dt,os,sys,hashlib,json,csv,zipfile,subprocess as sp,shutil,ctypes,uuid
from collections import Counter,defaultdict
if not __debug__: raise RuntimeError("assertions required")
os.chdir(Path(__file__).resolve().parents[2])
os.environ.update(OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',OMP_NUM_THREADS='1')
sys.dont_write_bytecode=True
sys.path.insert(0,'scripts/edgeplus')
import launch as prev
old=prev.old
import numpy as np,pandas as pd
D=Path('output/edge27-volume/20261227-010649')
S=Path('scripts/edge27')
P=D/'production'
C=D/'classes'
for p in [D,P,C,D/'test',D/'ref']:p.mkdir(exist_ok=True,parents=True)
t0=dt.datetime.fromisoformat('2026-12-27T01:06:49+09:00').timestamp()
def stamp(t):return dt.datetime.fromtimestamp(t,dt.timezone(dt.timedelta(hours=9))).isoformat(timespec='seconds')
end=t0+19*3600
deadline=t0+86400
Q=[round(q*10000) for q in old.Q]
focus=[0,500,800,1000,10000]
def atomic(p,x):
 tmp=p.with_suffix('.'+uuid.uuid4().hex+'.tmp')
 tmp.write_text(json.dumps(x,indent=2,ensure_ascii=False),encoding='utf8')
 os.replace(tmp,p)
def mem():
 a=(ctypes.c_ulonglong*8)();a[0]=64
 assert ctypes.windll.kernel32.GlobalMemoryStatusEx(a)
 return dict(physical=a[1],free=a[2],commitLimit=a[3],commitFree=a[4],disk=shutil.disk_usage('.').free,cores=os.cpu_count())
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def legacy():
 return {j[0]:j for j in [*old.plan(),*prev.jobs()] if j[0][0]=='E' or j[1]==512}
def path(i):return (P if i.startswith('W') else (prev.d if i.startswith('X') else old.base/'production'))/(i+'.zip')
def read(p,j,verify=True):
 i,l,q,s,n,*_=j
 with zipfile.ZipFile(p) as z:
    if verify:assert z.testzip() is None
    a,b=[list(csv.DictReader(z.read(f+'.csv').decode().splitlines())) for f in ['stats','mass']]
 assert len(a)==n
 expected={}
 if q or i.endswith('_000'):expected[i]=(0,None)
 for h,r in enumerate(a):
    assert r['run']==f'{i}_{h}' and int(r['graph_seed'])==s
    assert [int(r[k+'_seed']) for k in ['pair','path','time','mass','order']]==list(range(s+10*h+1,s+10*h+6))
    k=int(r['k']);m=2*l*l
    assert 1<=k<=m==int(r['removed']) and float(r['rm'])*m==k-1 and int(r['ties'])>0
    assert 0<float(r['Pp'])<float(r['Pm'])<=1 and float(r['Pm'])-float(r['Pp'])==float(r['J'])<=float(r['J_request'])
    assert int(r['accepted'])+int(r['failures'])==int(r['t_end']) and 1<=int(r['position'])<=int(r['length'])
    assert float(r['q_real'])*m==int(r['rewired'])
    expected[r['run']]=(k-1,float(r['Pm'])*l*l)
 seen=set()
 for r in b:
    name=r['run'];k,g=expected[name];M=int(r['G']);K=int(r['sources'])
    assert int(r['k'])==k and (g is None or g==M) and 0<M<=l*l
    ar=np.fromstring(r['shell_cumulative'].replace(':',' '),sep=' ',dtype=np.int64).reshape(-1,2)
    A,V=ar.T
    assert len(A)==int(r['maxdist'])+1 and A[0]==K and min(A)>0 and V[-1]==M*K and np.array_equal(A.cumsum(),V)
    if M>1:assert abs(A@np.arange(len(A),dtype=np.int64)/(K*(M-1))-float(r['ell']))<1e-9
    if not q and not k:
        x=np.arange(1,l//2)
        assert M==l*l and np.all(A[x]==4*x*K) and V[8]==145*K
    cap=int(r.get('cap',K))
    assert (name,cap) not in seen and K==min(cap,M)
    seen.add((name,cap));r['a']=A/K
    if g is None:expected[name]=(k,M)
 caps=[64,128,256] if 'cap' in b[0] else [32,64]
 assert seen=={(name,c if 'cap' in b[0] else min(c,g)) for name,(_,g) in expected.items() for c in caps}
 return a,b
def plan():
 prev.guard();assert prev.fingerprint()==(prev.d/'fingerprint').read_text()
 js=legacy();assert len(js)==9080
 seeds=set();inv=[];cnt=Counter();summary=[]
 for i,l,q,s,n,*_ in [*old.plan(),*prev.jobs()]:
    assert s%100==0 and s not in seeds
    seeds.add(s)
    if i not in js:continue
    p=path(i);a,b=read(p,js[i])
    u=round(q*10000);cnt[l,u]+=n
    inv.append([i,l,u,s,n,digest(p)])
    for r in b:
        if int(r['sources'])==64:
            x=r['a'];summary.append([l,u,'A' if r['run']==i else 'B',*np.pad(x,(0,max(0,129-len(x))))[:129]])
 pd.DataFrame(inv,columns='id L q10000 seed n sha256'.split()).to_csv(D/'inventory.csv',index=False)
 frame=pd.DataFrame(summary,columns=['L','q10000','state',*range(129)])
 rows=[]
 for key,d in frame.groupby(['L','q10000','state']):
    x=d[list(range(129))].mean().values
    for h in [4,8,16,32,64,128]:rows.append([*key,len(d),h,h*x[h]/x[:h+1].sum()])
 pd.DataFrame(rows,columns='L q10000 state n ell DW'.split()).to_csv(D/'baseline.csv',index=False)
 jobs=[]
 for l in [512,1024]:
    for g in range(100 if l==512 else 20):
        for u in Q:
            if l==512 and g<cnt[l,u]//10:continue
            s=271000000000000+100*((19*(l==1024)+Q.index(u))*100+g)
            assert s not in seeds
            seeds.add(s)
            jobs.append([f'W{l}q{u:05}_{g:03}',l,u,s,10,g+1])
 assert len(jobs)==800
 plan=pd.DataFrame(jobs,columns='id L q10000 seed n round'.split())
 plan.to_csv(D/'plan.csv',index=False)
 pd.DataFrame([[i,h,s,s+99,*range(s+10*h+1,s+10*h+6)] for i,l,u,s,n,g in jobs for h in range(n)],columns='id h graph initial pair path clock mass order'.split()).to_csv(D/'seeds.csv',index=False)
 atomic(D/'budget.json',dict(start=stamp(t0),utc=dt.datetime.fromtimestamp(t0,dt.timezone.utc).isoformat(),stop=stamp(end),target=stamp(deadline-3600),deadline=stamp(deadline),workers=6,margin=1.25,git=sp.check_output(['git','rev-parse','HEAD'],text=True).strip(),**mem()))
 print('verified',len(js),len(a),len(jobs),mem())
if __name__=='__main__':plan()
