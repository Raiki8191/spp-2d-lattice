from reference import *
from figures import *
import platform,shutil
def document(out,f):
 c=pd.read_csv(out/'counts.csv');t=pd.read_csv(out/'trials.csv',low_memory=False);t=t[(t.cap==64)&t.primary]
 b=t[t.position>1].iloc[0]
 z=f[(f.cap==64)&(f.q10000==500)&(f.ell==8)]
 l=int(z.L.max());s=z[z.L==l].set_index('state')
 diff=pd.read_csv(out/'delta.csv')
 micro=pd.read_csv(D/'micro.csv',names='method rep wall_ns cpu_ns heap_bytes result'.split())
 mi=micro.groupby('method').median()
 micro.groupby('method').agg(['median','std','min','max']).to_csv(out/'method_times.csv')
 bench=pd.read_csv(D/'bench.csv')
 acc=pd.read_csv(out/'accuracy.csv.gz')
 ac=acc[(acc.ell==8)&(acc.state=='B')]
 gr=pd.read_csv(out/'growth.csv')
 for p in [*S.glob('*.md'),D/'tests.txt',D/'budget.json',D/'bench.csv',D/'micro.csv',D/'plan.csv',D/'refs.csv',D/'frozen.json',D/'seeds.csv',D/'inventory.csv',Path('output/edge26-fractal/review/cost_mean.csv')]:
    shutil.copyfile(p,out/p.name)
 rows=[];md=[]
 def page(title,lines,img=None):
    md.extend(['## '+title,'','\n\n'.join(lines),''])
    fig=plt.figure(figsize=(8.27,11.69));fig.patch.set_facecolor('white')
    fig.text(.08,.95,'SPP   /   EDGE 27      •      到達体積の研究報告',color=colors[0],size=10)
    fig.text(.08,.897,title,fontsize=18,color='#13384a')
    y=.84
    for line in lines:
        fig.text(.08,y,line,fontsize=10,color='#1c3840');y-=.033
    if img:
        md.append(f'![{img}]({img}.png)\n')
        ax=fig.add_axes([.044,.102,.912,.37]);ax.imshow(plt.imread(out/(img+'.png')));ax.axis('off')
    fig.text(.08,.05,'周期境界付き正方格子   /   辺単位の再構成                                 '+str(len(rows)+1).zfill(2),size=9,color=colors[0])
    rows.append(fig);plt.close(fig)
 page('最大低下の直前に、何歩でどこまで届くか',[
 '目的　張り替え後と崩壊直前で、距離に伴う到達体積の増え方を比べる。',
 'A  張り替え完了   →   k*−1 本を削除   →   B  直前   →   最大低下の辺を削除',
 f'L={l}、q=0.05、距離8の有効次元は A {s.DW.A:.3f}、B {s.DW.B:.3f}。',
 f'初期 {int(s.n.A)} 構造、直前 {int(s.n.B)} 履歴。共通系列の始点数は上限64。',
 'ピークの高さと位置は距離や有限サイズの影響を受ける。到達率も併読する。',
 'この比較だけでは無限系の次元、転移の次数、短絡効果の消失は決められない。',
 f'本番採用 {len(t):,} 履歴。目標との差と検証用再生は別表を参照。'],'F04')
 page('何を何回測ったか',[
 '周期境界の L×L 格子。N=L²、m=2N。無向・非重み、経路長上限 C=N。',
 '各辺を確率 q で選んで一括除去し、一様な端点対で補充。自己辺と重複は棄却。',
 '張り替え対象に選ばれても最近接に戻り得る。実現 q は選択本数 / m。',
 'q は 0、0.01、0.02、0.03、0.04、0.045、0.05、0.0525、0.055、0.0575、',
 '0.06、0.065、0.07、0.08、0.09、0.10、0.20、0.50、1 の19水準。',
 'L         計画        検証済み      主標本 B      初期 A      余剰      未完']+
 [f'{int(k):4}       {int(d.planned.sum()):6}        {int(d.verified.sum()):6}          {int(d.primary.sum()):6}        {int(d.structures.sum()):5}       {int(d.surplus.sum()):4}       {int(d.unfinished.sum()):5}' for k,d in c.groupby('L')]+[
 'q>0 は同じ構造を10履歴で共有。q=0 は各サイズで固定格子1個。',
 '旧 edge25 と edgeplus の L=512 を利用。新規は不足分と L=1024。',
 'L=1024 は全条件が完了した周回まで採用。欠測は推測で補わない。',
 f'始点の独立参照は {acc.id.nunique()} 履歴を再生。各状態2抽出。精度検証専用。',
 '小規模監査300履歴、保存資料照合4履歴、性能測定12履歴は本番外。',
 f'実例　{b.run} の採択要求 {b.success_index}、長さ {b.length} の第 {b.position} 辺。',
 f'k*={b.k}。先頭 {b.k-1} 辺だけを消し、次の辺を残す。J={b.J:.5f}。',
 '整数の最大成分減少が同率なら最初。最大成分も同率なら最小頂点番号で選ぶ。',
 '要求前と辺直前では成分サイズが同じでも辺集合は異なり得る。'])
 page('距離別の有効次元を読む',[
 '各状態の最大成分 M から非復元抽出。始点を含む ℓ 歩以内の頂点数を V とする。',
 'ちょうど ℓ 歩を A(ℓ) とし、状態 A と区別。全終点を BFS で数える。',
 '式(24) の離散近似 D_W = ℓ × 平均 A(ℓ) / 平均 V(ℓ)。平均は始点、履歴、構造の順。',
 '未削除格子では周期の影響前に A=4ℓ、V=1+2ℓ(ℓ+1)。距離8で 256/145。',
 '終端以降は A=0、V=M。未飽和は V<M の標本割合。観測最大距離は直径の下限。',
 '2,000回の対応付き構造再抽出。q=0 は B の履歴のみ。点別95%百分位区間。',
 '成長モデルは同じ区間で log V 残差を比較。距離点間の相関があり記述的な比較。'],'F07')
 page('短距離と長距離で順位は変わるか',[
 '探索比較　B の D_W(q=0.10) − D_W(q=0.065)。L=512 以上は大サイズ確認。',
 'L      距離       差         点別95%区間           到達率 0.065 / 0.10']+
 [f'{int(r.L):4}     {int(r.ell):3}       {r.diff:+.3f}       [{r.lo:+.3f}, {r.hi:+.3f}]             {r.reach065:.3f} / {r.reach10:.3f}' for r in diff[diff.ell.isin([8,64])].itertuples()]+[
 '距離8で負、64で正なら点推定の順位が逆転。全曲線での有意差を意味しない。',
 '規模別の条件平均を比べ、単一距離の順位から普遍的な極小位置は決めない。',
 '成長比較　q=0.05、下限4、到達率25%以下。小さい残差を選好。']+
 [f'{r.state}  {r.mode}  上端 {r.upper:g}    べき {r.power_rmse:.4f}   指数 {r.exp_rmse:.4f}    {r.prefer}' if r.prefer!='hold' else f'{r.state} {r.mode}  点数または距離倍率不足で保留' for r in gr[(gr.L==l)&(gr.q==.05)&(gr.cap==64)&(gr.low==4)&(gr.reach==.25)].itertuples()])
 page('始点抽出による近似の大きさ',[
 '64、128、256 は同一順列の先頭。新規256系列は既存64系列と別に比較。',
 '独立な最大512始点の参照2組は真値ではない。差の絶対値の半分を参照平均の',
 '標準誤差の目安とした。2組だけなので個別の推定は不安定。以下は B の距離8。',
 *[f'K上限 {k}    平均絶対差 {g["diff"].abs().mean():.4f}    参照平均の標準誤差の平均 {g.refSE.mean():.4f}' for k,g in ac.groupby('cap')],
 '選定した構造だけでの診断。条件平均の区間とは区別する。'],'F09')
 page('計算の省略と検証の範囲',[
 '固定 L=16、1並列。3回予熱後に9組、各組5反復の実時間中央値。単位 ms。',
 *[f'{k}     {r.wall_ns/1e6:.4f}    CPU {r.cpu_ns/1e6:.4f}' for k,r in mi.iterrows()],
 f'順方向隣接行列再探索 / 逆順 UF は {mi.loc["forward","wall_ns"]/mi.loc["UF","wall_ns"]:.1f} 倍。',
 '全削除位置を再構成。逆順は集計時のみ。B は削除列の先頭だけを消して復元。',
 '全始点 O(M(M+E)) を K 始点 O(K(M+E)) に短縮。E は成分内の辺数。',
 '全距離行列は整数 4M² バイト、殻は64ビットなら 8(最大距離+1) バイト。',
 '始点別の距離は復元できない。ヒープ測定値は JVM 全体で、個別配列の値と異なる。',
 '候補対は s(s−1) に比例。削除のみなので以前の候補集合は有効対を包含する。',
 'max(32, floor(m/128)) 辺ごと、または256連続失敗で更新。非連結を棄却。',
 '時刻は有効対数 / [N(N−1)] を成功率とする独立な幾何待ち時間。分布を再現し、',
 '素朴法と同じ乱数列は再現しない。要求時刻は観測位置の決定に使わない。',
 '1ブロックで生成と A の BFS を共有。大規模の素朴法との速度比は未測定。'])
 for title,img in [('系の大きさと直前の次元','F05'),('張り替え確率と直前の次元','F06'),('離散近似と始点数','F08'),('張り替え確率に対する変化','F10a')]:
    page(title,['図の n は状態ごとの採用数。生の始点数を独立試行数には含めない。',
    '飽和の影響は F07 と曲線表の reach、unsat で確認する。',
    '参照文献　Kim & Radicchi (2024) 補足 p.9 (S14)–(S15)。',
    'Newman & Watts (1999) p.7 式(24)、Fig.6。Kawasaki & Yakubo (2010) 要旨。',
    '版、URL、モデルの違いは references.md に記載。'],img)
 (out/'Professor.md').write_text('\n'.join(md),encoding='utf8')
 with PdfPages(out/'Professor.pdf') as pdf:
    for fig in rows:pdf.savefig(fig)
 sp.run(['pdftoppm','-scale-to','450','-png',out/'Professor.pdf',out/'check'],check=True)
 assert len(list(out.glob('check-*.png')))==len(rows)
