from common import *
import numpy as np
U=[0,1,5,6,7,10,100];Ls=[32,64,128,256,512,1024]
NBOOT=2000
def key(x):return round(100*float(x['q']),4),int(x['L'])
def old_blocks():
 out=collections.defaultdict(set);runs=set();seeds=set()
 for p in [D/'final-6274f55/trials.csv',Q/'aggregated/measurements.csv.gz']:
  for x in rows(p):
   u,l=key(x)
   if (u==7)!=(p.name=='trials.csv') or u not in U or x['state']!='B' or x.get('cap','64')!='64' or x.get('primary','True')!='True':continue
   i=x.get('id',x.get('run'));s=int(x.get('seed',x.get('pair_seed')))
   assert i not in runs and s not in seeds
   runs.add(i);seeds.add(s);out[int(u),l].add(x['block'])
 assert len(runs)==56070 and len(out)==42 and sum(map(len,out.values()))==5607
 for x in rows(P/'counts.csv'):assert len(out[key(x)])*10==int(list(x.values())[5])
 return out,runs,seeds
def block(ids,u,l):
 data={'A':[],'B':[]}
 for ix,i in enumerate(ids):
  if ix%30==0:light()
  with zipfile.ZipFile(dirs[i[0]]/(i+'.zip')) as z:
   s={x['run']:int(x['k']) for x in csv.DictReader(io.StringIO(z.read('stats.csv').decode()))}
   names=set()
   for x in csv.DictReader(io.StringIO(z.read('mass.csv').decode())):
    if int(x.get('cap',x['sources']))!=64:continue
    j=x['run'];st='A' if j==i else 'B'
    if st=='A' and u==0 and data['A']:continue
    assert j not in names and int(x['k'])==(0 if j==i else s[j]-1)
    names.add(j);K=int(x['sources'])
    a,v=np.fromstring(x['shell_cumulative'].replace(':',' '),sep=' ',dtype=np.int64).reshape(-1,2).T
    assert a[0]==K and np.array_equal(a.cumsum(),v) and v[-1]==int(x['G'])*K
    data[st].append(a/K)
   assert len(s)==10 and set(s)<=names and (not u or i in names)
 for st,Y in data.items():
  x=np.zeros((len(Y),max(map(len,Y))))
  for r,y in zip(x,Y):r[:len(y)]=y
  if st=='B' and u:x=x.reshape(len(ids),10,-1).mean(1)
  assert len(x)==(len(ids) if u else 1 if st=='A' else 10*len(ids))
  yield st,x
def summary(z,n,label,st,u,l):
 # Bootstrap of graph means. The count at r=0 is always one.
 rng=np.random.default_rng(3600000+u*10000+l)
 a=z[:n];w=rng.multinomial(n,np.full(n,1/n),NBOOT).astype(float)/n
 y=a.mean(0);r=np.arange(len(y));v=y.cumsum();d=r*y/v
 top=int(d.argmax());base=dict(q=u/100,L=l,state=st)
 metrics={};bands=[]
 bm=np.full(NBOOT,-1.);br=np.zeros(NBOOT,int)
 def take(name,value,sample):
  lo,hi=np.quantile(sample,[.025,.975],axis=0)
  metrics[name]=value;metrics[name+'_lo']=lo;metrics[name+'_hi']=hi
  metrics[name+'_se']=sample.std(0,ddof=1)
  if np.any(value<lo-1e-8) or np.any(value>hi+1e-8):
   raise ValueError((base,label,name,'point outside CI; inspect before reporting'))
 # chunks bound resident memory even for long distance tails
 for j in range(0,len(r),256):
  if not j:
   acc=np.zeros((NBOOT,1));pieces=[]
  sl=slice(j,j+256)
  h=w@a[:,sl];V=h.cumsum(1)+acc;acc=V[:,[-1]]
  g=r[sl]*h/V
  idx=g.argmax(1);best=g[np.arange(NBOOT),idx];mask=best>bm
  bm[mask]=best[mask];br[mask]=idx[mask]+j
  metrics={}
  for name,y0,bs in [('A',y[sl],h),('V',v[sl],V),('D',d[sl],g)]:take(name,y0,bs)
  pieces.append(metrics)
 curve={k:np.concatenate([p[k] for p in pieces]) for k in pieces[0]}
 metrics={};take('Dmax',d[top],bm)
 metrics.update(rmax=top,r_lo=np.quantile(br,.025),r_hi=np.quantile(br,.975),r_se=br.std(ddof=1),reach_at_peak=v[top]/v[-1],same_r=np.mean(br==top),max_bias=bm.mean()-d[top])
 if u in [5,6,7] and l>=128:
  # Beyond observed diameter cumulative volume stays fixed. Flag saturation.
  aa=np.zeros((n,513));length=min(a.shape[1],513);aa[:,:length]=a[:,:length]
  V=(w@aa).cumsum(1);vv=aa.mean(0).cumsum();rr=np.arange(513)
  g=rr*(w@aa)/V;dd=rr*aa.mean(0)/vv
  eff=np.log2(vv[2:513:2]/vv[1:257]);eb=np.log2(V[:,2:513:2]/V[:,1:257])
  curve_eff=[]
  for i in range(1,257):
   if i>=len(v):break
   curve_eff.append(dict(**base,sample=label,r=i,d_eff=eff[i-1],low=np.quantile(eb[:,i-1],.025),high=np.quantile(eb[:,i-1],.975),reach2r=vv[2*i]/v[-1],saturated=vv[2*i]/v[-1]>.1))
  for i,j in [(16,32),(32,64),(64,128),(128,256),(16,256)]:
   sl=slice(i,j+1);x=dd[sl];b=g[:,sl];e=eff[i-1:j];e0=eb[:,i-1:j]
   eligible=(V[:,j]<=.1*(w@a.sum(1)))
   row=dict(**base,sample=label,left=i,right=j,reach=vv[j]/v[-1],reach2r=vv[2*j]/v[-1],D_unsat=vv[j]<=.1*v[-1],eff_unsat=vv[2*j]<=.1*v[-1],beyond_support=j>=len(v),stable05=np.mean((np.ptp(b,axis=1)<=.05)&eligible))
   for name,t in [('mean',np.mean),('min',np.min),('max',np.max),('span',np.ptp)]:
    row[name]=t(x);row[name+'_lo'],row[name+'_hi']=np.quantile(t(b,axis=1),[.025,.975])
   row['eff_mean']=e.mean();row['eff_lo'],row['eff_hi']=np.quantile(e0.mean(1),[.025,.975])
   bands.append(row)
 else:curve_eff=[]
 return curve,metrics,bands,curve_eff
