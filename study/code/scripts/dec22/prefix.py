from design import *
import pandas as pd
a=pd.read_csv(BASE/'history_index.csv')
bad=[];summary=[]
for l in [128,256,1024]:
 b=pd.read_csv(f'output/torus-cn-transition-v1/prefix-L{l}.csv').query('unit=="request"')
 t=a.query('L==@l and q==0').merge(b,left_on='gs',right_on='seed')
 assert len(t)==len(b)
 keep=t[[k+'_x' for k in ['P_minus','P_plus','S_minus','S_plus','r_minus','r_plus']]].values
 prior=t[[k+'_y' for k in ['P_minus','P_plus','S_minus','S_plus','r_minus','r_plus']]].values
 change=(abs(keep-prior)>1e-7).any(axis=1)
 assert not t[change].certified.any()
 for r in t[change].itertuples():
  f=Path(f'output/torus-cn-transition-v1/extended-L{l}-run{r.run}.csv')
  w=f.read_text().strip().split(',')
  assert w[17]=='true' and int(w[4])==r.gs and int(w[6])>=int(w[16])-1
  assert int(w[15])>r.request and float(w[12])==r.r_minus_x
  bad.append([l,r.id,r.gs,r.path,r.request,int(w[15]),w[12],int(w[6]),int(w[16])])
 summary.append([l,len(t),sum(t.certified),sum(change)])
pd.DataFrame(bad,columns='L id seed path prefix_event final_event r_minus loss last'.split()).to_csv(BASE/'unavailable.csv',index=False)
print(summary)
