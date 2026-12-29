"""Recreate the frozen q=.01 nonproduction trace and compare every legacy observable."""
import uuid,subprocess as sp
from launch import BASE,sha,require
from compare_v2 import stats

old=BASE/"bench2/1"
d=BASE/("trace-check-"+uuid.uuid4().hex)
d.mkdir();(d/"graph").mkdir()
seed=20270001000039992
cmd=["java","-Xmx1g","-XX:ActiveProcessorCount=2","-cp",BASE/"v2classes","spp.Trial","512"]
sp.run([*cmd,d/"graph",str(seed),"0.01"],check=True)
require(sha(old/"graph/graph.bin")==sha(d/"graph/graph.bin"),"graph")
sp.run([*cmd,d,str(seed+1),d/"graph/graph.bin","64","true","true"],check=True)
for name in ("paths.bin","curve.bin","hist.bin"):
    require(sha(old/name)==sha(d/name),name)
for k,v in stats(old).items():
    if k!="control_G":require(stats(d)[k]==v,k)
print("PASS",d,sha(d/"paths.bin"),sha(d/"graph/graph.bin"))
