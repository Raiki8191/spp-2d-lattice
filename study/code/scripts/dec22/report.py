from design import *
import pandas as pd
a=BASE/'full'
c=pd.read_csv(a/'coverage.csv')
b=pd.read_csv(BASE/'benchmark.csv')
fit=pd.read_csv(a/'before/fits.csv')
z=pd.read_csv(a/'before/F0_changes.csv')
u=pd.read_csv(BASE/'conditional/correlation.csv')
o=[]
def line(x=''):o.append(x)
def header(x):
 line();line('|'+x+'|');line('|'+'---|'*(x.count('|')+1))
def row(*x):line('|'+'|'.join(map(str,x))+'|')
line("""# 12月22日　追加実験の準備と保存履歴の再解析
本番は未開始。確定計画だけで重点8水準に加え q=0.08、0.09 も共通4サイズになる。追加前のデータのみを記す。

## 1　研究方針
要求全体で P が最大低下する最初の位置を選ぶ。直前の最大成分内の距離 ℓ⁻、その成分から生成時の短絡辺を除いた最大残存部分の割合 F₀、N 基準の有効指数比を比較する。12月24日と完成版に引き継ぐ。α_jump は補助。辺単位は別扱い。

## 2・3　既存標本と取得状況
各欄は ℓ⁻ / F₀（測定件数）。確は確定計画、任は別枠。未測定をゼロとして扱わない。full/coverage.csv に全56条件のグラフ数、保存範囲、復元可否、対照の有効数、所要時間を収録した。""")
header('q|L=128|256|512|1024')
for q,t in c.groupby('q'):
 row(f'{q:g}',*[f'{r.ell:.1f} / {r.F0:.5f} ({r.measured})' if r.measured else r.plan[0] if '100' in r.plan else '任' for r in t.sort_values('L').itertuples()])
line("""
12月20日の選定を保ち、計測済み94,000件を再利用。L=512の12月17日標本は各qで20グラフ×500反復、詳細経路は各qで1件。旧標本と実験2289を足さない。q=0 は固定格子で4,000件の系列を採用。32条件の保存履歴44,711件のうち44,701件で新たに距離等を再集計。合計138,701件。上位の before、coverage.csv、measured.csv は各復元条件100件の動作確認であり、最終値には full/ 以下を使う。

## 4　履歴再解析
history_index.csv に初期辺と要求列、比較元の前後値を対応させた。History.java は経路の接続、両端、辺重複を検査し、逆順に要求全体を復元する。同率時は早い要求を採る。未観測の低下上限は停止時の最大成分サイズ−1。必要時は保存済みの延長記録で確定を確認した。P、S、r の前後6値を照合し、生成乱数で置換を識別。元の格子近傍に張り替わった辺も短絡辺に含む。最大64始点の距離と F₀ を再測定し、D_short_gcc と同数の格子辺を無作為に除く対照も求めた。打切り後の未削除辺はID順で列挙し、対照抽選に用いる。q=1 では格子辺がなく対照は NA。

固定格子のL=256で7件、1024で3件は保存区間後に最大低下が更新された。unavailable.csv 参照。延長記録の確定したイベント統計は残し、距離集計からのみ当該標本を外した。q=0 では構造上 F₀=1、両除去効果は0。欠測のある距離に選択の影響があり得る。""")
line(f"\n実測作業秒の合計を5並列で割った再解析時間は約{c.est_all_min_5workers.sum():.1f}分。入出力の競合と各バッチの終了待ちで変動する。")
header('q|F₀(1024)−F₀(512)|95%区間')
for r in z.query('L1==512 and L2==1024').itertuples():row(f'{r.q:g}',f'{r.F0_2_minus_1:+.5f}',f'[{r.lo:+.5f}, {r.hi:+.5f}]')
line("""
L=512から1024への F₀ の変化は q=0.05で正、0.06で負。0.0575では正だが、0.05875では区間が0を含む。0.07 の1024は追加後に検討する。この結果だけで境界を定めない。

前回の距離個票と一致する1,100件で距離とF₀を再現した。L=256 の q=0.05、0.06 は前回の各100件から各190グラフ計1,000件まで広げ、グラフ等重みで集計した。前回の298.3と265.1から今回は295.8と262.9になった。""")
header('q|L|b⁻|g⁻|w|2b⁻+g⁻ [95%区間]|d_eff [95%区間]')
for q,t in fit[fit.scope=='available'].groupby('q'):
 t=t.set_index('metric')
 if 'd_eff' not in t.index:continue
 def val(k):
  x=t.loc[k];return f'{x.estimate:.4f} [{x.lo:.4f}, {x.hi:.4f}]'
 row(f'{q:g}',t.iloc[0].sizes,*[f'{t.loc[k].estimate:.4f}' for k in ['b_minus','g_minus','w']],val('2b_minus+g_minus'),val('d_eff'))
