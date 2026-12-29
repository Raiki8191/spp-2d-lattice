"""Compare to pre-extension bench2 and check every worker count."""
import csv,io,json,sys,zipfile
from launch import BASE,sha,validate,require

def stats(d):
    with (d/"stats.csv").open() as f:
        row,=csv.DictReader(f)
    timing={"spp","restore","distance","ablation","control","elapsed_time","paired_seconds"}
    return {k:v for k,v in row.items() if k not in timing and not k.startswith(("paired_","bfs_"))}

def main():
    base=BASE/sys.argv[1]
    baseline={}
    for w in sys.argv[2:]:
        folder=base/w
        rows=list(csv.DictReader((folder/"results.csv").open()))
        require(len(rows)==24,w)
        for x in rows:
            d=folder/x["i"]
            prev=BASE/"bench2"/x["q"]
            seed=(20270001000039992 if x["q"]=="1" else 830000000000+10*int(x["q"]))+1+2*int(x["rep"])
            require(seed==int(x["seed"]),x["i"])
            row=stats(d)
            if x["rep"]=="0":
                for k,v in stats(prev).items():
                    if k!="control_G":require(row[k]==v,(w,d,k,v,row[k]))
                for f in ("curve.bin","hist.bin"):require(sha(d/f)==sha(prev/f),d)
            dig=sha(prev/"graph/graph.bin")
            key=(x["q"],seed)
            value=(dig,row,*[sha(d/f) for f in ("curve.bin","P.bin","hist.bin")])
            require(baseline.setdefault(key,value)==value,d)
            ident=dict(L=512,N=262144,M=524288,run_id=int(x["i"])+1)
            buf=io.BytesIO()
            with zipfile.ZipFile(buf,"w") as z:
                z.writestr("id.json",json.dumps(dict(ident,graph_sha256=dig)))
                for k in ("stats.csv","P.bin","curve.bin","hist.bin"):z.write(d/k,k)
            with zipfile.ZipFile(buf) as z:validate(z,ident,dig)
        print("PASS",w,"workers",len(rows))
if __name__=="__main__":main()
