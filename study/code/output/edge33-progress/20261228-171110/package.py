from extract import *
import shutil,zipfile,hashlib,statistics
from PIL import Image
E=Path('output/edge26-fractal/review')
X=Path('output/edgeplus/analysis-058d456e')
Q=Path('output/edge29-fractal-q/20261228-135948')
t=list(rows(O/'all114.csv'));m=list(rows(O/'measurements.csv'))
assert len(t)==114 and len(m)==228
def table(name,src):
 lines=src.strip().splitlines();cols=lines[0].split('|')
 a=[dict(zip(cols,line.split('|'),strict=True)) for line in lines[1:]]
 save(name+'.csv',a)
 return '\n'.join(['|'+lines[0]+'|','|'+'---|'*len(cols)]+['|'+x+'|' for x in lines[1:]])
def small(x):return f'{float(x):.3f}'
def growth(x):return {'accepted':'指数','power':'べき','short':'不足'}[x]
overview=table('研究進捗一覧',"""研究項目|実施日|対象q・φ|対象L|試行数・単位|進捗|実施内容|得られた結果|残っている課題|保存先
要求単位の距離|12/17〜24|純格子と重点q|条件別|12/24の比較は15条件|別系列|最大要求低下前の距離とV₀等|要求直前の比と距離を保存|辺直前の代用不可|output/dec17-request/・output/dec22-integrated/・output/dec24-correlation/README.md
edge25|12/25|19条件|32〜256|76,000履歴|完了・旧方式|殻と質量半径回帰|短距離窓不足で旧推定に欠測|単一の傾きと局所Dを分離|output/edge25/analysis-1bdd5492/
edgeplus|12/25〜26|重点qと512の19条件|128・256・512|追加78,800履歴|完了・別集計|128と256各32,000、512に14,800|旧統合154,800。現在の主標本に512のみ追加|重複加算を避ける|output/edgeplus/analysis-058d456e/
edge26|12/26〜27|19条件・精度は部分集合|32〜256|既存76,000と検証1,540件|完了|32・64始点再集計、全始点参照・除去対照|初期76と直前1,350の全始点参照|除去対照は代表例|output/edge26-fractal/review/
edge27|12/27|19条件|32〜1024|98,800履歴・初期9,366|主結果|追加8,000、殻・体積・近傍次元|64始点全条件、追加分128・256始点|最大サイズの構造間変動|output/edge27-volume/20261227-010649/final-6274f55/
edge28・本研究|12/27|19条件|32〜1024|同じ98,800履歴|主結果|Fig.3〜6対応、殻の成長・距離|開始前37条件が指数基準、直前95条件でべき優位|窓依存・漸近性|output/edge28-watts/20261227-224359/
edge28・低q|12/27|6条件|64〜1024|2,160初期生成|補足完了|同一xでℓ/Lを照合|式27を条件付きで2点推定|共通曲線の範囲|同上 data.csv・support.csv
edge28・環|12/27|φ=0.0001〜0.01|128〜100万の一部|480初期生成|部分再現|短絡辺を追加する1次元環|式25を数値比較|全条件の再現ではない|同上 NW6_points.csv
edge29|12/28|0,0.01,0.05,0.06,0.10,0.50,1|1024優先|17:17:25時点で追加660履歴|進行中・未採用|サイズ・qの追加比較|正式な統合集計待ち|完了数と検証後に更新|output/edge29-fractal-q/20261228-135948/logs/status.json""")
tasks=table('今後の研究課題',"""優先度|未解決事項|必要な解析|既存データで可能か|追加試行の必要性
1|測定位置でqの順位が変わる|固定rと到達率別・共通の距離窓でAとBの差を比較。閾値再選択を含む区間も検討|可・集計と個票あり|不要
2|直前の距離増加と成分縮小の切り分け|ℓ対Lとℓ対Mを分け、対数型とべき型の予測誤差を比較。edge29の検証済み出力を確認|可・追加処理の完了分を先に確認|まず不要
3|短絡辺の機能|グラフ別の内部密度、殻、距離の相関を成分サイズで層別化。代表例の固定母集団結果を示す|個票で可能。全端点配置は不可|相関には不要
4|除去の因果効果|同数の格子辺対照、元の最大成分固定・V₀固定・操作後再選択を別々に比較|保存グラフで一部可。拡張には許可を得て既存seed再構成が必要|新規SPPの前に再構成可否を確認
5|教授と方針決定|近傍有効次元を主指標とするか、系全体の距離則や臨界クラスター次元も求めるか相談|既存資料で可|不要
6|式27の適用範囲と無限系|低qで同一xの組を増やす。より大きいLで未飽和域の伸びを確認|現状のサイズだけでは不足|低qは初期生成、大きいLの直前は新規SPPが必要。今回は計画のみ""")
files=[]
def include(p,dest,info):
 dst=O/dest/p.name;dst.parent.mkdir(exist_ok=True)
 shutil.copyfile(p,dst)
 assert p.read_bytes()==dst.read_bytes()
 if p.suffix=='.png':
    with Image.open(dst) as im:im.verify()
 if p.suffix=='.pptx':
    with zipfile.ZipFile(dst) as z:assert z.testzip() is None
 files.append(dict(同梱先=str(dst.relative_to(O)),内容と参照ページ=info,元ファイル=str(p.resolve()),SHA256=hashlib.sha256(dst.read_bytes()).hexdigest()))
