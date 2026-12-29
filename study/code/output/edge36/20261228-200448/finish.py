from common import *
def finish(dest,test=False):
 from PIL import Image
 from gate import crc
 peaks=list(rows(dest/'peaks.csv'));bands=list(rows(dest/'plateau.csv'));cnt=list(rows(dest/'counts.csv'))
 assert len(cnt)==42 and len(peaks)==84
 assert len(list((dest/'PNG').glob('*.png')))==22
 with zipfile.ZipFile(dest/'Figures22.zip') as z:
  assert z.testzip() is None and len(z.namelist())==22
  for n in z.namelist():
   assert z.read(n)==(dest/'PNG'/n).read_bytes()
   with Image.open(dest/'PNG'/n) as im:
    assert min(im.info['dpi'])>=300 and im.size==(4416,2000);im.verify()
 n=sum(int(x['histories']) for x in cnt)
 assert n==(56070 if test else 56770)
 title='既存標本による事前試験' if test else '追加700履歴の統合結果'
 lines=['# edge36　'+title,stamp(),'',f'7種類のq、6サイズで{n:,}履歴、初期構造{sum(int(x["graphs"]) for x in cnt):,}件。q=0は各サイズ固定。その他は1初期グラフ10反復。周期境界、方法1、C=L²、最大64始点。','']
 if not test:
  stats=js(O/'production.json')
  lines+=['## 整合性',f'新規70グラフの700履歴中、最大低下辺が要求の2本目以降だったのは{sum(x["inside"] for x in stats.values())}件。要求単位と辺単位で最大低下量が異なったのは{sum(x["diff"] for x in stats.values())}件。全履歴で測定位置、Pの差、距離別頂点数の総和を検証。初期グラフは無向辺の両端を正規化して全辺をソートし、ハッシュで照合。既存グラフのうち非近接辺数が違うものは同一になり得ないため再生成不要。','']
 lines+=['## 測定と推定','Aは張り替え後・SPP開始前、Bは辺ごとに追跡した最大低下の直前。要求内の順序を保持し、同率は最初。削除数はk*−1。各状態の最大連結成分で、距離別平均頂点数A(r)、始点自身を含めた累積V(r)、D(r)=rA(r)/V(r)を計算。Dmaxは全観測距離の最大値、同率なら最初の距離。','',
 'q>0では初期グラフを復元抽出し10反復を一組として、q=0の直前は独立履歴を復元抽出。q=0開始前は固定。各2,000回、点ごとの95%パーセンタイル区間。各回で最大点を再選択した。距離の区間は再標本の中央95%範囲で、平坦な曲線では位置が不安定になる。平均曲線上の最大値は、個票最大値の平均とは異なる。旧標本を含む比較なので差の独立2群検定は行わない。改善率は100×(1−新標準誤差/旧標準誤差)。負値もそのまま記載。','',
 '## L=1024の重点条件','|q|状態|旧Dmax|新Dmaxと95%区間|旧→新の距離|距離の中央95%|標準誤差改善率|','|---|---|---:|---|---|---|---:|']
 for r in peaks:
  if int(r['L'])!=1024 or float(r['q']) not in [.05,.06,.07]:continue
  f=lambda k:float(r[k])
  lines.append(f"|{r['q']}|{r['state']}|{f('Dmax_old'):.5f}|{f('Dmax'):.5f} [{f('low'):.5f}, {f('high'):.5f}]|{r['rmax_old']}→{r['rmax']}|{f('r_lo'):.1f}～{f('r_hi'):.1f}|{f('se_gain_pct'):.1f}%|")
 lines+=['','## 辺単位直前の平坦区間（L=1024）','幅は区間内の最大−最小。edge35と同じく幅0.05以下かつ終端到達率10%以下の再標本率を表示。比較用の探索基準。d_eff(r)=log₂[V(2r)/V(r)] は区間内の各整数rの平均。2rの到達率が10%を超える場合は†を付ける。','',
 '|q|距離|旧平均|新平均|最小～最大|変動幅|再標本率|平均d_eff|','|---|---|---:|---:|---|---:|---:|---:|']
 for r in bands:
  if r['L']!='1024' or r['state']!='B' or r['sample']!='after':continue
  old=next(x for x in bands if x['sample']=='before' and all(x[t]==r[t] for t in ['L','q','state','left','right']))
  f=lambda k:float(r[k])
  lines.append(f"|{r['q']}|{r['left']}～{r['right']}|{float(old['mean']):.4f}|{f('mean'):.4f}|{f('min'):.4f}～{f('max'):.4f}|{f('span'):.4f}|{100*f('stable05'):.1f}%|{f('eff_mean'):.4f}{'†' if r['eff_unsat']!='True' else ''}|")
  if r['q']=='0.06' and r['left']=='16' and r['right']=='256':
   verdict='平坦な形状が再現された' if f('stable05')>=.8 and f('span')<=.05 and r['D_unsat']=='True' else '平坦な形状の再現性はこの基準では十分でない'
   focus=f"q=0.06の16～256歩では平均{f('mean'):.4f}（95%区間 {f('mean_lo'):.4f}～{f('mean_hi'):.4f}）、旧平均との差{f('mean')-float(old['mean']):+.4f}。判定率80%を目安にすると{verdict}。約1.66は旧標本での観測で、事前に固定した指数ではない。"
 lines+=['',focus,'','有限サイズの結果であり、無限系での収束値や転移次数は確定できない。特に短距離の平坦部が長距離で維持されるかは別に評価する。','',
 '## ファイル','counts.csv は実数、peaks.csv は最大値・最大位置・95%区間・追加前後差・精度改善、curves.csv.gz は距離別推定と区間、plateau.csv と d_eff.csv は重点条件の距離区間と2倍距離の検証。before/afterは標本追加前後、A/Bは観測状態。範囲外のVは最終値、AとDは0。beyond_support または飽和に該当する値を次元の証拠には使わない。','',
 'inventory.csv と Survey.md に追加前の中間q調査を収録。q=0.055と0.065は各13,200履歴の既存データを利用できるが、本報告の7条件に含めていない。生データは別保管。']
 (dest/'REPORT.md').write_text('\n'.join(lines),encoding='utf8')
 for n in ['Survey.md','inventory.csv','plan.csv','forward.txt','survey.json','approved.json','production.json','comparison.json','networks.json','preflight.json','exits.json']:
  if (O/n).exists():shutil.copyfile(O/n,dest/n)
 with zipfile.ZipFile(dest/'Results.zip','w',zipfile.ZIP_DEFLATED) as z:
  for p in sorted(dest.rglob('*')):
   if p.is_file() and p.suffix!='.zip' and not p.name.startswith('check_'):z.write(p,p.relative_to(dest))
  for pattern in ['*.py','*.java','*.ps1']:
   for p in O.glob(pattern):z.write(p,'code/'+p.name)
 crc(dest/'Results.zip')
