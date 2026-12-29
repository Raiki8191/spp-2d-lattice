"""Count shortcuts at two pre-event states and locate endpoints in components."""
from pathlib import Path
import csv
import sys
import numpy as np
import pandas as pd
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

base=Path('app/out')
out=base/'method1-q010-production'
old=base/'method1-production-20261126'
def measure(d):
    with (d/'result.csv').open() as f:r=next(csv.DictReader(f))
    L,c,m,n,j=map(int,[r['L'],r['C'],r['M'],r['N'],r['j']])
    edges=np.fromfile(d/'edges.bin',dtype='>i4').reshape(-1,2)
    a,b=edges.T
    dr=np.abs(a//L-b//L);dc=np.abs(a%L-b%L)
    short=np.minimum(dr,L-dr)+np.minimum(dc,L-dc)!=1
    raw=np.fromfile(d/'paths.bin',dtype='>i4')
    order=np.empty(int(r['observed_edges']),np.int32)
    i=k=0
    while i<len(raw):
        length=int(raw[i+2]);order[k:k+length]=raw[i+3:i+3+length];k+=length;i+=3+length
    assert k==len(order) and i==len(raw)
    k=j-1;u=4*k//5;total=int(short.sum());assert total==int(r['shortcuts'])
    before=total-int(short[order[:k]].sum());earlier=total-int(short[order[:u]].sum())
    check=pd.read_csv(d/'survival.csv')
    for z,count,axis in [(u,earlier,'u'),(k,before,'event')]:
        rr=check[(check.axis==axis)&(check.grid==(.8 if axis=='u' else 1))].iloc[0]
        assert rr.removed==z and round(rr.shortcut_survival*total)==count and round(rr.local_survival*(m-total))==m-z-count
    row=dict(q=float(r['q']),L=L,C=c,seed=int(r['seed']),short_initial=total,short_u=earlier,short_event=before,frac_u=earlier/total,frac_event=before/total,removed_between=earlier-before)
    if L==512 and c==n:
        active=np.ones(m,bool);active[order[:k]]=False
        graph=coo_matrix((np.ones(active.sum(),np.int8),(a[active],b[active])),shape=(n,n)).tocsr()
        _,labels=connected_components(graph,directed=False)
        sizes=np.bincount(labels);big=sizes.max();tied=np.flatnonzero(sizes==big)
        # Choose the component containing the smallest vertex among tied largest components.
        label=labels[np.flatnonzero(np.isin(labels,tied))[0]]
        ss=active&short
        assert ss.sum()==before and big/n==float(r['P_minus']) and labels[a[order[k]]]==label
        row.update(largest_ties=len(tied),short_in_largest=int(np.sum(labels[a[ss]]==label)),trigger_short=int(short[order[k]]))
    return row
if __name__=='__main__':
    prior=sys.argv[1]=='prior'
    paths=(old if prior else out).glob('L=*/q='+('0.01' if prior else '0.1')+'/C=*/run-*/verified')
    rows=[measure(f.parent) for f in paths if not prior or f.parts[-3]=='C='+str(int(f.parts[-5][2:])**2)]
    assert len(rows)==(300 if prior else 1200)
    pd.DataFrame(rows).to_csv(out/('prior_counts.csv' if prior else 'new_counts.csv'),index=False)
