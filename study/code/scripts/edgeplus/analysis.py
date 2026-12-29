import os
os.environ['OPENBLAS_NUM_THREADS']='1'
os.environ['MKL_NUM_THREADS']='1'
from launch import *
from distance import process,summary
from scaling import estimate,metrics
import numpy as np,pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
plt.rcParams.update({'font.family':'Yu Gothic','pdf.fonttype':42,'font.size':9})
a=old.base/'analysis-1bdd5492'
out=Path(sys.argv[1]);out.mkdir()
test=len(sys.argv)>2
def save(fig,name):
 fig.tight_layout()
 for ext in ['png','pdf']:fig.savefig(out/(name+'.'+ext),dpi=150)
 plt.close(fig)
def read(folder,js):
 rows=[]
 for j in js:
    with zipfile.ZipFile(folder/(j[0]+'.zip')) as z:
        for r in csv.DictReader(z.read('stats.csv').decode().splitlines()):
            rows.append(dict(q=j[2],L=j[1],graph=j[0] if j[2] else f'grid{j[1]}',**r))
 y=pd.DataFrame(rows).replace('',np.nan)
 for k in y.columns:
    if k not in ['run','graph']:y[k]=pd.to_numeric(y[k])
 return y
def figures(means,f,s,profiles):
 fig,axes=plt.subplots(2,3,figsize=(14,8))
 for ax,k,title in zip(axes.flat,['Pm','Sm','J','alpha_minus_beta','hyper_m','hyper_p'],
    ['直前の β / ν̄','直前の γ / ν̄','最大低下の α','α と直前の β / ν̄ の差','直前の超スケーリング和','直後の超スケーリング和']):
    for l,h in [(32,256),(32,512),(64,512),(128,512),(256,512)]:
        v=f[(f.Lmin==l)&(f.Lmax==h)&(f.metric==k)&f.q.between(.04,.1)]
        if len(v):
            ax.plot(v.q,v.estimate,'o-',ms=3,label=f'L = {l}–{h}')
            ax.fill_between(v.q,v.low,v.high,alpha=.09)
    ax.axhline(1 if k in ('Sm','hyper_m','hyper_p') else 0,color='0.5',ls=':')
    ax.set(xlabel='張替え確率 q',ylabel=title)
 axes[0,0].legend();save(fig,'focus')
 fig,axes=plt.subplots(2,2,figsize=(11,7))
 for ax,k,ylabel in zip(axes.flat,['df','failure','ell','paired_delta'],['直前の有効次元','推定失敗率','直前の平均距離','64始点と32始点の次元差']):
    for l,v in s[(s.state=='B')&s.q.between(.04,.1)].groupby('L'):
        ax.plot(v.q,v[k],'o-',ms=3,label=f'L = {l}')
    ax.set(xlabel='張替え確率 q',ylabel=ylabel)
 axes[0,0].legend();save(fig,'structure')
 fig,axes=plt.subplots(2,2,figsize=(11,8))
 for i,state in enumerate(['A','B']):
    sub=profiles[(profiles.state==state)&(profiles.b==64)&(profiles.radius>0)&(profiles.L==profiles.L.max())]
    for q,v in sub[sub.q.isin([0,.05,.0525,.07,.08,.09,.1,1.])].groupby('q'):
        axes[i,0].loglog(v.radius,v.M,label=f'q = {q:g}')
        axes[i,1].semilogx(v.radius,v.local)
    for j,k in enumerate(['累積質量','局所有効次元']):
        axes[i,j].set(xlabel='グラフ距離',ylabel=('初期' if i==0 else '直前')+'の'+k)
 axes[0,0].legend(ncol=2)
 fig.suptitle(f'平均質量曲線とその対数勾配　L = {profiles.L.max()}')
 save(fig,'mass')
 for q,v in means.groupby('q'):
    if test and q!=0:continue
    fig,axes=plt.subplots(2,3,figsize=(11,7))
    fig.suptitle(f'辺単位のサイズ依存性　q = {q:g}')
    for ax,k,label in zip(axes.flat,['Pm','Pp','Sm','Sp','J','tc'],['直前 P','直後 P','直前 S','直後 S','最大低下','臨界要求数']):
        ax.loglog(v.L,v[k],'o-');ax.set_xticks(v.L,v.L);ax.minorticks_off();ax.set(xlabel='格子の一辺 L',ylabel=label)
    save(fig,f'sizes_{q:g}')
orig=base/'original'
data=pd.read_csv(a/'trials.csv.gz')
data.loc[data.q==0,'graph']='grid'+data.L.astype(str)
dist=pd.read_csv(orig/'distance.csv.gz')
profiles=pd.read_csv(orig/'profiles.csv.gz')
if not test:
 js=jobs()
 new=read(d,js)
 assert len(new)==sum(j[4] for j in js)
 data=pd.concat([data,new],ignore_index=True)
 m=process(d,js,out)
 dist=pd.concat([dist,m],ignore_index=True)
 profiles=pd.concat([profiles,pd.read_csv(out/'profiles.csv.gz')],ignore_index=True)
