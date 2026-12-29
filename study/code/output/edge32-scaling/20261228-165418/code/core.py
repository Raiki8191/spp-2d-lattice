import os,sys,time,hashlib,json,zipfile,subprocess,struct,itertools,math
from schedule32 import early,throttle,exclusive
from pathlib import Path
for key in ['OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS','NUMEXPR_NUM_THREADS']:os.environ[key]='1'
import numpy as np,pandas as pd
from scipy.stats import wasserstein_distance
O=Path(__file__).resolve().parents[1]
A=O.parents[1]/'edge31-audit/20261228-163154'
S=O/'code';Q=[0,.01,.05,.06,.07,.10,1.];L=[32,64,128,256,512];R={'B':2,'C':1,'D':0}
V=['P','S'];prob=[.1,.25,.5,.75,.9];B=10000;K=5000
def read(p,**kw):return pd.read_csv(p,float_precision='round_trip',**kw)
def sha(p):
 with open(p,'rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def save(p,data):
 p=O/p;p.parent.mkdir(exist_ok=True,parents=True)
 tmp=p.with_suffix('.writing');pd.DataFrame(data).to_csv(tmp,index=False,encoding='utf-8-sig');os.replace(tmp,p)
def record(p,data):
 p=O/p;tmp=p.with_suffix('.tmp');tmp.write_text(json.dumps(data,indent=2,ensure_ascii=False,default=str),encoding='utf8');os.replace(tmp,p)
def status(step,**kw):
 msg=dict(time=time.strftime('%F %T'),pid=os.getpid(),step=step,**kw);record('early_status.json' if early else 'status.json',msg)
 with open(O/'history.jsonl','a',encoding='utf8') as f:print(json.dumps(msg,ensure_ascii=False),file=f)
def ci(x,key='est'):
 a=x[1:];lo,hi=np.nanquantile(a,[.025,.975]) if np.isfinite(a).any() else (np.nan,np.nan)
 return {key:x[0],key+'_lo':lo,key+'_hi':hi,key+'_invalid':int(np.isnan(a).sum())}
def regress(y,l,sign=1):
 x=np.log(np.square(l));x-=x.mean()
 with np.errstate(divide='ignore',invalid='ignore'):
    z=np.log(y);p=sign*(z@x)/(x@x)
 p[~(y>0).all(axis=1)]=np.nan
 return p
def fixed(q,j):return ([0,1] if q<=.05 else [.21,.55] if q>=.10 else [None,None])[j]
def rng(q,l):return np.random.default_rng([321228,round(q*100),l])
def sample(q,l,n,count,gen):
 r=10 if q else 1
 return (r*gen.integers(n//r,size=(count,n//r,1),dtype=np.int32)+np.arange(r,dtype=np.int32)).reshape(count,n)
def ks(x,y,z=1):
 # sorted observations; ECDF jumps, including ties
 yy=y*z
 if len(x)==len(y):
    idx=np.arange(1,len(x)+1)
    return max(np.max(idx-np.searchsorted(yy,x,'right')),np.max(idx-np.searchsorted(x,yy,'right')))/len(x)
 return max(np.max(np.arange(1,len(x)+1)/len(x)-np.searchsorted(yy,x,'right')/len(y)),np.max(np.arange(1,len(y)+1)/len(y)-np.searchsorted(x,yy,'right')/len(x)))
def metrics(xs):
 pairs=[]
 for i,k in itertools.combinations(range(len(xs)),2):
    x,y=xs[i],xs[k];pairs.append((i,k,ks(x,y),wasserstein_distance(x,y)*2/(x.mean()+y.mean())))
 return pairs
def summarize(p):
 d=np.array(p)[:,2];return dict(meanKS=d.mean(),maxKS=d.max(),medianKS=np.median(d),relW=np.mean(np.array(p)[:,3]))
def optimize(X,sign):
 assert X.shape[1]==5 and (np.diff(X,axis=2)>=0).all()
 data=struct.pack('>iii',len(X),X.shape[2],sign)+X.astype('>f8').tobytes()
 v=subprocess.run(['java','-Xmx96m','-XX:+UseSerialGC','-XX:ActiveProcessorCount=1','-cp',str(O/'early_classes' if early else S),'Search'],input=data,stdout=subprocess.PIPE,check=True,creationflags=subprocess.IDLE_PRIORITY_CLASS if early else 0)
 return np.frombuffer(v.stdout,dtype='>i4').reshape(len(X),3)/10000
def grid(xs,sign):
 cache={};out=[];fits=[]
 def at(t):
    if t not in cache:cache[t]=np.array([round(len(xs[0])*ks(xs[i],xs[j],4.**((j-i)*sign*t/10000))) for i,j in itertools.combinations(range(5),2)])
    return cache[t]
 for name,offset in zip(R,[7,4,0]):
    lo,hi=(-1000,4000) if sign==1 else (3000,12000)
    while True:
        def search(low,high,step):
            ts=np.arange(low,high+1,step,dtype=int);v=np.array([at(int(t))[offset:].sum() for t in ts])
            return ts[v==min(v)],ts,v/((10-offset)*len(xs[0]))
        a,t,d=search(lo,hi,10)
        if a[0]==lo:lo-=1000;continue
        if a[0]==hi:hi+=1000;continue
        b,u,e=search(a[0]-100,a[0]+100,1)
        if b[0]<=lo:lo-=1000;continue
        if b[0]>=hi:hi+=1000;continue
        break
    fits.append(b[0]/10000)
    for phase,ticks,vals in [('coarse',t,d),('fine',u,e)]:
        out.extend(dict(range=name,phase=phase,exp=k/10000,meanKS=y) for k,y in zip(ticks,vals))
 return np.array(fits),out
def test():
 for sign in [1,-1]:
    g=np.random.default_rng(44)
    x=np.stack([np.sort(g.integers(0,25,(4,80)),axis=1)*4.**(-sign*(.14 if sign==1 else .72)*i) for i in range(5)],axis=1)
    fast=optimize(x,sign)
    for y,b in zip(x,fast):
        a,_=grid(y,sign);assert (a==b).all(),(a,b)
    X=np.sort(g.exponential(size=(50,5,1000)),axis=2)*4.**(-sign*(.14 if sign==1 else .72)*np.arange(5))[None,:,None]
    t=time.time();optimize(X,sign);print(sign,'50 synthetic arrays',time.time()-t)
if __name__=='__main__':test()
