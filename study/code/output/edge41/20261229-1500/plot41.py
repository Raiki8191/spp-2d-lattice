"""Reproduce edge41 figures using the exported summary.csv alone."""
import os,csv
from pathlib import Path
from tempfile import TemporaryDirectory

US=(0,100,200,300,400,500,525,550,575,600,700,1000,10000)
KEY=('init','P90','P80','P70','P60','P50')
COLORS=('#101820','#2673b5','#42a899','#775b96','#ad7940','#da3a2e',
        '#2367B4','#8C3BA2','#C07808','#007d44','#963db2','#d68504','#4958cf')
LTYPE=('-', (0,(4,1.4)),(0,(2,1)),(0,(4,1,1,1)))
SPECIAL={525:(0,(3,1,1,1)),550:(0,(1,1)),575:(0,(5,1,1,1,1,1))}
LS=dict(zip([x for x in US if x not in SPECIAL],LTYPE*3))|SPECIAL
COLOR=dict(zip(US,COLORS))
MAIN=('#0F334D','#2575AD','#3E957C','#C49219','#BD482E','#7B49A0')
DPI=330
STYLE={'font.family':'Meiryo','mathtext.fontset':'stix','font.size':11,'lines.scale_dashes':False,
       'axes.spines.top':False,'axes.spines.right':False,'axes.unicode_minus':False,
       'axes.edgecolor':'#8396A8','axes.linewidth':.7,'axes.labelcolor':'#1A374B',
       'axes.labelpad':6,'axes.titlecolor':'#18334A','xtick.color':'#385167','ytick.color':'#385167',
       'xtick.labelsize':10,'ytick.labelsize':10,'xtick.major.size':3,'ytick.major.size':3,
       'figure.facecolor':'white','axes.facecolor':'white','path.simplify':False}


