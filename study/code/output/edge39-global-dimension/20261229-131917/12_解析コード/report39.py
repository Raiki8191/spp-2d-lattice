"""Results-driven Japanese interpretation. Never hard-code a hypothesis as a finding."""
from estimate39 import MAJOR,QS,SITES,LS, np, pd

METHODS="""# 最大連結成分のサイズと平均距離

[Newman & Watts (1999), 式(24)と式(26)](https://arxiv.org/pdf/cond-mat/9904419#page=7) を参照した。
式(24)の D(r) は一つの系の中で到達体積 V が距離 r とともにどう増えるかを測る。edge38では rA(r)/V(r) を使った。到達先が尽きるとこの量は低下する。
式(26)は系の大きさと代表距離の関係 d log N / d log ℓ を用いる。
ここでは短絡辺追加モデルの式を、張り替えとSPPを受けた最大連結成分に応用する。元論文のモデルの再現ではない。

## 観測と推定

周期正方格子、C=N=L²。SPPの要求中も辺を順に取り除いた再構成を使う。初期、指定した最大連結成分率Pの初回通過の近い側、最大低下辺の1本前を区別する。辺削除率pとは別である。
各条件で実測Gと最大成分内の通常の平均最短経路長ell（最大64始点、自分自身を除く）を同じ対象履歴で平均してから自然対数を取る。目標P×NやV₀上のwithEllで代用しない。
log 平均ell = a + b log 平均G をサイズごとに等重みでOLS推定する。最大サイズは1024、最小サイズはAで64、Bで128、Cで256。D=1/bは各観測範囲の代表値である。
隣接するサイズでは b=Δlog 平均ell / Δlog 平均G。横軸はサイズの幾何平均。Dの区間はbの95%区間の両端を逆順に反転した。b≦0または区間が0に達するときはDを空欄としてbを残す。欠測したサイズを飛ばして当てはめない。

## 精度と対照

edge38の2,000回の再抽出系列を照合し、主解析のGとellには保存済みの値を用いた。q>0では初期網10個から復元抽出で10個を選び、各網のSPP全10反復を一組として保持する。q=0では格子が固定のため個々のSPP履歴を単位として100履歴を復元抽出する。サイズ・qごとに乱数系列 [3800,L,round(10000q)] を分け、同じ履歴の地点間、変数間、重複するサイズ対の対応を維持する。感度分析では同じ重みを対象履歴に限定し再規格化する。
区間は有効な再抽出値の2.5、97.5百分位。点ごとの探索的な区間で、多重比較、有限サイズの偏りや始点数の系統差は含まない。特に独立網が10個で、部分集合ではさらに少なくなる。単一単位しか寄与しない場合の幅0は精度の証拠にならない。D差は両側が安定な場合の正の傾き同士で算出した。
主結果は指定Pに近い側。許容差0.01、0.02、最大低下前のみ、通過直前のみ、直後のみの再推定を別掲。対象が変わるため部分集合の結果を主結果と交換しない。初期からP未満は欠測とした。
経路短縮率は短絡辺除去後の最大成分V₀を使った既存のRshort。頂点割合が小さい場合、最大成分全体に対する短縮効果とは異なる。両者は重点5地点で併記する。相関から因果を判定しない。
べき型 ell=aG^b は対数OLSに加え距離の二乗誤差でも推定し、対数型 ell=a+b log G と距離尺度で比較する。Hでは64～512のみで学習し、1024の実測Gを与えてellを予測。予測誤差は予測/実測−1。RMSEは非負で、再抽出時の残差変動を含むため特に完全一致近傍で百分位区間が点推定を含まない場合がある。候補はどちらも2係数で、5サイズの小さな差だけでは関数形を確定できない。
"""
DICTIONARY="""# ファイルの読み方

- 02 の inventory.csv は対象個票、sources.csv は照合元の相対パスとハッシュ。paired*.csv.gz は1履歴・1地点のスカラー値。runが履歴、idが初期網の計算バッチ。q=0の独立性はrun単位。
- means.csv は主解析。initは開始前、P90等は指定P、jumpは最大低下直前。nは有効履歴、graphsは網数、unitsは独立単位、missingは初期から指定値未満。G、ellは履歴平均、Pは実測率の平均、MAEは狙ったPからの平均絶対偏差。before、jump、afterは通過の時期、afterFractionは採用状態が最大低下辺の削除以降の割合。Rshortは経路短縮率、retainedは|V₀|/G。Nの接尾辞は有効件数。
- 03～07 の global、local、inverse、by_q、by_P は推定値と表示順の違う表。bが傾き、Dがその逆数。Lo、Hiは95%区間の下限・上限。statusに欠測、傾き非正、区間の0到達、有効抽出不足を記録。validDrawsは有効な抽出数。nonpositiveDrawsは非正の抽出数。
- size_change は最大対−最小対（large-small）、最大対−直前対（last-step）、範囲C−A、同じ地点でのq=0との差、q間の差の最大対−最小対（gap-change）。差の向きは常にq=0.06−0.05。末尾nは有効な抽出数。
- 08 の models はモデル別、predictions はサイズ別、model_changes はB−A、edge38_check は既存係数・予測・残差・RMSEの照合。lossは最小化した誤差の尺度。relativeResidualは実測から予測を引き実測で割るのでrel1024と符号が逆。
- 09 の differences、mean_differences はq=0.06−0.05。10 は主解析の通過履歴数、部分集合別平均・推定、非安定条件。preは採用状態が最大低下前、leftとrightは目標通過辺の両側。
- 再作図は展開先で python -B 12_解析コード/plots39.py --out redrawn を実行する。出力先は新規フォルダ。02、03、04のmeans.csv、global.csv、local.csvが必要。空欄は欠測または推定不能。図の線は観測点を結び、平滑化や欠測補間はしていない。
"""