for ext in ['pdf','pptx']:include(W/'share'/('Professor.'+ext),'教授向け','1 概要、2 殻とピーク、3 log Aとr、4 ℓ/L、5 D(r)、6 環・系全体')
include(F/'Professor.pdf','補足','2 条件、3 定義、4 順位、5 精度、7 サイズ、8・10 q依存、9 近似')
for root,labels in [(F,{'F01':'A(r)の片対数','F02':'V(r)両対数','F03':'V(r)片対数','F04':'D(r)比較','F05':'直前Dのサイズ比較','F06':'直前Dのq比較','F07':'飽和度','F09':'始点誤差'}),(W/'fig',{'F3_q0.05':'平均殻のサイズ比較','F6_q0.05':'有効次元のサイズ比較','F5':'平均距離の規格化 ℓ/L','F27':'式27の適用点','NW3':'環 Fig.3','NW4':'環 Fig.4','NW5':'環 Fig.5','NW6':'環 Fig.6','support':'低qの判定'}),(E,{'control':'代表例の短絡辺除去'})]:
 for file,info in labels.items():include(root/(file+'.png'),'既存グラフ',info)
for p in ['scaling','pre_saturation','growth_old','growth_interval','derivative','support','adjacent','placement','NW6_points','K_ell','endpoint_fit']:
 include(W/(p+'.csv'),'参照CSV','edge28 集計表')
include(E/'control_mean.csv','参照CSV','代表例の介入比較')
include(F/'counts.csv','参照CSV','edge27 履歴数')
for p in (W/'curves64.csv.gz',F/'graphs.csv',F/'trials.csv',W/'data.csv',W/'plan.csv',W/'references.md',E/'conclusions.md',X/'REPORT_JA.md',Q/'logs/status.json'):
 files.append(dict(同梱先='原本参照',内容と参照ページ=p.name,元ファイル=str(p.resolve()),SHA256=''))
save('資料保存先.csv',files)
a='|q|L|開始前D|直前D|開始前ℓ|直前ℓ|開始前／直前の成長|\n|---|---|---|---|---|---|---|\n'
for x in t:a+=f"|{x['q']}|{x['L']}|"+'|'.join(small(x[y]) for y in ['A_DW_10','B_DW_10','A_ell','B_ell'])+'|'+growth(x['A_growth'])+'／'+growth(x['B_growth'])+'|\n'
doc=(O/'本文.md').read_text(encoding='utf8').replace('@一覧',overview).replace('@課題',tasks).replace('@全表',a)
(O/'進捗確認報告書.md').write_text(doc,encoding='utf8')
dest=O.parent/(O.name+'-有効次元進捗.zip')
with zipfile.ZipFile(dest,'w',zipfile.ZIP_DEFLATED) as z:
 for p in O.rglob('*'):
    if p.is_file() and p.name not in ['pdfcheck.png','本文.md','package.py']:z.write(p,p.relative_to(O))
with zipfile.ZipFile(dest) as z:assert z.testzip() is None;print(len(z.namelist()),dest.stat().st_size)

