"""N-based edge-event analysis. Never import production data from another campaign."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
os.environ['MKL_NUM_THREADS']='1'
import sys,zipfile,io,csv,gzip,itertools
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.stats import ks_2samp
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from run import Q,L,plan,validate
plt.rcParams.update({'font.family':'Yu Gothic','pdf.fonttype':42,'font.size':9,'axes.spines.right':False,'axes.spines.top':False})
src,out=map(Path,sys.argv[1:3])
test=len(sys.argv)>3
out.mkdir()
qs=[0,.05,.06,.1,1.] if test else Q
B=10000
rng=np.random.default_rng(251225)
def save(fig,name):
 fig.tight_layout()
 for ext in ['png','pdf']:fig.savefig(out/(name+'.'+ext),dpi=150)
 plt.close(fig)
def table(rows,name):
 d=pd.DataFrame(rows);d.to_csv(out/(name+'.csv'),index=False);return d
def fit(x,y):
 dx=x-x.mean()
 a=dx@(y-y.mean())/(dx@dx)
 res=y-y.mean()-a*dx
 return a,res,res@res
def measure(r,l,q,local):
 raw=r.pop('shell_cumulative')
 z=np.fromstring(raw.replace(':',' '),sep=' ',dtype=np.int64).reshape(-1,2)
 h=z[:,0];m=z[:,1]/int(r['sources'])
 assert np.array_equal(h.cumsum(),z[:,1]) and m[0]==1 and m[-1]==int(r['G'])
 initial=int(r['k'])==0
 if initial and q==0:
    d=np.minimum(np.arange(l),l-np.arange(l))
    assert np.array_equal(h,np.bincount(np.add.outer(d,d).ravel())*int(r['sources']))
 result=dict(L=l,q=q,state='A' if initial else 'B',occupancy=m[-1]/l**2,**r)
 end=np.searchsorted(m,.25*m[-1],side='right')-1
 # Log-spaced radii for diagnostics, retaining all shell counts in each ZIP.
 idx=np.unique(np.geomspace(1,len(m)-1,60).round().astype(int)) if len(m)>2 else np.array([],int)
 slope=np.gradient(np.log(m[idx]),np.log(idx)) if len(idx)>1 else []
 for i,v in zip(idx,slope):local.write(f"{r['run']},{r['sources']},{i},{m[i]:.6g},{v:.6g}\n")
 result.update(lo=4,hi=end,df=np.nan)
 if end<16:return result
 idx=np.unique(np.geomspace(4,end,30).round().astype(int))
 x=np.log(idx);y=np.log(m[idx])
 a,res,ss=fit(x,y);b,_,ess=fit(idx,y)
 r2=1-ss/np.sum((y-y.mean())**2)
 se=np.sqrt(ss/(len(x)-2)/np.sum((x-x.mean())**2))
 mid=len(x)//2
 drift=abs(fit(x[:mid],y[:mid])[0]-fit(x[mid:],y[mid:])[0])
 result.update(power=a,exp_rate=b,power_rss=ss,exp_rss=ess,r2=r2,slope_se=se,drift=drift,
               residuals=' '.join(f'{i}:{v:.5g}' for i,v in zip(idx,res)))
 if a>0 and ss<ess and r2>=.985 and drift<.25*a:result['df']=a
 if initial and q==0 and l==256:assert 1.90<result['df']<2.01
 return result
def load():
 rows=[];mass=[];curves={}
 with gzip.open(out/'local.csv.gz','wt') as local,gzip.open(out/'curves.csv.gz','wt') as curve:
    local.write('run,sources,radius,mass,local_df\n')
    curve.write('L,q,ensemble,x,P,S,r,count\n')
    for q in qs:
     for l in L:
        name=f'E{l}q{round(q*10000):05}_'
        total=np.zeros(4097*5+513*3);n=0
        for p in sorted(src.glob(name+'*.zip')):
            with zipfile.ZipFile(p) as z:
                data=list(csv.DictReader(z.read('stats.csv').decode().splitlines()))
                for r in data:rows.append(dict(L=l,q=q,graph=r['run'].rsplit('_',1)[0] if q else name+'000',**r))
                n+=len(data)
                for r in csv.DictReader(z.read('mass.csv').decode().splitlines()):mass.append(measure(r,l,q,local))
                total+=np.frombuffer(z.read('curves'),'>f8')
        assert n==(2 if test else 1000)
        p,s,ep,es,c=total[:4097*5].reshape(5,-1)
        t=np.floor(2**(np.arange(513)/12)+.5)
        rt,pt,st=total[4097*5:].reshape(3,-1)/n
        x=np.arange(4097)/4096
        for key,xx,pp,ss,rr,cc in [('fixed',np.floor(x*2*l*l)/(2*l*l),p/n,s/n,x*0+n*0+np.floor(x*2*l*l)/(2*l*l),x*0+n),
           ('event',np.floor((x-.5)*2*l*l)/(2*l*l),ep/np.maximum(c,1),es/np.maximum(c,1),x*np.nan,c),
           ('time',t,pt,st,rt,t*0+n)]:
            keep=(cc>0)&np.r_[True,np.diff(xx)>0]
            curves[q,l,key]=tuple(a[keep] for a in (xx,pp,ss,rr))
            for values in zip(xx[keep],pp[keep],ss[keep],rr[keep],cc[keep]):
                curve.write(f'{l},{q},{key},'+','.join(f'{v:.10g}' for v in values)+'\n')
 d=pd.DataFrame(rows);m=pd.DataFrame(mass)
 for a in (d,m):
    for k in a.columns:
        if k not in ['run','state','graph','residuals']:a[k]=pd.to_numeric(a[k])
 assert d.run.is_unique
 d.to_csv(out/'trials.csv.gz',index=False);m.to_csv(out/'mass.csv.gz',index=False)
 return d,m,curves
metrics=['Pm','Pp','Sm','Sp','J','tc','t_end','rm','rp','J_request']
sign=np.array([-1,-1,1,1,-1,1,1,1,1,-1,-1])
keys=metrics+['width']
def samples(d,q):
 # Identical group sizes. Pool raw first and second moments before computing width.
 a=d[metrics].to_numpy(float)
 a=np.column_stack([a,a[:,8]**2])
 g=a.reshape(-1,1 if q==0 else (2 if test else 10),a.shape[1]).mean(1)
 y=np.empty((B+1,g.shape[1]));y[0]=g.mean(0)
 for i in range(1,B+1,200):
    sel=rng.integers(len(g),size=(200,len(g)))
    y[i:i+200]=g[sel].mean(1)
 y[:,-1]=np.sqrt(np.maximum(0,(y[:,-1]-y[:,8]**2)*len(d)/(len(d)-1)))
 return y
def scales(d):
 fits=[];means=[];pred={}
 for q in qs:
    y=np.stack([samples(d[(d.q==q)&(d.L==l)],q) for l in L],axis=1)
    for l,v in zip(L,y[0]):means.append(dict(q=q,L=l,N=l*l,**dict(zip(keys,v))))
    for lo,hi in [(0,4),(1,4),(0,2),(1,3),(2,4)]:
        x=np.log(np.square(L[lo:hi]));x-=x.mean()
        a=y[:,lo:hi]
        with np.errstate(divide='ignore',invalid='ignore'):
            slope=np.einsum('ijk,j->ik',np.log(a),x)/(x@x)*sign
        pred[q,lo,hi]=slope[0]
        for k,v in list(zip(keys,slope.T))+[('hyper_m',2*slope[:,0]+slope[:,2]),('hyper_p',2*slope[:,1]+slope[:,3])]:
            if k in ('rm','rp'):continue
            ok=np.isfinite(v[1:])
            if ok.sum()<.95*B or not np.isfinite(v[0]):continue
            low,high=np.quantile(v[1:][ok],[.025,.975])
            if not test and not low<=v[0]<=high:
                raise ValueError((q,lo,hi,k,v[0],low,high))
            fits.append(dict(q=q,Lmin=L[lo],Lmax=L[hi-1],sizes=hi-lo,metric=k,estimate=v[0],low=low,high=high,valid=ok.sum()))
    # Equal N ratios permit a shift diagnostic without fitting an unknown limit.
    for k in ['rm','rp']:
        diff=np.diff(y[:,:,keys.index(k)],axis=1)
        for i in [0,1]:
            v=diff[:,i+1];u=diff[:,i]
            ok=(u*v>0)&(abs(v)<abs(u))
            if ok[0] and ok[1:].mean()>.975:
                a=-np.log(v[ok]/u[ok])/np.log(4)
                low,high=np.quantile(a[1:],[.025,.975])
                if not test and not low<=a[0]<=high:raise ValueError((q,k,a[0],low,high))
                fits.append(dict(q=q,Lmin=L[i],Lmax=L[i+2],sizes=3,metric='shift_'+k,estimate=a[0],low=low,high=high,valid=len(a)-1))
 return table(fits,'exponents'),table(means,'means'),pred

def figures(d,m,curves,fits,means,pred):
 distances=[]
 labels=['直前の P','直後の P','直前の S','直後の S','最大低下','臨界要求数','消滅要求数','直前の r','直後の r','要求単位の最大低下','直後の r の標準偏差']
 ns=np.square(L)
 for q in qs:
    y=means[means.q==q]
    ex=pred[q,0,4]
    if test and q!=0:continue
    fig,axes=plt.subplots(3,4,figsize=(14,9))
    fig.suptitle(f'辺単位の有限サイズ依存性　q = {q:g}')
    for i,ax in enumerate(axes.flat):
        if i==11:ax.axis('off');continue
        a=y[keys[i]].values
        ax.loglog(ns,a,'o-',color='#116b81')
        if i not in (7,8) and np.isfinite(ex[i]) and min(a)>0:
            v=ns.astype(float)**(sign[i]*ex[i])
            ax.plot(ns,v*np.exp(np.log(a/v).mean()),'--',color='#d06538')
        ax.set_xticks(ns,ns);ax.minorticks_off();ax.set_xlabel('頂点数 N');ax.set_title(labels[i])
    save(fig,f'fss_{q:g}')
    fig,axes=plt.subplots(5,2,figsize=(10,14))
    fig.suptitle(f'確率密度　q = {q:g}　左は元の値、右はサイズ補正後')
    for row,i in enumerate([0,2,1,3,8]):
        vals=[d.loc[(d.q==q)&(d.L==l),keys[i]].values for l in L]
        for j,ax in enumerate(axes[row]):
            data=vals
            if j:
                data=[v*n**(-sign[i]*ex[i]) if i!=8 else (v-v.mean())*n**(ex[-1] if np.isfinite(ex[-1]) else 0) for v,n in zip(vals,ns)]
            bins=np.histogram_bin_edges(np.concatenate(data),bins=32)
            for v,l in zip(data,L):ax.hist(v,bins=bins,density=True,histtype='step',label=f'L = {l}')
            ax.set_xlabel(labels[i]+('（平均を引いて幅を補正）' if i==8 and j else ''));ax.set_ylabel('確率密度')
            if row==0:ax.legend()
            for a,b in itertools.combinations(range(4),2):
                distances.append(dict(q=q,metric=keys[i],scaled=j,L1=L[a],L2=L[b],KS=ks_2samp(data[a],data[b],method='asymp').statistic))
    save(fig,f'density_{q:g}')
    fig,axes=plt.subplots(3,3,figsize=(13,10));fig.suptitle(f'要求完了時の時間変化と辺単位の平均曲線　q = {q:g}')
    for l,n in zip(L,ns):
        t,p,s,r=curves[q,l,'time']
        for j,(v,label) in enumerate([(r,'削除率 r'),(p,'最大成分比 P')]):
            for a in [0,1]:
                ax=axes[j,a];ax.semilogx(t/n**(a*ex[5]),v,label=f'L = {l}');ax.set_ylabel(label);ax.set_xlabel('要求数 t' if not a else r'$t N^{-\theta}$')
        for a,key in enumerate(['fixed','event']):
            x,p,s,_=curves[q,l,key]
            for j,(v,label) in enumerate([(p,'最大成分比 P'),(s,'平均クラスターサイズ S')]):
                ax=axes[2,j] if not a else axes[j,2]
                ax.plot(x,v);ax.set_ylabel(label);ax.set_xlabel('削除率 r' if not a else '各試行の最大低下直後からの差')
    axes[0,0].legend()
    ax=axes[2,2];ax.loglog(ns,y.tc,'o-',label='臨界');ax.loglog(ns,y.t_end,'s-',label='消滅');ax.legend();ax.set_xticks(ns,ns);ax.set_xlabel('頂点数 N');ax.set_ylabel('要求数')
    save(fig,f'time_{q:g}')
    if np.isfinite(ex[-1]):
        fig,axes=plt.subplots(2,2,figsize=(10,7))
        fig.suptitle(f'幅を用いた有限サイズ補正（直後の指数）　q = {q:g}')
        for l,n in zip(L,ns):
            for a,key in enumerate(['fixed','event']):
                x,p,s,_=curves[q,l,key]
                if not a:x=x-y.loc[y.L==l,'rp'].iloc[0]
                for j,v in enumerate([p*n**ex[1],s*n**(-ex[3])]):
                    ax=axes[j,a];ax.plot(x*n**ex[-1],v,label=f'L = {l}')
                    ax.set_xlabel(('共通の平均位置' if not a else '各試行の位置')+'からの差 × N の幅指数乗')
                    ax.set_ylabel('補正後の '+('P' if not j else 'S'))
                    span=5*np.mean(y.width.values*ns**ex[-1])
                    ax.set_xlim(-span,span)
        axes[0,0].legend()
        save(fig,f'curves_{q:g}')
 ks=table(distances,'collapse')
 m['group']=np.where(m.state=='A',m.run,m.run.str.rsplit('_',n=1).str[0])
 m['level']=np.where(m.sources>=np.minimum(m.G,64),'主','感度')
 cols=['occupancy','ell','shortcuts','inside','df']
 g=m.groupby(['q','L','state','level','group'])[cols].mean().reset_index()
 g.to_csv(out/'graph_structure.csv',index=False)
 s=m.groupby(['q','L','state','level']).agg(**{c:(c,'mean') for c in cols},valid=('df','count'),total=('G','size')).reset_index()
 s.to_csv(out/'structure.csv',index=False)
 d.groupby(['q','L','graph'])[metrics].mean().to_csv(out/'graph_stats.csv')
 d.groupby(['q','L'])[['rm','rp']].agg(['mean','std']).to_csv(out/'thresholds.csv')
 d[d.reverse_J.notna()].to_csv(out/'order.csv',index=False)
 b=fits[(fits.sizes==4)&(fits.metric=='Pm')].set_index('q')
 h=fits[(fits.sizes==4)&(fits.metric=='Sm')].set_index('q')
 a=s[s.level=='主'].pivot(index=['q','L'],columns='state',values=cols)
 a.columns=['_'.join(v) for v in a.columns];a=a.reset_index()
 a['beta']=a.q.map(b.estimate);a['gamma']=a.q.map(h.estimate)
 a['change']=a.df_B-a.df_A
 a.to_csv(out/'relations.csv',index=False)
 for focus in [False,True]:
    fig,axes=plt.subplots(3,3,figsize=(13,10))
    fig.suptitle('グラフ距離と N 基準の指数比　'+('重点域' if focus else '全条件'))
    for ax,v,label in zip(axes[0],[b,h],['直前の β / ν̄','直前の γ / ν̄']):
        ax.plot(v.index,v.estimate,'o-');ax.fill_between(v.index,v.low,v.high,alpha=.2)
        ax.set_xlabel('張替え確率 q');ax.set_ylabel(label)
        if focus:ax.set_xlim(.039,.071)
    for ax,(x,y,xl,yl) in zip(list(axes.flat)[2:],[
        ('q','df_A','張替え確率 q','初期の次元'),('q','df_B','張替え確率 q','直前の次元'),('q','change','張替え確率 q','次元の平均差'),
        ('df_B','beta','直前の次元','直前の β / ν̄'),('ell_B','beta','直前の平均距離','直前の β / ν̄'),
        ('shortcuts_B','df_B','直前の残存短絡辺数','直前の次元'),('q','ell_B','張替え確率 q','直前の平均距離')]):
        for l,r in a.groupby('L'):
            if focus:r=r[r.q.between(.04,.07)]
            ax.plot(r[x],r[y],'o-' if x=='q' else 'o',ms=4,label=f'L = {l}')
        ax.set_xlabel(xl);ax.set_ylabel(yl)
    axes[0,2].legend()
    save(fig,'focus' if focus else 'structure')
 report=['# 辺単位の最大低下と距離構造','',f'試行数 {len(d):,}。各 q の N 基準4サイズ回帰。95%区間は初期グラフ（純格子は試行）を再抽出した標本変動のみ。サイズ選択・モデル依存性は含まない。','',
 '|q|直前 β/ν̄（95%区間）|直前 γ/ν̄|最大低下 α|臨界 θ|消滅指数|直前の次元採用数 L=256|','|---|---|---|---|---|---|---|']
 for q in qs:
    v=pred[q,0,4];r=s[(s.q==q)&(s.L==256)&(s.level=='主')&(s.state=='B')].iloc[0]
    report.append(f'|{q:g}|{v[0]:.4f}（{b.loc[q,"low"]:.4f}～{b.loc[q,"high"]:.4f}）|{v[2]:.4f}|{v[4]:.4f}|{v[5]:.4f}|{v[6]:.4f}|{r.valid}/{r.total}|')
 report+=['','## 重点域の診断','','|q|直前 β/ν̄（3サイズ）|直前の超スケーリング和|直後の和|直前平均距離 L=256|直前 P の平均 KS（補正前→後）|','|---|---|---|---|---|---|']
 for q in qs:
    if not .04<=q<=.07 or test:continue
    e=pred[q,0,4]
    dist=ks[(ks.q==q)&(ks.metric=='Pm')].groupby('scaled').KS.mean()
    ell=a[(a.q==q)&(a.L==256)].ell_B.iloc[0]
    report.append(f'|{q:g}|{pred[q,1,4][0]:.4f}|{2*e[0]+e[2]:.4f}|{2*e[1]+e[3]:.4f}|{ell:.2f}|{dist[0]:.3f} → {dist[1]:.3f}|')
 report+=['','## 読み方','exponents.csv の sizes=3 と隣接2サイズを併読する。hyper_m と hyper_p は前後別に 1 と比較する。有限サイズの最大低下の傾きだけで正の極限とゼロ極限は区別できない。単一の境界や普遍性は確定しない。','',
 'collapse.csv の KS は小さいほど分布が近い。同じ標本で指数を推定した記述的比較である。時間図の横軸補正は臨界時刻の指数で、消滅時刻の指数は別に推定した。','',
 'グラフ距離の次元は採用範囲の有効傾き。欠測はゼロではない。条件平均の差は採用対象の違いにも依存する。ユークリッド次元との同一視や因果解釈はしない。設計と再現手順は scripts/edge25/README.md を参照。']
 (out/'REPORT_JA.md').write_text('\n'.join(report),encoding='utf8')
d,m,curves=load()
fits,means,pred=scales(d)
figures(d,m,curves,fits,means,pred)
print('analysis complete',out)

