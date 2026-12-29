"""Run contract tests on fixtures only, with no production worker or watcher launched."""
from pathlib import Path
import copy, json, time, sys, zipfile, ctypes, msvcrt, subprocess, csv, os
from unittest.mock import patch
from inventory41 import O,ROOT,H,F,read,rows,sha,ensure,check_source,validate_plan,put
import run41 as prod
import gate41 as gate
from reuse41 import project

def rejects(fn,*args):
    try:fn(*args)
    except (ValueError,zipfile.BadZipFile):return
    raise AssertionError('invalid fixture accepted')

def mock_release(folder):
    old=gate.upstream()
    ensure(not gate.classify(old),'expected live waiting chain')
    # Most of the records in this test are positive and negative structural fixtures.
    d={k:dict(stage='complete',pid=v['pid']) for k,v in old.items()}
    d['edge38'].update(completed=5000,total=5000)
    d['edge37'].update(completed=71930,total=119000,remaining=0)
    d['edge39'].update(exit=0,archives=dict.fromkeys('1234',1))
    d['edge40'].update(exit=0,archives=dict.fromkeys(gate.ZIPS,1),total=1500,completed=1500,remaining=0)
    ensure(gate.classify(d),'good statuses')
    for k in d:
        f=copy.deepcopy(d);f[k]['stage']='blocked'
        rejects(gate.classify,f)
        f[k]['stage']='waiting'
        ensure(not gate.classify(f),'not all complete')
    f=copy.deepcopy(d);f['edge40']['completed']=300
    rejects(gate.classify,f)
    f=copy.deepcopy(d);f['edge38']['completed']=1000
    rejects(gate.classify,f)
    arc=folder/'fixture.zip'
    with zipfile.ZipFile(arc,'x') as z:z.writestr('test','fixture')
    gate.archive(arc,sha(arc),1)
    rejects(gate.archive,arc,'0'*64,1)
    rejects(gate.archive,arc,sha(arc),2)
    fake={'pid':d['edge40']['pid'],'exit':0,'final':d['edge40']}
    def fake_read(p):
        if p==F/'complete.json':return d['edge40']
        if p==F/'verified40.json':
            return dict(validated=True,completed=1500,nControls=1500,independent_new=0,
                        figures=20,bootstrap=2000,archives=dict.fromkeys(gate.ZIPS,sha(arc)))
        if p==F/'proof40.json':return dict(verified=dict.fromkeys(range(11),1),prior=d)
        if p==F/'exits40.json':return dict(exits=dict.fromkeys(d,0))
        if p==O/'sources.json':return read(p)
        if p.parent==F/'checkpoints' or p.parent==F/'logs':return dict(log='child',exit=0)
        return dict(exit=0)
    # Supply future complete inventories and hashes in memory; never create fake upstream files.
    class Files:
        def __init__(self,path):self.path=path
        def __truediv__(self,x):return self.path/x
        def glob(self,pat):
            if pat=='03_*':return iter([Files(self.path/'production')])
            source=gate.PLANS[0 if self.path.parent==H else 1]
            return (Path(row['id']+'_'+str(j)+'.json.gz') for row in rows(source) for j in range(10))
    class Forty(Files):
        def __truediv__(self,x):
            if x=='production':return Files(self.path/x)
            if x in gate.ZIPS:return arc
            return self.path/x
    def digest(p):
        return 'seal' if p==O/'seal41.json' else sha(p)
    with patch.object(gate,'upstream',lambda:d), patch.object(gate,'read',fake_read), \
         patch.object(gate,'H',Files(H)),patch.object(gate,'F',Forty(F)),patch.object(gate,'sha',digest):
        ensure(gate.verify_release(fake)['seal']=='seal','simulated verification')
        rejects(gate.verify_release,dict(fake,exit=5))
        rejects(gate.verify_release,dict(fake,pid=-1))
    with (folder/'test.lock').open('x+b') as f,(folder/'test.lock').open('r+b') as g:
        msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
        try:msvcrt.locking(g.fileno(),msvcrt.LK_NBLCK,1)
        except OSError:pass
        else:raise AssertionError('duplicate lock')
    class Signal(Exception):pass
    def see(stage,**kw):
        ensure(stage=='waiting_edge40' and kw['edge40']['pid']==old['edge40']['pid'] and not kw['production'],'witness')
        raise Signal()
    try:gate.witness(see)
    except Signal:pass
    else:raise AssertionError('witness released during test')

def main():
    ensure(not sys.flags.optimize,'optimized')
    ctypes.windll.kernel32.SetPriorityClass(ctypes.c_void_p(-1),64)
    folder=O/'preflight_guard'/str(time.time_ns())
    folder.mkdir(parents=True)
    mock_release(folder)
    plan=rows(O/'plan.csv');validate_plan(plan)
    rejects(validate_plan,plan[:-1]+[plan[0]])
    controls=read(O/'controls38.json')
    ensure(set(controls)=={x['id']+'_'+str(j) for x in plan if x['method']=='edge38' for j in range(10)},'controlled IDs')
    x=next(x for x in plan if x['method']=='edge38')
    a=check_source(x)[0]
    d=project(x,0,a)
    with patch.object(prod,'RAW',folder):
        prod.save(d,x,0,a)
        ensure(prod.settled(prod.record_path(d['run']),x,0,a)==d,'atomic save')
        rejects(prod.save,d,x,0,a)
    test=read(sorted((O/'preflight41').glob('engine-*.json'))[-1])
    ensure(test['exit']==test['mismatches']==0 and any(1<q['position']<q['length'] for q in test['replay']),test)
    fixture=sorted((O/'preflight_full').glob('*/analysis.json'))[-1]
    info=read(fixture)
    ensure(info['fixture'] and info['total']==13000 and info['bootstrap']==2000,info)
    images=prod.validate_results(fixture.parent,True)
    rejects(prod.validate_results,fixture.parent)
    imagezip=fixture.parent.with_suffix('.zip')
    gate.archive(imagezip,sha(imagezip),7)
    simulation=prod.bundle(folder/'synthetic.zip',[(p.relative_to(fixture.parent).as_posix(),p) for p in fixture.parent.rglob('*') if p.is_file()])
    gate.archive(folder/'synthetic.zip',simulation['sha256'],simulation['count'])
    ensure(len(images)==7 and not (O/'production').exists() and not (O/'complete.json').exists(),'fixture isolation')
    result=dict(passed=True,at=gate.stamp(),expected=13000,graphs=1300,source_crc=1300,controls38=1000,
                planned40=300,measurements=11700,new_independent=0,engine=test,synthetic_analysis=info,
                production=False,windows_lock=True,duplicate_record_rejected=True,observer_handle=True,
                rejects_early_exit=True,all_dependencies_checked=True,fixture_archive=simulation)
    put(folder/'result.json',json.dumps(result,indent=2).encode())
    print('PASS passive witness, completion evidence, negative cases, checkpoints, bootstrap and CRC',folder.name)
if __name__=='__main__':main()