def improve(a,b):return (1-b/a)*100 if a>1e-12 else ''
def calc(dest,test):
 import itertools
 blocks,runs,seeds=old_blocks()
 new=collections.defaultdict(list)
 if not test:
  sig=js(O/'networks.json');prod=js(O/'production.json')
  for x in plan():
   i=x['id'];p=dirs['Z']/(i+'.zip')
   assert sha(p)==prod[i]['sha256'] and sig[i][0]==prod[i]['graph']
   s,_=check(p,i,1024,x['seed'],True)
   for t in s:
    seed=int(t['pair_seed']);assert seed not in seeds and t['run'] not in runs
    seeds.add(seed);runs.add(t['run'])
   new[key(x)].append(i)
  assert len(runs)==56770
 prior={(*key(x),x['state']):x for x in rows(P/'peaks.csv')}
 peaks=[];intervals=[];eff=[];cnt=[]
 with gzip.open(dest/'curves.csv.gz','wt',encoding='utf8',newline='') as f:
  out=None
  for u,l in itertools.product(U,Ls):
   ids=sorted(blocks[u,l]);n0=len(ids);ids+=new[u,l];n=len(ids)
   if not test and l==1024 and u in [5,6,7]:assert n==50
   cnt.append(dict(q=u/100,L=l,C=l*l,graphs=n if u else 1,reps=10 if u else n*10,old=n0*10,added=(n-n0)*10,histories=n*10,K=64))
   print('aggregate',u,l,n,flush=True)
   for st,z in block(ids,u,l):
    light()
    old,m0,r0,e0=summary(z,n0 if u else len(z),'before',st,u,l)
    assert abs(m0['Dmax']-float(prior[u,l,st]['Dmax']))<1e-9
    assert m0['rmax']==int(prior[u,l,st]['rmax'])
    if n>n0:cur,m,r,e=summary(z,n,'after',st,u,l)
    else:
     cur,m=old,m0
     r=[dict(x,sample='after') for x in r0];e=[dict(x,sample='after') for x in e0]
    intervals+=r0+r;eff+=e0+e
    base=dict(q=u/100,L=l,state=st)
    peaks.append(dict(**base,**m,low=m['Dmax_lo'],high=m['Dmax_hi'],**{k+'_old':v for k,v in m0.items()},delta=m['Dmax']-m0['Dmax'],delta_r=m['rmax']-m0['rmax'],se_gain_pct=improve(m0['Dmax_se'],m['Dmax_se']),width_gain_pct=improve(m0['Dmax_hi']-m0['Dmax_lo'],m['Dmax_hi']-m['Dmax_lo']),r_gain_pct=improve(m0['r_se'],m['r_se'])))
    for j in range(1,len(cur['A'])):
     row=dict(**base,r=j,**{k:v[j] for k,v in cur.items()},**{k+'_old':v[j] for k,v in old.items()})
     for k in 'AVD':
      row['delta_'+k]=cur[k][j]-old[k][j]
      row[k+'_se_gain_pct']=improve(old[k+'_se'][j],cur[k+'_se'][j])
     if out is None:out=csv.DictWriter(f,row);out.writeheader()
     out.writerow(row)
 assert len(cnt)==42 and len(peaks)==84 and sum(x['histories'] for x in cnt)==len(runs)
 for name,x in [('peaks',peaks),('counts',cnt),('plateau',intervals),('d_eff',eff)]:save(dest/(name+'.csv'),x)
if __name__=='__main__':
 from finish import finish
 dest=O/('analysis-'+str(time.time_ns()));dest.mkdir()
 calc(dest,False)
 sp.run([sys.executable,'-B',O/'plots36.py',dest],check=True,creationflags=sp.CREATE_NO_WINDOW)
 finish(dest)
 dest.rename(O/'final')
