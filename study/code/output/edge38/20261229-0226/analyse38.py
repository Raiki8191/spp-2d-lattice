from measure import *
import numpy as np,pandas as pd
def design(l,u,n):
 g=n if u==0 else n//10
 rng=np.random.default_rng([3800,l,u])
 return np.repeat(rng.multinomial(g,np.full(g,1/g),2000),n//g,axis=1).astype(float)
def ratio(a,b):
 return np.divide(a,b,out=np.full(np.broadcast_shapes(a.shape,b.shape),np.nan),where=b>0)
def ci(x):
 return np.nanstd(x,axis=0,ddof=1),*np.nanpercentile(x,[2.5,97.5],axis=0)
def shellmatrix(aa):
 a=np.zeros((len(aa),max(len(x['shell']) for x in aa)))
 for i,x in enumerate(aa):a[i,:len(x['shell'])]=np.array(x['shell'])/x['K']
 return a
def calcstats(l,u,name,entries,weights,curves,store,full=True):
 ix=np.array([i for i,a in entries],int);aa=[a for i,a in entries];n=len(aa)
 row=dict(L=l,q=u/10000,site=name,n=n,graphs=len(set(ix//10)) if u else int(n>0),units=len(set(ix//10)) if u else n)
 if not n:return row
 w=weights[:,ix];den=w.sum(1);w=ratio(w,den[:,None])
 row['validDraws']=int((den>0).sum())
 keys=['ell','after','P','G','p','short','shortRate','density','far','Rshort','retained','withEll','withoutEll','V0','degree','localRate','shortG','farG']
 for key in keys:
  x=np.array([v.get(key) for v in aa],float);ok=np.isfinite(x)
  if not ok.any():continue
  b=ratio(w[:,ok]@x[ok],w[:,ok].sum(1));se,lo,hi=ci(b)
  row.update({key:x[ok].mean(),key+'SD':x[ok].std(ddof=1) if ok.sum()>1 else np.nan,key+'SE':se,key+'Lo':lo,key+'Hi':hi,key+'N':ok.sum()})
  if store is not None and key in ('ell','G','Rshort'):store[name+'_'+key]=b
 a=shellmatrix(aa);A=a.mean(0);V=A.cumsum();r=np.arange(len(A));D=r*A/V
 row.update(Dmax=D.max(),rmax=D.argmax(),D8=D[min(len(D)-1,8)] if len(D)>8 else 0,D16=D[16] if len(D)>16 else 0,D32=D[32] if len(D)>32 else 0,sat16=V[min(16,len(V)-1)]/V[-1])
 if not full:return row
 assert abs(V[-1]-row['G'])<1e-6
 twice=np.minimum(2*r,len(r)-1);vol=a.cumsum(1)
 frame=dict(L=l,q=u/10000,site=name,r=r,n=n,support=(a>0).sum(0),graphs=row['graphs'],A=A,V=V,D=D,fraction=V/V[-1],deff=np.log2(V[twice]/V))
 # support all runs to the largest observed distance, with zero shells outside each radius
 best=np.full(len(w),-1.);at=np.zeros(len(w),int)
 for k in ['A','V','D','fraction','deff']:
  for suffix in ['SE','Lo','Hi','SD']:frame[k+suffix]=np.empty(len(A))
 end=w@vol[:,-1]
 for j in range(0,len(A),128):
  sl=slice(j,j+128);z=a[:,sl];v=vol[:,sl];a1=w@z;v1=w@v;d1=r[sl]*a1/v1
  h=np.argmax(d1,1);mx=d1[np.arange(len(w)),h];at[mx>best]=j+h[mx>best];best=np.maximum(mx,best)
  if not j and store is not None:
   for radius in [8,16,32]:
    store[name+'_D'+str(radius)]=d1[:,radius] if radius<d1.shape[1] else np.zeros(len(w))
  for key,b,ind in [('A',a1,z),('V',v1,v),('D',d1,r[sl]*z/v),('fraction',v1/end[:,None],v/vol[:,-1,None]),('deff',np.log2((w@vol[:,twice[sl]])/v1),np.log2(vol[:,twice[sl]]/v))]:
   if np.isfinite(b).all():vals=[b.std(0,ddof=1),*np.percentile(b,[2.5,97.5],axis=0)]
   else:vals=ci(b)
   for suffix,value in zip(['SE','Lo','Hi','SD'],[*vals,ind.std(0,ddof=1) if n>1 else np.nan]):frame[key+suffix][sl]=value
 for k,b in [('Dmax',best),('rmax',np.where(np.isfinite(best),at,np.nan))]:
  for suffix,val in zip(['SE','Lo','Hi'],ci(b)):row[k+suffix]=val
 if store is not None:store[name+'_Dmax']=best
 curves.append(pd.DataFrame(frame))
 return row
def analyse(l,test=None):
 dest=F[10] if test is None else test[0]
 summary=[];sens=[];anchors=[];audit=[];logs=[];mix=[]
 for u in main if test is None else [test[1]['u']]:
  group=[readfile(runpath(x,j)) for x in plan if int(x['L'])==l and int(x['u'])==u for j in range(10)] if test is None else [test[1]]*100
  assert len(group)==100 and (test or len(set(a['run'] for a in group))==100)
  W=design(l,u,100);store={};curves=[];sites=collections.defaultdict(list);subs=collections.defaultdict(list)
  for i,d in enumerate(group):
   getstate=lambda k:d['states'][str(k)]
   base={k:d[k] for k in ['L','q','N','C','id','run','best','bfs','vBFS','seconds']}
   base.update({k:v for k,v in d['old'].items() if k.endswith('_seed')})
   audit.append(base)
   for name,k in d['loc'].items():
    y=getstate(k);sites[name].append((i,y))
    rec=dict(base,site=name,**{key:v for key,v in y.items() if key not in ('shell','A','V','D')})
    if name.startswith('P'):
     target=int(name[1:])/100;err=y['P']-target
     rec.update(targetP=target,error=err,**d['cross'][name])
     for tol in [.01,.02]:
      if abs(err)<=tol+1e-12:subs[name,str(tol)].append((i,y))
     subs[name,'post' if y['after'] else 'pre'].append((i,y))
     subs[name,'cross_'+d['cross'][name]['stage']].append((i,y))
     for side in ['left','right']:subs[name,side].append((i,getstate(d['cross'][name][side])))
    if name.startswith('p'):rec['targetp']=int(name[1:])/1000
    if name.startswith('t'):rec['targetp']=int(name[1:])/100*ref[str(l)]['p0']
    logs.append(rec)
   for name,c in d['cross'].items():
    if 'left' not in c:logs.append(dict(base,site=name,**c))
  for name in ['init','jump']+['P'+str(p) for p in Ptargets]+['p'+str(p) for p in pt]+['t'+str(p) for p in rt]:
   row=calcstats(l,u,name,sites[name],W,curves,store)
   summary.append(row)
   if name.startswith('P'):
    for sub in ['0.01','0.02','pre','post','cross_before','cross_after','cross_jump','left','right']:
     v=calcstats(l,u,name,subs[name,sub],W,curves,None,False)
     sens.append(dict(v,subset=sub))
  np.savez_compressed(dest/f'draws{l}_{u}.npz',**store)
  pd.concat(curves).to_csv(dest/f'curves{l}_{u}.csv.gz',index=False,float_format='%.10g')
  print(l,u,flush=True)
 if test is None:
  for u in extra:
   w=design(l,u,100);curves=[]
   for phase in ['init','jump']:
    aa=[]
    for x in rows(F[2]/'anchors.csv'):
     if int(x['u'])==u and int(x['L'])==l and x['phase']==phase:
      aa+=[dict(G=int(x['G']),ell=float(x['ell']),K=64,shell=list(map(int,x['shell'].split())))]*(10 if phase=='init' else 1)
    assert len(aa)==100
    anchors.append(calcstats(l,u,phase,list(enumerate(aa)),w,curves,None))
   pd.concat(curves).to_csv(dest/f'curves{l}_{u}.csv.gz',index=False,float_format='%.10g')
 for k,data in [('summary',summary),('sensitivity',sens),('anchors',anchors),('audit',audit),('locations',logs)]:
  pd.DataFrame(data).to_csv(dest/f'{k}{l}.csv',index=False)
if __name__=='__main__':analyse(int(sys.argv[1]))
