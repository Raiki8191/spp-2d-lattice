"""edge40 figures from completed summary, curve and adjacent-size tables only."""
import argparse
import gc
import os
import csv
from pathlib import Path

for name in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[name]='1'
os.environ.setdefault('MPLCONFIGDIR',str(Path(__file__).resolve().parent/'cache'/'mpl40'))
import numpy as np
import pandas as pd
import matplotlib as mpl
mpl.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.ticker import MaxNLocator, NullLocator
from PIL import Image

LSET = (64,128,256,512,1024)
QSET = (0,500,525,550,575,600)
KEY = ('init','P90','P80','P70','P60','P50')
# Keep edge38 styles for 0, .05, .06. New curves have distinct hue and line pattern.
QSTYLE = {0:('#101820','-'),500:('#da3a2e',(0,(4,1.4))),525:('#2367B4',(0,(3,1,1,1))),
          550:('#8C3BA2',(0,(1,1))),575:('#C07808',(0,(5,1,1,1,1,1))),600:('#007d44',(0,(2,1)))}
LSTYLE = {64:('#4B5677',(0,(2,1))),128:('#168376',(0,(4,1.2))),256:('#B07413',(0,(3,1,1,1))),
          512:('#C43949','-'),1024:('#3556B2',(0,(4,1,1,1,1,1)))}
STYLE = {'font.family':'Meiryo','mathtext.fontset':'stix','font.size':10,'lines.scale_dashes':False,
         'axes.spines.top':False,'axes.spines.right':False,'axes.unicode_minus':False,
         'axes.edgecolor':'#8396A8','axes.linewidth':.7,'axes.labelcolor':'#1A374B',
         'axes.labelpad':4,'axes.titlecolor':'#18334A','xtick.color':'#385167','ytick.color':'#385167',
         'xtick.labelsize':9,'ytick.labelsize':9,'xtick.major.size':3,'ytick.major.size':3,
         'figure.facecolor':'white','axes.facecolor':'white','path.simplify':False}
LABELS = {
    'D':r'距離別有効次元 $D(r)$','fraction':r'到達割合 $\langle V(r)\rangle/\langle G\rangle$',
    'ell':r'平均最短経路長 $\langle\ell\rangle$','Rshort':r'経路短縮率 $R$',
    'retained':r'頂点数割合 $|V_0|/G$','shortG':'成分内の張り替え辺数','density':'成分内の張り替え辺密度',
    'withEll':r'辺ありの平均距離','withoutEll':r'辺なしの平均距離'}
DPI=340


def qlabel(u):
    return f'{u/10000:.4f}'


def title(site):
    return 'SPP開始前' if site=='init' else f'P = {int(site[1:])/100:.2f}'


def group(frame):
    q=frame['q'].to_numpy(float)*10000
    if not np.allclose(q,np.rint(q),rtol=0,atol=1e-7):
        raise ValueError('Unexpected q precision')
    return frame.assign(u=np.rint(q).astype(int))


def summary(data,l):
    g=group(pd.read_csv(data/f'summary{l}.csv',float_precision='round_trip'))
    g=g[g.site.isin(KEY) & g.u.isin(QSET)].set_index(['site','u'],verify_integrity=True)
    expected=pd.MultiIndex.from_product([KEY,QSET],names=['site','u'])
    if set(g.index)!=set(expected) or not (g.L==l).all() or not (g.n>0).all():
        raise ValueError(f'Missing or ambiguous series in summary{l}.csv')
    return g.reindex(expected)


def curves(data,l,table):
    frames={}
    names=['L','q','site','r','n','A','V','D','DLo','DHi','fraction','fractionLo','fractionHi']
    for u in QSET:
        f=data/f'curves{l}_{u}.csv.gz'
        # Read only the selected series, one file at a time.
        with pd.read_csv(f,usecols=names,chunksize=32768) as inp:
            g=pd.concat([block.loc[block.site.isin(KEY)] for block in inp],ignore_index=True)
        if not (g.L==l).all() or not (group(g).u==u).all() or set(g.site)!=set(KEY):
            raise ValueError(f'Condition mismatch in {f}')
        for site,part in g.groupby('site',sort=False):
            a=part.sort_values('r')
            row=table.loc[(site,u)]
            if not (a.n==row.n).all() or not np.array_equal(a.r,np.arange(len(a))):
                raise ValueError(f'Incomplete radii or count mismatch {f}, {site}')
            # Input curve csv.gz stores 10 significant digits, summary stores doubles.
            for actual,ref in [(a.V.iloc[-1],row.G),(a.D.max(),row.Dmax),
                               (a.D,a.r*a.A/a.V),(a.fraction,a.V/row.G)]:
                np.testing.assert_allclose(actual,ref,rtol=2e-8,atol=2e-10,err_msg=f'{f}, {site}')
            frames[site,u]=a.iloc[1:]  # positive distances only on a log axis
    return frames


