"""Four comparisons using the original OLS plots and frozen training estimates."""
from statistics37 import (Path, B, O, sha, js, read, arrays, slope, sizes, qs, ks, itertools,
                          np, pd, light)

SOURCE = Path('output/edge32-export/20261228-222108/source.csv')
SCENARIOS = ('1_old_old', '2_full_old', '3_full_refit', '4_old_refit')
LABELS = ('1. Original sample, previous OLS', '2. Expanded sample, previous OLS',
          '3. Expanded sample, updated OLS', '4. Original sample, updated OLS (supplement)')
STYLES = [('#3866bd', (0, (3,1,1,1,1,1))), ('#171717', '-'),
          ('#872986', (0, (3,1))), ('#da491a', (0, (1,1)))]
PAIRS = list(itertools.combinations(range(4), 2))


def inputs(base, test):
    meta = js(base/'final/FROZEN.json')
    assert meta['primary'] == 'C' and meta['sizes'] == sizes
    assert meta['source'] == sha(base/'all.csv') and meta['sha'] == sha(base/'final/fits.csv')
    assert meta['old'] == sha(B/'FROZEN.json') == js(B/'early_complete.json')['frozen']
    for name in ('fits.csv', 'scores.csv', 'shape.csv'):
        assert sha(B/'locked'/name) == js(B/'FROZEN.json')['hashes'][name]
    prior, full = read(SOURCE), read(base/'all.csv')
    assert len(prior) == 28000 and prior.run.is_unique and len(full) == 119000 and full.run.is_unique
    assert set(prior.L) == set(full.L) == set(sizes)
    if not test:
        linked = full.set_index('run').loc[prior.run]
        for k in ('q', 'L', 'Pm', 'Sm', 'k', 'J'):
            assert np.array_equal(linked[k].values, prior[k].values), k
        assert np.all((prior.q == 0) | (prior.graph == linked.graph.values))
    old = read(B/'locked/fits.csv')
    scores = read(B/'locked/scores.csv')
    updated = read(base/'final/fits.csv')
    return (prior, full, old[old.range == 'C'].set_index(['q', 'var']),
            updated[(updated.span == 'C') & (updated.method == 'OLS')].set_index(['q', 'var']),
            scores[(scores.range == 'C') & (scores.method == 'OLS')].set_index(['q','var']))


