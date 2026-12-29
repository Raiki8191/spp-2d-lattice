from base29 import *
import matplotlib as mpl
mpl.use('Agg')
import matplotlib.pyplot as plt
mpl.rcParams.update({'font.family':'Meiryo','pdf.fonttype':42,'font.size':10,'axes.spines.top':False,'axes.spines.right':False,'axes.grid':True,'grid.alpha':.2,'lines.linewidth':1.65})
labels=['A   張り替え後・SPP開始前','B   辺単位の最大低下直前']
palette=['#18273b','#0072b2','#009e73','#d55e00','#934fb5','#c58c00','#b73462']
def draw(out):
 dest=R/'figures' if out==T else out/'figures'
 dest.mkdir(exist_ok=True)
 c=pd.read_csv(out/'conditions.csv');d=pd.read_csv(out/'curves.csv.gz');g=pd.read_csv(out/'global.csv')
 assert len(c)==84 and not d.duplicated(['L','q','state','r']).any()
 assert np.allclose(d.loc[d.r>0,'DW'],(d.r*d.A/d.V)[d.r>0])
 m=pd.read_csv(out/'measurements.csv.gz').groupby(['L','q','state']).ell.mean()
 for a in c.itertuples():
    t=d[(d.L==a.L)&(d.q==a.q)&(d.state==a.state)]
    assert abs(t.DW.max()-a.Dmax)<1e-8 and abs(m[a.L,a.q,a.state]-a.ell)<1e-7
 index=[]
 def fig(n=1,share=True):
    return plt.subplots(n,2,figsize=(12,4.9*n),sharey='row' if share else False,squeeze=False)
 def save(f,name,title,source):
    for ax in f.axes:ax.tick_params(labelleft=True)
    handles={}
    for ax in f.axes:
        lines,text=ax.get_legend_handles_labels()
        handles.update(zip(text,lines))
    f.suptitle(title,fontsize=15,y=.986)
    f.legend(handles.values(),handles.keys(),loc='lower center',bbox_to_anchor=(.5,.049 if len(f.axes)==2 else .026),ncol=8,frameon=False)
    f.text(.5,.012,'64 始点  ｜  測定数は conditions.csv 参照  ｜  距離は最大連結成分内の辺数',ha='center',fontsize=9)
    f.tight_layout(rect=[0,.14 if len(f.axes)==2 else .08,1,.94 if len(f.axes)==2 else .965])
    f.savefig(dest/(name+'.png'),dpi=220);f.savefig(dest/(name+'.pdf'));plt.close(f)
    index.append([name,title,source])
 def line(ax,t,x,y,i,label):
    xx=t[x].values;yy=t[y].values
    z=ax.plot(xx,yy,color=palette[i],label=label,marker='o' if len(t)<=6 else None,ms=4)[0]
    assert np.array_equal(z.get_ydata(),yy,equal_nan=True) and np.array_equal(z.get_xdata(),xx,equal_nan=True)
 def axes(ax,x,y,lx=False,ly=False):
    if lx:ax.set_xscale('log')
    if ly:ax.set_yscale('log')
    ax.set(xlabel=x+('（対数）' if lx else '（線形）'),ylabel=y+('（対数）' if ly else '（線形）'))
 for key,other in [('q','L'),('L','q')]:
    for k,b in d.groupby(key):
        if key=='L':k=int(k)
        for name,y,title in [('F3','A','平均殻頂点数'),('F6','DW','近傍の有効次元'),('F6pre','DW','有効次元   到達率20%以下')]:
            f,aa=fig()
            for j,st in enumerate('AB'):
                ax=aa[0,j];ax.set_title(labels[j])
                for i,(m,t) in enumerate(b[b.state==st].groupby(other)):
                    t=t[(t.r>=1)&(t.A>0)]
                    if name=='F6pre':t=t[t.reach<=.2]
                    line(ax,t,'r',y,i,f'{other}={m:g}')
                if name=='F3' and st=='A' and (key=='L' or k==0):
                    x=np.arange(1,b.L.max()//2);ax.plot(x,4*x,ls='--',color='black',label='q=0 理論 4r')
                axes(ax,'距離 r','殻 A(r)' if y=='A' else 'D_W(r)',y=='DW',y=='A')
            save(f,f'{name}_{key}{k:g}',f'{title}    |    {key} = {k:g}','curves.csv.gz')
 for l,b in d.groupby('L'):
    for y in ['A','V']:
        f,aa=fig(2)
        for j,st in enumerate('AB'):
            for u,ax in enumerate(aa[:,j]):
                ax.set_title(labels[j])
                for i,(q,t) in enumerate(b[b.state==st].groupby('q')):
                    line(ax,t[(t.r>0)&(t.reach<=.2)&(t.A>0)],'r',y,i,f'q={q:g}')
                axes(ax,'距離 r',y+'(r)',bool(u),True)
        save(f,f'F4_{y}_{l}',f'成長形の比較  |  L = {l}   到達率20%以下','curves.csv.gz')
 for name,x,y,lx,ly,title in [('size','L','ell',0,0,'平均距離 ℓ'),('logL','L','ell',1,0,'平均距離 ℓ'),('power','L','ell',1,1,'平均距離 ℓ'),('ratio','L','scaled',0,0,'ℓ / L'),('collapse','x','scaled',1,0,'ℓ / L'),('max','L','Dmax',0,0,'全域 D最大'),('maxlog','L','Dmax',1,0,'全域 D最大'),('pre','L','Dpre',0,0,'到達率20%以下 D最大'),('peak','L','r_peak',0,0,'殻ピーク距離'),('rmax','L','r_max',0,0,'D最大の距離'),*[(f'D{p}','L',f'D{p}',0,0,f'到達率 {p}% 初到達時の D') for p in [5,10,20]],('globalN','ell','D',1,0,'系全体の次元推定（N基準）'),('globalM','ell','D',1,0,'最大成分の次元推定（M基準）')]:
    f,aa=fig()
    data=g[g.base==name[-1]] if y=='D' else c
    for j,st in enumerate('AB'):
        ax=aa[0,j];ax.set_title(labels[j])
        for i,(q,t) in enumerate(data[data.state==st].groupby('q')):
            if x=='x' and q==0:continue
            line(ax,t,x,y,i,f'q={q:g}')
        axes(ax,dict(x='L √q',L='L',ell='隣接サイズの平均距離（幾何平均）')[x],title,lx,ly)
    save(f,name,title+('   |   Bは元のqによる参考変換' if x=='x' else ''),'global.csv' if y=='D' else 'conditions.csv')
 pd.DataFrame(index,columns=['figure','title','source']).to_csv(out/'index.csv',index=False,encoding='utf-8-sig')
