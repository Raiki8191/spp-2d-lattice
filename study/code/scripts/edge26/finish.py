from runner import *
import figures as fg
from collections import defaultdict
import gzip
test=len(sys.argv)>1
out=root/(('smoke-' if test else 'final-')+uuid.uuid4().hex[:6]);out.mkdir()
fg.figs=out
summaries=[];timing=[];details=[];controls=[];allmeta=[];pools=defaultdict(list)
def frame(rows,name):
    d=pd.DataFrame(rows);d.to_csv(out/(name+'.csv'),index=False);return d
def collect():
 with gzip.open(out/'radius_errors.csv.gz','wt',newline='') as f,gzip.open(out/'control_curves.csv.gz','wt',newline='') as ctrl:
    w=csv.writer(f);w.writerow('id K metric l estimate bias MAE RMSE sd p50 p90 p95 p99'.split())
    cw=csv.writer(ctrl);cw.writerow('id mode fixed l A V W'.split())
    for j in jobs:
        path=folder/(key(j)+'.npz')
        if test and not path.exists():continue
        with np.load(path) as a:
            m=json.loads(str(a['meta']));allmeta.append(m)
            info={k:m[k] for k in ['L','q','mode','id']}
            if j[0]=='ctrl':
                for line in str(a['ctrl']).splitlines():
                    _,mode,fixed,M,b,x,y,*vals=line.split();M=int(M)
                    sh=np.array(vals,float)/int(b);v,r,_,_=dims(sh)
                    reach=(v[-1]-1)/max(M-1,1)
                    controls.append(dict(**info,remove=int(mode),fixed=int(fixed),M=M,short=int(x),local=int(y),reach=reach,conditional_ell=ell(sh),efficiency=np.sum(sh[1:]/np.arange(1,len(sh)))/max(M-1,1)))
                    cw.writerows(zip([key(j)]*len(v),[mode]*len(v),[fixed]*len(v),range(len(v)),sh,v,r))
                continue
            costs=a['costs'];meta=m
            for i,(b,t,u,s,size) in enumerate(costs):
                timing.append(dict(**info,threads=j[3]//100 if j[0]=='speed' else 6,K=b,gen=m['gen'],spp=m['spp'],restore=m['restore'],bfs=t/1e9,hist=u/1e9,save=s/1e9,bytes=size,peak=m['peak'],analysis=a['times'][i] if 'times' in a else m['analysis']))
            if j[0] in ['speed','bench']:continue
            h=a['ref'];curves=a['curves'];sample=a['samples'].astype(float)
            group='A' if j[0]=='init' else 'B'
            pools[j[1],j[2],group].append((h,sample,m['df']))
            for k,b,metric,band,*v in a['errors']:
                details.append(dict(**info,state=group,K=int(k),actual=int(b),metric=metric,band=int(band),**dict(zip(cols,map(float,v)))))
            for i,(k,b,refe,refdf,nfit,*v) in enumerate(a['distance']):
                details.append(dict(**info,state=group,K=int(k),actual=int(b),metric='ell',band=-1,**dict(zip(cols,v))))
                if j[0]!='replay':
                    for hidx,metric in enumerate(['A','V','W']):
                        z=curves[3*i+hidx]
                        w.writerows(([key(j),int(k),metric,r,*[f'{y:.6g}' for y in z[:,r]]] for r in range(z.shape[1])))
                summaries.append(dict(**info,state=group,K=int(k),M=m['M'],actual=int(b),ell=refe,df=refdf,df_success=nfit/100,bfs=np.interp(b,np.r_[0,costs[:,0]],np.r_[0,costs[:,1]])/1e9))
collect()
cost=frame(timing,'cost');graph=frame(summaries,'graphs');frame(allmeta,'metadata');frame(controls,'control')
err=pd.DataFrame(details)
err.to_csv(out/'errors.csv.gz',index=False)
avg=err.groupby(['state','L','q','K','metric','band'])[cols].mean().reset_index()
avg.to_csv(out/'accuracy.csv.gz',index=False)
# Exact per-graph references and the 1000-run source-only component of condition averages.
def condition():
 rows=[];seeds=np.random.default_rng(260812)
 for (l,q,state),items in pools.items():
    if state!='B' or len(items)<2:continue
    s=np.stack([v[1] for v in items]);h=[v[0] for v in items]
    for i,r in enumerate([4,8,16,32,64,128,-1,-2]):
        if r>0:
            num=np.array([x[r]*r if r<len(x) else 0 for x in h])
            den=np.array([x[:r+1].sum() for x in h])
            a=s[:,:,:,2+i]*r;b=s[:,:,:,8+i]
        elif r==-1:
            num=np.array([ell(x) for x in h]);den=np.ones_like(num);a=s[:,:,:,0];b=np.ones_like(a)
        else:
            num=np.array([v[2] for v in items]);den=np.isfinite(num).astype(float);num=np.nan_to_num(num)
            b=np.isfinite(s[:,:,:,1]).astype(float);a=np.nan_to_num(s[:,:,:,1])
        if den.sum()==0:continue
        true=num.sum()/den.sum()
        # Linearized error on the ratio of pooled means, conditional on the sampled graphs.
        mean=a.mean((0,2))/np.maximum(b.mean((0,2)),1e-12)
        noise=(a-b*mean[None,:,None])/np.maximum(b.mean((0,2)),1e-12)[None,:,None]
        u=noise.var(2,ddof=1)
        se=np.sqrt(u.mean(0)/1000)
        for kidx,k in enumerate(K):
            # Re-use source residual vectors in blocks. Only source noise is varied.
            draw=seeds.integers(0,len(items),size=(1000,1000))
            repeat=seeds.integers(0,100,size=draw.shape)
            z=noise[:,kidx];z=z-z.mean(1,keepdims=True)
            err0=z[draw,repeat].mean(1)+(mean[kidx]-true)
            if r==-1:err0/=true
            low,high=np.quantile(err0,[.025,.975])
            rows.append(dict(L=l,q=q,l=r,K=k,graphs=len(h),ref=true,bias=mean[kidx]-true,se1000=se[kidx],lo=low,hi=high,
                **{tag:(abs(err0)<=limit).mean() for tag,limit in zip(['hit05','hit02','hit01','hit005'],[.05,.02,.01,.005])}))
 return frame(rows,'source1000')
cond=condition()
def uncertainty():
 rows=[]
 for (l,q,state),items in pools.items():
    if len(items)<2 or state!='B':continue
    records=[]
    for p in sorted(data.glob(f'E{l}q{round(q*10000):05}_*.zip')):
        with zipfile.ZipFile(p) as z:
            for d in csv.DictReader(io.StringIO(z.read('mass.csv').decode())):
                if int(d['k']) and int(d['sources'])==64:
                    v=np.fromstring(d['shell_cumulative'].replace(':',' '),sep=' ',dtype=float).reshape(-1,2)/64
                    records.append((v,float(d['ell'])))
    assert len(records)==1000
    rng=np.random.default_rng(17726)
    for r in [-1,4,8,16,32,64,128]:
        a=np.array([e if r<0 else (x[r,0]*r if r<len(x) else 0.) for x,e in records])
        b=np.array([1 if r<0 else x[min(len(x)-1,r),1] for x,e in records])
        u=a.sum()/b.sum();z=(a-b*u)/b.mean()
        src_se=cond.loc[(cond.L==l)&(cond.q==q)&(cond.l==r)&(cond.K==64),'se1000'].iloc[0]
        if q:
            within=z.reshape(-1,10).var(1,ddof=1).mean()
            between=z.reshape(-1,10).mean(1).var(ddof=1)-within/10
        else:within=z.var(ddof=1);between=0
        g=np.column_stack((a,b)).reshape(-1,10 if q else 1,2).mean(1)
        boot=g[rng.integers(len(g),size=(2000,len(g)))].mean(1)
        low,high=np.quantile(boot[:,0]/boot[:,1],[.025,.975])
        assert low<=u<=high
        rows.append(dict(L=l,q=q,l=r,estimate=u,low=low,high=high,se1000=src_se,graph_variance_raw=between,spp_variance_raw=within-src_se**2*1000,source_variance=src_se**2*1000))
 return frame(rows,'variance')
unc=uncertainty()
def figures():
    plt=fg.plt
    v=err[(err.state=='B')&(err.band==-1)].merge(graph[['id','K','bfs']],on=['id','K'])
    for name,ms,x,yl in [('F12',[('ell','MRE')],'K','平均距離の相対誤差'),('F13',[('W','MAE'),('W','RMSE')],'K','有効次元の誤差'),('F15',[('W','bfs')],'K','BFS 時間（秒）'),('F16',[('W','MAE')],'bfs','有効次元の平均絶対誤差')]:
        f,axs=plt.subplots(1,len(ms),figsize=(6*len(ms),4.5),squeeze=False)
        for ax,(metric,col) in zip(axs.flat,ms):
            for l,g in v[v.metric==metric].groupby('L'):
                gr=g.groupby('K')
                xx=gr.bfs.mean().values if x=='bfs' else np.array(sorted(g.K.unique()))
                yy=gr[col].mean();se=gr[col].sem()*1.96
                ax.plot(xx,yy,'o-',label=f'L = {l}');ax.fill_between(xx,(yy-se).clip(lower=0),yy+se,alpha=.13)
            ax.set_xscale('log',base=2);ax.legend();ax.set_title('直前グラフ　'+col)
            if x=='K':ax.set_xticks(K,K,rotation=30)
            fg.label(ax,'始点数 K' if x=='K' else 'BFS時間（秒）',yl,1)
        fg.save(f,name)
    j=('rep',256,.08,0)
    with np.load(folder/(key(j)+'.npz')) as a:
        f,ax=plt.subplots(figsize=(8,5))
        w=dims(a['ref'])[1];xx=np.arange(1,len(w));z=a['curves']
        for i in [0,2,3,5,7,9]:
            y=z[i*3+2];ax.plot(xx,y[0,1:],label=f'K = {K[i]}')
            ax.fill_between(xx,y[0,1:]-.196*y[4,1:],y[0,1:]+.196*y[4,1:],alpha=.13)
        ax.plot(xx,w[1:],'k--',lw=1,label='全始点');ax.set_xscale('log');ax.legend();ax.set_title('L = 256、q = 0.08　直前の代表例・100抽出平均');fg.label(ax,'距離 l','有効次元 D_W',1)
        fg.save(f,'F14')
figures()
def recommend():
 rows=[]
 for tag in ['ell','W']:
    sub=err[(err.metric==tag)&(err.band==-1)&(err.state=='B')&err.L.isin([128,256])&err.q.isin(core)]
    for hit in ['hit05','hit02','hit01','hit005']:
        for unit in ['single','mean1000']:
            if unit=='single':a=sub.groupby('K')[hit].mean()
            else:a=cond[(cond.l==-1) if tag=='ell' else cond.l.isin([8,16,32])].groupby('K')[hit].mean()
            for k,value in a.items():rows.append(dict(metric=tag,criterion=hit,unit=unit,K=k,rate=value))
 return frame(rows,'recommendations')
rec=recommend()
def pick(unit,eh,wh):
    a=rec[(rec.unit==unit)&(((rec.metric=='ell')&(rec.criterion==eh))|((rec.metric=='W')&(rec.criterion==wh)))].groupby('K').rate.min()
    ok=a[(a>=.95)&(a.index>=32)]
    return int(ok.index.min()) if len(ok) else None
best=pick('mean1000','hit01','hit01')
def plans():
 # Use matching processing measurements; existing wall performance anchors small-size estimates.
 log=pd.read_csv(data/'progress.log',sep=' ',header=None)
 anchor=(log[6]/log[4]).groupby(log[2]).mean().to_dict()
 bench=cost[cost['mode']=='bench']
 scenarios=[];recommended=best or 256
 def unit(l,k):
    b=bench[bench.L==l]
    if b.empty:b=cost[(cost.L==l)&(cost['mode']=='rep')]
    if b.empty:return np.zeros(6)
    u=b.groupby('K')[['bfs','hist','save']].mean()
    bfs=sum(np.interp(k,u.index,u[c]) for c in u)
    sim=anchor.get(l,b.spp.mean())+b.restore.mean()+b.gen.mean()/10
    analysis=228/76000+b.analysis.mean()*(1 if l>=128 else .001)
    return np.array([sim,bfs,analysis,1800*6,20000 if l<=256 else 35000 if l==512 else 90000,b.peak.max()])
 def add(plan,inputs,k):
    total=sum(n for l,n in inputs)
    v=sum(n*unit(l,k) for l,n in inputs)
    a,b,c=v[0]/21600,v[1]/21600,v[2]/3600
    scenarios.append(dict(plan=plan,K=k,trials=total,simulation_h=a,bfs_h=b,analysis_h=c,total_h=a+b+c,heap_cap_MB=10800,peak6_MB=max(unit(l,k)[5] for l,n in inputs)*6/1e6,storage_GB=v[4]/1e9,workers=6))
 for p,k in zip('ABC',[256,512,1024]):add(p,[(l,19000) for l in L],k)
 add('D',[(512,19000)],recommended)
 add('E',[(1024,800)],recommended);add('F',[(1024,4000)],recommended)
 add('G',[(l,19000) for l in L+[512]],recommended)
 add('H',[(512,4200),(1024,800)],recommended)
 frame(scenarios,'plans')
 options=[]
 for hours in [3,6,10,12,24,48]:
    left=hours*.85;counts=[]
    for size,n,batch in [(512,4200,10),(1024,800,8),(1024,3200,8),(512,16000,80)]:
        a,b,c,*_=unit(size,recommended)
        cost_h=(a+b)/21600+c/3600
        take=min(n,int(left/max(cost_h,1e-10)/batch)*batch)
        counts.append(take);left-=take*cost_h
    options.append(dict(hours=hours,K=recommended,fill512=counts[0],pilot1024=counts[1],extend1024=counts[2],focus512=counts[3],estimate_h=hours*.85-left))
 frame(options,'budgets')
 return scenarios
scenarios=plans()
def report():
    parts=[(root/'PRELIMINARY.md').read_text(encoding='utf8'),'','## 全始点参照による検証結果','',
    f'測定グラフ数は {graph.id.nunique()}。各グラフで無作為順列を100回変更した。表は重点13条件の L=128,256 の直前グラフを等重みとした。D の個別値は各グラフの正距離を等重みとし、飽和後も含む。条件平均の D は距離8・16・32での始点誤差成分の近似。','',
    '|K|距離の平均相対誤差|DのMAE|個別距離1%以内|個別D 0.01以内|平均距離1%以内|平均D 0.01以内|','|---|---|---|---|---|---|---|']
    sub=err[(err.band==-1)&(err.state=='B')&err.L.isin([128,256])&err.q.isin(core)]
    for k in K:
        y=sub[sub.K==k];a=y[y.metric=='ell'].MRE.mean();b=y[y.metric=='W'].MAE.mean()
        rates=rec[(rec.K==k)&(rec.criterion=='hit01')].set_index(['unit','metric']).rate
        parts.append(f'|{k}|{a:.3%}|{b:.5f}|'+''.join(f'{rates.get((u,m),np.nan):.1%}|' for u in ['single','mean1000'] for m in ['ell','W']))
    parts+=['','### 始点数の判断','目安は両指標の平均達成率が各95%以上となる最小の候補。条件ごとの保証ではない。距離は相対、D は絶対。']
    for title,unit,a,b in [('効率優先','mean1000','hit05','hit05'),('均衡','mean1000','hit01','hit01'),('高精度','mean1000','hit005','hit005'),('個別試行の参考','single','hit02','hit05')]:
        parts.append(f'- {title}（{a}、{b}）は {pick(unit,a,b) or "範囲内で未達"}。')
    parts+=['','64始点の扱いは上表の目的別達成率を参照。条件平均で基準に達した場合も個別精度を保証しない。全件を一律再計算する前に variance.csv でグラフ間・試行間分散と始点成分を比較し、始点成分が小さければ独立グラフとサイズを優先する。','',
    '### q=0.08 の局所比較','直前 L=256、距離16の全1,000試行から計算した比とクラスターブートストラップ区間。始点誤差は参考推定。']
    for r in unc[(unc.L==256)&(unc.l==16)&unc.q.isin([.07,.08,.09])].itertuples():
        parts.append(f'- q={r.q} は {r.estimate:.5f} [{r.low:.5f}, {r.high:.5f}]、始点由来の標準誤差 {r.se1000:.5f}。')
    parts+=['','単一の旧dfは採否の変化を含む。source1000.csv の l=−2 の抽出変動と比較し、変動幅が差より小さくても採用バイアスや構造差は残る。距離ごとの D とは異なる。','',
    '### 短絡辺除去対照','control.csv の fixed=1 は元の最大成分の全頂点を母集団に固定。到達不能対の逆距離を0とした効率と到達率を参照する。fixed=0 は操作後の最大成分を選び直した結果。']
    c=pd.DataFrame(controls)
    for mode,y in c[(c.L==256)&(c.q==.08)&(c.fixed==1)].groupby('remove'):
        parts.append(f'- 操作{mode} の到達率 {y.reach.mean():.4f}、効率 {y.efficiency.mean():.5f}。')
    parts+=['','### 今後の計算','plans.csv と budgets.csv はベンチマークからの計画値。512の既存分を利用して不足分を補い、同じqで1024を追加すると、増加域の延長と飽和開始の移動を比較できる。今回それらの本番は開始していない。','',
    '### 検証','各復元時に旧32・64始点の殻を整数で全距離照合。再現対象では最大低下・位置・前後PとS・時刻・要求数・短絡辺も確認。参照は全頂点のため抽出誤差はない。統計手法、比較の限界、文献、出力列は METHODS.md を参照。']
    (out/'REPORT_JA.md').write_text('\n'.join(parts),encoding='utf8')
report()
if not test:
    target=root/(out.name+'.zip')
    with zipfile.ZipFile(target,'x',compression=zipfile.ZIP_DEFLATED) as z:
        for p in [*src.glob('*.py'),*src.glob('*.java'),*root.glob('*.csv'),*root.glob('*.md'),root/'tests.txt',root/'volume.csv.gz',root/'progress.log',*fg.root.joinpath('figures').glob('*'),*out.glob('*')]:
            if p.is_file() and p.name not in ['radius_errors.csv.gz','errors.csv.gz']:z.write(p,str(p.relative_to(root) if root in p.parents else p))
        for p in [old.base/'design.csv',prior/'exponents.csv',prior/'means.csv',Path('scripts/edge25/Edge.java'),Path('scripts/dec17/ExactFinder.java'),Path('scripts/dec17/Trial.java'),Path('scripts/method1/MethodOne.java'),Path('scripts/edgeplus/distance.py')]:z.write(p,str(p))
    with zipfile.ZipFile(target) as z:assert z.testzip() is None
    (root/'latest.txt').write_text(str(out))
print(out)

