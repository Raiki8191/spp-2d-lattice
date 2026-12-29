from core import *
import matplotlib as mpl
mpl.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import MaxNLocator
from PIL import Image
from train import block
mpl.rcParams.update({'font.family':'STIXGeneral','mathtext.fontset':'stix','font.size':13,'xtick.direction':'in','ytick.direction':'in','lines.scale_dashes':False,'axes.spines.top':True})
styles=dict(zip(L+[1024],zip(['#13866c','#3866bd','#171717','#872986','#da491a','#bf8a00'],[(0,(5,1)),(0,(3,1,1,1,1,1)),'-',(0,(3,1)),(0,(1,1)),(0,(4,1,1,1))])))
def start():
 return plt.subplots(1,2,figsize=(10.6,4.5))
def finish(fig,axes,q,p,legend=False):
 fig.subplots_adjust(left=.09,right=.979,bottom=.17,top=.76 if legend else .81,wspace=.32)
 fig.suptitle(f'q = {q:.2f}',y=.994,fontsize=18)
 if legend:fig.legend(*axes[0].get_legend_handles_labels(),loc='upper center',bbox_to_anchor=(.5,.943),ncol=6,frameon=False,fontsize=11)
 for i,ax in enumerate(axes):
    ax.text(-.115,1.03,['(a)','(b)'][i],transform=ax.transAxes,fontsize=14)
    if ax.get_xscale()=='linear' and len(ax.get_xticks())>6:ax.xaxis.set_major_locator(MaxNLocator(5))
    ax.yaxis.set_major_locator(MaxNLocator(5))
 p.parent.mkdir(parents=True,exist_ok=True)
 fig.savefig(p,dpi=320,bbox_inches='tight',pad_inches=.09);plt.close(fig)
 with Image.open(p) as f:assert min(f.info['dpi'])>=300;f.verify()
def plots(d,q,preview=False):
 code=f'q{round(100*q):03}';detail=O/'detail'/code;main=O/'main'/code
 mark=detail/'trained.json'
 reused=mark.exists()
 if preview and reused:return
 if (detail/'done.json').exists():return
 def get(file):
    a=read(O/(file+'.csv'));return a[a.q==q]
 f=get('locked/fits');c=f[f.range=='C'];g=get('locked/grid');local=get('locked/local' if preview else 'all_local');shape=get('locked/shape' if preview else 'all_shape');qt=get('locked/quantile')
 raw={l:block(d,l,q) for l in (L if preview else L+[1024])}
 for name,i in R.items():
    for method in ['OLS','KS','fixed','unit','ECDF']:
        if method in ['fixed','unit','ECDF'] and (name!='C' or (method=='fixed' and fixed(q,0) is None)):continue
        for hold in [False,True]:
            unit=method in ['unit','ECDF']
            if preview and hold:continue
            if not preview and not hold and (unit or reused):continue
            throttle()
            sizes=(L if unit else L[i:])+([1024] if hold else [])
            fig,axes=start()
            for j,(ax,var) in enumerate(zip(axes,V)):
                row=f[(f.range==name)&(f['var']==var)].iloc[0]
                p={'OLS':row.ols,'KS':row.opt,'fixed':fixed(q,j)}.get(method)
                xx=[]
                for l in sizes:
                    a=raw[l][var+'m'].values
                    xx.append(a/a.mean() if unit else a*(l*l)**(p*(1 if j==0 else -1)))
                edges=np.linspace(min(map(min,xx)),max(map(max,xx)),31)
                for l,x in zip(sizes,xx):
                    color,ls=styles[l];look=dict(color=color,ls=ls,lw=1.35,label=f'L={l}')
                    if method=='ECDF':ax.step(np.sort(x),np.arange(1,len(x)+1)/len(x),where='post',**look)
                    else:
                        v=np.histogram(x,edges)[0]/len(x)/np.diff(edges);assert abs(v@np.diff(edges)-1)<1e-12
                        ax.stairs(v,edges,**look)
                ax.set_ylabel('ECDF' if method=='ECDF' else 'density')
                ax.set_xlabel([r'$P^-/\langle P^-\rangle$',r'$S^-/\langle S^-\rangle$'][j] if unit else [r'$P^- N^{b}$',r'$S^- N^{-g}$'][j],fontsize=16)
                ax.set_ylim(bottom=0)
            dest=main if name=='C' and method in ['OLS','KS','unit'] else detail
            finish(fig,axes,q,dest/f'{code}_{name}_{method}_{"validation" if hold else "fit"}.png',True)
 for key,data,y in [('CV',shape,'cv'),('local',local,'est'),('quantile',qt[qt.range=='C'],'est')]:
    if reused and key=='quantile':continue
    throttle()
    fig,axes=start()
    for j,(ax,var) in enumerate(zip(axes,V)):
        h=data[data['var']==var].sort_values('percent' if key=='quantile' else 'L')
        x=h.percent if key=='quantile' else h.L
        ax.vlines(x,h[y+'_lo'],h[y+'_hi'],color='#184d79',lw=1.6)
        ax.plot(x,h[y],'-o',color='#184d79',ms=4)
        if key!='quantile':
            ax.set_xscale('log',base=2);ax.set_xticks(x,[str(k) for k in x])
            if not preview:ax.scatter(x.iloc[-1],h[y].iloc[-1],color='#e95012',zorder=4)
        if key=='quantile':
            ax.axhline(c[c['var']==var].ols.item(),ls='--',color='gray');ax.set_xticks(x)
        ax.set_xlabel(dict(local='L   (L to 2L)',CV='L',quantile='percentile')[key])
        ax.set_ylabel('CV '+var if key=='CV' else ['b','g'][j]+'  '+key)
    finish(fig,axes,q,(detail if preview and key!='quantile' else main)/f'{code}_{key}.png')
 for name in ([] if reused else R):
    for zoom in [0,1]:
        throttle()
        fig,axes=start()
        for j,(ax,var) in enumerate(zip(axes,V)):
            row=f[(f.range==name)&(f['var']==var)].iloc[0]
            h=g[(g.range==name)&(g['var']==var)].sort_values('exp')
            width=max(.025,abs(row.ols-row.opt)*1.5,row.opt_hi-row.opt_lo,row.ols_hi-row.ols_lo)
            if zoom:h=h[(h.exp-row.opt).abs()<=width]
            ax.plot(h.exp,h.meanKS,color='#232323',lw=1,label='mean KS')
            for a,color in [('ols','#175ba0'),('opt','#bc3210')]:
                ax.axvspan(row[a+'_lo'],row[a+'_hi'],alpha=.15,color=color,label=a.upper()+' 95%')
                ax.axvline(row[a],color=color,lw=1.4,label=a.upper())
            if not zoom:ax.axvline(j,color='#398345',ls='--',label='0 / 1')
            ax.set_xlabel(['b','g'][j]);ax.set_ylabel('mean KS')
        finish(fig,axes,q,detail/f'{code}_{name}_objective_{zoom}.png',True)
 record(mark if preview else detail/'done.json',dict(q=q,dpi=320))

