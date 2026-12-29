# Only observe edge31; do not open its lock or change any of its files.
import os,sys,time,traceback,threading,subprocess
os.environ['EDGE32_TRAIN_ONLY']='yes'
from schedule32 import O,A,k,progress,emit,monitor,eta,exclusive,throttle
if not __debug__:raise RuntimeError('assertions required')
def verify_subset(sizes,write=False):
 from train import read,np,pd,Q,block,save,record,identify,sha
 # edge31 writes ascending size batches and flushes each completed row.
 n=len(sizes)*7000
 r=read(A/'replay.csv',nrows=n)
 d=read(A/'original.csv',nrows=14000+n)
 assert len(d)==14000+n and set(d.L)==set([32,64]+sizes) and set(d.q)==set(Q)
 assert d.run.is_unique and d.pair_seed.is_unique and d.path_seed.is_unique
 assert (d.Pm-d.Pp==d.J).all() and (d.J<=d.J_request).all() and (d.J*2<=d.Pm).all()
 assert d[d.L<128].run.str.startswith('E').all()
 assert len(r)==n and r.run.is_unique and np.isfinite(r.drop(columns='run')).all().all()
 b=d[d.L>=128].merge(r,on='run',validate='1:1',suffixes=('','_new'))
 assert len(b)==n and (b.N==b.L**2).all()
 for c in 'rewired accepted success_index ties length position'.split():assert (b[c]==b[c+'_new']).all(),c
 for c in 'Pm Pp Sm Sp J'.split():assert (b[c]==b['e_'+c]).all(),c
 assert ((b.e_a==b.k-1)&(b.e_b==b.k)&(b.r_J==b.J_request)&(b.r_Pm-b.r_Pp==b.r_J)).all()
 assert ((b.position>=1)&(b.position<=b.length)&(b.e_J<=b.r_J)).all()
 for prefix in ['inv','rnd']:
    assert (b[prefix+'_Pm']-b[prefix+'_Pp']==b[prefix+'_J']).all()
 assert ((b.q!=0)|((b.G0==b.N)&(b.deg4==b.N)&(b.local==2*b.N))).all()
 assert ((b.q!=1)|(b.rewired==2*b.N)).all()
 checks=read(A/'sensitivity_raw.csv',nrows=7*len(sizes)).merge(b,on='run',validate='1:1')
 assert len(checks)==7*len(sizes)
 for a,c in [('reverse','inv'),('shuffle','rnd')]:
    for u,v in zip(['J','P','S','k'],['J','Pm','Sm','b']):assert (checks[a+'_'+u]==checks[c+'_'+v]).all()
 summary=[]
 for q in Q:
    for l in [32,64]+sizes:
        g=block(d,l,q)
        if l<128:continue
        h=b[(b.q==q)&(b.L==l)]
        assert len(h)==1000 and h.dfs.sum()>=5
        both=((h.Pm==h.r_Pm)&(h.Sm==h.r_Sm))
        summary.append(dict(q=q,L=l,n=len(g),edgeOnly=(~both).sum(),both=both.sum(),requestOnly=0,neither=0,direct=h.dfs.sum()))
 keys=[p+'_'+x for p in ('inv','rnd') for x in ('Pm','Sm','J')]
 d=d.merge(b[['run']+keys],on='run',how='left',validate='1:1')
 if write:
    assert sizes==[128,256,512] and len(d)==35000
    save('verified512.csv',summary)
    digest=identify(d);p=O/'early_inputs.json'
    if p.exists():
        import json
        assert json.loads(p.read_text())['inputDigest']==digest
    else:record(p,dict(time=time.strftime('%F %T'),sizes=sizes,replayed=n,smallSavedOnly=14000,inputDigest=digest,verified=sha(O/'verified512.csv'),q=Q,source=str(A)))
 return d
def main():
 k.SetPriorityClass(k.GetCurrentProcess(),0x40)
 with exclusive(O/'early.lock'):
    if (O/'early_complete.json').exists():return
    threading.Thread(target=monitor,daemon=True).start()
    while True:
        p=progress()
        try:eta(p)
        except Exception:emit('eta_error.json',dict(message=traceback.format_exc()))
        if p['stage']=='complete':
            emit('early_status.json',dict(step='delegated_to_final'));return
        if p['done']>=21000 and p['stage'] in ('replay 1024','replayed') and not p['errors']:
            assert (A/'error.log').read_bytes().strip()==b''
            break
        emit('early_status.json',dict(step='hold' if p['errors'] else 'waiting_21000',done=p['done'],remaining=max(0,21000-p['done']),stage=p['stage']))
        time.sleep(2 if 20960<=p['done']<21000 else 30)
    throttle(True)
    with exclusive(O/'training.lock'):
        if (O/'FROZEN.json').exists() and not (O/'early_inputs.json').exists():return
        emit('early_status.json',dict(step='verifying_21000'))
        from train import fit_only,status,sha,Q,record,S
        from validate import freeze_check
        d=verify_subset([128,256,512],True)
        if not (O/'FROZEN.json').exists():
            out=O/'early_classes';out.mkdir(exist_ok=True)
            subprocess.run(['javac','-J-XX:ActiveProcessorCount=1','-J-Xmx96m','-encoding','UTF-8','-d',out,S/'Search.java'],check=True,creationflags=subprocess.IDLE_PRIORITY_CLASS)
            status('training',replayed=21000);fit_only(d)
        freeze_check()
        from figures import plots
        for q in Q:
            status('early_plots',q=q);plots(d,q,preview=True)
        freeze_check()
        record('early_complete.json',dict(time=time.strftime('%F %T'),frozen=sha(O/'FROZEN.json'),verified=21000,training=35000))
        status('frozen_waiting_1024')
if __name__=='__main__':
 try:main()
 except Exception:
    emit('early_status.json',dict(step='failed',error=traceback.format_exc()));raise