def finish():
 from analysis27 import analyze
 start=time.time();out=D/('final-'+uuid.uuid4().hex[:7]);out.mkdir()
 f=analyze(out);summarize(out)
 pd.DataFrame([json.loads(p.read_text()) for p in P.glob('*.json') if p.with_suffix('.zip').exists()]).to_csv(out/'timing.csv',index=False)
 draw(out,f);document(out,f)
 atomic(out/'environment.json',dict(python=sys.version,os=platform.platform(),numpy=np.__version__,pandas=pd.__version__,mpl=mpl.__version__,java=sp.getoutput('java -version'),analysis_seconds=time.time()-start))
 archive=out.with_suffix('.zip')
 with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED) as z:
    for p in out.iterdir():
        if p.name not in ('graphs.csv','trials.csv') and not p.name.startswith('check-'):z.write(p,p.name)
    for p in [*S.glob('*.*'),D/'Volume.java',D/'events.jsonl']:
        z.write(p,'code/'+p.name)
 with zipfile.ZipFile(archive) as z:assert z.testzip() is None and 'Professor.pdf' in z.namelist()
 atomic(D/'results.json',dict(pdf=str((out/'Professor.pdf').resolve()),zip=str(archive.resolve()),time=stamp(time.time())))
if __name__=='__main__':
 o=D/'preview-0bb75';document(o,pd.read_csv(o/'curves.csv.gz'))
