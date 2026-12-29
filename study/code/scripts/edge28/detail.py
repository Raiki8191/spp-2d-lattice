from estimate import *
def detail():
 p=pd.read_csv(D/'curves64.csv.gz')
 sub=[]
 for (l,q,s),g in p.groupby(['L','q','state']):
    a=g[(g.r>0)&(g.reach<=.1)]
    if len(a):
        h=a.loc[a.DW.idxmax()]
        sub.append([l,q,s,len(a),h.r,h.DW,a.iloc[-1].DW,(a.DW.diff()>0).sum()])
 pd.DataFrame(sub,columns='L q state last_r peak_r peak_D end_D rising_steps'.split()).to_csv(D/'pre_saturation.csv',index=False)
 z=pd.read_csv(D/'data.csv');g=z[z.model=='SQ']
 assert len(g)==2160 and g.M.eq(g.N).all()
 lengths=[]
 for l,d in g.groupby('L'):
    eligible=[];values=[]
    for u,a in d.groupby('code'):
        b=a.nearest.dropna().to_numpy()
        if len(b)>=.95*len(a) and a.changed.mean()>=10:
            eligible.append(u/1e9);values.append(np.r_[b.mean(),weights(len(b))@b])
    if len(eligible)>=3:
        x=np.log(np.array(eligible));e=slope(x,np.log(np.array(values).T))
        lengths.append([l,min(eligible),max(eligible),len(x),e[0],*ci(e[1:])])
 pd.DataFrame(lengths,columns='L qmin qmax n slope lo hi'.split()).to_csv(D/'endpoint_fit.csv',index=False)
 print(lengths)
 nw=pd.read_csv(D/'new_curves.csv.gz').query('model=="NW"')
 a=nw[(nw.L==1000000)&nw.r.isin([50,100,200,250,500,1000])]
 print(a[['r','A','theoryA','DW','lo','hi','theoryD','reach']])
 a.to_csv(D/'NW6_points.csv',index=False)
 specs=pd.read_csv(D/'plan.csv')
 assert not specs.seed.duplicated().any() and len(specs)==len(z)==2640
 assert not set(specs.seed)&set(pd.read_csv(F/'inventory.csv').seed)
 print(z.groupby(['model','L'])[['gen','bfs']].mean())
 z.groupby(['model','L','code'])[['gen','bfs','ell']].agg(['mean','std','count']).to_csv(D/'timing.csv')
if __name__=='__main__':detail()
