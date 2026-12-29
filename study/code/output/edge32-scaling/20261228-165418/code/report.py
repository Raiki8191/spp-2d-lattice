from core import *
def pivot(a,key,values):
 t=a.pivot(index=key,columns='var',values=values)
 t.columns=['_'.join(c) for c in t.columns]
 return t.reset_index()
def make():
 def get(s):return read(O/(s+'.csv'))
 def locked(s):return get('locked/'+s)
 def primary(d):return d[d.range=='C']
 f=locked('fits');c=primary(f);h=get('holdout');scores=locked('scores');cv=locked('crossvalidation')
 t1=pivot(c,['q'],['ols','opt','gap','ols_lo','ols_hi','opt_lo','opt_hi','gap_lo','gap_hi'])
 t2=scores[scores.method=='OLS'].merge(scores[scores.method=='KS'],on=['q','var','range'],suffixes=('_ols','_ks'))
 t2['improvement_pct']=100*(1-t2.meanKS_ks/t2.meanKS_ols)
 validation=cv.groupby(['q','range','var','method']).meanKS.mean().unstack().reset_index()
 t2=t2.merge(validation.rename(columns={'OLS':'cvOLS','KS':'cvKS'}),on=['q','range','var'])
 t3=pivot(pd.concat([f,get('history')]),['q','range'],['ols','ols_lo','ols_hi','R2'])
 t4=pivot(f,['q','range'],['delta','delta_lo','delta_hi','monotoneDown'])
 t5=pivot(get('all_local'),['q','L','upper'],['est','est_lo','est_hi'])
 t6=pivot(h[h.model!='C_unit'],['q','model'],['relativeError','KS512','KSmean','W512','Wmean','pred','mean'])
 order=locked('order_fits');means=locked('order_means')
 t7=order.pivot(index=['q','order'],columns='metric',values=['est','est_lo','est_hi','paired','paired_lo','paired_hi'])
 t7.columns=['_'.join(c) for c in t7.columns]
 t7=t7.reset_index().merge(means[means.metric=='J'][['q','order','L','est','est_lo','est_hi']].rename(columns={'est':'meanJ','est_lo':'meanJ_lo','est_hi':'meanJ_hi'}),on=['q','order'])
 noise=read(A/'power_noise.csv');noise=noise[noise.L==512];save('noise_reference.csv',noise)
 rows=[]
 for q in Q:
    for l in L+[1024]:
        high=l==1024 and q in [.05,.06,.07]
        n=noise[(noise.q==q)&(noise.n==200)].p95.max()
        rows.append(dict(q=q,L=l,current=200 if l==1024 else 1000,priority='高' if high else '中' if l==1024 else '低',additional=800 if high else 0,reason=('変化領域。累計1000件へ。' if high else '対照候補、必要時のみ。' if l==1024 else '既に1000件。まず最大サイズの精度を確認。')+(f'現状の参考KS95%点最大 {n:.3f}' if l==1024 else '')))
 for i,a in enumerate([t1,t2,t3,t4,t5,t6,t7,rows],1):save(f'tables/T{i}.csv',a)
 wide=primary(t2).merge(h[h.model=='C_OLS'],on=['q','var']).merge(h[h.model=='C_KS'],on=['q','var'],suffixes=('_A','_B'))
 save('generalization.csv',wide)
 def text(a):return '\n~~~\n'+a.round(5).to_string(index=False)+'\n~~~\n'
 lines=['# 辺単位SPPの分布スケーリングと大サイズ検証','対象は始点順の最大辺低下直前。P列は b、S列は g。主解析Cは L=64,128,256,512。Bは128から、Dは32から512まで。Aは従来の128〜1024を流用した比較専用。','## 平均指数と分布最適指数（表1）',text(t1[['q','ols_P','opt_P','ols_S','opt_S','gap_P','gap_S']]),'## 同一標本・5分割交差検証・大サイズ検証','下表で cv は学習に含めないグラフでの平均KS。KSmean_A/B はそれぞれ主解析の平均指数/KS指数とL=1024の平均KS。ここでの列末のA,Bは推定範囲の記号とは別。',text(wide[['q','var','meanKS_ols','meanKS_ks','improvement_pct','cvOLS','cvKS','KSmean_A','KSmean_B','KS512_A','KS512_B']])]
 n=len(wide);better=wide.meanKS_ks<wide.meanKS_ols;general=wide.KSmean_B<wide.KSmean_A
 lines+=['## 12項目への回答',
 '1. 平均の有限範囲の傾きとしてOLSを採用できる。R²が小さいとき、特に傾きがほぼ0なら、locked/residual.csv の対数残差と局所傾きを併読する。単一べき則の成立を前提にしない。',
 f'2. 同じ標本上でKS最適指数が平均KSを小さくしたのは{better.sum()}/{n}項目。探索と評価を同じデータで行うため、改善には過適合を含み得る。',
 f'3. 5分割の未使用グラフで改善したのは{(wide.cvKS<wide.cvOLS).sum()}/{n}項目。1024対推定サイズの平均KSで改善したのは{general.sum()}/{n}項目、学習と1024の両方で改善したのは{(better&general).sum()}項目。僅差を優劣と断定しない。']
 nonzero=lambda d,key:(d[key+'_lo']>0)|(d[key+'_hi']<0)
 tail=primary(locked('tails'))
 lines+=[f'4. CV傾きδの95%区間が0を含まないのは{nonzero(c,"delta").sum()}/{n}項目。90%点と10%点の指数差では{nonzero(tail,"p90minus10").sum()}項目。正の倍率はCVも平均規格化分布も変えない。相対幅の差は指数変更では解消しない。',text(primary(t4))]
 shape=get('all_shape');delta=locked('cv_diff');s=shape[(shape.q==.07)&(shape['var']=='S')].sort_values('L')
 row=c[(c.q==.07)&(c['var']=='S')].iloc[0];sub=delta[(delta.q==.07)&(delta['var']=='S')&(delta.upper==512)]
 mono=(np.diff(s.cv.values[:5])<0).all()
 lines+=[f'5. q=0.07のSのCVは32〜512で'+('単調減少。' if mono else '単調減少ではない。')+f'主解析δ={row.delta:.4f} [{row.delta_lo:.4f}, {row.delta_hi:.4f}]。'+('一定CVに対する反証がある。' if row.delta_hi<0 else '一定CVを排除できない。')+f'64〜512の再標本で全段階が減少した割合は{row.monotoneDown:.1%}。この割合は帰無仮説のp値ではない。',text(s[['L','cv','cv_lo','cv_hi']]),text(sub[['L','upper','diff','diff_lo','diff_hi','ratio','ratio_lo','ratio_hi']])]
 fix=primary(locked('fixed'));lines+=['6. 固定候補との整合性。差の95%区間が0を含む場合を「整合」と表記する。仮説を証明する意味はない。']
 for a in fix.itertuples():
    lines.append(f'- q={a.q:g} {a.var} 候補{a.candidate:g}　平均は'+('整合' if a.olsDiff_lo<=0<=a.olsDiff_hi else '区間外')+'、KSは'+('整合' if a.optDiff_lo<=0<=a.optDiff_hi else '区間外')+f'。平均の差 [{a.olsDiff_lo:.4f},{a.olsDiff_hi:.4f}]、KSの差 [{a.optDiff_lo:.4f},{a.optDiff_hi:.4f}]。')
 lines+=['7. 変化領域の比較。B〜Dの幅と局所指数を分けて読む。']
 for q in [.05,.06,.07]:
    for v in V:
        z=f[(f.q==q)&(f['var']==v)];a=z[z.range=='C'].iloc[0]
        w=tail[(tail.q==q)&(tail['var']==v)].iloc[0]
        cv0=shape[(shape.q==q)&(shape['var']==v)].sort_values('L')
        trend=get('all_local');p=trend[(trend.q==q)&(trend['var']==v)].sort_values('L').est.values[:4]
        lines.append(f'- q={q:g} {v}　OLS範囲 {z.ols.min():.4f}〜{z.ols.max():.4f}。Cの最適−平均 {a.gap:.4f} [{a.gap_lo:.4f},{a.gap_hi:.4f}]。CV(64→512) {cv0.cv.iloc[1]:.4f}→{cv0.cv.iloc[4]:.4f}。90%−10%点指数差 {w.p90minus10:.4f}。局所指数32→512 '+', '.join(f'{i:.4f}' for i in p)+'。')
 lines+=['サイズ窓と分位点で値が変わる可能性を示した。ここから漸近的な転移点やクロスオーバーの存在は断定できない。']
 paired=order[(order.order!='source')&(order.metric!='J')]
 lines+=[f'8. 削除順序による個票変化とは別に、Bで始点順との対応付き指数差の区間が0を外れたのは{nonzero(paired,"paired").sum()}/{len(paired)}項目。',text(paired[['q','order','metric','paired','paired_lo','paired_hi']]),
 '9. 1024はq>0で独立20グラフ。512経験分布からの独立二群再抽出に基づく参考値は下表。固定倍率が共通の帰無モデルで、予測区間や有意差判定には使わない。',text(noise.groupby('n').p95.agg(['min','max']).reset_index()),
 '10. 卒業研究の平均量の指数には事前指定Cの無加重OLS、分布一致の診断にはKS最適化を併記する。KS最小化は別の推定対象であり、平均の指数を置き換える根拠にはならない。',
 '11. 追加するならまず1024の0.05、0.06、0.07を各80新規グラフ×10反復の候補とする。標本数を揃える設計であり、検出力から求めた必要最小数ではない。今回は実施していない。',
 '12. 言えるのは調べたサイズでの平均と分布の差、未使用サイズでの予測成績まで。転移次数、普遍性、漸近指数の確定には至らない。']
 lines+=['## 検証範囲・再現条件',
 'edge31の完了、エラー、最終ZIP、22,400再生履歴と元の観測列を確認。32と64の計14,000件はedge25のEdge.observe、Trial.simulateと元stats.csv→trials.csv→sample.csvの照合による。削除列の再生対象外。graph_idの共用は10反復の設計。入力記録はinputs.json参照。',
 '推定はlog算術平均対log N。OLSのみPで符号反転、分位点と局所指数も同じ符号規約。CVは標本標準偏差/平均。分位点0は対数回帰せずinvalidに計上。区間はグラフ単位、q=0は履歴単位の対応付きパーセンタイル95%。10,000回、KSは最初の5,000回でその都度再最適化。多重比較未補正。モデル誤差・サイズ窓誤差は含まない。5分割も同じ単位。seedは[321228,100q,L]、分割は[324,100q]。',
 'ECDFの最大差を全サイズ対で等重み平均。Bhattacharjee & Seno (2001) の評価式とは異なる。相対WはWasserstein-1を両平均の平均で割る。bは−0.10〜0.40、gは0.30〜1.20を0.001刻み、最小付近±0.01を0.0001刻み。端点では拡張。同率は最小指数。tiesとtieMin/Maxは詳細格子の同率点の数と両端で連続区間とは限らない。Java補助計算では両方向の片側KSの単調性から区間下限を計算し、改善不能な区間だけ省く。個票の点推定でPython全探索と照合。',
 'FROZEN.jsonで全推定ファイルを固定後に1024で検証。既存研究で1024は閲覧済みなので完全な盲検ではない。予測平均は各傾きで推定範囲の平均対数残差が0になる切片を使用。T6は予測/実測−1、KS512と各推定サイズとの平均を区別。固定候補はCの切片。平均規格化は観測平均を使うため予測対象外。0.10,1の候補はKim & Radicchi Fig.3の比較値で、同一モデルの正解値ではない。',
 'tables/T1〜T8は順に主指数、改善率、範囲、CV傾き、局所指数、予測、削除順、追加案。T7のest_Jはジャンプ指数、meanJはサイズ別平均。locked/には全範囲の推定、対比較、交差検証、探索曲線。main/は簡潔な図、detail/は比較図。橙の最終点は1024を使う。分位点図の破線は平均指数。objective_1は拡大図。分布は共通30ビンで各サイズの面積1。unitとECDFは全サイズの平均規格化分布。',
 '再現は同じ構成の新しい日時フォルダにcodeだけをコピーしてpython -B code/run.py を実行。PythonとJDKが必要。中断時は同じコマンドで再開。draws.npz の先頭は元標本。metricsはサイズ順にPm,Sm,J,CV_P,CV_S、quantはサイズ・P/S・10,25,50,75,90%、orderはBのサイズ・始点/逆/無作為・metrics順、optはB,C,DとP/S。']
 (O/'REPORT.md').write_text('\n\n'.join(lines),encoding='utf8')

