from fig38 import *
def scale():
 data=pd.concat([pd.read_csv(F[10]/f'summary{l}.csv') for l in Lset]).sort_values('L')
 res=[];contrasts=[];power=[]
 for u in main:
  q=u/10000;ls=sorted(Lset)
  s=data[data.q==q]
  draws=[np.load(F[10]/f'draws{l}_{u}.npz') for l in ls]
  cv=[pd.read_csv(F[10]/f'curves{l}_{u}.csv.gz') for l in ls]
  for k in ['ell','Dmax','Rshort','G_ell','D']:
   fig,axes=plt.subplots(2,3,figsize=(14,8))
   for ax,site in zip(axes.flat,focus):
    g=s[s.site==site].sort_values('L')
    ax.set_title(label(site))
    if k=='D':
     for l,v in zip(ls,cv):
      a=v[(v.r>0)&(v.site==site)]
      ax.plot(a.r,a.D,label=f'L={l}')
     ax.set(xscale='log',xlabel='距離 r（対数）',ylabel='D(r)（線形）')
    else:
     x='G' if k=='G_ell' else 'L';y='ell' if k=='G_ell' else k
     ax.plot(g[x],g[y],'.-',color=colors[u]);band(ax,g,x,y,colors[u])
     ax.set(xlabel=('最大成分の頂点数' if x=='G' else 'L')+'（線形）',ylabel={'ell':'平均最短経路長','Dmax':'有効次元の最大値','Rshort':'経路短縮率'}[y]+'（線形）')
   if k=='D':axes[0,2].legend(loc='center left',bbox_to_anchor=(1,0.5),frameon=False)
   savefig(fig,F[8]/f'{k}_{u}.png',f'q={q:.2f}　L=64～1024　パネル別に軸範囲を設定')
  for site in ['init']+['P'+str(i) for i in Ptargets]+['t100','jump']:
   g=s[s.site==site].sort_values('L')
   if len(g)!=5 or (g.n==0).any():continue
   def values(key):return np.vstack([g[key].to_numpy(),np.column_stack([z[site+'_'+key] for z in draws])])
   X=np.log(values('G'));Y=values('ell')
   for start in [0,1]:
    for kind in ['log','power']:
     x=X[:,start:];y=Y[:,start:] if kind=='log' else np.log(Y[:,start:])
     dx=x-x.mean(1,keepdims=True);slope=(dx*y).sum(1)/(dx*dx).sum(1)
     a=y.mean(1)-slope*x.mean(1);pred=a[:,None]+slope[:,None]*x
     if kind=='power':pred=np.exp(pred)
     err=Y[:,start:]-pred
     se,lo,hi=ci(slope[1:]);_,al,ah=ci(a[1:])
     for j,l in enumerate(ls[start:]):
      res.append(dict(q=q,site=site,model=kind,Lmin=ls[start],Lmax=1024,L=l,intercept=a[0],aLo=al,aHi=ah,slope=slope[0],se=se,lo=lo,hi=hi,residual=err[0,j],prediction=pred[0,j],rmse=np.sqrt(np.mean(err[0]**2))))
  for l,z in zip(ls,draws):
   for site in ['init','p50','p100','t50','t90','t100','t105','P50','jump']:
    a=s[(s.site==site)&(s.L==l)].iloc[0]
    if not a.n:continue
    delta=z[site+'_D16']-z[site+'_D8'];se,lo,hi=ci(delta)
    contrasts.append(dict(q=q,L=l,site=site,Dchange=a.D16-a.D8,lo=lo,hi=hi,saturation=a.sat16,ell=a.ell,R=a.Rshort,remaining=a.short,post=a.after))
    for key in ['ell','Dmax']:
     need=math.ceil(a.units*(1.96*a[key+'SE']/(.05*a[key]))**2)
     power.append(dict(q=q,L=l,site=site,key=key,units=a.units,estimatedAdditionalRuns=max(0,need-int(a.units))*(10 if u else 1)))
   z.close()
 save(F[8]/'fits.csv',res);save(F[10]/'precision.csv',power)
 c=pd.DataFrame(contrasts);c.to_csv(F[8]/'contrasts.csv',index=False)
 return data,c
