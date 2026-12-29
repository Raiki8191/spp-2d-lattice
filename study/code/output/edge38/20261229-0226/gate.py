from common import *
def check_exits(x):
 for name,pid in [('audit',35176),('early',14844),('final',10996)]:
  a=x[name];assert a['pid']==pid and a['exit'] in (None,0),a
 return all(x[t]['exit']==0 and x[t]['end'] for t in ('audit','early','final'))
def crc(p):
 with zipfile.ZipFile(p) as z:assert z.testzip() is None and z.namelist()
def guard():
 assert check_exits(js(V/'exits.json')['processes'])
 a=js(A/'progress.json')
 assert a['stage']=='complete' and a['done']==22400 and not a['pending'] and not a['errors']
 assert not (A/'error.log').read_bytes().strip()
 c=A/'complete';crc(A/'audit_complete.zip')
 assert (c/'RESULT.md').stat().st_size>0
 cond=list(rows(c/'conditions.csv'));assert len(cond)==28 and sum(int(x['count']) for x in cond)==22400
 assert all(not int(x[k]) for x in cond for k in ['classFullB','classFullD','classPlotB','classPlotD'])
 base={x['run']:x for x in rows(A/'original.csv') if int(x['L'])>=128}
 assert len(base)==22400
 for x in rows(A/'replay.csv'):
  y=base.pop(x['run'])
  for t in ('J','Pm','Pp','Sm','Sp'):assert float(x['e_'+t])==float(y[t])
  assert int(x['e_a'])+1==int(x['e_b'])==int(y['k']) and float(x['r_J'])==float(y['J_request'])
 assert not base
 assert js(B/'status.json')['step']=='complete' and js(B/'early_status.json')['step']=='frozen_waiting_1024'
 assert not (B/'failure.txt').exists()
 for p in [B/'early.err',B/'worker.err']:
  log=p.read_text(errors='replace')
  assert not any(k in log for k in ['Traceback (most recent call last)','OutOfMemoryError','AssertionError','Exception in thread']),p
 e=js(B/'early_complete.json')
 assert e['verified']==21000 and e['training']==35000 and e['frozen']==sha(B/'FROZEN.json')
 frozen=js(B/'FROZEN.json')
 assert frozen['sizes']==[32,64,128,256,512] and frozen['primary']=='C' and frozen['hashes']
 for k,v in frozen['hashes'].items():assert sha(B/'locked'/k)==v
 assert js(B/'inputs.json')['counts']==dict(fit=35000,validation=1400)
 assert len(list((B/'tables').glob('T*.csv')))==8 and (B/'REPORT.md').stat().st_size>0
 assert len({float(x['q']) for x in rows(B/'holdout.csv')})==7
 assert set(float(x['L']) for x in rows(B/'all_shape.csv'))=={32,64,128,256,512,1024}
 for name in ['Summary.zip','Analysis.zip']:
  assert sha(B/name)==js(B/'archives.json')[name]
  crc(B/name)
  with zipfile.ZipFile(B/name) as z:assert 'REPORT.md' in z.namelist() and any(n.endswith('.png') for n in z.namelist())
 assert js(Q/'logs/status.json')['stage']=='complete'
 assert not (V/'exit-error.txt').exists()
 atomic(O/'approved.json',dict(time=stamp(),edge31=a,early=e,archives=js(B/'archives.json'),exits=js(V/'exits.json')))
def current_cpu():
 def read():
  x=[ctypes.c_ulonglong() for _ in range(3)]
  assert K.GetSystemTimes(*(ctypes.byref(i) for i in x))
  return x[0].value,x[1].value+x[2].value
 i,t=read();time.sleep(1);j,u=read()
 return round(100-100*(j-i)/max(1,u-t),2)
def healthy(m,cpu,active):
 return m['diskGB']>=10 and m['freeMB']>4300+active*160 and m['commitMB']>3300+active*300 and cpu<85
def alive(pid):
 K.OpenProcess.restype=ctypes.c_void_p
 h=ctypes.c_void_p(K.OpenProcess(0x100000,0,pid))
 if not h:return False
 try:return K.WaitForSingleObject(h,0)==258
 finally:K.CloseHandle(h)
