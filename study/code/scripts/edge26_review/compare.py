"""Design-based comparison of source sampling and graph-to-graph variability."""
import numpy as np, pandas as pd, json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
root=Path('output/edge26-fractal')
out=root/'review'
plt.rcParams.update({'font.family':'Yu Gothic','pdf.fonttype':42,'font.size':10,'axes.spines.right':False,'axes.spines.top':False})
d=pd.read_csv(out/'by_condition.csv')
f,axes=plt.subplots(1,3,figsize=(15,4.8))
for ax,k,ylabel in zip(axes,['ell_MRE','D_MAE','joint_hit005'],['平均距離の相対誤差（%）','有効次元の平均絶対誤差','3距離とも誤差0.005以内（%）']):
 for (l,r),color in zip(d.groupby('L'),['#087878','#c4532c']):
    a=r.pivot(index='K',columns='q',values=k)
    if k!='D_MAE':a*=100
    ax.fill_between(a.index,a.min(axis=1),a.max(axis=1),color=color,alpha=.11)
    ax.plot(a.index,a.mean(axis=1),marker='o',ms=4,label=f'L = {l}',color=color)
 ax.set_xscale('log',base=2);ax.axvline(64,ls=':',color='gray');ax.set_xticks(a.index,a.index,rotation=45)
 ax.set(xlabel='始点数 K（対数）',ylabel=ylabel)
 ax.grid(axis='y',alpha=.22);ax.legend()
axes[0].set_title('個別グラフの平均距離')
axes[1].set_title('個別グラフの有効次元')
axes[2].set_title('1,000件相当の条件平均・始点誤差のみ')
f.suptitle('最大低下直前の始点数と測定精度　各サイズ13条件、各条件50グラフ')
f.text(.5,.012,'帯は条件間の最小～最大値。対象距離は 8、16、32。右図では各グラフの始点抽出を20回ずつ組み合わせた。',ha='center',fontsize=9)
f.tight_layout(rect=(0,.055,1,.98))
for ext in ['png','pdf']:f.savefig(out/('precision.'+ext),dpi=170)
r=pd.read_csv(out/'by_radius.csv')
s=r[r.l.isin([8,16,32])].groupby('K').agg(mean_hit=('individual_hit01','mean'),worst_hit=('individual_hit01','min'),worst_p95=('pooled_p95','max'))
print(s)
# Cluster bootstrap on 50 distinct graph/trial units, retaining fit failures.
rng=np.random.default_rng(261227)
rows=[]
for q in [.07,.08,.09,.1]:
 group=[]
 for j in range(50):
    file=root/'results'/('{}'+'_E256q{:05}_{:03}.npz').format('rep' if j==0 else 'replay',round(q*10000),j)
    with np.load(file) as z:
        df=json.loads(str(z['meta']))['df']
        df64=z['samples'][3,:,1]
        group.append([np.nan_to_num(df),np.isfinite(df),np.nansum(df64)/100,np.isfinite(df64).mean()])
 g=np.array(group)
 w=np.vstack([np.ones(50),rng.multinomial(50,[1/50]*50,10000)])@g
 v=w[:,0]/w[:,1];u=w[:,2]/w[:,3]
 for tag,a in [('all',v),('K64',u),('sampling_effect',u-v)]:
    lo,hi=np.quantile(a[1:],[.025,.975])
    assert lo<=a[0]<=hi
    rows.append(dict(q=q,type=tag,value=a[0],low=lo,high=hi))
p=pd.DataFrame(rows)
p.to_csv(out/'selection.csv',index=False);print(p)
