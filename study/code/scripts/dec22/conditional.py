"""Exploratory descriptions, with no extrapolation outside common supported bins."""
from design import BASE
import pandas as pd,numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from pathlib import Path
D=BASE/'conditional';D.mkdir(exist_ok=True)
v=pd.read_csv(next(Path('output/dec17-request/production').glob('analysis-c051*/runs.csv')),usecols=['q','graph_id','run_id','P_before','ell_before_64','delta_P_max'])
v.columns=[{'P_before':'P','ell_before_64':'ell','delta_P_max':'J'}.get(k,k) for k in v.columns]
assert len(v)==v.run_id.nunique()==140000 and v.graph_id.nunique()==280 and (v.groupby('graph_id').size()==500).all()
v['bin']=np.floor(v.P/.01).astype(int)
def save(x,k):pd.DataFrame(x).to_csv(D/(k+'.csv'),index=False)
save(v,'scatter')
stats=[];bins=[];fixed=[]
fig,axes=plt.subplots(3,5,figsize=(16,9),sharex=True,sharey=True)
for (q,t),ax in zip(v.groupby('q'),axes.flat):
 x=t[['P','ell','J']];means=t.groupby('graph_id')[['P','ell','J']].mean()
 centered=x-t.groupby('graph_id')[['P','ell','J']].transform('mean')
 # Projection inside each q and graph. Include centered quadratic curvature.
 u=centered.P.to_numpy();y=centered.ell.to_numpy();j=centered.J.to_numpy()
 u2=(x.P**2-(x.P**2).groupby(t.graph_id).transform('mean')).to_numpy()
 X=np.column_stack([u,u2])
 ey=y-X@np.linalg.lstsq(X,y,rcond=None)[0];ej=j-X@np.linalg.lstsq(X,j,rcond=None)[0]
 fixed.append(pd.DataFrame({'q':q,'graph_id':t.graph_id,'residual_ell':ey,'residual_J':ej}))
 a=np.column_stack([u*u,u*y,ey*ey,ej*ej,ey*ej])
 a=pd.DataFrame(a).groupby(t.graph_id.to_numpy()).sum().values
 w=np.vstack([np.ones(20),np.random.default_rng([12222026,int(q*100)]).multinomial(20,[.05]*20,10000)])
 z=w@a;sl=z[:,1]/z[:,0]
 stats.append([q,x.P.corr(x.ell),means.P.corr(means.ell),centered.P.corr(centered.ell),sl[0]*.1,*np.quantile(sl[1:]*.1,[.025,.975]),x.ell.corr(x.J),np.corrcoef(ey,ej)[0,1],ey@ej/(ey@ey)*100])
 for b,g in t.groupby('bin'):
  if len(g)>=30 and g.graph_id.nunique()>=10:
   bins.append([q,b,b*.01,(b+1)*.01,len(g),g.graph_id.nunique(),g.P.mean(),g.ell.mean(),g.J.mean()])
 ax.scatter(x.P,x.ell,s=.6,alpha=.12,c='#005B83',rasterized=True)
 ax.set_title(f'q = {q:g}');ax.grid(alpha=.15)
axes.flat[-1].axis('off');fig.supxlabel('P before');fig.supylabel('Mean shortest path length before collapse (edges)');fig.tight_layout()
def export(fig,name):
 for ext in ['png','pdf']:fig.savefig(D/(name+'.'+ext),dpi=170)
 plt.close(fig)
export(fig,'scatter')
s=pd.DataFrame(stats,columns='q raw_P_ell between_P_ell within_P_ell ell_per_0.1P_FE lo hi raw_ell_J partial_ell_J J_per_100ell_FE'.split());save(s,'correlation')
print(s.round(4).to_string(index=False))
b=pd.DataFrame(bins,columns='q bin left right n graphs meanP ell J'.split());save(b,'bins')
df=pd.concat(fixed);save(df.groupby('q')[['residual_ell','residual_J']].corr().reset_index(),'partial')
comparisons=[]
for qs in [[.05,.06],[.06,.07],[.05,.06,.07],list(s.q)]:
 z=b[b.q.isin(qs)]
 common=z.groupby('bin').size();common=common[common==len(qs)].index
 for q in qs:
  h=z[(z.q==q)&z.bin.isin(common)]
  comparisons.append(['/'.join(map(str,qs)),q,len(common),h.n.sum(),h.meanP.mean(),h.ell.mean(),h.J.mean(),','.join(map(str,common))])
out=pd.DataFrame(comparisons,columns='comparison q common_bins n standardized_P standardized_ell standardized_J bins'.split());save(out,'common')
print(out.head(8))
fig,ax=plt.subplots(figsize=(9,5))
for q in [.05,.06,.07]:
 a=b[b.q==q];ax.scatter(a.meanP,a.ell,s=20,label=f'q = {q}')
ax.set(xlabel='P before (bin width 0.01)',ylabel='Mean distance (edges)',title='L = 512   |   At least 30 trials and 10 graphs per bin')
ax.legend();fig.tight_layout();export(fig,'overlap')