def fmt(v):
    return f'{v:.4f}' if pd.notna(v) and np.isfinite(v) else '—'
def interval(r,k='D'):
    if pd.isna(r[k]):return '—'
    return f'{fmt(r[k])} [{fmt(r[k+"Lo"])}, {fmt(r[k+"Hi"])}]'
def site_name(s):
    return {'init':'開始前','jump':'最大低下直前'}.get(s,'P=0.'+s[1:])
def table(lines,heads):
    lines.extend(['','|'+'|'.join(heads.split())+'|','|'+'---|'*len(heads.split())])
def row(lines,*args):
    lines.append('|'+'|'.join(map(str,args))+'|')
def trend(x):
    if pd.isna(x.D):return 'D保留'
    if x.DLo>0:return '大きい'
    if x.DHi<0:return '小さい'
    return '差は不明瞭'
def report(f,means,local,glob,diff,delta,model,*,test=False):
    (f[1]/'METHODS.md').write_text(METHODS,encoding='utf-8')
    (f[2]/'README.md').write_text(DICTIONARY,encoding='utf-8')
    m=means.set_index(['q','site','L']).sort_index()
    d=local.set_index(['q','site','low']).sort_index()
    g=glob.set_index(['q','site','span']).sort_index()
    x=delta.set_index(['q','site','contrast']).sort_index()
    c=diff.set_index(['site','span'])
    gap=delta[delta.contrast=='gap-change'].set_index('site')
    lines=['# '+('模擬データによる動作試験・研究利用不可' if test else 'SPP進行中の最大連結成分の有効次元'),
           '',METHODS,'## 主な結果','',
           '10条件・5サイズで各100履歴。開始前のq=0における最大サイズ対のDは'+interval(d.loc[0.,'init',512])+
           '。SPP進行後は同じ地点のq=0実測値を基準にした。表の角括弧内は95%区間、—は欠測または不安定な推定。','',
           '「大きい」は最大サイズ対のDから最小対のDを引いた差の95%区間が正であることを示す。中間の全点が単調であることや発散を意味しない。']
    table(lines,'地点 D差が正のq 最大対でq=0と差を区別できないq 0.06−0.05の差の拡大量')
    for s in MAJOR:
        higher=[f'{q:.2f}' for q in QS if trend(x.loc[q,s,'large-small'])=='大きい']
        near=[f'{q:.2f}' for q in QS if q and trend(x.loc[q,s,'minus-q0-512-1024'])=='差は不明瞭']
        row(lines,site_name(s),', '.join(higher) or 'なし',', '.join(near) or 'なし',interval(gap.loc[s]))
    lines+=['','差を区別できない場合も同等性が確認されたとはいえない。拡大量は最大対と最小対でのq間差の差。区間が0を含めば拡大方向は保留する。',
            '','## 事前仮説を照らす観測点','',
            'q=0.01の早期の格子への接近はq=0との差、0.05のP=0.8付近の変化と0.06以降の持続はサイズ対間の差で点検する。']
    table(lines,'q 地点 D最小対 D最大対 最大対−最小対 最大対−直前対 最大対での対格子差')
    for q in QS:
        for s in MAJOR:
            row(lines,f'{q:.2f}',site_name(s),fmt(d.loc[q,s,64].D),interval(d.loc[q,s,512]),
                interval(x.loc[q,s,'large-small']),interval(x.loc[q,s,'last-step']),
                interval(x.loc[q,s,'minus-q0-512-1024']) if q else '基準')
    lines+=['','### 仮説と観測の対応','']
    for q,sites in [(.01,['init','P90']),(.05,['P90','P80']),(.06,['P80','P50']),(.07,['P60','P50']),(.10,['P50']),(1.,['P50'])]:
        result=[]
        for s in sites:
            r=x.loc[q,s,'large-small']
            a=x.loc[q,s,'minus-q0-512-1024']
            direction=('最大対のほうが大きい' if r.DLo>0 else '最大対のほうが小さい' if r.DHi<0
                       else '大小の判別を保留')
            result.append(f'{site_name(s)}は{direction}（最大対の対格子差 {interval(a)}）')
        lines.append(f'- q={q:.2f}  '+ '。'.join(result)+'。')
    lines+=['','最大対と直前対の差が0と区別できない場合、増加の鈍化と統計精度不足を識別できない。有限な一定値への収束、無限次元への発散、スモールワールド性の消失はいずれも断定しない。','',
            '## q=0.06と0.05の差と経路短縮の対応','',
            '差の向きは0.06から0.05を引いたもの。大きいサイズ対のDとL=1024の短縮率を同じ地点で比較する。']
    table(lines,'地点 D差64→128 D差128→256 D差256→512 D差512→1024 逆数差512→1024')
    for s in SITES:
        row(lines,site_name(s),*[interval(c.loc[s,f'{l}-{2*l}'],'Ddiff') for l in LS[:-1]],
            interval(c.loc[s,'512-1024'],'bDiff'))
    table(lines,'q 地点 D最大対の大小 Rshort(1024) V₀割合 実測P MAE 最大低下を通過 採用後割合 有効履歴 網数')
    for q in QS:
        for s in MAJOR[1:]:
            a=m.loc[q,s,1024]
            row(lines,f'{q:.2f}',site_name(s),trend(x.loc[q,s,'large-small']),interval(a,'Rshort'),
                fmt(a.retained),fmt(a.P),fmt(a.MAE),int(a.jump),fmt(a.afterFraction),int(a.n),int(a.graphs))
    lines+=['','正の経路短縮とDのサイズ差が同じ地点で現れるかを比較した。対象はq>0で両方の区間を評価できる組。短縮率の下限が0より大きいことと、Dの最大対−最小対の下限が0より大きいことをそれぞれの目安とした。']
    table(lines,'地点 比較可能なq数 両方が正 短縮のみ明瞭 D増加のみ明瞭 どちらも不明瞭')
    for s in MAJOR[1:]:
        pairs=[(m.loc[q,s,1024].RshortLo,x.loc[q,s,'large-small'].DLo) for q in QS if q]
        valid=[(a>0,b>0) for a,b in pairs if np.isfinite(a+b)]
        row(lines,site_name(s),len(valid),*[valid.count(k) for k in [(True,True),(True,False),(False,True),(False,False)]])
    lines+=['','ここでの不明瞭は正の方向を確認できない場合を指し、負の差も含む。短縮率の測定対象はV₀に制限されるため、両指標の不一致もあり得る。','',
            '## P=0.5の通過時点に対する感度','',
            '左右で大きく変化する場合、指定Pに近い側を使う結果は通過時点の選び方にも依存する。少数の網に限られる部分集合には特に注意が必要。']
    sens=pd.read_csv(f[10]/'sensitivity_dimensions.csv',dtype={'subset':str})
    ss=sens[(sens.site=='P50')&(sens.span=='512-1024')].set_index(['q','subset'])
    table(lines,'q 主解析 誤差≦0.01 誤差≦0.02 最大低下前 通過直前 通過直後')
    for q in QS:
        row(lines,f'{q:.2f}',fmt(d.loc[q,'P50',512].D),*[fmt(ss.loc[q,t].D) if (q,t) in ss.index else '—' for t in ('0.01','0.02','pre','left','right')])
    lines+=['','## 推定範囲とモデルの比較','',
            'Dは対数OLS、RMSEはAの距離尺度、予測誤差はHの符号付き相対誤差。モデル比較は両方とも距離の二乗誤差を最小化した。']
    table(lines,'q 地点 D(A) D(B) D(C) RMSEべき RMSE対数 1024誤差べき 1024誤差対数')
    fits=model[model.loss=='ell'].set_index(['q','site','span','model'])
    for q in QS:
        for s in MAJOR+['jump']:
            row(lines,f'{q:.2f}',site_name(s),*[fmt(g.loc[q,s,j].D) for j in 'ABC'],
                *[fmt(fits.loc[q,s,span,name][col]) for span,col in [('A','rmse'),('H','rel1024')] for name in ('power','log')])
    missing=means[means.n<100]
    lines+=['','## 欠測と不安定性','',f'有効履歴数が100未満の条件は{len(missing)}件。主解析でDを示せない推定は全範囲・隣接対を合わせて{sum(local.status!="ok")+sum(glob.status!="ok")}件。']
    if len(missing):
        table(lines,'q L 地点 有効履歴')
        for a in missing.itertuples():row(lines,a.q,a.L,site_name(a.site),a.n)
    lines+=['','全地点の内訳と推定に使った独立単位数は02、感度分析は10、補足の比較は06～09に収録した。']
    (f[13]/'REPORT.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
