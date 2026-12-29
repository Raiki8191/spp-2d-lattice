from plots import *
z=pd.read_csv(D/'curves64.csv.gz')
for l in [512,1024]:
 v=z[(z.L==l)&z.q.isin([0,.01,.05,.08,.10,1])&(z.r>0)&(z.A>0)&(z.r<=36)]
 fig,axes=plt.subplots(1,2,figsize=(12,4.5))
 for ax,(s,d) in zip(axes,v.groupby('state')):
    for i,(q,h) in enumerate(d.groupby('q')):
        ax.plot(h.r,h.A,color=colors[i],label=f'q={q:g} n={int(h.n.iloc[0])}')
    ax.set(yscale='log',xlabel='距離 r',ylabel='平均殻 A(r)',title=f'{s}　L={l}　短距離の拡大')
    ax.legend(fontsize=8,frameon=False,ncol=2);ax.grid(alpha=.15)
 save(fig,'F4_zoom'+str(l),v)
z=pd.read_csv(D/'fig/F27.csv.gz')
h=z[z.L.notna()]
fig,ax=plt.subplots(1,2,figsize=(12,4.8))
g=h.drop_duplicates('x')
ax[0].errorbar(g.x,g.D,yerr=[g.D-g.lo,g.hi-g.D],fmt='s',mfc='white',label='左右各1段')
for q,v in h.groupby('q'):
 ax[1].errorbar(v.ell,v.D,yerr=[v.D-v.lo,v.hi-v.D],fmt='s',mfc='white',label='q='+('%0.9f'%q).rstrip('0'))
for a,xlabel in zip(ax,['x = L√q','実測平均距離 ℓ']):
 a.set(xscale='log',xlabel=xlabel,ylabel='D 全体（条件付き）',title='A　式(27)の候補　各条件72生成')
 a.legend(frameon=False,fontsize=9,loc='center left');a.grid(alpha=.2)
save(fig,'F27',z)
