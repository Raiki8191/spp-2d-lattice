from volume import *
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
plt.rcParams.update({'font.family':'Yu Gothic','font.size':10,'pdf.fonttype':42,'axes.spines.right':False,'axes.spines.top':False,'axes.grid':True,'grid.alpha':.16,'lines.linewidth':1.65})
figs=root/'figures';figs.mkdir(exist_ok=True)
def save(f,name):
 f.tight_layout()
 for ext in ('png','pdf'):f.savefig(figs/(name+'.'+ext),dpi=175,bbox_inches='tight')
 plt.close(f)
groups={'overview':[0,.01,.04,.05,.06,.1,1.],'low':Q[:5],'q05':Q[4:12],'q08':Q[10:15]+[.1],'high':Q[-4:]}
def color(q):return plt.cm.tab20([0,2,4,6,8,10,12,14,16,18,5,3,7,9,13,11,15,17,1][Q.index(q)])
def plot(ax,z,x,y,label,c,logx=False,logy=False):
 a=z[x].to_numpy();b=z[y].to_numpy()
 mask=np.isfinite(b)&(a>0 if logx else True)&(b>0 if logy else True)
 ax.plot(a[mask],b[mask],label=label,color=c)
 if y+'_lo' in z:
    lo=z[y+'_lo'].to_numpy();hi=z[y+'_hi'].to_numpy()
    ax.fill_between(a,lo,hi,where=mask&((lo>0) if logy else True),color=c,alpha=.11)
 if logx:ax.set_xscale('log')
 if logy:ax.set_yscale('log')
def label(ax,x,y,lx=False,ly=False):
 ax.set_xlabel(x+('（対数）' if lx else '（線形）'));ax.set_ylabel(y+('（対数）' if ly else '（線形）'))
