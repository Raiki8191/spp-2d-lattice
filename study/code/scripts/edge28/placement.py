from estimate import *
import sys
sys.path.insert(0,'scripts/edge27')
from analysis27 import legacy,path
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import connected_components
rows=[]
t=pd.read_csv(F/'trials.csv',usecols=['run','k','M','cap','inside']).query('cap==64').set_index('run')
for name,j in legacy().items():
 if not name.endswith('_000'):continue
 _,l,q,*_=j;n=l*l
 with zipfile.ZipFile(path(name)) as f:
    z=np.frombuffer(f.read('before.bin'),dtype=[('u','>i4'),('v','>i4'),('selected','?'),('live','?')])
 assert len(z)==2*n and z['live'].sum()==2*n+1-t.loc[name+'_0','k']
 for state in ['A','B']:
    x=z if state=='A' else z[z['live']]
    u=x['u'].astype(int);v=x['v'].astype(int)
    g=csr_matrix((np.ones(len(u),np.int8),(u,v)),shape=(n,n))
    _,labels=connected_components(g,directed=False)
    member=labels==np.argmax(np.bincount(labels));M=member.sum()
    dx=abs(u%l-v%l);dy=abs(u//l-v//l)
    for kind,flag in [('selected',x['selected']),('geometric',np.minimum(dx,l-dx)+np.minimum(dy,l-dy)>1)]:
        h=flag&member[u]
        if state=='B' and kind=='selected':
            assert M==t.loc[name+'_0','M'] and h.sum()==t.loc[name+'_0','inside']
        marked=np.zeros(n,bool);marked[u[h]]=marked[v[h]]=True
        occ=marked.reshape(l,l);m=member.reshape(l,l)
        # Equal weight on ordered original nearest-neighbour pairs within the GCC.
        total=both=one=0
        for axis in [0,1]:
            live=m&np.roll(m,1,axis)
            other=np.roll(occ,1,axis)
            total+=2*live.sum();one+=(live&occ).sum()+(live&other).sum();both+=2*(live&occ&other).sum()
        p=one/total if total else np.nan
        rho=(both/total-p*p)/(p*(1-p)) if 0<p<1 else np.nan
        rows.append([name,l,q,state,kind,M,h.sum(),h.sum()/M,marked.sum(),total,rho])
pd.DataFrame(rows,columns='id L q state kind M edges density unique_endpoints ordered_pairs neighbor_correlation'.split()).to_csv(D/'placement.csv',index=False)
print(len(rows))
