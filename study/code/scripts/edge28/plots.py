from audit import *
import pandas as pd,numpy as np,matplotlib as mpl
mpl.use('Agg')
import matplotlib.pyplot as plt
mpl.rcParams.update({'font.family':'Meiryo','pdf.fonttype':42,'axes.spines.top':False,'axes.spines.right':False,'axes.unicode_minus':False,'font.size':11})
O=D/'fig';O.mkdir(exist_ok=True)
colors=['#06777c','#ce5728','#4756a1','#958019','#994778','#287d43','#5c5965']
def save(f,name,z):
 f.tight_layout(pad=1.3)
 for ext in ['png','pdf']:f.savefig(O/(name+'.'+ext),dpi=160)
 z.to_csv(O/(name+'.csv.gz'),index=False)
 plt.close(f)
def panels(z,group,tag,suffix):
 for y in ['A','DW']:
    fig,axs=plt.subplots(1,2,figsize=(12,4.55))
    for ax,state,title in zip(axs,'AB',['A　張り替え後','B　最大低下直前']):
        for j,(x,g) in enumerate(z[z.state==state].groupby(group)):
            a=g[g.r>0]
            if y=='A':a=a[a.A>0]
            col=colors[j%7]
            ax.plot(a.r,a[y],color=col,label=f'{group}={x:g}  n={int(g.n.iloc[0])}',lw=1.5)
            if y=='DW':ax.fill_between(a.r.to_numpy(),a.lo.to_numpy(),a.hi.to_numpy(),color=col,alpha=.15)
        if y=='A':ax.set_yscale('log')
        else:ax.set_xscale('log')
        ax.set(xlabel='距離 r',ylabel='平均殻 A(r)' if y=='A' else '近傍次元 D(r)',title=title+'    '+tag)
        ax.legend(fontsize=8,frameon=False,ncol=2);ax.grid(alpha=.15)
    save(fig,('F6' if y=='DW' else 'F3' if group=='L' else 'F4')+suffix,z)
def old():
 p=pd.read_csv(F/'curves.csv.gz').query('cap==64').rename(columns={'ell':'r'})
 p['D_excl']=p.r*p.A/(p.V-1).replace(0,np.nan)
 p.to_csv(D/'curves64.csv.gz',index=False)
 assert len(p.groupby(['L','q','state']))==228
 for q in [0,.01,.05,.08,.1]:panels(p[p.q==q],'L',f'q={q:g}',f'_q{q:g}')
 for l in [512,1024]:
    for i,qs in enumerate([[0,.01,.05,.08,.10,1],*np.array_split(sorted(p.q.unique()),3)]):
        panels(p[(p.L==l)&p.q.isin(qs)],'q',f'L={l}',f'_L{l}_{i}')
 res=[]
 for (l,q,state),g in p.groupby(['L','q','state']):
    r=dict(L=l,q=q,state=state,n=g.n.iloc[0],end=g.r[g.A>0].max(),weighted=g.r@g.A/(g.V.max()-1))
    for t in [.1,.25,.9]:
        a=g[g.reach<=t]
        r[f'r{int(t*100)}']=g.r[g.reach>t].min()
        if len(a)>1:r[f'peak_r{int(t*100)}']=a.loc[a.DW.idxmax(),'r']
    res.append(r)
 pd.DataFrame(res).to_csv(D/'bounds.csv',index=False)
if __name__=='__main__':old()
