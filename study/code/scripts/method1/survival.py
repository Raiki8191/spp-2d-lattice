"""Replay observed prefixes; grid sampling uses the last state at or below the grid coordinate."""
from pathlib import Path
import sys
import csv
import numpy as np

def curves(directory):
    r=next(csv.DictReader((directory/'result.csv').open()))
    L=int(r['L']);n=L*L;m=2*n
    edges=np.fromfile(directory/'edges.bin',dtype='>i4').reshape(-1,2)
    a,b=edges.T
    assert len(a)==m and ((edges>=0)&(edges<n)).all() and (a!=b).all()
    assert np.unique(np.minimum(a,b).astype('int64')*n+np.maximum(a,b)).size==m
    dr=np.abs(a//L-b//L);dc=np.abs(a%L-b%L)
    shortcut=(np.minimum(dr,L-dr)+np.minimum(dc,L-dc)!=1)
    s=int(shortcut.sum());assert s==int(r['shortcuts'])
    stream=np.fromfile(directory/'paths.bin',dtype='>i4')
    order=np.empty(int(r['observed_edges']),dtype='int32');p=k=0
    while p<len(stream):
        length=int(stream[p+2]);assert 0<length<=int(r['C'])
        order[k:k+length]=stream[p+3:p+3+length];p+=3+length;k+=length
    assert k==len(order)==len(np.unique(order)) and order.min()>=0 and order.max()<m
    gone=np.r_[0,np.cumsum(shortcut[order])]
    j=int(r['j'])-1
    def state(i):
        return 1-(i-gone[i])/(m-s) if m>s else np.nan,1-gone[i]/s if s else np.nan
    assert np.allclose(state(j),[float(r['local_survival']),float(r['shortcut_survival'])],equal_nan=True)
    # Reverse union-find independent of Java; a later equal drop loses the tie.
    parent=[-1]*n;largest=1;squares=n
    def root(v):
        while parent[v]>=0:
            if parent[parent[v]]>=0:parent[v]=parent[parent[v]]
            v=parent[v]
        return v
    def add(e):
        nonlocal largest,squares
        u=root(int(a[e]));v=root(int(b[e]))
        if u==v:return
        if parent[u]>parent[v]:u,v=v,u
        squares+=2*parent[u]*parent[v];parent[u]+=parent[v];parent[v]=u
        largest=max(largest,-parent[u])
    observed=np.zeros(m,dtype=bool);observed[order]=True
    for e in np.flatnonzero(~observed):add(e)
    final=largest;best=-1
    for z in range(k-1,-1,-1):
        after=largest;add(order[z]);loss=largest-after
        if loss>=best:
            best=loss;pos=z;pre=largest;sus=(squares-pre*pre)/(n-pre) if n>pre else np.nan
    assert pos==j and best>=final//2 and np.allclose([pre/n,sus,j/m,best/n],[float(r[x]) for x in ['P_minus','S_minus','r_minus','delta_P_max']],equal_nan=True)
    if float(r['q']) not in (.01,.1):return
    with (directory/'survival.csv').open('w',newline='') as f:
        w=csv.writer(f);w.writerow(['axis','grid','removed','r','u','local_survival','shortcut_survival'])
        for axis,den,limit in [('r',m,100),('u',j,200)]:
            if den==0:continue
            for pct in range(limit+1):
                if pct*den>100*k:break
                i=pct*den//100
                w.writerow([axis,pct/100,i,i/m,i/j if j else np.nan,*state(i)])
        w.writerow(['event',1,j,j/m,1,*state(j)])
if __name__=='__main__':
    for arg in sys.argv[1:]:curves(Path(arg))