def render(out,fixture=False):
    for var in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS'):
        os.environ[var]='1'
    import numpy as np
    out=Path(out)
    with (out/'summary.csv').open(encoding='utf-8-sig',newline='') as f:
        rows=list(csv.DictReader(f))
    table={(int(r['u']),r['site']):r for r in rows}
    if len(table)!=195 or len(rows)!=195 or set(k[0] for k in table)!=set(US):
        raise ValueError("Missing or duplicate plot inputs")
    folder=out/'figures'
    folder.mkdir(exist_ok=False)
    os.environ['MPLCONFIGDIR']=str(Path(__file__).resolve().parent/'tmp41'/'mpl')
    import matplotlib as mpl
    mpl.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.ticker import NullLocator
    from PIL import Image
    labels={s:'SPP開始前' if s=='init' else f'P = {int(s[1:])/100:.2f}' for s in KEY}
    suffix='（模擬データ）' if fixture else ''
    files=[]
    def save(fig,name):
        path=folder/(name+'.png')
        fig.savefig(path,dpi=DPI,facecolor='white',bbox_inches='tight',pad_inches=.12)
        plt.close(fig)
        with Image.open(path) as im:
            if min(im.info['dpi'])<320 or min(im.size)<1500:raise ValueError(name)
            im.verify()
        files.append(path.relative_to(out).as_posix())
    def vals(keys):
        return np.array([[float(table[k][v] or 'nan') for k in keys]
                        for v in ['ell','ellLo','ellHi']])
    def single():
        fig,ax=plt.subplots(figsize=(11.7,6.6))
        fig.subplots_adjust(top=.85,bottom=.23,left=.085,right=.97)
        return fig,ax
    def axis(ax,log):
        ax.set_ylabel('最大連結成分内の平均最短経路長'+('（対数）' if log else ''))
        ax.grid(axis='y',color='#DFE7EF',lw=.55)
        ax.set_axisbelow(True)
        ax.margins(y=.10)
        if log:ax.set_yscale('log')
    def qaxis(ax):
        ax.set_xscale('symlog',linthresh=.1)
        ax.set_xticks([0,.025,.05,.075,.10,1],['0','0.025','0.05','0.075','0.10','1'])
        ax.set_xlim(-.004,1.13)
        ax.xaxis.set_minor_locator(NullLocator())
        ax.set_xlabel('張り替え確率 q（0.10まで線形、以降対数）')
    def curve(ax,x,a,color,ls,marker,label):
        z,lo,hi=a
        ax.fill_between(x,lo,hi,color=color,alpha=.095,lw=0)
        line,=ax.plot(x,z,color=color,ls=ls,marker=marker,ms=4.8,mew=.5,mec='white',lw=1.65,label=label)
        np.testing.assert_allclose(line.get_ydata(),z,rtol=0,atol=0,equal_nan=True)
    def head(fig,title,details):
        fig.text(.5,.986,'L = 512　'+title+suffix,fontsize=15,weight='bold',ha='center',va='top',color='#18334A')
        fig.text(.5,.925,details,fontsize=10,ha='center',va='top',color='#385167')
    with mpl.rc_context(STYLE):
        for log in (False,True):
            tag='log' if log else 'linear'
            fig,ax=single()
            head(fig,'最大連結成分率と平均最短経路長','帯は95%信頼区間　◆ はSPP開始前の実測 P')
            ps=(99,95,90,85,80,75,70,65,60,55,50)
            for i,u in enumerate(US):
                ys=vals([(u,'P'+str(p)) for p in ps])
                curve(ax,np.array(ps)/100,ys,COLOR[u],LS[u],('o','s','^','v')[i%4],f'q = {u/10000:.4f}')
                origin=table[u,'init']
                ax.scatter(float(origin['P']),float(origin['ell']),c=COLOR[u],marker='D',s=22,zorder=3)
            ax.set_xlim(1.006,.489)
            ax.set_xticks([1,.95,.9,.85,.8,.75,.7,.65,.6,.55,.5])
            ax.set_xlabel('指定した最大連結成分率 P')
            axis(ax,log)
            fig.legend(frameon=False,ncol=7,loc='lower center',columnspacing=1.2,fontsize=10)
            save(fig,'ell_A_'+tag)
            fig,ax=single()
            head(fig,'指定 P 別の平均最短経路長','帯は95%信頼区間')
            for i,s in enumerate(KEY):
                curve(ax,np.array(US)/1e4,vals([(u,s) for u in US]),MAIN[i],LTYPE[i%4],
                      ('o','s','^','v','P','D')[i],labels[s])
            axis(ax,log);qaxis(ax)
            fig.legend(frameon=False,ncol=6,loc='lower center',columnspacing=1.25,fontsize=10)
            save(fig,'ell_B_'+tag)
            fig,axes=plt.subplots(2,3,figsize=(15.6,8.6))
            fig.subplots_adjust(left=.07,right=.98,bottom=.088,top=.83,wspace=.33,hspace=.51)
            head(fig,'張り替え確率と平均最短経路長','縦線は95%信頼区間　縦軸は各パネルで個別設定')
            for s,ax in zip(KEY,axes.flat):
                a=vals([(u,s) for u in US])
                for i,u in enumerate(US):
                    ax.vlines(u/1e4,a[1,i],a[2,i],lw=1.7,color=COLOR[u])
                    ax.scatter(u/1e4,a[0,i],s=24,c=COLOR[u])
                ax.set_title(labels[s],fontsize=12,pad=6,weight='bold',loc='left')
                axis(ax,log);qaxis(ax)
                ax.tick_params(labelsize=9)
                ax.xaxis.label.set_fontsize(9)
                ax.yaxis.label.set_fontsize(9)
            save(fig,'ell_C_'+tag)
        fine=(500,525,550,575,600)
        fig,axes=plt.subplots(2,3,figsize=(15.6,8.6))
        fig.subplots_adjust(left=.07,right=.98,bottom=.09,top=.83,wspace=.33,hspace=.51)
        head(fig,'変化領域の平均最短経路長','縦線は95%信頼区間　縦軸は各パネルで個別設定')
        for s,ax in zip(KEY,axes.flat):
            y,lo,hi=vals([(u,s) for u in fine])
            xx=np.array(fine)/1e4
            ax.plot(xx,y,color='#8E9FB1',lw=1.2,zorder=1)
            for i,u in enumerate(fine):
                ax.vlines(xx[i],lo[i],hi[i],color=COLOR[u],lw=1.8)
                for end in (lo[i],hi[i]):ax.plot(xx[i],end,marker='_',ms=6,color=COLOR[u])
                ax.scatter(xx[i],y[i],color=COLOR[u],s=23)
            axis(ax,False)
            ax.set_title(labels[s],fontsize=12,pad=6,weight='bold',loc='left')
            ax.set_xticks(xx,[f'{x:.4f}' for x in xx])
            ax.set_xlim(.0492,.0608)
            ax.set_xlabel('張り替え確率 q')
            ax.tick_params(labelsize=9)
            ax.yaxis.label.set_fontsize(9)
        save(fig,'ell_fine_q')
    return files


if __name__=='__main__':
    import sys
    data=Path(sys.argv[1])
    render(data,fixture='preflight' in str(data))
