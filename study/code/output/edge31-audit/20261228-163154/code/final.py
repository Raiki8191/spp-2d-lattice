from compare import *
def tables(full):
 out=O/('complete' if full else 'interim');out.mkdir(exist_ok=True)
 base=read(O/'original.csv').query('L>=128')
 r=read(O/'replay.csv')
 if not full:r=r[r.N==128**2]
 assert r.run.is_unique and not r.isna().any().any()
 b=base.merge(r,on='run',suffixes=('','_new'),validate='1:1')
 assert len(b)==len(r)==(22400 if full else 7000)
 assert (b.N==b.L**2).all()
 for k in ['accepted','success_index','position','length','ties','rewired']:assert (b[k]==b[k+'_new']).all()
 assert ((b.k==b.e_b)&(b.e_a==b.k-1)&(b.r_J==b.J_request)&(b.J<=b.r_J)&(b.J*2<=b.Pm)&(b.Pm-b.Pp==b.J)).all()
 for tag,cols in [('classPlot',['Pm','Sm']),('classFull',['Pm','Sm','Pp','Sp','J'])]:
    same=[np.logical_and.reduce([b[x]==b[t+'_'+x] for x in cols]) for t in ['e','r']]
    b[tag]=np.array(['D','A','B','C'])[same[0]*1+same[1]*2]
 b.to_csv(out/'joined.csv.gz',index=False)
 assert b.classFull.isin(['A','C']).all()
 summary=[];gs=[];probs=[];examples=[];points=[]
 for (q,l),g in b.groupby(['q','L']):
    n=int(l)**2;m=2*n
    assert len(g)==(200 if l==1024 else 1000)
    row=dict(q=q,L=l,count=len(g),dfs=g.dfs.sum(),interior=((g.position>1)&(g.position<g.length)).sum(),ties=(g.ties>1).sum(),equalJ=(g.J==g.r_J).sum(),differentRequest=(g.req_index!=g.success_index).sum(),meanEdge=g.J.mean(),meanRequest=g.r_J.mean())
    for tag in ['classPlot','classFull']:
        for c in 'ABCD':row[tag+c]=(g[tag]==c).sum()
    for p in ['inv','rnd']:
        for k in ['Pm','Sm','J','k']:
            v=g[p+'_'+('b' if k=='k' else k)]-g[k]
            row[p+k+'Changed']=(v!=0).sum();row[p+k+'MAE']=v.abs().mean();row[p+k+'Bias']=v.mean()
    summary.append(row)
    if l==128:
        for z in g[(g.position>1)&(g.position<g.length)&(g.e_J!=g.r_J)&(g.classPlot=='A')&(g.dfs>0)].itertuples():
            a=read(O/'events'/(z.run+'.csv'));a.insert(0,'run',z.run);a.insert(0,'q',q)
            assert a.edgeMax.sum()==1 and a[a.edgeMax].deleted.item()==z.k
            examples.append(dict(q=q,run=z.run,t=z.tc,j=z.success_index,k=z.k,position=z.position,length=z.length,request=z.req_index,edgeP=z.Pm,requestP=z.r_Pm,edgeS=z.Sm,requestS=z.r_Sm,edgeJ=z.J,requestJ=z.r_J))
            points.append(a[(a.success==z.success_index)&(abs(a.deleted-z.k)<=3)])
    u=g.drop_duplicates('graph');assert len(u)==(len(g)//10 if q else 1)
    if q==0:assert ((g.deg4==n)&(g.local==m)&(g.G0==n)).all()
    if q==1:assert (g.rewired==m).all()
    gs.append(dict(q=q,L=l,N=n,M=m,graphs=len(u),meanDegree=2*m/n,degreeVariance=u.degreeVar.mean(),selected=u.rewired.mean(),selectedVar=u.rewired.var(ddof=0),expectedVar=m*q*(1-q),rate=u.rewired.mean()/m,untouched=m-u.rewired.mean(),local=u.local.mean(),new=u.rewired.mean(),nonlocalEdges=m-u.local.mean(),regenerated=(u.local+u.rewired-m).mean(),sameSlot=u.restored.mean(),isolates=u.deg0.mean(),isolatedFraction=u.deg0.mean()/n,G0=u.G0.mean()/n))
    if q==1:
        total=n*(n-1)//2;k=n-1
        prob=math.exp(sum(math.log1p(-m/(total-i)) for i in range(k)));s=0
        for i in range(31):
            probs.append(dict(L=l,d=i,empirical=u['deg'+str(i)].mean()/n,expected=prob if i<30 else max(0,1-s)))
            s+=prob;prob*=((k-i)*(m-i))/((i+1)*(total-k-m+i+1))
 for key,arr in [('conditions',summary),('graphs',gs),('degree',probs),('examples',examples)]:dump(out/(key+'.csv'),arr)
 pd.concat(points).to_csv(out/'events_short.csv',index=False)
 text=['# 辺単位SPP　削除履歴の照合結果' if full else '# 中間結果　L=128のみ',f'照合 {len(b):,} / 22,400、本表の対象外 {22400-len(b):,}。直接探索 {int(b.dfs.sum())} 状態（同じ位置の再確認を含む）。計算手順、原論文比較、判定の限界は ../REPORT.md を参照。','',
 '| q | L | 件数 | P⁻,S⁻のみ A/B/C/D | 前後とJ A/B/C/D | 内部 | 逆順でJ変化 | シャッフルでJ変化 |','|---|---|---|---|---|---|---|---|']
 for z in summary:
    text.append('| '+' | '.join(map(str,[z['q'],z['L'],z['count'],*['/'.join(str(z[t+c]) for c in 'ABCD') for t in ['classPlot','classFull']],z['interior'],z['invJChanged'],z['rndJChanged']]))+' |')
 text+=['','A 辺のみ、B 要求のみ、C 両者、D どちらにも一致せず。位置を分類条件に含めず、k は別途全照合。内部は経路の両端を除く。',f'辺のみ {sum(b.classPlot=="A")}、両者 {sum(b.classPlot=="C")}（作図2列）。要求のみ、どちらにも不一致はともに0。両者一致例は識別の根拠から除いた。最大ジャンプの要求上限・半分上限、J の差分恒等式違反はいずれも0。','',
 '## q=1 の確認','| L | 平均次数 | 次数分散 | 孤立比率 | 初期最大成分比率 |','|---|---|---|---|---|']
 for z in gs:
    if z['q']==1:text.append('| '+' | '.join(f'{z[k]:.6g}' for k in ['L','meanDegree','degreeVariance','isolatedFraction','G0'])+' |')
 text+=['','## 履歴例','全例は examples.csv と events_short.csv、要求全体は ../events/。成功要求番号と全要求時計 t を区別。','| q | run | 成功要求 | 辺番号 | 位置/長さ | 辺直前P | 要求直前P |','|---|---|---|---|---|---|---|']
 for z in examples:text.append('| {q} | {run} | {j} | {k} | {position}/{length} | {edgeP:.5f} | {requestP:.5f} |'.format(**z))
 if full:
    checks=read(O/'sensitivity_raw.csv').merge(b,on='run',validate='1:1')
    assert len(checks)==28
    for a,c in [('reverse','inv'),('shuffle','rnd')]:
        for u,v in zip(['J','P','S','k'],['J','Pm','Sm','b']):
            assert (checks[a+'_'+u]==checks[c+'_'+v]).all()
    text+=['','保存済みの28件の順序変更例で逆順・シャッフル各々のJ、P、S、kも全て一致。']
    plot(b,out,LS)
    fit=read(out/'comparison_exponents.csv')
    for t in read(O/'fits.csv').query('Lmin==128').itertuples():
        assert abs(t.estimate-fit[(fit.q==t.q)&(fit.event=='Edge before')&(fit['var']==t.var)].exponent.item())<1e-13
    text+=['','## 全件判定','再生対象全件で保存された辺単位の前後、ジャンプ位置・量、要求最大量を再現。辺単位の作図として使用可能。要求単位の結果で代用できない。初期構造の検査、P、S、観測位置の照合は検査範囲で正常。最短路全数の独立列挙は行っていない。','4行の比較図は上から辺直前、辺直後、要求直前、要求直後。各々の平均から別々に指数を推定。比較図は独立再計算のため原PNGと外観が異なる。逆順、無作為順は同一履歴内での感度検証。','', '~~~',fit.pivot(index=['q','var'],columns='event',values='exponent').round(5).to_string(),'~~~']
 (out/'RESULT.md').write_text('\n'.join(text),encoding='utf-8')
 print(len(b),b.classPlot.value_counts(),b.classFull.value_counts(),collections.Counter(x['q'] for x in examples))
 return out
if __name__=='__main__':pack(tables(len(sys.argv)==1))
