from compute import *
import matplotlib as mpl
mpl.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import MaxNLocator
mpl.rcParams.update({'font.family':'STIXGeneral','mathtext.fontset':'cm','font.size':14,'pdf.fonttype':42,'axes.linewidth':.85,'xtick.direction':'in','ytick.direction':'in','xtick.top':True,'ytick.right':True,'xtick.minor.visible':True,'ytick.minor.visible':True})
colors=['#037991','#4267ac','black','#812095','#e05019','#c59100']
styles=[(0,(5,1,1,1,1,1)),(0,(2,1)),'-','--',':','-.']
hist=read(out/'hist.csv');stats=read(out/'summary.csv')
groups={k:b for k,b in hist.groupby(['q','side','var','mode','bins'])}
plots=out/'plots';index=[];deck=[];widths=[]
for d in ['paper','labeled']:(plots/d).mkdir(exist_ok=True,parents=True)
def canvas(rows):
 f,axes=plt.subplots(rows,2,figsize=(9.6,3.95*rows+.45),squeeze=False)
 f.subplots_adjust(left=.094,right=.975,bottom=.70/f.get_figheight(),top=1-.55/f.get_figheight(),wspace=.255,hspace=.44)
 return f,axes.flatten()
def save(f,tag,title):
 index.append([tag,title,len(f.axes)])
 if '--width-only' in sys.argv and not tag.startswith('width_'):
    plt.close(f);return
 if tag.startswith('width_'):
    from matplotlib.ticker import NullFormatter,FuncFormatter
    f.subplots_adjust(left=.135,right=.965,wspace=.52)
    for ax in f.axes[:2]:
        ax.yaxis.set_minor_formatter(NullFormatter())
        ax.yaxis.set_major_locator(mpl.ticker.FixedLocator(np.geomspace(*ax.get_ylim(),7)[1:-1]))
        ax.yaxis.set_major_formatter(FuncFormatter(lambda v,_:f'{v:.4g}'))
        ax.tick_params(axis='y',labelsize=11)
 for variant in ['paper','labeled']:
    if variant=='labeled':f.suptitle(title,y=1-.065/f.get_figheight(),fontsize=14)
    for ext in ['pdf','png']:f.savefig(plots/variant/(tag+'.'+ext),dpi=300)
 plt.close(f)
def letter(ax,i):ax.text(-.19,1.03,'('+chr(97+i)+')',transform=ax.transAxes,fontsize=15)
def panel(ax,i,q,side,var,mode,bins=30,zoom=False):
 t=groups[q,side,var,mode,bins];letter(ax,i)
 lo=t.left.min();hi=t.right.max();span=hi-lo
 series=[]
 for l,a in t.groupby('L'):
    j=L.index(l);e=np.r_[a.left.values,a.right.values[-1]];y=a.density.values
    assert abs(np.diff(e)@y-1)<1e-10 and np.allclose(a.right,e[1:])
    ax.stairs(y,e,label=r'$N=2^{'+str(10+2*j)+'}$',color=colors[j],linestyle=styles[j],lw=1.85)
    series.append(dict(L=int(l),x=np.repeat(e,2).tolist(),y=np.r_[0,np.repeat(y,2),0].tolist()))
 ax.set_xlim(max(0,lo-.03*span),hi+.04*span);ax.set_ylim(0,t.density.max()*1.14)
 if zoom:
    a=stats[(stats.q==q)&(stats.side==side)&(stats['var']==var)&(stats['mode']==mode)&(stats.L>=128)]
    ax.set_xlim(max(0,a.p05.min()-.1*(a.p95.max()-a.p05.min())),a.p95.max()*1.1)
 ax.xaxis.set_major_locator(MaxNLocator(5));ax.yaxis.set_major_locator(MaxNLocator(5))
 ax.set_ylabel('density');power=r'N^{\beta/\bar{\nu}}' if var=='P' else r'N^{-\gamma/\bar{\nu}}'
 ax.set_xlabel('$'+var+'_c(N)'+('' if mode=='raw' else r'\,'+power)+'$',fontsize=16)
 if i%2==0:
    leg=ax.legend(loc='best',fontsize=10.5,facecolor='white',framealpha=1,edgecolor='.85',ncol=2 if len(series)>4 else 1,borderpad=.3,labelspacing=.2)
    # Keep legend off the data even for central or right-hand peaks.
    f=ax.figure;ren=f.canvas.get_renderer();bb=leg.get_window_extent(ren).transformed(ax.transData.inverted())
    if any(max([0]+[b for a,b in zip(s['x'],s['y']) if bb.x0<=a<=bb.x1])>=bb.y0 for s in series):
        leg.remove();ax.set_ylim(0,t.density.max()*1.52)
        ax.legend(loc='upper right',ncol=2 if len(series)==4 else 3,fontsize=10,facecolor='white',framealpha=1,borderpad=.2,labelspacing=.15)
 return series
