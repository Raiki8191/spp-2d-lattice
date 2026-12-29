"""Dimension, q contrasts and shifts. No fitted threshold or critical-q claim."""
from stats40 import *


def dimensions(table, vectors, dest, verify=True):
    """Same 2,000 paired draws, means before logs and adjacent log differences as edge39."""
    lookup=table.set_index(['L','u','site'],verify_integrity=True).sort_index()
    if verify:
        ref=read(next(W.glob('04_*/local.csv')))
        ref['u']=(10000*ref.q).round().astype(int)
        ref=ref.set_index(['u','site','low'],verify_integrity=True).sort_index()
        mg=read(next(W.glob('02_*/means.csv')))
        mg['u']=(10000*mg.q).round().astype(int)
        mg=mg.set_index(['u','site','L'],verify_integrity=True).sort_index()
    out=[];checks=[]
    for u in Q:
        for s in PRIMARY:
            a=[lookup.loc[l,u,s] for l in LS]
            if verify and u not in NEW:
                for l,src in zip(LS,a):
                    z=mg.loc[u,s,l]
                    for k in ['G','ell','GLo','GHi','ellLo','ellHi','n','graphs']:
                        equal(src[k],z[k],(u,s,l,k))
            for i,(l,h) in enumerate(zip(LS,LS[1:])):
                row=dict(u=u,q=u/10000,site=s,low=l,high=h,span=f'{l}-{h}',mid=math.sqrt(l*h),
                         nLow=a[i].n,nHigh=a[i+1].n)
                def v(ix,k):return np.r_[a[ix][k],vectors[LS[ix],u,s,k]]
                dg=np.log(v(i+1,'G'))-np.log(v(i,'G'))
                dl=np.log(v(i+1,'ell'))-np.log(v(i,'ell'))
                b=divide(dl,dg)
                add_ci(row,'b',b[1:],b[0])
                count=int(np.isfinite(b[1:]).sum())
                status=('missing' if not np.isfinite(b[0]) else 'insufficient_draws' if count<2 else
                        'nonpositive' if b[0]<=0 else 'crosses_zero' if row['bLo']<=0 else 'ok')
                row.update(status=status,validDraws=count,nonpositiveDraws=int((b[1:]<=0).sum()),
                           D=np.nan,DLo=np.nan,DHi=np.nan)
                if status=='ok':row.update(D=1/b[0],DLo=1/row['bHi'],DHi=1/row['bLo'])
                if verify and u not in NEW:
                    z=ref.loc[u,s,l]
                    require(status==z.status,(u,s,l,z.status,status))
                    for k in ['D','DLo','DHi','b','bLo','bHi']:
                        equal(row[k],z[k],(u,s,l,k),2e-8)
                    checks.append(dict(u=u,q=u/10000,site=s,low=l,high=h,bDiff=row['b']-z.b,DDiff=row['D']-z.D,status=status))
                out.append(row)
    require(len(out)==312,'local grid')
    save(dest/'local.csv',out)
    if verify:
        require(len(checks)==156,'edge39 grid')
        save(dest/'checks39.csv',checks)
    return pd.DataFrame(out)

def contrasts(table,vectors,dest,sizes):
    idx=table.set_index(['L','u','site'],verify_integrity=True).sort_index()
    records=[];shifts=[];store={}
    for l in sizes:
        for s in PRIMARY:
            for k in ['ell','Dmax','G','shortG','density']+(['Rshort','retained'] if s in MAJOR else []):
                vals=np.array([np.r_[idx.loc[l,u,s].get(k,np.nan),vectors.get((l,u,s,k),np.full(B,np.nan))]
                               for u in Q[1:]])
                delta=np.diff(vals,axis=0)
                store[l,s,k]=delta
                finite=np.isfinite(delta).all(axis=0)
                score=np.where(finite,np.abs(delta),-1.)
                win=(score==score.max(axis=0))&finite
                votes=divide(win[:,1:].astype(float),win[:,1:].sum(0))
                for j,(a,b) in enumerate(zip(Q[1:],Q[2:])):
                    row=dict(L=l,site=s,metric=k,qLow=a/10000,qHigh=b/10000,lowValue=vals[j,0],highValue=vals[j+1,0],
                             largestAbsolute=bool(win[j,0]),valid=int(finite[1:].sum()),
                             share=np.nanmean(votes[j]) if finite[1:].any() else np.nan)
                    add_ci(row,'difference',delta[j,1:],delta[j,0],check=k!='Dmax')
                    records.append(row)
                if l==sizes[0]:continue
                prev=sizes[sizes.index(l)-1]
                for j,(a,b) in enumerate(zip(Q[1:],Q[2:])):
                    y=delta[j]-store[prev,s,k][j]
                    row=dict(low=prev,high=l,site=s,metric=k,qLow=a/10000,qHigh=b/10000)
                    add_ci(row,'change',y[1:],y[0],check=k!='Dmax')
                    shifts.append(row)
    save(dest/'adjacent_q.csv',records)
    if shifts:save(dest/'size_changes.csv',shifts)
    return pd.DataFrame(records)

