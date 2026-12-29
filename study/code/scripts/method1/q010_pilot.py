from pathlib import Path
import subprocess,time,csv,shutil
import ctypes
from ctypes import wintypes
class Memory(ctypes.Structure):
    _fields_=[('cb',wintypes.DWORD),('faults',wintypes.DWORD)]+[(name,ctypes.c_size_t) for name in ['peak','current','pp','p','np','n','page','peak_page']]
from survival import curves
out=Path('app/out/method1-q010-pilot')
rows=[]
for L in (128,256,512):
    for idx,c in enumerate((1,2,3,L*L)):
        seed=2026120100000+L*10+idx
        d=out/f'L={L}-C={c}'
        start=time.monotonic()
        p=subprocess.Popen(['java','-Xmx3g','-XX:ActiveProcessorCount=4','-cp',str(out/'classes'),'spp.MethodOne',str(L),'.1',str(c),str(seed),str(d)])
        mem=Memory();mem.cb=ctypes.sizeof(mem);peak=0
        while p.poll() is None:
            if ctypes.windll.psapi.GetProcessMemoryInfo(wintypes.HANDLE(int(p._handle)),ctypes.byref(mem),mem.cb):peak=max(peak,mem.peak)
            time.sleep(.05)
        assert p.returncode==0
        curves(d)
        r=next(csv.DictReader((d/'result.csv').open()))
        rows.append(dict(L=L,C=c,seed=seed,seconds=float(r['seconds']),including_replay_seconds=time.monotonic()-start,peak_bytes=peak,output_bytes=sum(f.stat().st_size for f in d.iterdir())))
with (out/'benchmark.csv').open('x',newline='') as f:
    w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)

