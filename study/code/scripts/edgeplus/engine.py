from pathlib import Path
import sys,os,subprocess as sp,time,threading,uuid,csv,concurrent.futures as cf,zipfile,json,hashlib
os.chdir(Path(__file__).resolve().parents[2])
sys.path.insert(0,'scripts/edge25')
import run as old
Q=old.Q
focus=Q[4:12]
C=[0,.045,.05,.0525,.055,.06,.07,1.]
base=Path('output/edgeplus')
src=Path('scripts/edgeplus')
classes=old.base/'classes'
def job(l,q,g,n,tag='X'):
 i=[128,256,512,1024].index(l)*19+Q.index(q)
 seed=262600000000000+{'X':0,'V':100000000,'T':200000000}[tag]+i*100000+g*100
 return (f'{tag}{l}q{round(q*10000):05}_{g:03}',l,q,seed,n,64,'all')
def validate(p,j):
 old.validate(p,j)
 with zipfile.ZipFile(p) as z:
    for r in csv.DictReader(z.read('stats.csv').decode().splitlines()):
        assert int(r['ties'])>0 and float(r['rm'])*2*j[1]**2==int(r['k'])-1
        assert int(r['previous_t'])==int(r['tc'])-1
local=threading.local()
workers=[]
def execute(folder,j):
 name,l,q,seed,n,b,mode=j
 temp=folder/(name+uuid.uuid4().hex+'.part')
 if not hasattr(local,'p'):
    local.p=sp.Popen(['java','-Xmx1800m','-XX:+UseSerialGC','-cp',classes,'spp.Edge'],stdin=sp.PIPE,stdout=sp.PIPE,text=True)
    workers.append(local.p)
 p=local.p
 start=time.monotonic()
 print(name,l,q,seed,n,b,temp,mode,file=p.stdin,flush=True)
 r=p.stdout.readline().split()
 if not r or r[0]!=name:raise RuntimeError(name)
 validate(temp,j)
 dest=folder/(name+'.zip');temp.rename(dest)
 return [name,l,q,n,time.monotonic()-start,*[float(x)/1e9 for x in r[1:6]],int(r[6]),dest.stat().st_size]
def close():
 for p in workers:
    if p.poll() is None:p.stdin.close();p.wait(timeout=30)
 workers.clear()
def bench():
 folder=base/('bench-'+uuid.uuid4().hex[:6]);folder.mkdir()
 with (folder/'times.csv').open('x',newline='') as f:
    w=csv.writer(f);w.writerow('id L q reps seconds spp observe clock mass save peak bytes threads'.split())
    for l,n in [(512,3),(1024,1)]:
        for threads in [6,1]:
            jobs=[job(l,q,1 if threads==6 else 2,n,'V') for q in ([0,.05,.055,.07,1.,.08] if threads==6 else [.055])]
            start=time.monotonic()
            with cf.ThreadPoolExecutor(threads) as pool:
                for r in pool.map(lambda j:execute(folder,j),jobs):w.writerow(r+[threads]);f.flush()
            close()
            print(folder,l,threads,time.monotonic()-start,flush=True)
 (base/'benchmark.txt').write_text(str(folder))
if __name__=='__main__':bench()
