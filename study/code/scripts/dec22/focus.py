"""Summary chart for the current pre-production or a completed integration directory."""
from design import BASE
import pandas as pd,numpy as np,sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
plt.rcParams.update({'font.family':'Yu Gothic','font.size':12,'pdf.fonttype':42,'axes.unicode_minus':False})
d=BASE/(sys.argv[1] if len(sys.argv)>1 else 'full/before')
z=pd.read_csv(d/'F0_changes.csv').query('L1==512 and L2==1024 and 0.05<=q<=0.07')
r=pd.read_csv(d/'distance.csv').query('0.05<=q<=0.07 and L>=512')
fig,axes=plt.subplots(1,2,figsize=(12.8,5.4))
for ax,k,title in zip(axes,['F0','ell_over_L'],['格子辺だけで残る割合  F₀','崩壊直前の平均距離 / L']):
 for l,col,marker in [(512,'#147776','o'),(1024,'#B54A21','s')]:
  t=r[r.L==l].sort_values('q'); y=t[k].values
  s='F0' if k=='F0' else 'ell';f=1 if k=='F0' else l
  ax.errorbar(t.q,y,yerr=np.maximum(0,[y-t[s+'_lo'].values/f,t[s+'_hi'].values/f-y]),fmt=marker+'-',lw=1.6,capsize=3,label='L = '+str(l),color=col)
 ax.set_title(title,pad=12);ax.grid(axis='y',alpha=.22)
 ax.spines[['right','top']].set_visible(False)
 ax.set_xticks([.05,.055,.06,.065,.07],['0.05','0.055','0.06','0.065','0.07'])
 ax.set_xlabel('張り替え確率 q');ax.legend(frameon=False)
axes[0].set_ylim(0,1.05)
fig.tight_layout(rect=[0,.11,1,1])
fig.text(.05,.04,'各点は初期グラフ等重みの平均。縦線はグラフ単位の再標本化による95%区間。点のない条件は未測定。',fontsize=11)
for ext in ['png','pdf']:fig.savefig(d/('focus.'+ext),dpi=160)
r.to_csv(d/'focus.csv',index=False)
