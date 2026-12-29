from design import *
import pandas as pd,numpy as np
b=BASE/'bench6'
x=pd.read_csv(b/'times.csv')
x['no_trace']=[float((b/str(i)/'compact_seconds.txt').read_text()) for i in x['index']]
x['init_gen']=[pd.read_csv(b/str(i)/'initial/stats.csv').generation.iloc[0] for i in x['index']]
x['extra_wall']=x.wall+x.full_s-x.no_trace-x.compact_s
x['extra_zip']=x.full_s-x.compact_s
x['hours6']=(x.wall+x.full_s+x.init/10)*1000/21600
x['FullGiB']=(x.full*1000+100*x.L**2*18)/2**30
x['FirstGiB']=(x.full*100+x.compact*900+100*x.L**2*18)/2**30
x['n']=1
t=x.groupby(['q','L']).mean().reset_index();t['n']=x.groupby(['q','L']).size().values
t.to_csv(BASE/'benchmark.csv',index=False)
print(t[['q','L','n','wall','init','init_gen','bfs_before_64','extra_wall','extra_zip','hours6','FullGiB','FirstGiB']].round(3).to_string(index=False))
print(t[['extra_wall','extra_zip','hours6','FullGiB','FirstGiB']].sum())
print(x.groupby('L')[['trialMiB','initMiB']].max())
print('smallest RAM budget measured with 6 workers',11.50)
print('prior 4-worker averages')
a=pd.read_csv(BASE/'bench1/times.csv')
print(((a.wall+a.init/10+a.full_s)*1000).sum()/14400)
print('supplement proxy 6',.3*(t[t.L==128].hours6.mean()*2+t[(t.L==1024)&(t.q==.07)].hours6.iloc[0]*2))
