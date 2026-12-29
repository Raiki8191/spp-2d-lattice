# Pure numerical smoke tests. No network, trajectory, or experimental input.
import tempfile
import train,validate,figures,core
from core import *
def test():
 root=Path(tempfile.mkdtemp(prefix='edge32_math_'))
 for mod in [train,validate,figures,core]:
    mod.O=root;mod.A=root;mod.B=200;mod.K=200;mod.Q=[.05]
 print(root,flush=True)
 a=[];r=np.random.default_rng(712)
 for l in L+[1024]:
    n=1000 if l!=1024 else 200
    x=pd.DataFrame(dict(q=.05,L=l,graph=np.arange(n)//10,run=[f'{l}_{i:04}' for i in range(n)]))
    for k,s in [('Pm',-.04),('Sm',.7),('J',-.12)]:
        x[k]=r.uniform(.15,.8,n)*(l*l)**s
        for t in ['inv_','rnd_']:x[t+k]=x[k]*r.uniform(.95,1.05,n)
    for col in ('graph_seed','pair_seed','path_seed','k','Pp','Sp'):x[col]=0
    a.append(x)
 d=pd.concat(a,ignore_index=True);save('fits.csv',[dict(q=.05,var=v,Lmin=128,original=e,oldLow=e-.01,oldHigh=e+.01) for v,e in zip(V,[.04,.7])])
 before=d[d.L<=512].copy()
 train.train(before);figures.plots(before,.05,preview=True)
 locked=sha(root/'FROZEN.json');pic=root/'main/q005/q005_C_OLS_fit.png';stamp=pic.stat().st_mtime_ns
 train.train(before)
 assert locked==sha(root/'FROZEN.json')
 corrupt=d.copy();corrupt.loc[0,'Pm']*=.997
 try:validate.validation(corrupt)
 except AssertionError:pass
 else:raise AssertionError('input drift was not detected')
 validate.validation(d);figures.plots(d,.05)
 assert pic.stat().st_mtime_ns==stamp and locked==sha(root/'FROZEN.json')
 print('OK',flush=True)
if __name__=='__main__':test()