for q in Q:
 for side in 'mp':
    key=f'q{q:g}_{side}';title=f'q = {q:g}     |     '+('Before' if side=='m' else 'After')+' the largest single-edge drop'
    for mode in 'ABCD':
        for bins in ([30,20,40,60] if mode=='B' else [30]):
            f,axes=canvas(1)
            for i,var in enumerate('PS'):
                series=panel(axes[i],i,q,side,var,mode,bins)
                if mode=='B' and bins==30:deck.append(dict(q=q,side=side,var=var,series=series))
            save(f,f'{mode}_{key}_{bins}',title+f'     |     {mode}, {bins} bins')
    for alt in ['raw']+(['ER'] if q==1 else ['H'] if q<=.07 else []):
        f,axes=canvas(2)
        pairs=[('P','raw'),('P','B'),('S','raw'),('S','B')] if alt=='raw' else [(v,m) for m in ['B',alt] for v in 'PS']
        for i,(var,mode) in enumerate(pairs):panel(axes[i],i,q,side,var,mode)
        save(f,alt+'_'+key,title+'     |     '+dict(raw='Left: original     Right: scaled',ER='Top: B     Bottom: (0.21, 0.55)',H='Top: B     Bottom: (0, 1)')[alt])
    f,axes=canvas(2)
    for i,v in enumerate('PS'):
        t=stats[(stats.q==q)&(stats.side==side)&(stats['var']==v)]
        a=t[t['mode']=='raw'];b=t[t['mode']=='B'];l=a.L.values
        ex=np.log(b.factor.iloc[-1]/b.factor.iloc[0])/np.log(b.N.iloc[-1]/b.N.iloc[0])
        factor=a.N.values.astype(float)**ex;ref=a.sd.iloc[2]*factor[2]/factor
        widths.append(pd.DataFrame(dict(q=q,side=side,var=v,L=l,N=a.N.values,sd=a.sd.values,reference=ref,scaled=a.sd.values*factor)))
        ax=axes[i];ax.loglog(a.N,a.sd,'ko-',lw=1.4,ms=5);ax.loglog(a.N,ref,'--',color='#9c3376',label=r'$N^{'+f'{-ex:.4f}'+'}$')
        ax.legend(fontsize=11);ax.set_ylabel(r'$\sigma('+v+'_c)$')
        ax=axes[i+2];ax.semilogx(a.N,a.sd*factor,'ko-',lw=1.4,ms=5)
        ax.set_ylabel(r'$\sigma('+v+r'_c)\,N^{'+f'{ex:.4f}'+'}$')
    for i,ax in enumerate(axes):letter(ax,i);ax.set_xlabel('$N$')
    save(f,'width_'+key,title+'     |     Standard deviations, B exponents')
 print(q,flush=True)
pd.DataFrame(index,columns=['file','caption','panels']).to_csv(out/'index.csv',index=False)
pd.concat(widths).to_csv(out/'sd_plot.csv',index=False)
(out/'charts.json').write_text(json.dumps(deck))
