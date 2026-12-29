from estimate import *
def f(x):
 return .25*(1+1.825*x)/(1+1.991*x+.301*x*x)
def run():
 x=np.geomspace(.01,1000,401)
 a=1.825;b=1.991;c=.301
 inverse=1+a*x/(1+a*x)-(b*x+2*c*x*x)/(1+b*x+c*x*x)
 eps=1e-5
 numerical=1+(np.log(f(x*np.exp(eps)))-np.log(f(x*np.exp(-eps))))/(2*eps)
 assert np.max(abs(inverse-numerical))<1e-8
 z=pd.DataFrame(dict(x=x,f=f(x),ell_phi001=x*f(x)/.001,inv=inverse,D=1/inverse))
 fig,ax=plt.subplots(1,2,figsize=(12,4.6))
 r=pd.read_csv(D/'new_curves.csv.gz').query('model=="NW" and L==1000000 and r>0')
 p=r.iloc[np.unique(np.geomspace(1,len(r),45).astype(int))-1]
 ax[0].plot(p.r,p.DW,'o',ms=4,mfc='white',label='式(24)　実測 r')
 ax[0].plot(r.r,r.theoryD,label='式(25)　半径 r')
 ax[0].plot(z.ell_phi001,z.D,ls=':',label='式(27)　Padé による ℓ')
 ax[0].set(xscale='log',xlim=(1,10000),ylim=(0,8),ylabel='D',xlabel='近傍半径 r または理論平均距離 ℓ',title='1次元　φ=0.001、白丸は L=100万、40生成')
 ax[1].plot(x,z.D,label='式(27)　3次 Padé の微分')
 ax[1].plot(x,np.log(x),ls=':',label='漸近形 log x')
 ax[1].axhline(1,ls='--',color='grey',label='小 x 極限')
 ax[1].set(xscale='log',ylim=(0,8),xlabel='x = φL',ylabel='D 全体',title='理論近似の比較（白四角の実測値とは別）')
 for a in ax:a.legend(fontsize=9);a.grid(alpha=.2)
 save(fig,'NW6_theory',pd.concat([z,r],ignore_index=True))
if __name__=='__main__':run()
