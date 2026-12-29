"""Check measured controls against original stats, both sides of crossings and BFS totals."""
import collections, ctypes, gzip, json, time
from inventory41 import O,H,F,rows,check_source,validate_plan,sha,read,ensure,put
import engine41 as eng

def project(x,j,old):
    key=old['run']
    source=x['method']
    ensure(source in ('edge38','edge40'),key)
    root=(next(H.glob('03_*')) if source=='edge38' else F/'production')
    path=root/(key+'.json.gz')
    with gzip.open(path,'rt',encoding='utf8') as stream:raw=json.load(stream)
    ensure(raw['origin']=='production' and raw['run']==key and raw['old']==old,key)
    digest=sha(path)
    if source=='edge40':
        proof=read(F/'checkpoints'/(key+'.json'))
        ensure(proof['sha256']==digest and proof['run']==key and proof['L']==512,proof)
    d=eng.extract(raw)
    eng.validate(d,x,j,old)
    d.update(method=source,origin='production',source_hash=x['hash'],measurement_hash=digest)
    return d
def audit_38():
    plan=rows(O/'plan.csv')
    validate_plan(plan)
    group=collections.Counter()
    seen={}
    controls={a['run']:a for a in rows(next(H.glob('10_*/audit512.csv')))}
    for x in plan:
        if x['method']!='edge38':continue
        for j,old in enumerate(check_source(x)):
            d=project(x,j,old)
            key=d['run'];a=controls.pop(key)
            ensure(int(a['best'])==d['best'] and float(a['q'])==d['q'] and a['id']==x['id'] and
                   a['graph_seed']==x['seed'] and a['pair_seed']==old['pair_seed'] and a['path_seed']==old['path_seed'],key)
            group[d['u']]+=1;seen[key]=d['measurement_hash']
        if len(seen)%200==0:print('verified',len(seen),flush=True)
    ensure(len(seen)==1000 and len(group)==10 and set(group.values())=={100} and not controls,group)
    put(O/'controls38.json',json.dumps(seen,sort_keys=True,indent=2).encode())
if __name__=='__main__':
    ctypes.windll.kernel32.SetPriorityClass(ctypes.c_void_p(-1),64)
    audit_38()