def qstyle(u,points=False):
    col,ls=QSTYLE[u]
    extra=dict(marker=('o','s','^','D','v','P')[QSET.index(u)],ms=4.6,mew=.48,mec='white') if points else {}
    return dict(color=col,ls=ls,lw=1.55,**extra)


def lstyle(l):
    col,ls=LSTYLE[l]
    return dict(color=col,ls=ls,lw=1.48,marker=('o','s','^','D','v')[LSET.index(l)],ms=4.8,mew=.48,mec='white')


def axis(ax,name,xlab,ylab):
    ax.set_title(name,pad=9,fontsize=12,loc='left',weight='bold')
    ax.set_xlabel(xlab)
    ax.set_ylabel(ylab)
    ax.grid(axis='y',which='major',color='#DFE7EF',linewidth=.55)
    ax.set_axisbelow(True)
    ax.yaxis.set_major_locator(MaxNLocator(nbins=5))
    ax.margins(x=.045,y=.095)


def series(ax,x,g,y,st,band=False):
    xx=np.asarray(x,float)
    lo,z,hi=[g[y+s].to_numpy(float) for s in ('Lo','','Hi')]
    if len(xx)!=len(z):
        raise ValueError(f'Unexpected sample grid {y}')
    ok=np.isfinite(xx)&np.isfinite(z)&np.isfinite(lo)&np.isfinite(hi)
    if np.any(ok & (lo>hi)):
        raise ValueError(f'Reversed confidence bounds {y}')
    if band:
        ax.fill_between(xx,lo,hi,where=ok,color=st['color'],alpha=.11,linewidth=0)
    elif ok.any():
        ax.vlines(xx[ok],lo[ok],hi[ok],color=st['color'],lw=1.12,alpha=.8,zorder=1.7)
        for end in (lo,hi):
            ax.plot(xx[ok],end[ok],marker='_',ms=4,mew=.9,ls='none',alpha=.8,color=st['color'],zorder=1.7)
    # Do not bridge unavailable estimates. Even a single point stays visible.
    obj,=ax.plot(xx,z,**st)
    np.testing.assert_allclose(obj.get_ydata(),z,rtol=0,atol=0,equal_nan=True)


def grid(paired=False):
    fig,axes=plt.subplots(2,5 if paired else 3,figsize=(16.4 if paired else 14.2,8.6))
    fig.subplots_adjust(left=.069 if paired else .077,right=.98,top=.765,bottom=.138 if paired else .097,
                        hspace=.68 if paired else .48,wspace=.42 if paired else .345)
    return fig,axes


def qaxis(ax,us,zoom,paired):
    # Full range: q=0 is an isolated reference. The remaining five values
    # retain equal spacing and are also shown on a numerical zoomed axis.
    xs=np.array(us)/10000 if zoom else np.arange(len(us),dtype=float)
    ax.set_xticks(xs,[qlabel(u) for u in us],rotation=43 if paired else 0,
                  ha='right' if paired else 'center',rotation_mode='anchor')
    ax.tick_params(axis='x',labelsize=8.1 if paired else 8.8)
    if zoom: ax.set_xlim(.0495,.0605)
    else:
        ax.set_xlim(-.36,len(us)-.65)
        ax.axvspan(-.36,.45,color='#ECF1F6',zorder=0)
    return xs


