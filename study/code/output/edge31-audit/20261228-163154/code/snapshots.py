from stats import *
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import connected_components
out=[];meta=[];t=read(O/'original.csv').set_index('run')
for f in rows(O/'sources.csv'):
 with zipfile.ZipFile(f['path']) as z:
    assert z.testzip() is None
    for x in csv.DictReader(z.read('stats.csv').decode().splitlines()):
        a=t.loc[x['run']];n=int(a.L)**2
        assert int(x['removed'])==2*n and int(x['failures'])+int(x['accepted'])==int(x['t_end'])
        assert int(x['last_success'])<=int(x['previous_t'])==int(x['tc'])-1<int(x['t_end'])+1
        assert int(x['success_index'])<=int(x['tc'])<=int(x['t_end'])
        assert int(x['position'])<=int(x['length'])<=int(x['max_path_length'])<n
        if x.get('reverse_J'):
            meta.append({k:x[k] for k in ['run','reverse_J','reverse_k','reverse_P','reverse_S','shuffle_J','shuffle_k','shuffle_P','shuffle_S']})
    if 'before.bin' not in z.namelist():continue
    run=f['block']+'_0';a=t.loc[run];n=int(a.L)**2
    d=np.frombuffer(z.read('before.bin'),dtype='>i4,>i4,?,?')
    assert len(d)==2*n and d['f2'].sum()==a.rewired
    u,v=d['f0'].astype('int64'),d['f1'].astype('int64')
    assert (u!=v).all() and len(np.unique(np.minimum(u,v)*n+np.maximum(u,v)))==2*n
    active=d['f3'];assert 2*n-active.sum()==a.k-1
    graph=csr_matrix((np.ones(active.sum(),dtype='int8'),(u[active],v[active])),shape=(n,n))
    num,labels=connected_components(graph,directed=False)
    s=np.sort(np.bincount(labels));p=s[-1]/n;h=(s[:-1]@s[:-1])/(n-s[-1]) if p<1 else 0
    assert p==a.Pm and h==a.Sm
    out.append(dict(run=run,L=a.L,q=a.q,removed=2*n-active.sum(),components=num,G=s[-1],P=p,S=h))
dump('snapshots.csv',out);dump('sensitivity_raw.csv',meta)
print(len(out),len(meta))
