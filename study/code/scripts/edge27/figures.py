from core import *
import matplotlib as mpl
mpl.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
mpl.rcParams.update({'font.family':'Meiryo','pdf.fonttype':42,'axes.spines.top':False,'axes.spines.right':False,'axes.unicode_minus':False,'font.size':10})
colors=['#006f83','#cc542c','#53459b','#9b7620','#3c8051','#92366c']
names=['距離別の殻','到達体積の両対数表示','到達体積の片対数表示','初期と最大低下直前の有効次元','系の大きさと直前の次元','張り替え確率と直前の次元','飽和の診断','差分と始点数への感度','始点数・時間・参照との差','張り替え確率と距離別の変化']
def draw(out,f):
 m=f[(f.cap==64)&(f.ell>0)]
 l=int(m.L.max());s=m[(m.L==l)&(m.q10000==500)]
 catalog=[]
 def canvas(title,n=1):
    fig,axes=plt.subplots(1,n,figsize=(10,5.3),squeeze=False)
    fig.subplots_adjust(left=.09,bottom=.22,top=.84,right=.97,wspace=.32)
    fig.suptitle(title,fontsize=15,y=.968)
    return fig,axes[0]
 def save(num,d,fig,axes,unit,claim,source='curves.csv.gz',xlabel='最短経路距離 ℓ',note=''):
    for ax in axes:
        ax.grid(alpha=.2);ax.set_xlabel(xlabel);ax.legend(fontsize=8,frameon=False,ncol=2)
    fig.text(.09,.045,unit+'\n'+note,fontsize=8)
    d.to_csv(out/(num+'.csv.gz'),index=False)
    for ext in ['png','pdf']:fig.savefig(out/(num+'.'+ext),dpi=165)
    plt.close(fig)
    catalog.append([num,claim,unit,note,source,'scripts/edge27/figures.py'])
 def line(ax,d,y,label,i,band=False,x='ell'):
    ax.plot(d[x],d[y],color=colors[i%6],label=label,lw=1.7)
    if band:ax.fill_between(d[x].to_numpy(float),d.lo.to_numpy(float),d.hi.to_numpy(float),color=colors[i%6],alpha=.18)
 def label(g):return f'K={g.Kmin.min()}–{g.Kmax.max()}  n={g.n.max()}'
 note='帯は初期構造単位の点別95%区間（q=0 の直前は履歴単位）。飽和後の低下に注意。'
 for i,y in enumerate(['A','V','V','DW','DW','DW','reach'],1):
    d=s
    if i==5:d=m[(m.state=='B')&(m.q10000==500)]
    if i==6:d=m[(m.state=='B')&(m.L==l)&m.q10000.isin([0,500,650,800,1000,10000])]
    unit=('各L' if i==5 else f'L={l}')+('・各q' if i==6 else '・q=0.05')+'　A は構造数、B は履歴数'
    fig,(ax,)=canvas(names[i-1]+'    '+unit.split('　')[0])
    for j,(key,g) in enumerate(d.groupby('L' if i==5 else 'q' if i==6 else 'state')):
        tag=('L=' if i==5 else 'q=' if i==6 else '')+str(key)+'  '+label(g)
        line(ax,g[g[y]>0] if i<=3 else g,y,tag,j,4<=i<=6)
        if i==7:ax.plot(g.ell,g.unsat,'--',color=colors[j],label=key+' 未飽和')
    if i in (2,4,5,6,7):ax.set_xscale('log')
    if i<=3:ax.set_yscale('log')
    if 4<=i<=6:ax.axhline(2,color='gray',ls=':')
    ax.set_ylabel(dict(A='殻の平均頂点数',V='平均到達頂点数',DW='有効次元 D_W',reach='到達率（実線）と未飽和割合')[y])
    save(f'F{i:02}',d,fig,[ax],unit,['殻の広がりを比較する。','べき成長なら直線に近づく。','指数成長なら直線に近づく。','距離によって初期と直前の差は変化する。','同じ距離でサイズ差を読む。','q の順序は距離に依存し得る。','到達率と未飽和割合は異なる。'][i-1],note=note if 4<=i<=6 else 'A は初期、B は直前。対数軸でゼロは非表示。')
 fig,axes=canvas(names[7],2)
 g=s[s.state=='B']
 for j,(k,x) in enumerate([('DW','ell'),('central','ell'),('double','double_at')]):line(axes[0],g,k,['式(24)','中央差分','倍距離'][j],j,x=x)
 for ax in axes:ax.set_xscale('log');ax.set_ylabel('有効次元')
 p=out/'precision.csv.gz'
 if p.exists():
    z=pd.read_csv(p);z=z[(z.L==z.L.max())&(z.state=='B')&(z.ell>0)]
    u=min(z.q.unique(),key=lambda q:abs(q-.05));z=z[z.q==u]
    for j,(k,h) in enumerate(z.groupby('K')):line(axes[1],h,'diff',f'256 − {k}  n={h.n.iloc[0]}',j,True)
    axes[1].set_ylabel(f'同一履歴の差  L={int(z.L.max())} q={u:g}')
    g=pd.concat([g,z])
 else:axes[1].plot([],[],label='追加データ未取得')
 save('F08',g,fig,axes,f'左 L={l} q=0.05 B '+label(s),'差分による近似と標本数による差を区別する。',note=note)
 fig,axes=canvas(names[8],2)
 cost=pd.read_csv('output/edge26-fractal/review/cost_mean.csv')
 for j,(k,h) in enumerate(cost[cost.K<=512].groupby('L')):line(axes[0],h,'bfs',f'L={k}',j,x='K')
 axes[0].set_ylabel('直前 BFS 秒（前回測定）')
 ref=pd.read_csv(out/'accuracy.csv.gz')
 if len(ref):
    ref=ref[(ref.ell==8)&(ref.state=='B')].copy();ref['err']=ref['diff'].abs()
    for j,(k,h) in enumerate(ref.groupby('L')):
        line(axes[1],h.groupby('cap',as_index=False).err.mean(),'err',f'L={k} n={len(h)//3}',j,x='cap')
 axes[1].set_ylabel('距離8の平均絶対差')
 save('F09',pd.concat([ref,cost]),fig,axes,'独立な512始点2組との比較。実Kは各成分サイズまで。','参照測定にも抽出誤差がある。','accuracy.csv.gz, edge26 review/cost_mean.csv','始点数の上限','左と右の測定対象は異なる。')
 for suffix,a,b in [('a',0,1),('b',.04,.065),('c',.065,.1)]:
    z=m[(m.L==l)&(m.state=='B')&m.ell.isin([8,16,32,64,128])&m.q.between(a,b)]
    fig,axes=canvas(names[9]+f'    L={l}',2)
    for j,(k,h) in enumerate(z.groupby('ell')):
        line(axes[0],h,'DW',f'ℓ={k}',j,True,'q')
        line(axes[1],h,'change',f'ℓ={k}',j,x='q')
        axes[1].fill_between(h.q.to_numpy(),h.change_lo.to_numpy(),h.change_hi.to_numpy(),color=colors[j],alpha=.13)
    axes[0].set_ylabel('直前 D_W');axes[1].set_ylabel('直前 − 初期')
    save('F10'+suffix,z,fig,axes,f'L={l}  '+label(z),'距離別に q への応答を読む。',xlabel='張り替え確率 q',note=note)
 pd.DataFrame(catalog,columns=['番号','要点','読み方','注意','原表','生成']).to_csv(out/'figures.csv',index=False,encoding='utf-8-sig')