def format_num(x):
    return f'{x:.4f}' if np.isfinite(x) else '—'
def ci(x,k):
    return f'{format_num(x[k])} [{format_num(x[k+"Lo"])}, {format_num(x[k+"Hi"])}]' if pd.notna(x[k]) else '—'

def compare(dest,guard,early=False,verify=True):
    sizes=[512] if early else LS
    summary=pd.concat([read(dest/f'summary{l}.csv') for l in sizes],ignore_index=True)
    hist=pd.concat([read(dest/f'histories{l}.csv') for l in sizes],ignore_index=True)
    require(len(hist)==600*len(sizes) and hist.run.is_unique and hist.pair_seed.is_unique and hist.path_seed.is_unique,'history duplication')
    require(len(hist[hist.u.isin(NEW)])==300*len(sizes),'origin')
    data=summary[summary.site.isin(PRIMARY)].copy()
    require(len(data)==len(sizes)*78 and not data.duplicated(['L','u','site']).any(),'grid')
    vectors={}
    for l in sizes:
        for u in Q:
            guard()
            with np.load(dest/f'draws{l}_{u}.npz') as ar:
                for key in ar.files:
                    s,k=key.split('_',1)
                    if s in PRIMARY:
                        require(ar[key].shape==(B,),key)
                        vectors[l,u,s,k]=ar[key]
    save(dest/'main.csv',data)
    local=dimensions(data,vectors,dest,verify) if not early else None
    adj=contrasts(data,vectors,dest,sizes)
    infl=pd.concat([read(dest/f'influence{l}.csv') for l in sizes],ignore_index=True)
    inf=infl.groupby(['L','site','u','metric'],as_index=False).agg(
         looMin=('estimate','min'),looMax=('estimate','max'),maxDeviation=('delta',lambda x:x.abs().max()))
    save(dest/'graph_sensitivity.csv',inf)
    report(dest,sizes,data,adj,local,inf,early,test=not verify)

