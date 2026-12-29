from design import *
import pandas as pd,numpy as np,csv,os,sys
O=Path('output');D=O/'dec22-fss'
Q=[0,.01,.04,.05,.055,.05625,.0575,.05875,.06,.07,.08,.09,.1,1]
LL=[128,256,512,1024]
def selected(t):return t[t.q.isin(Q)&t.L.isin(LL)&~((t.L==512)&~t.q.isin([.055,.05625,.0575,.05875]))].copy()
a=selected(pd.read_csv(O/'SPP-1217-review-v7/reference.csv.gz',low_memory=False,dtype={'graph_id':str}))
src=[]
def add(q,l,gid,r,gs,seed,d,member,t,prefix=''):
 path=os.path.relpath(os.path.abspath(d)).replace('\\','/')
 assert path.startswith(('output/','app/out/'))
 src.append([q,l,gs,seed,path,member,*[t[prefix+j] for j in 'P_minus P_plus S_minus S_plus r_minus r_plus'.split()],gid,r])
for x in a.to_dict('records'):
 gid=x['graph_id'];g=x['group'];r=x['repeat'];gs=int(gid if g=='torus' else gid.split('-')[-1])
 add(x['q'],x['L'],gid,r,gs,gs if g in ['torus','historical'] else gs+2*r+1,O/'SPP-1217-review-v7'/x['file'],('' if g in ['torus','historical'] else f'spp-{r}/')+'paths.bin',x,'req_')
b=pd.read_csv(O/'1217-overnight-10h/04_analysis/new.csv').query("unit=='request' and model in ['rewiring','square']")
for x in selected(b).to_dict('records'):
 assert x['trial_id']!=2289 and x['certified']
 add(x['q'],x['L'],'add-'+str(x['graph_seed']),0,x['graph_seed'],x['pair_seed'],O/'1217-overnight-10h/03_raw'/x['model']/str(x['trial_id']),'paths.bin',x)
for x in selected(pd.read_csv(D/'restored.csv')).to_dict('records'):
 if x['q']<.07:continue
 add(x['q'],x['L'],'old-'+str(x['seed']),0,x['seed'],x['seed'],x['file'],'paths.bin',x)
t=pd.DataFrame(src,columns='q L gs seed path member P_minus P_plus S_minus S_plus r_minus r_plus graph_id rep'.split())
assert not t.duplicated(['graph_id','rep']).any()
m=pd.read_csv(D/'means.csv').set_index(['q','L'])
for key,u in t.groupby(['q','L']):assert len(u)==m.loc[key,'trials'],key
t.index.name='id';t.to_csv(BASE/'history_index.csv')
# Independent of outcomes. One randomly chosen repeat per initial graph, then remaining repeats.
rng=np.random.default_rng(12222026)
s=t.sample(frac=1,random_state=rng).copy()
s['round']=s.groupby('graph_id').cumcount()
s['rank']=s.groupby(['q','L','round']).cumcount()
s=s.sort_values(['round','rank','L','q'])
for name,mask in [('first',s['rank']<30),('second',s['rank'].between(30,99)),('extra',s['rank']>=100)]:
 v=s[mask&(s['round']==0)]
 v.iloc[:,:12].to_csv(BASE/(name+'.tsv'),sep='\t',header=False)
 print(name,len(v))
s[s['round']>0].iloc[:,:12].to_csv(BASE/'repeats.tsv',sep='\t',header=False)
