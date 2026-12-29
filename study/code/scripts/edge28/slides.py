from plots import *
z=pd.read_csv(D/'curves64.csv.gz')
s=pd.read_csv(D/'scaling.csv')
def panel(title,labels,series,x,y):
 return dict(title=title,categories=list(map(str,labels)),series={k:[round(float(t),10) for t in v] for k,v in series.items()},x=x,y=y)
def shape(state,fig):
 vals={}
 if fig==6:rs=[1,2,4,8,16,32,64,128,256]
 elif fig==3:rs=list(range(1,21)) if state=="A" else list(range(50,1001,50))
 else:rs=list(range(1,17))
 for l,q in ([(l,.05) for l in [256,512,1024]] if fig==3 else [(1024,q) for q in [.01,.05,.08]]):
    a=z[(z.L==l)&(z.q==q)&(z.state==state)].set_index('r')
    v=a.reindex(rs).fillna({'DW':0})
    vals['L='+str(l) if fig==3 else 'q='+str(q)]=v.DW if fig==6 else np.log10(v.A)
 return panel('A　張り替え完了後' if state=='A' else 'B　最大低下辺の削除直前',rs,vals,'距離 r（対数目盛）' if fig==6 else '距離 r','近傍次元 D(r)' if fig==6 else 'log₁₀ A(r)')
def scale(state):
 v=s[s.state==state]
 return panel('A　初期の平均距離' if state=='A' else 'B　初期 q による参考比較',[6.4,12.8,25.6,51.2,102.4],{f'q={q:g}':v[(v.q==q)&(v.x>=6.4)&(v.x<=102.4)].sort_values('x').y for q in [.01,.04]},'L√q（対数目盛）','平均距離 ℓ / L')
items=[]
for fig in [3,4,5,6]:items.append([scale(st) if fig==5 else shape(st,fig) for st in 'AB'])
(D/'charts.json').write_text(json.dumps(items,ensure_ascii=False,allow_nan=False),encoding='utf8')