def report(dest,sizes,data,adj,local,inf,early,*,test=False):
    reportname='L512.md' if early else 'REPORT.md'
    a=data.set_index(['L','site','u']).sort_index()
    inf=inf.set_index(['L','site','u','metric']).sort_index()
    lines=['# 張り替え率0.05～0.06で経路短縮と距離構造はどう変わるか',
           '','動作確認用の仮想数値。研究結果として使用しないこと。' if test else
           'L=512の先行集計。サイズ依存性は全サイズ版で検討する。' if early else
           '5サイズの比較。既存履歴1,500件を同一seedで再生し、edge38の比較群1,500件と照合した。新たな独立履歴はない。','',
           '## 比較の読み方','',
           '周期格子、N=L²、C=N。要求内も辺単位で追跡し、同率なら最初の最大低下の直前を採用した。Pは最大成分率、pは辺削除率。指定Pを初めて下回った辺の両側から近い方を選び、同距離では直前とした。初期未達は欠測。',
           '各条件10初期網×10反復。q=0のみ固定格子上の独立100履歴。最大64始点、平均距離ℓは自分自身を除く最大成分内の値。95%区間は2,000回の百分位法。初期網単位（q=0は履歴単位）で同じ履歴の全観測点と変数を一緒に抽出し、サイズ・q間は独立に扱う。独立網は各10個であり、多重比較の補正や有限サイズの系統差は含まない。',
           'Rは張り替え辺をすべて除いた後の最大成分V₀の同じ頂点対で、1−距離あり/距離なしを履歴ごとに計算した平均。辺ありの経路はV₀外を通過できる。|V₀|/Gが小さいと、Rが小さくても接続維持への効果は大きい可能性がある。指定外Pに偶然存在するV₀値は比較から除外した。','',
           '## 主要比較','']
    for s in ['P90','P80','P70','P60','P50']:
        lines+=['### P='+s[1:]+'/100','',
               '|L|q|ℓ [95%区間]|R [95%区間]|R有効数|V₀割合|GCC内張替辺数|Dmax|D(16)|V(16)/G|実測P|MAE|最大低下で通過|採用後割合|',
               '|---:|---:|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
        for l in sizes:
            for u in Q:
                z=a.loc[l,s,u]
                lines.append(f'|{l}|{u/10000:.4f}|{ci(z,"ell")}|{ci(z,"Rshort")}|{z.RshortN:.0f}|{z.retained:.4f}|{z.shortG:.2f}|{z.Dmax:.3f}|{z.D16:.3f}|{z.fraction16:.3f}|{z.P:.5f}|{z.MAE:.5f}|{z.cross_jump:.0f}|{z.after:.3f}|')
        lines+=['','以下は隣接q間でRの絶対差が最も大きかった区間。差の符号は高q側から低q側を引いた向き。再抽出割合は同じ区間が最大になった割合で、同率は等分した。','']
        largest=adj[(adj.site==s)&(adj.metric=='Rshort')&adj.largestAbsolute]
        for z in largest.itertuples():
            r=largest.loc[z.Index]
            lines.append(f'- L={z.L}  {z.qLow:.4f}～{z.qHigh:.4f}  差 {ci(r,"difference")}  再抽出割合 {z.share:.1%}')
        if len(sizes)>1:
            lines+=['','サイズ間で最大差の候補区間が異なる。' if largest.qLow.nunique()>1 else '観測したサイズで最大差の候補区間は共通だった。']
        lines+=['']
    lines+=['## 初期網と観測位置の感度','',
           'P=0.8で初期網を一つずつ除外したときのRの最大絶対変化と、P=0.5での通過直前・直後のRを示す。許容誤差別、最大低下前・後、通過区分別の件数と区間はsensitivity表に収録した。少数の網に絞られた区間は不安定である。','',
           '|L|q|最大変化|P=0.5直前|直後|±0.01の件数|±0.02の件数|','|---:|---:|---:|---:|---:|---:|---:|']
    for l in sizes:
        sens=read(dest/f'sensitivity{l}.csv').set_index(['site','u','subset']).sort_index()
        for u in Q[1:]:
            z=a.loc[l,'P50',u];i=inf.loc[l,'P80',u,'Rshort']
            left=sens.loc['P50',u,'left'];right=sens.loc['P50',u,'right']
            lines.append(f'|{l}|{u/10000:.4f}|{i.maxDeviation:.4f}|{left.Rshort:.4f}|{right.Rshort:.4f}|{z.within01:.0f}|{z.within02:.0f}|')
    lines+=['','## 距離別の構造とサイズ依存性','',
           'Newman & Watts（1999）式(24)を参考に、D(r)=r〈A(r)〉/〈V(r)〉を計算した。代表曲線の最大値がDmaxである。小距離は離散性、大距離は飽和の影響を受ける。固定距離での到達割合と全頂点到達フラグを併記した。最大点の選択や離散的なピーク位置により再抽出値が偏り得るため、peakShiftとpeakOutsideも確認する。']
    if not test:
        lines+=['','### 固定距離での有効次元と到達割合','',
                '各セルにD(r)と到達割合を併記した。全到達以降は飽和と表記する。','',
                '|L|P|q|r=8|r=16|r=32|r=64|r=128|','|---:|---:|---:|---|---|---|---|---|']
        for l in sizes:
            for s in MAJOR:
                for u in Q:
                    y=a.loc[l,s,u]
                    vals=['飽和' if y['saturated'+str(k)] else f'{y["D"+str(k)]:.3f} / {y["fraction"+str(k)]:.2%}' for k in (8,16,32,64,128)]
                    lines.append(f'|{l}|{s}|{u/10000:.4f}|'+ '|'.join(vals)+'|')
        lines+=['','### P=0.80での隣接区間の対照','',
                'Rの増減はパーセントポイントで示す。各列は高q側から低q側を引いた。','',
                '|L|q区間|Rの変化|成分内張替辺数の変化|ℓの変化|V₀割合の変化|','|---|---|---:|---:|---:|---:|']
        for l in sizes:
            for u,v in zip(Q[1:],Q[2:]):
                y,z=a.loc[l,'P80',u],a.loc[l,'P80',v]
                lines.append(f'|{l}|{u/10000:.4f}～{v/10000:.4f}|{100*(z.Rshort-y.Rshort):+.2f}|{z.shortG-y.shortG:+.2f}|{z.ell-y.ell:+.3f}|{z.retained-y.retained:+.4f}|')
    if not early:
        lines+=['','式(26)を最大連結成分に応用し、隣接するサイズ対でb=Δlog〈ℓ〉/Δlog〈G〉を計算した。通常の平均距離と実測Gを平均してから対数を取った。bまたは区間下限が非正ならDを保留した。短絡辺追加モデルの原論文と張り替え格子上のSPPは異なる。','',
               '|P|q|D 64→128|128→256|256→512|512→1024|最終対のb|','|---|---|---|---|---|---|---|']
        for s in ['init']+MAJOR:
            for u in Q:
                z=local[(local.site==s)&(local.u==u)].sort_values('low')
                lines.append(f'|{s}|{u/10000:.4f}|'+ '|'.join(ci(r,'D') for _,r in z.iterrows())+'|'+ci(z.iloc[-1],'b')+'|')
    lines+=['','## 結論の範囲','',
           '隣接区間は等間隔の5水準から探索的に選んだ。最大の区間を選んだ後の点別区間には選択の影響がある。滑らかな変化でも有限個の区間に差が集中し得る。単一の区間やサイズから臨界qや無限系でのスモールワールド性を特定できない。残存本数、V₀割合、経路短縮率、距離曲線を分けて評価する。','',
           '[Newman & Watts (1999), Scaling and percolation in the small-world network model](https://arxiv.org/pdf/cond-mat/9904419#page=7)']
    (dest/reportname).write_text('\n'.join(lines)+'\n',encoding='utf-8')
