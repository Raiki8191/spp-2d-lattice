from common import *
import numpy as np
O=Path(sys.argv[1]);U=[0,1,5,6,7,10,100];Ls=[32,64,128,256,512,1024]
def key(x):return round(float(x["q"])*100),int(x["L"])
gate=light
import matplotlib as mpl
mpl.use('Agg')
import matplotlib.pyplot as plt
from PIL import Image
mpl.rcParams.update({'font.family':'Meiryo','font.size':12,'axes.labelsize':14,'axes.titlesize':15,'xtick.direction':'in','ytick.direction':'in','axes.linewidth':.9,'path.simplify':False})
P=O/'PNG';P.mkdir(exist_ok=True)
C=['#34476b','#007ac0','#00875d','#db5319','#953db1','#ac8100','#ab365e']
peaks={(*key(x),x['state']):x for x in rows(O/'peaks.csv')}
assert len(peaks)==84
curves=collections.defaultdict(list)
for x in rows(O/'curves.csv.gz'):curves[(*key(x),x['state'])].append([float(x[y]) for y in ['r','A','V','D']])
def plot(mode,u=None):
 gate()
 fig,axs=plt.subplots(1,2,figsize=(13.8,6.25))
 peak=mode=='Dmax'
 fig.subplots_adjust(left=.078,right=.98,top=.80,bottom=.27 if u==0 else .225,wspace=.245)
 fig.suptitle('最大有効次元のサイズ依存性' if peak else f'q = {u/100:.2f}',fontsize=19,y=.986)
 for ax,st,title in zip(axs,'AB',['張り替え直後・SPP開始前','辺単位の最大ジャンプ直前']):
  ax.set_title(title,pad=12)
  if peak:
   for v,c,marker in zip(U,C,'os^DvPX'):
    points=[peaks[v,l,st] for l in Ls];y,lo,hi=np.array([[float(p[k]) for k in ['Dmax','low','high']] for p in points]).T
    ax.vlines(range(6),lo,hi,color=c,lw=1.1)
    ax.plot(range(6),y,color=c,lw=1.55,marker=marker,ms=6,mfc='white',mew=1.4,label=f'q={v/100:.2f}')
   ax.set_xticks(range(6),Ls);ax.margins(y=.1)
   ax.set(xlabel='格子サイズ L',ylabel=r'最大有効次元 $D_{\mathrm{max}}$')
   continue
  if mode in ['A','V']:ax.set_yscale('log')
  if mode in ['D','V']:ax.set_xscale('log')
  xmax=0
  for l,c in zip(Ls,C):
   r,a,v,d=np.array(curves[u,l,st]).T
   y=dict(A=a,V=v,D=d)[mode]
   ax.plot(r,y,color=c,lw=1.4,label=f'L={l}')
   if mode=='D':
    p=peaks[u,l,st];j=int(p['rmax'])-1
    assert abs(y[j]-float(p['Dmax']))<1e-8
    ax.plot(r[j],y[j],'o',ms=6.4,mfc='white',mec=c,mew=1.6,zorder=5)
   xmax=max(xmax,r[-1])
  ax.set(xlabel='距離 r',ylabel=dict(A='平均頂点数 A(r)',V='到達体積 V(r)',D='有効次元 D(r)')[mode])
  if mode=='A':
   ax.set_xlim(-.018*xmax,1.035*xmax)
   ax.xaxis.set_major_locator(mpl.ticker.MaxNLocator(6,integer=True))
  else:ax.set_xlim(.94,1.09*xmax)
  if mode=='D':ax.set_ylim(0,max(2.22 if not u else 0,ax.get_ylim()[1]))
  if u==0:
   r=np.arange(1,xmax+1) if mode=='A' else np.geomspace(1,xmax,1500)
   v=2*r*r+2*r+1
   y=dict(A=4*r,V=v,D=4*r*r/v)[mode]
   label=dict(A='A(r)=4r',V='V(r)=2r²+2r+1',D='D(r)=4r²/(2r²+2r+1)')[mode]
   lo,hi=ax.get_ylim()
   ax.set_ylim(lo,max(hi,min(y[-1]*1.08,hi*1.5)) if mode!='D' else hi)
   ax.plot(r,y,color='black',ls=(0,(3,1.65)),lw=1.65,label='正方格子 '+label+'（無限格子の参考線）',zorder=3)
   if mode=='D':ax.axhline(2,color='#888888',ls=(0,(1,1.65)),lw=1.6,label='漸近値 D=2',zorder=1)
 h,labels=axs[0].get_legend_handles_labels()
 for start,end,height in ([(0,6,.072),(6,None,.004)] if u==0 else [(0,None,.022)]):
  fig.legend(h[start:end],labels[start:end],loc='lower center',ncol=7,frameon=False,bbox_to_anchor=(.5,height),fontsize=11.5 if peak else 12,handlelength=2.2,columnspacing=1.25)
 name='Dmax.png' if peak else f'{mode}_q{u/100:.2f}.png'
 fig.savefig(P/name,dpi=320);plt.close(fig)
 with Image.open(P/name) as im:
  assert min(im.info['dpi'])>300
  im.thumbnail((940,440));return im.convert('RGB')
for mode in ['Dmax','A','V','D']:
 imgs=[plot(mode)] if mode=='Dmax' else [plot(mode,u) for u in U]
 if mode=='Dmax':imgs[0].save(O/'check_Dmax.png');continue
 grid=Image.new('RGB',(1440,4*330),'white')
 for i,im in enumerate(imgs):
  im.thumbnail((720,330));grid.paste(im,(i%2*720,i//2*330))
 grid.save(O/('check_'+mode+'.png'))
with zipfile.ZipFile(O/'Figures22.zip','w',zipfile.ZIP_DEFLATED) as z:
 for p in sorted(P.glob('*.png')):z.write(p,p.name)
with zipfile.ZipFile(O/'Figures22.zip') as z:assert len(z.namelist())==22 and z.testzip()==None