def save(fig,out,code,head,subtitle,us,ls,source,byq=False,points=False):
    name=code+'_q'+'_'.join(qlabel(u) for u in us)+'.png'
    if len(name)>110: raise ValueError(name)
    path=out/name
    labels=[f'q = {qlabel(u)}' for u in us] if byq else [f'L = {l}' for l in ls]
    handles=[Line2D([],[],label=label,**(qstyle(key,points) if byq else lstyle(key)))
             for key,label in zip(us if byq else ls,labels)]
    fig.text(.5,.976,head,ha='center',va='top',fontsize=16,color='#132D45',weight='bold')
    note=fig.text(.5,.919,subtitle,ha='center',va='top',fontsize=10,color='#415C74')
    legend=fig.legend(handles=handles,loc='upper center',bbox_to_anchor=(.5,.886),ncol=len(handles),
                      frameon=False,columnspacing=2.0,handlelength=3.1,fontsize=10)
    try:
        fig.canvas.draw()
        renderer=fig.canvas.get_renderer()
        box=legend.get_window_extent(renderer)
        boxes=[a.get_tightbbox(renderer) for a in fig.axes]
        if (not fig.bbox.contains(*box.p0) or not fig.bbox.contains(*box.p1)
                or box.overlaps(note.get_window_extent(renderer)) or any(box.overlaps(b) for b in boxes)):
            raise ValueError(f'Legend overlaps content: {name}')
        if [x.get_text() for x in legend.get_texts()]!=labels or len(set(labels))!=len(labels):
            raise ValueError(f'Unexpected legend {name}')
        for ax in fig.axes:
            if not byq:
                ticks=[t for t in ax.get_xticklabels() if t.get_visible()]
                assert [t.get_text() for t in ticks]==[qlabel(u) for u in us]
                rects=[t.get_window_extent(renderer) for t in ticks]
                if len(fig.axes)==6 and any(a.overlaps(b) for a,b in zip(rects,rects[1:])):
                    raise ValueError(f'Tick labels overlap: {name}')
        tmp=path.with_suffix('.part')
        fig.savefig(tmp,format='png',dpi=DPI,bbox_inches='tight',pad_inches=.16)
        with Image.open(tmp) as im:
            width,height=im.size
            actual=min(im.info['dpi'])
            if actual<DPI-.5 or width<12*DPI or height<7*DPI: raise ValueError(name)
            im.verify()
        os.replace(tmp,path)
    finally:
        plt.close(fig)
    print(f'Figure verified {name}',flush=True)
    return path,dict(file=name,source=source,q='|'.join(qlabel(u) for u in us),L='|'.join(map(str,ls)),
                     legend='|'.join(labels),axes=len(fig.axes),width=width,height=height,dpi=actual,
                     legend_checked=True,series_checked=True)


