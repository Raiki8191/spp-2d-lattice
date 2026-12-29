"""Run from repository root. Archive verification precedes integration."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
from design import BASE,Path
import pandas as pd,numpy as np,itertools,sys
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from launch import require
D=Path('output/dec22-fss')
K=['P_minus','S_minus','P_plus','S_plus','J','r_minus','width','r_plus']
H=['ell','F0','D_short_gcc','D_lattice']
LL=[128,256,512,1024]
def save(x,path):pd.DataFrame(x).to_csv(path,index=False,na_rep='NA',encoding='utf-8-sig')
def interval(x):
 if not np.isfinite(x).all():return np.nan,np.nan
 return np.quantile(x,[.025,.975])
def calculate(data,keys,extra=False):
 groups=data.groupby('graph_id')
 size=groups.size().values
 a=groups[keys].mean().to_numpy(copy=True)
 a[:,data[keys].isna().any().values]=np.nan
 n=len(a);z=np.zeros((10001,len(keys)));z[0]=a.mean(0)
 rng=np.random.default_rng([20261222,int(round(data.q.iloc[0]*1e6)),int(data.L.iloc[0])])
 for r in np.unique(size):
  b=a[size==r];k=len(b)
  for i in range(1,10001,100):
   idx=rng.integers(k,size=(100,k))+np.arange(100)[:,None]*k
   z[i:i+100]+=np.bincount(idx.ravel(),minlength=100*k).reshape(100,k)@b/n
 if not extra:z[:,6]=np.sqrt(np.maximum(0,z[:,6]-z[:,5]**2))
 return z
def process(v,h,out):
 out.mkdir()
 v=v.copy();v['width']=v.r_minus**2
 for t in [v,h]:
  require(not t.duplicated(['graph_id','repeat']).any(),'duplicate trial')
  require(t.groupby('graph_id').q.nunique().max()==1 and t.groupby('graph_id').L.nunique().max()==1,'shared seed')
 stats={};means=[];fits=[];dif=[];stored={}
 for what,t,cols in [('event',v,K),('distance',h,H)]:
  for (q,l),s in t.groupby(['q','L']):
   if s.graph_id.nunique()<2:continue
   z=calculate(s,cols,what=='distance');stats[what,q,l]=z
   row=dict(q=q,L=l,N=l*l,kind=what,trials=len(s),graphs=s.graph_id.nunique() if q else 1)
   for i,name in enumerate(cols):
    y=z[:,i]
    row[name]=y[0];row[name+'_se']=np.std(y[1:],ddof=1);row[name+'_lo'],row[name+'_hi']=interval(y[1:])
    row[name+'_valid']=s[name].count()
   means.append(row)
  for q in sorted(t.q.unique()):
   sizes=sorted(l for k,x,l in stats if k==what and x==q)
   ranges=[('common4',LL),('available',sizes)]
   ranges.extend((f'min{l}',[a for a in sizes if a>=l]) for l in LL[1:])
   ranges.extend(('adjacent',[i,j]) for i,j in zip(sizes,sizes[1:]) if j==2*i)
   if what=='distance':
    for i,j in itertools.combinations(sizes,2):
     y=stats[what,q,j][:,1]-stats[what,q,i][:,1]
     dif.append([q,i,j,y[0],*interval(y[1:])])
   for scope,ll in ranges:
    if len(ll)<2 or not set(ll)<=set(sizes):continue
    x=np.log(ll);x-=x.mean()
    z=np.array([stats[what,q,l] for l in ll])
    if what=='event':
     y=z[:,:,[0,1,2,3,4,6]]
     if not (y>0).all():raise ValueError('nonpositive event statistic')
     b=np.einsum('l,lij->ij',x,np.log(y))/(2*(x@x))
     b*=np.array([-1,1,-1,1,-1,-1])
     b=np.column_stack([b,2*b[:,0]+b[:,1]])
     names=['b_minus','g_minus','b_plus','g_plus','alpha_jump','w','2b_minus+g_minus']
    else:
     b=(x@np.log(z[:,:,0])/(x@x))[:,None];names=['d_eff']
    for name,y in zip(names,b.T):
     lo,hi=interval(y[1:])
     require(lo<=y[0]<=hi,(q,ll,name,y[0],lo,hi))
     fits.append([q,scope,'/'.join(map(str,ll)),len(ll),name,y[0],lo,hi])
     if scope=='common4':stored[q,name]=y
 means=pd.DataFrame(means)
 save(means,out/'means.csv');save(pd.DataFrame(fits,columns='q scope sizes points metric estimate lo hi'.split()),out/'fits.csv')
 save(pd.DataFrame(dif,columns='q L1 L2 F0_2_minus_1 lo hi'.split()),out/'F0_changes.csv')
 cmp=[]
 for (q,k),y in stored.items():
  for r in [.06,.07]:
   if (q,r) in [(.05,.06),(.06,.07)] and (r,k) in stored:
    x=stored[r,k]-y;cmp.append([q,r,k,x[0],*interval(x[1:])])
 save(pd.DataFrame(cmp,columns='q1 q2 metric diff lo hi'.split()),out/'contrasts.csv')
 d=means[means.kind=='distance'].copy()
 d['ell_over_L']=d.ell/d.L;d['one_minus_F0']=1-d.F0
 save(d,out/'distance.csv')
 for x,y in [('L','ell'),('N','ell'),('L','ell_over_L'),('q','ell'),('q','ell_over_L'),('L','F0'),('q','F0'),('q','one_minus_F0')]:
  by='q' if x!='q' else 'L'
  fig,ax=plt.subplots(figsize=(10,5))
  for k,g in d.groupby(by):
   g=g.sort_values(x)
   ax.plot(g[x],g[y],'o-',label=f'{by} = {k:g}',lw=1.2,ms=4)
  if x=='q':ax.set_xscale('symlog',linthresh=.1);ax.set_xticks([0,.025,.05,.075,.1,1],['0','.025','.05','.075','.10','1'])
  else:ax.set_xscale('log',base=2)
  ax.legend(bbox_to_anchor=(1,1),loc='upper left',fontsize=8);ax.grid(alpha=.2);ax.set(xlabel=x,ylabel=y)
  fig.tight_layout()
  for ext in ['png','pdf']:fig.savefig(out/f'{x}_{y}.{ext}',dpi=160)
  plt.close(fig)
 grid=np.linspace(0,1,41);bins=[]
 fig,axes=plt.subplots(4,4,figsize=(15,11),sharex=True,sharey=True)
 for ax,(q,g) in zip(axes.flat,h.groupby('q')):
  ax.set_title(f'q = {q:g}')
  for l,s in g.groupby('L'):
   weights=1/s.groupby('graph_id').F0.transform('size')/s.graph_id.nunique()
   mass=np.histogram(s.F0,grid,weights=weights)[0]
   ax.stairs(mass,grid,label=str(l));bins.extend([[q,l,u,w,p] for u,w,p in zip(grid,grid[1:],mass)])
  ax.legend(fontsize=6)
 for ax in list(axes.flat)[h.q.nunique():]:ax.axis('off')
 fig.supxlabel('F0');fig.supylabel('Probability per bin');fig.tight_layout()
 for ext in ['png','pdf']:fig.savefig(out/('distribution.'+ext),dpi=150)
 plt.close(fig)
 save(pd.DataFrame(bins,columns='q L left right probability'.split()),out/'distribution.csv')
def baseline():
 a=pd.read_csv(D/'events.csv.gz',dtype={'graph_id':str},low_memory=False,float_precision='round_trip')
 a=a[a.used&a.L.isin(LL)].copy()
 h=pd.read_csv(BASE/'full/measured.csv',dtype={'graph_id':str})
 return a,h
def append(v,h,r):
 r=r.copy();r['q']=r.q.astype(float)
 require((r.N==r.L**2).all() and (r.C==r.N).all() and (r.M==2*r.N).all(),'model')
 require(not r.run_id.duplicated().any() and r.spp_seed.is_unique and r.path_seed.is_unique,'id')
 require(not set(zip(r.q,r.L))&set(zip(v.q,v.L)),'condition overlap')
 r['graph_id']='new22-'+r.graph_seed.astype(str);r['repeat']=r.run_id%10
 r=r.rename(columns={'delta_P_max':'J','ell_before':'ell','V0_fraction':'F0',**{k+'_'+u:k+'_'+w for k in 'PSr' for u,w in [('before','minus'),('after','plus')]}})
 return pd.concat([v,r],ignore_index=True),pd.concat([h,r],ignore_index=True)
def combined(out,base):
 v,h=baseline()
 process(v,h,out/'before')
 v,h=append(v,h,pd.read_csv(out/'runs.csv',float_precision='round_trip'))
 process(v,h,out/'after')
if __name__=='__main__':process(*baseline(),BASE/sys.argv[1])
