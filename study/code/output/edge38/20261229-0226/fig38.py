from analyse38 import *
import matplotlib as mpl
mpl.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from PIL import Image
mpl.rcParams.update({'font.family':'Meiryo','font.size':10,'lines.scale_dashes':False,'axes.spines.top':False,'axes.spines.right':False,'axes.unicode_minus':False})
palette=['#101820','#2673b5','#42a899','#775b96','#ad7940','#da3a2e','#007d44','#963db2','#d68504','#4958cf']
colors=dict(zip(main,palette))
def style(u):
 return dict(color=colors[u],ls=['-',(0,(4,1.4)),(0,(2,1)),(0,(4,1,1,1))][main.index(u)%4],lw=1.55)
reps=[0,100,500,600,1000,10000]
focus=['init','P90','P80','P70','P60','P50']
rel=['init','t50','t75','t90','t100','t105']
def label(s):
 if s=='init':return 'SPP開始前'
 if s=='jump':return '最大低下直前'
 if s[0]=='t':return f'{int(s[1:])/100:g} p₀'
 return f'P={int(s[1:])/100:.2f}'
def savefig(fig,path,title,series=None):
 path.parent.mkdir(exist_ok=True,parents=True)
 fig.suptitle(title,fontsize=14,y=.99)
 if series:
  fig.legend(handles=[Line2D([],[],label=f'q={u/10000:.2f}',**style(u)) for u in series],loc='lower center',ncol=min(5,len(series)),frameon=False)
 fig.tight_layout(rect=(0,.115 if series else .02,1,.93 if len(fig.axes)>1 else .91),pad=1.2)
 fig.savefig(path,dpi=330,facecolor='white',bbox_inches='tight')
 plt.close(fig)
 with Image.open(path) as im:assert min(im.info['dpi'])>=320;im.verify()
def band(ax,g,x,y,co):
 ax.fill_between(g[x].to_numpy(float),g[y+'Lo'].to_numpy(float),g[y+'Hi'].to_numpy(float),color=co,alpha=.095)
def package(p,paths):
 with zipfile.ZipFile(p,'w',zipfile.ZIP_DEFLATED) as z:
  for file in paths:
   if file.is_file() and file.suffix!='.zip':z.write(file,file.relative_to(O))
 with zipfile.ZipFile(p) as z:assert z.namelist() and not z.testzip()