def draw(data,out,guard,early=False):
    """Build the early L=512 set or the full five-size set and return original PNGs."""
    data,out=Path(data),Path(out)
    out.mkdir(parents=True,exist_ok=True)
    with mpl.rc_context(STYLE):
        ls=(512,) if early else LSET
        tables={l:summary(data,l) for l in ls}
        results=[]
        for l in ls:
            guard()
            frames=curves(data,l,tables[l])
            for metric,h in [('D','距離別有効次元'),('fraction','累積到達割合')]:
                guard()
                fig,axes=grid()
                for ax,site in zip(axes.flat,KEY):
                    for u in QSET:
                        a=frames[site,u]
                        series(ax,a.r,a,metric,qstyle(u),True)
                    ax.set_xscale('log')
                    axis(ax,title(site),'距離 r（対数）',LABELS[metric]+'（線形）')
                    ax.set_ylim(bottom=0)
                src='|'.join(f'curves{l}_{u}.csv.gz' for u in QSET)
                note=(r'式 (24) の応用　$D(r)=r\langle A(r)\rangle/\langle V(r)\rangle$'
                      if metric=='D' else '最大連結成分に対する到達割合。1 に近い距離では有限サイズによる飽和に注意。')
                results.append(save(fig,out,f'L{l}_{metric}',f'L = {l}　{h}の距離依存性',
                                    note+'　帯は95%信頼区間。',QSET,[l],src,True))
                del fig,axes
                gc.collect()
            del frames
        # The V0 calculation covers five fixed P values by design. Never show
        # incidental crossing states at other P values as a representative sample.
        src='|'.join(f'summary{l}.csv' for l in ls)
        for code,metrics,head in [
            ('ell',('ell',),'最大連結成分内の平均最短経路長'),
            ('R_retained',('Rshort','retained'),'経路短縮率と短絡辺除去後の比較集合の割合'),
            ('shortG_density',('shortG','density'),'最大連結成分内の張り替え辺数と密度'),
            ('paired_distances',('withEll','withoutEll'),'同じ頂点対で比較した張り替え辺の有無と平均距離')]:
            for zoom in (False,True):
                guard()
                us=QSET[1:] if zoom else QSET
                paired=len(metrics)==2
                fig,axes=grid(paired)
                for (i,j),ax in np.ndenumerate(axes):
                    site=KEY[j+1] if paired else KEY[i*3+j]
                    y=metrics[i] if paired else metrics[0]
                    xs=qaxis(ax,us,zoom,paired)
                    for l in ls:
                        g=tables[l].loc[site].reindex(us)
                        if zoom:
                            series(ax,xs,g,y,lstyle(l))
                        else:
                            series(ax,xs[:1],g.iloc[:1],y,lstyle(l))
                            series(ax,xs[1:],g.iloc[1:],y,lstyle(l))
                    axis(ax,title(site),'張り替え率 q（線形）' if zoom else '張り替え率 q（等間隔表示）',
                         LABELS[y]+'（線形）')
                prefix='L = 512　' if early else '全5サイズ　'
                subtitle='0.0500 ～ 0.0600 を拡大。' if zoom else '左端の灰色部分は q = 0.0000 の比較群。'
                if code in ('R_retained','paired_distances'):
                    subtitle+='　V₀ 法の重点5地点。'
                results.append(save(fig,out,('L512_' if early else 'all_')+code+('_zoom' if zoom else '_full'),
                                    prefix+head,subtitle+'　誤差棒は95%信頼区間。各パネルで縦軸を個別調整。',us,ls,src))
                del fig,axes
                gc.collect()
        if not early:
            table=group(pd.read_csv(data/'local.csv',float_precision='round_trip'))
            z=table[table.site.isin(KEY)&table.u.isin(QSET)].set_index(['site','u','low'],verify_integrity=True)
            expected=pd.MultiIndex.from_product([KEY,QSET,ls[:-1]],names=['site','u','low'])
            if set(z.index)!=set(expected):raise ValueError('Missing local dimension cells')
            z=z.reindex(expected)
            mids=np.sqrt(np.array(ls[1:])*ls[:-1])
            if not np.array_equal(z.high.to_numpy().reshape(-1,4),np.tile(ls[1:],(len(z)//4,1))):
                raise ValueError('Wrong adjacent-size pairs')
            z=z.sort_index()
            # Never force a finite D if the slope may vanish. Keep b itself.
            z.loc[(z.b<=0)|(z.bLo<=0)|~np.isfinite(z.b),['D','DLo','DHi']]=np.nan
            for y,name in [('D',r'局所有効次元 $D_{\rm eff}$'),('b',r'逆数 $1/D_{\rm eff}$')]:
                guard()
                fig,axes=grid()
                for ax,site in zip(axes.flat,KEY):
                    for u in QSET:
                        g=z.loc[(site,u)].reindex(ls[:-1])
                        series(ax,mids,g,y,qstyle(u,True))
                    for ref in ([2] if y=='D' else [0,.5]):
                        ax.axhline(ref,color='#7F8E9B',ls=(0,(3,1.8)),lw=1.12,zorder=1)
                    ax.set_xscale('log',base=2)
                    ax.set_xticks(mids,[f'{m:.2f}' for m in mids])
                    ax.set_xlim(mids[0]/1.18,mids[-1]*1.18)
                    ax.xaxis.set_minor_locator(NullLocator())
                    axis(ax,title(site),r'隣接サイズの幾何平均 $L_{\rm mid}$（対数）',name+'（線形）')
                desc='灰色破線は D = 2。不安定な次元は空白。' if y=='D' else '灰色破線は 0 と 0.5。'
                results.append(save(fig,out,'all_local_'+y,'式 (26) を応用した'+name+'のサイズ依存性',
                                    '実測した平均頂点数と平均距離の対数差を使用。誤差棒は95%信頼区間。'+desc,
                                    QSET,ls,'local.csv',True,True))
                del fig,axes
                gc.collect()
    paths,records=zip(*results)
    if len(set(paths))!=len(paths) or len(paths)!=(10 if early else 20):
        raise ValueError('Missing or repeated figure filename')
    tmp=out/'plots40.csv.part'
    with tmp.open('w',encoding='utf-8-sig',newline='') as handle:
        writer=csv.DictWriter(handle,fieldnames=records[0].keys())
        writer.writeheader()
        writer.writerows(records)
    os.replace(tmp,out/'plots40.csv')
    return list(paths)


if __name__=='__main__':
    cli=argparse.ArgumentParser(description='edge40 の保存済み CSV から新規フォルダへ再作図')
    cli.add_argument('--data',type=Path,required=True,help='集計 CSV の保存先')
    cli.add_argument('--out',type=Path,required=True,help='新規作成する図の保存先')
    cli.add_argument('--early',action='store_true',help='L=512 の先行資料')
    args=cli.parse_args()
    args.out.mkdir(parents=True,exist_ok=False)
    draw(args.data,args.out,lambda:None,early=args.early)
