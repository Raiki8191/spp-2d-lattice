import os,ctypes,sys,zipfile
from pathlib import Path
ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(),64)
os.environ.update(OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1')
import numpy as np,pandas as pd
import matplotlib as mpl
mpl.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import MaxNLocator,AutoMinorLocator
from PIL import Image
base=Path('output/edge30-collapse/20261228-153011')
dest=Path(__file__).resolve().parents[1]/'image_check'
pics=dest/'PNG';pics.mkdir(parents=True,exist_ok=True)
def read(p):return pd.read_csv(p,float_precision='round_trip')
e=read(base/'B_exponents.csv').query("side=='m' and mode=='B' and Lmin==128 and Lmax==1024")
orig=read('output/edge27-volume/20261227-010649/review27/exponents.csv').query('Lmin==128 and Lmax==1024')
h=read(base/'hist.csv').query("side=='m' and mode=='B' and bins==30")
t=read(base/'sample.csv').query('L>=128 and primary and cap==64')
assert t.run.is_unique and len(t)==22400 and len(h)==1680 and len(e)==14
mpl.rcParams.update({'font.family':'STIXGeneral','mathtext.fontset':'cm','axes.linewidth':.85,'font.size':14,'xtick.direction':'in','ytick.direction':'in','lines.scale_dashes':False,'xtick.major.size':4,'ytick.major.size':4,'xtick.minor.size':2.2,'ytick.minor.size':2.2,'axes.grid':False,'savefig.facecolor':'white'})
styles=['-',(0,(3.3,1.25)),(0,(1.05,1.0)),(0,(4.1,1.15,1.05,1.15))]
colors=['#111111','#82228B','#E44412','#C48D00']
message=['\u5404q\u306b\u304a\u3051\u308b\u30b9\u30b1\u30fc\u30ea\u30f3\u30b0\u306b\u4f7f\u7528\u3057\u305f\u81e8\u754c\u6307\u6570\u306f\u4ee5\u4e0b\u306e\u901a\u308a\u3067\u3059\u3002']
files=[]
for q in [0,.01,.05,.06,.07,.1,1]:
 label='0' if q==0 else f'{q:.2f}'; ex=[]
 fig,axs=plt.subplots(1,2,figsize=(10.4,4.55),dpi=100)
 fig.subplots_adjust(left=.089,right=.982,top=.825,bottom=.18,wspace=.255)
 fig.suptitle(r'$q = '+label+'$',fontsize=20,y=.985)
 for i,(ax,var) in enumerate(zip(axs,'PS')):
    metric=['beta_m','gamma_m'][i]
    exp=e[(e.q==q)&(e.metric==metric)].estimate.item();ex.append(exp)
    assert exp==orig[(orig.q==q)&(orig.metric==metric)].estimate.item()
    sub=h[(h.q==q)&(h['var']==var)]
    curves=[]
    for j,l in enumerate([128,256,512,1024]):
        b=sub[sub.L==l];a=t[(t.q==q)&(t.L==l)]
        v=a[var+'m'].to_numpy()*(l*l)**(exp if not i else -exp)
        edges=np.r_[b.left,b.right.iloc[-1]];y=b.density.to_numpy()
        assert np.array_equal(edges[1:],b.right) and np.array_equal(np.histogram(v,edges)[0],b['count'])
        assert np.allclose(y,b['count']/(len(v)*np.diff(edges)),atol=1e-12,rtol=1e-12)
        assert abs(y@np.diff(edges)-1)<1e-12
        if j:assert np.array_equal(edges,curves[0][0])
        curves.append((edges,y))
        ax.stairs(y,edges,linewidth=1.45,linestyle=styles[j],color=colors[j],label=r'$N=2^{'+str(14+2*j)+'}$',joinstyle='round')
    ax.text(-.117,1.035,['(a)','(b)'][i],fontsize=16,transform=ax.transAxes)
    ax.set_xlabel([r'$P^{-}\,N^{\beta/\bar{\nu}^{-}}$',r'$S^{-}\,N^{-\gamma/\bar{\nu}^{-}}$'][i],fontsize=18,labelpad=2)
    ax.set_ylabel('density',fontsize=16,labelpad=4)
    ax.xaxis.set_major_locator(MaxNLocator(5,steps=[1,1.5,2,2.5,3,4,5,6,8,10]))
    ax.yaxis.set_major_locator(MaxNLocator(5))
    for axis in [ax.xaxis,ax.yaxis]:axis.set_minor_locator(AutoMinorLocator(4))
    span=np.ptp(edges);ax.set_xlim(max(0,edges[0]-.035*span),edges[-1]+.035*span);ax.set_ylim(0,sub.density.max()*1.10)
    if i:
        leg=ax.legend(loc='upper right',handlelength=2,handletextpad=.55,fontsize=12.5,framealpha=1,frameon=True,facecolor='white',edgecolor='#dddddd',labelspacing=.15,borderpad=.4)
        for _ in range(8):
            bb=leg.get_window_extent(fig.canvas.get_renderer()).transformed(ax.transData.inverted())
            peak=max(max(z[x[1:]>=bb.x0-.015*span]) for x,z in curves)
            if peak<bb.y0*.96:break
            ax.set_ylim(0,ax.get_ylim()[1]*1.12)
        else:raise ValueError('legend')
 file=pics/f'DataCollapse_q{round(q*100):03}.png';files.append(file)
 fig.savefig(file,dpi=360,bbox_inches='tight',pad_inches=.075)
 plt.close(fig)
 message.append(f'q = {label}\n\u03b2/\u03bd\u0304\u207b = {ex[0]:.4f}\u3001\u03b3/\u03bd\u0304\u207b = {ex[1]:.4f}')
 with Image.open(file) as im:
    assert min(im.info['dpi'])>=300
    print(file.name,im.size,im.info['dpi'],*(f'{x:.4f}' for x in ex));im.verify()
(dest/'exponents.txt').write_text('\n\n'.join(message),encoding='utf-8-sig')
with zipfile.ZipFile(dest/'DataCollapse.zip','w',zipfile.ZIP_DEFLATED) as z:
 for f in files:z.write(f,f.name)
with zipfile.ZipFile(dest/'DataCollapse.zip') as z:
 assert z.testzip() is None and z.namelist()==[f.name for f in files]
 print(dest.resolve(),len(z.namelist()))
import hashlib
for p in files:
 original=base.parent/'20261228-161713-Fig3'/'PNG'/p.name
 print(p.name,hashlib.sha256(original.read_bytes()).hexdigest(),p.read_bytes()==original.read_bytes())
 assert p.read_bytes()==original.read_bytes()
