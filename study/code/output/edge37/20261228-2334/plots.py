from statistics37 import *
import matplotlib as mpl
mpl.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import MaxNLocator
from PIL import Image
def drawall(src,fits,out):
 ls=sizes
 qs=sorted(src.q.unique())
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
    row=fits[(fits.q==q)&(fits['var']==v)]
    p=row[row.method==m].est.iloc[0] if mi!=2 else None
    var=v+'^-'
    symbol=[r'\beta',r'\gamma'][j]+r'/\bar{\nu}^{-}'
    ax.set_title(['(a)','(b)'][j],loc='left',fontsize=16)
    if mi!=2:ax.set_title('$'+symbol+f' = {p:.4f}$',fontsize=16)
    xx={}
    for l in ls:
     idx=(src.L==l)&(src.q==q)
     x=src.loc[idx,v+'m'].values
     assert len(x)==(2000 if l==512 else 5000)
     xx[l]=x/x.mean() if mi==2 else x*(l*l)**(p*(1 if j==0 else -1))
     src.loc[idx,m+'_'+v]=xx[l]
    edges=np.linspace(min(map(min,xx.values())),max(map(max,xx.values())),31)
    for l,(color,style) in zip(ls,styles):
     counts=np.histogram(xx[l],edges)[0]
     y=counts/len(xx[l])/np.diff(edges)
     assert counts.sum()==len(xx[l]) and abs(y@np.diff(edges)-1)<1e-12
     hist.extend((q,m,v,l,i,edges[i],edges[i+1],counts[i],y[i]) for i in range(30))
     ax.stairs(y,edges,color=color,ls=style,lw=1.35,label=f'$L={l}$')
    ax.set_ylabel('density',fontsize=16)
    ax.set_xlabel('$'+var+(r'/\langle '+var+r'\rangle' if mi==2 else ' N^{'+('-' if j else '')+symbol+'}')+'$',fontsize=17)
    ax.set_ylim(bottom=0)
    for axis in (ax.xaxis,ax.yaxis):axis.set_major_locator(MaxNLocator(5))
   fig.legend(*axes[0].get_legend_handles_labels(),loc='upper center',bbox_to_anchor=(.5,.939),ncol=4,frameon=False,fontsize=13)
   path=folder/f'{folder.name}_q{q:.2f}.png'
   fig.savefig(path,dpi=350,bbox_inches='tight',pad_inches=.09)
   plt.close(fig)
   with Image.open(path) as im:
    assert min(im.info['dpi'])>=340
    im.thumbnail((458,200))
    sheet.paste(im,(460*mi,202*qi))
   imgs.append(path)
  files.extend(imgs)
 sheet.save(out/'preview.png')
 pd.DataFrame(hist,columns="q method var L bin left right count density".split()).to_csv(out/"histogram.csv",index=False)
 src.to_csv(out/"source.csv",index=False)
 assert len(files)==21
 for q in qs:
  fig,ax=plt.subplots(2,2,figsize=(10,7),layout='constrained')
  fig.suptitle(f"q = {q:.2f}")
  for j,v in enumerate("PS"):
   cv=[]
   for l,(color,ls0) in zip(ls,styles):
    x=src.loc[(src.L==l)&(src.q==q),v+'m'].values
    cv.append(np.std(x,ddof=1)/x.mean())
    ax[0,j].step(np.sort(x/x.mean()),np.arange(1,len(x)+1)/len(x),where="post",color=color,ls=ls0,label=f"L={l}")
   ax[0,j].set(xlabel=v+" / mean",ylabel="ECDF")
   ax[1,j].plot(ls,cv,"o-")
   ax[1,j].set(xlabel="L",ylabel="CV",xticks=ls)
  ax[0,0].legend(fontsize=10)
  fig.savefig(out/f"extra_q{q:.2f}.png",dpi=350)
  plt.close(fig)
