from stats import *
import random,struct
from scipy.stats import ks_2samp
U=O/'small'
def bond(x,y):return min(x,y),max(x,y)
def lattice(l,q,r):
 n=l*l;edges=[bond(i,i//l*l+(i+1)%l) for i in range(n)]+[bond(i,(i+l)%n) for i in range(n)]
 mask=[r.random()<q for _ in edges];used={e for e,b in zip(edges,mask) if not b}
 for i,b in enumerate(mask):
    if b:
        while True:
            u,v=r.randrange(n),r.randrange(n)
            if u!=v and bond(u,v) not in used:break
        edges[i]=bond(u,v);used.add(edges[i])
 assert len(used)==2*n
 return edges,mask
class Stream:
 # Reimplement the first split and power-of-two bounded draws of SplittableRandom.
 mask=(1<<64)-1
 def mix(self,x,a,b,p):
    x=((x^(x>>p))*a)&self.mask;x=((x^(x>>(27 if p==30 else p)))*b)&self.mask
    return x^(x>>(31 if p==30 else p))
 def __init__(self,seed):
    g=0x9e3779b97f4a7c15
    self.s=self.mix((seed+g)&self.mask,0xbf58476d1ce4e5b9,0x94d049bb133111eb,30)
    self.g=self.mix((seed+2*g)&self.mask,0xff51afd7ed558ccd,0xc4ceb9fe1a85ec53,33)|1
    if (self.g^(self.g>>1)).bit_count()<24:self.g^=0xaaaaaaaaaaaaaaaa
 def draw(self):
    self.s=(self.s+self.g)&self.mask;return self.s
 def random(self):return (self.mix(self.draw(),0xbf58476d1ce4e5b9,0x94d049bb133111eb,30)>>11)/2**53
 def randrange(self,n):
    assert n&(n-1)==0
    z=self.draw();z=((z^(z>>33))*0x62a9d9ed799705f5)&self.mask
    return (((z^(z>>28))*0xcb24d0a5c88c35b3)>>32)&(n-1)
def bfs(g,u):
 d={u:0};counts={u:1};a=[u]
 for x in a:
    for y in g[x]:
        if y not in d:d[y]=d[x]+1;counts[y]=0;a.append(y)
        if d[y]==d[x]+1:counts[y]+=counts[x]
 return d,counts
def state(g):
 unseen=set(range(len(g)));sizes=[]
 while unseen:
    a=[unseen.pop()]
    for i in a:
        for j in g[i]:
            if j in unseen:unseen.remove(j);a.append(j)
    sizes.append(len(a))
 sizes.sort(reverse=True)
 return sizes[0],sum(i*i for i in sizes[1:])/(sum(sizes[1:]) or 1)
def simulate(l,q,r,seed=None):
 n=l*l;edges,mask=lattice(l,q,r);g=[{} for _ in range(n)]
 for i,(a,b) in enumerate(edges):g[a][b]=g[b][a]=i
 if seed:
    folder=U/str(seed);ref=list(rows(folder/'states.csv'))
    assert [bond(int(x['a']),int(x['b'])) for x in ref[:-1]]==edges and [x['selected']=='true' for x in ref[:-1]]==mask
    stream=iter(struct.unpack('>'+str((folder/'paths.bin').stat().st_size//4)+'i',(folder/'paths.bin').read_bytes()))
    if q==0:
        for i in range(n):
            d,_=bfs(g,i)
            for j in range(n):
                x=abs(i%l-j%l);y=abs(i//l-j//l)
                assert d[j]==min(x,l-x)+min(y,l-y)
 a=[state(g)];end=[0];seen=set()
 while len(seen)<2*n:
    if seed:u,v,m=next(stream),next(stream),next(stream)
    else:u,v=r.sample(range(n),2)
    assert u!=v
    d,c=bfs(g,u)
    if seed:
        assert d[v]==m
        path=[next(stream) for _ in range(m)]
    else:
        if v not in d:continue
        path=[];x=v
        while x!=u:
            z=r.randrange(c[x])
            for y,e in g[x].items():
                if d[y]!=d[x]-1:continue
                z-=c[y]
                if z<0:path.append(e);x=y;break
        path.reverse()
    x=u
    for e in path:
        assert e not in seen;seen.add(e)
        b,h=edges[e];assert x in (b,h)
        y=h if b==x else b
        assert g[x].pop(y)==g[y].pop(x)==e
        x=y;a.append(state(g))
    assert x==v;end.append(len(seen))
 if seed:
    assert next(stream,None) is None
    assert [(int(x['G']),float(x['S'])) for x in ref]==a
 k=max(range(1,len(a)),key=lambda j:a[j-1][0]-a[j][0])
 return dict(Pm=a[k-1][0]/n,Pp=a[k][0]/n,Sm=a[k-1][1],Sp=a[k][1],J=(a[k-1][0]-a[k][0])/n,k=k,request=max(a[x][0]-a[y][0] for x,y in zip(end,end[1:]))/n,accepted=len(end)-1)
def run():
 j=read(U/'sample.csv');checks=[];stat=[];r=random.Random(91131);fresh=[]
 for (l,q),b in j[j.type==0].groupby(['L','q']):
    l=int(l);seed=int(b.seed.iloc[0]);v=simulate(l,q,Stream(seed),seed)
    assert all(b.iloc[0][k]==x for k,x in v.items())
    checks.append(dict(L=l,q=q,seed=seed,states=2*l*l+1,**v))
    if l<=8:
        vals=[simulate(l,q,r) for _ in range(100)]
        fresh.extend(dict(L=l,q=q,id=i,**y) for i,y in enumerate(vals))
        for k in v:
            x=[y[k] for y in vals];stat.append(dict(L=l,q=q,key=k,py=np.mean(x),java=b[k].mean(),KS=ks_2samp(x,b[k],method='asymp').statistic))
 dump('small_exact.csv',checks);dump('small_random.csv',stat);dump('independent.csv',fresh)
 print(sum(x['states'] for x in checks),sum(x['accepted'] for x in checks),len(fresh))
 er=[];fig,axs=plt.subplots(3,4,figsize=(14,9),layout='constrained')
 for t,name in enumerate(['Method 1 q=1','Independent G(N,M)','C-style cyclic']):
    for jx,var in enumerate(['Pm','Sm']):
        for ix,(tag,lens,table) in enumerate([('small',[4,8,16,32],j[(j.type==t)&(j.q==1)])]+([('production',LS,read(O/'original.csv').query('q==1 and L>=128'))] if t==0 else [])):
            values={k:table[table.L==k][var].values for k in lens}
            sign=1 if jx==0 else -1
            for h,pow in enumerate([[.21,.55][jx],-sign*slope(lens,[np.mean(x) for x in values.values()])]):
                z=[values[l]*(l*l)**(sign*pow) for l in lens]
                for i,k in itertools.combinations(range(4),2):
                    er.append(dict(method=name,size=tag,var=var,fit=h,exp=pow,L=lens[i],K=lens[k],KS=ks_2samp(z[i],z[k],method='asymp').statistic))
                if not ix:
                    ax=axs[t,2*h+jx];edges=np.linspace(min(map(min,z)),max(map(max,z)),16)
                    for l,x in zip(lens,z):ax.hist(x,bins=edges,density=True,histtype='step',label=l)
                    ax.set_title(f'{name} {var} {pow:.3f}',fontsize=10)
 axs[0,0].legend(title='L');fig.suptitle('Edge before | paper exponents (left pair) vs fitted (right pair)');fig.savefig(O/'er.png',dpi=160)
 dump('er.csv',er)
if __name__=='__main__':run()
