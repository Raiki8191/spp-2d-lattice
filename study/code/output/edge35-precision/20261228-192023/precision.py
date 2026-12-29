from pathlib import Path
import os,ctypes,time,sys,collections,csv,gzip,zipfile,io,math,json
for k in ['OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS','NUMEXPR_NUM_THREADS']:os.environ[k]='1'
O=Path(__file__).resolve().parent
os.chdir(O.parents[2])
kernel=ctypes.windll.kernel32
kernel.SetPriorityClass.argtypes=[ctypes.c_void_p,ctypes.c_uint]
assert kernel.SetPriorityClass(ctypes.c_void_p(-1),64),kernel.GetLastError()
def gate():
 while True:
  v=(ctypes.c_ulonglong*8)();v[0]=64
  assert kernel.GlobalMemoryStatusEx(ctypes.byref(v))
  if v[2]>4*2**30 and v[4]>2*2**30:return
  print('memory wait',v[2],v[4],flush=True);time.sleep(20)
gate()
import numpy as np
Q=Path('output/edge29-fractal-q/20261228-135948')
W=Path('output/edge28-watts/20261227-224359')
F=Path('output/edge27-volume/20261227-010649')
T=Q/'aggregated'
R=Path('output/edge34-F3/20261228-173739/theory/staging/counts.csv')
U=[0,1,5,6,7,10,100];Ls=[32,64,128,256,512,1024]
B=2000
def rows(p):
 with (gzip.open if p.suffix=='.gz' else open)(p,'rt',encoding='utf-8-sig') as h:yield from csv.DictReader(h)
def key(x):return round(float(x['q'])*100,4),int(x['L'])
def save(n,arr):
 with (O/(n+'.csv')).open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.DictWriter(f,arr[0]);w.writeheader();w.writerows(arr)
def peak(y):return y.max(-1),y.argmax(-1)
def ci(x):return np.quantile(x,[.025,.975],axis=0)
def D(a):return a*np.arange(a.shape[-1])/a.cumsum(-1)
def dense(xs):
 a=np.zeros((len(xs),max(map(len,xs))))
 for i,x in enumerate(xs):a[i,:len(x)]=x
 return a
def load():
 old=collections.defaultdict(set);new=collections.defaultdict(set);ref=collections.defaultdict(list)
 for p,d in [(F/'final-6274f55/trials.csv',old),(T/'measurements.csv.gz',new)]:
  for x in rows(p):
   u,l=k=key(x)
   if u not in U or x['state']!='B':continue
   if d is old and (x['cap']!='64' or x['primary']!='True'):continue
   d[k].add(x['block'])
 for l in Ls:new[7,l]=old[7,l].copy()
 assert sum(map(len,old.values()))==3640 and sum(map(len,new.values()))==5607
 for x in rows(R):
  k=key(x);assert old[k]<=new[k] and len(new[k])*10==int(list(x.values())[5])
 for ver,p in enumerate([W/'curves64.csv.gz',T/'curves.csv.gz']):
  for x in rows(p):
   u,l=key(x)
   if u not in U:continue
   ref[ver,u,l,x['state']].append(float(x['A']))
 return old,new,ref
def raw(ids,u,l):
 data=collections.defaultdict(dict)
 for idx,i in enumerate(ids):
  if idx%40==0:gate()
  p={'E':Path('output/edge25/production'),'W':F/'production','X':Path('output/edgeplus/production'),'Y':Q/'raw'}[i[0]]/(i+'.zip')
  with zipfile.ZipFile(p) as z:
   S={x['run']:x for x in csv.DictReader(io.StringIO(z.read('stats.csv').decode()))}
   assert len(S)==10
   for x in csv.DictReader(io.StringIO(z.read('mass.csv').decode())):
    cap=int(x.get('cap',x['sources']))
    if cap not in (64,128,256):continue
    j=x['run'];st='A' if j==i else 'B'
    if st=='A' and not u and data[st,cap]:continue
    assert int(x['k'])==(0 if st=='A' else int(S[j]['k'])-1)
    t=np.fromstring(x['shell_cumulative'].replace(':',' '),sep=' ',dtype=np.int64).reshape(-1,2)
    assert (t[:,0].cumsum()==t[:,1]).all() and t[-1,1]==int(x['G'])*int(x['sources'])
    assert j not in data[st,cap]
    data[st,cap][j]=t[:,0]/int(x['sources'])
 return data
