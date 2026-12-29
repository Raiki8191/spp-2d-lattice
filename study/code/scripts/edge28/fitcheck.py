from estimate import *
def fitcheck():
 import sys
 sys.path.insert(0,'scripts/edge27')
 from analysis27 import legacy,new,path,read
 from collections import defaultdict
 groups=defaultdict(list)
 for j in [*legacy().values(),*new().values()]:groups[j[1],j[2]].append(j)
 opts=pd.read_csv(D/'growth_old.csv')
 out=[]
 for (l,q),jobs in sorted(groups.items()):
    r=opts[(opts.L==l)&(opts.q==q)&(opts.first==4)&(opts.limit==.1)&(opts.reason=='accepted')]
    if r.empty:continue
    a=[];b=[]
    for j in sorted(jobs):
        for x in read(path(j[0]),j,False)[1]:
            if int(x['sources'])==64:(a if x['run']==j[0] else b).append(x['a'])
    w=weights(len(a) if q else len(b))
    for row in r.itertuples():
        x=np.arange(4,int(row.last)+1);d=a if row.state=='A' else b
        y=np.stack([np.pad(t,(0,max(0,1+x[-1]-len(t))))[x] for t in d])
        z=w@y.reshape(len(w[0]),-1,len(x)).mean(1) if q or row.state=='B' else np.repeat(y,2000,axis=0)
        assert np.isclose(slope(x,np.log(y.mean(0))),row.b)
        bt=slope(x,np.log(z))
        out.append([l,q,row.state,row.last,row.growth_length,*ci(1/bt)])
 pd.DataFrame(out,columns='L q state last length low high'.split()).to_csv(D/'growth_interval.csv',index=False)
if __name__=='__main__':fitcheck()
