"""Edge 41. Aggregation of the within-largest-component mean distance, L=512."""
import csv, gzip, json, math, os
from collections import Counter
from pathlib import Path
for _k in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[_k]='1'
import numpy as np

Q=(0,100,200,300,400,500,525,550,575,600,700,1000,10000)
PS=tuple(f'P{i}' for i in (99,95,90,85,80,75,70,65,60,55,50))
SITES=('init','jump','p450','t100')+PS
KEY=('init','P90','P80','P70','P60','P50')
STAGES=('before','jump','after')
B=2000
L=512
N=L**2
SEED=41001
FIELDS='ell P p after delta cross left_ell left_P left_p left_after right_ell right_P right_p right_after'.split()
COLS='L q u id run graph_seed pair_seed path_seed best site targetP stage k G P p K seed total pairs ell after error left_k left_P left_ell right_k right_P right_ell'.split()
SOURCE=dict(zip(SITES,range(len(SITES))))


def check(valid,detail):
    if not valid:
        raise ValueError(str(detail))


def table(path,data):
    keys=list(dict.fromkeys(k for r in data for k in r))
    with path.open('x',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=keys)
        w.writeheader()
        for r in data:
            w.writerow({k:('' if isinstance(v,float) and not math.isfinite(v) else v)
                        for k,v in r.items()})


def distance(a,k,best):
    g=a['G']
    check(1<g<=N and a['k']==k and a['P']==g/N and a['p']==k/(2*N) and
          a['K']==min(64,g) and a['pairs']==a['K']*(g-1) and
          a['ell']==a['total']/a['pairs'] and 1<=a['ell']<=g-1 and
          int(a['after'])==int(k>=best),('distance',k,g))
    return a['ell'],a['P'],a['p'],int(a['after'])