def render(l,small=False):
 root=F[5]/f'L{l}';root.mkdir(exist_ok=True)
 s=pd.read_csv(F[10]/f'summary{l}.csv');s['u']=(s.q*10000).round().astype(int)
 xs={u:pd.read_csv(F[10]/f'curves{l}_{u}.csv.gz') for u in main}
 def panels(dest,sites,y,us,tag):
  single=len(sites)==1
  fig,axes=plt.subplots(1 if single else 2,1 if single else 3,figsize=(8.6,6) if single else (14,8.6),squeeze=False)
  for ax,name in zip(axes.flat,sites):
   for u in us:
    g=xs[u];g=g[(g.site==name)&(g.r>0)]
    if g.empty:continue
    ax.plot(g.r,g[y],**style(u));band(ax,g,'r',y,colors[u])
   ax.set(title=label(name),xlabel='距離 r（対数）',ylabel={'D':'有効次元 D(r)','A':'平均頂点数 A(r)','V':'累積頂点数 V(r)'}[y]+'（線形）',xscale='log',ylim=(0,None))
  savefig(fig,dest/f'{tag}_{y}_{len(us)}_{sites[0]}_{len(sites)}.png',f'L={l}　距離構造の比較　帯は95%信頼区間　各パネルの軸範囲は個別設定',us)
 for us in [main,reps]:
  panels(root,focus,'D',us,'P')
  if not small:
   for name in focus:panels(root,[name],'D',us,'P')
 if not small:
  for y in ['A','V']:panels(root,focus,y,main,'P')
  for y in ['A','V','D']:panels(F[7]/f'L{l}',rel,y,main,'ratio')
 def byq(names,log,path):
  fig,axes=plt.subplots(2,3,figsize=(14,8))
  for ax,name in zip(axes.flat,names):
   g=s[s.site==name].sort_values('q')
   for r in g.itertuples():
    if not np.isfinite(r.ell):continue
    ax.vlines(r.q,r.ellLo,r.ellHi,color=colors[r.u],lw=2);ax.scatter(r.q,r.ell,color=colors[r.u],s=28)
   ax.set(xscale='symlog',xlabel='張り替え率 q（0.10まで線形、以降対数）',title=label(name),ylabel='平均最短経路長（'+('対数' if log else '線形')+'）')
   ax.set_xscale('symlog',linthresh=.1);ax.set_xticks([0,.025,.05,.075,.1,1],['0','.025','.05','.075','.10','1'])
   if log:ax.set_yscale('log')
  savefig(fig,path,f'L={l}　平均最短経路長と95%信頼区間　各パネルの軸範囲は個別設定')
 for log in [False,True]:
  suffix='log' if log else 'linear'
  byq(focus,log,root/f'ell_C_{suffix}.png')
  byq(rel,log,F[7]/f'L{l}/ell_{suffix}.png')
  for zoom in [True,False]:
   fig,ax=plt.subplots(figsize=(9,5.6))
   for name in focus[1:]:
    g=s[(s.site==name)&(s.q<=(.10 if zoom else 1))].sort_values('q')
    line,=ax.plot(g.q,g.ell,'o-',label=label(name),ms=4)
    band(ax,g,'q','ell',line.get_color())
   ax.legend(loc='center left',bbox_to_anchor=(1,0.5),frameon=False)
   ax.set(xlabel='張り替え率 q（線形）',ylabel='平均最短経路長（'+('対数' if log else '線形')+'）')
   if log:ax.set_yscale('log')
   savefig(fig,root/f'ell_B_{suffix}_{int(zoom)}.png',f'L={l}　指定P別の平均最短経路長　帯は95%信頼区間')
 labels={'ell':'平均最短経路長','P':'最大連結成分率','Dmax':'有効次元の最大値','Rshort':'経路短縮率','shortRate':'短絡辺残存率','density':'最大成分内の短絡辺比率'}
 for typ in ['P','p']:
  for y in (['ell','Dmax','Rshort','shortRate'] if typ=='P' else labels):
   for log in ([False,True] if y=='ell' else [False]):
    fig,ax=plt.subplots(figsize=(10,6.6))
    for u in main:
     g=s[(s.u==u)&s.site.str.startswith(typ)].copy()
     g['x']=g.site.str[1:].astype(int)/(100 if typ=='P' else 1000)
     g=g.sort_values('x')
     if y=='Rshort':g=g[g[y].notna()]
     ax.plot(g.x,g[y],marker='.',**style(u));band(ax,g,'x',y,colors[u])
     if typ=='P':
      a=s[(s.u==u)&(s.site=='init')].iloc[0]
      if np.isfinite(a[y]):ax.scatter(a.P,a[y],marker='D',color=colors[u],s=27)
    if log:ax.set_yscale('log')
    if typ=='P':ax.set_xlim(1.008,.492)
    else:ax.axvline(ref[str(l)]['p0'],color='k',ls=(0,(3,1)),lw=1.2)
    ax.set_xlabel('指定した最大連結成分率 P（線形）' if typ=='P' else '辺削除率 p（線形）')
    ax.set_ylabel(labels[y]+('（対数）' if log else '（線形）'))
    dest=root if typ=='P' else F[6]/f'L{l}'
    savefig(fig,dest/f'{y}_A_{int(log)}.png',f'L={l}　{labels[y]}　帯は95%信頼区間　'+('◆ は初期の実測P' if typ=='P' else '縦破線は正方格子の平均崩壊位置'),main)
 tab=root/'tables';tab.mkdir(exist_ok=True)
 for detail in [False,True]:
  cells=[]
  for u in main:
   row=[f'{u/10000:.2f}']
   for site in focus:
    a=s[(s.u==u)&(s.site==site)].iloc[0]
    row.append(('—' if not a.n else f'{a.ell:.3f}'+(f' ± {a.ellSE:.3f}\n[{a.ellLo:.3f}, {a.ellHi:.3f}]  n={a.n}' if detail else '')))
   cells.append(row)
  cols=['q']+list(map(label,focus));name='detail' if detail else 'mean'
  pd.DataFrame(cells,columns=cols).to_csv(tab/f'{name}.csv',index=False,encoding='utf-8-sig')
  fig,ax=plt.subplots(figsize=(18,8) if detail else (11,5.8));ax.axis('off')
  table=ax.table(cellText=cells,colLabels=cols,cellLoc='center',bbox=[0,0,1,1],colWidths=[.065]+[.155]*6)
  table.auto_set_font_size(False);table.set_fontsize(9 if detail else 11)
  for (i,j),cell in table.get_celld().items():
   cell.set_edgecolor('#dae2ea');cell.set_facecolor('#163758' if not i else '#edf5fa' if i%2 else 'white')
   if not i:cell.get_text().set_color('white')
  savefig(fig,tab/f'{name}.png',f'L={l}　平均最短経路長'+(' ± 標準誤差　[95%信頼区間]　n は利用履歴数' if detail else ''))
 s[s.site.isin(focus)][['q','site','ell','ellSD','ellSE','ellLo','ellHi','n','graphs','units']].to_csv(tab/'numeric.csv',index=False)
 s[['L','q','site','n','short','far','withEll','withoutEll','V0','retained','Rshort','RshortLo','RshortHi']].to_csv(F[9]/f'V0_{l}.csv',index=False)
 if l==512:
  for p in root.rglob('*'):
   if not p.is_file():continue
   folder='平均最短経路長一覧表' if p.parent==tab else '有効次元' if p.name.startswith('P_D_') else '平均最短経路長' if p.name.startswith('ell_') else None
   if folder:
    d=F[4]/folder;d.mkdir(exist_ok=True);shutil.copyfile(p,d/p.name)
  d=F[4]/'Slack送信用文面';d.mkdir(exist_ok=True)
  txt='L=512の辺単位SPPで、各qにつき100履歴を用いて距離構造を比較しました。指定Pをまたぐ前後のうち、近い実測状態を採用しました。P=0.50での平均最短経路長は次の通りです。\n'
  for a in s[s.site=='P50'].itertuples():txt+=f'q={a.q:.2f}　{a.ell:.2f}［95%信頼区間 {a.ellLo:.2f}～{a.ellHi:.2f}］、最大低下後 {a.after:.0%}\n'
  (d/'message.txt').write_text(txt+'有限サイズでの予備結果です。',encoding='utf8')
  # Pack only after all extra tables and plots are complete.
  # package(O/'Professor_L512.zip',[p for p in F[4].rglob('*') if p.suffix=='.csv' or p.name in ['P_D_10_init_6.png','P_D_6_init_6.png','ell_A_0.png','ell_B_linear_1.png','ell_C_linear.png','mean.png','detail.png']])
if __name__=='__main__':render(int(sys.argv[1]))
