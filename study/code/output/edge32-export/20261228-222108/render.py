import os, ctypes, json, hashlib, zipfile
from pathlib import Path
assert ctypes.windll.kernel32.SetPriorityClass(ctypes.c_void_p(-1),64)
for k in ['OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS']: os.environ[k]='1'
import pandas as pd, numpy as np, matplotlib as mpl
mpl.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import MaxNLocator
from PIL import Image
out=Path(__file__).resolve().parent
a=Path('output/edge31-audit/20261228-163154')
b=Path('output/edge32-scaling/20261228-165418')
f=b/'FROZEN.json'
meta=json.loads(f.read_bytes())
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
assert sha(f)==json.loads((b/'early_complete.json').read_bytes())['frozen'] and meta['primary']=='C'
for name,h in meta['hashes'].items(): assert sha(b/'locked'/name)==h
def read(p,**kw):return pd.read_csv(p,float_precision='round_trip',**kw)
d=read(a/'original.csv',nrows=35000)
r=read(a/'replay.csv',nrows=21000)
z=d.merge(r,on='run',suffixes=('','_new'),validate='1:1')
assert len(z)==21000 and (z.e_a==z.k-1).all() and (z.e_b==z.k).all()
for c in 'Pm Sm Pp Sp J'.split():assert (z[c]==z['e_'+c]).all()
keys=[p+'_'+x for p in ('inv','rnd') for x in ('Pm','Sm','J')]
cols='run q L graph graph_seed pair_seed path_seed Pm Sm Pp Sp J k'.split()+keys
t=d.merge(z[['run']+keys],on='run',how='left').sort_values('run')[cols]
assert hashlib.sha256(t.to_csv(index=False,float_format='%.17g').encode()).hexdigest()==meta['inputDigest']
ls=[64,128,256,512]
qs=[0,.01,.05,.06,.07,.10,1]
src=d[d.L.isin(ls)][['q','L','run','graph','k','Pm','Sm','J']].sort_values(['q','L','run']).reset_index(drop=True)
src['N']=src.L**2
assert len(src)==28000 and src.run.is_unique
def locked(name):
 x=read(b/'locked'/(name+'.csv'))
 x=x[x.range=='C']
 if 'method' in x:x=x[x.method.isin(['OLS','KS','unit'])]
 return x
fits,scores,pairs=map(locked,['fits','scores','pairs'])
assert (len(fits),len(scores),len(pairs))==(14,42,252)
mpl.rcParams.update({'font.family':'STIXGeneral','mathtext.fontset':'stix','font.size':14,'xtick.direction':'in','ytick.direction':'in','lines.scale_dashes':False})
styles=[('#3866bd',(0,(3,1,1,1,1,1))),('#171717','-'),('#872986',(0,(3,1))),('#da491a',(0,(1,1)))]
hist=[]
sheet=Image.new('RGB',(1380,7*202),'white')
files=[]
for mi,m in enumerate(['OLS','KS','unit']):
 folder=out/('Unit' if mi==2 else m)
 folder.mkdir(exist_ok=True)
 imgs=[]
 for qi,q in enumerate(qs):
  fig,axes=plt.subplots(1,2,figsize=(10.6,4.8))
  fig.subplots_adjust(left=.09,right=.978,bottom=.17,top=.73,wspace=.32)
  fig.suptitle(f'$q = {q:.2f}$',fontsize=20,y=.997)
  for j,v in enumerate('PS'):
   ax=axes[j]
   row=fits[(fits.q==q)&(fits['var']==v)].iloc[0]
   p=row.ols if mi==0 else row.opt
   var=v+'^-'
   symbol=[r'\beta',r'\gamma'][j]+r'/\bar{\nu}^{-}'
   ax.set_title(['(a)','(b)'][j],loc='left',fontsize=16)
   if mi!=2:ax.set_title('$'+symbol+f' = {p:.4f}$',fontsize=16)
   xx={}
   for l in ls:
    idx=(src.L==l)&(src.q==q)
    x=src.loc[idx,v+'m'].values
    assert len(x)==1000
    xx[l]=x/x.mean() if mi==2 else x*(l*l)**(p*(1 if j==0 else -1))
    src.loc[idx,m+'_'+v]=xx[l]
   sub=pairs[(pairs.q==q)&(pairs['var']==v)&(pairs.method==m)]
   assert len(sub)==6
   for h in sub.itertuples():
    u,w=np.sort(xx[h.L]),np.sort(xx[h.upper])
    grid=np.r_[u,w]
    ks=np.max(abs(u.searchsorted(grid,'right')-w.searchsorted(grid,'right')))/1000
    assert ks==h.KS,(q,v,m,h,ks)
   score=scores[(scores.q==q)&(scores['var']==v)&(scores.method==m)].iloc[0]
   assert abs(score.meanKS-sub.KS.mean())<1e-12 and (mi==2 or score.exponent==p)
   edges=np.linspace(min(map(min,xx.values())),max(map(max,xx.values())),31)
   for l,(color,style) in zip(ls,styles):
    counts=np.histogram(xx[l],edges)[0]
    y=counts/1000/np.diff(edges)
    assert counts.sum()==1000 and abs(y@np.diff(edges)-1)<1e-12
    hist.extend((q,m,v,l,i,edges[i],edges[i+1],counts[i],y[i]) for i in range(30))
    ax.stairs(y,edges,color=color,ls=style,lw=1.35,label=f'$L={l}$')
   ax.set_ylabel('density',fontsize=16)
   ax.set_xlabel('$'+var+(r'/\langle '+var+r'\rangle' if mi==2 else ' N^{'+('-' if j else '')+symbol+'}')+'$',fontsize=17)
   ax.set_ylim(bottom=0)
   for axis in (ax.xaxis,ax.yaxis):axis.set_major_locator(MaxNLocator(5))
  fig.legend(*axes[0].get_legend_handles_labels(),loc='upper center',bbox_to_anchor=(.5,.939),ncol=4,frameon=False,fontsize=13)
  path=folder/f'{folder.name}_q{q:.2f}.png'
  fig.savefig(path,dpi=340,bbox_inches='tight',pad_inches=.09)
  plt.close(fig)
  with Image.open(path) as im:
   assert min(im.info['dpi'])>=320
   im.thumbnail((458,200))
   sheet.paste(im,(460*mi,202*qi))
  imgs.append(path)
 files.extend(imgs)
sheet.save(out/'preview.png')
for name,df in [('source',src),('exponents',fits),('scores',scores),('pairs',pairs),('histogram',pd.DataFrame(hist,columns='q method var L bin left right count density'.split()))]:
 path=out/(name+'.csv')
 df.to_csv(path,index=False)
 files.append(path)
def pack(label,items):
 path=out/('DataCollapse_'+label+'.zip')
 with zipfile.ZipFile(path,'x',zipfile.ZIP_DEFLATED) as dest:
  for i in items:dest.write(i,i.name if label!='All' else i.relative_to(out))
  if label=='All':dest.write(f,f.name)
 with zipfile.ZipFile(path) as z:
  assert z.testzip() is None and len(set(z.namelist()))==(27 if label=='All' else 7)
 print(path,path.stat().st_size)
for m in ['OLS','KS','Unit']:pack(m,[x for x in files if x.parent.name==m])
pack('All',files)