def report(d,c):
 lines=['# SPPの進行と距離構造','', '50条件、各100履歴の再生。P固定では目標通過前後の近い側を使用。表の後列は既に最大低下を経験した割合。距離は最大成分内の各履歴平均を等重み集計した。Rは張替辺を除いた最大成分内の同じ頂点対で測る短縮率。比較不能は欠測。','',
 '## 事前仮説の検討','D(16)−D(8) は距離による増加の一指標。V(16)が最終体積の半分を超えた場合は飽和に注意。区間は2,000回の対応を保ったグラフ再抽出（q=0は独立履歴）。多重比較は未調整。増加と経路短縮が共存しても無限系での分類は保留する。','']
 for name in ['p50','t50','t100','P50','jump']:
  lines+=['### L=512　'+('p=0.05' if name=='p50' else label(name)),'','|q|平均距離|D増分 [95%区間]|飽和率|残存本数|R|後|増加仮説|','|---|---|---|---|---|---|---|---|']
  for x in c[(c.L==512)&(c.site==name)].itertuples():
   verdict='飽和注意・保留' if x.saturation>.5 else '増加を支持' if x.lo>0 else '増加に反する' if x.hi<0 else '保留'
   lines.append(f'|{x.q:.2f}|{x.ell:.2f}|{x.Dchange:.3f} [{x.lo:.3f},{x.hi:.3f}]|{x.saturation:.2%}|{x.remaining:.1f}|{x.R:.3f}|{x.post:.1%}|{verdict}|')
  lines.append('')
 lines+=['## qによる変化とサイズ依存性','q=0.01の格子への接近は初期とp=0.05の距離差を比較。q=0.02～0.04の段階性とq=0.05～0.06の変化は隣接差で評価。','']
 for l in sorted(Lset):
  g=d[d.L==l]
  def vec(name,k):return g[g.site==name].sort_values('q')[k].to_numpy()
  gap=[abs(vec(site,'ell')[1]-vec(site,'ell')[0]) for site in ['init','p50']]
  lines.append(f'- L={l}。格子との距離差は {gap[0]:.2f} → {gap[1]:.2f}。'+('接近方向。' if gap[1]<gap[0] else '接近を支持しない方向。'))
  for site in ['t100','P50']:
   a=vec(site,'ell');b=vec(site,'Rshort');h=vec(site,'D16')
   steps=np.diff(b[1:6])
   lines.append(f'  - {label(site)}。q=0.01から0.05までのRの隣接差 '+', '.join(f'{v:+.3f}' for v in steps)+('。単調増加。' if min(steps)>0 else '。単調増加ではない。')+f' q=0.06−0.05で平均距離 {a[6]-a[5]:+.3f}、D(16) {h[6]-h[5]:+.3f}、R {b[6]-b[5]:+.3f}。')
 small=d[(d.short>0)&(d.RshortHi<.05)]
 small.to_csv(F[9]/'low_effect.csv',index=False)
 lines+=['',f'残存本数の平均が正で短縮率の95%区間上限が5%未満の集計行は{len(small)}件。探索的な基準で、重なる観測位置も含む。','',
 'p0でのq=0.05とP=0.5でのq=0.06は上表の距離・次元・短縮率を併読する。P通過時の混合はsensitivityのpre/postと左右を参照。q間の差は記述的で、連続性や急変の判別は保留。サイズ比較はfits.csvに全5サイズと最小サイズ除外の結果を保存。対数型は距離=a+b log G、べき型はlog距離=a+b log G。異なる目的関数のため元尺度残差も確認する。','',
 'precision.csvの提案は95%半幅を推定値の5%とする仮の必要数。標準誤差が独立単位数の平方根に反比例すると仮定し、q>0は新規グラフ10反復で換算。初期グラフ10個と少なく、区間は予備的である。']
 (F[11]/'REPORT.md').write_text('\n'.join(lines),encoding='utf8')
if __name__=='__main__':
 report(*scale())
 def items(ids):return [p for i in ids for p in F[i].rglob('*') if p.is_file()]
 package(O/'AllSizes.zip',items([5,6,7,8,9]))
 package(O/'Report.zip',items([1,2,11])+[p for p in items([10]) if p.suffix=='.csv'])
 package(O/'Analysis.zip',items([1,2,*range(4,12)])+[p for p in O.iterdir() if p.suffix in ['.py','.java','.ps1','.txt','.json']])
