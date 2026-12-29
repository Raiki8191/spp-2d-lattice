"""Synthetic-only test. No graph simulation, no production data."""
import time
from analysis41 import *
from analysis41 import _analyse


def synthetic(n=30):
    for i in range(n):
        for u in Q:
            token=f'{u}_{i//10}'
            name=f'{token}_{i%10}'
            k0=250000
            loc=dict(init=0,jump=k0-1,p450=235930,t100=267320)
            states={};cross={}
            def state(k,g):
                ell=round((11+245/(1+u/1000))*(1.+k/3e5)+i//10+.2*(i%10))
                pairs=64*(g-1)
                total=ell*pairs
                if not k:
                    total=64*N*256 if not u else round((10+245/(1+u/500)+i//10)*pairs)
                states[str(k)]=dict(k=k,G=g,P=g/N,p=k/(2*N),K=64,seed=i+11,total=total,
                                   pairs=pairs,ell=total/pairs,after=int(k>=k0))
            state(0,N if u!=10000 else int(.985*N))
            state(235930,int(.87*N))
            state(267320,int(.3*N))
            for j,s in enumerate(PS):
                if s=='P99' and u==10000:
                    cross[s]=dict(stage='initial_below')
                    continue
                t=N*int(s[1:])/100
                k=240000+1000*j
                gl=math.ceil(t)+1
                gr=math.ceil(t)-2
                state(k-1,gl);state(k,gr)
                loc[s]=k-1 if gl+gr<=2*t else k
                cross[s]=dict(stage='jump' if k==k0 else 'before',left=k-1,right=k)
            old=dict(run=name,k=k0,graph_seed=token,pair_seed=name+'a',path_seed=name+'b',
                     Pm=states[str(k0-1)]['P'])
            yield dict(L=L,q=u/1e4,u=u,id=token,run=name,best=k0,old=old,loc=loc,
                       states=states,cross=cross)


def test():
    folder=Path(__file__).resolve().parent/'preflight_analysis'/str(time.time_ns())
    result=_analyse(synthetic(),folder,30,128,fixture=True)
    with (folder/'summary.csv').open(encoding='utf-8-sig') as f:
        d={(int(r['u']),r['site']):r for r in csv.DictReader(f)}
    assert len(d)==195 and len(result['images'])==7
    assert int(d[10000,'P99']['n'])==0 and d[10000,'P99']['ell']==''
    assert int(d[0,'P50']['units'])==30 and int(d[0,'init']['units'])==1
    assert int(d[600,'P50']['units'])==3 and int(d[600,'P50']['cross_jump'])==30
    # Sorted and shuffled history order must give the same estimates at every site.
    for u in (0,600):
        a=d[u,'P50'];x=[]
        for r in synthetic():
            if r['u']==u:x.append(r['states'][str(r['loc']['P50'])]['ell'])
        assert abs(float(a['ell'])-sum(x)/len(x))<1e-9
    x=np.array([[1.],[3.],[9.],[11.]])
    w=np.array([[1.,1.],[2.,0.],[0.,2.]])
    m,b,g=estimate(x,w,2)
    np.testing.assert_allclose(m,[6]);np.testing.assert_allclose(b[:,0],[6,2,10]);assert g==2
    print('PASS synthetic fixture',folder)


if __name__=='__main__':test()
