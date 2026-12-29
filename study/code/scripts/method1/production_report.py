from pathlib import Path
import pandas as pd
from html import escape

def report(root):
    means=pd.read_csv(root/'means.csv')
    fits=pd.read_csv(root/'exponents.csv')
    diffs=pd.read_csv(root/'differences.csv')
    survival=pd.read_csv(root/'survival_summary.csv')
    def interval(row,col):
        return f"{row[col]:.4f} [{row.low:.4f}, {row.high:.4f}]"
    def format_table(df,i,j,col):
        z=df.copy()
        z['value']=[interval(r,col) for _,r in z.iterrows()]
        return z.pivot(index=i,columns=j,values='value').to_html()
    event=survival[(survival.axis=='event')&(survival.L==512)].copy()
    event['budget']=[str(c) if c<512**2 else 'N' for c in event.C]
    items=[]
    for _,r in event.iterrows():
        c=r.budget
        delta=diffs[(diffs.C==c)&(diffs.sizes=='128/256/512')]
        pos=means[(means.C==c)&(means.metric=='r_minus')&(means.L==512)].sort_values('q')
        items.append([c,interval(r,'mean'),*[interval(x,'estimate') for _,x in delta.sort_values(['metric','reference_q']).iterrows()],*[interval(x,'mean') for _,x in pos.iterrows()]])
    poster=pd.DataFrame(items,columns=['C','短絡辺−格子辺の直前残存率','β/ν̄の差 (0.01−0)','β/ν̄の差 (0.01−1)','γ/ν̄の差 (0.01−0)','γ/ν̄の差 (0.01−1)','位置 q=0','位置 q=0.01','位置 q=1'])
    poster.to_csv(root/'poster_values.csv',index=False)
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    import numpy as np
    colors=['#24559b','#078173','#a85a15','#843a70']
    fig,axes=plt.subplots(1,3,figsize=(13,4.5),layout='constrained')
    def band(ax,x,z,col,color,label):
        z=z.copy()
        ax.errorbar(x,z[col],yerr=[z[col]-z.low,z.high-z[col]],color=color,marker='o',capsize=3,label=label)
    for c,color in zip(['1','2','3','N'],colors):
        z=survival[(survival.axis=='event')&(survival.metric=='difference')]
        z=z[(z.C==z.L**2) if c=='N' else (z.C==int(c))].sort_values('L')
        band(axes[0],np.log2(z.L),z,'mean',color,'C='+c)
        z=fits[(fits.C==c)&(fits.sizes=='128/256/512')&(fits.metric=='P_minus')].sort_values('q')
        band(axes[1],np.arange(3),z,'estimate',color,'C='+c)
        z=means[(means.C==c)&(means.L==512)&(means.metric=='r_minus')].sort_values('q')
        band(axes[2],np.arange(3),z,'mean',color,'C='+c)
    axes[0].axhline(0,color='0.5',lw=.8);axes[0].set_xticks([7,8,9],['128','256','512'])
    axes[0].set(xlabel='L',ylabel='Shortcut minus lattice survival',title='Before maximum loss, q=0.01')
    for ax in axes[1:]:ax.set_xticks(range(3),['0','0.01','1']);ax.set_xlabel('Rewiring probability q')
    axes[1].set(ylabel='Effective beta / nu-bar',title='N-axis fit, L=128 to 512')
    axes[2].set(ylabel='Mean pre-event removed fraction',title='Event position at L=512')
    axes[0].legend(fontsize=8)
    fig.savefig(root/'poster.png',dpi=200);plt.close(fig)
    fig,axes=plt.subplots(2,3,figsize=(13,7),sharey=True,layout='constrained')
    for row,axis in enumerate(['r','u']):
        for col,L in enumerate([128,256,512]):
            ax=axes[row,col]
            for c,color in zip([1,2,3,L*L],colors):
                z=survival[(survival.axis==axis)&(survival.L==L)&(survival.C==c)&survival.all_observed&(survival.metric=='difference')].sort_values('grid')
                ax.plot(z.grid,z['mean'],color=color,label='C='+('N' if c==L*L else str(c)))
                ax.fill_between(z.grid,z.low,z.high,color=color,alpha=.16)
            ax.axhline(0,color='0.5',lw=.7);ax.set(xlabel=axis,title='L='+str(L))
            if col==0:ax.set_ylabel('Shortcut minus lattice survival')
    axes[0,0].legend(fontsize=8)
    fig.savefig(root/'survival_curves.png',dpi=180);plt.close(fig)
    chunks=['<h1>方法1の張り替えによるSPPの変化</h1><p>各条件100試行。角括弧は95%区間。辺単位の最大低下直前を全条件で比較した。</p><h2>L=512の直前残存率・位置と3サイズの指数差</h2>',poster.to_html(index=False),
        '<h2>平均観測量</h2>',format_table(means,['C','q','L'],'metric','mean'),
        '<h2>N軸の有効指数比</h2><p>P_minusはβ/ν̄、S_minusはγ/ν̄。サイズごとの算術平均を対数変換し、等重みで直線を当てた。区間は各条件内の試行再抽出5,000回。有限サイズ補正による不確かさは含まない。</p>',format_table(fits,['C','q','sizes'],'metric','estimate'),
        '<h2>q=0.01から比較条件を引いた指数差</h2>',format_table(diffs,['C','reference_q','sizes'],'metric','estimate'),
        '<h2>q=0.01の残存率差</h2><p>同一試行内の短絡辺残存率から格子辺残存率を引いた後に平均。全試行が到達した点を主比較に使用。固定rと相対位置uの全点・有効試行数はsurvival_summary.csvに収録。</p>',
        format_table(survival[(survival.axis=='event')&(survival.metric=='difference')],['L','C','n'],'axis','mean'),
        '<p>ERのevent-based既報値（β/ν̄, γ/ν̄）は有限Cが (0.32±0.01, 0.34±0.01)、C=Nが (0.21±0.01, 0.55±0.01)。本解析のサイズはN=16,384、65,536、262,144。<a href="https://doi.org/10.1103/PhysRevLett.133.047402">Kim &amp; Radicchi (2024), Table I</a></p>']
    (root/'report.html').write_text('<!doctype html><meta charset=utf-8><style>body{font:16px system-ui;margin:2em}td,th{padding:.4em;border:1px solid #ccd}table{border-collapse:collapse}</style>'+'<img src="poster.png" style="max-width:100%"><img src="survival_curves.png" style="max-width:100%">' + ''.join(chunks),encoding='utf-8')



