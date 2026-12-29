from pathlib import Path
import io,json,zipfile,sys,csv
import numpy as np
from launch import BASE,Q,validate,require,sha

root=BASE/sys.argv[1]
old=Path("output/1217v5-analysis/01_simulation/bench/q1-4999")
for i,q in enumerate(Q):
    d=root/str(q)
    p=d/"graph/graph.bin"
    edges=np.fromfile(p,dtype=">i4,>i4,u1")
    u,v,flag=[edges[k].astype(np.int64) for k in edges.dtype.names]
    require(len(u)==524288 and np.all(u!=v) and min(u.min(),v.min())>=0 and max(u.max(),v.max())<262144,q)
    require(len(np.unique(np.minimum(u,v)*262144+np.maximum(u,v)))==524288,q)
    dx,dy=abs(u%512-v%512),abs(u//512-v//512)
    dist=np.minimum(dx,512-dx)+np.minimum(dy,512-dy)
    require(np.all(dist[flag==0]==1) and (q!=100 or flag.sum()==524288),q)
    h=np.fromfile(d/"hist.bin",">i4").reshape(7,513)
    require(np.array_equal(h[0],np.bincount(dist[flag==1],minlength=513)),q)
    require((h[0]>=h[2]).all() and (h[2]>=h[3]).all() and (h[4]>=h[5]).all(),q)
    x=dict(L=512,M=524288,N=262144,run_id=i)
    f=io.BytesIO()
    with zipfile.ZipFile(f,"w") as z:
        for k in ["stats.csv","hist.bin","curve.bin"]+(["paths.bin"] if q==1 else []):z.write(d/k,k)
        z.writestr("id.json",json.dumps(dict(x,graph_sha256=sha(p))))
        if (d/"P.bin").exists():z.write(d/"P.bin","P.bin")
    with zipfile.ZipFile(f) as z:
        if "P.bin" in z.namelist():
            row=validate(z,x,sha(p))
        else:
            require(root.name=="bench2","missing P curve")
            row,=csv.DictReader(io.StringIO(z.read("stats.csv").decode()))
            require(float(row["P_before"])-float(row["P_after"])==float(row["delta_P_max"]),q)
            require(sum(h[2])==int(row["short_before"]) and sum(h[4])==int(row["short_after"]),q)
    if q==1:
        require(sha(d/"paths.bin")==sha(old/"spp-0/paths.bin"),"old history")
        require(np.column_stack((u,v)).astype(">i4").tobytes()==(old/"edges.bin").read_bytes(),"old graph")
        prev=list(csv.DictReader((old/"spp-0/events.csv").open()))[-1]
        for a,b in zip("delta P_minus P_plus r_minus r_plus S_minus S_plus request path_length".split(),
                       "delta_P_max P_before P_after r_before r_after S_before S_after accepted_index jump_path_length".split()):
            require(float(row[b])==float(prev[a]),a)
    print("PASS",q,"adjacent replacements",int(((dist==1)&(flag==1)).sum()))