def calc():
 old,new,ref=load();peaks=[];bands=[];bfs=[];icc=[];samples=[]
 file=gzip.open(O/'curves.csv.gz','wt',newline='');out=csv.writer(file)
 out.writerow('q L state r A_old A V_old V D_old D lo_old hi_old lo hi delta_lo delta_hi'.split())
 for u in U:
  for l in Ls:
   k=u,l;ids=sorted(old[k])+sorted(new[k]-old[k]);data=raw(ids,u,l)
   print(k,len(ids),flush=True)
   for st in 'AB':
    gate();rng=np.random.default_rng(3500000+10000*u+l)
    keyrow=dict(q=u/100,L=l,state=st)
    names=list(data[st,64])
    fixed=st=='A' and u==0
    rep=10 if st=='B' and u else 1
    n0=1 if fixed else len(old[k])*(10 if st=='B' and not u else 1)
    n=1 if fixed else len(ids)*(10 if st=='B' and not u else 1)
    assert len(names)==n*rep
    if st=='B':assert [s.rsplit('_',1)[0] for s in names]==[i for i in ids for _ in range(10)]
    if st=='A' and u:assert names==ids
    a=dense(list(data[st,64].values()));z=a.reshape(n,rep,-1).mean(1)
    h=z.mean(0);h0=z[:n0].mean(0);d=D(h);d0=D(h0);m,r=peak(d);m0,r0=peak(d0)
    for ver,y in [(0,h0),(0 if u==7 else 1,h)]:
     e=ref[ver,u,l,st];assert len(e)>=len(y) or not np.any(y[len(e):])
     assert np.allclose(e[:len(y)],y[:len(e)],atol=1e-10,rtol=0) and not any(e[len(y):])
    def weights(n):return rng.multinomial(n,np.full(n,1/n),B).astype(float)
    w=weights(n0);w2=weights(n-n0) if n>n0 else None
    full=weights(n) if n>n0 else w
    p=len(h);b=np.empty((B,p));bo=np.empty_like(b) if n>n0 else b
    bp=np.empty_like(b) if n>n0 else b
    for j in range(0,B,100):
     sl=slice(j,j+100);aa=w[sl]@z[:n0]
     bo[sl]=D(aa)
     if n>n0:
      bp[sl]=D(aa+w2[sl]@z[n0:]);b[sl]=D(full[sl]@z)
    lo,hi=ci(b);ol,oh=ci(bo) if n>n0 else (lo,hi)
    dl,dh=ci(bp-bo) if n>n0 else (np.zeros(p),np.zeros(p))
    v=h.cumsum();v0=h0.cumsum()
    for t in range(1,p):
     out.writerow([u/100,l,st,t,*[round(x,10) for x in [h0[t],h[t],v0[t],v[t],d0[t],d[t],ol[t],oh[t],lo[t],hi[t],dl[t],dh[t]]]])
    mx,rx=peak(b);om,orr=peak(bo);delta=bp.max(1)-om
    def desc(m,r,y,g,x):
     return [m,r,*ci(y),*ci(g),y.mean()-m,(y-x[:,r]).mean(),(g==r).mean()]
    vals=desc(m0,r0,om,orr,bo)+desc(m,r,mx,rx,b)
    cols=[nm+suffix for suffix in ['_old',''] for nm in 'Dmax rmax low high r025 r975 bias select_gain same_r'.split()]
    peaks.append(dict(**keyrow,old_units=n0,units=n,**dict(zip(cols,vals)),delta=m-m0,delta_lo=ci(delta)[0],delta_hi=ci(delta)[1],reach_peak=v[r]/v[-1],max_abs_A=max(abs(h-h0)),max_abs_V=max(abs(v-v0)),max_abs_D=max(abs(d-d0)),R_D=abs(d-d0).argmax(),D8=d[8],D8_old=d0[8],D8lo=lo[8],D8hi=hi[8]))
    if n>n0:
     small=D(rng.multinomial(n0,np.full(n,1/n),B)@z)
     for size,bs in [(n0,small),(n,b)]:
      ms,rs=peak(bs)
      samples.append(dict(**keyrow,units=size,sd_max=ms.std(),mean_max=ms.mean(),bias=ms.mean()-m,select_gain=(ms-bs[:,r]).mean(),sd_D8=bs[:,8].std(),sd_r=rs.std()))
     del small
    for left in [4,8,16,32,64,128,256,512]:
     right=2*left
     if right>=p or v[right]>.10*v[-1]:break
     sl=slice(left,right+1);span=np.ptp(d[sl]);ok=np.ptp(b[:,sl],axis=1)<=.15
     reachable=(full@z[:,:right+1].sum(1))<=.10*(full@z.sum(1))
     bands.append(dict(**keyrow,left=left,right=right,mean=d[sl].mean(),span=span,prob=(ok&reachable).mean(),old_span=np.ptp(d0[sl]),old_reach=v0[right]/v0[-1]))
    del b,bo,bp
    if rep==10:
     for t in sorted(set([8,r])):
      influence=(t*a[:,t]-d[t]*a[:,:t+1].sum(1))/v[t];y=influence.reshape(n,10)
      within=y.var(1,ddof=1).mean();between=max(0,y.mean(1).var(ddof=1)-within/10)
      rho=between/(within+between) if within+between else 0
      icc.append(dict(**keyrow,r=t,within=within,between=between,ICC=rho,SE_ratio_double_reps=math.sqrt((1+19*rho)/(2+18*rho))))
    if data[st,256]:
     js=list(data[st,256]);ym=[]
     for cap in [64,128,256]:
      mat=dense(list(data[st,cap].values()) if fixed else [data[st,cap][j] for j in js]);g=D(mat.mean(0))
      if fixed:assert np.array_equal(mat[0],a[0])
      ym.append((g,D(mat)[:,8]))
     refd,y=ym[-1]
     for cap,(g,hx) in zip([64,128],ym):
      bfs.append(dict(**keyrow,cap=cap,N=len(js),delta_D8=g[8]-refd[8],delta_Dmax=g.max()-refd.max(),delta_r=g.argmax()-refd.argmax(),paired_RMS_D8=np.mean((hx-y)**2)**.5))
    del a,z
   del data
   for name,tb in [('peaks',peaks),('plateau',bands),('sampling',samples),('variance',icc),('bfs',bfs)]:
    if tb:save(name,tb)
 file.close()
 print('complete',flush=True)
if __name__=='__main__':calc()
