"""Freeze workload estimates at the 376-archive pause. No simulation."""
from subset import *
import pandas as pd,numpy as np
s=pd.read_csv(D/'saved.csv');g=pd.read_csv(D/'graphs.csv')
assert len(s)==376 and s.graph_id.is_unique and g.initial.sum()==len(s)
# Include the failed interval up to failed status and idle slots during stop.
wall=44*60+9+6*60+11
factor=wall*6/s[['init','zip_s','elapsed']].sum().sum()
out=[]
for (q,l),t in g.groupby(['q','L']):
 v=s[(s.q==q)&(s.L==l)]
 n=int(t.remaining.sum());new=100-t.initial.sum()
 job=(v.elapsed.mean()+v.zip_s.mean())*factor
 init=v.init.mean()*factor
 out.append(dict(q=q,L=l,target=t.target.sum(),saved=len(v),reuse=t.reuse.sum(),extra=t.extra.sum(),remaining=n,new_graphs=new,mean=v.elapsed.mean(),median=v.elapsed.median(),p90=v.elapsed.quantile(.9),init_mean=v.init.mean(),zip_mean=v.zip_s.mean(),job_sec=job,init_sec=init,hours6=(job*n+init*new)/21600,old_hours6=(job*(1000-len(v))+init*new)/21600,p90_hours6=((v.elapsed.quantile(.9)+v.zip_s.mean())*n+new*v.init.mean())*factor/21600,added_GiB=(v.zip_bytes.mean()*n+v.initial_bytes.mean()*new)/2**30,saved_GiB=(v.zip_bytes.sum()+v.initial_bytes.sum())/2**30))
a0=pd.DataFrame(out);a0.to_csv(D/'cost.csv',index=False)
print('active seconds, throughput/h, scale',wall,len(s)*3600/wall,factor)
print(a0[['q','L','target','saved','remaining','mean','median','p90','hours6','added_GiB']].round(5).to_string(index=False))
print(a0[['hours6','old_hours6','p90_hours6','added_GiB','saved_GiB']].sum())
# L=1024 has only one repeat per graph. Use L=512 as a separate proxy.
src=next(Path('output/dec17-request/production').glob('analysis-c051*/runs.csv'))
keys=['P_before','S_before','r_before','ell_before_64','V0_fraction']
a1=pd.read_csv(src,usecols=['q','graph_id']+keys)
res=[]
for r in a0[a0.L==1024].itertuples():
 v=a1[a1.q==r.q];u=v.groupby('graph_id')
 assert len(v)==10000 and (u.size()==500).all()
 for k in keys:
  w=u[k].var().mean();b=max(0,u[k].mean().var()-w/500)
  m=r.target//100
  res.append(dict(q=r.q,metric=k,reps=m,within=w,between=b,se10=np.sqrt((b+w/10)/100),se_new=np.sqrt((b+w/m)/100),ratio=np.sqrt((b+w/m)/(b+w/10)),upper=np.sqrt(10/m)))
z=pd.DataFrame(res);z.to_csv(D/'precision_proxy.csv',index=False)
print(z.pivot(index='q',columns='metric',values='ratio').round(3))