def equal_draws(xs, q, expo, n):
    # A single sample per draw is shared by P and S, and by both exponent choices.
    # A right-continuous ECDF jumps only at sample positions. Both positive and
    # negative maxima are needed. Rank-based shortcuts fail at ties.
    rng = np.random.default_rng([3703, round(10000*q)])
    reps = 10 if q else 1
    blocks = [x.reshape(-1, reps, 2) for x in xs]
    scales = np.square(sizes)[None,:,None,None] ** (expo[:,None,None,:]*[1,-1])
    vals = np.empty((n, 2, 2, 2))
    for i in range(n):
        sample = np.stack([x[rng.choice(len(x), 1000//reps, replace=False)].reshape(-1, 2)
                           for x in blocks])
        sorted_x = np.sort(sample, axis=1)[None,:,:,:]*scales
        for m in range(2):
            for j in range(2):
                y = np.ascontiguousarray(sorted_x[m, :, :, j])
                ds = []
                for a,b in PAIRS:
                    u,v = y[a],y[b]
                    one = (u.searchsorted(u,'right') - v.searchsorted(u,'right')).max()
                    two = (v.searchsorted(v,'right') - u.searchsorted(v,'right')).max()
                    d = max(one,two)/1000
                    if i == 0:
                        assert abs(d-ks(u,v)) < 1e-12
                    ds.append(d)
                vals[i,m,j] = np.mean(ds), max(ds)
    return vals


def graph(dest, q, panels, bins, cvdata):
    import matplotlib as mpl
    mpl.use('Agg')
    import matplotlib.pyplot as plt
    from PIL import Image

    def export(fig, name):
        path = dest/f'{name}_q{q:.2f}.png'
        fig.savefig(path, dpi=340, bbox_inches='tight', pad_inches=.10)
        plt.close(fig)
        with Image.open(path) as im:
            assert min(im.info['dpi']) > 330
            im.verify()

    symbols = [r'\beta/\bar{\nu}^{-}',r'\gamma/\bar{\nu}^{-}']
    with mpl.rc_context({'font.family':'STIXGeneral','mathtext.fontset':'stix',
                         'lines.scale_dashes':False,'font.size':13,
                         'xtick.direction':'in','ytick.direction':'in'}):
        for density in [True,False]:
            fig,axes = plt.subplots(4,2,figsize=(12,13.5),sharex='col',sharey='col')
            fig.subplots_adjust(left=.09,right=.98,top=.9,bottom=.07,hspace=.33,wspace=.23)
            fig.suptitle(f'$q = {q:.2f}$',fontsize=19,y=.994)
            for j,v in enumerate('PS'):
                left,right = bins[j][[0,-1]]
                for m,label in enumerate(LABELS):
                    ax=axes[m,j]
                    p,curves=panels[m,j]
                    ax.set_title(label+'   $'+symbols[j]+f'={p:.4f}$',fontsize=13)
                    for l,(c,ls),y in zip(sizes,STYLES,curves):
                        st=dict(color=c,ls=ls,lw=1.35,label=f'$L={l}$')
                        if density:
                            ax.stairs(y[0],bins[j],**st)
                        else:
                            _,x,cdf=y
                            ax.step(np.r_[left,x,right],np.r_[0,cdf,1],where='post',**st)
                    ax.set_ylabel('density' if density else 'ECDF')
                    ax.set_ylim(bottom=0)
                    if m == 3:
                        ax.set_xlabel('$'+v+'^- N^{'+('-' if j else '')+symbols[j]+'}$',fontsize=16)
            fig.legend(*axes[0,0].get_legend_handles_labels(),loc='upper center',
                       bbox_to_anchor=(.5,.969),ncol=4,frameon=False)
            export(fig,'Density' if density else 'ECDF')
        fig,axes = plt.subplots(1,2,figsize=(9,4),layout='constrained')
        fig.suptitle(f'$q = {q:.2f}$')
        for j,v in enumerate('PS'):
            for m,label in [(0,'Original (1, 4)'),(2,'Expanded (2, 3)')]:
                ys=np.array([r['cv'] for r in cvdata if r['var']==v and r['scenario']==SCENARIOS[m]])
                assert len(ys)==4
                axes[j].plot(sizes,ys,'o-' if m==0 else 's--',label=label)
            axes[j].set(xscale='log', xlabel='L', ylabel='$CV('+v+'^-)$')
            axes[j].set_xticks(sizes,labels=[str(l) for l in sizes])
            axes[j].minorticks_off()
            axes[j].legend(frameon=False)
        export(fig,'CV')


def compare(dest, base=O, test=False):
    """Called from finish() after coefficients have been frozen. All output is under dest."""
    prior,full,old,new,scores=inputs(base,test)
    dest.mkdir(parents=True,exist_ok=True)
    count = 4 if test else 1000
    summary, pairs, cv, hist, ecdf, change, matched, draws = [],[],[],[],[],[],[],[]
    for u in qs:
        light()
        q = u/10000
        before = [prior[(prior.q==q)&(prior.L==l)] for l in sizes]
        assert all(len(x)==1000 for x in before)
        xs = arrays(full,q)
        expo = np.array([[old.loc[(q,v),'ols'] for v in 'PS'],
                         [new.loc[(q,v),'est'] for v in 'PS']])
        sampled = equal_draws(xs,q,expo,count)
        panels,bins={},{}
        for j,(v,s) in enumerate(zip('PS',(1,-1))):
            original = [g[v+'m'].values for g in before]
            expanded = [a[:,j] for a in xs]
            for k,data in enumerate((original,expanded)):
                assert abs(slope(np.array([x.mean() for x in data]),s)-expo[k,j])<1e-12
            scaled = [[x*(l*l)**(s*p) for l,x in zip(sizes,data)]
                      for data,p in [(original,expo[0,j]),(expanded,expo[0,j]),(expanded,expo[1,j]),(original,expo[1,j])]]
            for g,y in zip(before,scaled[0]):
                assert np.allclose(g['OLS_'+v],y,rtol=1e-13,atol=0)
            all_y = np.concatenate([x for row in scaled for x in row])
            assert np.isfinite(all_y).all() and min(all_y)>=0
            edges = bins[j] = np.linspace(all_y.min(),all_y.max(),31)
            for m,(sc,ys) in enumerate(zip(SCENARIOS,scaled)):
                tag = dict(q=q,var=v,scenario=sc,data='edge32' if m in (0,3) else 'edge37',
                           OLS_fit='edge32' if m<2 else 'edge37')
                p=expo[int(m>=2),j]
                fit = old.loc[(q,v)] if m<2 else new.loc[(q,v)]
                lo,hi = (fit.ols_lo,fit.ols_hi) if m<2 else (fit.lo,fit.hi)
                if not test: assert lo<=p<=hi
                ds = [float(ks(ys[a],ys[b])) for a,b in PAIRS]
                if m==0:
                    ref=scores.loc[(q,v)]
                    assert abs(np.mean(ds)-ref.meanKS)<1e-12 and abs(max(ds)-ref.maxKS)<1e-12
                for (a,b),d in zip(PAIRS,ds):
                    pairs.append(dict(**tag,L=sizes[a],upper=sizes[b],KS=d,exponent=p))
                worst = ';'.join(f'{sizes[a]}-{sizes[b]}' for (a,b),d in zip(PAIRS,ds) if abs(d-max(ds))<1e-12)
                summary.append(dict(**tag,worstPair=worst,n=sum(map(len,ys)),OLS=p,lo=lo,hi=hi,
                                    CI_source='edge32' if m<2 else 'edge37',meanKS=np.mean(ds),maxKS=max(ds)))
                curves=[]
                for l,y in zip(sizes,ys):
                    c=np.histogram(y,edges)[0]
                    dens=c/(len(y)*np.diff(edges))
                    assert c.sum()==len(y) and abs(dens@np.diff(edges)-1)<1e-12
                    hist.extend((q,v,sc,l,i,edges[i],edges[i+1],c[i],dens[i]) for i in range(30))
                    x,freq=np.unique(y,return_counts=True)
                    prob=freq.cumsum()/len(y)
                    assert prob[-1]==1
                    ecdf.append(pd.DataFrame(dict(**tag,L=l,x=x,cdf=prob,count=freq)))
                    curves.append((dens,x,prob))
                    cv.append(dict(**tag,L=l,n=len(y),cv=y.std(ddof=1)/y.mean()))
                panels[m,j]=p,curves
            assert np.allclose([r['cv'] for r in cv[-12:-8]],[r['cv'] for r in cv[-8:-4]],rtol=1e-12)
            assert np.allclose([r['cv'] for r in cv[-16:-12]],[r['cv'] for r in cv[-4:]],rtol=1e-12)
            for k,metric in enumerate(['meanKS','maxKS']):
                a,b,c = [r[metric] for r in summary[-4:-1]]
                change.append(dict(q=q,var=v,metric=metric,old=a,full_old=b,full_refit=c,
                                   sample_gain=a-b,refit_gain=b-c,total_gain=a-c))
                vals=sampled[:,:,j,k]
                for m,d in zip((*SCENARIOS[1:3],'refit_gain'),(vals[:,0],vals[:,1],vals[:,0]-vals[:,1])):
                    lo,med,hi=np.quantile(d,[.025,.5,.975])
                    matched.append(dict(q=q,var=v,metric=metric,scenario=m,reps=count,
                                        old_reference=a,mean=d.mean(),sd=d.std(ddof=1),
                                        p025=lo,median=med,p975=hi))
                draws.extend((q,v,metric,i+1,r[0],r[1]) for i,r in enumerate(vals))
        graph(dest,q,panels,bins,cv[-32:])
        print(f'Four comparisons q={q:g} complete',flush=True)
    assert len(summary)==56 and len(pairs)==336 and len(cv)==224 and len(hist)==6720
    assert len(list(dest.glob('*.png')))==21
    for name,items in [('scores',summary),('pairs',pairs),('cv',cv),('changes',change),('matched',matched)]:
        pd.DataFrame(items).to_csv(dest/(name+'.csv'),index=False)
    pd.DataFrame(hist,columns='q var scenario L bin left right count density'.split()).to_csv(dest/'histogram.csv',index=False)
    pd.DataFrame(draws,columns='q var metric draw full_old full_refit'.split()).to_csv(dest/'matched_draws.csv',index=False)
    pd.concat(ecdf,ignore_index=True).to_csv(dest/'ecdf.csv.gz',index=False)
    lines=['# OLSによる分布の重なりの比較','',
           'テスト用の複製データ。研究結果には使用不可。' if test else '辺単位の最大低下直前。L=64、128、256、512の4サイズ。L=1024はここでは使わない。','',
           '1. edge32の作図用28,000履歴、固定済みの旧指数。',
           '2. edge37の119,000履歴、同じ旧指数。',
           '3. edge37の119,000履歴、同じ4サイズで再推定した指数。',
           '4. 補足として、旧28,000履歴、再推定した新指数。','',
           'qごとに上から1、2、3、4の順。全サイズと全段で変数ごとに同じ30等幅ビンを使い、各系列の面積を1にした。原図とは端点が変わり得る。ECDFは同値の観測をまとめた右連続関数。KS距離は個票から計算し、6組のサイズ対を等重みにした。CVは標本標準偏差を平均で割った値で、指数変更による伸縮で変わらない。','',
           '## 平均KS距離と改善幅','',
           '|q|量|1|2|3|標本変更 1−2|指数更新 2−3|',
           '|---|---|---|---|---|---|---|']
    for r in change:
        if r['metric']=='meanKS':
            lines.append('|{q:.2f}|{var}|{old:.4f}|{full_old:.4f}|{full_refit:.4f}|{sample_gain:+.4f}|{refit_gain:+.4f}|'.format(**r))
    lines += ['','## 全件を使った記述的判定','',
              '平均KSと最大KSがともに下がれば「改善」、ともに下がらなければ「明確な改善なし」、一方だけが下がれば「判断保留」とした。丸め誤差1e−12以下は同値。統計的有意性の判定ではない。表末尾は3で最大KSとなるサイズ対。','',
              '|q|量|標本変更|指数更新|全体|最大KS 1→2→3|残差最大のL対|',
              '|---|---|---|---|---|---|---|']
    def verdict(a,b):
        ok = [a[key]-b[key]>1e-12 for key in ('meanKS','maxKS')]
        return '改善' if all(ok) else ('判断保留' if any(ok) else '明確な改善なし')
    for i in range(0,len(summary),4):
        a,b,c = summary[i:i+3]
        lines.append(f"|{a['q']:.2f}|{a['var']}|{verdict(a,b)}|{verdict(b,c)}|{verdict(a,c)}|{a['maxKS']:.4f}→{b['maxKS']:.4f}→{c['maxKS']:.4f}|{c['worstPair']}|")
    lines += ['','改善幅が正ならKS距離が低下した。既存の28,000履歴は拡大標本にも入る。1−2には標本構成の変化と偶然変動も含まれる。2−3は同一データ上の変化で、予測性能の向上は別途検証を要する。','',
              'scores.csv には使用指数と推定元の95%区間を記載した。2の区間は1と同じ旧推定の区間、4は3と同じ新推定の区間。changes.csv は平均と最大KSの差、cv.csv はサイズ別CV、pairs.csv はサイズ対ごとの距離。','',
              f'matched.csv と matched_draws.csv は各サイズから1,000履歴ずつ非復元で取り出した{count:,}組。q>0は100グラフの各10反復をまとめ、q=0は固定格子の1,000履歴を抽出した。P、Sと旧・新の固定指数には同じ抽出を使った。乱数はNumPy default_rng([3703, round(10000q)])。旧標本は各サイズちょうど1,000履歴のため全数が基準。p025～p975は再抽出時の中央95%範囲。母集団の信頼区間とは異なる。','',
              '## 重点条件','']
    for v in 'PS':
        lines.append(f"- {v}指数のq=0.06と0.05の差は旧 {old.loc[(.06,v),'ols']-old.loc[(.05,v),'ols']:+.4f}、更新後 {new.loc[(.06,v),'est']-new.loc[(.05,v),'est']:+.4f}。")
        for m,label in [(0,'旧'),(2,'拡大')]:
            vals=[f"{r['cv']:.4f}" for r in cv if r['var']==v and r['q']==.07 and r['scenario']==SCENARIOS[m]]
            lines.append(f"- q=0.07、{v}の{label}標本CVはLの小さい順に "+'、'.join(vals)+'。')
    (dest/'README.md').write_text('\n'.join(lines)+'\n',encoding='utf8')
