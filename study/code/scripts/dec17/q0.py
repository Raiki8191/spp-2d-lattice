"""Replay existing complete archives only. Default to three trials."""
import argparse,csv,io,zipfile,time,uuid,subprocess as sp
from pathlib import Path
import numpy as np
from launch import BASE,HERE,require,sha

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--count",type=int,default=3)
    count=parser.parse_args().count
    require(1<=count<=4000,count)
    out=BASE/("q0-replay-"+uuid.uuid4().hex)
    out.mkdir()
    print(out,flush=True)
    with Path("output/mean-curves-1217/inventory.csv").open() as f:
        rows=[x for x in csv.DictReader(f) if x["L"]=="512" and x["removed"]=="524288"
              and x["regenerate"]=="False" and x["source"].startswith("output/square-plan-a-12000/data/L=512/q=0.0000/")]
    require(len(rows)==len({x["source"] for x in rows})==len({x["sha256"] for x in rows})==4000,"inventory")
    sp.run(["javac","-encoding","UTF-8","-d",out/"classes",*Path("app/src/main/java/spp").glob("*.java"),
            "scripts/method1/MethodOne.java",HERE/"Trial.java",HERE/"ExactFinder.java",HERE/"ReplayZero.java"],check=True)
    curves=np.zeros((2,4097))
    begin=time.perf_counter()
    with (out/"runs.csv").open("x",newline="") as f:
        for i in np.linspace(0,3999,count,dtype=int):
            start=time.perf_counter()
            x=rows[i];src=Path(x["source"])
            require(sha(src)==x["sha256"],src)
            with zipfile.ZipFile(src) as z:
                old,=[r for r in csv.DictReader(io.StringIO(z.read("spp-0/events.csv").decode())) if r["unit"]=="request"]
            require(old["boundary"]=="PBC" and float(old["q"])==0 and int(old["C"])==262144 and old["L"]=="512" and old["final_G"]=="1",src)
            d=out/str(i);d.mkdir()
            sp.run(["java","-Xmx1g","-XX:ActiveProcessorCount=2","-cp",out/"classes","spp.ReplayZero",src,d,old["pair_seed"]],check=True)
            row,=csv.DictReader((d/"stats.csv").open())
            for a,b in zip("delta P_minus P_plus r_minus r_plus S_minus S_plus request path_length accepted".split(),
                           "delta_P_max P_before P_after r_before r_after S_before S_after accepted_index jump_path_length accepted".split()):
                require(float(row[b])==float(old[a]),(src,a,row[b],old[a]))
            p,s=[np.fromfile(d/name,">f8") for name in ("P.bin","curve.bin")]
            require(len(p)==len(s)==4097 and p[0]==1 and p[-1]==1/262144 and np.all(np.diff(p)<=0) and s[0]==0 and s[-1]==1,src)
            curves+=[p,s]
            row.update(source=x["source"],sha256=x["sha256"],pair_seed=old["pair_seed"],seconds=time.perf_counter()-start)
            if i==0:
                w=csv.DictWriter(f,row.keys());w.writeheader()
            w.writerow(row);f.flush()
            if count<=10 or i%100==0:print(i,row["seconds"],flush=True)
    np.savetxt(out/"mean_curve.csv",np.column_stack((np.arange(4097)/4096,(curves/count).T)),delimiter=",",header="r,P,S",comments="")
    print("verified",count,"seconds",time.perf_counter()-begin)
if __name__=="__main__":main()
