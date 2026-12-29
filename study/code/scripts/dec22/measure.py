from design import *
import pandas as pd,numpy as np,sys
from inventory_settings import Q,LL
from launch import SUPPLEMENT
from itertools import product
old=Path('output/dec22-fss')
m=pd.read_csv(old/'means.csv').set_index(['q','L'])
t=pd.read_csv(BASE/'history_index.csv',dtype={'graph_id':str})
h=pd.concat([pd.read_csv(BASE/f) for f in sys.argv[1:]])
assert h.id.is_unique
h=h.merge(t[['id','gs','seed','graph_id','rep','q','L']],on=['id','gs','seed','q','L'],validate='1:1')
full=len(sys.argv)>4
if full:
 missing=pd.read_csv(BASE/'unavailable.csv')
 assert len(h)==44701 and set(t.id)-set(h.id)==set(missing.id)
else:
 assert len(h)==3200 and h.groupby(['q','L']).size().eq(100).all()
assert h.ell_before_64.notna().all()
h=h.rename(columns={'ell_before_64':'ell','rep':'repeat'})
a=pd.read_csv(old/'events.csv.gz',dtype={'graph_id':str},low_memory=False)
cols=['q','L','graph_id','repeat']
keys=cols+['ell','F0','D_short_gcc','D_lattice']
c=a[a.used&(a.group=='dec20')&a.q.isin(Q)].rename(columns={'ell_minus_64':'ell','V0_fraction':'F0'}).copy()
p=pd.read_csv(next(Path('output/dec17-request/production').glob('analysis-c051*/runs.csv')),usecols=['graph_seed','D_short_gcc','D_lattice','P_before','ell_before_64'])
p['graph_id']='prod-'+p.graph_seed.astype(str);p['repeat']=p.groupby('graph_id').cumcount()
c=c.merge(p,on=['graph_id','repeat'],how='left',validate='1:1')
assert np.allclose(c[c.q>0].ell,c[c.q>0].ell_before_64)
c.loc[c.q==0,['D_short_gcc','D_lattice']]=0
v=pd.concat([c[keys],h[keys]],ignore_index=True)
assert not v.duplicated(cols).any()
assert len(v.merge(a[a.used][cols],on=cols,validate='1:1'))==len(v)
dest=BASE/'full' if full else BASE
dest.mkdir(exist_ok=True)
v.to_csv(dest/'measured.csv',index=False,na_rep='NA')
r=pd.read_csv(old/'distance.csv');r['graph_id']='old-'+r.seed.astype(str)
match=h.merge(r,on=['q','L','graph_id'])
np.testing.assert_allclose(match.ell,match.ell_minus_64,atol=1e-10)
np.testing.assert_allclose(match.F0,match.V0_fraction)
print('overlapping previous distance records',len(match))
rows=[]
for q,l in product(Q,LL):
 key=q,l
 ss=v[(v.q==q)&(v.L==l)]
 u=h[(h.q==q)&(h.L==l)]
 n,g=m.loc[key,['trials','graphs']] if key in m.index else (0,0)
 task='確定100×10' if key in [(float(k),j) for k,j in CONDITIONS] else '別枠30×10' if key in [(float(k),j) for k,j in SUPPLEMENT] else '不要'
 fixed=q==0
 init='固定格子から復元可' if fixed else '保存'
 path='保存・対象全件確認' if full else '保存・再生標本で確認'
 jump='前後6量一致'
 labels='置換なし' if fixed else 'seedから復元'
 if n and u.empty:
  init='格子原本' if fixed else '保存'
  path='全件' if fixed else '詳細1件/10000'
  labels='置換なし' if fixed else '原本に保存'
  jump='計測済・全件再生可' if fixed else '計測済・再生1件'
 if full and fixed and len(ss)<n:
  path='保存区間のみ';jump=f'{int(n-len(ss))}件は保存外に最大低下'
 sec=u.seconds.mean()
 vals=ss.groupby('graph_id')[['ell','F0','D_short_gcc','D_lattice']].mean().mean()
 rows.append([q,l,int(n),int(g),'有' if n else '無',*[x if n else '無' for x in (init,path,path,jump,labels)],len(ss),ss.ell.count(),ss.F0.count(),ss.D_short_gcc.count(),ss.D_lattice.count(),vals.ell,vals.F0,vals.D_short_gcc,vals.D_lattice if len(ss) and ss.D_lattice.notna().all() else np.nan,sec,(sec*len(u)/5/60 if len(u) else 0) if n else None,task])
df=pd.DataFrame(rows,columns='q L trials graphs request initial edges_history boundaries pre_state labels measured ell_n F0_n D_short_gcc_n D_lattice_n ell F0 D_short_gcc D_lattice sec_per_replay est_all_min_5workers plan'.split())
df.to_csv(dest/'coverage.csv',index=False,encoding='utf-8-sig',na_rep='NA')
print(df.pivot(index='q',columns='L',values='measured'));print(df.est_all_min_5workers.sum())
print(df[df.q.isin([.05,.06,.07])][['q','L','ell','F0','D_short_gcc','D_lattice']])