line("""
4点は主比較、3点は予備、2点は局所。d_eff は L 基準。1への一致を前提にしない。グラフ別に反復平均後、各グラフを等重みとし反復数で層別、q=0は試行を再抽出する。固定seedで10,000回、同一再標本で各指数と和を計算した。区間は百分位法。母幅と標準誤差は別。full/before に全区間、感度、隣接サイズ、差、分布、図を保存。サイズ範囲の系統誤差は区間に含まない。

## 5　L=512の14万件
conditional/scatter.png、overlap.png、bins.csv、common.csv、correlation.csv 参照。q別に幅0.01の P⁻ 区間内で30件以上かつ10グラフ以上を要求した。全14水準に重なる区間はない。以下3水準では [0.25, 0.49) の24区間を等重みで比較した。区間内は該当試行の平均。""")
header('q|全体の平均距離|共通域件数|調整後P⁻|調整後の平均距離|P⁻と距離の相関|同じグラフ内の相関|距離とJの残差相関')
for r in pd.read_csv(BASE/'conditional/common.csv').query("comparison=='0.05/0.06/0.07'").itertuples():
 s=u[u.q==r.q].iloc[0];e=c[(c.q==r.q)&(c.L==512)].iloc[0]
 row(r.q,f'{e.ell:.1f}',r.n,f'{r.standardized_P:.4f}',f'{r.standardized_ell:.1f}',*[f'{x:.3f}' for x in [s.raw_P_ell,s.within_P_ell,s.partial_ell_J]])
line("""
P⁻の分布をそろえると距離差は縮まり、特に0.06と0.07の間に差が残る。残差相関はq別にグラフ固定効果とP⁻の一次・二次項を除いた。最大成分の縮小が距離と関連することと整合する。条件付けは探索的で、短絡辺の因果効果や境界の証明にはならない。

## 6・7　追加条件
次表の各行100グラフ×10反復。重点8水準の追加補足は不要。14水準すべてをそろえる場合のみ別枠で各30×10。まず0.055と0.05625の128、次いで0.01と0.04の1024。合わせて1,200件。q=0の追加は不要。

## 8〜11　6並列での性能と保存
単位は秒。生成は初期化の一部、直前64始点BFSは試行の一部。初期化はグラフごと。試行は全履歴出力込み、ZIP作成前。差は同一seedの履歴ありとなしのZIP込み壁時計差。""")
header('q|L|実測件数|生成|初期化|試行|直前BFS|対応BFS等|差|ZIP差|1,000件の時間(h)|全保存GiB')
for r in b.itertuples():row(f'{r.q:g}',r.L,r.n,*[f'{x:.3f}' for x in [r.init_gen,r.init,r.wall,r.bfs_before_64,r.paired_seconds,r.extra_wall,r.extra_zip,r.hours6,r.FullGiB]])
line("""
同時負荷と順番の影響が大きく、q=1 の約34秒差や小格子の負の差を履歴単独のコストとは解釈できない。全保存時の初期化を10反復で割り、試行と圧縮を足して6並列で約17.7時間。検査等を含めて20〜24時間の余裕をみる。保証値ではない。別枠は低qの1024に0.07の時間を代用して約1.8時間。全保存は約5.9 GiBを見込む。

L=1024で同時6件を実行。作業セット観測最大は初期化638.4 MiB、試行575.7 MiB、空きRAM観測最小11.5 GiB。観測間のピークは不明。Javaは1プロセス -Xmx2304m、6並列を推奨。重い作業を併用する際は4並列へ。N=1,048,576、M=2,097,152、成分二乗和上限2⁴⁰、4097点の添字計算の積にlongを使う。

全初期辺と生成フラグを保存し、全経路の端点・長さ・辺ID列を paths.bin に保存する。本人指定により確定10,000件すべてで Full を設定済み。約52.25 GiB、開始時に72.4 GiBを要求。比較検討した First は各グラフ反復0のみ詳細保存し約13.53 GiB、必要空き18.8 GiB。確定計画には使用しない。

## 12・13　検査
旧Java本体を利用。小系64試行1,824状態で照合、同率6件。全経路保存の有無を変えた11件で観測量を照合し、独立した履歴再生でも前後6量、距離、F₀、両除去効果を確認。小系で停止、再開、破損隔離、同一seedでの再作成、排他、保存再試行を検査した。validation.log、small.log、retry2.log 参照。確定10,000件と別枠1,200件は DryRun 合格、処理済み0。seed照合範囲と制約は docs/progress_1222.md 参照。

## 14・15　実行方法
[計画・全コマンド](../../docs/experiment_plan_1222.md) を参照。学生がリポジトリ直下で開始する。以下は Full 選択時。別端末でも最初の変数定義を行い、必要な行だけ実行する。
""")
line('~~~powershell')
line(r"$run = '.\scripts\dec22\run.ps1'")
for action in ['Start -Workers 6 -History Full','Status','Stop','Resume -Workers 6','Verify','Analyze']:
 line('powershell.exe -NoProfile -ExecutionPolicy Bypass -File $run '+action)
line('~~~')
(BASE/'REPORT_JA.md').write_text('\n'.join(o)+'\n',encoding='utf8')
