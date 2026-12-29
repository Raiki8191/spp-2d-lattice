from common import *
import numpy as np,pandas as pd,struct,itertools
def read(p):return pd.read_csv(p,float_precision='round_trip')
def opt(X,s):
 n=len(X[0][0]);m=len(X[-1][0])
 data=struct.pack('>iiii',len(X[0]),n,m,s)+np.hstack([np.sort(x,axis=1) for x in X]).astype('>f8').tobytes()
 z=sp.run(java+['Opt37'],input=data,stdout=sp.PIPE,check=True)
 return np.frombuffer(z.stdout,dtype='>i4').reshape(len(X[0]),2)/10000
def ks(x,y):
 u,v=np.sort(x),np.sort(y);w=np.r_[u,v]
 return np.max(abs(u.searchsorted(w,'right')/len(u)-v.searchsorted(w,'right')/len(v)))
def distances(x,p,s):
 z=[v/v.mean() if p is None else v*(l*l)**(p*s) for l,v in zip(sizes[-len(x):],x)]
 return np.mean([ks(a,b) for a,b in itertools.combinations(z,2)])
def slope(x,s,start=0,w=None):
 t=np.log(np.square(sizes[start:]))
 if w is None:w=np.ones(len(t))
 a=t-np.average(t,weights=w)
 return -s*(np.log(x[...,start:])@(w*a))/(w@a**2)
def draw(xs,q,start,end):
 R=10 if q else 1
 blocks=[]
 for l,x in zip(sizes,xs):
  rng=np.random.default_rng([3701,round(q*100),l,start])
  n=len(x)//R
  a=x.reshape(n,R,2)[rng.integers(n,size=(end-start,n))].reshape(end-start,-1,2)
  if not start:a[0]=x
  blocks.append(a)
 out=dict(mean=np.stack([a.mean(1) for a in blocks],1),cv=np.stack([a.std(1,ddof=1)/a.mean(1) for a in blocks],1),qt=np.stack([np.quantile(a,[.1,.25,.5,.75,.9],axis=1).transpose(1,0,2) for a in blocks],2))
 if start<=5000:
  out['best']=np.stack([opt([a[:5001-start,:,j] for a in blocks],s) for j,s in enumerate([1,-1])],2)
 return out
def interval(a):
 lo,hi=np.quantile(a[1:],[.025,.975])
 assert np.isfinite(a).all()
 return dict(est=a[0],lo=lo,hi=hi,reps=len(a)-1,inside=bool(lo<=a[0]<=hi))
def analyse(q,xs,folder,n=10000):
 folder.mkdir(exist_ok=True)
 parts=[]
 for i in range(0,n+1,100):
  f=folder/f'{i}.npz'
  if not f.exists():
   out=draw(xs,q,i,min(i+100,n+1))
   np.savez(folder/'temp.npz',**out);os.replace(folder/'temp.npz',f)
  with np.load(f) as z:parts.append(dict(z))
 boot={k:np.concatenate([a[k] for a in parts if k in a]) for k in parts[0]}
 assert len(boot['best'])==min(n,5000)+1
 fits=[];summary=[];cv=[];compar=[];dct={}
 R=10 if q else 1
 rng=np.random.default_rng([324,round(q*100)])
 folds=[np.repeat(rng.permutation(len(x)//R)%5,R) for x in xs]
 old=read(B/'locked/fits.csv');old=old[(old.q==q)&(old.range=='C')]
 before=read(B/'locked/scores.csv');before=before[(before.q==q)&(before.range=='C')]
 for j,(v,s) in enumerate(zip('PS',[1,-1])):
  xx=[a[:,j] for a in xs];y=boot['mean'][:,:,j]
  w=1/np.var(np.log(y[1:]),axis=0,ddof=1)
  for idx,l in enumerate(sizes):
   for name,val in [('mean',y[:,idx]),('CV',boot['cv'][:,idx,j])]:
    summary.append(dict(q=q,L=l,var=v,stat=name,weight=w[idx],**interval(val)))
   if idx:
    fits.append(dict(q=q,var=v,method='local',span=str(l//2)+'-'+str(l),**interval(-s*np.log(y[:,idx]/y[:,idx-1])/np.log(4))))
  for a,name in enumerate(['C','B']):
   methods={'OLS':slope(y,s,a),'WLS':slope(y,s,a,w[a:]),'KS':boot['best'][:,1-a,j]}
   for h,p in enumerate([.1,.25,.5,.75,.9]):methods['Q'+str(p)]=slope(boot['qt'][:,h,:,j],s,a)
   for m,z in methods.items():
    fits.append(dict(q=q,var=v,method=m,span=name,**interval(z)))
    dct[v,name,m]=z
  for f in range(5):
   train=[x[h!=f] for x,h in zip(xx,folds)];test=[x[h==f] for x,h in zip(xx,folds)]
   best=opt([x[None] for x in train],s)[0]
   for a,name in enumerate(['C','B']):
    for m,p in [('OLS',slope(np.array([x.mean() for x in train]),s,a)),('KS',best[1-a])]:
     cv.append(dict(q=q,var=v,span=name,fold=f,method=m,p=p,meanKS=distances(test[a:],p,s)))
  gen=np.random.default_rng([3702,round(100*q)])
  groups=[[gen.choice(len(x)//R,1000//R,replace=False) for x in xx] for _ in range(100)]
  for m,key in [('OLS','ols'),('KS','opt'),('unit',None)]:
   prev=before[(before['var']==v)&(before.method==m)].iloc[0]
   info={}
   if key:
    z=dct[v,'C',m];p=z[0];t=interval(z);row=old[old['var']==v].iloc[0]
    info=dict(old=row[key],new=p,delta=p-row[key],widthReduction=1-(t['hi']-t['lo'])/(row[key+'_hi']-row[key+'_lo']))
   else:p=None
   equal=[distances([x.reshape(-1,R)[i].ravel() for x,i in zip(xx,g)],p,s) for g in groups]
   compar.append(dict(q=q,var=v,method=m,oldKS=prev.meanKS,newKS=distances(xx,p,s),equal1000=np.mean(equal),sd1000=np.std(equal),**info))
 for name in ['C','B']:
  for m in ['OLS','WLS','KS']:
   fits.append(dict(q=q,var='2beta+gamma',method=m,span=name,**interval(2*dct['P',name,m]+dct['S',name,m])))
 for key,data in [('fits',fits),('shape',summary),('folds',cv),('comparison',compar)]:
  pd.DataFrame(data).to_csv(folder/(key+'.csv'),index=False)
 np.savez(folder/'ols.npz',P=dct['P','C','OLS'],S=dct['S','C','OLS'])
 atomic(folder/'done.json',dict(q=q,n=n))
def arrays(d,q):
 out=[]
 for l in sizes:
  g=d[(d.q==q)&(d.L==l)].sort_values('run')
  assert len(g)==(2000 if l==512 else 5000)
  if q:
   a=g.graph.to_numpy().reshape(-1,10);assert (a==a[:,0,None]).all() and len(set(a[:,0]))==len(a)
  out.append(g[['Pm','Sm']].values)
 return out
if __name__=='__main__':
 u=int(sys.argv[1]);q=u/10000
 analyse(q,arrays(read(O/'all.csv'),q),O/f'boot{u}')

