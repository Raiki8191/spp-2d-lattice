from base29 import *
from PIL import Image
def md(d):
 return '\n'.join(['|'+'|'.join(d.columns)+'|','|'+'---|'*len(d.columns)]+['|'+'|'.join(str(x) for x in row)+'|' for row in d.round(5).values.tolist()])
def finish(out,preview=False):
 fig=R/'figures' if out==T else out/'figures'
 share=R/'share' if out==T else out/'share'
 rep=R/'reports' if out==T else out/'reports'
 share.mkdir(exist_ok=True);rep.mkdir(exist_ok=True)
 c=pd.read_csv(out/'conditions.csv');z=c[c.state=='B'].copy()
 z['additional']=z.histories-z.old
 n=z.histories.sum();newn=n-z.old.sum()
 assert z.old.sum()==52400 and len(z)==42
 ix=pd.read_csv(out/'index.csv')
 for name in ix.figure:
    with Image.open(fig/(name+'.png')) as im:im.verify()
    b=(fig/(name+'.pdf')).read_bytes();assert b.startswith(b'%PDF') and b'%%EOF' in b[-100:]
 growth=pd.read_csv(out/'growth.csv')
 s=growth.query("start==2 and quantity=='V' and cap==.1").drop_duplicates(['q','L','state'])
 b=c[c.L==1024].merge(s[['L','q','state','winner','end']],on=['L','q','state'],validate='1:1')
 assert len(b)==14
 p=c[(c.L==1024)&(c.state=='B')].set_index('q')
 data=c.pivot(index=['state','q'],columns='L',values='Dpre').reset_index();data.columns=data.columns.map(str)
 lines=['# '+('既存データのみの試算' if preview else '辺単位SPPと距離構造の変化'),f'調査開始 {stamp(t0)}。集計時刻 {stamp(time.time())}。旧52,400、追加{newn:,}、合計{n:,}履歴。各状態の個票数はconditions参照。','## 実測値　L=1024','D10は各条件で最大成分の10%に初めて到達した整数距離での値。区間はその距離での点別95%。winnerは距離2から到達率10%以下までの体積で対数RMSEが小さい方。endは最終距離。',md(b[['q','state','ell','fraction','Dpre','r_pre','r10','D10','lo10','hi10','density','winner','end']]),'## 到達率20%以下での最大有効次元',md(data),'## 解釈']
 for u in U:
    q=u/10000
    a=b[b.q==q].set_index('state')
    lines.append(f"- q={q:g} で平均距離は {a.loc['A','ell']:.3f} から {a.loc['B','ell']:.3f}、Dpre は {a.loc['A','Dpre']:.3f} から {a.loc['B','Dpre']:.3f}。")
 lines.extend([f"q=0.05→0.06でBの平均距離の差は {p.loc[.06,'ell']-p.loc[.05,'ell']:.2f}。成分内の張り替え辺数/Mは {p.loc[.05,'density']:.5f} から {p.loc[.06,'density']:.5f}。q=0.10では {p.loc[.1,'density']:.5f}。成分サイズや辺構成も変化し、因果関係と変化点の位置は未確定。",
 'q=0のAは全サイズで r<L/2 の殻4r、体積1+2r(r+1)、有効次元4r²/V、自己除外平均距離LN/[2(N−1)]と一致。有限距離で2未満になる。L=1024のr=511でD_Wは約1.996。',
 f"正のqのAで体積の指数型が優勢な条件はL=1024の基準窓で {sum((b.state=='A')&(b.q>0)&(b.winner=='exp'))}/6。Bでべき型が優勢なのは {sum((b.state=='B')&(b.winner=='power'))}/7。初期の飽和前ピークのサイズ増加と指数的な成長は無限次元的挙動と整合し、Bの緩い成長は有限次元的な挙動を示唆する。特に高qの初期は距離点が少なく窓の選び方に注意。極限や普遍的な次元は決定できない。原論文の近傍成長と飽和は比較できるが、張り替えで格子辺を失い、さらにBでは連結成分も変化する。",
 '## 平均距離のサイズ依存性','全6サイズの元尺度RMSE。Lmin依存はsize_models参照。',md(pd.read_csv(out/'size_models.csv').query('Lmin==32').pivot(index=['state','q'],columns='model',values='rmse').reset_index()),
 '## 履歴と初期グラフ','q>0は各10反復、q=0のAは1構造でBは独立履歴。大サイズ優先で進め、旧edgeplusの重複しないL128,256の2条件を含めた。低コストの小サイズは残時間で打切り。',md(z[['L','q','old','additional','histories','graphs','units']])])
 if newn:
    t=pd.read_csv(out/'timing.csv')
    assert len(t)*10==newn
    m=t.groupby('L')[['gen','spp','A_BFS','B_BFS','pack','io','wall','peak']].mean().reset_index()
    lines.extend(['## 10履歴ブロックの平均秒数とJVMプール別ピークの合計バイト','Aの測定はq=0で共用。保存はpackとio。並列のためwallの合計は実経過と異なる。',md(m)])
    pr=pd.read_csv(out/'precision.csv')
    lines.extend(['## 新規履歴での始点感度','距離8の個別Dの差のRMS。条件間の中央値と最大値。',md(pr[pr.r==8].groupby(['state','cap']).rms.agg(['median','max']).reset_index())])
 lines.extend(['## 検証','旧98,800と追加の既存16,000を事前検査し、主標本の旧ZIPをSHA256で再照合。全対象のCRC、計画ID、seed系列、ヒストグラムの始点・累積・末尾、自己除外平均距離と累積体積の補和、D_Wと体積差、Aの削除0・Bのk*−1とPm、J、保存CSVと描画用配列を検査。別実装の順方向探索は5×5の300履歴。207履歴が要求内の2本目以降で、54履歴に同率あり。全本番の辺列は再探索していない。PDF終端とPNG読込を検査。'])
 comp=[]
 for state,frame in c[c.q>0].groupby('state'):
    for x in [8,16,32,64,128,256,512]:
        vals=[np.interp(np.log(x),np.log(f.x),f.scaled) for q,f in frame.groupby('q') if f.x.min()<=x<=f.x.max()]
        if len(vals)>1:comp.append(dict(state=state,x=x,series=len(vals),low=min(vals),high=max(vals),spread=(max(vals)-min(vals))/np.mean(vals)))
 collapse=pd.DataFrame(comp);collapse.to_csv(out/'overlap.csv',index=False)
 lines.extend(['## スケーリングの重なり','各qの観測範囲内で対数横軸上の線形補間を行った。spreadはℓ/Lの最大最小差を平均で割った記述値。小さいほど重なりが良い。補間誤差を含むため共通関数の検定には使わない。',md(collapse)])
 windows=growth.query("L==1024 and quantity=='V'").drop_duplicates(['q','state','start','cap'])
 lines.extend(['## 窓の感度　L=1024','開始距離2・4と到達率上限5・10・20%の6窓で小さい対数RMSEを取るモデルの件数。窓は重なるため独立な票ではない。',md(windows.groupby(['state','q','winner']).size().unstack(fill_value=0).reset_index())])
 if newn:
    elapsed=time.time()-t0
    lines.append(f'作業開始から報告書生成まで {elapsed/60:.1f} 分。全作業時間当たりの追加履歴数は {newn/elapsed:.3f} 件/秒。終了時刻とZIP検査はreports/verified.json。')
 (rep/'REPORT.md').write_text('\n\n'.join(lines),encoding='utf8')
 src=Path('scripts/edge29')
 for file in [src/'METHODS.md',Path('scripts/edge28/references.md')]:shutil.copyfile(file,rep/file.name)
 shutil.copyfile(S/'methods.md',rep/'methods27.md')
 files=[*out.glob('*.csv*'),*fig.glob('*.png'),*fig.glob('*.pdf'),*rep.glob('*.md'),*src.glob('*.py'),*H.glob('*.csv'),*H.glob('*.txt'),H/'passed.json',R/'config/plan.csv',D/'Volume.java',S/'Check27.java',D/'bench.csv',D/'micro.csv',*S.glob('*.py')]
 if not preview:files.append(R/'logs/status.json')
 light=[rep/'REPORT.md',rep/'METHODS.md',out/'index.csv',out/'conditions.csv',out/'fixed.csv',*[fig/(name+'.pdf') for name in ix.figure if name.startswith('F6') or name in ['collapse','maxlog','globalN','pre','logL','power']]]
 results={}
 for name,fs in [('Figures',light),('Analysis',files)]:
    dest=share/(name+'.zip');temp=share/(name+'.part')
    with zipfile.ZipFile(temp,'x',zipfile.ZIP_DEFLATED,compresslevel=5) as zz:
        for file in fs:zz.write(file,file.relative_to(R) if file.is_relative_to(R) else file)
    with zipfile.ZipFile(temp) as zz:
        names=zz.namelist();assert len(set(names))==len(fs) and zz.testzip() is None
        (rep/(name+'-files.txt')).write_text('\n'.join(names),encoding='utf8')
    temp.rename(dest);results[name]=dict(path=str(dest.resolve()),bytes=dest.stat().st_size,sha256=digest(dest),files=len(names))
 atomic(rep/'verified.json',dict(zip=results,start=stamp(t0),finished=stamp(time.time()),elapsed=time.time()-t0,added=int(newn),total=int(n),figures=len(ix),crc=True))
 print(results)
