from analysis27 import *
from build import java
import concurrent.futures as cf
def design():
 js={**legacy(),**new()}
 return [(i,j,271000030000000+100*h) for h,(i,j) in enumerate(sorted(js.items())) if round(j[2]*10000) in focus and int(i[-3:])<2]
def run(one):
 i,j,s=one;_,l,q,seed,*_=j
 dest=D/'ref'/(i+'.txt')
 if dest.exists() or not path(i).exists() or time.time()>end-900:return
 t=time.time()
 raw=sp.check_output([*java,'spp.Check27',str(l),str(q),str(seed),'ref',str(s)],text=True)
 assert len(raw.splitlines())==6
 tmp=dest.with_suffix('.part');tmp.write_text(raw);tmp.rename(dest)
 print('reference',i,time.time()-t,flush=True)
def extras():
 with cf.ThreadPoolExecutor(6) as pool:list(pool.map(run,design()))
def summarize(out):
 rows=[]
 for i,j,s in design():
    dest=D/'ref'/(i+'.txt')
    if not dest.exists():continue
    a,b=read(path(i),j)
    sets=defaultdict(dict)
    for line in dest.read_text().splitlines():
        h,seed,ns,data=line.split(',',3)
        for r in data.split('|'):
            cap,_,k,m,_,_,K,d,ell,ar=r.split(',')
            state='A' if k=='0' else 'B'
            if state=='B':assert int(k)==int(a[0]['k'])-1
            x=np.fromstring(ar.replace(':',' '),sep=' ',dtype=np.int64)[::2]
            assert x.sum()==int(m)*int(K)
            if cap=='64' and h=='0':
                if state=='B' or j[2] or i.endswith('_000'):
                    assert any(np.array_equal(z['a'],x/int(K)) and z['run']==(i if state=='A' else i+'_0') and z['sources']==K for z in b)
            sets[state][int(h),int(cap)]=(x/int(K),float(ell),int(K),seed)
    for state,raw in sets.items():
        if state=='A' and not j[2] and not i.endswith('_000'):continue
        n=max(129,max(len(x[0]) for x in raw.values()))
        def dw(t):
            x=raw[t][0];a=np.pad(x,(0,n-len(x)))
            return np.arange(n)*a/a.cumsum()
        p,r=dw((1,512)),dw((2,512))
        for k in [64,128,256]:
            x,d,K,seed=raw[0,k];e=dw((0,k))
            for h in range(1,n):
                rows.append([i,j[1],j[2],state,K,k,h,e[h],p[h],r[h],e[h]-(r[h]+p[h])/2,abs(p[h]-r[h])/2,d,raw[1,512][1],raw[2,512][1],raw[1,512][2],seed,raw[1,512][3],raw[2,512][3]])
 pd.DataFrame(rows,columns='id L q state actual cap ell D ref1 ref2 diff refSE distance distance1 distance2 refK seed seed1 seed2'.split()).to_csv(out/'accuracy.csv.gz',index=False)
if __name__=='__main__':extras()