def basefig():
 allv=pd.read_csv(root/'volume.csv.gz')
 v=allv[allv.K==64]
 z=v[v.L==256]
 for name,x,y,lx,ly,yl in [('F01','l','A',0,1,'距離別の平均頂点数 A'),('F02','l','V',1,1,'累積頂点数 V'),('F03','l','V',0,1,'累積頂点数 V'),('F04','l','W',1,0,'有効次元 D_W'),('F09','l','fraction',0,0,'飽和度 V / 平均 M'),('F10','fraction','W',0,0,'有効次元 D_W')]:
    f,axes=plt.subplots(1,2,figsize=(12,4.6))
    for ax,s,st in zip(axes,'AB',['初期','最大低下直前']):
        for q in groups['overview']:plot(ax,z[(z.q==q)&(z.state==s)],x,y,f'q = {q:g}',color(q),lx,ly)
        if y=='W':ax.axhline(2,color='gray',ls=':')
        label(ax,'距離 l' if x=='l' else '飽和度 V / 平均 M',yl,lx,ly);ax.set_title(st+'　L = 256')
    axes[1].legend(fontsize=8);save(f,name)
 f,axes=plt.subplots(2,3,figsize=(14,7))
 for i,s in enumerate('AB'):
    for ax,q in zip(axes[i],[0,.05,.08]):
        a=z[(z.q==q)&(z.state==s)]
        for j,(x,y,tag) in enumerate([('l','W','殻による比'),('l','C','対数中央差分'),('D2_l','D2','倍距離傾き')]):
            plot(ax,a,x,y,tag,f'C{j}',True)
        ax.set_title(('初期' if not i else '直前')+f'　q = {q:g}');label(ax,'代表距離','有効次元',True)
 axes[0,0].legend(fontsize=8);f.suptitle('L = 256　倍距離法の代表距離は √2 l');save(f,'F05')
 for group,qs in groups.items():
    f,axes=plt.subplots(1,2,figsize=(12,4.5))
    for ax,s,title in zip(axes,'AB',['初期','最大低下直前']):
        for q in qs:plot(ax,z[(z.state==s)&(z.q==q)],'l','W',f'q = {q:g}',color(q),True)
        ax.axhline(2,color='.5',ls=':');ax.set_title(title+'　L = 256');label(ax,'距離 l','有効次元 D_W',True)
    axes[1].legend(fontsize=8);save(f,'F08_'+group)
 for q in Q:
    f,axes=plt.subplots(1,2,figsize=(10,4))
    for ax,s,title in zip(axes,'AB',['初期','最大低下直前']):
        for i,l in enumerate(L):plot(ax,v[(v.L==l)&(v.state==s)&(v.q==q)],'l','W',f'L = {l}',f'C{i}',True)
        ax.axhline(2,color='.5',ls=':');ax.set_title(title+f'　q = {q:g}');label(ax,'距離 l','有効次元 D_W',True)
    axes[1].legend(fontsize=8);save(f,f'F07_{q:g}')
 f,axes=plt.subplots(2,3,figsize=(13,7))
 for ax,q in zip(axes.flat,[0,.01,.05,.06,.08,1.]):
    for s,tag,c in zip('AB',['初期','最大低下直前'],['#22647b','#d65335']):plot(ax,z[(z.state==s)&(z.q==q)],'l','W',tag,c,True)
    ax.set_title(f'q = {q:g}');label(ax,'距離 l','有効次元 D_W',True)
 axes[0,0].legend();f.suptitle('L = 256　同じ格子サイズでの比較');save(f,'F06')
 a=pd.read_csv(root/'failure_q.csv').pivot(index='L',columns='q',values='pass')/10
 f,ax=plt.subplots(figsize=(13,3.7));im=ax.imshow(a,vmin=0,vmax=100,cmap='Blues',aspect='auto')
 ax.set_xticks(range(19),[f'{q:g}' for q in Q],rotation=45);ax.set_yticks(range(4),L)
 for i,j in np.ndindex(a.shape):ax.text(j,i,f'{a.iloc[i,j]:.1f}',ha='center',va='center',color='white' if a.iloc[i,j]>65 else 'black',fontsize=8)
 ax.set(xlabel='張替え確率 q',ylabel='一辺 L',title='最大低下直前の従来の次元推定成功率（%）');save(f,'F11')
 f,axes=plt.subplots(2,2,figsize=(12,8))
 for i,s in enumerate('AB'):
    for j,ax in enumerate(axes[i]):
        for q in groups['overview']:
            a=v[(v.state==s)&(v.l==0)&(v.q==q)]
            ax.errorbar(a.L**2,a.ell,yerr=a.ell_ci,marker='o',label=f'q = {q:g}',color=color(q))
        ax.set_xscale('log');ax.set_xticks(np.square(L),np.square(L));ax.minorticks_off()
        if j==0:ax.set_yscale('log')
        label(ax,'頂点数 N','平均距離',1,j==0);ax.set_title('初期' if not i else '最大低下直前')
 axes[0,0].legend(fontsize=8);save(f,'F17')
 # Fixed distances, no selection by curve maxima.
 tab=pd.read_csv(root/'shortcuts.csv',header=[0,1],index_col=[0,1]).xs('mean',axis=1,level=1).loc[256]
 fit=pd.read_csv(prior/'exponents.csv');fit=fit[fit.sizes==4].pivot(index='q',columns='metric',values='estimate')
 tab=tab.join(fit[['Pm','Sm','J']].rename(columns={'J':'alpha'}))
 f,axes=plt.subplots(2,3,figsize=(13,8))
 for l,c in [(8,'C0'),(16,'C1'),(32,'C2')]:
    u=z[(z.state=='B')&(z.l==l)].set_index('q')
    tab['W'+str(l)]=u.W
    for ax,x,xl in zip(axes.flat,['J','alpha','Pm','Sm','rm','density'],['平均最大低下','最大低下の指数 α','直前の β / ν̄','直前の γ / ν̄','直前の削除率','内部短絡辺数 / M']):
        ax.errorbar(tab[x],u.W,yerr=(u.W_hi-u.W_lo)/2,fmt='o',ms=4,label=f'l = {l}',color=c,alpha=.8)
        ax.set(xlabel=xl,ylabel='直前の有効次元 D_W')
 axes[0,0].legend();f.suptitle('L = 256 の距離別有効次元と臨界観測量　指数は全4サイズ');save(f,'F18')
 tab.to_csv(root/'correspondence.csv')
if __name__=='__main__':basefig()