assert data.run.is_unique and dist[dist.state=='B'].groupby('b').size().eq(len(data)).all()
assert data[metrics].notna().all().all()
assert np.allclose(data.Pm-data.Pp,data.J,rtol=0,atol=1e-13)
assert data.loc[data.q!=0].groupby('graph').graph_seed.nunique().eq(1).all()
data.to_csv(out/'integrated.csv.gz',index=False)
data.groupby(['q','L','graph'])[metrics].mean().to_csv(out/'graph_means.csv')
# Merge by number of networks or independent trials, padding only beyond saturation.
parts=[]
for key,g in profiles.groupby(['L','q','state','b']):
    pieces=[]
    for part in np.split(g[['M','fraction','n']].to_numpy(),np.where(g.radius.values[1:]==0)[0]+1):pieces.append(part)
    h=max(map(len,pieces))
    arr=np.stack([np.pad(x,((0,h-len(x)),(0,0)),mode='edge') for x in pieces])
    n=arr[:,0,2];v=np.average(arr[:,:,:2],axis=0,weights=n)
    parts.append(pd.DataFrame(dict(L=key[0],q=key[1],state=key[2],b=key[3],n=sum(n),radius=np.arange(h),M=v[:,0],fraction=v[:,1],local=np.r_[np.nan,np.gradient(np.log(v[1:,0]),np.log(np.arange(1,h)))])))
profiles=pd.concat(parts,ignore_index=True)
profiles.to_csv(out/'integrated_profiles.csv.gz',index=False)
s=summary(dist,out)
contrasts=[]
rng=np.random.default_rng(8082026)
for l,g in dist[(dist.b==64)&(dist.state=='B')&dist.q.isin([.07,.08,.09,.1])].groupby('L'):
    for k in ['df','df15','df35','df6']:
        draws={}
        for q,sub in g.groupby('q'):
            pair=sub.groupby(sub.run.str.rsplit('_',n=1).str[0])[k].agg(['sum','count']).to_numpy()
            if pair[:,1].sum()==0:continue
            sample=pair[rng.integers(len(pair),size=(10000,len(pair)))].sum(1)
            if (sample[:,1]==0).any():continue
            draws[q]=np.r_[pair[:,0].sum()/pair[:,1].sum(),sample[:,0]/sample[:,1]]
        for q in [.07,.09,.1]:
            if q not in draws or .08 not in draws:continue
            delta=draws[.08]-draws[q]
            low,high=np.quantile(delta[1:],[.025,.975])
            if not low<=delta[0]<=high:raise ValueError((l,k,q,delta[0],low,high))
            contrasts.append(dict(L=l,metric=k,reference=q,delta_08_minus_ref=delta[0],low=low,high=high))
pd.DataFrame(contrasts).to_csv(out/'df_contrasts.csv',index=False)
means,f,models=estimate(data,out,251225 if test else 26261225)
if test:
 prior=pd.read_csv(a/'exponents.csv')
 x=prior.merge(f,on=['q','Lmin','Lmax','sizes','metric'])
 assert len(x)>=1045 and np.max(abs(x.estimate_x-x.estimate_y))<1e-10
 assert np.max(abs(x.low_x-x.low_y))<1e-9 and np.max(abs(x.high_x-x.high_y))<1e-9
 print('original fits and intervals',len(x))
figures(means,f,s,profiles)
lines=['# 辺単位 SPP の統合結果',f'総数 {len(data):,} 試行。指数は N 基準。区間はグラフ単位（q=0 は試行単位）10,000回の再抽出による95%区間。','',
'|q|最大 L|直前 β/ν̄（128以上）|直前 γ/ν̄|α|直前の次元|失敗率|','|---|---|---|---|---|---|---|']
for q,v in means.groupby('q'):
 l=v.L.max();z=f[(f.q==q)&(f.Lmin==128)&(f.Lmax==l)].set_index('metric')
 r=s[(s.q==q)&(s.L==l)&(s.state=='B')].iloc[0]
 def fmt(k):
    p=z.loc[k];return f'{p.estimate:.4f} [{p.low:.4f}, {p.high:.4f}]'
 lines.append(f'|{q:g}|{l}|{fmt("Pm")}|{fmt("Sm")}|{fmt("J")}|{r.df:.4f}|{r.failure:.1%}|')
lines+=['','focus は統合標本の同一サイズ範囲を比較する。追加前の推定値は上位の ranges.csv を参照。','',
 '最大低下のモデルは jump_models.csv の境界率、残差、予測誤差を併読する。有限値モデルには狭いサイズ範囲での識別困難があり、指数の区間がゼロを含むことだけで転移次数は決まらない。','',
 'structure.csv の有効次元は採用試行の条件付き平均。採用率や距離、成分サイズの違いを確認し、未推定を0として扱わない。']
(out/'REPORT_JA.md').write_text('\n'.join(lines),encoding='utf8')
print('complete',out)
