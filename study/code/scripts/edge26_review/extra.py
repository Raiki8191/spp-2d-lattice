from pathlib import Path
import numpy as np,pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
root=Path('output/edge26-fractal')
out=root/'review'
final=next(root.glob('final-*/cost.csv')).parent
plt.rcParams.update({'font.family':'Yu Gothic','pdf.fonttype':42,'font.size':10,'axes.spines.right':False,'axes.spines.top':False})
c=pd.read_csv(final/'control.csv')
c['group']=np.minimum(2,c.remove)
summary=c.groupby(['L','q','fixed','group'])[['M','reach','efficiency','conditional_ell','short','local']].mean().reset_index()
summary.to_csv(out/'control_mean.csv',index=False)
fig,axes=plt.subplots(1,2,figsize=(12,4.3))
for ax,v,label in zip(axes,['reach','efficiency'],['到達できた頂点対の割合','平均逆距離（到達不能は0）']):
    for i,tag in enumerate(['除去前','内部短絡辺を除去','同数の格子辺を除去・5回平均']):
        g=summary[(summary.fixed==1)&(summary.L==256)&(summary.group==i)&summary.q.between(.01,.10)]
        ax.plot(g.q,g[v],marker='o',ms=4,label=tag,color=['#364966','#c14e2c','#008178'][i])
    ax.grid(axis='y',alpha=.25);ax.set(xlabel='張替え確率 q',ylabel=label)
axes[0].legend(fontsize=8)
fig.suptitle('直前の最大成分の頂点集合を固定した除去対照　L = 256、各条件1グラフ')
fig.tight_layout()
for ext in ['pdf','png']:fig.savefig(out/('control.'+ext),dpi=175)
cost=pd.read_csv(final/'cost.csv')
bench=cost[cost['mode']=='bench']
bench.groupby(['L','K']).agg({'gen':'mean','spp':'mean','restore':'mean','bfs':'mean','hist':'mean','save':'mean','analysis':'mean','peak':'max','bytes':'mean'}).to_csv(out/'cost_mean.csv')
s=pd.read_csv(root/'progress.log',sep=' ',names=['time','task','seconds','threads'])
s=s[s.task.str.startswith('speed')].groupby('threads').seconds.agg(['count','max','mean'])
s['approx_trials_per_sec']=s['count']/s['max'];s.to_csv(out/'speed.csv')
v=pd.read_csv(root/'volume.csv.gz')
z=v[(v.K==64)&(v.state=='B')&(v.L==256)&v.l.isin([8,16,32,64])]
z.pivot(index='q',columns='l',values='W').to_csv(out/'D_by_q.csv')
a=pd.read_csv(out/'by_condition.csv')
b=pd.read_csv(out/'by_radius.csv')
print('L256 q0.08',b.query('L==256 and q==.08 and K==64').to_string(index=False))
print(a.query('K==64').sort_values('joint_hit005').head(4))
print(s)