def gather(records,out,n):
    # Compact numeric arrays keep neither the original full states nor all dictionaries in memory.
    values={u:np.full((n,len(SITES),len(FIELDS)),np.nan) for u in Q}
    keys={u:[] for u in Q}
    seen={k:set() for k in ('run','pair_seed','path_seed')}
    with gzip.open(out/'histories.csv.gz','xt',encoding='utf-8-sig',newline='',compresslevel=3) as f:
        writer=csv.DictWriter(f,fieldnames=COLS)
        writer.writeheader()
        for d in records:
            u=d['u']
            orig=d['old']
            best=d['best']
            check(d['L']==L and d['q']==u/10000 and u in Q and d['run']==orig['run'] and
                  d['loc']['init']==0 and d['loc']['jump']==int(orig['k'])-1==best-1 and
                  set(d['cross'])==set(PS) and d['states'][str(best-1)]['P']==float(orig['Pm']),
                  d['run'])
            base={k:d[k] for k in ('L','q','u','id','run','best')}
            base.update({k:orig[k] for k in ('graph_seed','pair_seed','path_seed')})
            for k in seen:
                check(base[k] not in seen[k],('duplicate',k,base[k]))
                seen[k].add(base[k])
            i=len(keys[u])
            check(i<n,(u,i))
            keys[u].append((str(base['graph_seed']),d['run']))
            for site,column in SOURCE.items():
                target=int(site[1:])/100 if site in PS else None
                item=dict(base,site=site,targetP=target)
                if site not in d['loc']:
                    check(site in PS and d['cross'][site]['stage']=='initial_below' and
                          d['states']['0']['P']<target,(d['run'],site))
                    writer.writerow(dict(item,stage='initial_below'))
                    continue
                idx=d['loc'][site]
                a=d['states'][str(idx)]
                row=values[u][i,column]
                row[:4]=distance(a,idx,best)
                item.update({k:a[k] for k in ('k','G','P','p','K','seed','total','pairs','ell','after')})
                if site in PS:
                    c=d['cross'][site]
                    l,r=c['left'],c['right']
                    left,right=(d['states'][str(t)] for t in (l,r))
                    stage='before' if r<best else 'jump' if r==best else 'after'
                    nearer=l if (left['G']+right['G'])*100<=2*N*int(site[1:]) else r
                    check(l+1==r and left['P']>=target>right['P'] and c['stage']==stage and
                          idx==nearer,(d['run'],site,'P crossing'))
                    row[4:6]=a['P']-target,STAGES.index(stage)
                    row[6:10]=distance(left,l,best)
                    row[10:14]=distance(right,r,best)
                    item.update(stage=stage,error=row[4],left_k=l,left_P=row[7],left_ell=row[6],
                                right_k=r,right_P=row[11],right_ell=row[10])
                writer.writerow(item)
    for u in Q:
        check(len(keys[u])==n,('row count',u,len(keys[u])))
        if u:
            counts=Counter(k[0] for k in keys[u])
            check(len(counts)==n//10 and set(counts.values())=={10},('graph groups',u,counts))
        order=sorted(range(n),key=keys[u].__getitem__)
        values[u]=values[u][order]
    check(np.allclose(values[0][:,0,0],L*N/(2*(N-1)),atol=1e-10,rtol=0),'q=0 origin')
    return values


def estimate(x,weights,multiplicity):
    # Pool sums and valid counts by graph. Reuse the same resampled graph weights for every site.
    valid=np.isfinite(x[:,0])
    z=np.column_stack([np.where(valid[:,None],x,0.),valid.astype(float)])
    grouped=z.reshape(-1,multiplicity,z.shape[1]).sum(axis=1)
    sample=weights@grouped
    ok=sample[:,-1]>0
    boot=np.full((len(weights),x.shape[1]),np.nan)
    boot[ok]=sample[ok,:-1]/sample[ok,-1,None]
    point=(z[:,:-1].sum(0)/valid.sum() if valid.any() else np.full(x.shape[1],np.nan))
    return point,boot,int((grouped[:,-1]>0).sum())


def summarize(u,cube,draws):
    n=len(cube)
    step=10 if u else 1
    g=n//step
    rng=np.random.default_rng([SEED,L,u])
    weights=rng.multinomial(g,np.full(g,1/g),size=draws).astype(float)
    main=[];sensitivity=[];distribution={}
    for site,col in SOURCE.items():
        x=cube[:,col]
        ok=np.isfinite(x[:,0])
        modes={'main':(ok,0)}
        if site in PS:
            modes.update({'left':(ok,6),'right':(ok,10),
                          'within01':(np.abs(x[:,4])<=.01+1e-12,0),
                          'within02':(np.abs(x[:,4])<=.02+1e-12,0),
                          'selected_pre':(x[:,3]==0,0),'selected_post':(x[:,3]==1,0)})
            for j,stage in enumerate(STAGES):
                modes['cross_'+stage]=(x[:,5]==j,0)
        for mode,(mask,offset) in modes.items():
            y=np.where(mask[:,None],x[:,offset:offset+4],np.nan)
            point,boot,units=estimate(y,weights,step)
            fixed=not u and site=='init'
            if fixed:
                # All origins on the unrewired torus share the exact same distance law.
                point=x[0,:4]
                boot[:]=point
            valid=np.isfinite(boot[:,0])
            m=int(mask.sum())
            row=dict(L=L,q=u/10000,u=u,site=site,subset=mode,n=m,
                     graphs=units if u else int(m>0),units=1 if fixed else units,
                     validDraws=int(valid.sum()),targetP=int(site[1:])/100 if site in PS else None,
                     fixed=int(fixed))
            for j,name in enumerate(('ell','P','p','after')):
                row[name]=point[j]
                v=boot[valid,j]
                # A singleton with no independent replication cannot support an interval.
                use=(units>=2 or fixed) and len(v)>1
                low,high=np.percentile(v,[2.5,97.5]) if use else (np.nan,np.nan)
                row[name+'Lo']=low;row[name+'Hi']=high
                if j==0:
                    row['ellSE']=float(v.std(ddof=1)) if use and not fixed else (0 if fixed else None)
                    if use and mode=='main':
                        check(low-1e-8<=point[j]<=high+1e-8,(u,site,'ell outside CI',point[j],low,high))
            if mode!='main':
                sensitivity.append(row)
                continue
            row.update(planned=n,missing=n-m,ellN=m)
            if site in PS:
                err=np.abs(x[ok,4])
                row.update(MAE=float(err.mean()) if m else None,
                           bias=float(x[ok,4].mean()) if m else None,
                           within01=int((err<=.01+1e-12).sum()),within02=int((err<=.02+1e-12).sum()))
                for j,k in enumerate(STAGES):
                    row['cross_'+k]=int((x[:,5]==j).sum())
                check(sum(row['cross_'+k] for k in STAGES)==m,(u,site))
            else:
                check(m==n,(u,site))
            main.append(row)
            distribution[site]=boot[:,0].copy()
    return main,sensitivity,distribution


def report(out,lookup,draws,n,fixture):
    text=['# L=512 の最大連結成分内の平均最短経路長','']
    if fixture:
        text.extend(['**描画試験用の合成データです。研究結果として使用できません。**',''])
    text += [f'張り替え確率 q の13水準で各{n:,}履歴、計{n*13:,}履歴を集計した。周期境界で N = C = {N:,}。各状態の最大連結成分に含まれる頂点数を G とし、成分内で最大64始点から各始点自身を除く G−1 頂点への距離を測った。各履歴で距離の総和を K(G−1) で割り、その値を有効履歴間で平均した。K は使用始点数である。','',
    'SPPの要求で経路上の複数辺を削除する場合も、既存の順序で辺を1本ずつ扱った。最大低下直前は同率で最初の最大低下の辺を除く直前とした。P 固定では通過前後のうち目標に近い側を採用し、同距離なら通過前とした。開始時点で既に指定値を下回る履歴は当該地点だけ観測不能とした。','',
    f'95%信頼区間は q ごとに{draws:,}回のパーセンタイル法で算出した。q>0 は初期グラフ単位で10反復を束ねて復元抽出し、各地点で有効な履歴の合計値と件数の比を再計算した。初期状態では各グラフが同数回現れる。q=0 の初期距離は固定し、進行中の状態は独立なSPP履歴を復元抽出した。乱数は NumPy default_rng([{SEED},512,u])、u = 10000q を用い、同じ q の全地点に共通の重みを適用した。単独の再抽出単位しかない部分群には区間を付けなかった。','',
    '## 変化領域での比較','',
    '| 指定P | q=0.05 | 0.0525 | 0.055 | 0.0575 | 0.06 |','|---|---:|---:|---:|---:|---:|']
    us=(500,525,550,575,600)
    for site in KEY[1:]:
        text.append('| '+f'{int(site[1:])/100:.2f}'+' | '+' | '.join(f"{lookup[u,site]['ell']:.3f}" for u in us)+' |')
    text+=['','表の値は履歴平均である。隣接 q 間の差の区間を adjacent_q.csv に示した。複数の条件に対する同時信頼区間ではない。','']
    for site in ('P90','P80','P50'):
        z=[lookup[u,site] for u in us]
        changes=[b['ell']-a['ell'] for a,b in zip(z,z[1:])]
        largest=max(map(abs,changes))
        pairs=[f'{u/10000:.4f} → {v/10000:.4f}（差 {delta:+.3f}）'
               for u,v,delta in zip(us,us[1:],changes) if abs(delta)==largest]
        text.append(f"- P={int(site[1:])/100:.2f} で、表の隣接点間の平均距離差が絶対値で最大となる区間は"+'、'.join(pairs)+'。')
    text+=['','## P の飛び越えと解釈上の注意','']
    for u in (500,550,600):
        a=lookup[u,'P50']
        text.append(f"- q={u/10000:.4f} で P=0.50 を最大低下で通過した履歴は {a['cross_jump']}/{a['n']}。採用した実測 P の平均は {a['P']:.4f}、指定値からの平均絶対誤差は {a['MAE']:.4f}。")
    text+=['','同じ指定 P でも、最大低下をまたぐと実際の成分率や測定段階が異なる。通過の分類と採用された状態の前後を分けて確認する必要がある。L=512 の成分内距離だけから、無限系での転移や短絡辺による因果的な経路短縮量は判定できない。区間には有限サイズ補正や始点数を変えた場合の系統誤差を含めていない。','',
    '## 数値表の読み方','',
    '- summary.csv は全作図元。init は開始前、jump は最大低下直前、p450 と t100 は辺削除率 0.45 と正方格子基準 0.509873 に最も近い辺番号を表す。P は実測成分率、p は実測辺削除率、after は採用状態が最大低下後の割合。ell は距離、Lo と Hi は95%区間、SE は標準誤差、n は有効履歴数、graphs はグラフ数、units は再抽出単位数。','- histories.csv.gz は履歴・地点別の数表。観測不能は initial_below とし、各通過の両側を保存した。numeric.csv は主要6地点の抜粋。','- sensitivity.csv と P50.csv では、left と right は通過直前と直後、selected_pre と selected_post は採用状態の最大低下との前後、cross_before・cross_jump・cross_after は通過辺と最大低下の関係、within01・within02 は実測 P の許容差を示す。validDraws は有効な再抽出回数。欠測値は空欄で示す。']
    (out/'REPORT.md').write_text('\n'.join(text)+'\n',encoding='utf8')


def _analyse(records,out,n,draws,fixture=False):
    from plot41 import render
    out=Path(out)
    out.mkdir(parents=True,exist_ok=True)
    check(not any(out.iterdir()),'Fresh analysis directory required')
    cubes=gather(records,out,n)
    summary=[];sensitivity=[];diff=[];lookup={}
    for i,u in enumerate(Q):
        rows,parts,dist=summarize(u,cubes.pop(u),draws)
        summary+=rows
        sensitivity+=parts
        for r in rows:
            lookup[u,r['site']]=r
        if i:
            low=Q[i-1]
            for site in SITES:
                b=dist[site]-prev[site]
                b=b[np.isfinite(b)]
                delta=lookup[u,site]['ell']-lookup[low,site]['ell']
                lo,hi=np.percentile(b,[2.5,97.5]) if len(b) else (np.nan,np.nan)
                diff.append(dict(site=site,q_low=low/10000,q_high=u/10000,delta=delta,
                                 deltaLo=lo,deltaHi=hi,validDraws=len(b)))
        prev=dist
    check(len(summary)==195 and len(sensitivity)==1287,'Missing analysis rows')
    table(out/'summary.csv',summary)
    table(out/'sensitivity.csv',sensitivity)
    table(out/'P50.csv',[r for r in summary+sensitivity if r['site']=='P50'])
    table(out/'numeric.csv',[r for r in summary if r['site'] in KEY])
    table(out/'adjacent_q.csv',diff)
    report(out,lookup,draws,n,fixture)
    images=render(out,fixture)
    info=dict(L=L,total=13*n,per_q=n,sites=len(SITES),summary_rows=len(summary),
              bootstrap=draws,seed=SEED,fixture=fixture,images=images)
    (out/'analysis.json').write_text(json.dumps(info,indent=2),encoding='utf8')
    return info


def analyse(records,out):
    return _analyse(records,out,1000,B)
