from pathlib import Path
import concurrent.futures as cf, subprocess as sp, csv,time,ctypes,zipfile,sys
root=Path("output/dec17-request")
bench=root/sys.argv[1]
bench.mkdir()
def run(*args):
    start=time.perf_counter()
    with sp.Popen(["java","-Xmx1g","-XX:ActiveProcessorCount=2","-cp",root/"v2classes","spp.Trial","512",*map(str,args)]) as p:
        if p.wait(): raise RuntimeError(args)
        data=(ctypes.c_size_t*10)()
        assert ctypes.windll.psapi.GetProcessMemoryInfo(ctypes.c_void_p(int(p._handle)),data,ctypes.sizeof(data))
        return time.perf_counter()-start,data[1]/2**20
def one(q):
    d=bench/str(q)
    d.mkdir()
    g=d/"graph"
    g.mkdir()
    seed=20270001000039992 if q==1 else 830000000000+q*10
    gen,gm=run(g,seed,q/100)
    wall,mem=run(d,seed+1,g/"graph.bin",64,q==1,True)
    with zipfile.ZipFile(d/"data.zip","x",zipfile.ZIP_DEFLATED) as z:
        for f in ("stats.csv","hist.bin","curve.bin","P.bin"):z.write(d/f,f)
    print(q,gen,wall,mem,flush=True)
    return dict(q=q/100,graph_wall=gen,graph_MB=gm,wall=wall,MB=mem,bytes=(d/"data.zip").stat().st_size,
                **{k:v for k,v in next(csv.DictReader((g/"stats.csv").open())).items() if k.startswith(("generation","bfs","ell","se"))},
                **next(csv.DictReader((d/"stats.csv").open())))
start=time.perf_counter()
with cf.ThreadPoolExecutor(3) as pool:
    results=list(pool.map(one,[1,2,3,4,5,6,7,8,9,10,15,20,50,100]))
print("wall",time.perf_counter()-start)
with (bench/"bench.csv").open("x",newline="") as f:
    w=csv.DictWriter(f,list(dict.fromkeys(k for r in results for k in r)));w.writeheader();w.writerows(results)
