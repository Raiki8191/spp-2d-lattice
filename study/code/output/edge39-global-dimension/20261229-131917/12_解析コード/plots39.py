"""Edge39. Render from edge39 CSVs only, without importing the live campaigns."""
import os
for key in ('MKL_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'NUMEXPR_NUM_THREADS'):
    os.environ[key] = '1'

import shutil
from pathlib import Path

import matplotlib as mpl
mpl.use('Agg')
from matplotlib import pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.ticker import NullLocator, MaxNLocator
import numpy as np
import pandas as pd
from PIL import Image

SIZES = [64, 128, 256, 512, 1024]
MID = np.sqrt(np.array(SIZES[:-1])*SIZES[1:])
ALL = [0., .01, .02, .03, .04, .05, .06, .07, .10, 1.]
REP = [0., .01, .05, .06, .10, 1.]
DETAIL = [0., .05, .06]
FIXED = ['P99','P95','P90','P85','P80','P75','P70','P65','P60','P55','P50']
KEY = ['init','P90','P80','P70','P60','P50']
ALL_SITES = ['init', *FIXED, 'jump']
# Match fig38.py. Small symbols identify measured sites on the unsmoothed lines.
COLORS = ['#101820','#2673b5','#42a899','#775b96','#ad7940','#da3a2e','#007d44','#963db2','#d68504','#4958cf']
LINE = ['-', (0,(4,1.4)), (0,(2,1)), (0,(4,1,1,1))]
PAIRC = ['#336FAB','#C87417','#007B67','#873586']
STYLE = {'font.family':'Meiryo','font.size':10,'mathtext.fontset':'stix',
         'lines.scale_dashes':False,'axes.spines.top':False,'axes.spines.right':False,
         'axes.unicode_minus':False,'axes.edgecolor':'#8797A7','axes.linewidth':.75,
         'axes.labelcolor':'#223549','axes.labelpad':4,'axes.titlecolor':'#132A40',
         'xtick.color':'#374F66','ytick.color':'#374F66','xtick.labelsize':9,'ytick.labelsize':9,
         'xtick.major.size':3,'ytick.major.size':3,'figure.facecolor':'white','axes.facecolor':'white'}
Y = {'D':r'局所有効次元 $D_{\rm eff}$', 'b':r'逆数 $1/D_{\rm eff}$',
     'Rshort':r'経路短縮率 $R_{\rm length}$','retained':r'頂点数割合 $|V_0|/G$',
     'ell':r'平均最短経路長 $\overline{\ell}$'}
X_G = r'最大成分の平均頂点数 $\overline{G}$（対数）'
X_MID = r'代表サイズ $L_{\rm mid}$（対数）'
X_P = '指定した最大連結成分率 P（線形）'
PAIR = [f'L = {l} → {2*l}' for l in SIZES[:-1]]


def label(site):
    if site == 'init': return 'SPP開始前'
    if site == 'jump': return '辺単位の最大低下直前'
    return f'P = {int(site[1:])/100:.2f}'


def style(key, by_pair=False):
    i = key if by_pair else ALL.index(key)
    return dict(color=(PAIRC if by_pair else COLORS)[i],ls=LINE[i%4],lw=1.55,
                marker=('o','s','^','D')[i%4],ms=4.3,mec='white',mew=.48)


def prep(frame, axis):
    a = frame.copy()
    a['q'] = a.q.round(8)
    a = a[a.site.isin(ALL_SITES)]
    if axis == 'L':
        a.loc[a.n.fillna(0) == 0, [k+t for k in ('G','ell','Rshort','retained') for t in ('','Lo','Hi')]] = np.nan
    else:
        # Missing point estimates stay missing. Do not invert a slope which is
        # nonpositive or whose available confidence interval includes zero.
        a.loc[(a.b <= 0) | (a.bLo <= 0) | ~np.isfinite(a.b), ['D','DLo','DHi']] = np.nan
    index = pd.MultiIndex.from_product([ALL,ALL_SITES,axis_values(axis)], names=['q','site',axis])
    return a.set_index(['q','site',axis],verify_integrity=True).reindex(index).sort_index()


def axis_values(axis):
    return {'L':SIZES,'low':SIZES[:-1],'span':list('ABC')}[axis]


def curve(ax, g, x, y, key, ci, pair=False):
    xx = np.asarray(g[x] if isinstance(x,str) else x,dtype=float)
    yy = np.asarray(g[y],dtype=float)
    opt = style(key,pair)
    if ci:
        yl,yh = (np.asarray(g[y+s],float) for s in ('Lo','Hi'))
        m = np.isfinite(xx) & np.isfinite(yy) & np.isfinite(yl) & np.isfinite(yh)
        if m.any():
            ax.vlines(xx[m],yl[m],yh[m],colors=opt['color'],alpha=.74,lw=1.15,zorder=1.7)
            for ends in (yl,yh):
                ax.plot(xx[m],ends[m],ls='none',marker='_',ms=4,mew=.85,
                        color=opt['color'],alpha=.79,zorder=1.7)
        if isinstance(x,str) and x=='G':
            xl,xh = (np.asarray(g[x+s],float) for s in ('Lo','Hi'))
            ok = np.isfinite(xx)&np.isfinite(yy)&np.isfinite(xl)&np.isfinite(xh)
            if ok.any(): ax.hlines(yy[ok],xl[ok],xh[ok],colors=opt['color'],alpha=.75,lw=1.15)
    # Plot the complete grid with NaNs. Subsetting here would connect missing sites.
    ax.plot(xx,yy,**opt)


def decorate(ax,title,xlab,ylab,ref=None):
    ax.set(xlabel=xlab,ylabel=ylab)
    ax.set_title(title,fontsize=12,pad=9,loc='left',weight='bold')
    ax.set_axisbelow(True)
    ax.grid(visible=True,axis='y',which='major',color='#DFE7EE',lw=.55)
    if ax.get_yscale()=='linear': ax.yaxis.set_major_locator(MaxNLocator(nbins=5))
    ax.margins(x=.055,y=.10)
    if ref in ('D','b'):
        for value in ([2] if ref=='D' else [0,.5]):
            ax.axhline(value,ls=(0,(3,1.8)),lw=1.12,color='#7B8491',zorder=1)


def logsize(ax,mid):
    values = MID if mid else SIZES
    ax.set_xscale('log',base=2)
    ax.set_xticks(values, [f'{x:.2f}' if mid else str(x) for x in values])
    ax.xaxis.set_minor_locator(NullLocator())
    ax.set_xlim(values[0]/1.18,values[-1]*1.18)


def join_limits(axes):
    low,high = np.array([a.get_ylim() for a in axes]).T
    for a in axes: a.set_ylim(low.min(),high.max())


def draw(F, means, local, globalfit, guard, *, test=False):
    """Return the original PNG paths. test=True is reserved for an isolated test tree."""
    with mpl.rc_context(STYLE):
        return _draw(F,prep(means,'L'),prep(local,'low'),prep(globalfit,'span'),guard,test)


def _draw(F,means,local,glob,guard,test):
    made=[]
    for i in [3,4,5,6,7,8,9,11]: F[i].mkdir(parents=True,exist_ok=True)

    def start(shape=(2,3)):
        guard()
        fig,ax=plt.subplots(*shape,figsize=(14 if shape[1]==3 else 11,8.55 if shape[0]==2 else 5.75),squeeze=False)
        # Reserve two full legend rows for ten series. Fixed margins keep
        # panel positions comparable between the main and companion images.
        fig.subplots_adjust(left=.078 if shape[1]==3 else .096,right=.981,top=.760 if shape[0]==2 else .67,
                            bottom=.098 if shape[0]==2 else .145,hspace=.53,wspace=.35)
        return fig,list(ax.flat)

    def save(fig,folder,name,title,sub,series,major=False,pair=False):
        path=F[folder]/(name+'.png')
        fig.text(.5,.975,title,ha='center',va='top',fontsize=16,color='#132A40',weight='bold')
        fig.text(.5,.918 if len(fig.axes)>2 else .89,sub,ha='center',va='top',fontsize=10,color='#435B70')
        if pair: handles=[Line2D([],[],label=PAIR[i],**style(i,True)) for i in range(4)]
        else: handles=[Line2D([],[],label=f'q = {v:.2f}',**style(v)) for v in series]
        fig.legend(handles=handles,loc='upper center',bbox_to_anchor=(.5,.888 if len(fig.axes)>2 else .85),
                   ncol=5 if len(handles)==10 else len(handles),frameon=False,columnspacing=2.3,handlelength=3)
        dpi=90 if test else 340
        try:
            fig.savefig(path,dpi=dpi,bbox_inches='tight',pad_inches=.16)
        finally:
            plt.close(fig)
        with Image.open(path) as im:
            assert min(im.info['dpi'])>=dpi-.5 and im.width>8*dpi
            im.verify()
        if major: shutil.copyfile(path,F[11]/path.name)
        made.append(path)

    def distpanel(ax,site,series,log,ci=True,title=None):
        for q in series:
            curve(ax,means.loc[(q,site)],'G','ell',q,ci)
        ax.set_xscale('log')
        if log: ax.set_yscale('log')
        decorate(ax,title or label(site),X_G,Y['ell']+('（対数）' if log else '（線形）'))

    def dimpanel(ax,site,series,y,ci=True,title=None,global_dim=False):
        for q in series:
            g = (glob if global_dim else local).loc[(q,site)]
            curve(ax,g,[0,1,2] if global_dim else 'mid',y,q,ci)
        if global_dim:
            ax.set_xticks([0,1,2],['A   64','B   128','C   256'])
            ax.set_xlim(-.2,2.2)
            xlab=r'OLS の最小サイズ $L_{\min}$（等間隔）'
            ylab=r'代表有効次元 $D$' if y=='D' else r'逆数 $1/D$'
        else:
            logsize(ax,True)
            xlab,ylab=X_MID,Y[y]
        decorate(ax,title or label(site),xlab,ylab+'（線形）',y)

    def qpanel(ax,site,series,zoom,ci=True,title=None):
        vals=[q for q in series if not zoom or q<=.10]
        for i,l in enumerate(SIZES[:-1]):
            g=local.xs((site,l),level=('site','low')).reindex(vals)
            curve(ax,g,vals,'D',i,ci,True)
        if zoom:
            ax.set_xlim(-.004,.104)
            ax.axvspan(.05,.06,color='#EAF1F6',zorder=0)
        else:
            ax.set_xscale('symlog',linthresh=.1)
            ax.set_xlim(-.008,1.18)
        ticks=[0,.02,.04,.06,.08,.10]+([] if zoom else [1.])
        ax.set_xticks(ticks,[f'{v:.2f}' for v in ticks])
        ax.xaxis.set_minor_locator(NullLocator())
        decorate(ax,title or label(site),'張り替え率 q（'+('線形' if zoom else '0.10まで線形、以降対数')+'）',Y['D']+'（線形）','D')

    def ppanel(ax,l,series,y,ci=True):
        adjacent=y in ('D','b')
        sites=KEY[1:] if y in ('retained','Rshort') else FIXED
        p=[int(t[1:])/100 for t in sites]
        for q in series:
            data,col=(local,'low') if adjacent else (means,'L')
            g=data.xs((q,l),level=('q',col)).reindex(sites)
            curve(ax,g,p,y,q,ci)
        ax.set_xlim(max(p)+.014,.486)
        ticks=([.99] if sites==FIXED else [])+[.90,.80,.70,.60,.50]
        ax.set_xticks(ticks,[f'{v:.2f}' for v in ticks])
        decorate(ax,PAIR[SIZES.index(l)] if adjacent else f'L = {l}',X_P,Y[y]+'（線形）',y)

    ci_text='誤差棒は95%信頼区間。各パネルで表示範囲を調整。'
    plain='点推定のみ。縦軸は全パネルで共通。'
    caution='欠測・不安定な次元は空白。'
    for series in (ALL,REP):
        tag='all10' if series==ALL else 'rep6'
        for ci in [True,False]:
            suffix=tag+('_ci' if ci else '_common')
            desc=ci_text if ci else plain
            if test and not ci: continue
            for log in [True,False]:
                if test and (not log or series!=ALL): continue
                fig,aa=start()
                for ax,site in zip(aa,KEY): distpanel(ax,site,series,log,ci)
                if not ci: join_limits(aa)
                save(fig,8,'F1_'+('loglog_' if log else 'semilog_')+suffix,
                     '最大連結成分の大きさと平均最短経路長',
                     ('両対数表示。' if log else '横軸のみ対数表示。')+desc,series,ci and series==REP)
            for folder,code,y in [(4,'F2','D'),(5,'F3','b')]:
                if test and (series==ALL)!=(y=='D'): continue
                fig,aa=start()
                for ax,site in zip(aa,KEY): dimpanel(ax,site,series,y,ci)
                if not ci: join_limits(aa)
                ref='灰色破線は D = 2。'+caution if y=='D' else '灰色破線は 0 と 0.5。'
                save(fig,folder,code+'_'+suffix,
                     '隣接サイズから求めた局所有効次元'+('' if y=='D' else 'の逆数'),
                     desc+ref,series,ci)
            for zoom in (False,True):
                if test and (not zoom or series!=ALL): continue
                fig,aa=start()
                for ax,site in zip(aa,KEY): qpanel(ax,site,series,zoom,ci)
                if not ci: join_limits(aa)
                save(fig,6,'F4_'+('zoom_' if zoom else 'full_')+suffix,
                     '張り替え率と局所有効次元　'+('q ≦ 0.10' if zoom else '全範囲'),
                     desc+('薄い帯は q = 0.05 ～ 0.06。' if zoom else '')+caution,
                     series,ci and series==ALL,pair=True)
            if not test or series==ALL:
                fig,aa=start((2,2))
                for ax,l in zip(aa,SIZES): ppanel(ax,l,series,'D',ci)
                if not ci: join_limits(aa)
                save(fig,7,'F5_'+suffix,'SPPの進行に伴う局所有効次元の変化',
                     '左から右へ P が減少。'+desc+caution,series,ci)
        # Global OLS estimates for each size window. Do not mix these with local D.
        for y in ['D','b']:
            if test: continue
            fig,aa=start()
            for ax,site in zip(aa,KEY): dimpanel(ax,site,series,y,global_dim=True)
            save(fig,3,'OLS_'+y+'_'+tag,'推定範囲による代表有効次元'+('' if y=='D' else 'の逆数')+'の変化',
                 '最大サイズは L = 1024 に固定。'+ci_text+caution,series)
        # One sheet per observation point; separate legends in the q version
        # avoid confusing the four size pairs with the ten rewiring curves.
        for site in FIXED+['jump']:
            if test and (site!='P99' or series!=ALL): continue
            fig,aa=start()
            distpanel(aa[0],site,series,True,title='平均距離　両対数')
            dimpanel(aa[1],site,series,'D',title='局所有効次元')
            dimpanel(aa[2],site,series,'b',title='局所有効次元の逆数')
            distpanel(aa[3],site,series,False,title='平均距離　片対数')
            dimpanel(aa[4],site,series,'D',title='代表有効次元',global_dim=True)
            dimpanel(aa[5],site,series,'b',title='代表有効次元の逆数',global_dim=True)
            save(fig,4,'Site_'+site+'_'+tag,label(site)+'　平均距離と有効次元',
                 ci_text+'OLS の最大サイズは L = 1024。'+caution,series)
            if series==ALL:
                fig,aa=start((1,2))
                for ax,zoom in zip(aa,[False,True]):
                    qpanel(ax,site,series,zoom,title='q ≦ 0.10' if zoom else '全範囲')
                save(fig,6,'Site_q_'+site,label(site)+'　張り替え率と局所有効次元',
                     ci_text+'薄い帯は q = 0.05 ～ 0.06。'+caution,series,pair=True)
    for series in (DETAIL,ALL,REP):
        tag={3:'focus3',10:'all10',6:'rep6'}[len(series)]
        for y,name in [('ell','平均最短経路長'),('D','局所有効次元'),('b','局所有効次元の逆数'),
                       ('Rshort','短絡辺による経路短縮率'),('retained','短絡辺除去後に残る最大成分の頂点数割合')]:
            if test and (series!=DETAIL or y!='Rshort'): continue
            adjacent=y in ('D','b')
            if adjacent and series!=DETAIL and y=='D': continue  # F5 already contains this exact panel set.
            if adjacent:
                fig,aa=start((2,2))
                for ax,l in zip(aa,SIZES[:-1]): ppanel(ax,l,series,y)
            else:
                fig,aa=start()
                for ax,l in zip(aa,SIZES): ppanel(ax,l,series,y)
                # The last panel compares all five sizes at the main P = 0.8 site.
                for q in series:
                    g=means.loc[(q,'P80')]
                    curve(aa[-1],g,SIZES,y,q,True)
                logsize(aa[-1],False)
                decorate(aa[-1],'P = 0.80　サイズ間比較','系の一辺 L（対数）',Y[y]+'（線形）')
            source='V₀ 法の重点5地点。' if y in ('Rshort','retained') else '指定Pの全11地点。'
            save(fig,9,'F6_'+y+'_'+tag,name+'の推移',source+ci_text+(caution if adjacent else ''),
                 series,series==DETAIL)
    assert len(set(p.name for p in made))==len(made)
    return made


if __name__=='__main__':
    import argparse
    ap=argparse.ArgumentParser(description='保存済みCSVから別フォルダへ再作図')
    ap.add_argument('--source',type=Path,default=Path(__file__).resolve().parent.parent)
    ap.add_argument('--out',type=Path,required=True,help='新規作成する出力先')
    args=ap.parse_args()
    names={2:'使用データと整合性検証',3:'全サイズ有効次元',4:'隣接サイズ有効次元',
           5:'有効次元の逆数',6:'q依存性',7:'P依存性',8:'平均距離の関数形比較',
           9:'q005_q006詳細比較',11:'教授報告用'}
    source={i:next(args.source.glob(f'{i:02}_*'),args.source/f'{i:02}_{name}') for i,name in names.items()}
    tables=[pd.read_csv(source[i]/name,float_precision='round_trip')
            for i,name in [(2,'means.csv'),(4,'local.csv'),(3,'global.csv')]]
    args.out.mkdir(parents=True,exist_ok=False)
    folders={i:args.out/path.name for i,path in source.items()}
    images=draw(folders,*tables,lambda:None)
    print(f'{len(images)} PNG files written to {args.out}')
