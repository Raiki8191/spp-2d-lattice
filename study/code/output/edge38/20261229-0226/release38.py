from fig38 import *
def release():
 s=pd.read_csv(F[10]/'summary512.csv')
 loc=pd.read_csv(F[10]/'locations512.csv')
 assert len(s)==410 and len(loc)==41000 and loc.run.nunique()==1000
 assert (loc.groupby(['run','site']).size()==1).all()
 assert (s[s.site.isin(['P90','P80','p450','t100'])].n==100).all()
 tab=F[4]/'数値と通過時期';tab.mkdir(exist_ok=True)
 fields=['init','P90','P80','P70','P60','P50','p450','t100','jump']
 t=s[s.site.isin(fields)]
 t.to_csv(tab/'summary_focus.csv',index=False,encoding='utf-8-sig')
 for y in ['Dmax','ell']:
  t.pivot(index='q',columns='site',values=y)[fields].to_csv(tab/f'{y}_table.csv',encoding='utf-8-sig')
  t[['q','site','n','graphs','units',y,y+'SE',y+'Lo',y+'Hi']].to_csv(tab/f'{y}_CI.csv',index=False,encoding='utf-8-sig')
 p=loc[loc.site=='P50']
 count=pd.crosstab(p.q,p.stage).reindex(columns=['before','jump','after'],fill_value=0)
 assert count['jump'].tolist()[5:]==[51,17,0,0,0]
 count.to_csv(tab/'P50_counts.csv',encoding='utf-8-sig')
 pd.read_csv(F[10]/'sensitivity512.csv').query("site=='P50'").to_csv(tab/'P50_strata.csv',index=False,encoding='utf-8-sig')
 curves=[]
 for u in main:
  a=pd.read_csv(F[10]/f'curves512_{u}.csv.gz')
  curves.append(a[a.site.isin(fields)])
 v=pd.concat(curves)
 v.to_csv(tab/'curves_focus.csv.gz',index=False)
 for site,title in [('p450','p=0.450000'),('t100','正方格子基準 p≈0.509873')]:
  fig,axes=plt.subplots(2,3,figsize=(15,9))
  g=t[t.site==site].sort_values('q')
  ax=axes.flat[0]
  for u in main:
   a=v[(v.site==site)&(v.q==u/10000)&(v.r>0)]
   ax.plot(a.r,a.D,**style(u));band(ax,a,'r','D',colors[u])
  ax.set(xscale='log',xlabel='距離 r（対数）',ylabel='D(r)（線形）')
  for ax,y,name in zip(list(axes.flat)[1:],['ell','P','shortRate','Rshort','Dmax'],['平均最短経路長','最大連結成分率 P','短絡辺残存率','経路短縮率','最大有効次元']):
   for _,row in g.iterrows():
    if pd.isna(row[y]):continue
    c=colors[round(row.q*10000)]
    ax.vlines(row.q,row[y+'Lo'],row[y+'Hi'],color=c,lw=2);ax.scatter(row.q,row[y],color=c,s=23)
   ax.set_xscale('symlog',linthresh=.1);ax.set_xticks([0,.025,.05,.075,.1,1],['0','.025','.05','.075','.1','1'])
   ax.set(xlabel='q（0.10まで線形、以降対数）',ylabel=name+'（線形）')
  savefig(fig,tab/f'{site}.png',f'L=512　{title}　95%信頼区間　定義できない値は空欄',main)
 (tab/'README.md').write_text('L=512。P90、P80を主比較、P50は通過時期別にも集計。p450は削除率0.45、t100は正方格子基準、jumpは各履歴の最大低下直前。P指定は初めて下回る前後で近い実在状態。初期未達はinitial_below。信頼区間はグラフ単位（q=0は履歴）の2,000回再抽出。Dmaxは平均A、平均Vの比から計算。',encoding='utf8')
def archives():
 package(O/'Professor_L512.zip',list(F[4].rglob('*')))
 package(O/'L512_Analysis.zip',list(F[4].rglob('*'))+list((F[5]/'L512').rglob('*'))+list((F[6]/'L512').rglob('*'))+list((F[7]/'L512').rglob('*'))+[F[9]/'V0_512.csv']+[x for x in F[10].iterdir() if '512' in x.name and not x.name.startswith('bench')]+[F[2]/'p0.json',F[2]/'plan.csv']+list(O.glob('*.py'))+list(O.glob('*.java')))
if __name__=='__main__':
 release();archives()
