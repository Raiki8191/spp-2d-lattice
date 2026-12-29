from plots import *
def finish(base=O,test=False):
 out=base/'final';out.mkdir(exist_ok=True)
 d=read(base/'all.csv')
 for name in ['fits','shape','folds','comparison']:
  frame=pd.concat([read(base/f'boot{u}/{name}.csv') for u in qs],ignore_index=True)
  frame.to_csv(out/(name+'.csv'),index=False)
 fits=read(out/'fits.csv');cmp=read(out/'comparison.csv')
 main=fits[(fits.span=='C')&(fits.method=='OLS')]
 hyper=fits[fits['var']=='2beta+gamma']
 hyper.to_csv(out/'hyperscaling.csv',index=False)
 assert len(main)==21 and len(d)==119000 and d.run.is_unique
 if not test:
  assert set(fits.reps)=={10000,5000} and (fits.loc[fits.method=='KS','reps']==5000).all()
  suspect=fits[~fits.inside]
  if len(suspect):raise ValueError('estimate outside CI: '+suspect.to_string())
 def get(q,v,m='OLS'):
  return fits[(fits.span=='C')&(fits.q==q)&(fits.method==m)&(fits['var']==v)].iloc[0]
 frozen=dict(sizes=sizes,primary='C',sha=sha(out/'fits.csv'),source=sha(base/'all.csv'),old=sha(B/'FROZEN.json'),estimates=main.to_dict('records'))
 if (out/'FROZEN.json').exists():assert js(out/'FROZEN.json')==frozen
 else:atomic(out/'FROZEN.json',frozen)
 val=read(A/'original.csv');val=val[val.L==1024]
 assert len(val)==1400 and not set(val.run)&set(d.run)
 results=[];precision=[];focus=[]
 for u in qs:
  q=u/10000;xs=arrays(d,q)
  for j,(v,s) in enumerate(zip('PS',[1,-1])):
   yy=[a[:,j] for a in xs];z=val.loc[val.q==q,v+'m'].values
   assert len(z)==200
   assert abs(slope(np.array([x.mean() for x in yy]),s)-get(q,v).est)<1e-12
   for m in ['OLS','KS','WLS']:
    p=get(q,v,m).est
    w=[ks(x*l**(2*s*p),z*1024**(2*s*p)) for x,l in zip(yy,sizes)]
    results.append(dict(q=q,var=v,method=m,p=p,n=200,meanKS=np.mean(w),KS512=w[-1],ratio512=z.mean()/yy[-1].mean()*4**(s*p)))
   # Impact of L=512 on OLS variance and cluster-aware bin uncertainty
   scale=np.log(np.square(sizes));weight=(scale-scale.mean())/sum((scale-scale.mean())**2)
   xx=[x*l**(2*s*get(q,v).est) for x,l in zip(yy,sizes)]
   edges=np.linspace(min(map(min,xx)),max(map(max,xx)),31)
   R=10 if q else 1;contrib=[]
   for l,x,b in zip(sizes,xx,weight):
    g=x.reshape(-1,R);means=g.mean(1)
    contrib.append(b*b*means.var(ddof=1)/len(g)/means.mean()**2)
    bins=np.array([np.histogram(row,edges)[0]/R for row in g])
    se=np.sqrt(bins.var(axis=0,ddof=1).sum()/len(g))
    precision.append(dict(q=q,var=v,L=l,n=len(x),binSE=se,expected1000=se*np.sqrt(len(x)/1000),variance=contrib[-1],share512=None))
   for h in precision[-4:]:h['share512']=contrib[-1]/sum(contrib)
 for v in 'PS':
  delta=np.load(base/'boot600/ols.npz')[v]-np.load(base/'boot500/ols.npz')[v]
  focus.append(dict(var=v,**interval(delta)))
 for name,items in [('validation1024',results),('precision',precision),('change0506',focus)]:save(out/(name+'.csv'),items)
 counts=read(base/'actual.csv')
 counts.merge(main.pivot(index='q',columns='var',values=['est','lo','hi']).pipe(lambda a:a.set_axis(['_'.join(k) for k in a.columns],axis=1)).reset_index(),on='q').to_csv(out/'conditions.csv',index=False)
 drawall(d,fits[fits.span=='C'],out)
 lines=['# 辺単位の最大低下直前の有限サイズ解析','','119,000履歴。主解析は L=64,128,256,512、N=L²。各サイズの標本平均を対数変換して等重みで回帰。括弧内は再標本化の95%区間。q>0はグラフ、q=0は履歴を再抽出し、PとSに同じ抽出を適用した。','',
 '|q|β/ν̄⁻|γ/ν̄⁻|2β/ν̄⁻+γ/ν̄⁻|','|---|---|---|---|']
 def fmt(x):return f'{x.est:.4f} [{x.lo:.4f}, {x.hi:.4f}]'
 for u in qs:
  q=u/10000
  lines.append(f'|{q:.2f}|'+ '|'.join(fmt(get(q,v)) for v in ['P','S','2beta+gamma'])+'|')
 lines+=['','## 追加前後の比較','','旧標本を含むため独立な2群ではない。KSは6対の平均。同数比較は固定済み新指数で各サイズから1,000履歴ずつ非復元抽出した100組の平均。','',
 '|q|量|指数差|区間幅縮小率|旧KS|新KS|同数KS|512の分散寄与（近似）|','|---|---|---|---|---|---|---|---|']
 for r in cmp[cmp.method=='OLS'].itertuples():
  h=next(x for x in precision if x['q']==r.q and x['var']==r.var)
  lines.append(f'|{r.q:.2f}|{r.var}|{r.delta:+.4f}|{r.widthReduction:.1%}|{r.oldKS:.4f}|{r.newKS:.4f}|{r.equal1000:.4f}|{h["share512"]:.1%}|')
 lines+=['','## 重点条件','']
 for h in focus:lines.append(f"- q=0.06 − 0.05、{h['var']}の指数差 {h['est']:+.4f} [{h['lo']:.4f}, {h['hi']:.4f}]。")
 for v in 'PS':
  row=cmp[(cmp.q==.07)&(cmp['var']==v)&(cmp.method=='unit')].iloc[0]
  lines.append(f'- q=0.07、{v}平均規格化のKSは旧{row.oldKS:.4f}、新{row.newKS:.4f}、同数{row.equal1000:.4f}。形状差と標本変動はこの値だけで識別できない。')
 for q in [.1,1.]:
  h=get(q,'2beta+gamma')
  lines.append(f'- q={q:.2f}、超スケーリング和の区間は1を'+('含む。' if h.lo<=1<=h.hi else '含まない。'))
 lines+=['','precision.csv は30ビンの確率の標準誤差の二乗和平方根と、同じ分散を仮定した1,000履歴換算値。512の分散寄与はデルタ法。2,000履歴の十分性は必要精度に依存する。','',
 'fits.csv のBは128以上、Cは64以上。WLSは対数平均のブートストラップ分散の逆数を固定。KSは0.001刻みの最小点周辺を0.0001刻みで探索。通常10,000回、KS 5,000回。folds.csv は5分割。validation1024.csv は指数固定後のedge32と同じ検証標本。有限サイズ補正や削除順序の系統誤差は区間に含まれず、無限系の転移次数は断定できない。']
 (out/'REPORT.md').write_text('\n'.join(lines),encoding='utf8')
 with zipfile.ZipFile(out/'DataCollapse_OLS.zip','w',zipfile.ZIP_DEFLATED) as z:
  for f in (out/'OLS').glob('*.png'):z.write(f,f.name)
 with zipfile.ZipFile(out/'DataCollapse_OLS.zip') as z:assert len(z.namelist())==7 and not z.testzip()
 with zipfile.ZipFile(out/'Results.zip','w',zipfile.ZIP_DEFLATED) as z:
  for f in out.rglob('*'):
   if f.is_file() and f.suffix!='.zip':z.write(f,f.relative_to(out))
  for pattern in ['*.csv','*.py','*.java','*.md','*.ps1','seal.json','approved.json','checks.json']:
   for f in base.glob(pattern):z.write(f,'experiment/'+f.name)
 with zipfile.ZipFile(out/'Results.zip') as z:assert not z.testzip()
if __name__=='__main__':finish()
