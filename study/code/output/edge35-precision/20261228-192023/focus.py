from precision import *
import pandas as pd
e=pd.read_csv('output/edge26-fractal/final-809a89/accuracy.csv.gz')
e[(e.metric=='W')&(e.band==-1)&e.K.isin([64,128,256,512])&e.q.isin([.05,.06,.07])].to_csv(O/'small_BFS.csv',index=False)
print(e[(e.metric=='W')&(e.band==-1)&e.K.isin([64,128,256,512])&e.q.isin([.05,.06,.07])&(e.state=='B')&(e.L==256)][['q','K','RMSE']])
c=pd.read_csv(O/'curves.csv.gz')
c[c.r.isin([1,2,4,8,16,32,64,128,256,512,1024])].to_csv(O/'fixed.csv',index=False)
p=pd.read_csv(O/'peaks.csv')
for suffix in ['','_old']:
 assert ((p['Dmax'+suffix]>=p['low'+suffix]-1e-10)&(p['Dmax'+suffix]<=p['high'+suffix]+1e-10)).all()
 assert ((c['D'+suffix]>=c['lo'+suffix]-1e-9)&(c['D'+suffix]<=c['hi'+suffix]+1e-9)).all()
assert len(p)==84 and not c.duplicated(['q','L','state','r']).any()
result=[]
for u in (5,6,7):
 gate()
 l=1024;g=F/'final-6274f55/trials.csv' if u==7 else T/'measurements.csv.gz'
 ids=sorted({x['block'] for x in rows(g) if key(x)==(u,l) and x['state']=='B' and x.get('cap','64')=='64'})
 d=raw(ids,u,l);n=len(ids)
 a=dense(list(d['B',64].values())).reshape(n,10,-1).mean(1)
 rng=np.random.default_rng(3500000+u*10000+l+123)
 w=rng.multinomial(n,np.full(n,1/n),B)
 b=D(w@a[:,:257]);y=D(a.mean(0))
 for i,j in [(16,64),(32,128),(16,256)]:
  x=y[i:j+1];z=b[:,i:j+1]
  eligible=(w@a[:,:j+1].sum(1))<=(w@a.sum(1))*.1
  span=np.ptp(z,axis=1)
  result.append(dict(q=u/100,left=i,right=j,low=x.min(),high=x.max(),span=np.ptp(x),reach=a[:,:j+1].sum()/a.sum(),p05=np.mean((span<=.05)&eligible),p10=np.mean((span<=.1)&eligible),p15=np.mean((span<=.15)&eligible)))
save('focus_plateau',result)
print(pd.DataFrame(result).round(4).to_string(index=False))
